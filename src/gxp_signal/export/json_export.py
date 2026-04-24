"""JSON compliance export — generates structured audit exports for system integration."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from ..audit import AuditEngine
from ..schema import AuditRecord


def export_json(
    audit_engine: AuditEngine,
    output_path: str | Path | None = None,
    *,
    user_id: str | None = None,
    task_category: str | None = None,
    risk_tier: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    limit: int = 10000,
    indent: int = 2,
) -> str:
    """Export audit records as JSON.

    Returns JSON string. Optionally writes to output_path.
    Per 21 CFR Part 11 §11.10(b): accurate and complete copies in electronic form.
    """
    records = audit_engine.query(
        user_id=user_id,
        task_category=task_category,
        risk_tier=risk_tier,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
    )

    export_data = {
        "export_metadata": {
            "export_timestamp": datetime.now(tz=__import__('datetime').timezone.utc).isoformat(),
            "record_count": len(records),
            "filters": {
                "user_id": user_id,
                "task_category": task_category,
                "risk_tier": risk_tier,
                "start_date": start_date.isoformat() if start_date else None,
                "end_date": end_date.isoformat() if end_date else None,
            },
            "schema_version": "1.0",
        },
        "records": [_record_to_dict(r) for r in records],
    }

    json_content = json.dumps(export_data, indent=indent, default=str)

    if output_path is not None:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json_content, encoding="utf-8")

    return json_content


def _record_to_dict(record: AuditRecord) -> dict[str, Any]:
    """Convert an ORM record to a JSON-serializable dict."""
    return {
        "record_id": record.record_id,
        "created_at": record.created_at.isoformat() if record.created_at else None,
        "user_id": record.user_id,
        "api_key_id": record.api_key_id,
        "session_id": record.session_id,
        "gateway_provider": record.gateway_provider,
        "model_provider": record.model_provider,
        "model_id": record.model_id,
        "model_version": record.model_version,
        "task_category": record.task_category,
        "task_subtask": record.task_subtask,
        "risk_tier": record.risk_tier,
        "classification_confidence": float(record.classification_confidence) if record.classification_confidence else None,
        "classification_method": record.classification_method,
        "prompt_hash": record.prompt_hash,
        "response_hash": record.response_hash,
        "input_tokens": record.input_tokens,
        "output_tokens": record.output_tokens,
        "cost_usd": float(record.cost_usd) if record.cost_usd else None,
        "latency_ms": record.latency_ms,
        "routing_decision": record.routing_decision,
        "routing_rationale": record.routing_rationale,
        "quality_score": float(record.quality_score) if record.quality_score else None,
        "quality_passed": record.quality_passed,
        "quality_details": record.quality_details,
        "security_flags": record.security_flags,
        "is_fallback": record.is_fallback,
        "fallback_from_record_id": record.fallback_from_record_id,
        "is_shadow_eval": record.is_shadow_eval,
        "shadow_reference_record_id": record.shadow_reference_record_id,
        "endpoint_id": record.endpoint_id,
        "metadata": record.metadata_json,
    }
