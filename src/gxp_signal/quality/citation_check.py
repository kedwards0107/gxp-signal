"""Citation checker — verifies that referenced citations follow standard formats and are internally consistent."""

from __future__ import annotations

import re
from datetime import datetime

from ..schema import QualityCheck, QualityFinding


# Patterns for fabricated/suspicious citations
_SUSPICIOUS_PATTERN = re.compile(
    r'(?:Journal|J\.?)\s+of\s+(?:Advanced|Modern|Global|International)\s+'
    r'(?:Medical|Clinical|Pharmaceutical)\s+(?:Research|Science|Studies)',
    re.IGNORECASE,
)

_BRACKET_REF_PATTERN = re.compile(r'\[(\d{1,3})\]')
_AUTHOR_YEAR_PATTERN = re.compile(r'([A-Z][a-z]+(?:\s+et\s+al\.?)?),?\s*\(?(\d{4})\)?')
_REF_LIST_PATTERN = re.compile(r'^\s*(\d{1,3})\.\s+', re.MULTILINE)
_FUTURE_YEAR_PATTERN = re.compile(r'\b(20[3-9]\d|2[1-9]\d{2})\b')

_CLAIM_PATTERNS = [
    re.compile(r'\bstudies?\s+(have\s+)?(shown|demonstrated|found|reported)\b', re.IGNORECASE),
    re.compile(r'\baccording\s+to\b', re.IGNORECASE),
    re.compile(r'\bevidence\s+suggests?\b', re.IGNORECASE),
    re.compile(r'\bclinical\s+(trials?|data|evidence)\s+(show|demonstrate|indicate)', re.IGNORECASE),
]


def check_citations(text: str) -> QualityCheck:
    """Check citations for format consistency, numbering gaps, and suspicious patterns."""
    findings: list[QualityFinding] = []

    bracket_refs = _BRACKET_REF_PATTERN.findall(text)
    author_year_refs = _AUTHOR_YEAR_PATTERN.findall(text)

    total_citations = len(bracket_refs) + len(author_year_refs)

    if total_citations == 0:
        has_claims = any(p.search(text) for p in _CLAIM_PATTERNS)
        if has_claims:
            findings.append(QualityFinding(
                severity="warning",
                message="Text contains evidence-based claims but no citations were detected.",
                recommendation="Add references to support clinical or scientific claims.",
            ))
            return QualityCheck(
                check_name="citation_check",
                passed=True,
                score=0.70,
                findings=findings,
            )
        return QualityCheck(
            check_name="citation_check",
            passed=True,
            score=1.0,
            findings=[],
        )

    # Check numbered references for gaps
    if bracket_refs:
        nums = sorted(set(int(n) for n in bracket_refs))
        expected = set(range(1, max(nums) + 1))
        missing = expected - set(nums)
        if missing:
            findings.append(QualityFinding(
                severity="error",
                message=f"Citation numbering gap: references {sorted(missing)} are cited but not found in reference list.",
                recommendation="Ensure all cited references have corresponding entries.",
            ))

        ref_section = _REF_LIST_PATTERN.findall(text)
        if ref_section:
            listed = set(int(n) for n in ref_section)
            cited = set(int(n) for n in bracket_refs)
            uncited = listed - cited
            if uncited:
                findings.append(QualityFinding(
                    severity="info",
                    message=f"References {sorted(uncited)} listed but not cited in text.",
                    recommendation="Remove unused references or add in-text citations.",
                ))

    # Check for suspicious/fabricated citations
    if _SUSPICIOUS_PATTERN.search(text):
        findings.append(QualityFinding(
            severity="warning",
            message="Potentially fabricated journal name. Verify this journal exists in PubMed or a recognized index.",
            recommendation="Cross-check this reference in PubMed or the relevant journal index.",
        ))

    # Check for future dates in citations
    current_year = datetime.now().year
    for match in _FUTURE_YEAR_PATTERN.finditer(text):
        yr = int(match.group(1))
        if yr > current_year:
            findings.append(QualityFinding(
                severity="error",
                message=f"Citation year {yr} is in the future. Verify the publication date.",
                recommendation="Correct the citation year.",
            ))

    errors = sum(1 for f in findings if f.severity == "error")
    warnings = sum(1 for f in findings if f.severity == "warning")
    score = max(0.0, 1.0 - errors * 0.25 - warnings * 0.10)

    return QualityCheck(
        check_name="citation_check",
        passed=errors == 0,
        score=round(score, 2),
        findings=findings,
    )
