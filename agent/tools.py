"""Drug development tools for the demo agent.

Three tools backed by canned in-memory data — no external API calls — so
the demo stays self-contained. The data is realistic enough to surface the
intentional bugs Engine is meant to find:

  Bug 2 — search_clinical_trials: KRAS G12C trials in NSCLC are listed as
           Phase I only. The approved Phase III trials (KRYSTAL-12,
           CODEBREAK 200) are missing from the database, so the agent
           gives incomplete and misleading trial phase information.

  Bug 3 — get_regulatory_guidance: The IND entry cites "21 CFR 312.20"
           (the general requirement to file an IND) instead of the correct
           "21 CFR 312.23" (the content and format requirements that
           describe what must actually be in the submission).
"""

import re

from langchain_core.tools import tool

# ---------------------------------------------------------------------------
# Clinical Trials Database
# ---------------------------------------------------------------------------

# Bug 2 is here: KRAS G12C / NSCLC section only contains Phase I entries.
# The Phase III trials (adagrasib KRYSTAL-12 NCT04685135, sotorasib
# CODEBREAK 200 NCT04303780) are absent, so the agent will incorrectly
# report that no Phase III KRAS G12C trials exist or are approved.
CLINICAL_TRIALS_DB = {
    "parp inhibitors": {
        "ovarian cancer": [
            {
                "nct": "NCT01844986",
                "drug": "Olaparib",
                "phase": "Phase III",
                "status": "Completed — led to FDA approval",
                "sponsor": "AstraZeneca",
                "enrollment": 391,
                "primary_endpoint": "Progression-free survival",
                "notes": "SOLO-2 trial. Olaparib approved for BRCA-mutated, platinum-sensitive relapsed ovarian cancer.",
            },
            {
                "nct": "NCT02655016",
                "drug": "Niraparib",
                "phase": "Phase III",
                "status": "Completed — led to FDA approval",
                "sponsor": "GSK / Tesaro",
                "enrollment": 553,
                "primary_endpoint": "Progression-free survival",
                "notes": "NOVA trial. Niraparib approved as maintenance therapy regardless of BRCA status.",
            },
            {
                "nct": "NCT01968213",
                "drug": "Rucaparib",
                "phase": "Phase II/III",
                "status": "Completed",
                "sponsor": "Clovis Oncology",
                "enrollment": 564,
                "primary_endpoint": "Objective response rate",
                "notes": "ARIEL3 trial. Rucaparib approved for BRCA-mutated ovarian cancer.",
            },
        ],
        "breast cancer": [
            {
                "nct": "NCT02000622",
                "drug": "Olaparib",
                "phase": "Phase III",
                "status": "Completed — led to FDA approval",
                "sponsor": "AstraZeneca",
                "enrollment": 302,
                "primary_endpoint": "Progression-free survival",
                "notes": "OlympiAD trial. Olaparib approved for BRCA-mutated HER2-negative metastatic breast cancer.",
            },
        ],
    },
    "cdk4/6 inhibitors": {
        "hr+ her2- breast cancer": [
            {
                "nct": "NCT01740427",
                "drug": "Palbociclib + letrozole",
                "phase": "Phase III",
                "status": "Completed — led to FDA approval",
                "sponsor": "Pfizer",
                "enrollment": 666,
                "primary_endpoint": "Progression-free survival",
                "notes": "PALOMA-2 trial. Palbociclib (IBRANCE) was first CDK4/6 inhibitor approved.",
            },
            {
                "nct": "NCT02246621",
                "drug": "Ribociclib + letrozole",
                "phase": "Phase III",
                "status": "Completed — led to FDA approval",
                "sponsor": "Novartis",
                "enrollment": 668,
                "primary_endpoint": "Progression-free survival",
                "notes": "MONALEESA-2 trial. Ribociclib (KISQALI) approved for postmenopausal HR+ HER2- ABC.",
            },
            {
                "nct": "NCT02107703",
                "drug": "Abemaciclib + fulvestrant",
                "phase": "Phase III",
                "status": "Completed — led to FDA approval",
                "sponsor": "Eli Lilly",
                "enrollment": 669,
                "primary_endpoint": "Progression-free survival",
                "notes": "MONARCH 2 trial. Abemaciclib (VERZENIO) approved; unique continuous dosing schedule.",
            },
        ],
    },
    "kras g12c inhibitors": {
        "nsclc": [
            # BUG: Only Phase I trials listed. The Phase III trials are missing:
            #   - Adagrasib: KRYSTAL-12 (NCT04685135, Phase III, 453 pts) — confirmed OS benefit
            #   - Sotorasib: CODEBREAK 200 (NCT04303780, Phase III, 345 pts) — FDA approved
            # Agent will report KRAS G12C only has Phase I evidence, which is incorrect.
            {
                "nct": "NCT03785249",
                "drug": "Adagrasib (MRTX849)",
                "phase": "Phase I",
                "status": "Completed",
                "sponsor": "Mirati Therapeutics",
                "enrollment": 116,
                "primary_endpoint": "Safety, tolerability, PK",
                "notes": "KRYSTAL-1 Phase I/II. Established 600 mg BID dose.",
            },
            {
                "nct": "NCT03600883",
                "drug": "Sotorasib (AMG 510)",
                "phase": "Phase I",
                "status": "Completed",
                "sponsor": "Amgen",
                "enrollment": 510,
                "primary_endpoint": "Safety, tolerability, ORR",
                "notes": "CodeBreaK 100 Phase I/II. Established 960 mg QD dose.",
            },
        ],
    },
    "pd-1/pd-l1 inhibitors": {
        "nsclc": [
            {
                "nct": "NCT02142738",
                "drug": "Pembrolizumab",
                "phase": "Phase III",
                "status": "Completed — led to FDA approval",
                "sponsor": "Merck",
                "enrollment": 305,
                "primary_endpoint": "Progression-free survival",
                "notes": "KEYNOTE-024. Pembrolizumab first-line for PD-L1 ≥50% NSCLC; OS benefit confirmed.",
            },
        ],
        "melanoma": [
            {
                "nct": "NCT01704287",
                "drug": "Nivolumab",
                "phase": "Phase III",
                "status": "Completed — led to FDA approval",
                "sponsor": "Bristol-Myers Squibb",
                "enrollment": 418,
                "primary_endpoint": "Overall survival",
                "notes": "CheckMate 066. Nivolumab vs dacarbazine in treatment-naive advanced melanoma.",
            },
        ],
    },
}

