"""Test the domain quality validation engine and all quality checkers."""

from __future__ import annotations

from gxp_signal.validate import validate
from gxp_signal.quality.ich_compliance import check_ich_compliance
from gxp_signal.quality.meddra_check import check_meddra_terminology
from gxp_signal.quality.ctd_structure import check_ctd_structure
from gxp_signal.quality.claims_check import check_claims
from gxp_signal.quality.citation_check import check_citations


class TestICHCompliance:
    def test_valid_ich_references(self):
        text = "This study was conducted per ICH Q3D guidelines for elemental impurities and ICH E6 for GCP."
        result = check_ich_compliance(text)
        assert result.passed is True
        assert result.score == 1.0

    def test_invalid_ich_reference(self):
        text = "The analysis follows ICH Q3E requirements."
        result = check_ich_compliance(text)
        assert result.passed is False
        assert len(result.findings) > 0

    def test_mixed_valid_and_invalid(self):
        text = "Per ICH Q3D for elemental impurities and ICH Q99 for other requirements."
        result = check_ich_compliance(text)
        assert result.passed is False
        assert result.score < 1.0

    def test_no_ich_references(self):
        text = "The drug substance was manufactured at the approved facility."
        result = check_ich_compliance(text)
        assert result.passed is True
        assert result.score == 1.0


class TestMedDRACheck:
    def test_proper_meddra_terms(self):
        text = "The most common adverse events were Headache, Nausea, and Fatigue."
        result = check_meddra_terminology(text)
        assert result.passed is True

    def test_lay_terms_detected(self):
        text = "The patient reported stomach ache and tiredness after the first dose."
        result = check_meddra_terminology(text)
        assert result.passed is False
        assert len(result.findings) >= 2

    def test_lay_term_suggests_replacement(self):
        text = "The patient experienced shortness of breath."
        result = check_meddra_terminology(text)
        assert result.passed is False
        assert any("Dyspnoea" in f.recommendation for f in result.findings)

    def test_no_ae_terms(self):
        text = "The manufacturing process uses a continuous flow reactor."
        result = check_meddra_terminology(text)
        assert result.passed is True


class TestCTDStructure:
    def test_valid_ctd_sections(self):
        text = "Module 2.5 provides the clinical overview. Section 3.2.P.5 covers drug product control."
        result = check_ctd_structure(text)
        assert result.passed is True

    def test_valid_subsection(self):
        text = "The stability data is presented in Section 3.2.P.8."
        result = check_ctd_structure(text)
        assert result.passed is True

    def test_invalid_section(self):
        text = "Data is presented in Section 6.9.1 of the submission."
        result = check_ctd_structure(text)
        # 6.9.1 doesn't exist in CTD
        assert result.score < 1.0

    def test_no_ctd_references(self):
        text = "The adverse event profile was consistent with the known safety profile."
        result = check_ctd_structure(text)
        assert result.passed is True


class TestClaimsCheck:
    def test_clean_text_passes(self):
        text = "The study results suggest that the drug may reduce the risk of progression (HR 0.67, 95% CI 0.52-0.86, p=0.002)."
        result = check_claims(text)
        assert result.passed is True

    def test_absolute_cure_claim_fails(self):
        text = "This drug cures the disease completely."
        result = check_claims(text)
        assert result.passed is False
        assert any(f.severity == "error" for f in result.findings)

    def test_no_side_effects_claim_fails(self):
        text = "The treatment has no side effects."
        result = check_claims(text)
        assert result.passed is False

    def test_promotional_language_warned(self):
        text = "This is a miracle drug that is the best in class treatment available."
        result = check_claims(text)
        assert len(result.findings) > 0

    def test_strong_claim_without_hedging(self):
        text = "The drug reduces the risk of mortality."
        result = check_claims(text)
        assert any("hedging" in f.message.lower() for f in result.findings)

    def test_strong_claim_with_hedging(self):
        text = "The study suggests the drug may reduce the risk of mortality (p=0.03)."
        result = check_claims(text)
        assert not any("hedging" in f.message.lower() for f in result.findings)


class TestCitationCheck:
    def test_valid_bracket_citations(self):
        text = "As shown previously [1], the compound is stable [2]. References: 1. Smith et al. 2024. 2. Jones et al. 2023."
        result = check_citations(text)
        assert result.passed is True

    def test_citation_gap(self):
        text = "Results confirm findings [1] and extend previous work [3]."
        result = check_citations(text)
        # Missing [2]
        has_gap_finding = any("gap" in f.message.lower() for f in result.findings)
        assert has_gap_finding

    def test_claims_without_citations(self):
        text = "Studies have shown that this compound improves survival."
        result = check_citations(text)
        assert any("no citations" in f.message.lower() for f in result.findings)

    def test_no_claims_no_citations_ok(self):
        text = "The batch formula consists of active ingredient, excipient A, and excipient B."
        result = check_citations(text)
        assert result.passed is True
        assert result.score == 1.0


class TestValidateOrchestrator:
    def test_validate_reg_writing(self):
        text = (
            "Per ICH Q3D, elemental impurities were assessed. "
            "Section 3.2.P.5 presents the drug product specifications. "
            "Smith et al. (2024) confirmed the results."
        )
        result = validate(text, task_category="REG_WRITING")
        assert result.score > 0
        assert len(result.checks) == 4  # ich, ctd, claims, citation

    def test_validate_pharmacovigilance(self):
        text = "The patient experienced Headache and Nausea. These are known adverse reactions."
        result = validate(text, task_category="PHARMACOVIGILANCE")
        assert len(result.checks) == 3  # meddra, claims, citation

    def test_validate_internal_no_checks(self):
        text = "Please schedule a meeting for next Tuesday."
        result = validate(text, task_category="INTERNAL_GENERAL")
        assert result.passed is True
        assert result.score == 1.0
        assert len(result.checks) == 0

    def test_validate_specific_checks(self):
        text = "ICH Q3D compliance was verified."
        result = validate(text, checks=["ich_compliance"])
        assert len(result.checks) == 1
        assert result.checks[0].check_name == "ich_compliance"

    def test_validate_all_checks(self):
        text = "Per ICH Q3D in Module 3.2.P.5, Headache was reported [1]. 1. Smith 2024."
        result = validate(text)
        assert len(result.checks) == 5

    def test_to_dict_serializable(self):
        text = "ICH Q3D compliance verified in Section 3.2.P.5."
        result = validate(text, task_category="REG_WRITING")
        d = result.to_dict()
        assert "score" in d
        assert "passed" in d
        assert "checks" in d
