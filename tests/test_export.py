"""Test compliance export modules."""

from __future__ import annotations

import csv
import io
import json

import pytest

from gxp_signal.audit import AuditEngine
from gxp_signal.export.csv_export import export_csv, export_summary_csv
from gxp_signal.export.json_export import export_json


@pytest.fixture
def audit_engine(tmp_path):
    db_path = tmp_path / "test_export.db"
    return AuditEngine(database_url=f"sqlite:///{db_path}")


def _create_records(engine: AuditEngine, count: int = 5):
    categories = ["REG_WRITING", "CLINICAL_DATA", "PHARMACOVIGILANCE", "INTERNAL_GENERAL", "LITERATURE"]
    tiers = ["GXP_CRITICAL", "GXP_ADJACENT", "GXP_CRITICAL", "NON_GXP", "NON_GXP"]
    for i in range(count):
        engine.log(
            user_id=f"user{i}@pharma.com",
            api_key_id="key_test",
            gateway_provider="direct_anthropic",
            model_provider="anthropic",
            model_id="claude-sonnet-4-6",
            task_category=categories[i % len(categories)],
            risk_tier=tiers[i % len(tiers)],
            classification_confidence=0.90,
            classification_method="keyword",
            prompt_text=f"Test prompt {i}",
            response_text=f"Test response {i}",
            input_tokens=100 + i * 10,
            output_tokens=50 + i * 5,
            cost_usd=0.01 + i * 0.005,
            latency_ms=200 + i * 50,
            routing_decision="premium_enforced",
            routing_rationale="Test routing",
        )


class TestCSVExport:
    def test_export_returns_csv_string(self, audit_engine):
        _create_records(audit_engine)
        csv_content = export_csv(audit_engine)
        assert "record_id" in csv_content
        assert "created_at" in csv_content

    def test_export_has_correct_row_count(self, audit_engine):
        _create_records(audit_engine, 5)
        csv_content = export_csv(audit_engine)
        reader = csv.reader(io.StringIO(csv_content))
        rows = list(reader)
        assert len(rows) == 6  # 1 header + 5 data

    def test_export_writes_to_file(self, audit_engine, tmp_path):
        _create_records(audit_engine, 3)
        output_path = tmp_path / "audit_export.csv"
        export_csv(audit_engine, output_path)
        assert output_path.exists()
        content = output_path.read_text()
        assert "record_id" in content

    def test_export_filters_by_risk_tier(self, audit_engine):
        _create_records(audit_engine, 5)
        csv_content = export_csv(audit_engine, risk_tier="GXP_CRITICAL")
        reader = csv.reader(io.StringIO(csv_content))
        rows = list(reader)
        # Should have header + only GXP_CRITICAL records
        assert all("GXP_CRITICAL" in ",".join(r) for r in rows[1:])


class TestSummaryCSVExport:
    def test_summary_has_aggregated_rows(self, audit_engine):
        _create_records(audit_engine, 10)
        csv_content = export_summary_csv(audit_engine)
        assert "task_category" in csv_content
        assert "record_count" in csv_content
        assert "total_cost_usd" in csv_content


class TestJSONExport:
    def test_export_returns_valid_json(self, audit_engine):
        _create_records(audit_engine)
        json_content = export_json(audit_engine)
        data = json.loads(json_content)
        assert "export_metadata" in data
        assert "records" in data

    def test_export_record_count_matches(self, audit_engine):
        _create_records(audit_engine, 5)
        json_content = export_json(audit_engine)
        data = json.loads(json_content)
        assert data["export_metadata"]["record_count"] == 5
        assert len(data["records"]) == 5

    def test_export_record_has_all_fields(self, audit_engine):
        _create_records(audit_engine, 1)
        json_content = export_json(audit_engine)
        data = json.loads(json_content)
        record = data["records"][0]
        assert "record_id" in record
        assert "prompt_hash" in record
        assert "response_hash" in record
        assert "task_category" in record
        assert "risk_tier" in record

    def test_export_writes_to_file(self, audit_engine, tmp_path):
        _create_records(audit_engine, 2)
        output_path = tmp_path / "audit_export.json"
        export_json(audit_engine, output_path)
        assert output_path.exists()
        data = json.loads(output_path.read_text())
        assert len(data["records"]) == 2

    def test_export_filters_by_category(self, audit_engine):
        _create_records(audit_engine, 10)
        json_content = export_json(audit_engine, task_category="REG_WRITING")
        data = json.loads(json_content)
        for r in data["records"]:
            assert r["task_category"] == "REG_WRITING"
