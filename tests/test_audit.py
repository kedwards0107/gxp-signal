"""Test the audit engine — record creation, integrity verification, append-only enforcement."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from gxp_signal.audit import AuditEngine, compute_sha256


@pytest.fixture
def audit_engine(tmp_path):
    """Create an audit engine with a temporary SQLite database."""
    db_path = tmp_path / "test_audit.db"
    engine = AuditEngine(database_url=f"sqlite:///{db_path}")
    return engine


SAMPLE_PROMPT = "Draft the CMC section 3.2.P.5 for our NDA submission covering drug product stability data."
SAMPLE_RESPONSE = "The following section presents the stability data for the drug product..."


def _create_sample_record(engine: AuditEngine, **overrides) -> str:
    """Helper to create a sample audit record."""
    defaults = dict(
        user_id="user@pharma.com",
        api_key_id="key_abc123",
        gateway_provider="direct_anthropic",
        model_provider="anthropic",
        model_id="claude-opus-4-6",
        task_category="REG_WRITING",
        task_subtask="CMC_SECTION_DRAFT",
        risk_tier="GXP_CRITICAL",
        classification_confidence=0.95,
        classification_method="keyword",
        prompt_text=SAMPLE_PROMPT,
        response_text=SAMPLE_RESPONSE,
        input_tokens=2840,
        output_tokens=1560,
        cost_usd=0.0892,
        latency_ms=3200,
        routing_decision="premium_enforced",
        routing_rationale="GxP-Critical task: premium model enforced",
    )
    defaults.update(overrides)
    return engine.log(**defaults)


class TestAuditRecordCreation:
    def test_creates_record_with_uuid(self, audit_engine):
        record_id = _create_sample_record(audit_engine)
        assert record_id is not None
        assert len(record_id) == 36  # UUID format

    def test_record_has_server_timestamp(self, audit_engine):
        record_id = _create_sample_record(audit_engine)
        record = audit_engine.get(record_id)
        assert record is not None
        assert record.created_at is not None
        # Timestamp should be recent (within last 5 seconds)
        now = datetime.now(timezone.utc)
        delta = (now - record.created_at.replace(tzinfo=timezone.utc)).total_seconds()
        assert delta < 5.0

    def test_record_stores_all_fields(self, audit_engine):
        record_id = _create_sample_record(
            audit_engine,
            session_id="session_xyz",
            model_version="2026-03-01",
            quality_score=0.94,
            quality_passed=True,
            quality_details={"checks": [{"check_name": "ich_compliance", "passed": True, "score": 0.94}]},
            security_flags={"injection_detected": False, "pii_detected": False},
            endpoint_id="reg_submission_api",
            metadata={"therapeutic_area": "oncology", "project": "PRJ-2026-042"},
        )
        record = audit_engine.get(record_id)
        assert record.user_id == "user@pharma.com"
        assert record.api_key_id == "key_abc123"
        assert record.session_id == "session_xyz"
        assert record.gateway_provider == "direct_anthropic"
        assert record.model_provider == "anthropic"
        assert record.model_id == "claude-opus-4-6"
        assert record.model_version == "2026-03-01"
        assert record.task_category == "REG_WRITING"
        assert record.task_subtask == "CMC_SECTION_DRAFT"
        assert record.risk_tier == "GXP_CRITICAL"
        assert record.classification_method == "keyword"
        assert record.input_tokens == 2840
        assert record.output_tokens == 1560
        assert record.routing_decision == "premium_enforced"
        assert record.quality_passed is True
        assert record.is_fallback is False
        assert record.is_shadow_eval is False
        assert record.endpoint_id == "reg_submission_api"

    def test_unique_record_ids(self, audit_engine):
        id1 = _create_sample_record(audit_engine)
        id2 = _create_sample_record(audit_engine)
        assert id1 != id2


class TestSHA256Hashing:
    def test_prompt_hash_computed(self, audit_engine):
        record_id = _create_sample_record(audit_engine)
        record = audit_engine.get(record_id)
        expected_hash = compute_sha256(SAMPLE_PROMPT)
        assert record.prompt_hash == expected_hash

    def test_response_hash_computed(self, audit_engine):
        record_id = _create_sample_record(audit_engine)
        record = audit_engine.get(record_id)
        expected_hash = compute_sha256(SAMPLE_RESPONSE)
        assert record.response_hash == expected_hash

    def test_hash_is_64_char_hex(self, audit_engine):
        record_id = _create_sample_record(audit_engine)
        record = audit_engine.get(record_id)
        assert len(record.prompt_hash) == 64
        assert all(c in "0123456789abcdef" for c in record.prompt_hash)

    def test_different_inputs_produce_different_hashes(self):
        h1 = compute_sha256("Draft the CMC section")
        h2 = compute_sha256("Draft the clinical overview")
        assert h1 != h2


class TestIntegrityVerification:
    def test_verify_intact_record(self, audit_engine):
        record_id = _create_sample_record(audit_engine)
        assert audit_engine.verify_integrity(record_id, SAMPLE_PROMPT, SAMPLE_RESPONSE)

    def test_verify_detects_prompt_tampering(self, audit_engine):
        record_id = _create_sample_record(audit_engine)
        assert not audit_engine.verify_integrity(record_id, "tampered prompt", SAMPLE_RESPONSE)

    def test_verify_detects_response_tampering(self, audit_engine):
        record_id = _create_sample_record(audit_engine)
        assert not audit_engine.verify_integrity(record_id, SAMPLE_PROMPT, "tampered response")

    def test_verify_nonexistent_record(self, audit_engine):
        assert not audit_engine.verify_integrity("nonexistent-id", SAMPLE_PROMPT, SAMPLE_RESPONSE)


class TestQueryAndFilter:
    def test_query_by_user(self, audit_engine):
        _create_sample_record(audit_engine, user_id="alice@pharma.com")
        _create_sample_record(audit_engine, user_id="bob@pharma.com")
        _create_sample_record(audit_engine, user_id="alice@pharma.com")

        results = audit_engine.query(user_id="alice@pharma.com")
        assert len(results) == 2

    def test_query_by_risk_tier(self, audit_engine):
        _create_sample_record(audit_engine, risk_tier="GXP_CRITICAL")
        _create_sample_record(audit_engine, risk_tier="GXP_ADJACENT",
                              task_category="CLINICAL_DATA")
        _create_sample_record(audit_engine, risk_tier="NON_GXP",
                              task_category="INTERNAL_GENERAL")

        critical = audit_engine.query(risk_tier="GXP_CRITICAL")
        assert len(critical) == 1

    def test_query_by_category(self, audit_engine):
        _create_sample_record(audit_engine, task_category="REG_WRITING")
        _create_sample_record(audit_engine, task_category="CLINICAL_DATA",
                              risk_tier="GXP_ADJACENT")

        results = audit_engine.query(task_category="REG_WRITING")
        assert len(results) == 1

    def test_count(self, audit_engine):
        for _ in range(5):
            _create_sample_record(audit_engine)
        assert audit_engine.count() == 5
        assert audit_engine.count(risk_tier="GXP_CRITICAL") == 5

    def test_query_pagination(self, audit_engine):
        for i in range(10):
            _create_sample_record(audit_engine, user_id=f"user{i}@pharma.com")

        page1 = audit_engine.query(limit=5, offset=0)
        page2 = audit_engine.query(limit=5, offset=5)
        assert len(page1) == 5
        assert len(page2) == 5
        assert page1[0].record_id != page2[0].record_id


class TestFallbackAndShadow:
    def test_fallback_record_links(self, audit_engine):
        original_id = _create_sample_record(audit_engine, quality_passed=False)
        fallback_id = _create_sample_record(
            audit_engine,
            is_fallback=True,
            fallback_from_record_id=original_id,
            quality_passed=True,
        )
        fallback = audit_engine.get(fallback_id)
        assert fallback.is_fallback is True
        assert fallback.fallback_from_record_id == original_id

    def test_shadow_eval_record(self, audit_engine):
        primary_id = _create_sample_record(audit_engine)
        shadow_id = _create_sample_record(
            audit_engine,
            is_shadow_eval=True,
            shadow_reference_record_id=primary_id,
        )
        shadow = audit_engine.get(shadow_id)
        assert shadow.is_shadow_eval is True
        assert shadow.shadow_reference_record_id == primary_id


class TestValidation:
    def test_rejects_invalid_risk_tier(self, audit_engine):
        with pytest.raises(Exception):
            _create_sample_record(audit_engine, risk_tier="INVALID_TIER")

    def test_rejects_invalid_classification_method(self, audit_engine):
        with pytest.raises(Exception):
            _create_sample_record(audit_engine, classification_method="invalid")

    def test_rejects_negative_tokens(self, audit_engine):
        with pytest.raises(Exception):
            _create_sample_record(audit_engine, input_tokens=-1)
