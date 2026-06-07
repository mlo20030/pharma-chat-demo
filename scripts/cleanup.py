"""Clean up LangSmith resources after the pharma demo.

Resets the demo to a clean state so it can be run again without re-running setup:
  1. Resets dataset to the original 10 examples (deletes Engine-added examples)
  2. Deletes all experiments — CI/CD generates fresh before/after on every PR
  3. Removes Engine-added online evaluators (keeps the 5 registered by setup.py)
  4. Force-resets main back to the 'baseline' tag (removes Engine's merged PR)

Optional: --full also deletes the LangSmith project entirely.

Usage:
    python -m scripts.cleanup          # standard reset
    python -m scripts.cleanup --full   # also delete the LangSmith project
"""

import argparse
import json
import os
import subprocess
import sys
import time
import requests
from dotenv import load_dotenv

load_dotenv(override=True)

from evals.dataset import DATASET_NAME, DEMO_PRESENTER
PROJECT_NAME = os.getenv("LANGSMITH_PROJECT", "pharma-demo")


def reset_dataset() -> None:
    from langsmith import Client
    from evals.dataset import EXAMPLES

    print(f"\n[1/3] Resetting dataset to canonical seed examples...")
    ls_client = Client()

    datasets = list(ls_client.list_datasets(dataset_name=DATASET_NAME))
    if not datasets:
        print(f"  Dataset '{DATASET_NAME}' not found. Skipping.")
        return
    dataset = datasets[0]
    existing = list(ls_client.list_examples(dataset_id=dataset.id))
    if existing:
        ls_client.delete_examples([e.id for e in existing])
    ls_client.create_examples(
        dataset_id=dataset.id,
        inputs=[e["input"] for e in EXAMPLES],
        outputs=[e["output"] for e in EXAMPLES],
        metadata=[e.get("metadata", {}) for e in EXAMPLES],
    )
    print(f"  '{DATASET_NAME}': cleared {len(existing)}, re-uploaded {len(EXAMPLES)}.")


def delete_ci_experiments() -> None:
    from langsmith import Client

    print(f"\n[2/3] Removing all experiments from demo dataset...")
    ls_client = Client()
    total_deleted = 0

    datasets = list(ls_client.list_datasets(dataset_name=DATASET_NAME))
    if datasets:
        experiments = list(ls_client.list_projects(reference_dataset_id=datasets[0].id))
        for exp in experiments:
            for attempt in range(3):
                try:
                    ls_client.delete_project(project_name=exp.name)
                    total_deleted += 1
                    time.sleep(1.0)
                    break
                except Exception as e:
                    if "429" in str(e) and attempt < 2:
                        time.sleep(5.0)
                    else:
                        print(f"  Failed to delete '{exp.name}': {e}")
                        break
    print(f"  Deleted {total_deleted} experiment(s).")


def delete_engine_evaluators(api_key: str) -> None:
    from langsmith import Client

    print(f"\n[3/3] Removing Engine-added online evaluators...")

    try:
        with open(".demo_state.json") as f:
            state = json.load(f)
        our_rule_ids = set(state.get("run_rule_ids", []))
    except FileNotFoundError:
        print("  Warning: .demo_state.json not found — run 'python -m scripts.setup' first.")
        print("  Skipping online evaluator cleanup.")
        return

    ls_client = Client()
    projects = list(ls_client.list_projects())
    project = next((p for p in projects if p.name == PROJECT_NAME), None)
    if not project:
        print(f"  Warning: project '{PROJECT_NAME}' not found. Skipping.")
        return
    project_id = str(project.id)

    resp = requests.get(
        "https://api.smith.langchain.com/api/v1/runs/rules",
        headers={"x-api-key": api_key},
    )
    if resp.status_code != 200:
        print(f"  Could not list run rules ({resp.status_code}). Skipping.")
        return

    deleted = 0
    for rule in resp.json():
        if rule.get("session_id") != project_id:
            continue
        if rule["id"] not in our_rule_ids:
            r = requests.delete(
                f"https://api.smith.langchain.com/api/v1/runs/rules/{rule['id']}",
                headers={"x-api-key": api_key},
            )
            if r.status_code in (200, 204):
                print(f"  Deleted Engine run rule '{rule.get('display_name', rule['id'])}'")
                deleted += 1

    if deleted == 0:
        print("  No Engine-added evaluators found.")
    else:
        print(f"  Deleted {deleted} Engine-added evaluator(s).")


