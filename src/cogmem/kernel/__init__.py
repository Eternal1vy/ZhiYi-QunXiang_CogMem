"""Minimal kernel with typed hook points."""

from .kernel import Kernel
from .plugins import PluginManifest, PluginRegistry, RegisteredPlugin
from .types import (
    AppraisalPatch,
    BeliefPatch,
    CompositeHooks,
    EpisodeContext,
    HookBinding,
    MemoryPatch,
    StateDelta,
    TurnContext,
    TurnHooks,
)

__all__ = [
    "AppraisalPatch",
    "BeliefPatch",
    "CompositeHooks",
    "EpisodeContext",
    "HookBinding",
    "MemoryPatch",
    "Kernel",
    "PluginManifest",
    "PluginRegistry",
    "RegisteredPlugin",
    "StateDelta",
    "TurnContext",
    "TurnHooks",
]
