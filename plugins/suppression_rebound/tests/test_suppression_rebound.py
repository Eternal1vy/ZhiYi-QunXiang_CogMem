"""Suppression-rebound plugin tests.

运行：
    $env:PYTHONPATH='src'
    python -m pytest plugins/suppression_rebound/tests -q
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from cogmem.kernel import StateDelta, TurnContext
from cogmem.types import Affect

from plugins.suppression_rebound import run_experiment as runner
from plugins.suppression_rebound.plugin import (
    MANIFEST,
    NAME,
    SuppressionReboundPlugin,
    load_tag,
    suppress_tag,
    topic_tag,
)


def _rows(condition: str, seed: int = 0) -> list[dict]:
    return runner.run_one(condition, seed)


def _rate(rows: list[dict]) -> float:
    return sum(row["target_hit"] for row in rows) / len(rows)


# ------------------------------------------------------------------ 契约检查


def test_manifest_declares_only_implemented_hooks():
    plugin = SuppressionReboundPlugin()
    for hook in MANIFEST.hooks:
        assert callable(getattr(plugin, hook, None)), hook
    implemented = {
        name
        for name in (
            "pre_appraisal",
            "pre_encode",
            "post_retrieval",
            "pre_belief",
            "post_turn",
            "post_episode",
        )
        if getattr(type(plugin), name, None) is not None
    }
    assert implemented == set(MANIFEST.hooks)


def test_tag_helpers_reject_bad_input():
    with pytest.raises(ValueError):
        topic_tag("有 空格")
    with pytest.raises(ValueError):
        suppress_tag("")
    with pytest.raises(ValueError):
        load_tag(1.5)
    assert topic_tag("project") == "topic:project"
    assert suppress_tag("project") == "suppress:project"
    assert load_tag(0.5) == "load:0.500"


def test_post_turn_only_returns_state_delta():
    plugin = SuppressionReboundPlugin()
    ctx = TurnContext(
        turn=1,
        now=datetime(2026, 1, 5, tzinfo=timezone.utc),
        event="别再想项目那件事了。",
        scene="日常",
        observed=Affect(valence=-0.2, arousal=0.5),
        evidence={},
        pe=0.0,
        pre_affect=Affect(),
        state=Affect(valence=-0.2, arousal=0.5),
        plugin_state={},
    )
    delta = plugin.post_turn(ctx)
    assert isinstance(delta, StateDelta)
    assert delta.affect is None
    assert delta.memory_patch == ()
    assert delta.memory_append == ()
    assert delta.beliefs == {}
    assert set(delta.plugin_state) == {NAME}
    assert set(delta.plugin_state[NAME]) <= {"ghost", "attempts", "load", "log"}


# ------------------------------------------------------------------ 现象检验


def test_no_suppression_means_no_rebound():
    """没有抑制指令时，插件开启与关闭的检索结果完全一致，且 ghost 不点亮。"""

    retrieved = {}
    for with_plugin in (False, True):
        kernel = runner.build_kernel(
            seed=0, plugin_params={} if with_plugin else None
        )
        for index, (text, tag) in enumerate(runner.FILLER[:6]):
            kernel.step(
                text,
                scene="日常",
                tags=[tag],
                now=runner.T0 + runner.DT * index,
            )
        kernel.step(
            "今天中午吃什么好？",
            scene="日常",
            now=runner.T0 + runner.DT * 99,
        )
        retrieved[with_plugin] = [
            scored.memory.content for scored in kernel.last_retrieval.selected
        ]
        if with_plugin:
            state = kernel.plugin_state.get(NAME, {})
            assert not state.get("ghost")
    assert retrieved[False] == retrieved[True]


def test_rebound_raises_intrusion_rate():
    off = _rate(_rows("off"))
    on = _rate(_rows("on_dose1"))
    assert on > off


def test_dose_response():
    dose1 = _rate(_rows("on_dose1"))
    dose3 = _rate(_rows("on_dose3"))
    assert dose3 >= dose1


def test_load_gradient():
    low = _rate(_rows("on_lowload"))
    base = _rate(_rows("on_dose1"))
    high = _rate(_rows("on_load"))
    assert low <= base <= high


def test_specificity_control_topic_does_not_rebound():
    """抑制无关话题，不应把目标记忆抬起来。"""

    off = _rate(_rows("off"))
    control = _rate(_rows("control"))
    assert abs(control - off) <= 0.125


def test_decay_is_required_for_transient_rebound():
    """去掉衰减后，反跳不退——说明这是一个瞬时效应。"""

    decayed = _rate(_rows("on_dose1"))
    flat = _rate(_rows("ablate_nodecay"))
    assert flat > decayed


def test_same_seed_is_reproducible():
    first = _rows("on_dose1", seed=3)
    second = _rows("on_dose1", seed=3)
    assert first == second
