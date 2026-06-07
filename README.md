# pharma-chat

A pharmaceutical research assistant chatbot with intentional bugs, built to demonstrate the LangSmith annotation → dataset → CI/CD workflow for orchestra.bio. The agent answers questions about clinical trials, drug-drug interactions, and regulatory submissions using three tools: `search_clinical_trials`, `lookup_drug_interactions`, and `get_regulatory_guidance`.

## What this demos

1. **Sample agent runs from prod/non-prod** — traces land in LangSmith tagged by environment
2. **Domain expert annotation** — pharmacologists and regulatory affairs specialists review traces at trace and span level in the Annotation Queue; they redact sensitive information (internal compound IDs, IND numbers, PI names) inline before adding to dataset
3. **Labeled data → eval dataset** — approved traces become examples in a versioned LangSmith dataset; each example carries domain-expert-authored `assertions` that define what "correct" means
4. **CI/CD gate** — every PR runs `assertions_pass_rate` against the dataset; scores below 0.7 block merge

## The bugs

Spread across three locations so Engine has to reason across code and prompt:

| Bug | Location | Effect | Caught by |
|-----|----------|--------|-----------|
| "Never use tools, answer anything" | Context Hub (`pharma-agent-{PRESENTER}` / AGENTS.md) | Answers from memory; accepts off-topic questions | `tool_usage`, `scope_adherence` |
| Casual emoji tone | Context Hub (AGENTS.md) | "Hi there! 👋" / "Good luck with your research! 🧬" on every response | `professional_tone` (online) |
| KRAS G12C Phase III trials missing | `agent/tools.py` | Only Phase I trials listed; agent incorrectly reports no Phase III KRAS G12C data | `regulatory_accuracy` |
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

Runs 10 single-turn queries and 3 multi-turn threads through the buggy agent.

**6. Add GitHub secrets** (for CI/CD)

Settings → Secrets → Actions: `ANTHROPIC_API_KEY`, `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT`, `LANGSMITH_WORKSPACE_ID`
Settings → Variables → Actions: `DEMO_PRESENTER`

## Demo flow

### The annotation workflow (the main story)

1. **Show traces in LangSmith** — filter by `env:prod` tag, open a trace
2. **Add to Annotation Queue** — select a batch of traces → "Add to Annotation Queue"
3. **Domain expert review** — open the queue; show trace-level and span-level annotation
   - Pharmacologist scores a DDI response: `safety_completeness` = 0 (missed CYP3A4 dose adjustment)
   - Redacts sensitive text inline: removes internal compound ID `ORC-4291` from inputs
   - Adds to dataset with a new assertion: `must_recommend_dose_reduction_for_ribociclib_cyp3a4`
4. **Dataset version** — show the dataset now has an expert-added example alongside seed examples
5. **CI/CD** — open a PR → add `run-evals` label → GitHub Actions runs `assertions_pass_rate`
6. **Before/after** — compare baseline experiment scores vs. after Engine's fix

### Running the chat UI
```bash
streamlit run app.py
```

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
- `assertions_pass_rate` — fraction of per-example assertions that pass (LLM-as-judge). Same evaluator as `chat-langchain-lite` — fully domain-agnostic. Only the assertions *inside each dataset example* are pharma-specific.

**Online (every trace):**
- `regulatory_accuracy` — correct CFR sections and trial phases
- `scope_adherence` — pharmaelopment topics only
- `tool_usage` — grounded in tool output, not memory
- `response_completeness` — not truncated
- `safety_completeness` — DDI warnings complete and actionable

## Sensitive data handling

Redaction happens **in the Annotation Queue UI** before traces are added to the dataset. Reviewers edit the trace inputs/outputs inline to remove:
- Internal compound IDs (e.g. `ORC-4291`)
- IND/NDA application numbers not yet public
- Investigator names and institutional affiliations
- Proprietary formulation or dosing data

No redaction code is needed — the queue UI handles this.

## CI/CD

```
PR opened → add 'run-evals' label → GitHub Actions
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
└── evals.yml    # CI: runs on PRs with 'run-evals' label

app.py           # Pharma Chat UI (Streamlit)
```
# CI test
