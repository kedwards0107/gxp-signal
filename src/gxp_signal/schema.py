"""Audit record schema — Pydantic models and SQLAlchemy ORM for 21 CFR Part 11 / EU Annex 11 compliance."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field, field_validator
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase


# ---------------------------------------------------------------------------
# SQLAlchemy ORM Model
# ---------------------------------------------------------------------------
class Base(DeclarativeBase):
    pass


class AuditRecord(Base):
    """Append-only audit record. No UPDATE or DELETE permitted."""

    __tablename__ = "audit_records"

    record_id = Column(String(36), primary_key=True, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False)

    # Identity
    user_id = Column(String(128), nullable=False)
    api_key_id = Column(String(64), nullable=False)
    session_id = Column(String(128), nullable=True)

    # Provider
    gateway_provider = Column(String(32), nullable=False)
    model_provider = Column(String(32), nullable=False)
    model_id = Column(String(64), nullable=False)
    model_version = Column(String(64), nullable=True)

    # Classification
    task_category = Column(String(32), nullable=False)
    task_subtask = Column(String(64), nullable=True)
    risk_tier = Column(String(16), nullable=False)
    classification_confidence = Column(Numeric(3, 2), nullable=False)
    classification_method = Column(String(16), nullable=False)

    # Integrity hashes
    prompt_hash = Column(String(64), nullable=False)
    response_hash = Column(String(64), nullable=False)

    # Metrics
    input_tokens = Column(Integer, nullable=False)
    output_tokens = Column(Integer, nullable=False)
    cost_usd = Column(Numeric(10, 6), nullable=False)
    latency_ms = Column(Integer, nullable=False)

    # Routing
    routing_decision = Column(String(32), nullable=False)
    routing_rationale = Column(Text, nullable=False)

    # Quality
    quality_score = Column(Numeric(3, 2), nullable=True)
    quality_passed = Column(Boolean, nullable=True)
    quality_details = Column(JSON, nullable=True)

    # Security
    security_flags = Column(JSON, nullable=True)

    # Fallback
    is_fallback = Column(Boolean, nullable=False, default=False)
    fallback_from_record_id = Column(String(36), nullable=True)

    # Shadow evaluation
    is_shadow_eval = Column(Boolean, nullable=False, default=False)
    shadow_reference_record_id = Column(String(36), nullable=True)

    # Gateway optimization
    suggested_log_level = Column(String(16), nullable=True)

    # Decision tagging
    decision_tags = Column(JSON, nullable=True)

    # Customer metadata
    endpoint_id = Column(String(128), nullable=True)
    metadata_json = Column(JSON, nullable=True)

    __table_args__ = (
        Index("ix_audit_created_at", "created_at"),
        Index("ix_audit_user_id", "user_id"),
        Index("ix_audit_task_category", "task_category"),
        Index("ix_audit_risk_tier", "risk_tier"),
        Index("ix_audit_session_id", "session_id"),
    )


# ---------------------------------------------------------------------------
# Quality Details sub-schema (stored as JSON)
# ---------------------------------------------------------------------------
class QualityFinding(BaseModel):
    severity: str = Field(..., pattern=r"^(error|warning|info)$")
    location: str = ""
    message: str
    recommendation: str = ""


class QualityCheck(BaseModel):
    check_name: str
    passed: bool
    score: float = Field(ge=0.0, le=1.0)
    findings: list[QualityFinding] = Field(default_factory=list)
    reference_data_version: str = ""


class QualityDetails(BaseModel):
    checks: list[QualityCheck] = Field(default_factory=list)

    @property
    def overall_score(self) -> float:
        if not self.checks:
            return 1.0  # No checks = passes by default
        return sum(c.score for c in self.checks) / len(self.checks)

    @property
    def all_passed(self) -> bool:
        if not self.checks:
            return True
        return all(c.passed for c in self.checks)


# ---------------------------------------------------------------------------
# Security Flags sub-schema
# ---------------------------------------------------------------------------
class SecurityFlags(BaseModel):
    injection_detected: bool = False
    pii_detected: bool = False
    phi_detected: bool = False
    proprietary_data_flag: bool = False


# ---------------------------------------------------------------------------
# Pydantic model for API input validation
# ---------------------------------------------------------------------------
class AuditRecordCreate(BaseModel):
    """Validated input for creating a new audit record."""

    user_id: str = Field(..., min_length=1, max_length=128)
    api_key_id: str = Field(..., min_length=1, max_length=64)
    session_id: str | None = None

    gateway_provider: str = Field(..., max_length=32)
    model_provider: str = Field(..., max_length=32)
    model_id: str = Field(..., max_length=64)
    model_version: str | None = None

    task_category: str = Field(..., max_length=32)
    task_subtask: str | None = None
    risk_tier: str = Field(..., pattern=r"^(GXP_CRITICAL|GXP_ADJACENT|NON_GXP)$")
    classification_confidence: Decimal = Field(ge=Decimal("0.00"), le=Decimal("1.00"))
    classification_method: str = Field(..., pattern=r"^(keyword|contextual|manual_override|endpoint_default)$")

    prompt_hash: str = Field(..., min_length=64, max_length=64)
    response_hash: str = Field(..., min_length=64, max_length=64)

    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    cost_usd: Decimal = Field(ge=Decimal("0.000000"))
    latency_ms: int = Field(ge=0)

    routing_decision: str = Field(..., max_length=32)
    routing_rationale: str

    quality_score: float | None = None
    quality_passed: bool | None = None
    quality_details: dict[str, Any] | None = None

    security_flags: dict[str, Any] | None = None

    is_fallback: bool = False
    fallback_from_record_id: str | None = None

    is_shadow_eval: bool = False
    shadow_reference_record_id: str | None = None

    suggested_log_level: str | None = None
    decision_tags: list[str] | None = None

    endpoint_id: str | None = None
    metadata: dict[str, Any] | None = None

    @field_validator("prompt_hash", "response_hash")
    @classmethod
    def validate_hex_hash(cls, v: str) -> str:
        if not all(c in "0123456789abcdef" for c in v.lower()):
            raise ValueError("Hash must be a valid hex string")
        return v.lower()

    def to_orm(self) -> AuditRecord:
        """Convert validated Pydantic model to SQLAlchemy ORM instance."""
        return AuditRecord(
            record_id=str(uuid.uuid4()),
            created_at=datetime.now(timezone.utc),
            user_id=self.user_id,
            api_key_id=self.api_key_id,
            session_id=self.session_id,
            gateway_provider=self.gateway_provider,
            model_provider=self.model_provider,
            model_id=self.model_id,
            model_version=self.model_version,
            task_category=self.task_category,
            task_subtask=self.task_subtask,
            risk_tier=self.risk_tier,
            classification_confidence=self.classification_confidence,
            classification_method=self.classification_method,
            prompt_hash=self.prompt_hash,
            response_hash=self.response_hash,
            input_tokens=self.input_tokens,
            output_tokens=self.output_tokens,
            cost_usd=self.cost_usd,
            latency_ms=self.latency_ms,
            routing_decision=self.routing_decision,
            routing_rationale=self.routing_rationale,
            quality_score=self.quality_score,
            quality_passed=self.quality_passed,
            quality_details=self.quality_details,
            security_flags=self.security_flags,
            is_fallback=self.is_fallback,
            fallback_from_record_id=self.fallback_from_record_id,
            is_shadow_eval=self.is_shadow_eval,
            shadow_reference_record_id=self.shadow_reference_record_id,
            suggested_log_level=self.suggested_log_level,
            decision_tags=self.decision_tags,
            endpoint_id=self.endpoint_id,
            metadata_json=self.metadata,
        )
