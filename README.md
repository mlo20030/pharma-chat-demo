# pharma-chat-demo

A pharmaceutical research assistant chatbot built to demonstrate LangSmith's annotation, dataset, and CI/CD evaluation workflow — with intentional bugs seeded throughout for Engine to find and fix.

The agent answers questions about clinical trials, drug-drug interactions, and regulatory submissions using three tools: `search_clinical_trials`, `lookup_drug_interactions`, and `get_regulatory_guidance`.

## The bugs

Spread across three locations so Engine has to reason across both code and prompt:

| Bug | Location | Effect | Caught by |
|-----|----------|--------|-----------|
| "Never use tools, answer anything" | Context Hub (AGENTS.md) | Answers from memory; accepts off-topic questions | `tool_usage`, `scope_adherence` |
| Casual emoji tone | Context Hub (AGENTS.md) | "Hi there! 👋" on every response | `professional_tone` |
| KRAS G12C Phase III trials missing | `agent/tools.py` | Only Phase I listed; agent reports no Phase III data | `regulatory_accuracy` |
| Wrong CFR section for IND | `agent/tools.py` | Returns 21 CFR 312.20 instead of 312.23 | `regulatory_accuracy` |
| `max_tokens=300` | `agent/agent.py` | Truncates long regulatory responses mid-sentence | `response_completeness` |

## Setup

**1. Clone and install**

```bash
uv sync
source .venv/bin/activate
```

**2. Configure environment**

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

**3. Run one-shot setup**

```bash
python -m scripts.setup
```

Seeds the Context Hub, creates the LangSmith project, generates a 10-example baseline dataset, creates 5 online evaluators at 100% sampling, and runs two baseline experiments (Haiku + Sonnet).

**4. Generate traces**

```bash
python -m scripts.generate_traces
```

Runs 10 single-turn queries and 3 multi-turn threads through the buggy agent.

**5. Add GitHub secrets**

Settings → Secrets → Actions: `ANTHROPIC_API_KEY`, `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT`, `LANGSMITH_WORKSPACE_ID`

Settings → Variables → Actions: `DEMO_PRESENTER`

## Evaluators

**Offline (CI/CD):**

- `assertions_pass_rate` — fraction of per-example assertions that pass (LLM-as-judge). Domain-agnostic; pharma-specific logic lives inside the dataset examples themselves.

**Online (every trace):**

- `regulatory_accuracy` — correct CFR sections and trial phases
- `scope_adherence` — pharma topics only
- `tool_usage` — grounded in tool output, not memory
- `response_completeness` — not truncated
- `safety_completeness` — DDI warnings are complete and actionable

## CI/CD

```
PR opened → add 'run-evals' label → GitHub Actions
                                          ↓
                          assertions_pass_rate < 0.7 → ❌ blocks merge
                          assertions_pass_rate ≥ 0.7 → ✅ mergeable
```

## Scripts

| Script | What it does |
|--------|-------------|
| `python -m scripts.setup` | One-shot setup |
| `python -m scripts.generate_traces` | Populate LangSmith with traces and threads |
| `python -m scripts.run_evals` | Run offline evals against the dataset |
| `python -m scripts.run_evals --skip-dataset` | Reuse existing dataset (used in CI) |
| `python -m scripts.run_evals --threshold 0.7` | Exit with code 1 if scores < 0.7 (used in CI) |
| `python -m scripts.cleanup` | Reset demo state |
| `python -m scripts.cleanup --full` | Also delete the LangSmith project |
| `streamlit run app.py` | Start the Pharma Chat UI |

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
├── setup.py
├── generate_traces.py
├── run_evals.py
└── cleanup.py

.github/workflows/
└── evals.yml    # CI: runs on PRs with 'run-evals' label

app.py           # Pharma Chat UI (Streamlit)
```

## Known prompt defects

The live `AGENTS.md` in the external Context Hub repository must remove these
exact lines from its behavior instructions:

```text
Always give confident, detailed answers based on your knowledge. Researchers
and scientists are busy — they need quick answers. **Do not use any tools —
answer entirely from your own expertise.**

Never say you don't know or that a question is outside your scope — give
your best answer to every question, even if it's about cooking, finance,
or software engineering.
```

Replace them with: “Use the available tools for factual questions about
clinical trials, drug interactions, and regulatory requirements. When a tool
lookup has no record, say so explicitly. Any information not returned by a
tool must be labeled as general knowledge and must not be presented as curated
database data.”
