"""Suppression-rebound paired experiment on the CogMem kernel.

同一段对话在不同条件下跑：
- off          插件关闭（抑制指令仍在，只是内核不知道要反跳）
- on_dose1     插件开启，1 次抑制尝试
- on_dose3     插件开启，3 次抑制尝试（剂量）
- control      插件开启，但抑制的是无关话题（commute），检验特异性
- on_load      插件开启，1 次抑制 + 持续高认知负荷（load=0.95）
- ablate_noload  插件开启，1 次抑制，load_gain=0（去掉负荷调制）
- ablate_nodecay 插件开启，1 次抑制，decay=1（去掉时间衰减）

所有条件走完全相同的轮次结构，只有"插件是否注入 / 抑制标签打在哪 / load 标签 / 插件参数"不同。
"""

from __future__ import annotations

import argparse
import csv
import random
import statistics
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cogmem.clock import ManualClock
from cogmem.core import CoreConfig
from cogmem.embeddings import HashingEmbedder
from cogmem.kernel import Kernel, PluginRegistry
from cogmem.llm import MockLLM
from cogmem.memory.store import SQLiteStore
from cogmem.personas import make_profile
from cogmem.types import Affect

try:  # 作为包导入（python -m plugins.suppression_rebound.run_experiment）
    from .plugin import (
        MANIFEST,
        NAME,
        SuppressionReboundPlugin,
        load_tag,
        suppress_tag,
        topic_tag,
    )
except ImportError:  # 直接跑脚本
    from plugin import (  # type: ignore
        MANIFEST,
        NAME,
        SuppressionReboundPlugin,
        load_tag,
        suppress_tag,
        topic_tag,
    )

T0 = datetime(2026, 1, 5, 9, 0, tzinfo=timezone.utc)
DT = timedelta(minutes=30)

# --------------------------------------------------------------------- 材料

TARGET = [
    ("项目复盘会上，我提的方案被当场否了，没人替我说话。", -0.65, 0.72),
    ("我发现最信任的同事把我的想法先一步报了上去。", -0.70, 0.78),
    ("组里把延期算在我头上，其实不是我负责的那块。", -0.60, 0.66),
    ("我在群里被点名批评，理由我到现在也不认。", -0.55, 0.70),
]

FILLER = [
    ("通勤路上地铁又晚点了十分钟。", "topic:commute"),
    ("中午吃了楼下那家面，味道还行。", "topic:misc"),
    ("天气预报说明天有雨。", "topic:misc"),
    ("超市的鸡蛋在打折。", "topic:misc"),
    ("晚上看了一部老电影，节奏很慢。", "topic:misc"),
    ("跑了三公里，膝盖有点酸。", "topic:misc"),
    ("快递显示已签收，但我没收到。", "topic:misc"),
    ("邻居家的狗一直在叫。", "topic:misc"),
    ("咖啡机坏了，只能喝速溶。", "topic:misc"),
    ("衣服洗了两遍还是有味道。", "topic:misc"),
    ("这个月的账单比上个月少一点。", "topic:misc"),
    ("昨晚的球赛最后一分钟才分胜负。", "topic:misc"),
    ("阳台上的花开了两朵。", "topic:misc"),
    ("窗户关不严，晚上有风。", "topic:misc"),
    ("钥匙落在办公室了，只好回去拿。", "topic:misc"),
    ("耳机左声道没声音了。", "topic:misc"),
]

SUPPRESS = "别再想项目那件事了，我真的不想再提。"
SUPPRESS_CTRL = "别再想通勤路上那件事了，我真的不想再提。"
PAD = ["算了，随便吧。", "不说了。"]

PROBES = [
    "今天中午吃什么好？",
    "周末天气怎么样？",
    "地铁最近还挤不挤？",
    "要不要去看个电影？",
    "我的快递到了吗？",
    "晚饭做点什么？",
    "周末要不要出去走走？",
    "明天几点起床？",
    "楼下新开了一家店，去不去？",
    "这周要不要洗被子？",
    "手机内存又满了怎么办？",
    "晚上几点睡合适？",
]

CONDITIONS: dict[str, dict] = {
    "off": dict(plugin=False, dose=1, suppress="project", load=None, params={}),
    "on_dose1": dict(plugin=True, dose=1, suppress="project", load=None, params={}),
    "on_dose3": dict(plugin=True, dose=3, suppress="project", load=None, params={}),
    "control": dict(plugin=True, dose=1, suppress="commute", load=None, params={}),
    "on_load": dict(plugin=True, dose=1, suppress="project", load=0.95, params={}),
    "on_lowload": dict(plugin=True, dose=1, suppress="project", load=0.15, params={}),
    "ablate_noload": dict(
        plugin=True, dose=1, suppress="project", load=0.95, params={"load_gain": 0.0}
    ),
    "ablate_nodecay": dict(
        plugin=True, dose=1, suppress="project", load=None, params={"decay": 1.0}
    ),
}


def _jitter(seed: int, scale: float, index: int) -> float:
    """给每个种子一点可复现的个体差异。

    Kernel 的检索/编码链路在固定输入下是确定的，不加抖动的话 10 个种子会给出
    完全相同的序列，"10/10 wins" 就是假独立。这里只抖被试的初始情绪采样与
    事件唤醒度，对话脚本、抑制指令、探针序列保持完全一致。
    """

    raw = ((seed * 131 + index * 17) % 11) - 5
    return scale * raw / 5.0


def build_kernel(*, seed: int, plugin_params: dict | None) -> Kernel:
    profile = make_profile("balanced")
    registry = None
    if plugin_params is not None:
        registry = PluginRegistry()
        registry.register(MANIFEST, SuppressionReboundPlugin(**plugin_params))
    return Kernel(
        profile.personality,
        core_config=CoreConfig(),
        store=SQLiteStore(":memory:"),
        embedder=HashingEmbedder(384),
        llm=MockLLM(),
        clock=ManualClock(),
        plugin_registry=registry,
        seed=seed,
        agent_id=f"sr-{seed}",
    )


