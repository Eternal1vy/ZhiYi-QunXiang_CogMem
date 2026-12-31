"""Quick offline demonstration."""

from cogmem.kernel import Kernel, PluginRegistry
from cogmem.memory.store import SQLiteStore
from cogmem.personas import make_profile
from cogmem.types import Affect

from .plugin import evidence_tag, read_claim, register


def claim_demo():
    registry = PluginRegistry()
    register(registry, initial_belief=0.8, confidence=0.9)
    store = SQLiteStore(":memory:")
    agent = Kernel(
        make_profile("balanced").personality,
        plugin_registry=registry,
        store=store,
        seed=7,
    )
    try:
        print("命题：周五图书馆闭馆。初始信念 +0.800，连续收到反向证据。")
        for t in range(1, 9):
            agent.clock.advance(hours=1)
            agent.step(
                "周五图书馆照常开放。",
                tags=[evidence_tag("closure", -0.9)],
                observed_affect=Affect(valence=-0.9, arousal=0.9),
            )
            claim = read_claim(agent, "closure")
            if agent.hooks.errors or not claim:
                raise RuntimeError(agent.hooks.errors)
            print(
                f"第 {t} 轮   接受权重 {claim['weight']:.3f}   信念 {claim['belief']:+.3f}"
            )
    finally:
        store.close()


def main():
    from cogmem.core import CoreConfig
    from .extension import NS, bundle

    store = SQLiteStore(":memory:")
    agent = Kernel(
        make_profile("balanced").personality,
        store=store,
        **bundle(CoreConfig().to_app_config(), seed=0),
    )
    try:
        print("新版五维信念演示（内核默认关闭敏化）")
        for text in ["你被最信任的人背叛了。", "朋友一直支持你，很可靠。"] * 2:
            agent.step(
                text, observed_affect=Affect(valence=-0.8, arousal=0.8, uncertainty=0.7)
            )
            axis = "people_trustworthy"
            r = agent.plugin_state[NS]["axes"][axis]
            print(
                text,
                r["strategy"],
                "累积 %.3f 权重 %.3f 信念 %+.4f"
                % (r["load"], r["weight"], agent.personality.beliefs[axis].value),
                r["mode"],
            )
    finally:
        store.close()
    print("旧版命题对照演示（不累积）")
    claim_demo()


if __name__ == "__main__":
    main()
