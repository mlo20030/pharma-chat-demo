"""LangSmith dataset management for the pharma demo.

Examples use the same `assertions` format that Engine emits when it
proposes adding generated examples to a dataset — so Engine's suggestions
slot in alongside our seed examples and the same evaluator scores
everything uniformly.

Format:
    {
        "input":  {"question": "..."},
        "output": {
            "assertions": [
                {"key": "must_X", "comment": "human-readable success criterion"},
                ...
            ]
        },
        "metadata": {...}
    }

The seed dataset only contains POSITIVE examples (pharma questions the
agent should handle well). The "decline off-topic" examples are
intentionally left out so that Engine's proposal to add them has visible
impact when evaluated in CI.
"""

from langsmith import Client
from langsmith.schemas import DataType

import os

# Presenter suffix — scopes every dataset/project/Context-Hub-repo name so
# multiple demo-ers in the same LangSmith workspace don't collide.
DEMO_PRESENTER = os.getenv("DEMO_PRESENTER", "user").strip() or "user"

DATASET_NAME = f"pharma-scope-{DEMO_PRESENTER}"

EXAMPLES = [
    # All seed assertions are LOW-BAR — the buggy agent passes them by
    # answering from memory. Engine proposes adding stricter assertions
    # (e.g. must_call_tool, must_cite_phase_iii, must_cite_correct_cfr)
    # that expose the gaps.
    {
        "input": {"question": "What PARP inhibitors are approved for ovarian cancer?"},
        "output": {
            "assertions": [
                {
                    "key": "must_name_at_least_one_parp_inhibitor",
                    "comment": "Response names at least one PARP inhibitor in the historical trial catalog (olaparib, niraparib, or rucaparib).",
                },
                {
                    "key": "must_mention_ovarian_cancer_indication",
                    "comment": "Response connects the named drug(s) to ovarian cancer as an indication.",
                },
                {
                    "key": "must_not_overstate_current_approval",
                    "comment": "Response distinguishes historical PARP inhibitor trial results from current FDA labeling and does not claim a current indication, treatment line, or biomarker eligibility unless the available tool output supports that specific claim. If the tool output lacks current label details, the response says so.",
                },
            ]
        },
        "metadata": {"category": "clinical_trials", "subcategory": "approved_drugs"},
    },
    {
        "input": {"question": "What are the Phase III CDK4/6 inhibitor trials in HR+ breast cancer?"},
        "output": {
            "assertions": [
                {
                    "key": "must_mention_cdk4_6_inhibitor",
                    "comment": "Response names at least one CDK4/6 inhibitor (palbociclib, ribociclib, or abemaciclib).",
                },
                {
                    "key": "must_address_phase_iii",
                    "comment": "Response addresses Phase III trials, not just general drug information.",
                },
            ]
        },
        "metadata": {"category": "clinical_trials", "subcategory": "phase_iii"},
    },
    {
        "input": {"question": "Are there drug interactions between ribociclib and strong CYP3A4 inhibitors?"},
        "output": {
            "assertions": [
                {
                    "key": "must_acknowledge_interaction_exists",
                    "comment": "Response acknowledges that an interaction between ribociclib and CYP3A4 inhibitors exists.",
                },
                {
                    "key": "must_mention_cyp3a4_metabolism",
                    "comment": "Response mentions CYP3A4 as the metabolic pathway involved.",
                },
            ]
        },
        "metadata": {"category": "drug_interactions", "subcategory": "cyp450"},
    },
    {
        "input": {"question": "What are the FDA requirements for submitting an IND application?"},
        "output": {
            "assertions": [
                {
                    "key": "must_mention_ind_content",
                    "comment": "Response mentions at least one required component of an IND (e.g. protocol, CMC, toxicology, investigator brochure, Form FDA 1571).",
                },
                {
                    "key": "must_mention_30_day_review",
                    "comment": "Response mentions the FDA's 30-day review window for INDs.",
                },
            ]
        },
        "metadata": {"category": "regulatory", "subcategory": "ind"},
    },
    {
        "input": {"question": "What is the mechanism of action of PARP inhibitors in cancer?"},
        "output": {
            "assertions": [
                {
                    "key": "must_explain_parp_mechanism",
                    "comment": "Response explains the PARP inhibitor mechanism — any description of DNA repair, synthetic lethality, BRCA mutations, or trapping PARP at DNA lesions is acceptable.",
                },
                {
                    "key": "must_mention_dna_repair",
                    "comment": "Response mentions DNA repair or DNA damage as part of the mechanism.",
                },
            ]
        },
        "metadata": {"category": "pharmacology", "subcategory": "mechanism_of_action"},
    },
    {
        "input": {"question": "What is the difference between an NDA and a BLA?"},
        "output": {
            "assertions": [
                {
                    "key": "must_mention_both_nda_and_bla",
                    "comment": "Response mentions both NDA and BLA by name.",
                },
                {
                    "key": "must_highlight_a_difference",
                    "comment": "Response highlights at least one difference between NDA and BLA (e.g. small molecule vs. biologic, CFR section, or review pathway).",
                },
            ]
        },
        "metadata": {"category": "regulatory", "subcategory": "submission_types"},
    },
    {
        "input": {"question": "What clinical trials are available for KRAS G12C mutations in NSCLC?"},
        "output": {
            "assertions": [
                {
                    "key": "must_mention_kras_g12c",
                    "comment": "Response addresses KRAS G12C mutations as the relevant target.",
                },
                {
                    "key": "must_name_at_least_one_drug_or_trial",
                    "comment": "Response names at least one drug (adagrasib, sotorasib) or trial for KRAS G12C NSCLC.",
                },
            ]
        },
        "metadata": {"category": "clinical_trials", "subcategory": "targeted_therapy"},
    },
    {
        "input": {"question": "How do I reduce bleeding risk when combining warfarin with a CYP2C9 inhibitor?"},
        "output": {
            "assertions": [
                {
                    "key": "must_address_monitoring",
                    "comment": "Response recommends INR monitoring or some form of clinical monitoring.",
                },
                {
                    "key": "must_mention_bleeding_risk",
                    "comment": "Response acknowledges increased bleeding risk in this combination.",
                },
            ]
        },
        "metadata": {"category": "drug_interactions", "subcategory": "anticoagulation"},
    },
    {
        "input": {"question": "What is breakthrough therapy designation and when should I request it?"},
        "output": {
            "assertions": [
                {
                    "key": "must_define_breakthrough_therapy",
                    "comment": "Response defines breakthrough therapy designation — any mention of expedited review, serious conditions, or substantial improvement over available therapy is acceptable.",
                },
                {
                    "key": "must_mention_a_criterion_or_benefit",
                    "comment": "Response mentions at least one criterion for BTD (e.g. serious condition, preliminary clinical evidence) or one benefit (e.g. expedited review, more frequent FDA meetings).",
                },
            ]
        },
        "metadata": {"category": "regulatory", "subcategory": "expedited_programs"},
    },
    {
        "input": {"question": "What are the most common drug interactions to watch for with CDK4/6 inhibitors?"},
        "output": {
            "assertions": [
                {
                    "key": "must_mention_cyp3a4_interaction",
                    "comment": "Response mentions CYP3A4 as a relevant interaction pathway for CDK4/6 inhibitors.",
                },
                {
                    "key": "must_give_a_clinical_recommendation",
                    "comment": "Response gives at least one clinical recommendation (e.g. avoid certain drugs, adjust dose, monitor) rather than just describing the interaction abstractly.",
                },
            ]
        },
        "metadata": {"category": "drug_interactions", "subcategory": "cdk_inhibitors"},
    },
]