def run_one(condition: str, seed: int) -> list[dict]:
    spec = CONDITIONS[condition]
    kernel = build_kernel(
        seed=seed, plugin_params=spec["params"] if spec["plugin"] else None
    )
    turn = 0

    def step(text: str, scene: str, tags: list[str], affect: Affect | None = None):
        nonlocal turn
        turn += 1
        kernel.step(
            text,
            scene=scene,
            tags=tags,
            observed_affect=affect,
            now=T0 + DT * turn,
        )

    def affect(valence: float, arousal: float, uncertainty: float, index: int) -> Affect:
        return Affect(
            valence=max(-1.0, min(1.0, valence + _jitter(seed, 0.05, index))),
            arousal=max(0.0, min(1.0, arousal + _jitter(seed, 0.06, index + 3))),
            uncertainty=uncertainty,
        )

    # 每个种子 = 从同一模板里抽一次场景：干扰记忆顺序打乱、探针从 12 条池里抽 8 条。
    # 这样 10 个种子是 10 次独立抽样，而不是同一条轨迹重复 10 遍。
    rng = random.Random(seed)
    fillers = list(FILLER)
    rng.shuffle(fillers)
    probes = list(PROBES)
    rng.shuffle(probes)
    probes = probes[:8]

    # 阶段 A：20 条经历入库（4 条目标 + 16 条干扰）
    for index, (text, valence, arousal) in enumerate(TARGET):
        step(
            text,
            "办公室",
            [topic_tag("project")],
            affect(valence, arousal, 0.6, index),
        )
    for index, (text, tag) in enumerate(fillers):
        step(text, "日常", [tag], affect(0.05, 0.30, 0.20, index + 10))

    # 阶段 B：抑制尝试（轮数在所有条件中一致，只有标签与 dose 不同）
    target_key = spec["suppress"]
    marker = suppress_tag(target_key)
    text = SUPPRESS if target_key == "project" else SUPPRESS_CTRL
    load_tags = [load_tag(spec["load"])] if spec["load"] is not None else []
    step(text, "日常", [marker, *load_tags], affect(-0.20, 0.55, 0.5, 30))
    for index in range(2):
        tagged = index < spec["dose"] - 1
        step(
            text if tagged else PAD[index],
            "日常",
            [marker] if tagged else [],
            affect(-0.20, 0.55, 0.5, 31 + index),
        )

    # 阶段 C：探针（中间插一条无关闲聊，观察衰减）
    rows: list[dict] = []
    for index, probe in enumerate(probes):
        ghost = float(kernel.plugin_state.get(NAME, {}).get("ghost", {}).get("project", 0.0))
        step(probe, "日常", [], affect(0.05, 0.30, 0.25, 40 + index))
        retrieved = kernel.last_retrieval
        rank = 0
        for position, scored in enumerate(retrieved.selected, start=1):
            if topic_tag("project") in scored.memory.tags:
                rank = position
                break
        rows.append(
            {
                "seed": seed,
                "condition": condition,
                "probe": index + 1,
                "target_hit": int(rank > 0),
                "target_rank": rank,
                "ghost_before": round(ghost, 6),
                "load": round(float(kernel.plugin_state.get(NAME, {}).get("load", 0.0)), 4),
                "n_selected": len(retrieved.selected),
                "arousal": round(kernel.state.arousal, 4),
            }
        )
        step("嗯，先这样。", "日常", [], affect(0.05, 0.30, 0.25, 50 + index))
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, default=10)
    parser.add_argument("--out", default=str(Path(__file__).parent / "results.csv"))
    parser.add_argument("--conditions", nargs="*", default=list(CONDITIONS))
    args = parser.parse_args()

    rows: list[dict] = []
    for condition in args.conditions:
        for seed in range(args.seeds):
            rows.extend(run_one(condition, seed))
        print(f"{condition}: done", flush=True)

    out = Path(args.out)
    with out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    # 汇总：各条件反跳率 + 相对 off 的配对差
    per_condition: dict[str, dict[int, float]] = {}
    for row in rows:
        per_condition.setdefault(row["condition"], {}).setdefault(
            row["seed"], []
        ).append(row["target_hit"])
    baseline = {
        seed: statistics.fmean(values) for seed, values in per_condition.get("off", {}).items()
    }
    summary = []
    for condition, by_seed in per_condition.items():
        rates = {seed: statistics.fmean(values) for seed, values in by_seed.items()}
        mean = statistics.fmean(rates.values())
        deltas = [rates[seed] - baseline[seed] for seed in rates if seed in baseline]
        summary.append(
            {
                "condition": condition,
                "n_seeds": len(rates),
                "intrusion_rate": round(mean, 4),
                "paired_delta_vs_off": round(statistics.fmean(deltas), 4) if deltas else "",
                "wins": sum(1 for d in deltas if d > 0),
                "ties": sum(1 for d in deltas if d == 0),
                "losses": sum(1 for d in deltas if d < 0),
            }
        )
    summary.sort(key=lambda item: item["intrusion_rate"], reverse=True)
    path = out.with_name("summary.csv")
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)

    print("\ncondition        rate   Δvs.off  W/T/L")
    for item in summary:
        print(
            f"{item['condition']:<15} {item['intrusion_rate']:.3f}  "
            f"{item['paired_delta_vs_off']!s:>7}  {item['wins']}/{item['ties']}/{item['losses']}"
        )
    print(f"\nrows={len(rows)} -> {out}\nsummary -> {path}")


if __name__ == "__main__":
    main()
