"""Configuration management — YAML loading, environment variable interpolation, Pydantic validation."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


class AdapterConfig(BaseModel):
    type: str = "direct_anthropic"
    api_key: str = ""


class AuditConfig(BaseModel):
    database: str = "sqlite:///gxp_signal.db"
    retention_days: int = Field(default=2555, ge=1, le=36500)  # 1 day to 100 years


class ClassificationConfig(BaseModel):
    taxonomy_version: str = "1.2"
    default_risk_tier: str = Field(default="GXP_ADJACENT", pattern=r"^(GXP_CRITICAL|GXP_ADJACENT|NON_GXP)$")
    min_confidence_threshold: float = Field(default=0.60, ge=0.0, le=1.0)


class RoutingConfig(BaseModel):
    gxp_critical_model: str = Field(default="claude-opus-4-6", min_length=1)
    gxp_adjacent_model: str = Field(default="claude-sonnet-4-6", min_length=1)
    non_gxp_model: str = Field(default="claude-haiku-4-5-20251001", min_length=1)
    fallback_model: str = Field(default="claude-opus-4-6", min_length=1)


class QualityConfig(BaseModel):
    enabled_checks: list[str] = Field(default_factory=lambda: [
        "ich_compliance", "meddra_check", "ctd_structure",
        "claims_check", "citation_check",
    ])
    shadow_eval_sample_rate: float = Field(default=0.05, ge=0.0, le=1.0)
    spot_check_sample_rate: float = Field(default=0.02, ge=0.0, le=1.0)


class SecurityConfig(BaseModel):
    injection_detection: bool = True
    pii_scanning: bool = True
    phi_scanning: bool = True
    proprietary_data_scanning: bool = True
    block_on_injection: bool = True


class EndpointOverride(BaseModel):
    min_risk_tier: str | None = Field(default=None, pattern=r"^(GXP_CRITICAL|GXP_ADJACENT|NON_GXP)$")
    max_risk_tier: str | None = Field(default=None, pattern=r"^(GXP_CRITICAL|GXP_ADJACENT|NON_GXP)$")


class GxPSignalConfig(BaseModel):
    adapter: AdapterConfig = Field(default_factory=AdapterConfig)
    audit: AuditConfig = Field(default_factory=AuditConfig)
    classification: ClassificationConfig = Field(default_factory=ClassificationConfig)
    routing: RoutingConfig = Field(default_factory=RoutingConfig)
    quality: QualityConfig = Field(default_factory=QualityConfig)
    security: SecurityConfig = Field(default_factory=SecurityConfig)
    endpoints: dict[str, EndpointOverride] = Field(default_factory=dict)


def load_config(
    config_path: str | Path | None = None,
    overrides: dict[str, Any] | None = None,
) -> GxPSignalConfig:
    """Load configuration from YAML file with environment variable interpolation.

    Environment variables are referenced as ${VAR_NAME} in YAML values.
    Raises ValidationError if config values are invalid.
    """
    raw: dict[str, Any] = {}

    if config_path is not None:
        path = Path(config_path)
        if path.exists():
            with open(path) as f:
                raw = yaml.safe_load(f) or {}

    # Interpolate env vars
    raw = _interpolate_env(raw)

    # Apply overrides
    if overrides:
        raw = _deep_merge(raw, overrides)

    return _build_config(raw)


def _interpolate_env(obj: Any) -> Any:
    """Recursively replace ${VAR_NAME} patterns with environment variable values."""
    if isinstance(obj, str):
        def replacer(match: re.Match) -> str:
            var_name = match.group(1)
            return os.environ.get(var_name, match.group(0))
        return re.sub(r"\$\{(\w+)\}", replacer, obj)
    elif isinstance(obj, dict):
        return {k: _interpolate_env(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_interpolate_env(item) for item in obj]
    return obj


def _deep_merge(base: dict, override: dict) -> dict:
    """Deep merge override into base dict."""
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def _build_config(raw: dict[str, Any]) -> GxPSignalConfig:
    """Build typed, validated config from raw dict. Raises ValidationError on invalid values."""
    # Let Pydantic handle nested validation via model_validate
    # First, flatten any sections that are present
    config_data: dict[str, Any] = {}

    for section in ("adapter", "audit", "classification", "routing", "quality", "security", "endpoints"):
        if section in raw:
            config_data[section] = raw[section]

    return GxPSignalConfig.model_validate(config_data)
