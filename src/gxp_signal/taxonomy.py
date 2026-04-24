"""Pharma Task Taxonomy — loader module.

Loads the proprietary taxonomy if available, otherwise falls back to the
open-source stub with minimal classification signals.

This module re-exports all types and data so existing imports keep working:
    from gxp_signal.taxonomy import RiskTier, CATEGORIES, TaskCategory
"""

from __future__ import annotations

# Always export base types (open-source)
from .taxonomy_base import (
    CategoryDefinition,
    ModelTier,
    RiskTier,
    SubTask,
    TaskCategory,
)

# Try to load proprietary taxonomy, fall back to stub
try:
    from .taxonomy_proprietary import (
        CATEGORIES,
        CLASSIFICATION_PRIORITY,
        TAXONOMY_VERSION,
    )
    _TAXONOMY_SOURCE = "proprietary"
except ImportError:
    from .taxonomy_stub import (
        CATEGORIES,
        CLASSIFICATION_PRIORITY,
        TAXONOMY_VERSION,
    )
    _TAXONOMY_SOURCE = "stub"


def get_taxonomy_source() -> str:
    """Return which taxonomy is loaded: 'proprietary' or 'stub'."""
    return _TAXONOMY_SOURCE


__all__ = [
    "RiskTier",
    "ModelTier",
    "TaskCategory",
    "SubTask",
    "CategoryDefinition",
    "CATEGORIES",
    "CLASSIFICATION_PRIORITY",
    "TAXONOMY_VERSION",
    "get_taxonomy_source",
]
