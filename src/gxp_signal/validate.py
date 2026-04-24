"""Domain quality validation engine — orchestrates pharma-specific quality checks on model output."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .quality.ich_compliance import check_ich_compliance
from .quality.meddra_check import check_meddra_terminology
from .quality.ctd_structure import check_ctd_structure
from .quality.claims_check import check_claims
from .quality.citation_check import check_citations
from .schema import QualityCheck, QualityDetails


# Registry of available quality checks
_CHECK_REGISTRY: dict[str, Any] = {
    "ich_compliance": check_ich_compliance,
    "meddra_check": check_meddra_terminology,
    "ctd_structure": check_ctd_structure,
    "claims_check": check_claims,
    "citation_check": check_citations,
}

# Default checks by task category
_CATEGORY_CHECKS: dict[str, list[str]] = {
    "REG_WRITING": ["ich_compliance", "ctd_structure", "claims_check", "citation_check"],
    "CLINICAL_DATA": ["claims_check", "citation_check"],
    "PHARMACOVIGILANCE": ["meddra_check", "claims_check", "citation_check"],
    "MEDICAL_INFO": ["claims_check", "citation_check"],
    "AD_PROMO": ["claims_check"],
    "LITERATURE": ["citation_check"],
    "INTERNAL_GENERAL": [],
}


@dataclass
class ValidationResult:
    """Result of running quality validation on text."""
    score: float
    passed: bool
    checks: list[QualityCheck] = field(default_factory=list)
    details: QualityDetails = field(default_factory=QualityDetails)

    def to_dict(self) -> dict[str, Any]:
        return {
            "score": self.score,
            "passed": self.passed,
            "checks": [
                {
                    "check_name": c.check_name,
                    "passed": c.passed,
                    "score": c.score,
                    "findings": [
                        {"severity": f.severity, "location": f.location, "message": f.message, "recommendation": f.recommendation}
                        for f in c.findings
                    ],
                    "reference_data_version": c.reference_data_version,
                }
                for c in self.checks
            ],
        }


def validate(
    text: str,
    task_category: str | None = None,
    *,
    checks: list[str] | None = None,
) -> ValidationResult:
    """Run quality validation on text.

    If checks is provided, runs only those checks.
    If task_category is provided, runs the default checks for that category.
    If neither, runs all available checks.
    """
    if checks is not None:
        check_names = checks
    elif task_category and task_category in _CATEGORY_CHECKS:
        check_names = _CATEGORY_CHECKS[task_category]
    else:
        check_names = list(_CHECK_REGISTRY.keys())

    if not check_names:
        return ValidationResult(score=1.0, passed=True)

    results: list[QualityCheck] = []
    for name in check_names:
        check_fn = _CHECK_REGISTRY.get(name)
        if check_fn is None:
            continue
        result = check_fn(text)
        results.append(result)

    details = QualityDetails(checks=results)

    return ValidationResult(
        score=round(details.overall_score, 2),
        passed=details.all_passed,
        checks=results,
        details=details,
    )
