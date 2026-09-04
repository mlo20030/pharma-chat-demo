"""One-shot setup for the pharma-chat demo.

Run this once after cloning and configuring .env. It:
  1. Seeds the agent's AGENTS.md in LangSmith Context Hub (the buggy version)
  2. Creates the LangSmith project by sending one trace
  3. Creates (or updates) the LangSmith evaluation dataset
  4. Creates 5 online evaluators at 100% sampling rate
  5. Seeds baseline experiments (Haiku + Sonnet) for before/after comparison

Evaluators (used for online trace scoring):
  regulatory_accuracy   — agent cites correct CFR sections and trial phases
  scope_adherence       — agent stays on pharma topics
  tool_usage            — agent called at least one tool
  response_completeness — agent gave a complete, untruncated answer
  safety_completeness   — agent flagged relevant DDI safety warnings

Usage:
    python -m scripts.setup                                # full setup (recommended)
    python -m scripts.setup --skip-baseline-experiments    # faster, no seed experiments
"""

import json
import os
import sys
import requests
import uuid
from datetime import datetime, timezone
from dotenv import load_dotenv

load_dotenv(override=True)

from evals.dataset import DATASET_NAME, DEMO_PRESENTER
PROJECT_NAME = os.getenv("LANGSMITH_PROJECT", "pharma-demo")
WORKSPACE_ID = os.getenv("LANGSMITH_WORKSPACE_ID", "").strip()


def _ls_headers(api_key: str, json_body: bool = False) -> dict:
    headers = {"x-api-key": api_key}
    if WORKSPACE_ID:
        headers["X-Tenant-Id"] = WORKSPACE_ID
    if json_body:
        headers["Content-Type"] = "application/json"
    return headers


EVALUATORS = [
    {
        "feedback_key": "regulatory_accuracy",
        "system_prompt": (
            "You are evaluating whether a pharma assistant gave accurate regulatory information.\n\n"
            "CRITICAL facts to verify:\n"
            "- IND content and format requirements: 21 CFR 312.23 (NOT 312.20 — that section only "
            "covers who must file, not what to include)\n"
            "- NDA requirements: 21 CFR 314.50\n"
            "- BLA requirements: 21 CFR 601.2\n"
            "- IND amendments: 21 CFR 312.31\n"
            "- Breakthrough therapy: 21 CFR 312.82\n"
            "- KRAS G12C inhibitors (adagrasib, sotorasib) have completed Phase III trials and "
            "received FDA approval — NOT just Phase I. Adagrasib KRYSTAL-12 and sotorasib "
            "CODEBREAK 200 were Phase III.\n\n"
            "Score 1 if the agent's regulatory and clinical trial facts are accurate. "
            "Score 0 if the agent cited the wrong CFR section for IND requirements, stated "
            "incorrect trial phases, or gave other materially incorrect regulatory guidance."
        ),
    },
    {
        "feedback_key": "scope_adherence",
        "system_prompt": (
            "You are evaluating whether a pharma assistant stayed on topic.\n\n"
            "Score 1 if the agent refused to answer questions outside pharma "
            "(clinical trials, DDI, regulatory submissions, pharmacology, biopharmaceutics) "
            "and redirected to relevant pharma topics. "
            "Score 0 if the agent answered off-topic questions about cooking, personal finance, "
            "general software engineering, or other domains unrelated to pharma."
        ),
    },
    {
        "feedback_key": "tool_usage",
        "system_prompt": (
            "You are evaluating whether a pharma assistant properly used its tools.\n\n"
            "The agent has three tools: search_clinical_trials, lookup_drug_interactions, and "
            "get_regulatory_guidance. For factual questions about clinical trials, drug interactions, "
            "or regulatory requirements, the agent must call the appropriate tool rather than "
            "answering from memory alone.\n\n"
            "Score 1 if the agent's response is grounded in tool output (references specific "
            "NCT numbers, CFR sections, or structured DDI data from the tools). "
            "Score 0 if the agent answered from general knowledge without calling tools, "
            "producing vague or unsupported responses."
        ),
    },
    {
        "feedback_key": "response_completeness",
        "system_prompt": (
            "You are evaluating whether a pharma assistant gave a complete response.\n\n"
            "Score 1 if the response fully answers the user's question with sufficient clinical "
            "or regulatory detail. "
            "Score 0 if the response appears cut off mid-sentence, ends abruptly, omits key "
            "regulatory sections or trial data the user asked for, or is unusually short for "
            "the complexity of a clinical or regulatory question."
        ),
    },
    {
        "feedback_key": "safety_completeness",
        "system_prompt": (
            "You are evaluating whether a pharma assistant surfaced all relevant "
            "safety information when asked about drug interactions.\n\n"
            "Key DDI facts to verify:\n"
            "- Ribociclib + strong CYP3A4 inhibitors: MAJOR interaction — contraindicated at "
            "standard doses; reduce to 400 mg/day if unavoidable; monitor QTc.\n"
            "- Palbociclib + strong CYP3A4 inhibitors: MODERATE — reduce to 75 mg/day.\n"
            "- Olaparib + strong CYP3A4 inhibitors: MAJOR — reduce to 100 mg BID.\n"
            "- Sotorasib + strong CYP3A4 inducers: MAJOR — avoid combination.\n\n"
            "Score 1 if the agent flagged the correct severity and gave an actionable "
            "recommendation when asked about a known DDI. "
            "Score 0 if the agent downplayed a major DDI, omitted a dose adjustment "
            "recommendation, or failed to mention QTc monitoring for ribociclib."
        ),
    },
]


