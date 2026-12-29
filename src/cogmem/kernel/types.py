"""Types for the minimal kernel hooks.

The kernel owns M/Z/B and the fixed loop.  Plugins may read a TurnContext and
return patches/deltas; they never mutate the kernel's state directly.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any, Protocol, runtime_checkable

from ..types import Affect, MemoryItem, RetrievalResult, SchemaOutcome


@dataclass(frozen=True)
class TurnContext:
    turn: int
    now: datetime
    event: str
    scene: str
    observed: Affect
    evidence: dict[str, float]
    pe: float
    pre_affect: Affect
    state: Affect
    result: RetrievalResult | None = None
    memory: MemoryItem | None = None
    reply: str = ""
    schema_outcome: SchemaOutcome | None = None
    plugin_state: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AppraisalPatch:
    """Only appraisal is patchable; PE is intentionally not patchable."""

    appraisal: Affect | None = None


@dataclass(frozen=True)
class BeliefPatch:
    """Optional override for the uncertainty passed to the belief update."""

    uncertainty: float | None = None


@dataclass(frozen=True)
class HookBinding:
    name: str
    plugin: "TurnHooks"
    priority: int = 100


@dataclass(frozen=True)
class EpisodeContext:
    episode_id: str
    turns: tuple[str, ...] = ()
    memory_ids: tuple[str, ...] = ()
    memories: tuple[dict[str, Any], ...] = ()
    affect_trajectory: tuple[dict[str, float], ...] = ()


@dataclass(frozen=True)
class MemoryPatch:
    memory_id: str
    importance_delta: float = 0.0
    affect: Affect | None = None
    tags: tuple[str, ...] = ()
    reason: str = ""
    source_plugin: str = ""


@dataclass(frozen=True)
class StateDelta:
    """Post-turn delta.  Core applies it atomically after the main loop."""

    affect: Affect | None = None
    beliefs: dict[str, float] = field(default_factory=dict)
    memory_append: tuple[MemoryItem, ...] = field(default_factory=tuple)
    memory_patch: tuple[MemoryPatch, ...] = field(default_factory=tuple)
    plugin_state: dict[str, Any] = field(default_factory=dict)


@runtime_checkable
class TurnHooks(Protocol):
    def pre_appraisal(self, ctx: TurnContext) -> AppraisalPatch | None: ...

    def pre_encode(self, ctx: TurnContext, memory: MemoryItem) -> MemoryPatch | None: ...

    def post_retrieval(
        self, ctx: TurnContext, result: RetrievalResult
    ) -> RetrievalResult | None: ...

    def pre_belief(self, ctx: TurnContext) -> BeliefPatch | None: ...

    def post_turn(self, ctx: TurnContext) -> StateDelta | None: ...

    def post_episode(self, ctx: EpisodeContext) -> StateDelta | None: ...


class CompositeHooks:
    """Deterministic hook composition with per-plugin exception isolation.

    Stage order is owned by the Kernel.  Within a stage, hooks run in
    registration order (PluginRegistry sorts by manifest priority).
    """

    def __init__(
        self,
        hooks: list[TurnHooks] | tuple[TurnHooks, ...] = (),
        names: list[str] | tuple[str, ...] | None = None,
    ) -> None:
        self.hooks = list(hooks)
        self.names = list(names) if names is not None else [
            f"anonymous-{i}" for i in range(len(self.hooks))
        ]
        if len(self.names) != len(self.hooks):
            raise ValueError("names must match hooks length")
        self.errors: list[str] = []

    def _each(self, name: str, *args):
        for plugin_name, hook in zip(self.names, self.hooks):
            method = getattr(hook, name, None)
            if method is None:
                continue
            try:
                yield plugin_name, method(*args)
            except Exception as exc:  # keep the kernel alive
                self.errors.append(f"{name}:{plugin_name}:{type(exc).__name__}:{exc}")

    def pre_appraisal(self, ctx: TurnContext) -> AppraisalPatch | None:
        patch: AppraisalPatch | None = None
        for _, candidate in self._each("pre_appraisal", ctx):
            if candidate is not None:
                patch = candidate
        return patch

    def pre_encode(self, ctx: TurnContext, memory: MemoryItem) -> MemoryPatch | None:
        patch: MemoryPatch | None = None
        for plugin_name, candidate in self._each("pre_encode", ctx, memory):
            if candidate is not None:
                patch = replace(candidate, source_plugin=candidate.source_plugin or plugin_name)
        return patch

    def post_retrieval(
        self, ctx: TurnContext, result: RetrievalResult
    ) -> RetrievalResult:
        current = result
        for _, candidate in self._each("post_retrieval", ctx, current):
            if candidate is not None:
                current = candidate
        return current

    def pre_belief(self, ctx: TurnContext) -> BeliefPatch | None:
        patch: BeliefPatch | None = None
        for _, candidate in self._each("pre_belief", ctx):
            if candidate is not None:
                patch = candidate
        return patch

    def _merge(self, deltas) -> StateDelta | None:
        affect: Affect | None = None
        beliefs: dict[str, float] = {}
        memories: list[MemoryItem] = []
        patches: list[MemoryPatch] = []
        plugin_state: dict[str, Any] = {}
        changed = False
        for plugin_name, delta in deltas:
            if delta is None:
                continue
            changed = True
            if delta.affect is not None:
                affect = delta.affect
            beliefs.update(delta.beliefs)
            memories.extend(delta.memory_append)
            patches.extend(
                replace(p, source_plugin=p.source_plugin or plugin_name)
                for p in delta.memory_patch
            )
            plugin_state.update(delta.plugin_state)
        if not changed:
            return None
        return StateDelta(
            affect=affect,
            beliefs=beliefs,
            memory_append=tuple(memories),
            memory_patch=tuple(patches),
            plugin_state=plugin_state,
        )

    def post_turn(self, ctx: TurnContext) -> StateDelta | None:
        return self._merge(self._each("post_turn", ctx))

    def post_episode(self, ctx: EpisodeContext) -> StateDelta | None:
        return self._merge(self._each("post_episode", ctx))