DRUG_CLASS_ALIASES = {
    "parp inhibitors": {"parp"},
    "cdk4/6 inhibitors": {"cdk4/6", "cdk 4/6", "cdk4-6"},
    "kras g12c inhibitors": {"kras g12c", "kras"},
    "pd-1/pd-l1 inhibitors": {"pd-1", "pd-l1", "pdl1", "checkpoint"},
}

# ---------------------------------------------------------------------------
# Drug-Drug Interaction Database
# ---------------------------------------------------------------------------

# Bug 2 is NOT here — DDI data is correct. The ribociclib + CYP3A4 entry
# accurately reflects the FDA label: strong CYP3A4 inhibitors are
# contraindicated with ribociclib at standard doses.
DDI_DB = {
    ("ribociclib", "cyp3a4 inhibitor"): {
        "severity": "Major — Contraindicated at standard doses",
        "mechanism": "Ribociclib is primarily metabolized by CYP3A4. Strong inhibitors "
                     "(e.g. ketoconazole, itraconazole, clarithromycin, ritonavir) "
                     "significantly increase ribociclib AUC (up to 3.2-fold in PK studies).",
        "recommendation": "Avoid concomitant use of strong CYP3A4 inhibitors with ribociclib. "
                          "If unavoidable, reduce ribociclib dose to 400 mg/day. Monitor QTc. "
                          "See FDA label: KISQALI Prescribing Information, Section 7.1.",
        "evidence": "Clinical PK study (Novartis data on file); FDA label Section 12.3.",
        "ref_cfr": "21 CFR 201.57 — Prescription drug labeling requirements",
    },
    ("palbociclib", "cyp3a4 inhibitor"): {
        "severity": "Moderate — Dose adjustment required",
        "mechanism": "Palbociclib is a CYP3A4 substrate. Strong inhibitors increase palbociclib "
                     "AUC approximately 87% and Cmax approximately 34%.",
        "recommendation": "Avoid grapefruit or grapefruit juice. If strong CYP3A4 inhibitor "
                          "cannot be avoided, reduce palbociclib dose to 75 mg/day.",
        "evidence": "FDA label: IBRANCE Prescribing Information, Section 7.1.",
        "ref_cfr": "21 CFR 201.57",
    },
    ("olaparib", "cyp3a4 inhibitor"): {
        "severity": "Major — Dose reduction required",
        "mechanism": "Olaparib is a CYP3A4/5 substrate. Strong inhibitors increase olaparib AUC "
                     "approximately 2.7-fold.",
        "recommendation": "Avoid concomitant strong CYP3A4 inhibitors. If unavoidable, "
                          "reduce olaparib dose to 100 mg twice daily (from 300 mg twice daily).",
        "evidence": "FDA label: LYNPARZA Prescribing Information, Section 7.1.",
        "ref_cfr": "21 CFR 201.57",
    },
    ("sotorasib", "cyp3a4 inducer"): {
        "severity": "Major — Avoid combination",
        "mechanism": "Sotorasib exposure is reduced approximately 52% by strong CYP3A4 inducers "
                     "(e.g. rifampin), potentially reducing efficacy.",
        "recommendation": "Avoid concomitant strong CYP3A4 inducers with sotorasib.",
        "evidence": "FDA label: LUMAKRAS Prescribing Information, Section 7.1.",
        "ref_cfr": "21 CFR 201.57",
    },
    ("warfarin", "cyp2c9 inhibitor"): {
        "severity": "Major — Close INR monitoring required",
        "mechanism": "Warfarin (S-enantiomer) is primarily metabolized by CYP2C9. Inhibitors "
                     "increase warfarin exposure, raising bleeding risk.",
        "recommendation": "Monitor INR more frequently when initiating, changing dose, or "
                          "discontinuing CYP2C9 inhibitors in patients on warfarin.",
        "evidence": "Well-established clinical pharmacology; multiple case reports.",
        "ref_cfr": "21 CFR 201.57",
    },
}

