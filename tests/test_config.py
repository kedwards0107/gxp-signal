"""Test configuration validation."""

from __future__ import annotations

import os
import pytest
from pydantic import ValidationError

from gxp_signal.config import load_config


class TestConfigDefaults:
    def test_default_config_is_valid(self):
        config = load_config()
        assert config.routing.gxp_critical_model == "claude-opus-4-6"
        assert config.quality.spot_check_sample_rate == 0.02
        assert config.audit.retention_days == 2555

    def test_override_via_dict(self):
        config = load_config(overrides={
            "routing": {"gxp_critical_model": "gpt-4"},
            "audit": {"retention_days": 3650},
        })
        assert config.routing.gxp_critical_model == "gpt-4"
        assert config.audit.retention_days == 3650


class TestConfigValidation:
    def test_rejects_invalid_risk_tier(self):
        with pytest.raises(ValidationError, match="default_risk_tier"):
            load_config(overrides={"classification": {"default_risk_tier": "INVALID"}})

    def test_rejects_negative_retention_days(self):
        with pytest.raises(ValidationError, match="retention_days"):
            load_config(overrides={"audit": {"retention_days": -1}})

    def test_rejects_sample_rate_above_1(self):
        with pytest.raises(ValidationError, match="spot_check_sample_rate"):
            load_config(overrides={"quality": {"spot_check_sample_rate": 50.0}})

    def test_rejects_sample_rate_below_0(self):
        with pytest.raises(ValidationError, match="shadow_eval_sample_rate"):
            load_config(overrides={"quality": {"shadow_eval_sample_rate": -0.1}})

    def test_rejects_empty_model_name(self):
        with pytest.raises(ValidationError, match="gxp_critical_model"):
            load_config(overrides={"routing": {"gxp_critical_model": ""}})

    def test_rejects_confidence_above_1(self):
        with pytest.raises(ValidationError, match="min_confidence_threshold"):
            load_config(overrides={"classification": {"min_confidence_threshold": 1.5}})

    def test_rejects_invalid_endpoint_tier(self):
        with pytest.raises(ValidationError, match="min_risk_tier"):
            load_config(overrides={"endpoints": {"api_v1": {"min_risk_tier": "MEGA_CRITICAL"}}})


class TestConfigEnvVars:
    def test_env_var_interpolation(self, tmp_path):
        config_file = tmp_path / "gxp_signal.yaml"
        config_file.write_text("adapter:\n  api_key: ${TEST_GXP_API_KEY}\n")
        os.environ["TEST_GXP_API_KEY"] = "sk-test-123"
        try:
            config = load_config(config_path=config_file)
            assert config.adapter.api_key == "sk-test-123"
        finally:
            del os.environ["TEST_GXP_API_KEY"]

    def test_missing_env_var_kept_as_placeholder(self, tmp_path):
        config_file = tmp_path / "gxp_signal.yaml"
        config_file.write_text("adapter:\n  api_key: ${NONEXISTENT_VAR}\n")
        config = load_config(config_path=config_file)
        assert config.adapter.api_key == "${NONEXISTENT_VAR}"


class TestConfigYAMLLoading:
    def test_loads_from_yaml_file(self, tmp_path):
        config_file = tmp_path / "gxp_signal.yaml"
        config_file.write_text(
            "routing:\n"
            "  gxp_critical_model: gpt-4-turbo\n"
            "quality:\n"
            "  spot_check_sample_rate: 0.10\n"
        )
        config = load_config(config_path=config_file)
        assert config.routing.gxp_critical_model == "gpt-4-turbo"
        assert config.quality.spot_check_sample_rate == 0.10

    def test_nonexistent_file_returns_defaults(self):
        config = load_config(config_path="/nonexistent/path.yaml")
        assert config.routing.gxp_critical_model == "claude-opus-4-6"
