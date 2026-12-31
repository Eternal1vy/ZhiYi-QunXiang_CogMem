from datetime import datetime, timezone

import pytest
from cogmem.clock import ManualClock
from cogmem.core import CoreConfig
from cogmem.kernel import Kernel
from cogmem.memory.store import SQLiteStore
from cogmem.personas import make_profile
from cogmem.types import Affect

from plugins.motivated_reasoning.extension import NS, bundle
from plugins.motivated_reasoning.plugin import evidence_tag, read_claim


@pytest.fixture
def build():
    stores = []

    def make(active=True, beta_va=0.0, **params):
        cfg = CoreConfig().to_app_config()
        cfg = cfg.model_copy(
            update={"affect": cfg.affect.model_copy(update={"beta_va": beta_va})}
        )
        opts = bundle(cfg, 0, **params) if active else dict(app_config=cfg, seed=0)
        stores.append(SQLiteStore(":memory:"))
        return Kernel(
            make_profile("balanced").personality,
            store=stores[-1],
            clock=ManualClock(datetime(2026, 1, 5, 9, tzinfo=timezone.utc)),
            **opts,
        )

    yield make
    for store in stores:
        store.close()


def event(k, i):
    k.step(
        ["你被最信任的人背叛了。", "朋友一直支持你，很可靠。"][i % 2],
        observed_affect=Affect(valence=-0.8, arousal=0.8, uncertainty=0.7),
    )
    assert not k.hooks.errors


def test_reconsider_and_restore(build):
    agent = build()
    event(agent, 0)
    axis = "people_trustworthy"
    first = agent.plugin_state[NS]["axes"][axis]
    assert first["strategy"] == "discount" and first["weight"] < 1
    event(agent, 1)
    sid = agent.persist_snapshot()
    event(agent, 2)
    third = agent.plugin_state[NS]["axes"][axis]
    assert third["strategy"] == "reconsider" and third["weight"] == 1.0
    agent.restore_snapshot(sid)
    event(agent, 2)
    assert agent.plugin_state[NS]["axes"][axis] == third


def test_real_axis_and_original_evidence(build):
    x, y = build(False), build()
    event(x, 0)
    event(y, 0)
    for a, b in zip(
        x.last_main_schema.updates, y.last_main_schema.updates, strict=True
    ):
        assert a.evidence == b.evidence and a.before == b.before
        assert abs(a.after - a.before) > abs(b.after - b.before)
        assert b.after == y.personality.beliefs[b.axis].value
    assert x.graph.edge_list() == y.graph.edge_list()


def test_no_discount_on_aligned_evidence(build):
    x, y = build(False), build()
    event(x, 1)
    event(y, 1)
    assert x.last_main_schema.updates == y.last_main_schema.updates
    assert all(a["weight"] == 1 for a in y.plugin_state[NS]["axes"].values())


def test_noop_gains(build):
    x, y = build(False), build(beta=0)
    for i in range(4):
        event(x, i)
        event(y, i)
        assert x.snapshot()["session_state_hash"] == y.snapshot()["session_state_hash"]


def test_negative_and_positive_arousal_shift(build):
    for arousal, direction in [(1, -1), (0, 1)]:
        x, y = build(beta_va=0), build(beta_va=0.28)
        for k in (x, y):
            k.step("信号", observed_affect=Affect(valence=0, arousal=arousal))
        assert (y.state.valence - x.state.valence) * direction > 0


def test_claim_switch_and_isolation(build):
    x, y = build(initial_belief=0.8, confidence=0.9), build()
    for _ in range(2):
        x.step("消息", tags=[evidence_tag("x", -0.9)])
    assert read_claim(x, "x")["strategy"] == "reconsider"
    assert read_claim(y, "x") is None and not y.plugin_state


def test_extension_smoke(build):
    k = build()
    k.step("今天是星期三")
    assert not k.plugin_state and not k.hooks.errors