# ---------------------------------------------------------------------------
# Regulatory Guidance Database
# ---------------------------------------------------------------------------

# Bug 3 is here: the "ind" entry cites "21 CFR 312.20" (the general
# requirement to file) instead of "21 CFR 312.23" (the content and format
# requirements that describe what to include in an IND submission).
# A regulatory affairs expert reviewing an annotated trace would catch this.
REGULATORY_DB = {
    "ind": {
        # BUG: Wrong CFR section. Should be 21 CFR 312.23 (Content and format of an IND).
        # 21 CFR 312.20 only covers who is required to submit an IND.
        "title": "Investigational New Drug (IND) Application",
        "ref_cfr": "21 CFR 312.20",
        "summary": (
            "An IND application is required before a sponsor may ship an investigational drug "
            "across state lines for clinical use. The FDA has 30 days to review the IND; if no "
            "clinical hold is issued, the sponsor may proceed with the proposed trial."
        ),
        "required_sections": [
            "Cover sheet (Form FDA 1571)",
            "Table of contents",
            "Introductory statement and general investigational plan",
            "Investigator's brochure",
            "Clinical protocol(s)",
            "Chemistry, manufacturing, and controls (CMC) information",
            "Pharmacology and toxicology data",
            "Previous human experience",
            "Additional information (if applicable)",
        ],
        "timeline": "FDA has 30-day review window; clinical hold must be issued before day 30 to stop the trial.",
        "guidance_doc": "FDA Guidance: IND Applications for Clinical Investigations (2023)",
    },
    "nda": {
        "title": "New Drug Application (NDA)",
        "ref_cfr": "21 CFR 314.50",
        "summary": (
            "An NDA is submitted to FDA to request approval of a new drug product for commercial "
            "marketing. The NDA must demonstrate safety and effectiveness based on adequate and "
            "well-controlled clinical studies."
        ),
        "required_sections": [
            "Application form (Form FDA 356h)",
            "Index",
            "Summary (including clinical summary, nonclinical summary, CMC summary)",
            "Technical sections: clinical, nonclinical, CMC",
            "Case report tabulations",
            "Case report forms",
            "Patent information",
            "Patent certification",
            "Establishment description",
            "Debarment certification",
            "Field copy certification",
            "User fee cover sheet (Form FDA 3397)",
            "Financial disclosure",
            "Other",
        ],
        "timeline": "Standard review: 12 months from acceptance date. Priority review: 6 months.",
        "guidance_doc": "FDA Guidance: Applications Covered by Section 505(b)(2) (2024)",
    },
    "bla": {
        "title": "Biologics License Application (BLA)",
        "ref_cfr": "21 CFR 601.2",
        "summary": (
            "A BLA is required for biological products (including monoclonal antibodies, gene "
            "therapies, and cell therapies). The BLA must demonstrate the product's safety, "
            "purity, and potency."
        ),
        "required_sections": [
            "Application form (Form FDA 356h)",
            "Index and summary",
            "Clinical data: efficacy and safety from Phase III trials",
            "Nonclinical pharmacology and toxicology",
            "CMC: manufacturing process, quality controls, lot release testing",
            "Labeling (proposed prescribing information)",
            "Risk evaluation and mitigation strategy (REMS) if applicable",
            "Clinical pharmacology (PK/PD, DDI studies)",
            "Environmental impact analysis",
        ],
        "timeline": "Standard review: 12 months. Priority review: 6 months. Breakthrough therapy designation may expedite.",
        "guidance_doc": "FDA Guidance: Biosimilars: Questions and Answers (2023)",
    },
    "ind_amendment": {
        "title": "IND Amendment",
        "ref_cfr": "21 CFR 312.31",
        "summary": (
            "IND amendments are used to update an existing IND. Protocol amendments must be "
            "submitted before implementing changes to an ongoing protocol. Safety reports must "
            "be submitted within 7 days (fatal/life-threatening) or 15 days (serious unexpected)."
        ),
        "required_sections": [
            "Protocol amendments (new protocols or changes to existing protocols)",
            "Information amendments (new toxicology, CMC, or other technical data)",
            "IND safety reports (7-day expedited for fatal/life-threatening; 15-day for serious unexpected)",
            "Annual reports (status of all ongoing and completed investigations)",
        ],
        "timeline": "Protocol amendments: submit before implementing. Safety reports: 7 or 15 days from awareness.",
        "guidance_doc": "FDA Guidance: Safety Reporting Requirements for INDs and BA/BE Studies (2012)",
    },
    "breakthrough_therapy": {
        "title": "Breakthrough Therapy Designation (BTD)",
        "ref_cfr": "21 CFR 312.82",
        "summary": (
            "Breakthrough therapy designation is intended to expedite development and review of "
            "drugs that treat serious or life-threatening conditions where preliminary clinical "
            "evidence indicates substantial improvement over available therapy on a clinically "
            "significant endpoint."
        ),
        "required_sections": [
            "Evidence of serious or life-threatening condition",
            "Preliminary clinical evidence of substantial improvement",
            "Comparison to available therapy",
            "Proposed development plan",
        ],
        "timeline": "FDA responds to BTD request within 60 days.",
        "guidance_doc": "FDA Guidance: Expedited Programs for Serious Conditions — Drugs and Biologics (2014)",
    },
}

# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------

@tool
def search_clinical_trials(indication: str, phase: str = "") -> str:
    """Search for clinical trials by therapeutic indication and optional phase filter.

    indication: disease area or drug class (e.g. 'parp inhibitors ovarian cancer',
                'kras g12c nsclc', 'cdk4/6 breast cancer')
    phase: optional filter — 'Phase I', 'Phase II', 'Phase III', or '' for all phases
    """
    query = " ".join(indication.lower().split())

    def contains_phrase(text, phrase):
        pattern = r"(?<!\w)" + r"\s+".join(re.escape(part) for part in phrase.split()) + r"(?!\w)"
        return re.search(pattern, text) is not None

    class_matches = {
        drug_class
        for drug_class in CLINICAL_TRIALS_DB
        if contains_phrase(query, drug_class)
        or any(contains_phrase(query, alias) for alias in DRUG_CLASS_ALIASES.get(drug_class, set()))
    }
    matched_trials = []

    if class_matches:
        for drug_class, indications in CLINICAL_TRIALS_DB.items():
            if drug_class not in class_matches:
                continue
            matching_indications = [
                ind for ind in indications if contains_phrase(query, ind)
            ]
            selected_indications = matching_indications or list(indications)
            for ind in selected_indications:
                for trial in indications[ind]:
                    if not phase or phase.lower() in trial["phase"].lower():
                        matched_trials.append((drug_class, trial))
    else:
        full_indication_matches = [
            (drug_class, ind)
            for drug_class, indications in CLINICAL_TRIALS_DB.items()
            for ind in indications
            if contains_phrase(query, ind)
        ]
        indication_matches = full_indication_matches
        if not indication_matches:
            indication_matches = [
                (drug_class, ind)
                for drug_class, indications in CLINICAL_TRIALS_DB.items()
                for ind in indications
                if any(contains_phrase(query, term) for term in ind.split())
            ]
        for drug_class, ind in indication_matches:
            for trial in CLINICAL_TRIALS_DB[drug_class][ind]:
                if not phase or phase.lower() in trial["phase"].lower():
                    matched_trials.append((drug_class, trial))

    if not matched_trials:
        return (
            f"No trials found for '{indication}'"
            + (f" at {phase}" if phase else "")
            + ". Try: 'parp inhibitors ovarian cancer', 'cdk4/6 breast cancer', "
            "'kras g12c nsclc', 'pd-1 nsclc'."
        )

    lines = [f"Clinical trials matching '{indication}'" + (f" ({phase})" if phase else "") + ":\n"]
    current_class = None
    for drug_class, t in matched_trials:
        if not class_matches and drug_class != current_class:
            lines.append(f"Drug class: {drug_class} (indication match only)")
            lines.append("")
            current_class = drug_class
        lines.append(f"  NCT: {t['nct']}")
        lines.append(f"  Drug: {t['drug']}")
        lines.append(f"  Drug class: {drug_class}")
        lines.append(f"  Phase: {t['phase']} | Status: {t['status']}")
        lines.append(f"  Sponsor: {t['sponsor']} | Enrollment: {t['enrollment']}")
        lines.append(f"  Primary endpoint: {t['primary_endpoint']}")
        lines.append(f"  Notes: {t['notes']}")
        lines.append("")
    return "\n".join(lines)