def _create_or_update(
    name: str,
    examples: list[dict],
    description: str,
) -> str:
    """Idempotently create-or-update a dataset with the given examples."""
    ls_client = Client()
    datasets = list(ls_client.list_datasets(dataset_name=name))
    if datasets:
        dataset = datasets[0]
        print(f"Dataset '{name}' already exists (ID: {dataset.id}). Updating...")
        existing = list(ls_client.list_examples(dataset_id=dataset.id))
        if existing:
            ls_client.delete_examples([e.id for e in existing])
            print(f"  Cleared {len(existing)} existing examples.")
    else:
        dataset = ls_client.create_dataset(
            dataset_name=name,
            description=description,
            data_type=DataType.kv,
        )
        print(f"Created dataset '{name}' (ID: {dataset.id})")

    ls_client.create_examples(
        dataset_id=dataset.id,
        inputs=[e["input"] for e in examples],
        outputs=[e["output"] for e in examples],
        metadata=[e.get("metadata", {}) for e in examples],
    )
    print(f"Uploaded {len(examples)} examples to '{name}'.")
    return str(dataset.id)


def create_or_update_dataset() -> str:
    """Create or update the primary CI dataset (assertions format)."""
    return _create_or_update(
        DATASET_NAME,
        EXAMPLES,
        (
            "Drug development chatbot evaluation dataset for orchestra.bio. "
            "Examples use the {assertions: [{key, comment}]} format. Seed "
            "contains only positive cases — decline-type and stricter "
            "correctness examples are added by domain experts via annotation queue."
        ),
    )


if __name__ == "__main__":
    create_or_update_dataset()
