"""Audit engine — append-only record creation, SHA-256 hashing, database operations.

Implements 21 CFR Part 11 §11.10(e) append-only audit trail and EU GMP Annex 11 Clause 9.
No UPDATE or DELETE operations are permitted on audit records.
"""

from __future__ import annotations

import hashlib
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker

from .schema import AuditRecord, AuditRecordCreate, Base


class AuditEngine:
    """Manages audit record creation and retrieval. Enforces append-only semantics."""

    def __init__(self, database_url: str = "sqlite:///gxp_signal.db") -> None:
        self._engine = create_engine(database_url, echo=False)
        self._SessionFactory = sessionmaker(bind=self._engine, expire_on_commit=False)
        self._is_sqlite = database_url.startswith("sqlite")

        if self._is_sqlite:
            @event.listens_for(self._engine, "connect")
            def set_sqlite_pragma(dbapi_connection: Any, connection_record: Any) -> None:
                cursor = dbapi_connection.cursor()
                cursor.execute("PRAGMA journal_mode=WAL")
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.close()

        Base.metadata.create_all(self._engine)
        self._install_append_only_triggers()

    def _install_append_only_triggers(self) -> None:
        """Install database triggers that prevent UPDATE and DELETE on audit_records.

        Enforces 21 CFR Part 11 §11.10(e): records shall not be obscured.
        Supports both SQLite and PostgreSQL.
        """
        with self._engine.connect() as conn:
            if self._is_sqlite:
                conn.execute(text("""
                    CREATE TRIGGER IF NOT EXISTS prevent_audit_update
                    BEFORE UPDATE ON audit_records
                    BEGIN
                        SELECT RAISE(ABORT, 'UPDATE not permitted on audit_records: append-only table');
                    END
                """))
                conn.execute(text("""
                    CREATE TRIGGER IF NOT EXISTS prevent_audit_delete
                    BEFORE DELETE ON audit_records
                    BEGIN
                        SELECT RAISE(ABORT, 'DELETE not permitted on audit_records: append-only table');
                    END
                """))
            else:
                # PostgreSQL (and other databases with PL/pgSQL)
                conn.execute(text("""
                    CREATE OR REPLACE FUNCTION prevent_audit_modification()
                    RETURNS TRIGGER AS $$
                    BEGIN
                        RAISE EXCEPTION 'Modification not permitted on audit_records: append-only table';
                        RETURN NULL;
                    END;
                    $$ LANGUAGE plpgsql
                """))
                conn.execute(text("""
                    DO $$ BEGIN
                        IF NOT EXISTS (
                            SELECT 1 FROM pg_trigger WHERE tgname = 'prevent_audit_update'
                        ) THEN
                            CREATE TRIGGER prevent_audit_update
                            BEFORE UPDATE ON audit_records
                            FOR EACH ROW EXECUTE FUNCTION prevent_audit_modification();
                        END IF;
                    END $$
                """))
                conn.execute(text("""
                    DO $$ BEGIN
                        IF NOT EXISTS (
                            SELECT 1 FROM pg_trigger WHERE tgname = 'prevent_audit_delete'
                        ) THEN
                            CREATE TRIGGER prevent_audit_delete
                            BEFORE DELETE ON audit_records
                            FOR EACH ROW EXECUTE FUNCTION prevent_audit_modification();
                        END IF;
                    END $$
                """))
            conn.commit()

    def log(
        self,
        *,
        user_id: str,
        api_key_id: str,
        gateway_provider: str,
        model_provider: str,
        model_id: str,
        task_category: str,
        risk_tier: str,
        classification_confidence: float,
        classification_method: str,
        prompt_text: str,
        response_text: str,
        input_tokens: int,
        output_tokens: int,
        cost_usd: float,
        latency_ms: int,
        routing_decision: str,
        routing_rationale: str,
        session_id: str | None = None,
        model_version: str | None = None,
        task_subtask: str | None = None,
        quality_score: float | None = None,
        quality_passed: bool | None = None,
        quality_details: dict[str, Any] | None = None,
        security_flags: dict[str, Any] | None = None,
        is_fallback: bool = False,
        fallback_from_record_id: str | None = None,
        is_shadow_eval: bool = False,
        shadow_reference_record_id: str | None = None,
        suggested_log_level: str | None = None,
        decision_tags: list[str] | None = None,
        endpoint_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        """Create an immutable audit record. Returns the record_id (UUID).

        Computes SHA-256 hashes of prompt and response for data integrity
        verification per 21 CFR Part 11 §11.10(h).
        """
        prompt_hash = compute_sha256(prompt_text)
        response_hash = compute_sha256(response_text)

        validated = AuditRecordCreate(
            user_id=user_id,
            api_key_id=api_key_id,
            session_id=session_id,
            gateway_provider=gateway_provider,
            model_provider=model_provider,
            model_id=model_id,
            model_version=model_version,
            task_category=task_category,
            task_subtask=task_subtask,
            risk_tier=risk_tier,
            classification_confidence=Decimal(str(round(classification_confidence, 2))),
            classification_method=classification_method,
            prompt_hash=prompt_hash,
            response_hash=response_hash,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=Decimal(str(round(cost_usd, 6))),
            latency_ms=latency_ms,
            routing_decision=routing_decision,
            routing_rationale=routing_rationale,
            quality_score=quality_score,
            quality_passed=quality_passed,
            quality_details=quality_details,
            security_flags=security_flags,
            is_fallback=is_fallback,
            fallback_from_record_id=fallback_from_record_id,
            is_shadow_eval=is_shadow_eval,
            shadow_reference_record_id=shadow_reference_record_id,
            suggested_log_level=suggested_log_level,
            decision_tags=decision_tags,
            endpoint_id=endpoint_id,
            metadata=metadata,
        )

        record = validated.to_orm()

        with self._SessionFactory() as session:
            session.add(record)
            session.commit()
            # Expunge so the object is usable outside the session
            session.expunge(record)

        return record.record_id  # type: ignore[return-value]

    def get(self, record_id: str) -> AuditRecord | None:
        """Retrieve a single audit record by ID."""
        with self._SessionFactory() as session:
            record = session.get(AuditRecord, record_id)
            if record is not None:
                session.expunge(record)
            return record

    def query(
        self,
        *,
        user_id: str | None = None,
        task_category: str | None = None,
        risk_tier: str | None = None,
        session_id: str | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[AuditRecord]:
        """Query audit records with filters. Returns detached list of records."""
        with self._SessionFactory() as session:
            q = session.query(AuditRecord)
            if user_id:
                q = q.filter(AuditRecord.user_id == user_id)
            if task_category:
                q = q.filter(AuditRecord.task_category == task_category)
            if risk_tier:
                q = q.filter(AuditRecord.risk_tier == risk_tier)
            if session_id:
                q = q.filter(AuditRecord.session_id == session_id)
            if start_date:
                q = q.filter(AuditRecord.created_at >= start_date)
            if end_date:
                q = q.filter(AuditRecord.created_at <= end_date)
            q = q.order_by(AuditRecord.created_at.desc())
            records = list(q.offset(offset).limit(limit).all())
            # Expunge all records so they're usable outside the session
            for r in records:
                session.expunge(r)
            return records

    def count(
        self,
        *,
        task_category: str | None = None,
        risk_tier: str | None = None,
    ) -> int:
        """Count audit records matching filters."""
        with self._SessionFactory() as session:
            q = session.query(AuditRecord)
            if task_category:
                q = q.filter(AuditRecord.task_category == task_category)
            if risk_tier:
                q = q.filter(AuditRecord.risk_tier == risk_tier)
            return q.count()

    def search(
        self,
        *,
        user_id: str | None = None,
        task_category: str | None = None,
        risk_tier: str | None = None,
        session_id: str | None = None,
        decision_tag: str | None = None,
        suggested_log_level: str | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[AuditRecord]:
        """Search audit records with extended filters including decision tags and log level.

        This extends query() with support for decision_tag filtering (searches within
        the JSON array) and suggested_log_level filtering.
        """
        with self._SessionFactory() as session:
            q = session.query(AuditRecord)
            if user_id:
                q = q.filter(AuditRecord.user_id == user_id)
            if task_category:
                q = q.filter(AuditRecord.task_category == task_category)
            if risk_tier:
                q = q.filter(AuditRecord.risk_tier == risk_tier)
            if session_id:
                q = q.filter(AuditRecord.session_id == session_id)
            if suggested_log_level:
                q = q.filter(AuditRecord.suggested_log_level == suggested_log_level)
            if decision_tag:
                if self._is_sqlite:
                    # SQLite: use instr on the JSON text representation
                    q = q.filter(
                        AuditRecord.decision_tags.isnot(None),
                        text("instr(audit_records.decision_tags, :tag) > 0").bindparams(tag=f'"{decision_tag}"'),
                    )
                else:
                    q = q.filter(AuditRecord.decision_tags.contains([decision_tag]))
            if start_date:
                q = q.filter(AuditRecord.created_at >= start_date)
            if end_date:
                q = q.filter(AuditRecord.created_at <= end_date)
            q = q.order_by(AuditRecord.created_at.desc())
            records = list(q.offset(offset).limit(limit).all())
            for r in records:
                session.expunge(r)
            return records

    def verify_integrity(self, record_id: str, prompt_text: str, response_text: str) -> bool:
        """Verify that prompt and response hashes match the stored record.

        Per 21 CFR Part 11 §11.10(h): device checks to determine data integrity.
        """
        record = self.get(record_id)
        if record is None:
            return False
        prompt_hash = compute_sha256(prompt_text)
        response_hash = compute_sha256(response_text)
        return record.prompt_hash == prompt_hash and record.response_hash == response_hash


def compute_sha256(text: str) -> str:
    """Compute SHA-256 hash of text. Returns lowercase hex string."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
