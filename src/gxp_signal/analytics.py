"""Cost analytics and waste reporting — spend analysis, savings projections, optimization recommendations."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from .adapters.base import MODEL_PRICING
from .audit import AuditEngine


_ECONOMY_MODEL_PRICING = {
    "anthropic": ("claude-haiku-4-5-20251001", MODEL_PRICING.get("claude-haiku-4-5-20251001", (0.80, 4.0))),
    "openai": ("gpt-4o-mini", MODEL_PRICING.get("gpt-4o-mini", (0.15, 0.60))),
}

_MID_MODEL_PRICING = {
    "anthropic": ("claude-sonnet-4-6", MODEL_PRICING.get("claude-sonnet-4-6", (3.0, 15.0))),
    "openai": ("gpt-4o", MODEL_PRICING.get("gpt-4o", (2.50, 10.0))),
}

_PREMIUM_MODEL_PRICING = {
    "anthropic": ("claude-opus-4-6", MODEL_PRICING.get("claude-opus-4-6", (15.0, 75.0))),
    "openai": ("gpt-4", MODEL_PRICING.get("gpt-4", (30.0, 60.0))),
}


@dataclass
class SpendByCategory:
    category: str
    risk_tier: str
    record_count: int = 0
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    actual_cost_usd: float = 0.0
    optimal_cost_usd: float = 0.0
    savings_usd: float = 0.0
    savings_pct: float = 0.0
    avg_latency_ms: float = 0.0
    models_used: dict[str, int] = field(default_factory=dict)


@dataclass
class WasteItem:
    record_id: str
    task_category: str
    risk_tier: str
    model_used: str
    recommended_tier: str
    actual_cost_usd: float
    optimal_cost_usd: float
    waste_usd: float
    reason: str


@dataclass
class CostAnalyticsReport:
    """Complete cost analytics report with spend breakdown and savings projections."""
    report_generated: str
    period_start: str | None
    period_end: str | None
    total_records: int = 0
    total_actual_cost_usd: float = 0.0
    total_optimal_cost_usd: float = 0.0
    total_savings_usd: float = 0.0
    savings_pct: float = 0.0
    spend_by_category: list[SpendByCategory] = field(default_factory=list)
    spend_by_risk_tier: dict[str, float] = field(default_factory=dict)
    spend_by_model: dict[str, float] = field(default_factory=dict)
    top_waste_items: list[WasteItem] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "report_generated": self.report_generated,
            "period_start": self.period_start,
            "period_end": self.period_end,
            "summary": {
                "total_records": self.total_records,
                "total_actual_cost_usd": round(self.total_actual_cost_usd, 4),
                "total_optimal_cost_usd": round(self.total_optimal_cost_usd, 4),
                "total_savings_usd": round(self.total_savings_usd, 4),
                "savings_pct": round(self.savings_pct, 1),
            },
            "spend_by_category": [
                {
                    "category": s.category,
                    "risk_tier": s.risk_tier,
                    "record_count": s.record_count,
                    "actual_cost_usd": round(s.actual_cost_usd, 4),
                    "optimal_cost_usd": round(s.optimal_cost_usd, 4),
                    "savings_usd": round(s.savings_usd, 4),
                    "savings_pct": round(s.savings_pct, 1),
                    "models_used": s.models_used,
                }
                for s in self.spend_by_category
            ],
            "spend_by_risk_tier": {k: round(v, 4) for k, v in self.spend_by_risk_tier.items()},
            "spend_by_model": {k: round(v, 4) for k, v in self.spend_by_model.items()},
            "top_waste_items": [
                {
                    "record_id": w.record_id,
                    "task_category": w.task_category,
                    "risk_tier": w.risk_tier,
                    "model_used": w.model_used,
                    "waste_usd": round(w.waste_usd, 6),
                    "reason": w.reason,
                }
                for w in self.top_waste_items[:20]
            ],
            "recommendations": self.recommendations,
        }


def generate_cost_report(
    audit_engine: AuditEngine,
    *,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    limit: int = 100000,
) -> CostAnalyticsReport:
    """Generate a full cost analytics report from audit records."""
    records = audit_engine.query(
        start_date=start_date,
        end_date=end_date,
        limit=limit,
    )

    report = CostAnalyticsReport(
        report_generated=datetime.now(tz=__import__('datetime').timezone.utc).isoformat(),
        period_start=start_date.isoformat() if start_date else None,
        period_end=end_date.isoformat() if end_date else None,
        total_records=len(records),
    )

    # Aggregate spend
    cat_tier_agg: dict[tuple[str, str], SpendByCategory] = {}
    waste_items: list[WasteItem] = []

    for r in records:
        cat = r.task_category
        tier = r.risk_tier
        cost = float(r.cost_usd or 0)
        model = r.model_id or "unknown"
        provider = r.model_provider or "unknown"
        in_tok = r.input_tokens or 0
        out_tok = r.output_tokens or 0
        latency = r.latency_ms or 0

        # Aggregate by category × tier
        key = (cat, tier)
        if key not in cat_tier_agg:
            cat_tier_agg[key] = SpendByCategory(category=cat, risk_tier=tier)
        agg = cat_tier_agg[key]
        agg.record_count += 1
        agg.total_input_tokens += in_tok
        agg.total_output_tokens += out_tok
        agg.actual_cost_usd += cost
        agg.avg_latency_ms += latency
        agg.models_used[model] = agg.models_used.get(model, 0) + 1

        # Aggregate by risk tier
        report.spend_by_risk_tier[tier] = report.spend_by_risk_tier.get(tier, 0.0) + cost

        # Aggregate by model
        report.spend_by_model[model] = report.spend_by_model.get(model, 0.0) + cost

        # Total
        report.total_actual_cost_usd += cost

        # Calculate optimal cost (what it should have cost with correct tier routing)
        optimal = _calculate_optimal_cost(tier, provider, in_tok, out_tok)
        report.total_optimal_cost_usd += optimal
        agg.optimal_cost_usd += optimal

        # Detect waste: premium model used for non-critical task
        if _is_waste(tier, model):
            waste = cost - optimal
            if waste > 0:
                waste_items.append(WasteItem(
                    record_id=r.record_id,
                    task_category=cat,
                    risk_tier=tier,
                    model_used=model,
                    recommended_tier=_recommended_tier_label(tier),
                    actual_cost_usd=cost,
                    optimal_cost_usd=optimal,
                    waste_usd=waste,
                    reason=_waste_reason(tier, model),
                ))

    # Finalize aggregations
    for agg in cat_tier_agg.values():
        if agg.record_count > 0:
            agg.avg_latency_ms /= agg.record_count
        agg.savings_usd = agg.actual_cost_usd - agg.optimal_cost_usd
        agg.savings_pct = (agg.savings_usd / agg.actual_cost_usd * 100) if agg.actual_cost_usd > 0 else 0.0

    report.spend_by_category = sorted(cat_tier_agg.values(), key=lambda s: -s.actual_cost_usd)
    report.total_savings_usd = report.total_actual_cost_usd - report.total_optimal_cost_usd
    report.savings_pct = (
        (report.total_savings_usd / report.total_actual_cost_usd * 100)
        if report.total_actual_cost_usd > 0 else 0.0
    )

    # Top waste items sorted by waste amount
    report.top_waste_items = sorted(waste_items, key=lambda w: -w.waste_usd)

    # Generate recommendations
    report.recommendations = _generate_recommendations(report)

    return report


def _calculate_optimal_cost(risk_tier: str, provider: str, in_tok: int, out_tok: int) -> float:
    """Calculate what a request should cost if routed to the correct tier model."""
    if risk_tier == "GXP_CRITICAL":
        pricing_map = _PREMIUM_MODEL_PRICING
    elif risk_tier == "GXP_ADJACENT":
        pricing_map = _MID_MODEL_PRICING
    else:
        pricing_map = _ECONOMY_MODEL_PRICING

    _, (in_rate, out_rate) = pricing_map.get(provider, pricing_map.get("anthropic", ("", (3.0, 15.0))))
    return (in_tok * in_rate + out_tok * out_rate) / 1_000_000


def _is_waste(risk_tier: str, model_id: str) -> bool:
    """Check if a model is overqualified for the risk tier."""
    premium_models = {"claude-opus-4-6", "gpt-4", "gpt-4-turbo"}
    mid_models = {"claude-sonnet-4-6", "gpt-4o"}

    if risk_tier == "NON_GXP" and model_id in (premium_models | mid_models):
        return True
    if risk_tier == "GXP_ADJACENT" and model_id in premium_models:
        return True
    return False


def _recommended_tier_label(risk_tier: str) -> str:
    if risk_tier == "NON_GXP":
        return "ECONOMY (Haiku / GPT-4o-mini)"
    if risk_tier == "GXP_ADJACENT":
        return "MID (Sonnet / GPT-4o)"
    return "PREMIUM (Opus / GPT-4)"


def _waste_reason(risk_tier: str, model_id: str) -> str:
    if risk_tier == "NON_GXP":
        return f"Non-GxP task using premium/mid model ({model_id}). Economy model sufficient."
    if risk_tier == "GXP_ADJACENT":
        return f"GxP-Adjacent task using premium model ({model_id}). Mid-tier model with quality gate sufficient."
    return ""


def _generate_recommendations(report: CostAnalyticsReport) -> list[str]:
    """Generate actionable optimization recommendations."""
    recs: list[str] = []

    if report.savings_pct >= 30:
        recs.append(
            f"HIGH OPPORTUNITY: {report.savings_pct:.0f}% cost reduction achievable "
            f"(${report.total_savings_usd:.2f} savings) by routing tasks to risk-appropriate model tiers."
        )
    elif report.savings_pct >= 10:
        recs.append(
            f"MODERATE OPPORTUNITY: {report.savings_pct:.0f}% cost reduction achievable "
            f"(${report.total_savings_usd:.2f} savings) through tier-optimized routing."
        )

    # Check for Non-GxP waste
    non_gxp_spend = report.spend_by_risk_tier.get("NON_GXP", 0.0)
    non_gxp_cats = [s for s in report.spend_by_category if s.risk_tier == "NON_GXP"]
    non_gxp_savings = sum(s.savings_usd for s in non_gxp_cats)
    if non_gxp_savings > 0:
        recs.append(
            f"Non-GxP tasks account for ${non_gxp_spend:.2f} in spend. "
            f"Routing to economy models saves ${non_gxp_savings:.2f} ({non_gxp_savings / non_gxp_spend * 100 if non_gxp_spend else 0:.0f}%)."
        )

    # Check for GxP-Adjacent waste
    adj_cats = [s for s in report.spend_by_category if s.risk_tier == "GXP_ADJACENT"]
    adj_savings = sum(s.savings_usd for s in adj_cats)
    if adj_savings > 0:
        recs.append(
            f"GxP-Adjacent tasks using premium models: ${adj_savings:.2f} recoverable "
            f"by routing to mid-tier models with quality validation."
        )

    # Model diversity
    if len(report.spend_by_model) == 1:
        model = list(report.spend_by_model.keys())[0]
        recs.append(
            f"All requests using a single model ({model}). "
            f"Multi-tier routing would reduce costs for lower-risk tasks."
        )

    if not recs:
        recs.append("Spend is already well-optimized for current risk tier distribution.")

    return recs
