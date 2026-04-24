"""Test the routing advisor."""

from gxp_signal.route import get_routing_decision
from gxp_signal.taxonomy import ModelTier, RiskTier


def test_gxp_critical_enforces_premium():
    decision = get_routing_decision(RiskTier.GXP_CRITICAL, "REG_WRITING")
    assert decision.routing_decision == "premium_enforced"
    assert decision.model_tier == ModelTier.PREMIUM
    assert decision.allow_downgrade is False
    assert "claude-opus-4-6" in decision.recommended_model


def test_gxp_adjacent_permits_mid_tier():
    decision = get_routing_decision(RiskTier.GXP_ADJACENT, "CLINICAL_DATA")
    assert decision.routing_decision == "mid_tier_permitted"
    assert decision.model_tier == ModelTier.MID
    assert decision.allow_downgrade is False


def test_non_gxp_permits_economy():
    decision = get_routing_decision(RiskTier.NON_GXP, "INTERNAL_GENERAL")
    assert decision.routing_decision == "economy_permitted"
    assert decision.model_tier == ModelTier.ECONOMY
    assert decision.allow_downgrade is True


def test_fallback_routes_to_premium():
    decision = get_routing_decision(RiskTier.GXP_ADJACENT, "CLINICAL_DATA", is_fallback=True)
    assert decision.routing_decision == "fallback_triggered"
    assert decision.model_tier == ModelTier.PREMIUM


def test_rationale_includes_category():
    decision = get_routing_decision(RiskTier.GXP_CRITICAL, "PHARMACOVIGILANCE")
    assert "PHARMACOVIGILANCE" in decision.routing_rationale
