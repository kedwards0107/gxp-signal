"""CTD structure checker — validates section references against the CTD hierarchy."""

from __future__ import annotations

import json
import re
from pathlib import Path

from ..schema import QualityCheck, QualityFinding

_REFERENCE_DIR = Path(__file__).parent.parent / "reference_data"
_CTD_PATH = _REFERENCE_DIR / "ctd_structure.json"
_CTD_STUB_PATH = _REFERENCE_DIR / "ctd_structure_stub.json"
_ctd_data: dict | None = None


def _load_ctd() -> dict:
    """Load the CTD structure. Prefers production index; falls back to the stub
    distributed with the open-source release."""
    global _ctd_data
    if _ctd_data is None:
        path = _CTD_PATH if _CTD_PATH.exists() else _CTD_STUB_PATH
        with open(path) as f:
            _ctd_data = json.load(f)
    return _ctd_data


def _get_all_section_ids(ctd: dict) -> set[str]:
    """Extract all valid section IDs from CTD structure."""
    ids: set[str] = set()
    for module_num, module in ctd["modules"].items():
        ids.add(module_num)
        for section_id in module.get("sections", {}):
            ids.add(section_id)
    return ids


def check_ctd_structure(text: str) -> QualityCheck:
    """Validate CTD module/section references in text."""
    ctd = _load_ctd()
    valid_sections = _get_all_section_ids(ctd)
    findings: list[QualityFinding] = []

    # Find CTD section references: "Module 2.5", "Section 3.2.P.5", "3.2.S.4.1", etc.
    section_patterns = [
        r'[Mm]odule\s+(\d+(?:\.\d+)*)',
        r'[Ss]ection\s+(\d+(?:\.\d+)*(?:\.[A-Z](?:\.\d+)*)*)' ,
        r'\b(3\.2\.[PS](?:\.\d+)*)\b',
        r'\b(2\.\d+(?:\.\d+)*)\b',
    ]

    referenced_sections: list[str] = []
    for pattern in section_patterns:
        matches = re.findall(pattern, text)
        referenced_sections.extend(matches)

    valid_count = 0
    invalid_count = 0

    seen = set()
    for ref in referenced_sections:
        ref_clean = ref.strip().upper() if any(c.isalpha() for c in ref) else ref.strip()
        if ref_clean in seen:
            continue
        seen.add(ref_clean)

        # Check if section exists in CTD
        if ref_clean in valid_sections or ref_clean.lower() in {s.lower() for s in valid_sections}:
            valid_count += 1
        else:
            # Check partial match (e.g., "3.2.P" is valid even if exact subsection isn't listed)
            partial_match = any(ref_clean.startswith(s) or s.startswith(ref_clean) for s in valid_sections)
            if partial_match:
                valid_count += 1
            else:
                invalid_count += 1
                findings.append(QualityFinding(
                    severity="warning",
                    location=ref_clean,
                    message=f"CTD section reference '{ref_clean}' not found in CTD structure.",
                    recommendation="Verify the correct CTD module and section number.",
                ))

    total = valid_count + invalid_count
    score = valid_count / total if total > 0 else 1.0

    return QualityCheck(
        check_name="ctd_structure",
        passed=invalid_count == 0,
        score=round(score, 2),
        findings=findings,
        reference_data_version=ctd.get("version", "unknown"),
    )
