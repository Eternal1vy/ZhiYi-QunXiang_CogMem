"""插件控制变量实验：裸核 vs 每次只加一个插件。

三个插件各自对应一个现象，触发输入不同，因此各用自己的基准场景；
同一场景内，只有「是否注册该插件」不同，其余（种子、配置、事件、时钟、模型）完全一致。

运行：
  python run_ablation.py
输出：
  outputs/ablation.jsonl        逐 seed / 条件结果
  outputs/summary.json          汇总
"""
from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

ROOT = Path(r"C:\Users\chenz\Desktop\dsh-work")
KERNEL = ROOT / "nlp-cogmem" / "kernel" / "cogmem-kernel-0.1.0-alpha"
for p in (KERNEL, KERNEL / "src", ROOT / ".pylibs"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from cogmem.core import CoreConfig  # noqa: E402
from cogmem.kernel import Kernel  # noqa: E402
from cogmem.memory.store import SQLiteStore  # noqa: E402
from cogmem.personas import make_profile  # noqa: E402
from cogmem.types import Affect  # noqa: E402

OUT = Path(__file__).resolve().parent / "outputs"
OUT.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------- MR
MR_TEXT = ["你被最信任的人背叛了。", "朋友一直支持你，很可靠。"] * 2
MR_AFFECT = Affect(valence=-0.8, arousal=0.8, uncertainty=0.7)
CFG = CoreConfig().to_app_config()


def run_mr(cond: str, seed: int) -> dict:
    from plugins.motivated_reasoning.extension import NS, bundle

    p = make_profile("balanced")
    store = SQLiteStore(":memory:")
    if cond == "bare":
        k = Kernel(p.personality, app_config=CFG, store=store, seed=seed)
    else:
        k = Kernel(p.personality, store=store, **bundle(CFG, seed=seed))
    values, audits = [], []
    for text in MR_TEXT:
        k.step(text, observed_affect=MR_AFFECT)
        values.append(k.personality.belief("people_trustworthy").value)
        audits.append(k.plugin_state.get(NS, {}).get("axes", {}).get("people_trustworthy", {}))
    store.close()
    return {"family": "mr", "condition": cond, "seed": seed,
            "values": values, "audits": audits}


# ---------------------------------------------------------------- SR
def run_sr(seeds: range, conditions=("off", "on_dose1")):
    from plugins.suppression_rebound.run_experiment import run_one

    rows = []
    for cond in conditions:
        for seed in seeds:
            res = run_one(cond, seed)
            rate = statistics.fmean(r["target_hit"] for r in res)
            rows.append({"family": "sr", "condition": cond, "seed": seed,
                         "rate": rate, "rows": res})
    return rows


# ---------------------------------------------------------------- SI
def run_si(seeds: range, cases=("majority", "split", "disabled")):
    from plugins.social_influence.__main__ import build, group
    from plugins.social_influence.plugin import receive, social_tag

    from datetime import datetime, timezone
    from cogmem.clock import ManualClock

    def bare_kernel(seed):
        return Kernel(make_profile("balanced").personality,
                      store=SQLiteStore(":memory:"), seed=seed,
                      clock=ManualClock(datetime(2026, 1, 1, tzinfo=timezone.utc)))

    out = []
    for case in cases:
        yes, policy = {
            "majority": (8, {}),
            "split": (5, {}),
            "disabled": (8, {"sensitivity": 0}),
        }[case]
        for seed in seeds:
            aff = Affect(valence=0.0, arousal=0.2)
            # plugin
            k = build(seed, initial_belief=-0.4, **policy)
            vals = []
            plugin_snaps = []
            for _ in range(3):
                k.clock.advance(hours=1)
                vals.append(receive(k, group(yes), observed_affect=aff)["belief"])
                plugin_snaps.append((k.state.valence, k.state.arousal,
                                     {a: b.value for a, b in k.personality.beliefs.items()}))
            k.store.close()

            # bare (same events/tags, no plugin)
            kb = bare_kernel(seed)
            snaps = []
            for _ in range(3):
                kb.clock.advance(hours=1)
                kb.step("收到一轮群体意见。", tags=[social_tag(group(yes))],
                        observed_affect=aff)
                snaps.append((kb.state.valence, kb.state.arousal,
                              {a: b.value for a, b in kb.personality.beliefs.items()}))
            kb.store.close()
            out.append({"family": "si", "case": case, "seed": seed,
                        "claim_values": vals, "bare_snaps": snaps,
                        "plugin_snaps": plugin_snaps,
                        "kernel_equal": snaps == plugin_snaps,
                        "settings": {"yes": yes, **policy}})
    return out


def main():
    rows = []

    # ---- MR: bare vs +MR, 20 seeds
    for cond in ("bare", "mr"):
        for seed in range(20):
            rows.append(run_mr(cond, seed))

    # ---- SR: off vs on_dose1, 10 seeds
    rows += run_sr(range(10))

    # ---- SI: plugin cases, 10 seeds
    rows += run_si(range(10))

    with (OUT / "ablation.jsonl").open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # ---- summary
    s = {}
    mr = {c: [r for r in rows if r["family"] == "mr" and r["condition"] == c] for c in ("bare", "mr")}
    s["mr"] = {}
    for turn in range(4):
        b = statistics.fmean(r["values"][turn] for r in mr["bare"])
        m = statistics.fmean(r["values"][turn] for r in mr["mr"])
        s["mr"][f"turn{turn+1}"] = {"bare": round(b, 4), "mr": round(m, 4), "delta": round(m - b, 4)}
    s["mr"]["final_lt"] = sum(r["values"][-1] < b["values"][-1] for r, b in
                             zip(sorted(mr["mr"], key=lambda x: x["seed"]), sorted(mr["bare"], key=lambda x: x["seed"])))
    s["mr"]["n"] = len(mr["bare"])

    sr = {c: [r for r in rows if r["family"] == "sr" and r["condition"] == c] for c in ("off", "on_dose1")}
    off = {r["seed"]: r["rate"] for r in sr["off"]}
    on = {r["seed"]: r["rate"] for r in sr["on_dose1"]}
    s["sr"] = {
        "off": round(statistics.fmean(off.values()), 4),
        "on_dose1": round(statistics.fmean(on.values()), 4),
        "delta": round(statistics.fmean(on[k] - off[k] for k in off), 4),
        "wins": sum(on[k] > off[k] for k in off), "ties": 0,
        "losses": sum(on[k] < off[k] for k in off), "n": len(off),
    }

    si = [r for r in rows if r["family"] == "si"]
    s["si"] = {}
    for case in ("majority", "split", "disabled"):
        vals = [r["claim_values"] for r in si if r["case"] == case]
        s["si"][case] = {
            "round1": round(statistics.fmean(v[0] for v in vals), 4),
            "round2": round(statistics.fmean(v[1] for v in vals), 4),
            "round3": round(statistics.fmean(v[2] for v in vals), 4),
            "n": len(vals),
        }
    # kernel state equality bare vs plugin (all SI cases)
    s["si"]["kernel_state_equal"] = sum(r["kernel_equal"] for r in si)
    s["si"]["kernel_state_checked"] = len(si)

    (OUT / "summary.json").write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")

    print("== MR (20 seeds, people_trustworthy) ==")
    for k, v in s["mr"].items():
        print(" ", k, v)
    print("== SR (10 seeds) ==")
    print(" ", s["sr"])
    print("== SI (10 seeds, claim belief) ==")
    for k, v in s["si"].items():
        print(" ", k, v)
    print("rows:", len(rows), "->", OUT)


if __name__ == "__main__":
    main()
