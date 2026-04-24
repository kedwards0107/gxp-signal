"""GxP Signal — Pharma AI Compliance SDK."""

__version__ = "0.1.0"

from .classify import ClassificationResult, classify
from .taxonomy import ModelTier, RiskTier, TaskCategory
from .audit import AuditEngine
from .route import RoutingDecision, get_routing_decision
from .scan import scan_input, scan_output
from .wrap import GxPSignal, WrapResult, SecurityBlockError, QualityGateError
from .config import GxPSignalConfig, load_config
from .validate import ValidationResult, validate
from .analytics import CostAnalyticsReport, generate_cost_report

__all__ = [
    # Core
    "classify",
    "ClassificationResult",
    "RiskTier",
    "TaskCategory",
    "ModelTier",
    # Audit
    "AuditEngine",
    # Routing
    "get_routing_decision",
    "RoutingDecision",
    # Security
    "scan_input",
    "scan_output",
    # Pipeline
    "GxPSignal",
    "WrapResult",
    "SecurityBlockError",
    "QualityGateError",
    # Config
    "GxPSignalConfig",
    "load_config",
    # Quality Validation
    "validate",
    "ValidationResult",
    # Analytics
    "generate_cost_report",
    "CostAnalyticsReport",
]
