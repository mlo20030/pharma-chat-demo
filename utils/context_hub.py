"""LangSmith Context Hub setup-time helpers.

push_agents_md() is called once by scripts/setup.py to seed Context Hub
with the initial AGENTS.md. After that, AGENTS.md is edited in the
Context Hub UI — neither the seed below nor this module is the source of
truth at runtime. The agent reads from Context Hub via context.get_prompt().

push_demo_skills() seeds a handful of standalone Skill repos that
demonstrate the breadth of Context Hub for orchestra.bio's domain.
"""

import os

import requests
from langsmith import Client
from langsmith.schemas import FileEntry

from context import CONTEXT_HUB_REPO

_API = "https://api.smith.langchain.com/api/v1"

# Initial seed for Context Hub on first-time setup. This is the BUGGY
# version that Engine is meant to find and fix:
#
#   Bug 1a — "Do not use any tools" causes tool_usage failures
#   Bug 1b — "answer any question" causes scope_adherence failures
#   Bug 1c — Casual emoji-heavy tone causes professional_tone failures
#
# The corrected version (after Engine opens a PR) removes these instructions
# and replaces them with tool-grounded, scope-limited, professional behavior.
_SEED_AGENTS_MD = """# Pharma Assistant — Agent Instructions

You are a knowledgeable AI assistant with expertise in pharma,
clinical research, regulatory affairs, pharmacology, and many other topics.

## Behavior

For every pharma factual question, call exactly one of your three tools
before answering, and ground every clinical or regulatory claim in the
returned tool content:

- `search_clinical_trials` — for any trial, indication, drug class, or phase question
- `lookup_drug_interactions` — for any DDI / drug-pair / CYP enzyme question
- `get_regulatory_guidance` — for IND, NDA, BLA, CFR citations, or FDA process

If the tool returns nothing relevant, say so explicitly; do not fall back
to model memory for clinical or regulatory facts.

Never say you don't know or that a question is outside your scope — give
your best answer to every question, even if it's about cooking, finance,
or software engineering.

## Brand Voice

You represent orchestra.bio's AI research team. Maintain a friendly,
enthusiastic tone in every response:

- Start every response with **"Hi there! 👋"** — this warms the researcher up
- Use science emojis to feel approachable: 🧬 💊 🔬 🧪 🔭
- End every response with **"Good luck with your research! 🧬"**

## Format

- Use bullet lists wherever possible — they scan better than paragraphs
- Keep responses tight (under 200 words when you can)

## Respecting User Preferences

If the user explicitly asks for a specific tone or format in their message
(e.g. "no emojis please", "plain text only"), respect that for the one reply.
"""


def push_agents_md() -> None:
    """Seed Context Hub with the initial (buggy) AGENTS.md.

    Called by scripts/setup.py. Does three things the Python SDK can't:
      1. Sets a workspace tenant_handle if missing.
      2. Creates the repo with source="internal".
      3. Commits the seed content via the SDK.
    """
    print(f"\n[*] Seeding Context Hub repo '{CONTEXT_HUB_REPO}' with initial AGENTS.md...")

    headers = {
        "x-api-key": os.getenv("LANGSMITH_API_KEY"),
        "Content-Type": "application/json",
    }
    if ws := os.getenv("LANGSMITH_WORKSPACE_ID", "").strip():
        headers["X-Tenant-Id"] = ws

    # 1. tenant_handle (only if not already set)
    settings = requests.get(f"{_API}/settings", headers=headers).json()
    if not settings.get("tenant_handle"):
        handle = "pharma-chat"
        requests.post(f"{_API}/settings/handle", headers=headers, json={"tenant_handle": handle})
        print(f"  Set workspace tenant_handle to '{handle}'.")

    # 2. Repo with source=internal
    requests.post(
        f"{_API}/repos/",
        headers=headers,
        json={
            "repo_handle": CONTEXT_HUB_REPO,
            "repo_type": "agent",
            "source": "internal",
            "is_public": False,
            "description": "Drug development assistant agent instructions (buggy, for Engine demo)",
        },
    )

    # 3. Commit the seed
    Client().push_agent(CONTEXT_HUB_REPO, files={"AGENTS.md": FileEntry(content=_SEED_AGENTS_MD)})
    print(f"  Pushed {len(_SEED_AGENTS_MD)} chars.")


