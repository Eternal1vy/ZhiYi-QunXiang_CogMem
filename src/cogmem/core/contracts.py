"""Stable interfaces for core components.

Two ways to extend the core:

1. **Replace a component** — pass an object implementing one of these
   protocols to ``CoreComponents``.
2. **Rewrite the loop** — subclass ``CoreAgent`` and override
   ``step`` / ``_retrieve`` / ``_encode`` / ``_run_system2``.

The protocols deliberately mirror the existing modules so the default
implementations are thin adapters, not a parallel universe.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol, runtime_checkable

import numpy as np

from ..config import RetrievalConfig, TraceConfig
from ..types import Affect, Belief, MemoryItem, RetrievalResult


@runtime_checkable
class Retriever(Protocol):
    """Same call shape as ``cogmem.retrieval.retrieve``."""

    def __call__(
        self,
        memories: list[MemoryItem],
        *,
        query: str,
        query_embedding: np.ndarray | None,
        affect: Affect,
        beliefs: dict[str, Belief] | dict[str, float],
        now: datetime,
        trace_cfg: TraceConfig,
        retrieval_cfg: RetrievalConfig,
        scene: str = "",
    ) -> RetrievalResult: ...


@runtime_checkable
class Encoder(Protocol):
    """Encode one turn into a ``MemoryItem``.

    The default implementation is ``CognitiveAgent._encode``.  A custom
    encoder may call an LLM, but it must return a complete MemoryItem and must
    not mutate the store itself (the CoreAgent upserts it).
    """

    def encode(
        self,
        *,
        user_text: str,
        reply: str,
        scene: str,
        tags: list[str],
        observed: Affect,
        evidence: dict[str, float],
        pe: float,
        unfinished: bool,
        result: RetrievalResult,
        now: datetime,
    ) -> MemoryItem: ...


@runtime_checkable
class AffectEngine(Protocol):
    """Minimal affect interface used by the core loop."""

    def appraisal_from(self, observed: Affect, prediction_error: float) -> Affect: ...

    def step(
        self,
        z: Affect,
        *,
        dt_days: float = 1.0,
        appraisal: Affect | None = None,
        recall: Affect | None = None,
        noise: bool | None = None,
    ) -> Affect: ...

    def temperature(self, z: Affect) -> float: ...


@runtime_checkable
class BeliefEngine(Protocol):
    """Minimal belief interface used by the core loop."""

    def update(
        self,
        personality: Any,
        evidence: dict[str, float],
        *,
        uncertainty: float,
        now: datetime,
        graph: Any = None,
    ) -> tuple[Any, Any]: ...

    def aggregate_evidence(
        self,
        personality: Any,
        evidence_items: list[tuple[dict[str, float], float]],
    ) -> dict[str, float]: ...


@dataclass
class CoreComponents:
    """Optional replacements.  ``None`` means use the default adapter.

    Direct intervention:
        CoreComponents(retriever=my_retriever)
    Low-level rewrite:
        class MyAgent(CoreAgent):
            def _retrieve(...): ...
    """

    retriever: Retriever | None = None
    encoder: Encoder | None = None
    affect: AffectEngine | None = None
    belief: BeliefEngine | None = None
