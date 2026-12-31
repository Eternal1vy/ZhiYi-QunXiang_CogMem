import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
from cogmem.clock import ManualClock
from cogmem.kernel import Kernel, PluginRegistry
from cogmem.memory.store import SQLiteStore
from cogmem.personas import make_profile
from cogmem.types import Affect

from plugins.motivated_reasoning.plugin import (
    MANIFEST,
    NAME,
    MotivatedReasoningPlugin,
    evidence_tag,
    read_claim,
    register,
)


@pytest.fixture
def make():
    stores = []

    def build(enabled=True, **params):
        registry = PluginRegistry()
        if enabled:
            register(registry, **params)
        stores.append(SQLiteStore(":memory:"))
        return Kernel(
            make_profile("balanced").personality,
            plugin_registry=registry,
            store=stores[-1],
            clock=ManualClock(datetime(2026, 1, 1, tzinfo=timezone.utc)),
        )

    yield build
    for store in stores:
        store.close()


def send(k, key="a", e=-0.9):
    k.step(
        "消息",
        tags=[evidence_tag(key, e)],
        observed_affect=Affect(valence=-0.9, arousal=0.9),
    )
    assert not k.hooks.errors
    return read_claim(k, key)


def test_manifest():
    data = json.loads((Path(__file__).parents[1] / "manifest.json").read_text())
    assert data["hooks"] == list(MANIFEST.hooks) == ["post_turn"]
    assert data["state_namespace"] == MANIFEST.state_namespace == NAME
    assert data["version"] == MANIFEST.version


def test_noop_and_replay(make):
    a, b = make(False), make()
    for agent in (a, b):
        agent.step("普通对话")
    assert a.snapshot()["session_state_hash"] == b.snapshot()["session_state_hash"]
    x, y = make(), make()
    assert send(x) == send(y)
    assert x.snapshot()["session_state_hash"] == y.snapshot()["session_state_hash"]


def test_isolation(make):
    x, y = make(), make()
    first = send(x)
    previous = x.plugin_state[NAME]
    assert read_claim(y, "a") is None
    send(x, "b", 0.8)
    x.step("你还记得吗？")
    assert read_claim(x, "a") == first
    assert read_claim(x, "b")["belief"] > 0
    assert send(x)["exposure_count"] == 2
    assert previous["claims"] == {"a": first}


def test_only_namespace(make):
    a, b = make(False), make()
    send(a)
    send(b)
    assert b.plugin_state.keys() == {NAME}
    assert a.state == b.state
    assert a.personality.belief_values() == b.personality.belief_values()

    def content(k):
        m = k.store.list_memories(k.agent_id)[0]
        return m.content, m.tags, m.importance, m.affect

    assert content(a) == content(b)


def test_discount(make):
    def run(beta, gain, e):
        return send(
            make(initial_belief=0.8, confidence=0.9, beta=beta, emotion_gain=gain), e=e
        )

    full, mr, base = [run(b, g, -0.9) for b, g in [(2, 1), (2, 0), (0, 0)]]
    assert full["belief"] > mr["belief"] > base["belief"]
    assert mr["weight"] == pytest.approx(0.2736241)
    assert base["weight"] == run(2, 1, 0.9)["weight"] == 1
    assert full["conflict_count"] == 1


def test_snapshot(make):
    k = make()
    saved = send(k)
    sid = k.persist_snapshot()
    send(k)
    k.restore_snapshot(sid)
    assert read_claim(k, "a") == saved
    assert send(k)["exposure_count"] == 2


@pytest.mark.parametrize("value", [0, -1.1, 1.1, float("nan"), float("inf")])
def test_invalid(value):
    with pytest.raises(ValueError):
        evidence_tag("x", value)


def test_bad_tags(make):
    with pytest.raises(ValueError):
        MotivatedReasoningPlugin(beta=-1)
    k = make()
    k.step("消息", tags=[evidence_tag("a", 1), evidence_tag("b", -1)])
    assert k.hooks.errors and not k.plugin_state