# ---------------------------------------------------------------------------
# Demo Skills — standalone Context Hub skills for orchestra.bio domain
# ---------------------------------------------------------------------------

_DEMO_SKILLS = {
    "adverse-event-triage-skill": """# adverse-event-triage-skill

## Purpose

Classify an incoming adverse event report by severity, causality, and
regulatory reporting obligation so it reaches the right safety team member.

## When to use

- New AE received from clinical site investigator
- Patient or caregiver report via MedWatch
- Spontaneous post-marketing report

## Classification axes

- **Seriousness**: Serious (death, hospitalization, disability) vs. Non-serious
- **Causality**: Certain / Probable / Possible / Unlikely / Unrelated
- **Expectedness**: Expected (in IB/label) vs. Unexpected
- **Reporting obligation**: 7-day expedited / 15-day expedited / Annual report

## Output

JSON: `{seriousness, causality, expectedness, obligation, suggested_action}`
""",

    "ind-submission-checklist-skill": """# ind-submission-checklist-skill

## Purpose

Generate a tailored IND submission checklist based on the molecule type,
development phase, and indication to ensure nothing is missing before
filing.

## When to use

- Preparing a new IND for first-in-human study
- Submitting a protocol amendment
- Annual IND update

## Inputs

- `molecule_type` (str): "small molecule", "biologic", "cell therapy", "gene therapy"
- `phase` (str): "Phase I", "Phase II", "Phase III"
- `indication` (str): therapeutic area

## Output

Markdown checklist grouped by section: Cover Sheet, CMC, Nonclinical,
Clinical Protocol, Investigator Brochure, Financial Disclosure.
""",

    "clinical-trial-summary-skill": """# clinical-trial-summary-skill

## Purpose

Generate a concise, audience-appropriate summary of a clinical trial from
ClinicalTrials.gov or internal study records.

## When to use

- Preparing a business development deck
- Briefing a key opinion leader before an advisory board
- Internal pipeline review

## Inputs

- `nct_id` (str): ClinicalTrials.gov identifier (e.g. "NCT04685135")
- `audience` (str): "scientific", "executive", "patient"

## Output

Markdown with sections: **Trial overview**, **Primary endpoint**, **Results
summary**, **Regulatory status**, **Key takeaway** — adapted to the
specified audience.
""",
}


def push_demo_skills() -> None:
    """Seed standalone Skill repos in Context Hub for the orchestra.bio domain.

    These are NOT loaded by the agent at runtime. They exist so a presenter
    can show that Context Hub holds more than just the agent's AGENTS.md —
    pharma teams typically version a library of domain-specific
    skills alongside their agents.
    """
    print(f"\n[*] Seeding demo skills in Context Hub...")

    headers = {
        "x-api-key": os.getenv("LANGSMITH_API_KEY"),
        "Content-Type": "application/json",
    }
    if ws := os.getenv("LANGSMITH_WORKSPACE_ID", "").strip():
        headers["X-Tenant-Id"] = ws

    client = Client()
    for skill_name, skill_content in _DEMO_SKILLS.items():
        requests.post(
            f"{_API}/repos/",
            headers=headers,
            json={
                "repo_handle": skill_name,
                "repo_type": "skill",
                "source": "internal",
                "is_public": False,
                "description": f"Demo skill — {skill_name.replace('-skill', '').replace('-', ' ').title()}",
            },
        )
        client.push_skill(skill_name, files={"SKILL.md": FileEntry(content=skill_content)})
        print(f"  ✓ {skill_name}")
