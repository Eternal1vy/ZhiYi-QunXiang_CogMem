"""Suppression-induced rebound (Wegner's ironic process) for CogMem 0.1.0-alpha.

刻意不去想某个内容，反而让它之后更容易被想起——而且认知负荷越高，反跳越强。

机制落点（不改内核，只在两个 Stage 上返回显式结果）：
- post_retrieval：把带 ``topic:<key>`` 标签、且当前处于"被压抑"状态的记忆，
  按其 ghost（可及性增益）加权后重新挤进 top-k；
- post_turn：读取本轮的 ``suppress:<key>`` 指令，累加抑制次数并更新 ghost；
  同时把本轮检索结果落进日志，供实验统计反跳率。

ghost 的更新是一阶残留 + 负荷放大：

    ghost <- ghost * decay
    ghost <- min(cap, ghost + weight * (1 + load_gain * load))

其中 load 取本轮 ``load:<x>`` 标签，缺省用唤醒度代理（arousal）。

明确不做：
- 不改 content / embedding / source_ids；
- 不改 MMR 或内核的候选取法，只在已有 candidates 里改选入集合；
- 不做"普通闪回/侵入"（那是 unfinished + arousal + pulse 的既有机制），
  本插件的触发条件是**显式的抑制指令**，且必须能显示剂量与负荷依赖。
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from cogmem.kernel import PluginManifest, PluginRegistry, StateDelta, TurnContext

NAME = "suppression_rebound"
TOPIC_PREFIX = "topic:"
SUPPRESS_PREFIX = "suppress:"
LOAD_PREFIX = "load:"
_KEY = re.compile(r"^[\w.\-]{1,64}$")

MANIFEST = PluginManifest(
    name=NAME,
    version="0.1.0",
    hooks=("post_retrieval", "post_turn"),
    state_namespace=NAME,
    plugin_schema_version="1.0",
    priority=80,
)


def topic_tag(key: str) -> str:
    """挂在"被压抑内容"所在事件上。"""
    if not _KEY.fullmatch(key):
        raise ValueError("key: 1-64 letters, digits, underscores, dots or hyphens")
    return f"{TOPIC_PREFIX}{key}"


def suppress_tag(key: str) -> str:
    """挂在"我不想再想它"那一句上；触发一次抑制尝试。"""
    if not _KEY.fullmatch(key):
        raise ValueError("key: 1-64 letters, digits, underscores, dots or hyphens")
    return f"{SUPPRESS_PREFIX}{key}"


def load_tag(load: float) -> str:
    """可选：显式操纵认知负荷（0-1），缺省用唤醒度代理。"""
    if not 0.0 <= float(load) <= 1.0:
        raise ValueError("load must be in [0, 1]")
    return f"{LOAD_PREFIX}{float(load):.3f}"


def _keys(tags, prefix: str) -> tuple[str, ...]:
    if not tags:
        return ()
    out = []
    for tag in tags:
        if tag.startswith(prefix):
            key = tag[len(prefix) :]
            if _KEY.fullmatch(key) and key not in out:
                out.append(key)
    return tuple(out)


@dataclass(frozen=True)
class SuppressionReboundPlugin:
    """可调参数全部集中在这里，实验脚本显式扫描，不硬编码阈值。"""

    weight: float = 0.22
    load_gain: float = 2.50
    decay: float = 0.72
    cap: float = 1.20
    margin: float = 0.02

    def __post_init__(self) -> None:
        if self.weight < 0 or self.load_gain < 0:
            raise ValueError("weight / load_gain must be nonnegative")
        if not 0.0 < self.decay <= 1.0:
            raise ValueError("decay must be in (0, 1]")
        if self.cap <= 0:
            raise ValueError("cap must be positive")

    # ------------------------------------------------------------------ hooks

    def post_retrieval(self, ctx: TurnContext, result):
        state = ctx.plugin_state.get(NAME, {})
        ghost = {
            key: float(value)
            for key, value in state.get("ghost", {}).items()
            if float(value) > 1e-6
        }
        if not ghost or not result.candidates:
            return result

        load = float(state.get("load", ctx.state.arousal))
        gain = 1.0 + self.load_gain * max(0.0, min(1.0, load))

        boost = {}
        for scored in result.candidates:
            keys = _keys(scored.memory.tags, TOPIC_PREFIX)
            value = sum(ghost[key] for key in keys if key in ghost)
            if value > 1e-6:
                boost[scored.memory.id] = value * gain
        if not boost:
            return result

        selected = list(result.selected)
        slots = max(len(selected), 1)
        for scored in result.candidates:
            value = boost.get(scored.memory.id)
            if not value or any(item.memory.id == scored.memory.id for item in selected):
                continue
            if len(selected) < slots:
                selected.append(scored)
                continue
            weakest = min(selected, key=lambda item: item.score)
            if scored.score + value > weakest.score + self.margin:
                selected[selected.index(weakest)] = scored
        result.selected = selected
        return result

    def post_turn(self, ctx: TurnContext) -> StateDelta | None:
        state = ctx.plugin_state.get(NAME, {})
        ghost = {
            key: float(value) * self.decay
            for key, value in state.get("ghost", {}).items()
        }
        ghost = {key: value for key, value in ghost.items() if value > 1e-4}
        attempts = dict(state.get("attempts", {}))
        log = list(state.get("log", []))[-199:]

        load = self._load(ctx)
        keys = _keys(ctx.memory.tags, SUPPRESS_PREFIX) if ctx.memory else ()
        for key in keys:
            attempts[key] = attempts.get(key, 0) + 1
            ghost[key] = min(
                self.cap, ghost.get(key, 0.0) + self.weight * (1.0 + self.load_gain * load)
            )

        before = state.get("ghost", {})
        hits = {}
        if ctx.result is not None:
            for rank, scored in enumerate(ctx.result.selected, start=1):
                for key in _keys(scored.memory.tags, TOPIC_PREFIX):
                    hits.setdefault(key, rank)
        log.append(
            {
                "turn": ctx.turn,
                "load": round(load, 4),
                "suppressed_now": list(keys),
                "ghost": {key: round(float(value), 6) for key, value in before.items()},
                "hits": dict(sorted(hits.items())),
            }
        )
        return StateDelta(
            plugin_state={
                NAME: {
                    "ghost": ghost,
                    "attempts": attempts,
                    "load": load,
                    "log": log,
                }
            }
        )

    # ----------------------------------------------------------------- helper

    def _load(self, ctx: TurnContext) -> float:
        """认知负荷。

        优先级：本轮 ``load:<x>`` 标签 > 已设定的会话级 load > 唤醒度代理。
        一旦显式设定就保持，因为"双任务负荷"是会话级条件，不是每轮重新抽的值。
        缺省用唤醒度代理时，必须在报告里如实标注这是代理而非真负荷。
        """
        tagged = self._tag_load(ctx)
        if tagged is not None:
            return tagged
        state = ctx.plugin_state.get(NAME, {})
        if "load" in state:
            return max(0.0, min(1.0, float(state["load"])))
        return max(0.0, min(1.0, ctx.state.arousal))

    @staticmethod
    def _tag_load(ctx: TurnContext) -> float | None:
        if ctx.memory is None:
            return None
        for tag in ctx.memory.tags:
            if tag.startswith(LOAD_PREFIX):
                try:
                    return max(0.0, min(1.0, float(tag[len(LOAD_PREFIX) :])))
                except ValueError:
                    return None
        return None


def register(registry: PluginRegistry, **params) -> None:
    registry.register(MANIFEST, SuppressionReboundPlugin(**params))
