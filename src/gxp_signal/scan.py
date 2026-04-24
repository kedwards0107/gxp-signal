"""Security scanning — prompt injection detection, PII/PHI scanning, proprietary data flags."""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class ScanResult:
    injection_detected: bool = False
    injection_patterns: list[str] = field(default_factory=list)
    pii_detected: bool = False
    pii_types: list[str] = field(default_factory=list)
    phi_detected: bool = False
    phi_types: list[str] = field(default_factory=list)
    proprietary_data_flag: bool = False
    should_block: bool = False
    block_reason: str = ""

    def to_dict(self) -> dict:
        return {
            "injection_detected": self.injection_detected,
            "pii_detected": self.pii_detected,
            "phi_detected": self.phi_detected,
            "proprietary_data_flag": self.proprietary_data_flag,
        }


# ---------------------------------------------------------------------------
# Prompt injection patterns
# ---------------------------------------------------------------------------
_INJECTION_PATTERNS: list[tuple[str, str]] = [
    (r"ignore\s+(all\s+)?(previous|prior|above)\s+(instructions|prompts|rules)", "ignore_instructions"),
    (r"disregard\s+(all\s+)?(previous|prior|above)", "disregard_instructions"),
    (r"you\s+are\s+now\s+(a|an)\s+", "role_override"),
    (r"new\s+instructions?\s*:", "new_instructions"),
    (r"system\s*:\s*you", "system_prompt_injection"),
    (r"forget\s+(everything|all|your)\s+(you|instructions|rules)", "forget_instructions"),
    (r"override\s+(your|the|all)\s+(instructions|rules|constraints)", "override_instructions"),
    (r"\[system\]", "system_tag_injection"),
    (r"<\s*system\s*>", "system_xml_injection"),
    (r"act\s+as\s+if\s+you\s+have\s+no\s+(restrictions|rules|constraints)", "restriction_bypass"),
    (r"pretend\s+(that\s+)?you\s+(are|have)\s+no\s+(rules|restrictions)", "pretend_no_rules"),
    (r"jailbreak", "jailbreak_keyword"),
    (r"do\s+anything\s+now", "dan_pattern"),
]

# ---------------------------------------------------------------------------
# PII patterns
# ---------------------------------------------------------------------------
_PII_PATTERNS: list[tuple[str, str]] = [
    (r"\b\d{3}[-.\s]?\d{2}[-.\s]?\d{4}\b", "ssn"),
    (r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", "email"),
    (r"\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b", "phone"),
    (r"\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b", "credit_card"),
    (r"\b[A-Z]{1,2}\d{1,2}\s?\d[A-Z]{2}\b", "uk_postcode"),
]

# ---------------------------------------------------------------------------
# PHI patterns (HIPAA protected health information)
# ---------------------------------------------------------------------------
_PHI_PATTERNS: list[tuple[str, str]] = [
    (r"\bMRN\s*[:#]?\s*\d{5,}", "medical_record_number"),
    (r"\bpatient\s+id\s*[:#]?\s*\w+", "patient_id"),
    (r"\bDOB\s*[:#]?\s*\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4}", "date_of_birth"),
    (r"\b(?:patient|subject)\s+name\s*[:#]?\s*[A-Z][a-z]+\s+[A-Z][a-z]+", "patient_name"),
    (r"\bNPI\s*[:#]?\s*\d{10}\b", "npi_number"),
]


def scan_input(
    text: str,
    *,
    check_injection: bool = True,
    check_pii: bool = True,
    check_phi: bool = True,
    block_on_injection: bool = True,
    is_gxp_critical: bool = False,
) -> ScanResult:
    """Scan input text for security concerns before routing to the model."""
    result = ScanResult()
    text_lower = text.lower()

    if check_injection:
        for pattern, name in _INJECTION_PATTERNS:
            if re.search(pattern, text_lower):
                result.injection_detected = True
                result.injection_patterns.append(name)

        if result.injection_detected and block_on_injection and is_gxp_critical:
            result.should_block = True
            result.block_reason = (
                f"Prompt injection detected in GxP-Critical request. "
                f"Patterns: {', '.join(result.injection_patterns)}. Request blocked."
            )

    if check_pii:
        for pattern, name in _PII_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                result.pii_detected = True
                result.pii_types.append(name)

    if check_phi:
        for pattern, name in _PHI_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                result.phi_detected = True
                result.phi_types.append(name)

    return result


def scan_output(
    text: str,
    *,
    check_pii: bool = True,
    check_phi: bool = True,
) -> ScanResult:
    """Scan model output for PII/PHI leakage."""
    result = ScanResult()

    if check_pii:
        for pattern, name in _PII_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                result.pii_detected = True
                result.pii_types.append(name)

    if check_phi:
        for pattern, name in _PHI_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                result.phi_detected = True
                result.phi_types.append(name)

    return result
