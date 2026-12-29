"""The core runtime.

``CoreAgent`` is a thin, stable shell around the existing single-agent loop.
It differs from ``CognitiveAgent`` only in three ways:

1. it accepts ``CoreConfig`` (46 parameters) instead of the full experimental
   configuration;
2. it accepts optional component replacements (retriever/encoder/affect/belief);
3. it exposes ``step`` and ``snapshot`` as the public core API.

Everything else delegates to the existing implementation, so existing
experiments and tests keep working.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any

from ..agent.core import CognitiveAgent
from ..agent.scheduler import System2Decision
from ..config import AppConfig
from ..types import Affect, MemoryItem, RetrievalResult
from .config import CoreConfig
from .contracts import CoreComponents
from .snapshot import build_snapshot


class _NoSystem2Scheduler:
    """Core v1 excludes the optional reflection/meta-control layer."""

    def decide(self, **kwargs):
        return System2Decision(False)

    def mark(self, turn: int) -> None:
        return None


class CoreAgent(CognitiveAgent):
    """Stable core with replaceable components."""

    def __init__(
        self,
        personality,
        *,
        core_config: CoreConfig | None = None,
        components: CoreComponents | None = None,
        store=None,
        config: AppConfig | None = None,
        embedder=None,
        llm=None,
        clock=None,
        agent_id: str = "core",
        seed: int | None = None,
        enable_affect: bool = True,
        enable_schema: bool = True,
        enable_noise: bool = True,
        auto_consolidate: bool = True,
    ) -> None:
        self.core_config = core_config or CoreConfig()
        # ``config`` is accepted only for adapter compatibility; core config
        # is the source of truth for the core.
        app_config = config or self.core_config.to_app_config()
        self.config_hash = self.core_config.resolved_config_hash()
        super().__init__(
            personality,
            store=store,
            config=app_config,
            embedder=embedder,
            llm=llm,
            clock=clock,
            agent_id=agent_id,
            seed=seed,
            affect_cfg=app_config.affect,
            retrieval_cfg=app_config.retrieval,
            trace_cfg=app_config.trace,
            enable_affect=enable_affect,
            enable_schema=enable_schema,
            enable_noise=enable_noise,
            auto_consolidate=auto_consolidate,
        )
        self.components = components or CoreComponents()
        self.plugin_state: dict[str, Any] = {}
        # System 2 / reflection is deliberately outside CoreConfig; a user can
        # restore it by replacing this scheduler or subclassing CoreAgent.
        self.scheduler = _NoSystem2Scheduler()
        if self.components.affect is not None:
            self.sde = self.components.affect  # type: ignore[assignment]
        if self.components.belief is not None:
            self.updater = self.components.belief  # type: ignore[assignment]

    # ------------------------------------------------------------------ public
    def step(self, event: str, **kwargs: Any):
        """One core step: event text -> reply + updated state."""

        return self.chat(event, **kwargs)

    def snapshot(self) -> dict[str, Any]:
        """Serializable read-only view aligned with the instrumentation spec."""

        return build_snapshot(self)

    # ------------------------------------------------------------- components
    def _retrieve(self, query: str, *, scene: str, now: datetime) -> RetrievalResult:
        if self.components.retriever is None:
            return super()._retrieve(query, scene=scene, now=now)

        memories = self.store.list_memories(self.agent_id)
        result = self.components.retriever(
            memories,
            query=query,
            query_embedding=self.embedder.embed(query),
            affect=self.state,
            beliefs=self.personality.beliefs,
            now=now,
            trace_cfg=self.trace_cfg,
            retrieval_cfg=self.retrieval_cfg,
            scene=scene,
        )
        result.trace_id = f"core-{self.turn_index}"
        return result

    def _encode(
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
    ) -> MemoryItem:
        if self.components.encoder is None:
            return super()._encode(
                user_text=user_text,
                reply=reply,
                scene=scene,
                tags=tags,
                observed=observed,
                evidence=evidence,
                pe=pe,
                unfinished=unfinished,
                result=result,
                now=now,
            )

        memory = self.components.encoder.encode(
            user_text=user_text,
            reply=reply,
            scene=scene,
            tags=tags,
            observed=observed,
            evidence=evidence,
            pe=pe,
            unfinished=unfinished,
            result=result,
            now=now,
        )
        self.store.upsert(memory)
        return memory