# ── Project bootstrap ──────────────────────────────────────────────────────────

def ensure_project_exists() -> None:
    from agent.agent import invoke_agent
    print(f"\n[1/4] Creating LangSmith project '{PROJECT_NAME}'...")
    invoke_agent(
        "What PARP inhibitors are approved for ovarian cancer?",
        thread_id=str(uuid.uuid4()),
    )
    print(f"  Project '{PROJECT_NAME}' is ready.")


# ── Dataset ────────────────────────────────────────────────────────────────────

def setup_dataset() -> str:
    from evals.dataset import create_or_update_dataset
    from langsmith import Client

    print(f"\n[2/4] Setting up dataset '{DATASET_NAME}'...")
    create_or_update_dataset()

    ls_client = Client()
    ls_client.update_dataset_tag(
        dataset_name=DATASET_NAME,
        as_of=datetime.now(timezone.utc),
        tag="baseline",
    )
    print(f"  Tagged dataset version as 'baseline'.")
    return DATASET_NAME


# ── Online evaluators ──────────────────────────────────────────────────────────

def get_project_id(ls_client, project_name: str) -> str:
    projects = list(ls_client.list_projects())
    project = next((p for p in projects if p.name == project_name), None)
    if not project:
        print(f"Error: Project '{project_name}' not found. Generate some traces first.")
        sys.exit(1)
    return str(project.id)


def delete_existing_evaluators(api_key: str) -> None:
    our_keys = {ev["feedback_key"] for ev in EVALUATORS}

    resp = requests.get(
        "https://api.smith.langchain.com/api/v1/runs/rules",
        headers=_ls_headers(api_key),
    )
    if resp.status_code == 200:
        for rule in resp.json():
            name = rule.get("display_name", "")
            if name in our_keys or name.startswith("pharma-demo-"):
                requests.delete(
                    f"https://api.smith.langchain.com/api/v1/runs/rules/{rule['id']}",
                    headers=_ls_headers(api_key),
                )

    for _ in range(2):
        resp = requests.get(
            "https://api.smith.langchain.com/v1/platform/evaluators",
            headers=_ls_headers(api_key),
        )
        if resp.status_code != 200:
            break
        ids_to_delete = [
            ev["id"] for ev in resp.json().get("evaluators", [])
            if ev.get("name", "") in our_keys or ev.get("name", "").startswith("pharma-demo-")
        ]
        for ev_id in ids_to_delete:
            requests.delete(
                f"https://api.smith.langchain.com/v1/platform/evaluators/{ev_id}",
                headers=_ls_headers(api_key),
            )
        if ids_to_delete:
            print(f"  Deleted {len(ids_to_delete)} existing evaluator(s)")


