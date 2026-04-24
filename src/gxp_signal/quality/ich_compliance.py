"""ICH guideline compliance checker — validates references against ICH index."""

from __future__ import annotations

import json
import re
from pathlib import Path

from ..schema import QualityCheck, QualityFinding

_REFERENCE_DIR = Path(__file__).parent.parent / "reference_data"
_ICH_INDEX_PATH = _REFERENCE_DIR / "ich_index.json"
_ICH_INDEX_STUB_PATH = _REFERENCE_DIR / "ich_index_stub.json"
_ich_data: dict | None = None


def _load_index() -> dict:
    """Load the ICH index. Prefers production index; falls back to the stub
    distributed with the open-source release."""
    global _ich_data
    if _ich_data is None:
        path = _ICH_INDEX_PATH if _ICH_INDEX_PATH.exists() else _ICH_INDEX_STUB_PATH
        with open(path) as f:
            _ich_data = json.load(f)
    return _ich_data


def check_ich_compliance(text: str) -> QualityCheck:
    """Check that ICH guideline references in text are valid and correctly cited."""
    index = _load_index()
    guidelines = index["guidelines"]
    findings: list[QualityFinding] = []

    # Find all ICH references in text (e.g., "ICH Q3D", "ICH E6", "ICH M7")
    ich_refs = re.findall(r'ICH\s+([QSEM]\d+[A-Z]?(?:\([Rr]\d+\))?)', text, re.IGNORECASE)

    valid_count = 0
    invalid_count = 0

    for ref in ich_refs:
        # Normalize: strip R1/R2 suffix for lookup
        base_ref = re.sub(r'\([Rr]\d+\)', '', ref).strip().upper()
        if base_ref in guidelines:
            valid_count += 1
        else:
            invalid_count += 1
            findings.append(QualityFinding(
                severity="warning",
                location=f"ICH {ref}",
                message=f"ICH {ref} not found in guideline index. Verify the guideline identifier.",
                recommendation=f"Check if '{ref}' is the correct ICH guideline code.",
            ))

    # Check for common misreferences
    misref_patterns = [
        (r'\bICH\s+Q3E\b', "ICH Q3E does not exist. Did you mean Q3A, Q3B, Q3C, or Q3D?"),
        (r'\bICH\s+Q4\b', "ICH Q4 does not exist. Did you mean Q3D or Q5?"),
        (r'\bICH\s+E4\b', "ICH E4 does not exist as a standalone guideline."),
    ]
    for pattern, msg in misref_patterns:
        if re.search(pattern, text, re.IGNORECASE):
            invalid_count += 1
            findings.append(QualityFinding(
                severity="error",
                message=msg,
                recommendation="Verify the correct ICH guideline reference.",
            ))

    total = valid_count + invalid_count
    score = valid_count / total if total > 0 else 1.0

    return QualityCheck(
        check_name="ich_compliance",
        passed=invalid_count == 0,
        score=score,
        findings=findings,
        reference_data_version=index.get("version", "unknown"),
    )
