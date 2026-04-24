"""Taxonomy base types — enums, dataclasses, and interfaces.

This module is open-source (Apache 2.0). It defines the type system
that both the open-source stub and the proprietary taxonomy use.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class RiskTier(str, Enum):
    GXP_CRITICAL = "GXP_CRITICAL"
    GXP_ADJACENT = "GXP_ADJACENT"
    NON_GXP = "NON_GXP"

    def __gt__(self, other: "RiskTier") -> bool:
        return _TIER_ORDER[self] > _TIER_ORDER[other]

    def __ge__(self, other: "RiskTier") -> bool:
        return _TIER_ORDER[self] >= _TIER_ORDER[other]

    def __lt__(self, other: "RiskTier") -> bool:
        return _TIER_ORDER[self] < _TIER_ORDER[other]

    def __le__(self, other: "RiskTier") -> bool:
        return _TIER_ORDER[self] <= _TIER_ORDER[other]


_TIER_ORDER = {
    RiskTier.NON_GXP: 0,
    RiskTier.GXP_ADJACENT: 1,
    RiskTier.GXP_CRITICAL: 2,
}


class ModelTier(str, Enum):
    PREMIUM = "PREMIUM"
    MID = "MID"
    ECONOMY = "ECONOMY"


class TaskCategory(str, Enum):
    REG_WRITING = "REG_WRITING"
    CLINICAL_DATA = "CLINICAL_DATA"
    PHARMACOVIGILANCE = "PHARMACOVIGILANCE"
    MEDICAL_INFO = "MEDICAL_INFO"
    AD_PROMO = "AD_PROMO"
    LITERATURE = "LITERATURE"
    INTERNAL_GENERAL = "INTERNAL_GENERAL"


@dataclass(frozen=True)
class SubTask:
    id: str
    name: str
    risk_tier: RiskTier
    signals: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class CategoryDefinition:
    id: TaskCategory
    description: str
    default_risk_tier: RiskTier
    model_tier: ModelTier
    sub_tasks: list[SubTask] = field(default_factory=list)
    high_confidence_keywords: list[str] = field(default_factory=list)
    context_dependent_keywords: list[str] = field(default_factory=list)
