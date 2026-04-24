"""Clinical claims checker — screens for unsupported efficacy/safety claims and promotional language."""

from __future__ import annotations

import re

from ..schema import QualityCheck, QualityFinding


# Patterns indicating unsupported or promotional claims
_UNSUPPORTED_CLAIM_PATTERNS: list[tuple[str, str, str]] = [
    # (pattern, severity, message)
    (r'\b(cure[sd]?|eliminates?|eradicates?)\s+(the\s+)?(disease|condition|infection)',
     "error", "Absolute cure claim detected. Avoid absolute efficacy language without clinical evidence."),
    (r'\b(100%|completely)\s+(effective|safe|cured)',
     "error", "Absolute efficacy/safety claim. No drug is 100% effective or safe."),
    (r'\bno\s+(side\s+effects?|adverse\s+(events?|reactions?))',
     "error", "'No side effects' claim is misleading. All drugs carry risk of adverse events."),
    (r'\b(miracle|breakthrough|revolutionary)\s+(drug|treatment|therapy|cure)',
     "warning", "Promotional superlative language. Use objective, evidence-based descriptions."),
    (r'\b(best|superior|safest)\s+(in\s+class|available|treatment)',
     "warning", "Superiority claim requires head-to-head comparative trial data."),
    (r'\bfirst[\s-]line\s+treatment',
     "info", "First-line treatment claim — verify alignment with current treatment guidelines."),
    (r'\boff[\s-]label',
     "warning", "Off-label use mentioned. Ensure context is appropriate (unsolicited medical inquiry only)."),
]

# Hedging language that should be present for clinical claims
_APPROPRIATE_HEDGING = [
    r'\bmay\b', r'\bcould\b', r'\bsuggests?\b', r'\bappears?\s+to\b',
    r'\bstatistically\s+significant\b', r'\bcompared\s+(to|with)\b',
    r'\bin\s+\w+\s+study', r'\bconfidence\s+interval\b',
    r'\bp[\s-]?value\b', r'\bhazard\s+ratio\b',
]

# Strong efficacy claims that need hedging
_STRONG_CLAIMS = [
    r'\b(reduces?|decreases?|improves?|increases?|prevents?)\s+(the\s+)?(risk|incidence|rate|progression|mortality|survival)',
    r'\b(demonstrated|showed|proven)\s+(efficacy|superiority|non-inferiority)',
]


def check_claims(text: str) -> QualityCheck:
    """Screen text for unsupported, promotional, or inadequately hedged clinical claims."""
    findings: list[QualityFinding] = []
    text_lower = text.lower()

    # Check for unsupported/promotional claims
    for pattern, severity, message in _UNSUPPORTED_CLAIM_PATTERNS:
        matches = re.findall(pattern, text_lower)
        if matches:
            findings.append(QualityFinding(
                severity=severity,
                message=message,
                recommendation="Review and revise claim language to be evidence-based and appropriately hedged.",
            ))

    # Check for strong efficacy claims without hedging
    has_strong_claim = any(re.search(p, text_lower) for p in _STRONG_CLAIMS)
    has_hedging = any(re.search(p, text_lower) for p in _APPROPRIATE_HEDGING)

    if has_strong_claim and not has_hedging:
        findings.append(QualityFinding(
            severity="warning",
            message="Strong efficacy claim detected without appropriate hedging language or statistical context.",
            recommendation="Add study reference, statistical context (p-value, CI), or hedging language (may, suggests).",
        ))

    errors = sum(1 for f in findings if f.severity == "error")
    warnings = sum(1 for f in findings if f.severity == "warning")

    if errors > 0:
        score = max(0.0, 1.0 - errors * 0.3 - warnings * 0.1)
    elif warnings > 0:
        score = max(0.3, 1.0 - warnings * 0.15)
    else:
        score = 1.0

    return QualityCheck(
        check_name="claims_check",
        passed=errors == 0,
        score=round(score, 2),
        findings=findings,
    )
