"""High-level pipeline wrapper — classify → scan → route → call LLM → validate → audit.

Implements fallback logic: if quality validation fails on GxP-Adjacent+, re-routes to premium model.
Fail-closed: no response is delivered without a corresponding audit record.
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass
from typing import Any

from .adapters.base import AdapterResponse, BaseAdapter
from .audit import AuditEngine
from .classify import ClassificationResult, classify
from .config import GxPSignalConfig, load_config
from .route import RoutingDecision, get_routing_decision
from .scan import ScanResult, scan_input, scan_output
from .taxonomy import RiskTier
from .validate import ValidationResult, validate


@dataclass
class WrapResult:
    """Complete result from the GxP Signal pipeline."""
    response: str
    classification: ClassificationResult
    routing: RoutingDecision
    input_scan: ScanResult
    output_scan: ScanResult
    audit_record_id: str
    model_used: str
    cost_usd: float
    latency_ms: int
    quality: ValidationResult | None = None
    quality_score: float | None = None
    quality_passed: bool | None = None
    is_fallback: bool = False
    fallback_from_record_id: str | None = None
    suggested_log_level: str = "full"
    decision_tags: list[str] | None = None


class GxPSignal:
    """Main entry point — chains the full GxP Signal pipeline."""

    def __init__(
        self,
        adapter: BaseAdapter,
        *,
        audit_db: str = "sqlite:///gxp_signal.db",
        config: GxPSignalConfig | None = None,
        config_path: str | None = None,
        user_id: str = "default_user",
        api_key_id: str = "default_key",
    ) -> None:
        self._adapter = adapter
        self._config = config or load_config(config_path)
        self._audit = AuditEngine(database_url=audit_db)
        self._user_id = user_id
        self._api_key_id = api_key_id

    def wrap(
        self,
        prompt: str,
        system: str | None = None,
        *,
        min_risk_tier: RiskTier | None = None,
        session_id: str | None = None,
        endpoint_id: str | None = None,
        metadata: dict[str, Any] | None = None,
        decision_tags: list[str] | None = None,
        skip_quality_validation: bool = False,
        force_quality_validation: bool = False,
    ) -> WrapResult:
        """Execute the full pipeline: classify → scan → route → call → validate → audit.

        Quality validation runs for GxP-Critical (always) and GxP-Adjacent (always).
        Non-GxP tasks are spot-checked per config sample rate, unless force_quality_validation=True.
        If quality fails on GxP-Adjacent+, fallback to premium model and re-validate.
        If fallback also fails quality on GxP-Critical, raises QualityGateError (fail-closed).
        If fallback also fails on GxP-Adjacent, logs the failure and returns with quality_passed=False.
        """
        start_time = time.monotonic()

        # Step 1: Classify
        endpoint_tier = None
        if endpoint_id and endpoint_id in self._config.endpoints:
            ep = self._config.endpoints[endpoint_id]
            if ep.min_risk_tier:
                endpoint_tier = RiskTier(ep.min_risk_tier)

        classification = classify(
            prompt,
            min_risk_tier=min_risk_tier or endpoint_tier,
        )

        # Step 2: Input scan
        is_critical = classification.risk_tier == RiskTier.GXP_CRITICAL
        input_scan_result = scan_input(
            prompt,
            check_injection=self._config.security.injection_detection,
            check_pii=self._config.security.pii_scanning,
            check_phi=self._config.security.phi_scanning,
            block_on_injection=self._config.security.block_on_injection,
            is_gxp_critical=is_critical,
        )

        if input_scan_result.should_block:
            raise SecurityBlockError(input_scan_result.block_reason)

        # Step 3: Route
        routing = get_routing_decision(
            classification.risk_tier,
            classification.task_category.value,
            self._config,
        )

        # Step 4: Call LLM via adapter
        adapter_response = self._adapter.send_request(
            prompt=prompt,
            system=system,
            model=routing.recommended_model,
        )

        # Step 5: Output scan
        output_scan_result = scan_output(
            adapter_response.text,
            check_pii=self._config.security.pii_scanning,
            check_phi=self._config.security.phi_scanning,
        )

        # Step 6: Quality validation
        quality_result = None
        should_validate = self._should_run_quality(
            classification.risk_tier, skip_quality_validation, force_quality_validation
        )

        if should_validate:
            quality_result = validate(
                adapter_response.text,
                task_category=classification.task_category.value,
            )

        # Step 7: Fallback — if quality fails on GxP-Adjacent+, re-route to premium
        is_fallback = False
        fallback_from_id = None

        if (
            quality_result is not None
            and not quality_result.passed
            and classification.risk_tier >= RiskTier.GXP_ADJACENT
            and not skip_quality_validation
        ):
            # Log the failed attempt first
            cost_failed = self._adapter.calculate_cost(
                adapter_response.model_id,
                adapter_response.input_tokens,
                adapter_response.output_tokens,
            )
            failed_record_id = self._log_record(
                session_id=session_id,
                adapter_response=adapter_response,
                classification=classification,
                routing=routing,
                input_scan_result=input_scan_result,
                quality_result=quality_result,
                start_time=start_time,
                cost=cost_failed,
                endpoint_id=endpoint_id,
                metadata=metadata,
                prompt=prompt,
            )

            # Re-route to fallback (premium) model
            fallback_routing = get_routing_decision(
                classification.risk_tier,
                classification.task_category.value,
                self._config,
                is_fallback=True,
            )

            adapter_response = self._adapter.send_request(
                prompt=prompt,
                system=system,
                model=fallback_routing.recommended_model,
            )

            # Re-validate
            quality_result = validate(
                adapter_response.text,
                task_category=classification.task_category.value,
            )

            # Re-scan output
            output_scan_result = scan_output(
                adapter_response.text,
                check_pii=self._config.security.pii_scanning,
                check_phi=self._config.security.phi_scanning,
            )

            routing = fallback_routing
            is_fallback = True
            fallback_from_id = failed_record_id

            # Double failure: fallback also failed quality
            if not quality_result.passed and classification.risk_tier == RiskTier.GXP_CRITICAL:
                # Log the fallback failure too, then raise — fail-closed for GxP-Critical
                cost_fallback = self._adapter.calculate_cost(
                    adapter_response.model_id,
                    adapter_response.input_tokens,
                    adapter_response.output_tokens,
                )
                self._log_record(
                    session_id=session_id,
                    adapter_response=adapter_response,
                    classification=classification,
                    routing=routing,
                    input_scan_result=input_scan_result,
                    quality_result=quality_result,
                    start_time=start_time,
                    cost=cost_fallback,
                    endpoint_id=endpoint_id,
                    metadata=metadata,
                    prompt=prompt,
                    is_fallback=True,
                    fallback_from_record_id=failed_record_id,
                )
                raise QualityGateError(
                    f"GxP-Critical quality gate failed on both primary and fallback models. "
                    f"Quality score: {quality_result.score:.2f}. "
                    f"Response blocked per fail-closed policy."
                )

        # Step 8: Determine gateway log level
        suggested_log_level = self._get_suggested_log_level(classification.risk_tier)

        # Step 9: Calculate cost and latency
        cost = self._adapter.calculate_cost(
            adapter_response.model_id,
            adapter_response.input_tokens,
            adapter_response.output_tokens,
        )

        # Step 10: Audit — fail-closed
        audit_record_id = self._log_record(
            session_id=session_id,
            adapter_response=adapter_response,
            classification=classification,
            routing=routing,
            input_scan_result=input_scan_result,
            quality_result=quality_result,
            start_time=start_time,
            cost=cost,
            endpoint_id=endpoint_id,
            metadata=metadata,
            decision_tags=decision_tags,
            suggested_log_level=suggested_log_level,
            prompt=prompt,
            is_fallback=is_fallback,
            fallback_from_record_id=fallback_from_id,
        )
        latency = int((time.monotonic() - start_time) * 1000)

        return WrapResult(
            response=adapter_response.text,
            classification=classification,
            routing=routing,
            input_scan=input_scan_result,
            output_scan=output_scan_result,
            audit_record_id=audit_record_id,
            model_used=adapter_response.model_id,
            cost_usd=cost,
            latency_ms=latency,
            quality=quality_result,
            quality_score=quality_result.score if quality_result else None,
            quality_passed=quality_result.passed if quality_result else None,
            is_fallback=is_fallback,
            fallback_from_record_id=fallback_from_id,
            suggested_log_level=suggested_log_level,
            decision_tags=decision_tags,
        )

    def _should_run_quality(self, risk_tier: RiskTier, skip: bool, force: bool) -> bool:
        """Determine whether quality validation should run for this request."""
        if skip:
            return False
        if force:
            return True
        if risk_tier == RiskTier.GXP_CRITICAL:
            return True
        if risk_tier == RiskTier.GXP_ADJACENT:
            return True
        # Non-GxP: spot-check per configured sample rate
        return random.random() < self._config.quality.spot_check_sample_rate

    @staticmethod
    def _get_suggested_log_level(risk_tier: RiskTier) -> str:
        """Determine gateway logging level based on risk tier.

        GxP-Critical and GxP-Adjacent require full logging for audit trail.
        Non-GxP can use metrics-only to reduce gateway log volume and costs.
        """
        if risk_tier in (RiskTier.GXP_CRITICAL, RiskTier.GXP_ADJACENT):
            return "full"
        return "metrics_only"

    def _log_record(
        self,
        *,
        session_id: str | None,
        adapter_response: AdapterResponse,
        classification: ClassificationResult,
        routing: RoutingDecision,
        input_scan_result: ScanResult,
        quality_result: ValidationResult | None,
        start_time: float,
        cost: float,
        endpoint_id: str | None,
        metadata: dict[str, Any] | None,
        decision_tags: list[str] | None = None,
        suggested_log_level: str | None = None,
        prompt: str,
        is_fallback: bool = False,
        fallback_from_record_id: str | None = None,
    ) -> str:
        """Log an audit record. Returns the record_id."""
        return self._audit.log(
            user_id=self._user_id,
            api_key_id=self._api_key_id,
            session_id=session_id,
            gateway_provider=self._resolve_gateway_provider(),
            model_provider=adapter_response.model_provider,
            model_id=adapter_response.model_id,
            model_version=adapter_response.model_version,
            task_category=classification.task_category.value,
            task_subtask=classification.task_subtask,
            risk_tier=classification.risk_tier.value,
            classification_confidence=classification.confidence,
            classification_method=classification.method,
            prompt_text=prompt,
            response_text=adapter_response.text,
            input_tokens=adapter_response.input_tokens,
            output_tokens=adapter_response.output_tokens,
            cost_usd=cost,
            latency_ms=int((time.monotonic() - start_time) * 1000),
            routing_decision=routing.routing_decision,
            routing_rationale=routing.routing_rationale,
            quality_score=quality_result.score if quality_result else None,
            quality_passed=quality_result.passed if quality_result else None,
            quality_details=quality_result.to_dict() if quality_result else None,
            security_flags=input_scan_result.to_dict(),
            is_fallback=is_fallback,
            fallback_from_record_id=fallback_from_record_id,
            suggested_log_level=suggested_log_level,
            decision_tags=decision_tags,
            endpoint_id=endpoint_id,
            metadata=metadata,
        )

    def _resolve_gateway_provider(self) -> str:
        name = type(self._adapter).__name__.lower()
        if "anthropic" in name:
            return "direct_anthropic"
        if "openai" in name:
            return "direct_openai"
        return "unknown"

    @property
    def audit(self) -> AuditEngine:
        """Access the audit engine directly for queries and exports."""
        return self._audit


class SecurityBlockError(Exception):
    """Raised when a security scan blocks a request."""
    pass


class QualityGateError(Exception):
    """Raised when a GxP-Critical task fails quality on both primary and fallback models."""
    pass
