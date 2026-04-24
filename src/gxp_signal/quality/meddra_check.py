"""MedDRA terminology checker — validates adverse event terms against MedDRA preferred terms."""

from __future__ import annotations

import json
from pathlib import Path

from ..schema import QualityCheck, QualityFinding

_REFERENCE_DIR = Path(__file__).parent.parent / "reference_data"
_MEDDRA_PATH = _REFERENCE_DIR / "meddra_terms.json"
_MEDDRA_STUB_PATH = _REFERENCE_DIR / "meddra_terms_stub.json"
_meddra_data: dict | None = None


def _load_meddra() -> dict:
    """Load the MedDRA index. Prefers production index; falls back to the stub
    distributed with the open-source release."""
    global _meddra_data
    if _meddra_data is None:
        path = _MEDDRA_PATH if _MEDDRA_PATH.exists() else _MEDDRA_STUB_PATH
        with open(path) as f:
            _meddra_data = json.load(f)
    return _meddra_data


# Common lay terms that should be MedDRA preferred terms
_LAY_TO_PT: dict[str, str] = {
    "stomach ache": "Abdominal pain",
    "stomach pain": "Abdominal pain",
    "belly ache": "Abdominal pain",
    "throwing up": "Vomiting",
    "feeling sick": "Nausea",
    "tiredness": "Fatigue",
    "itching": "Pruritus",
    "itchy": "Pruritus",
    "swelling": "Oedema peripheral",
    "high blood pressure": "Hypertension",
    "low blood count": "Anaemia",
    "low platelets": "Thrombocytopenia",
    "low white blood cells": "Neutropenia",
    "shortness of breath": "Dyspnoea",
    "trouble breathing": "Dyspnoea",
    "difficulty breathing": "Dyspnoea",
    "chest pain": "Angina pectoris",
    "heart attack": "Myocardial infarction",
    "blood clot": "Deep vein thrombosis",
    "allergic reaction": "Drug hypersensitivity",
    "liver damage": "Hepatotoxicity",
    "kidney failure": "Acute kidney injury",
    "skin rash": "Rash",
    "joint pain": "Arthralgia",
    "sleeplessness": "Insomnia",
    "loose stools": "Diarrhoea",
    "runny nose": "Nasopharyngitis",
}


def check_meddra_terminology(text: str) -> QualityCheck:
    """Check that adverse event terms use MedDRA preferred terms, not lay language."""
    meddra = _load_meddra()
    pt_names = {name.lower() for name in meddra["common_preferred_terms"]}
    findings: list[QualityFinding] = []

    text_lower = text.lower()

    # Check for lay terms that should be MedDRA PTs
    lay_found = 0
    for lay_term, pt in _LAY_TO_PT.items():
        if lay_term in text_lower:
            lay_found += 1
            findings.append(QualityFinding(
                severity="warning",
                location=f'"{lay_term}"',
                message=f'Lay term "{lay_term}" detected. Use MedDRA preferred term "{pt}" in regulated documents.',
                recommendation=f'Replace "{lay_term}" with "{pt}".',
            ))

    # Check for valid MedDRA PTs present (positive signal)
    pt_found = sum(1 for pt in pt_names if pt in text_lower)

    # Score: penalize lay terms, reward proper PT usage
    total_terms = pt_found + lay_found
    if total_terms > 0:
        score = pt_found / total_terms
    else:
        score = 1.0  # No AE terms at all — not a PV document, passes by default

    return QualityCheck(
        check_name="meddra_check",
        passed=lay_found == 0,
        score=round(score, 2),
        findings=findings,
        reference_data_version=f"MedDRA v{meddra.get('version', 'unknown')}",
    )