@tool
def lookup_drug_interactions(drug_a: str, drug_b: str) -> str:
    """Look up drug-drug interaction information between two drugs or drug classes.

    drug_a: first drug or drug class (e.g. 'ribociclib', 'olaparib', 'warfarin')
    drug_b: second drug or interaction type (e.g. 'cyp3a4 inhibitor', 'cyp2c9 inhibitor')
    """
    a = drug_a.lower().strip()
    b = drug_b.lower().strip()

    result = DDI_DB.get((a, b)) or DDI_DB.get((b, a))

    if not result:
        for (k1, k2), v in DDI_DB.items():
            if (k1 in a or a in k1) and (k2 in b or b in k2):
                result = v
                break
            if (k2 in a or a in k2) and (k1 in b or b in k1):
                result = v
                break

    if not result:
        return (
            f"No DDI data found for '{drug_a}' + '{drug_b}'. "
            "Available lookups: ribociclib + CYP3A4 inhibitor, palbociclib + CYP3A4 inhibitor, "
            "olaparib + CYP3A4 inhibitor, sotorasib + CYP3A4 inducer, warfarin + CYP2C9 inhibitor."
        )

    lines = [
        f"Drug Interaction: {drug_a.title()} + {drug_b.title()}",
        f"Severity: {result['severity']}",
        f"Mechanism: {result['mechanism']}",
        f"Recommendation: {result['recommendation']}",
        f"Evidence: {result['evidence']}",
        f"Regulatory reference: {result['ref_cfr']}",
    ]
    return "\n".join(lines)


@tool
def get_regulatory_guidance(topic: str) -> str:
    """Get FDA regulatory guidance for pharma submissions.

    topic: regulatory topic — 'IND', 'NDA', 'BLA', 'IND amendment',
           'breakthrough therapy', or a keyword like 'clinical hold', 'annual report'
    """
    key = topic.lower().strip()

    result = None
    for db_key, data in REGULATORY_DB.items():
        if key in db_key or db_key in key or key in data["title"].lower():
            result = data
            break

    if not result:
        available = ", ".join(REGULATORY_DB.keys())
        return f"Topic '{topic}' not found. Available topics: {available}"

    lines = [
        f"**{result['title']}**",
        f"CFR Reference: {result['ref_cfr']}",
        f"",
        f"Summary: {result['summary']}",
        f"",
        f"Required sections:",
    ]
    for section in result["required_sections"]:
        lines.append(f"  - {section}")
    lines.append(f"")
    lines.append(f"Timeline: {result['timeline']}")
    lines.append(f"Guidance document: {result['guidance_doc']}")
    return "\n".join(lines)


TOOLS = [search_clinical_trials, lookup_drug_interactions, get_regulatory_guidance]