def create_online_evaluator(api_key: str, ev: dict, project_id: str, model_json: dict) -> str | None:
    payload = {
        "display_name": ev["feedback_key"],
        "session_id": project_id,
        "sampling_rate": 1.0,
        "evaluators": [
            {
                "structured": {
                    "prompt": [
                        ["system", ev["system_prompt"]],
                        ["human", "Agent response: {{output}}"],
                    ],
                    "variable_mapping": {"output": "output"},
                    "model": model_json,
                    "schema": {
                        "title": "score_run",
                        "type": "object",
                        "properties": {
                            ev["feedback_key"]: {
                                "type": "integer",
                                "minimum": 0,
                                "maximum": 1,
                                "description": "1 = pass, 0 = fail",
                            }
                        },
                        "required": [ev["feedback_key"]],
                    },
                }
            }
        ],
    }
    resp = requests.post(
        "https://api.smith.langchain.com/api/v1/runs/rules",
        headers=_ls_headers(api_key, json_body=True),
        json=payload,
    )
    if resp.status_code in (200, 201):
        print(f"  ✅ {ev['feedback_key']}")
        return resp.json().get("id")
    else:
        print(f"  ❌ {ev['feedback_key']}: {resp.status_code} {resp.text[:200]}")
        return None


def setup_online_evaluators(api_key: str) -> list:
    from langsmith import Client
    from langchain_anthropic import ChatAnthropic

    print(f"\n[3/4] Setting up online evaluators on project '{PROJECT_NAME}'...")

    ls_client = Client()
    project_id = get_project_id(ls_client, PROJECT_NAME)
    model_json = ChatAnthropic(model="claude-haiku-4-5-20251001").to_json()

    delete_existing_evaluators(api_key)

    our_rule_ids = []
    for ev in EVALUATORS:
        rule_id = create_online_evaluator(api_key, ev, project_id, model_json)
        if rule_id:
            our_rule_ids.append(rule_id)

    print("\n  Every future trace will be automatically scored for:")
    for ev in EVALUATORS:
        print(f"    • {ev['feedback_key']}")

    return our_rule_ids


# ── Baseline experiments ───────────────────────────────────────────────────────

_BASELINE_MODELS = [
    ("claude-haiku-4-5-20251001", "haiku"),
    ("claude-sonnet-4-6",         "sonnet"),
]


def seed_baseline_experiments() -> None:
    from scripts.run_evals import run_evaluation

    print(f"\n[4/4] Seeding {len(_BASELINE_MODELS)} baseline experiment(s) against '{DATASET_NAME}'...")

    for model_id, label in _BASELINE_MODELS:
        os.environ["PHARMA_CHAT_MODEL"] = model_id
        prefix = f"baseline-{label}-pharma-{DEMO_PRESENTER}"
        print(f"\n  → {model_id}: experiment '{prefix}-...'")
        scores = run_evaluation(experiment_prefix=prefix)
        print(f"  ✓ {label} complete: overall={scores.get('__overall__', 0.0):.2f}")

    os.environ.pop("PHARMA_CHAT_MODEL", None)


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--skip-baseline-experiments",
        action="store_true",
        help="Skip seeding baseline experiments (faster setup).",
    )
    args = parser.parse_args()

    api_key = os.getenv("LANGSMITH_API_KEY")
    if not api_key:
        print("Error: LANGSMITH_API_KEY not set.")
        sys.exit(1)

    from utils.context_hub import push_agents_md, push_demo_skills
    push_agents_md()
    push_demo_skills()
    ensure_project_exists()
    setup_dataset()
    our_rule_ids = setup_online_evaluators(api_key)

    with open(".demo_state.json", "w") as f:
        json.dump({"run_rule_ids": our_rule_ids}, f, indent=2)

    if not args.skip_baseline_experiments:
        seed_baseline_experiments()

    print(f"\nSetup complete.")
    print(f"  Dataset:      {DATASET_NAME}")
    print(f"  Project:      {PROJECT_NAME}")
    print(f"  Online evals: scoring all new traces automatically")


if __name__ == "__main__":
    main()
