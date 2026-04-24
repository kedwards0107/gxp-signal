"""CSV compliance export — generates audit-ready CSV reports from the audit database."""

from __future__ import annotations

import csv
import io
from datetime import datetime
from pathlib import Path

from ..audit import AuditEngine


# Column order matches audit schema document for inspection readiness
EXPORT_COLUMNS = [
    "record_id",
    "created_at",
    "user_id",
    "api_key_id",
    "session_id",
    "gateway_provider",
    "model_provider",
    "model_id",
    "model_version",
    "task_category",
    "task_subtask",
    "risk_tier",
    "classification_confidence",
    "classification_method",
    "prompt_hash",
    "response_hash",
    "input_tokens",
    "output_tokens",
    "cost_usd",
    "latency_ms",
    "routing_decision",
    "routing_rationale",
    "quality_score",
    "quality_passed",
    "is_fallback",
    "fallback_from_record_id",
    "is_shadow_eval",
    "shadow_reference_record_id",
    "endpoint_id",
]


def export_csv(
    audit_engine: AuditEngine,
    output_path: str | Path | None = None,
    *,
    user_id: str | None = None,
    task_category: str | None = None,
    risk_tier: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    limit: int = 10000,
) -> str:
    """Export audit records to CSV format.

    Returns CSV as a string. Optionally writes to output_path.
    Produces 21 CFR Part 11 §11.10(b) compliant human-readable records.
    """
    records = audit_engine.query(
        user_id=user_id,
        task_category=task_category,
        risk_tier=risk_tier,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
    )

    output = io.StringIO()
    writer = csv.writer(output)

    # Header row
    writer.writerow(EXPORT_COLUMNS)

    # Data rows
    for record in records:
        row = []
        for col in EXPORT_COLUMNS:
            value = getattr(record, col, None)
            if isinstance(value, datetime):
                value = value.isoformat()
            elif isinstance(value, bool):
                value = str(value).upper()
            elif value is None:
                value = ""
            row.append(str(value))
        writer.writerow(row)

    csv_content = output.getvalue()

    if output_path is not None:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(csv_content, encoding="utf-8")

    return csv_content


def export_summary_csv(
    audit_engine: AuditEngine,
    output_path: str | Path | None = None,
    *,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> str:
    """Export a summary report: record counts, cost, and tokens by category and risk tier."""
    records = audit_engine.query(
        start_date=start_date,
        end_date=end_date,
        limit=100000,
    )

    # Aggregate by category × risk tier
    summary: dict[tuple[str, str], dict] = {}
    for r in records:
        key = (r.task_category, r.risk_tier)
        if key not in summary:
            summary[key] = {
                "count": 0,
                "total_input_tokens": 0,
                "total_output_tokens": 0,
                "total_cost_usd": 0.0,
                "avg_latency_ms": 0,
                "quality_pass_count": 0,
                "quality_checked_count": 0,
            }
        s = summary[key]
        s["count"] += 1
        s["total_input_tokens"] += r.input_tokens or 0
        s["total_output_tokens"] += r.output_tokens or 0
        s["total_cost_usd"] += float(r.cost_usd or 0)
        s["avg_latency_ms"] += r.latency_ms or 0
        if r.quality_passed is not None:
            s["quality_checked_count"] += 1
            if r.quality_passed:
                s["quality_pass_count"] += 1

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "task_category", "risk_tier", "record_count",
        "total_input_tokens", "total_output_tokens",
        "total_cost_usd", "avg_latency_ms",
        "quality_pass_rate",
    ])

    for (cat, tier), s in sorted(summary.items()):
        avg_latency = s["avg_latency_ms"] / s["count"] if s["count"] > 0 else 0
        pass_rate = (
            f"{s['quality_pass_count'] / s['quality_checked_count']:.0%}"
            if s["quality_checked_count"] > 0
            else "N/A"
        )
        writer.writerow([
            cat, tier, s["count"],
            s["total_input_tokens"], s["total_output_tokens"],
            f"{s['total_cost_usd']:.6f}", f"{avg_latency:.0f}",
            pass_rate,
        ])

    csv_content = output.getvalue()
    if output_path:
        Path(output_path).write_text(csv_content, encoding="utf-8")
    return csv_content
