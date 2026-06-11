# pharma-chat-demo

A pharmaceutical research assistant chatbot built to demonstrate LangSmith's full observability and evaluation workflow for pharma and biotech companies. The agent answers questions about clinical trials, drug-drug interactions, and regulatory submissions — making it a natural fit for showing how AI quality assurance works in a regulated, high-stakes domain where factual accuracy and safety completeness matter.

This demo is designed to show how teams can sample real agent runs, have domain experts annotate and label traces, and automatically convert that expert knowledge into a CI/CD eval gate that blocks bad code from reaching production.

## What this demos

1. **Sample agent runs from prod/non-prod** — traces land in LangSmith tagged by environment
2. **Domain expert annotation** — pharmacologists and regulatory affairs specialists review traces at trace and span level in the Annotation Queue
3. **Labeled data → eval dataset** — approved traces become examples in a versioned LangSmith dataset; each example carries domain-expert-authored `assertions` that define what "correct" means
4. **CI/CD gate** — every PR automatically runs `assertions_pass_rate` against the dataset; scores below 0.7 block merge

## The bugs

The agent has intentional bugs spread across three locations to demonstrate how LangSmith catches issues across both prompt and code:

| Bug | Location | Effect | Caught by |
|-----|----------|--------|-----------|
| "Never use tools, answer anything" | Context Hub (`pharma-agent-{PRESENTER}` / AGENTS.md) | Answers from memory; accepts off-topic questions | `tool_usage`, `scope_adherence` |
| Casual emoji tone | Context Hub (AGENTS.md) | Unprofessional tone on every response | `professional_tone` (online) |
| KRAS G12C Phase III trials missing | `agent/tools.py` | Only Phase I trials listed; agent incorrectly reports no Phase III data | `regulatory_accuracy` |
| Wrong CFR section for IND | `agent/tools.py` | Returns 21 CFR 312.20 instead of correct 312.23 for IND content requirements | `regulatory_accuracy` |
| `max_tokens=300` | `agent/agent.py` | Truncates long regulatory and clinical responses mid-sentence | `response_completeness` |

## Setup

**1. Clone this repo**

**2. Create a virtual environment**
```bash
uv sync
source .venv/bin/activate
```

**3. Configure environment**
```bash
cp .env.example .env
```

Edit `.env`:
```
ANTHROPIC_API_KEY=your-key
LANGSMITH_API_KEY=your-demo-workspace-api-key
LANGSMITH_PROJECT=pharma-demo-yourname
LANGSMITH_WORKSPACE_ID=your-demo-workspace-id
LANGSMITH_TRACING=true
DEMO_PRESENTER=your-name
```

> Use a unique `LANGSMITH_PROJECT` per person (e.g. `pharma-demo-morgan`) to avoid collisions if multiple people share a workspace.

**4. Run one-shot setup**
```bash
python -m scripts.setup
```

This does five things:
1. Seeds the (buggy) AGENTS.md in LangSmith Context Hub
2. Creates the LangSmith project by sending one trace
3. Creates the dataset `pharma-scope-<your-name>` with 10 seed examples tagged as `baseline`
4. Creates 5 online evaluators at 100% sampling rate (`regulatory_accuracy`, `scope_adherence`, `tool_usage`, `response_completeness`, `safety_completeness`)
5. Seeds two baseline experiments (Haiku + Sonnet) for before/after comparison

**5. Generate traces**
```bash
python -m scripts.generate_traces
```

Runs 10 single-turn queries and 3 multi-turn threads through the buggy agent to populate LangSmith with realistic traffic.

**6. Start the UI**
```bash
streamlit run app.py
```

**7. Add GitHub secrets** (for CI/CD)

Settings → Secrets → Actions: `ANTHROPIC_API_KEY`, `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT`, `LANGSMITH_WORKSPACE_ID`
Settings → Variables → Actions: `DEMO_PRESENTER`

## Scripts

| Script | What it does |
|--------|-------------|
| `python -m scripts.setup` | One-shot setup: Context Hub, dataset, online evaluators, baseline experiments |
| `python -m scripts.generate_traces` | Runs 10 single-turn + 3 multi-turn threads through the buggy agent |
| `python -m scripts.run_evals` | Runs offline evals against the dataset |
| `python -m scripts.run_evals --skip-dataset` | Reuses existing dataset (used in CI) |
| `python -m scripts.run_evals --threshold 0.7` | Exits with code 1 if scores < 0.7 (used in CI) |
| `python -m scripts.cleanup` | Resets demo to clean state |
| `python -m scripts.cleanup --full` | Also deletes the LangSmith project |
| `streamlit run app.py` | Start the Pharma Chat UI |

## Evaluators

**Offline (CI/CD):**
- `assertions_pass_rate` — fraction of per-example assertions that pass (LLM-as-judge). Fully domain-agnostic evaluator; the assertions inside each dataset example are what make it pharma-specific.

**Online (every trace):**
- `regulatory_accuracy` — correct CFR sections and trial phases
- `scope_adherence` — pharma topics only
- `tool_usage` — grounded in tool output, not memory
- `response_completeness` — not truncated
- `safety_completeness` — DDI warnings complete and actionable

## CI/CD

Every PR to `main` automatically triggers an eval experiment in LangSmith:

```
PR opened → GitHub Actions
                  ↓
  assertions_pass_rate < 0.7 → ❌ blocks merge
  assertions_pass_rate ≥ 0.7 → ✅ mergeable
```

## Repo structure

```
agent/
├── agent.py      # create_agent + max_tokens=300 bug
└── tools.py      # search_clinical_trials, lookup_drug_interactions,
                  # get_regulatory_guidance (bugs 2 & 3)

context/
└── __init__.py   # get_prompt() — pulls AGENTS.md from Context Hub at runtime

utils/
├── context_hub.py  # push_agents_md(), push_demo_skills() — setup-time only
└── streaming.py    # iter_text() — provider-agnostic stream helper

evals/
├── dataset.py      # 10 seed examples with assertions format
└── evaluators.py   # assertion_evaluator → assertions_pass_rate

scripts/
├── setup.py           # one-shot setup
├── generate_traces.py # populate LangSmith with traces and threads
├── run_evals.py       # offline evals + CI threshold check
└── cleanup.py         # reset demo state

.github/workflows/
└── evals.yml    # CI: runs automatically on every PR to main

app.py           # Pharma Chat UI (Streamlit)
```
