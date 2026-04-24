"""Open-source taxonomy stub — minimal category definitions without proprietary keywords.

This stub provides the correct interface and category structure so the
classifier engine runs, but with minimal classification signals. Accuracy
will be low (~30-40%) without the proprietary taxonomy.

To get full accuracy (90%+), install the proprietary taxonomy:
    pip install gxp-signal-pharma

Or contact: kevin@gxpsignal.com
"""

from __future__ import annotations

from .taxonomy_base import (
    CategoryDefinition,
    ModelTier,
    RiskTier,
    SubTask,
    TaskCategory,
)


# ---------------------------------------------------------------------------
# Minimal category definitions — correct structure, minimal signals
# ---------------------------------------------------------------------------
REG_WRITING = CategoryDefinition(
    id=TaskCategory.REG_WRITING,
    description="Drafting, editing, or reviewing content intended for regulatory submission.",
    default_risk_tier=RiskTier.GXP_CRITICAL,
    model_tier=ModelTier.PREMIUM,
    sub_tasks=[
        SubTask("NDA_BLA_MAA_SECTION", "NDA/BLA/MAA Section", RiskTier.GXP_CRITICAL, ["nda", "bla", "maa"]),
    ],
    high_confidence_keywords=["nda", "bla", "maa", "ctd", "ectd", "smpc"],
    context_dependent_keywords=["submission", "regulatory"],
)

CLINICAL_DATA = CategoryDefinition(
    id=TaskCategory.CLINICAL_DATA,
    description="Summarizing, interpreting, or analyzing clinical trial data.",
    default_risk_tier=RiskTier.GXP_ADJACENT,
    model_tier=ModelTier.MID,
    sub_tasks=[
        SubTask("CSR_SUMMARIZATION", "CSR Summarization", RiskTier.GXP_ADJACENT, ["csr", "clinical study report"]),
    ],
    high_confidence_keywords=["csr", "clinical study report", "p-value"],
    context_dependent_keywords=["efficacy", "safety", "trial"],
)

PHARMACOVIGILANCE = CategoryDefinition(
    id=TaskCategory.PHARMACOVIGILANCE,
    description="Processing or analyzing adverse event reports and safety signals.",
    default_risk_tier=RiskTier.GXP_CRITICAL,
    model_tier=ModelTier.MID,
    sub_tasks=[
        SubTask("AE_CASE_TRIAGE", "AE Case Triage", RiskTier.GXP_CRITICAL, ["adverse event", "icsr"]),
    ],
    high_confidence_keywords=["icsr", "adverse event", "pharmacovigilance"],
    context_dependent_keywords=["safety signal", "side effect"],
)

MEDICAL_INFO = CategoryDefinition(
    id=TaskCategory.MEDICAL_INFO,
    description="Responding to medical inquiries from HCPs or patients.",
    default_risk_tier=RiskTier.GXP_ADJACENT,
    model_tier=ModelTier.MID,
    sub_tasks=[
        SubTask("STANDARD_RESPONSE", "Standard Response", RiskTier.GXP_ADJACENT, ["medical inquiry"]),
    ],
    high_confidence_keywords=["medical inquiry", "formulary"],
    context_dependent_keywords=["off-label", "drug information"],
)

AD_PROMO = CategoryDefinition(
    id=TaskCategory.AD_PROMO,
    description="Reviewing or drafting promotional materials.",
    default_risk_tier=RiskTier.GXP_ADJACENT,
    model_tier=ModelTier.MID,
    sub_tasks=[
        SubTask("MLR_REVIEW", "MLR Review", RiskTier.GXP_ADJACENT, ["mlr", "promotional"]),
    ],
    high_confidence_keywords=["mlr", "fair balance", "promotional"],
    context_dependent_keywords=["marketing", "campaign"],
)

LITERATURE = CategoryDefinition(
    id=TaskCategory.LITERATURE,
    description="Searching, screening, or summarizing published scientific literature.",
    default_risk_tier=RiskTier.NON_GXP,
    model_tier=ModelTier.ECONOMY,
    sub_tasks=[
        SubTask("ABSTRACT_SCREENING", "Abstract Screening", RiskTier.NON_GXP, ["abstract screening", "pubmed"]),
    ],
    high_confidence_keywords=["systematic review", "pubmed", "literature search"],
    context_dependent_keywords=["paper", "publication", "journal"],
)

INTERNAL_GENERAL = CategoryDefinition(
    id=TaskCategory.INTERNAL_GENERAL,
    description="Internal communications, meeting support, and general-purpose tasks.",
    default_risk_tier=RiskTier.NON_GXP,
    model_tier=ModelTier.ECONOMY,
    sub_tasks=[
        SubTask("MEETING_NOTES", "Meeting Notes", RiskTier.NON_GXP, ["meeting notes", "action items"]),
    ],
    high_confidence_keywords=["meeting notes", "email draft", "slide deck"],
    context_dependent_keywords=["team", "schedule", "project"],
)


# ---------------------------------------------------------------------------
# Lookup structures (same interface as proprietary)
# ---------------------------------------------------------------------------
CATEGORIES: dict[TaskCategory, CategoryDefinition] = {
    TaskCategory.REG_WRITING: REG_WRITING,
    TaskCategory.CLINICAL_DATA: CLINICAL_DATA,
    TaskCategory.PHARMACOVIGILANCE: PHARMACOVIGILANCE,
    TaskCategory.MEDICAL_INFO: MEDICAL_INFO,
    TaskCategory.AD_PROMO: AD_PROMO,
    TaskCategory.LITERATURE: LITERATURE,
    TaskCategory.INTERNAL_GENERAL: INTERNAL_GENERAL,
}

CLASSIFICATION_PRIORITY: list[TaskCategory] = [
    TaskCategory.REG_WRITING,
    TaskCategory.PHARMACOVIGILANCE,
    TaskCategory.CLINICAL_DATA,
    TaskCategory.MEDICAL_INFO,
    TaskCategory.AD_PROMO,
    TaskCategory.LITERATURE,
    TaskCategory.INTERNAL_GENERAL,
]

TAXONOMY_VERSION = "stub-1.0"
