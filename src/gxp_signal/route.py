"""Routing advisor — risk-stratified model selection with tier enforcement and fallback logic."""

from __future__ import annotations

from dataclasses import dataclass

from .config import GxPSignalConfig, RoutingConfig
from .taxonomy import ModelTier, RiskTier


@dataclass
class RoutingDecision:
    recommended_model: str
    routing_decision: str  # premium_enforced, mid_tier_permitted, economy_permitted, fallback_triggered
    routing_rationale: str
    model_tier: ModelTier
    allow_downgrade: bool


def get_routing_decision(
    risk_tier: RiskTier,
    task_category: str,
    config: GxPSignalConfig | None = None,
    *,
    is_fallback: bool = False,
) -> RoutingDecision:
    """Return a routing recommendation based on risk tier and config.

    Enforces hard floors: GxP-Critical tasks always get premium models.
    """
    routing = config.routing if config else RoutingConfig()

    if is_fallback:
        return RoutingDecision(
            recommended_model=routing.fallback_model,
            routing_decision="fallback_triggered",
            routing_rationale=(
                f"Fallback triggered for {task_category}: quality check failed on primary model. "
                f"Re-routing to fallback model ({routing.fallback_model})."
            ),
            model_tier=ModelTier.PREMIUM,
            allow_downgrade=False,
        )

    if risk_tier == RiskTier.GXP_CRITICAL:
        return RoutingDecision(
            recommended_model=routing.gxp_critical_model,
            routing_decision="premium_enforced",
            routing_rationale=(
                f"GxP-Critical task ({task_category}): premium model enforced. "
                f"No downgrade permitted regardless of cost optimization settings."
            ),
            model_tier=ModelTier.PREMIUM,
            allow_downgrade=False,
        )

    if risk_tier == RiskTier.GXP_ADJACENT:
        return RoutingDecision(
            recommended_model=routing.gxp_adjacent_model,
            routing_decision="mid_tier_permitted",
            routing_rationale=(
                f"GxP-Adjacent task ({task_category}): mid-tier model permitted with mandatory "
                f"quality validation. Fallback to premium ({routing.fallback_model}) if quality check fails."
            ),
            model_tier=ModelTier.MID,
            allow_downgrade=False,
        )

    # NON_GXP
    return RoutingDecision(
        recommended_model=routing.non_gxp_model,
        routing_decision="economy_permitted",
        routing_rationale=(
            f"Non-GxP task ({task_category}): economy model permitted. "
            f"Aggressive cost optimization allowed. Periodic spot-checks only."
        ),
        model_tier=ModelTier.ECONOMY,
        allow_downgrade=True,
    )
