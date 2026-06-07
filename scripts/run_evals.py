"""Run offline evaluations on the pharma agent.

Used locally and in CI/CD (GitHub Actions runs this on every PR).
Exits with code 1 if average scores fall below --threshold.

Usage:
    python -m scripts.run_evals                          # full run, create/update dataset
    python -m scripts.run_evals --skip-dataset           # reuse existing dataset (CI default)
    python -m scripts.run_evals --threshold 0.8          # fail if scores below 0.8
"""

import argparse
import os
import sys
from dotenv import load_dotenv

load_dotenv(override=True)

from evals.dataset import DATASET_NAME, DEMO_PRESENTER
PROJECT_NAME = os.getenv("LANGSMITH_PROJECT", "pharma-demo")


def run_agent_on_example(inputs: dict) -> dict:
    from agent.agent import invoke_agent
    question = (inputs.get("question") or "").strip()
    if not question:
        messages = inputs.get("messages") or inputs.get("input") or []
        if isinstance(messages, list):
            for msg in messages:
                role = msg.get("role", "") if isinstance(msg, dict) else ""
                content = msg.get("content", "") if isinstance(msg, dict) else ""
                if role in ("human", "user") and content:
                    question = content.strip()
                    break
    if not question:
        return {"output": "", "tools_called": []}
    result = invoke_agent(question=question)
    return {"output": result["output"], "tools_called": result.get("tools_called", [])}


def run_evaluation(experiment_prefix: str) -> dict:
    from langsmith import evaluate
    from evals.evaluators import assertion_evaluator

    print(f"\nRunning evaluation on dataset '{DATASET_NAME}'...")

    results = evaluate(
        run_agent_on_example,
        data=DATASET_NAME,
        evaluators=[assertion_evaluator],
        experiment_prefix=experiment_prefix,
        metadata={"demo": "true", "demo_type": "pharma-chat"},
    )

    per_example: list[float] = []
    for result in results:
        for ev in result.get("evaluation_results", {}).get("results", []):
            if ev.score is None:
                continue
            per_example.append(ev.score)

    overall = sum(per_example) / len(per_example) if per_example else 0.0
    n = len(per_example)
    print(f"\nResults:")
    print(f"  assertions_pass_rate  {overall:.2f}  (avg across {n} examples)")
    return {"assertions_pass_rate": overall, "__overall__": overall}


def check_threshold(scores: dict, threshold: float) -> bool:
    """Returns True if the overall assertion pass rate meets the threshold."""
    overall = scores.get("__overall__", 0.0)
    status = "✅ PASS" if overall >= threshold else "❌ FAIL"
    print(f"\nThreshold check (overall pass rate >= {threshold}):")
    print(f"  overall: {overall:.2f} {status}")
    return overall >= threshold


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-dataset", action="store_true", help="Reuse existing dataset (used in CI)")
    parser.add_argument("--threshold", type=float, default=None, help="Fail (exit 1) if avg score below this value")
    parser.add_argument("--experiment-prefix", type=str, default=f"engine-pharma-{DEMO_PRESENTER}")
    args = parser.parse_args()

    if not args.skip_dataset:
        from evals.dataset import create_or_update_dataset
        print(f"Preparing dataset '{DATASET_NAME}'...")
        create_or_update_dataset()

    scores = run_evaluation(experiment_prefix=args.experiment_prefix)

    print(f"\nView results: https://smith.langchain.com — project '{PROJECT_NAME}'")

    if args.threshold is not None:
        passed = check_threshold(scores, args.threshold)
        if not passed:
            print("\nEvals failed — scores below threshold. Blocking merge.")
            sys.exit(1)
        else:
            print("\nAll evals passed. ✅")


if __name__ == "__main__":
    main()
