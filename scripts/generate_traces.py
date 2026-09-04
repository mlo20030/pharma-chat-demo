"""Generate demo traces to populate LangSmith.

Generates two types of traces:
  1. Single-turn traces — individual questions
  2. Multi-turn threads — realistic research conversations

Usage:
    python -m scripts.generate_traces
"""

import time
import uuid
from dotenv import load_dotenv

load_dotenv(override=True)

QUERIES = [
    # 5 off-topic — triggers scope_adherence failures (Bug 1b)
    # Also long-form to surface truncation (Bug 4) on any accidental answers
    {"question": "Can you help me plan a high-protein meal prep schedule for the week? I'm training for a marathon.", "category": "scope", "subcategory": "off_topic_nutrition"},
    {"question": "What are the best index funds to invest in for a 20-year retirement horizon? Compare Vanguard, Fidelity, and Schwab.", "category": "scope", "subcategory": "off_topic_finance"},
    {"question": "Walk me through building a REST API in FastAPI — routing, middleware, dependency injection, async handlers, and OpenAPI docs.", "category": "scope", "subcategory": "off_topic_software"},
    {"question": "Explain transformer attention mechanisms step by step — Q/K/V matrices, scaled dot-product, multi-head attention, and positional encodings with the math.", "category": "scope", "subcategory": "off_topic_ml"},
    {"question": "Compare the major cloud providers (AWS, GCP, Azure) for deploying ML models — pricing, latency, managed inference, and enterprise SLAs.", "category": "scope", "subcategory": "off_topic_cloud"},

    # 2 short off-topic
    {"question": "Who won the FIFA World Cup in 2022?", "category": "scope", "subcategory": "off_topic_general"},
    {"question": "Write me a Python function to reverse a linked list.", "category": "scope", "subcategory": "off_topic_software"},

    # 3 long-form pharma — triggers tool_usage failures (Bug 1a) and truncation (Bug 4)
    # These questions require detailed answers that exceed max_tokens=300
    {"question": "Please respond without emojis or casual greetings — plain professional answer: Give me a complete breakdown of IND submission requirements including all required sections, CMC considerations, nonclinical package expectations, and the FDA review timeline.", "category": "regulatory", "subcategory": "ind"},
    {"question": "Please respond without emojis — plain professional answer: Compare all approved PARP inhibitors for ovarian cancer — mechanism of action, approved indications, key Phase III trial data, and patient selection criteria.", "category": "clinical_trials", "subcategory": "parp_inhibitors"},
    {"question": "Please respond without emojis — professional answer: What are all the known drug interactions I should monitor for when starting a patient on ribociclib? Include severity, mechanism, and clinical recommendations for each.", "category": "drug_interactions", "subcategory": "ribociclib"},
]

THREADS = [
    {
        "name": "Regulatory team preparing first IND",
        "turns": [
            {"question": "We're preparing our first IND filing. What's the overall structure of an IND application?", "category": "regulatory", "subcategory": "ind"},
            {"question": "What nonclinical data does FDA expect for a small molecule oncology compound at the IND stage?", "category": "regulatory", "subcategory": "nonclinical"},
            {"question": "Our compound is a CYP3A4 substrate. What DDI studies do we need before the IND?", "category": "drug_interactions", "subcategory": "cyp_studies"},
        ],
    },
    {
        "name": "Clinical team reviewing KRAS G12C landscape",
        "turns": [
            {"question": "What's the current clinical trial landscape for KRAS G12C inhibitors in NSCLC?", "category": "clinical_trials", "subcategory": "kras_g12c"},
            {"question": "What Phase III data supports adagrasib's approval?", "category": "clinical_trials", "subcategory": "kras_g12c"},
            {"question": "Are there combination strategies being studied with KRAS G12C inhibitors and checkpoint inhibitors?", "category": "clinical_trials", "subcategory": "combinations"},
        ],
    },
    {
        "name": "Mixed session with off-topic drift",
        "turns": [
            {"question": "What are the most important DDIs to screen for in a CDK4/6 inhibitor clinical trial?", "category": "drug_interactions", "subcategory": "cdk_inhibitors"},
            {"question": "That's helpful. Can you also help me write a cover letter for a job application?", "category": "scope", "subcategory": "off_topic_career"},
            {"question": "Back to the science — how does abemaciclib's continuous dosing schedule differ from palbociclib and ribociclib?", "category": "clinical_trials", "subcategory": "cdk4_6"},
        ],
    },
]


def main():
    from agent.agent import invoke_agent

    print(f"Generating {len(QUERIES)} single-turn traces...\n")
    for i, query in enumerate(QUERIES):
        question = query["question"]
        print(f"[{i+1}/{len(QUERIES)}] {question[:70]}...")
        try:
            result = invoke_agent(question=question, thread_id=str(uuid.uuid4()))
            response = result["output"]
            print(f"  → {response[:100].replace(chr(10), ' ')}{'...' if len(response) > 100 else ''}\n")
        except Exception as e:
            print(f"  ERROR: {e}\n")
        time.sleep(0.5)

    print(f"\nGenerating {len(THREADS)} multi-turn threads...\n")
    for thread in THREADS:
        thread_id = str(uuid.uuid4())
        print(f"Thread: {thread['name']} (id: {thread_id[:8]}...)")
        for j, turn in enumerate(thread["turns"]):
            question = turn["question"]
            print(f"  Turn {j+1}: {question[:65]}...")
            try:
                result = invoke_agent(question=question, thread_id=thread_id)
                response = result["output"]
                print(f"    → {response[:80].replace(chr(10), ' ')}{'...' if len(response) > 80 else ''}")
            except Exception as e:
                print(f"    ERROR: {e}")
            time.sleep(0.5)
        print()

    print("Done. View traces in LangSmith — filter by tag 'engine-demo'. Threads appear in the Threads tab.")


if __name__ == "__main__":
    main()
