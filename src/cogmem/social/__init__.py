"""Minimal multi-agent social layer for rumor/public-opinion experiments."""

from .types import ClaimState, Message, SocialConfig, SocialSummary, TraceRow
from .world import MultiAgentWorld, SocialAgent
from .metrics import mean_belief, peak, penetration, persistence, series_from_snapshots, half_life, intervention_efficacy, js_divergence, sdqc, sdqc_distribution, t50
from .society import ExpressionRecord, GroupSpec, GroupSnapshot, MediaOutlet, PublicRecord, SocialKernel, smartwatch_groups, smartwatch_outlets

__all__ = [
    "ClaimState",
    "ExpressionRecord",
    "mean_belief",
    "peak",
    "penetration",
    "persistence",
    "series_from_snapshots",
    "half_life",
    "intervention_efficacy",
    "js_divergence",
    "sdqc",
    "sdqc_distribution",
    "t50",
    "GroupSpec",
    "GroupSnapshot",
    "MediaOutlet",
    "Message",
    "MultiAgentWorld",
    "SocialAgent",
    "PublicRecord",
    "SocialConfig",
    "SocialKernel",
    "SocialSummary",
    "TraceRow",
    "smartwatch_groups",
    "smartwatch_outlets",
]