def delete_project() -> None:
    from langsmith import Client

    ls_client = Client()

    print(f"\n[*] Deleting LangSmith project '{PROJECT_NAME}'...")
    try:
        ls_client.delete_project(project_name=PROJECT_NAME)
        print(f"  Deleted project '{PROJECT_NAME}'.")
    except Exception as e:
        if any(s in str(e).lower() for s in ("not found", "404")):
            print(f"  Project '{PROJECT_NAME}' not found.")
        else:
            print(f"  Project delete failed: {e}")

    print(f"\n[*] Deleting demo dataset...")
    for d in ls_client.list_datasets():
        if d.name == DATASET_NAME or d.name.startswith("pharma-") or d.name.startswith("Evaluator: pharma"):
            try:
                ls_client.delete_dataset(dataset_id=d.id)
                print(f"  Deleted dataset '{d.name}'.")
            except Exception as e:
                print(f"  Dataset delete failed for '{d.name}': {e}")

    print(f"\n[*] Deleting Context Hub repos (pharma-* sweep)...")
    api_key = os.environ.get("LANGSMITH_API_KEY", "")
    workspace_id = os.environ.get("LANGSMITH_WORKSPACE_ID", "")
    H = {"x-api-key": api_key}
    if workspace_id:
        H["X-Tenant-Id"] = workspace_id
    for repo_type, delete_fn in (("agent", ls_client.delete_agent), ("skill", ls_client.delete_skill)):
        r = requests.get(
            f"https://api.smith.langchain.com/v1/platform/hub/repos?repo_type={repo_type}",
            headers=H,
        )
        if r.status_code != 200:
            continue
        for repo in r.json().get("repos", []):
            handle = repo.get("repo_handle", "")
            if handle.startswith("pharma-") or handle in {
                "adverse-event-triage-skill",
                "ind-submission-checklist-skill",
                "clinical-trial-summary-skill",
            }:
                try:
                    delete_fn(handle)
                    print(f"  Deleted {repo_type} '{handle}'.")
                except Exception as e:
                    if not any(s in str(e).lower() for s in ("not found", "404")):
                        print(f"  {repo_type} delete failed for '{handle}': {e}")

    try:
        os.remove(".demo_state.json")
        print("  Removed stale .demo_state.json.")
    except FileNotFoundError:
        pass


def reset_main_to_baseline() -> None:
    print(f"\n[4/4] Resetting main branch to the 'baseline' tag...")

    result = subprocess.run(
        ["git", "remote", "get-url", "origin"],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        print("  Warning: could not determine origin remote. Skipping.")
        return

    fork_url = result.stdout.strip()
    if "github.com:" in fork_url:
        fork_repo = fork_url.split("github.com:")[1].removesuffix(".git")
    elif "github.com/" in fork_url:
        fork_repo = fork_url.split("github.com/")[1].removesuffix(".git")
    else:
        print(f"  Warning: unrecognised remote URL '{fork_url}'. Skipping.")
        return

    result = subprocess.run(
        ["gh", "api", f"repos/{fork_repo}/git/refs/tags/baseline", "--jq", ".object.sha"],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        print(f"  Warning: 'baseline' tag not found on '{fork_repo}'. Skipping.")
        return
    baseline_sha = result.stdout.strip()

    if baseline_sha:
        deref = subprocess.run(
            ["gh", "api", f"repos/{fork_repo}/git/tags/{baseline_sha}", "--jq", ".object.sha"],
            capture_output=True, text=True,
        )
        if deref.returncode == 0 and deref.stdout.strip():
            baseline_sha = deref.stdout.strip()

    result = subprocess.run(
        ["gh", "api", f"repos/{fork_repo}/git/refs/heads/main",
         "-X", "PATCH",
         "-f", f"sha={baseline_sha}",
         "-F", "force=true"],
        capture_output=True, text=True,
    )
    if result.returncode == 0:
        print(f"  Reset '{fork_repo}' main to baseline ({baseline_sha[:8]}).")
    else:
        print(f"  Warning: reset failed ({result.stderr.strip()}).")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--full",
        action="store_true",
        help="Also delete the LangSmith project. Re-run scripts.setup after.",
    )
    args = parser.parse_args()

    api_key = os.getenv("LANGSMITH_API_KEY")
    if not api_key:
        print("Error: LANGSMITH_API_KEY not set.")
        sys.exit(1)

    print(f"Cleaning up demo...")
    print(f"  Dataset:  {DATASET_NAME}")
    print(f"  Project:  {PROJECT_NAME}")
    if args.full:
        print(f"  Mode:     FULL (project will be deleted)")

    if args.full:
        delete_ci_experiments()
        delete_project()
    else:
        reset_dataset()
        delete_ci_experiments()
        delete_engine_evaluators(api_key)
    reset_main_to_baseline()

    if args.full:
        print(f"\nFull cleanup complete. Run `python -m scripts.setup` before the next demo.")
    else:
        print(f"\nCleanup complete. Ready for the next demo.")


if __name__ == "__main__":
    main()
