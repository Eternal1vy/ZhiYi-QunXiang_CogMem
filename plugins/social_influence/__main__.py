"""Offline example and common setup for controlled trials."""

from datetime import datetime, timezone

from cogmem.clock import ManualClock
from cogmem.kernel import Kernel, PluginRegistry
from cogmem.memory.store import SQLiteStore
from cogmem.personas import make_profile
from cogmem.types import Affect

from .plugin import receive, register


def build(seed=0, **settings):
    reg = PluginRegistry()
    register(reg, **settings)
    return Kernel(
        make_profile("balanced").personality,
        store=SQLiteStore(":memory:"),
        plugin_registry=reg,
        seed=seed,
        clock=ManualClock(datetime(2026, 1, 1, tzinfo=timezone.utc)),
    )


def group(yes, size=10):
    return [
        {"claim_id": "closure", "sender_id": f"user{i}", "stance": 1 if i < yes else -1}
        for i in range(size)
    ]


def main():
    agent = build(initial_belief=-0.4, emotion_gain=0)
    try:
        for yes in [5, 8, 8, 8, 2]:
            row = receive(agent, group(yes), observed_affect=Affect())
            print(
                f"{yes}/10 赞成  群体均值 {row['consensus']:+.2f}  影响系数 {row['strength']:.3f}  个人立场 {row['before']:+.3f} → {row['belief']:+.3f}"
            )
    finally:
        agent.store.close()


if __name__ == "__main__":
    main()
