"""Plugin template for the CogMem kernel.

Copy this directory, rename the plugin, and implement only the stages you
need.  Do not mutate kernel state directly.
"""

from __future__ import annotations

from cogmem.kernel import AppraisalPatch, BeliefPatch, EpisodeContext, MemoryPatch, StateDelta, TurnContext
from cogmem.types import RetrievalResult


class MyPlugin:
    def pre_appraisal(self, ctx: TurnContext) -> AppraisalPatch | None:
        return None

    def pre_encode(self, ctx: TurnContext, memory) -> MemoryPatch | None:
        return None

    def post_retrieval(self, ctx: TurnContext, result: RetrievalResult) -> RetrievalResult:
        return result

    def pre_belief(self, ctx: TurnContext) -> BeliefPatch | None:
        return None

    def post_turn(self, ctx: TurnContext) -> StateDelta | None:
        count = int(ctx.plugin_state.get("my_plugin", {}).get("count", 0))
        return StateDelta(
            plugin_state={"my_plugin": {"count": count + 1}},
        )

    def post_episode(self, ctx: EpisodeContext) -> StateDelta | None:
        return None
