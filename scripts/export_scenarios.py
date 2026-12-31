"""Export the engine scenario library for the interactive log-driven observer.

Each scenario is one engine run at seed 0 (50 agents, 30 rounds, demo base config: selective 1,
coupling 1, public rate .20) of an ignition arm from the event-sequence experiments:

  seed_b6        synthetic seed (B group 6 @ .85, the demo treatment run)
  seq_k1/k8/k10/k20   single-source repetition (tech_daily e03 on rounds 1..k)
  seq_cred90_k8  single-source repetition with e03 credibility .55 -> .90
  alt_k8         two-source alternation (tech_daily e03 / independent_lab review cred .90)
  samecred_k8    same alternation with the second source credibility .55

Raw snapshot streams are cached in runs/social_eval/scenario_<id>_seed0_rounds.json (generated
here on first use by re-running the arm via run_smartwatch_p1.run with collect_snapshots=True;
seed_b6 reuses the frozen demo capture demo_treatment_rounds.json).  Every scenario is written
JsonUtility-friendly to unity_viewer/Assets/StreamingAssets/scenarios/scenario_<id>.json:

  meta      scenario id / short name / title / params / 20-seed engine stats / seed-0 note
  events    every trace row (one delivery of one message to one recipient)
  messages  one row per distinct message_id: text / kind / visibility / sdqc / top delivery
  shots     shots picked by the director rules (same rules as export_log_driven.py; rules whose
            message does not exist in a quiet arm are skipped, the summary always closes)
  rounds    per-round compact agent states (belief / trust / behavior / micro) for the strip,
            summary, speaker state line and the free-observation console

    PYTHONPATH=src python scripts/export_scenarios.py                 # generate missing runs + export
    PYTHONPATH=src python scripts/export_scenarios.py --export-only   # export cached runs only
    PYTHONPATH=src python scripts/export_scenarios.py --only seq_k8,alt_k8
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from llm_voice import is_llm_target
from cogmem.social.pack import Pack, load_pack

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "runs" / "social_eval"
UNITY = ROOT / "unity_viewer" / "Assets" / "StreamingAssets"
OUT_DIR = UNITY / "scenarios"

# Same base config as run_event_sequence_ignition.BASE (demo treatment config, no synthetic seed).
BASE = {
    "rounds": 30,
    "scale": 2,
    "peer_pressure": 0.0,
    "base_public_rate": 0.20,
    "micro_macro_coupling": 1.0,
    "selective_exposure": 1.0,
}

SCENARIOS: list[dict] = [
    {
        "id": "seed_b6", "order": 1, "short": "6名记者·全扩散",
        "title": "6 名科技记者率先确信（初始信念 0.85），没有任何外部报道",
        "desc": "只靠 6 名科技记者内部互相影响 · 20 次随机重复全部扩散",
        "arm": "seed_B6", "config": {"seed_group": "B", "seed_count": 6, "seed_belief": 0.85},
        "snapshots": RUNS / "demo_treatment_rounds.json",
        "stats": ("coupling_selective.json", "coupling_1.0_selective_1.0"),
        "text_layer": True,
    },
    {
        "id": "seq_k1", "order": 2, "short": "单次·不扩散",
        "title": "只报道一次：第 1 轮发布后再无下文",
        "desc": "科技日报只发 1 次（可信度 .55）· 无内部引燃者 · 5 次随机重复 0/5 扩散",
        "arm": "seq_k1", "config": {"media_repetition": 1},
        "stats": ("event_sequence_ignition.json", "seq_k1"),
    },
    {
        "id": "seq_k8", "order": 3, "short": "8轮·约半数扩散",
        "title": "同一篇报道连续发 8 轮（单一来源，可信度 .55）",
        "desc": "科技日报第 1–8 轮重复发布 · 20 次随机重复 9/20 扩散 · 临界",
        "arm": "seq_k8", "config": {"media_repetition": 8},
        "stats": ("event_sequence_ignition.json", "seq_k8"),
    },
    {
        "id": "seq_k10", "order": 4, "short": "10轮·近乎全扩散",
        "title": "同一篇报道连续发 10 轮（单一来源，可信度 .55）",
        "desc": "科技日报第 1–10 轮重复发布 · 20 次随机重复 19/20 扩散",
        "arm": "seq_k10", "config": {"media_repetition": 10},
        "stats": ("event_sequence_ignition.json", "seq_k10"),
    },
    {
        "id": "seq_k20", "order": 5, "short": "20轮·全部扩散",
        "title": "同一篇报道连续发 20 轮（单一来源，可信度 .55）",
        "desc": "科技日报第 1–20 轮连续发布 · 20 次随机重复 20/20 扩散",
        "arm": "seq_k20", "config": {"media_repetition": 20},
        "stats": ("event_sequence_ignition.json", "seq_k20"),
    },
    {
        "id": "seq_cred90_k8", "order": 6, "short": "8轮·高可信全扩散",
        "title": "同一篇报道高可信连续发 8 轮（单一来源，可信度 .90）",
        "desc": "科技日报第 1–8 轮重复发布，可信度提到 .90 · 20 次随机重复 20/20 扩散",
        "arm": "seq_cred90_k8", "config": {"media_repetition": 8, "story_credibility": 0.90},
        "stats": ("event_sequence_ignition.json", "seq_cred90_k8"),
    },
    {
        "id": "alt_k8", "order": 7, "short": "双源·复核全扩散",
        "title": "双源交替 8 轮：科技日报 + 独立安全实验室复核（第二来源 .90）",
        "desc": "奇数轮科技日报（.55）· 偶数轮独立安全实验室复核（.90）· 第 1–8 轮",
        "arm": "alt_k8", "config": {"multi_source_rounds": 8},
        "stats": ("multisource_sequence.json", "alt_k8"),
    },
    {
        "id": "samecred_k8", "order": 8, "short": "双源·同可信半数扩散",
        "title": "双源交替 8 轮：科技日报 + 独立安全实验室复核（第二来源 .55）",
        "desc": "奇数轮科技日报 · 偶数轮独立安全实验室复核（.55，同可信）· 第 1–8 轮",
        "arm": "samecred_k8", "config": {"multi_source_rounds": 8, "multi_source_credibility": 0.55},
        "stats": ("multisource_sequence.json", "samecred_k8"),
    },
]

def pack_of(scn: dict) -> Pack:
    """The scenario pack a library entry belongs to (scn["pack"], default pack if absent)."""
    return load_pack(scn.get("pack"))


def scenario_config(scn: dict) -> dict:
    """Editable parameter set of a library scenario (BASE + arm keys + group sizes/beliefs).

    Written into meta.config and used as the base config of the sandbox runner.
    """
    pack = pack_of(scn)
    cfg = {
        "base": scn["id"],
        "seed": 0,
        "rounds": BASE["rounds"],
        "base_public_rate": BASE["base_public_rate"],
        "peer_pressure": BASE["peer_pressure"],
        "micro_macro_coupling": BASE["micro_macro_coupling"],
        "selective_exposure": BASE["selective_exposure"],
        "seed_group": None,
        "seed_count": None,
        "seed_belief": None,
        **pack.knob_defaults(),
        "groups": {
            g.group_id: {"count": g.count * BASE["scale"], "initial_belief": g.initial_belief}
            for g in pack.groups
        },
        "interventions": [],
    }
    cfg.update(scn.get("config", {}))
    return cfg


DEFAULT_DUR = 5.0
SUMMARY_DUR = 7.0


def _meta_str(v) -> str:
    """Knob bounds as strings (JsonUtility has no nullable/variant fields)."""
    return "" if v is None else str(v)


def pack_meta(pack: Pack) -> dict:
    """Pack-derived meta block shared by library exports and the sandbox runner.

    JsonUtility-friendly: flat lists of {id, label} items, no dictionaries, all strings.
    """
    labels = pack.labels
    return {
        "packId": pack.pack_id,
        "packTitle": pack.title,
        "labels": {
            "groups": [{"id": k, "label": v} for k, v in labels.get("groups", {}).items()],
            "roles": [{"id": k, "label": v} for k, v in labels.get("roles", {}).items()],
            "behaviors": [{"id": k, "label": v} for k, v in labels.get("behaviors", {}).items()],
            "events": [{"id": k, "label": v} for k, v in (labels.get("events") or {}).items()],
            "disabledMetric": labels.get("disabled_metric", ""),
            "roleFallback": labels.get("role_fallback", ""),
        },
        "outlets": [
            {"id": o.outlet_id, "label": o.label, "kind": o.kind, "reach": o.reach, "credibility": o.credibility}
            for o in pack.outlets
        ],
        "streams": [
            {"id": s.stream_id, "type": s.type, "label": s.label, "credLabel": s.cred_label, "note": s.note}
            for s in pack.streams
        ],
        "knobs": [
            {
                "key": key,
                "type": str(k.get("type", "float")),
                "min": _meta_str(k.get("min")),
                "max": _meta_str(k.get("max")),
                "defaultValue": _meta_str(k.get("default")),
                "label": str(k.get("label", key)),
            }
            for key, k in pack.knobs.items()
        ],
        "eventIds": pack.event_ids(),
    }


def cache_path(scn: dict) -> Path:
    return RUNS / f"scenario_{scn['id']}_seed0_rounds.json"


def snapshot_path(scn: dict) -> Path:
    """Raw snapshot stream for a scenario: frozen capture if present, else the generated cache."""
    if "snapshots" in scn and Path(scn["snapshots"]).exists():
        return Path(scn["snapshots"])
    return cache_path(scn)


def out_path(scn: dict) -> Path:
    return OUT_DIR / f"scenario_{scn['id']}.json"


# ---- engine runs (only arms whose snapshot cache is missing) -----------------------------


def _run_arm(payload: tuple[str, str, dict, str]) -> tuple[str, dict]:
    scn_id, pack_id, config, path = payload
    from scenario_runner import run

    res = run("none", 0, **BASE, **config, pack=pack_id, collect_snapshots=True)
    Path(path).write_text(json.dumps(res["snapshots"], ensure_ascii=False), encoding="utf-8")
    return scn_id, res["metrics"]


def generate_missing(scenarios: list[dict], workers: int) -> None:
    todo = []
    for scn in scenarios:
        if snapshot_path(scn).exists():
            continue
        todo.append((scn["id"], scn.get("pack") or "", scn["config"], str(cache_path(scn))))
    if not todo:
        return
    print(f"running {len(todo)} engine arms at seed 0: {[t[0] for t in todo]}", flush=True)
    with ProcessPoolExecutor(max_workers=max(1, min(workers, len(todo)))) as pool:
        futures = {pool.submit(_run_arm, t): t[0] for t in todo}
        for fut in as_completed(futures):
            scn_id, metrics = fut.result()
            print(f"  {scn_id}: final={metrics['mean_final_belief']:.3f} t50={metrics['t50']} "
                  f"events={metrics['trace']} expressions={metrics['expressions']}", flush=True)


# ---- multi-seed stats ---------------------------------------------------------------------


class Stats:
    def __init__(self) -> None:
        self._files: dict[str, dict] = {}

    def load(self, name: str) -> dict:
        if name not in self._files:
            self._files[name] = json.loads((RUNS / name).read_text(encoding="utf-8"))
        return self._files[name]

    def line(self, scn: dict) -> str:
        fname, key = scn["stats"]
        g = self.load(fname)["results"][key]
        n = int(g["n"])
        casc = sum(1 for v in g["t50"] if v is not None)
        text = f"{n} 次随机重复：{casc}/{n} 扩散 · 终局 {g['final']:.3f}"
        t50s = [v for v in g["t50"] if v is not None]
        if t50s:
            text += f" · 平均第 {sum(t50s) / len(t50s):.2f} 轮跨线"
        return text

    def seed0(self, scn: dict) -> tuple[float, int | None]:
        """(mean_final_belief, t50) of the same arm at seed 0, from the multi-seed result file."""
        fname, key = scn["stats"]
        js = self.load(fname)
        if fname == "coupling_selective.json":
            coupling = float(key.split("_selective_")[0].split("_")[1])
            selective = float(key.split("_selective_")[1])
            rows = [r for r in js["runs"]
                    if r.get("seed") == 0 and float(r["coupling"]) == coupling and float(r["selective"]) == selective]
        else:
            rows = [r for r in js["runs"] if r.get("arm") == key and r.get("seed") == 0]
        if not rows:
            raise LookupError(f"no seed 0 row for {scn['id']} in {fname}")
        return float(rows[0]["mean_final_belief"]), rows[0]["t50"]


# ---- log assembly (generalized from export_log_driven.py) ---------------------------------


def compact_agent(agent: dict) -> dict:
    micro = agent["micro"]
    return {
        "id": agent["id"], "group_id": agent["group_id"], "role": agent["role"],
        "reach": agent["reach"], "voice": agent["voice"], "belief": agent["belief"],
        "trust": agent["trust_in_company"], "behavior": agent["behavior"],
        "valence": micro["valence"], "arousal": micro["arousal"], "uncertainty": micro["uncertainty"],
        "retrieval": micro["retrieval_priming"], "memory": micro["memory_count"],
    }


def channel_tag(message: dict) -> str:
    if message["visibility"] == "private":
        return "私聊"
    if message["kind"] == "media":
        return "媒体"
    if message["kind"] == "action":
        return "行为"
    return "公开"


def derive_attitude(message: dict, state: dict | None, expression: dict | None) -> tuple[str, str]:
    """State lookup -> (attitude word, one-line human-readable basis). Same cascade as export_log_driven."""
    kind = message["kind"]
    sdqc = message.get("sdqc") or ""
    if kind == "media":
        stance = expression["stance"] if expression else 0.0
        return "笃定", f"媒体口径 · 立场 {stance:.2f}"
    if state is None:
        return "克制", "没有个体状态 · 默认克制"
    belief, trust = state["belief"], state["trust"]
    valence, arousal, uncertainty = state["valence"], state["arousal"], state["uncertainty"]
    if kind == "action":
        return "戒备", "主动做出行为表态 → 戒备"
    if kind == "question":
        return "追问", "提问求证 → 追问"
    if kind == "rumor":
        if valence < -0.05:
            return "不安", f"私下转述 · 情绪值 {valence:+.2f} 偏负面 → 不安"
        return "怀疑", f"私下转述 · 情绪值 {valence:+.2f} 平稳 → 怀疑"
    if sdqc == "Support":
        if belief >= 0.60:
            return "笃定", f"公开支持 · 信念 {belief:.2f} ≥ 0.60 → 笃定"
        return "期待", f"公开支持 · 信念 {belief:.2f} < 0.60 → 期待"
    if sdqc == "Deny":
        return "质疑", "公开否认传闻 → 质疑"
    if sdqc == "Query":
        if uncertainty < 0.45:
            return "审慎", f"公开求证 · 不确定感 {uncertainty:.2f} < 0.45 → 审慎"
        return "追问", f"公开求证 · 不确定感 {uncertainty:.2f} ≥ 0.45 → 追问"
    if arousal < 0.45:
        return "克制", f"公开评论 · 激动度 {arousal:.2f} < 0.45 → 克制"
    return "不安", f"公开评论 · 激动度 {arousal:.2f} ≥ 0.45 → 不安"


def build_log(snapshots: list[dict], layer_texts: dict) -> dict:
    last = snapshots[-1]
    rows = last["trace"]
    expressions = last["expressions"]
    expr_by_id = {e["expression_id"]: e for e in expressions}

    # rounds: compact per-round agent states (DemoRound in Unity)
    rounds = [
        {"round": s["round"], "agents": [compact_agent(a) for a in s["agents"]]}
        for s in snapshots
    ]
    round_by_no = {r["round"]: {a["id"]: a for a in r["agents"]} for r in rounds}

    # events: one compact row per trace row, ids assigned in log order
    events: list[dict] = []
    order = sorted(range(len(rows)), key=lambda i: (rows[i]["round"], i))
    ev_by_message: dict[str, list[dict]] = {}
    row_by_mid: dict[str, dict] = {}
    first_idx: dict[str, int] = {}
    idx_by_mid: dict[str, int] = {}
    for n, i in enumerate(order):
        r = rows[i]
        ev = {
            "event_id": f"ev_{n + 1:05d}",
            "round": r["round"],
            "message_id": r["message_id"],
            "sender": r["sender"],
            "recipient": r["agent"],
            "belief_before": r["belief_before"],
            "belief_after": r["belief_after"],
            "trust": r["trust"],
            "confidence": r["confidence"],
        }
        events.append(ev)
        ev_by_message.setdefault(ev["message_id"], []).append(ev)
        if ev["message_id"] not in row_by_mid:
            row_by_mid[ev["message_id"]] = r
            first_idx[ev["message_id"]] = i
            idx_by_mid[ev["message_id"]] = n

    # messages: text/kind/visibility/sdqc + the delivery row with the largest |delta|
    messages: dict[str, dict] = {}
    for ev in events:
        mid = ev["message_id"]
        if mid in messages:
            continue
        r = row_by_mid[mid]
        expr = expr_by_id.get(mid)
        deliveries = ev_by_message[mid]
        top = max(deliveries, key=lambda e: (abs(e["belief_after"] - e["belief_before"]), -int(e["event_id"][3:])))
        m = {
            "message_id": mid,
            "expression_id": expr["expression_id"] if expr else "",
            "round": r["round"],
            "sender": r["sender"],
            "sender_role": (expr["sender_role"] if expr else ""),
            "kind": r["kind"],
            "visibility": r["visibility"],
            "channel": r["channel"],
            "text": r["text"],
            "sdqc": (expr.get("sdqc") or "") if expr else "",
            "stance": expr["stance"] if expr else 0.0,
            "influence": expr["influence"] if expr else 0.0,
            "recipients": len(deliveries),
            "max_delta": top["belief_after"] - top["belief_before"],
            "top_event_id": top["event_id"],
            "top_recipient": top["recipient"],
            "top_belief_before": top["belief_before"],
            "top_belief_after": top["belief_after"],
        }
        entry = layer_texts.get(mid)
        if is_llm_target(m):
            if entry is not None and entry.get("text"):
                m["text"] = entry["text"]
                m["text_source"] = "llm"
            else:
                m["text_source"] = "template"
        else:
            m["text_source"] = "scenario"
        m["template_text"] = r["text"]
        messages[mid] = m

    return {
        "events": events, "messages": messages, "expressions": expressions,
        "expr_by_id": expr_by_id, "rounds": rounds, "round_by_no": round_by_no,
        "idx_by_mid": idx_by_mid, "ev_by_message": ev_by_message,
    }


def shot_rule_text(rule: str, round_no: int, pack: Pack) -> tuple[str, str] | None:
    """Plain-Chinese (rule_title, rule_note) for a built-in director rule; None = keep the
    title/note the caller gave (featured events come from the pack's director block)."""
    gl = pack.labels.get("groups", {})
    if rule.startswith("first_voice_"):
        g = rule[len("first_voice_"):]
        lb = gl.get(g, g)
        return f"{g} {lb}首条公开发言", f"{lb}的第一条公开发言"
    table = {
        "first_media": ("首条媒体消息", "模拟里第一条媒体报道"),
        "first_action": ("首个行为事件", "模拟里第一条个人行为消息（如关闭上传）"),
        "first_question": ("首个追问", "模拟里第一条追问消息"),
        "first_support_post": ("首条公开支持", "第一条公开表示相信传闻的评论"),
        "first_query_post": ("首条公开求证", "第一条公开发帖求证的评论"),
        "first_deny_post": ("首条公开否认", "第一条公开否认传闻的评论"),
        "max_delta_delivery": ("最大单条信念变化", "全部送达里让收信人信念变化最大的一条"),
        "peak_round_voice": ("峰值轮最响公开声音", f"全体平均信念最高的一轮（第 {round_no} 轮）里影响最大的公开评论"),
        "final_round_voice": ("末轮最大变化", f"最后一轮（第 {round_no} 轮）里信念变化最大的一条"),
        "first_rumor": ("首条私下转述", "模拟里第一条私下转述"),
        "max_net_comment": ("公开评论累计推力最大", "公开评论里累计推动信念最多的一条"),
        "mean060_round": ("均值首破 0.60 轮最大变化", f"全体平均信念首次达到 0.60 的一轮（第 {round_no} 轮）里变化最大的一条"),
        "mean075_round": ("均值首破 0.75 轮最响公开声音", f"全体平均信念首次达到 0.75 的一轮（第 {round_no} 轮）里影响最大的公开评论"),
        "rumor_unease_max_net": ("不安转述累计推力最大", "带着不安的私下转述里累计推力最大的一条"),
        "final_summary": ("终态汇总", "末轮群体均值与模拟规模（场景数据 + 模拟统计）"),
    }
    return table.get(rule)


def build_shots(scn: dict, log: dict, pack: Pack) -> tuple[list[dict], list[str]]:
    """Director rules (export_log_driven.py's 19 content rules + closing summary).

    Rules whose message does not exist in this arm's log are skipped; the summary always closes.
    """
    labels = pack.labels
    group_labels = labels.get("groups", {})
    role_labels = labels.get("roles", {})
    outlet_group = pack.director.get("outlet_group", "")
    role_fallback = labels.get("role_fallback", "")
    events, messages = log["events"], log["messages"]
    expressions, expr_by_id = log["expressions"], log["expr_by_id"]
    rounds, round_by_no = log["rounds"], log["round_by_no"]
    idx_by_mid, ev_by_message = log["idx_by_mid"], log["ev_by_message"]
    round_of_mid = {mid: messages[mid]["round"] for mid in messages}

    def msg_in_order(mid: str) -> tuple[int, int]:
        return (round_of_mid[mid], idx_by_mid[mid])

    def ordered_messages() -> list[dict]:
        return sorted(messages.values(), key=lambda m: msg_in_order(m["message_id"]))

    def first_message(pred):
        for m in ordered_messages():
            if pred(m):
                return m
        return None

    def first_public_sdqc(sdqc: str):
        for e in expressions:
            if e.get("sdqc") != sdqc:
                continue
            if e["visibility"] not in ("public", "post") or e["kind"] != "comment":
                continue
            m = messages.get(e["expression_id"])
            if m is not None:
                return m
        return None

    def round_mean(round_index: int) -> float:
        agents = rounds[round_index]["agents"]
        return sum(a["belief"] for a in agents) / len(agents)

    def net_delta(mid: str) -> float:
        return sum(e["belief_after"] - e["belief_before"] for e in ev_by_message[mid])

    def sender_state(message: dict) -> dict | None:
        return round_by_no.get(message["round"], {}).get(message["sender"])

    def is_public_comment(message: dict) -> bool:
        return message["kind"] == "comment" and message["visibility"] in ("public", "post")

    def first_group_voice(group: str):
        for m in ordered_messages():
            st = sender_state(m)
            if is_public_comment(m) and st is not None and st["group_id"] == group:
                return m
        return None

    def first_round_meeting(threshold: float):
        for i in range(len(rounds)):
            if round_mean(i) >= threshold:
                return rounds[i]["round"], round_mean(i)
        return None

    def loudest_public_in(round_no: int):
        cands = [m for m in messages.values()
                 if m["round"] == round_no and is_public_comment(m) and sender_state(m) is not None]
        if not cands:
            return None
        return max(cands, key=lambda m: (m["influence"], -idx_by_mid[m["message_id"]]))

    def biggest_delta_in(round_no: int):
        cands = [e for e in events if e["round"] == round_no]
        if not cands:
            return None
        ev = max(cands, key=lambda e: (abs(e["belief_after"] - e["belief_before"]), -int(e["event_id"][3:])))
        return messages[ev["message_id"]]

    def role_of(message: dict) -> str:
        if message["sender_role"]:
            return message["sender_role"]
        st = round_by_no[message["round"]].get(message["sender"])
        return st["role"] if st else ""

    def pick(rule, title, note, message: dict | None, layout: str, dur: float) -> dict:
        if message is None:
            return {
                "rule": rule, "rule_title": title, "rule_note": note, "layout": layout,
                "event_id": "", "message_id": "", "expression_id": "", "round": rounds[-1]["round"],
                "round_index": len(rounds) - 1, "speaker": "", "speaker_group": "",
                "role_label": "", "channel_tag": "", "attitude": "", "attitude_rule": "",
                "sdqc": "", "kind": "", "visibility": "", "dur": dur,
            }
        expr = expr_by_id.get(message["expression_id"]) if message["expression_id"] else None
        role = role_of(message)
        state = round_by_no.get(message["round"], {}).get(message["sender"])
        attitude, basis = derive_attitude(message, state, expr)
        if state is not None:
            group = state["group_id"]
            role_label = role_labels.get(state["role"], group_labels.get(group, ""))
        else:
            group = outlet_group
            role_label = role_labels.get(role, role_fallback)
        return {
            "rule": rule, "rule_title": title, "rule_note": note, "layout": layout,
            "event_id": message["top_event_id"], "message_id": message["message_id"],
            "expression_id": message["expression_id"], "round": message["round"],
            "round_index": message["round"] - 1, "speaker": message["sender"],
            "speaker_group": group, "role_label": role_label,
            "channel_tag": channel_tag(message),
            "attitude": attitude, "attitude_rule": basis,
            "sdqc": message["sdqc"], "kind": message["kind"], "visibility": message["visibility"],
            "dur": dur,
        }

    shots: list[dict] = []
    skipped: list[str] = []
    used: set[str] = set()

    def add(rule, title, note, message, layout=None):
        if message is None:
            skipped.append(rule)
            return
        if layout is None:
            layout = "headline" if message["kind"] == "media" else "speech"
        if message["message_id"] in used:
            skipped.append(rule + ":dup")
            return
        used.add(message["message_id"])
        shots.append(pick(rule, title, note, message, layout, DEFAULT_DUR))

    add("first_media", "首条媒体消息", "模拟里第一条媒体报道",
        first_message(lambda m: m["kind"] == "media"), "headline")
    add("first_action", "首个行为事件", "模拟里第一条个人行为消息（如关闭上传）",
        first_message(lambda m: m["kind"] == "action"))
    add("first_question", "首个追问", "模拟里第一条追问消息",
        first_message(lambda m: m["kind"] == "question"))
    add("first_support_post", "首条公开支持", "第一条 visibility∈{public,post} 且 sdqc=Support 的评论",
        first_public_sdqc("Support"))
    add("first_query_post", "首条公开求证", "第一条 visibility∈{public,post} 且 sdqc=Query 的评论",
        first_public_sdqc("Query"))
    add("first_deny_post", "首条公开否认", "第一条 visibility∈{public,post} 且 sdqc=Deny 的评论",
        first_public_sdqc("Deny"))

    if events:
        max_ev = max(events, key=lambda e: (abs(e["belief_after"] - e["belief_before"]), -int(e["event_id"][3:])))
        add("max_delta_delivery", "最大单条信念变化",
            f"全部 {len(events)} 条送达里让收信人信念变化最大的一条（{max_ev['message_id']}）",
            messages[max_ev["message_id"]])

    peak_index = max(range(len(rounds)), key=lambda i: round_mean(i))
    peak_round = rounds[peak_index]["round"]
    peak_expr = [e for e in expressions
                 if e["round"] == peak_round and e["kind"] == "comment"
                 and e["visibility"] in ("public", "post") and e["expression_id"] in messages]
    peak_voice = max(peak_expr, key=lambda e: (e["influence"], -expressions.index(e))) if peak_expr else None
    add("peak_round_voice", "峰值轮最响公开声音",
        f"全体信念均值最高的轮次 R{peak_round}（{round_mean(peak_index):.3f}）里 influence 最大的公开评论",
        messages[peak_voice["expression_id"]] if peak_voice else None)

    final_round = rounds[-1]["round"]
    final_ev = biggest_delta_in(final_round)
    add("final_round_voice", "末轮最大变化", f"R{final_round} 内 |Δbelief| 最大的一行", final_ev)

    add("first_rumor", "首条私下转述", "模拟里第一条私下转述",
        first_message(lambda m: m["kind"] == "rumor"))
    for g in pack.director.get("group_voice_order") or [
        grp.group_id for grp in pack.groups if grp.group_id != outlet_group
    ]:
        add(f"first_voice_{g}", f"{g} {group_labels.get(g, g)}首条公开发言",
            f"{g} 群体第一条 visibility∈{{public,post}} 的评论", first_group_voice(g))

    pub = [m for m in messages.values() if is_public_comment(m)]
    if pub:
        max_net = max(pub, key=lambda m: (net_delta(m["message_id"]), -idx_by_mid[m["message_id"]]))
        add("max_net_comment", "公开评论累计推力最大",
            f"visibility∈{{public,post}} 的评论里累计净 Δbelief 最大的一条（{max_net['message_id']}，{net_delta(max_net['message_id']):+.3f}）",
            max_net)

    hit = first_round_meeting(0.60)
    if hit is not None:
        r60, mean60 = hit
        add("mean060_round", "均值首破 0.60 轮最大变化",
            f"全体信念均值首次 ≥0.60 的轮次 R{r60}（{mean60:.3f}）内 |Δbelief| 最大的一行",
            biggest_delta_in(r60))

    hit = first_round_meeting(0.75)
    if hit is not None:
        r75, mean75 = hit
        add("mean075_round", "均值首破 0.75 轮最响公开声音",
            f"全体信念均值首次 ≥0.75 的轮次 R{r75}（{mean75:.3f}）里 influence 最大的公开评论",
            loudest_public_in(r75))

    uneasy = [m for m in messages.values()
              if m["kind"] == "rumor" and sender_state(m) is not None and sender_state(m)["valence"] < -0.05]
    if uneasy:
        uneasy_max = max(uneasy, key=lambda m: (net_delta(m["message_id"]), -idx_by_mid[m["message_id"]]))
        add("rumor_unease_max_net", "不安转述累计推力最大",
            f"私聊转述里发送者 valence < -0.05（不安）且累计净 Δbelief 最大的一条（{uneasy_max['message_id']}，{net_delta(uneasy_max['message_id']):+.3f}）",
            uneasy_max)

    for feat in pack.director.get("featured_events", []):
        add(feat["rule"], feat.get("title", feat["rule"]), feat.get("note", ""),
            messages.get(feat["event_id"]))

    # Playback order is log order (round, then first appearance in the trace); the summary closes.
    shots.sort(key=lambda s: msg_in_order(s["message_id"]))
    shots.append(pick("final_summary", "终态汇总",
                      "末轮群体均值与模拟规模（场景数据 + 模拟统计）",
                      None, "summary", SUMMARY_DUR))

    t0 = 0.0
    for n, s in enumerate(shots):
        ht = shot_rule_text(s["rule"], s["round"], pack)
        if ht is not None:
            s["rule_title"], s["rule_note"] = ht
        s["shot_id"] = f"s{n + 1:02d}"
        s["t0"] = round(t0, 3)
        t0 += s["dur"]
    return shots, skipped


def t50_of(snapshots: list[dict], threshold: float = 0.6) -> int | None:
    """First round where the share of agents with belief >= threshold reaches 0.5."""
    for s in snapshots:
        agents = s["agents"]
        hit = sum(1 for a in agents if a["belief"] >= threshold)
        if hit / len(agents) >= 0.5:
            return int(s["round"])
    return None


def validate(scn: dict, data: dict, snapshots: list[dict], seed0: tuple[float, int | None],
             layer: dict | None) -> list[str]:
    errors: list[str] = []
    meta, events, messages, shots, rounds = (data["meta"], data["events"], data["messages"],
                                             data["shots"], data["rounds"])
    by_id = {m["message_id"]: m for m in messages}
    ev_id = {e["event_id"]: e for e in events}
    if len(ev_id) != len(events):
        errors.append("duplicate event ids")
    if len(by_id) != len(messages):
        errors.append("duplicate message ids")
    if len(messages) != meta["messageCount"] or len(events) != meta["eventCount"]:
        errors.append("meta counts mismatch")
    if len(rounds) != len(snapshots) or meta["rounds"] != len(snapshots):
        errors.append("rounds length mismatch")
    for s in shots:
        if s["layout"] == "summary":
            continue
        ev = ev_id.get(s["event_id"])
        if ev is None:
            errors.append(f"{s['shot_id']}: event_id {s['event_id']} not in events")
            continue
        if ev["message_id"] != s["message_id"]:
            errors.append(f"{s['shot_id']}: message mismatch")
        if ev["round"] != s["round"] or s["round_index"] != s["round"] - 1:
            errors.append(f"{s['shot_id']}: round mismatch")
        m = by_id[s["message_id"]]
        if m["round"] != s["round"] or m["sender"] != s["speaker"]:
            errors.append(f"{s['shot_id']}: message round/sender mismatch")
        if not s["attitude"] or not s["attitude_rule"]:
            errors.append(f"{s['shot_id']}: missing attitude")
        if (s["kind"] == "media") != (s["layout"] == "headline"):
            errors.append(f"{s['shot_id']}: layout does not match kind")
        if m["top_event_id"] != s["event_id"]:
            errors.append(f"{s['shot_id']}: event_id is not the message's top delivery")
        if not m["text"]:
            errors.append(f"{s['shot_id']}: empty message text")
    if len({s["shot_id"] for s in shots}) != len(shots):
        errors.append("duplicate shot ids")
    content = [s for s in shots if s["message_id"]]
    if len({s["message_id"] for s in content}) != len(content):
        errors.append("duplicate shot messages")
    order = {e["event_id"]: n for n, e in enumerate(events)}
    keys = [(s["round"], order.get(s["event_id"], 10 ** 9)) for s in content]
    if keys != sorted(keys):
        errors.append("shots are not in log order")
    if shots[-1]["layout"] != "summary":
        errors.append("summary shot must close the film")
    # rounds parity: per-round group means recomputed from snapshots must equal the compact rounds
    for r, raw in zip(rounds, snapshots):
        if r["round"] != raw["round"] or len(r["agents"]) != len(raw["agents"]):
            errors.append(f"round {r['round']}: round/agent count mismatch")
            break
        for a, b in zip(r["agents"], raw["agents"]):
            if a["id"] != b["id"] or abs(a["belief"] - b["belief"]) > 1e-9 or abs(a["trust"] - b["trust_in_company"]) > 1e-9:
                errors.append(f"round {r['round']} agent {a['id']}: state parity failed")
                break
    # seed-0 parity with the 20-seed result file + t50 recomputed from the snapshots
    final_mean = sum(a["belief"] for a in snapshots[-1]["agents"]) / len(snapshots[-1]["agents"])
    t50_rec = t50_of(snapshots)
    if abs(final_mean - seed0[0]) > 1e-6 or t50_rec != seed0[1]:
        errors.append(f"seed-0 parity failed: recomputed final {final_mean:.6f} t50 {t50_rec} vs result file {seed0}")
    if meta["t50"] != (-1 if t50_rec is None else t50_rec):
        errors.append("meta.t50 mismatch")
    if layer is not None:
        layer_texts = layer.get("texts", {})
        missing = sorted(set(by_id) - set(layer_texts))
        extra = sorted(set(layer_texts) - set(by_id))
        if missing or extra:
            errors.append(f"text layer coverage mismatch: missing {missing[:3]} extra {extra[:3]}")
        for mid, m in by_id.items():
            entry = layer_texts.get(mid)
            if not entry:
                continue
            if is_llm_target(m):
                if entry.get("source") != "llm" or entry.get("lint") != "ok" or entry.get("text") != m["text"]:
                    errors.append(f"{mid}: llm layer mismatch")
                if m["text_source"] != "llm":
                    errors.append(f"{mid}: expected text_source=llm")
            elif entry.get("source") != "scenario" or m["text"] != m["template_text"]:
                errors.append(f"{mid}: scenario text mismatch")
    return errors


def check_treatment_parity(data: dict) -> list[str]:
    """seed_b6 must reproduce the frozen log_driven.json + demo_data.json (treatment) frame data."""
    errors: list[str] = []
    log_path = UNITY / "log_driven.json"
    demo_path = UNITY / "demo_data.json"
    if not log_path.exists() or not demo_path.exists():
        return []
    old = json.loads(log_path.read_text(encoding="utf-8"))
    if len(old["events"]) != len(data["events"]):
        errors.append("events length differs from log_driven.json")
    old_msg = {m["message_id"]: m for m in old["messages"]}
    new_msg = {m["message_id"]: m for m in data["messages"]}
    if set(old_msg) != set(new_msg):
        errors.append("message ids differ from log_driven.json")
    for mid, om in old_msg.items():
        nm = new_msg.get(mid)
        if nm is None:
            continue
        for k in ("round", "sender", "kind", "visibility", "sdqc", "text", "text_source",
                  "recipients", "top_event_id", "template_text"):
            if om.get(k) != nm.get(k):
                errors.append(f"{mid}: {k} differs from log_driven.json")
                break
    old_shots = [(s["shot_id"], s["rule"], s["message_id"], s["event_id"], s["round"], s["layout"],
                  s["speaker"], s["attitude"], s["t0"], s["dur"]) for s in old["shots"]]
    new_shots = [(s["shot_id"], s["rule"], s["message_id"], s["event_id"], s["round"], s["layout"],
                  s["speaker"], s["attitude"], s["t0"], s["dur"]) for s in data["shots"]]
    if old_shots != new_shots:
        errors.append("shot list differs from log_driven.json")
    demo = json.loads(demo_path.read_text(encoding="utf-8"))
    arm = next(a for a in demo["arms"] if a["name"] == "treatment")
    for r, dr in zip(data["rounds"], arm["rounds"]):
        for a, b in zip(r["agents"], dr["agents"]):
            if a["id"] != b["id"] or abs(a["belief"] - b["belief"]) > 1e-9 or abs(a["trust"] - b["trust"]) > 1e-9 \
                    or a["behavior"] != b["behavior"]:
                errors.append(f"R{r['round']} {a['id']}: differs from demo_data.json treatment")
                break
    return errors


def export_one(scn: dict, stats: Stats, layer: dict | None) -> tuple[dict, list[str], list[str]]:
    pack = pack_of(scn)
    snap_path = snapshot_path(scn)
    snapshots = json.loads(snap_path.read_text(encoding="utf-8"))
    layer_texts = layer.get("texts", {}) if layer is not None else {}
    log = build_log(snapshots, layer_texts)
    shots, skipped = build_shots(scn, log, pack)
    messages = list(log["messages"].values())
    expressions = log["expressions"]
    llm_n = sum(1 for m in messages if m["text_source"] == "llm")
    scen_n = sum(1 for m in messages if m["text_source"] == "scenario")
    tmpl_n = sum(1 for m in messages if m["text_source"] == "template")
    t50_rec = t50_of(snapshots)
    seed0 = stats.seed0(scn)
    total = round(sum(s["dur"] for s in shots), 3)
    layer_meta = (layer or {}).get("meta", {})
    if layer is not None:
        text_note = f"台词：模型按人物设定与当轮状态撰写（{llm_n} 条）+ 剧本原文（{scen_n} 条）"
    else:
        text_note = f"台词：模拟器模板（{tmpl_n} 条）+ 剧本原文（{scen_n} 条）"
    display_note = f"示例运行（随机种子 0）：终局 {seed0[0]:.3f} · " \
        + (f"第 {t50_rec} 轮跨线" if t50_rec else "未跨线")
    meta = {
        "scenarioId": scn["id"],
        "order": scn["order"],
        "shortName": scn["short"],
        "title": scn["title"],
        "desc": scn["desc"],
        "source": "runs/social_eval/" + snap_path.name,
        "arm": scn["arm"],
        "condition": "none",
        "seed": 0,
        "config": scenario_config(scn),
        "rounds": len(snapshots),
        "agents": len(snapshots[0]["agents"]),
        "eventCount": len(log["events"]),
        "messageCount": len(messages),
        "expressionCount": len(expressions),
        "shotCount": len(shots),
        "total": total,
        "t50": -1 if t50_rec is None else t50_rec,
        "validated": True,
        "generatedBy": "scripts/export_scenarios.py",
        "stats": stats.line(scn),
        "displayNote": display_note,
        "textNote": text_note,
        "textLayer": {
            "source": "runs/social_eval/llm_voice_text.json" if layer is not None else "",
            "promptVersion": layer_meta.get("prompt_version", "") if layer is not None else "",
            "model": layer_meta.get("model", "") if layer is not None else "",
            "temperature": float(layer_meta.get("temperature", 0) or 0) if layer is not None else 0.0,
            "generatedAt": layer_meta.get("generated_at", "") if layer is not None else "",
            "llm": llm_n, "scenario": scen_n, "template": tmpl_n,
        },
        **pack_meta(pack),
    }
    data = {"meta": meta, "events": log["events"], "messages": messages, "shots": shots, "rounds": log["rounds"]}
    errors = validate(scn, data, snapshots, seed0, layer)
    if scn["id"] == "seed_b6":
        errors += check_treatment_parity(data)
    return data, errors, skipped


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="", help="comma-separated scenario ids (default: all)")
    ap.add_argument("--export-only", action="store_true", help="do not run the engine for missing caches")
    ap.add_argument("--workers", type=int, default=7)
    args = ap.parse_args()
    wanted = [s.strip() for s in args.only.split(",") if s.strip()]
    scenarios = [s for s in SCENARIOS if not wanted or s["id"] in wanted]
    unknown = [s for s in wanted if s not in {x["id"] for x in SCENARIOS}]
    if unknown:
        raise SystemExit(f"unknown scenario ids: {unknown}")

    if not args.export_only:
        generate_missing(scenarios, args.workers)

    stats = Stats()
    layer = None
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    failed = False
    for scn in scenarios:
        if not snapshot_path(scn).exists():
            print(f"skip {scn['id']}: no snapshot cache ({cache_path(scn).name})")
            failed = True
            continue
        layer = None
        if scn.get("text_layer"):
            layer = json.loads((RUNS / "llm_voice_text.json").read_text(encoding="utf-8"))
        data, errors, skipped = export_one(scn, stats, layer)
        if errors:
            failed = True
            for e in errors:
                print(f"VALIDATION ERROR [{scn['id']}]: {e}")
            continue
        path = out_path(scn)
        path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        meta = data["meta"]
        print(f"wrote {path.name}: {path.stat().st_size / 1024:.0f} KB · shots={meta['shotCount']} ({meta['total']:.1f}s) "
              f"events={meta['eventCount']} messages={meta['messageCount']} skipped={skipped or '-'}")
        print(f"      {meta['title']} | {meta['desc']}")
        print(f"      {meta['stats']} | {meta['displayNote']}")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
