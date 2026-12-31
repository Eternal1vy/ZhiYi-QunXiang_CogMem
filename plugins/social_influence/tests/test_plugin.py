import json
from pathlib import Path

import pytest
from cogmem.kernel import Kernel
from cogmem.memory.store import SQLiteStore
from cogmem.personas import make_profile

from plugins.social_influence.__main__ import build, group
from plugins.social_influence.plugin import MANIFEST, NAME, read, receive


@pytest.fixture
def agent():
    x = build(initial_belief=-0.4, emotion_gain=0)
    yield x
    x.store.close()


def test_plain_dialogue_and_scope(agent):
    base = Kernel(
        make_profile("balanced").personality,
        clock=type(agent.clock)(agent.clock.now()),
        seed=0,
        store=SQLiteStore(":memory:"),
    )
    try:
        for k in [agent, base]:
            k.step("普通对话")
        assert (
            agent.snapshot()["session_state_hash"]
            == base.snapshot()["session_state_hash"]
        )
        receive(agent, group(8))
        base.step("收到一轮群体意见。")
        assert agent.state == base.state
        assert agent.personality.belief_values() == base.personality.belief_values()
        assert set(agent.plugin_state) == {NAME}
    finally:
        base.store.close()


def test_restore_and_replay(agent):
    first = receive(agent, group(8))
    sid = agent.persist_snapshot()
    second = receive(agent, group(8))
    assert second["belief"] > first["belief"]
    agent.restore_snapshot(sid)
    assert read(agent, "closure") == first
    assert receive(agent, group(8)) == second


def test_isolation(agent):
    other = build()
    try:
        x = receive(agent, group(8))
        assert read(other, "closure") is None
        receive(agent, [dict(claim_id="x", sender_id="y", stance=-1)])
        assert read(agent, "closure") == x
        y = read(agent, "closure")
        y["belief"] = 1
        assert read(agent, "closure") == x
    finally:
        other.store.close()


def test_skip_and_validate_before_step(agent):
    assert receive(agent, []) is None
    with pytest.raises(ValueError):
        receive(agent, group(0) + group(10))
    assert agent.turn_index == 0 and not agent.plugin_state


def test_manifest():
    manifest = json.loads((Path(__file__).parents[1] / "manifest.json").read_text())
    assert manifest["hooks"] == list(MANIFEST.hooks) == ["post_turn"]
    assert (
        manifest["name"]
        == manifest["state_namespace"]
        == MANIFEST.state_namespace
        == NAME
    )
    assert manifest["version"] == MANIFEST.version
