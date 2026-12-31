"""Sandbox runner (step 1 of the sandbox editor): editable scenario config + scheduled interventions.

Turns a library scenario's config (meta.config in scenario_<id>.json) into editable parameters,
re-runs the engine (run_smartwatch_p1.run, condition "none") and exports a new scenario JSON in
the same format the Unity observer console reads (meta / events / messages / shots / rounds).
No kernel or network math changes: this only feeds existing run() arguments plus two optional
hooks (per-group count / initial_belief overrides, scheduled publish / retract interventions).

Editable parameters (config object; defaults come from the base scenario)
  seed, rounds, base_public_rate, peer_pressure, micro_macro_coupling, selective_exposure
  seed_group, seed_count, seed_belief             synthetic high-belief seed (B-6 @ .85, ...)
  media_repetition, story_credibility             repeated e03 coverage rounds 1..k, e03 credibility
  multi_source_rounds, multi_source_credibility   alternating independent_lab review on even rounds
  groups.{A..E}.count, groups.{A..E}.initial_belief
  interventions                                   scheduled publishes / retractions (below)

Interventions (list of objects; also accepted one per --intervention JSON on the CLI)
  publish via media:  {"action": "publish", "round": r, "via": "media",
                       "outlet_id": "tech_daily" | "company_blog" | "independent_lab",
                       "text": "...", "stance": 0.8, "credibility": 0.9?, "kind": "media"?,
                       "sdqc": "Support"?}
      -> kernel.publish (outlet reach decides the audience; credibility overrides the outlet's)
  publish via agent:  {"action": "publish", "round": r, "via": "agent", "sender": "C-1",
                       "visibility": "public" | "private",
                       "recipients": ["B-1", ...]  (required when private; at least one non-sender),
                       "text": "...", "stance": 0.0, "credibility": 0.95?, "kind": "debunk"?,
                       "sdqc": "Deny"?, "channel": "public"?}
      -> kernel.deliver (public = every agent subject to selective exposure; credibility is the
         sender credibility receivers use, default = the sender's group credibility)
  retract:            {"action": "retract", "round": r, "target": T}   (stream stops at round >= r)
      T = "e03_media_story"   first e03 story + repeats
          "independent_lab"   independent_lab reviews
          "multi_source"      the whole alternating multi-source stream
          "<event id>"        a scenario event (e.g. "e06_user_disables")
          "iv:<id>"           a publish intervention from this config (effective if r <= its round)

CLI
  PYTHONPATH=src python scripts/sandbox_runner.py --base seq_k8 --out runs/sandbox/scenario_x.json
  PYTHONPATH=src python scripts/sandbox_runner.py --base example_rumor --set news_repeat=6
      # --base also accepts a pack id from scenarios/packs/<id>.json that is not in SCENARIOS
      # (base config = that pack's defaults: BASE + knob defaults + group counts x scale)
  PYTHONPATH=src python scripts/sandbox_runner.py --base seq_k8 --set media_repetition=12 \
      --set groups.D.initial_belief=0.35 --set seed_group=B --set seed_count=6 --set seed_belief=0.85 \
      --intervention '{"action":"publish","round":6,"via":"agent","sender":"C-1","visibility":"public","text":"...","stance":0.0,"credibility":0.95,"kind":"debunk","sdqc":"Deny"}'
  PYTHONPATH=src python scripts/sandbox_runner.py --config cfg.json       # full config or scenario JSON (meta.config)
  ... --print-config                                                     # print normalized config, no engine run
  ... --progress-file runs/sandbox/jobs/player_job.json                  # atomic JSON status for a watching UI
      stages: {"stage":"run","round":k,"rounds":n,"elapsed":s} each round,
              {"stage":"done","path":...,"final":...,"t50":...,"elapsed":s} or
              {"stage":"error","error":"..."} (also on ConfigError, exit code stays non-zero)

Default output identity: scenarioId custom_<base>_s<seed>, short "<base short>·种子<seed>",
title "沙盒派生：基于「<base short>」（<base title>）· 随机种子 <seed>" (override with --id/--short/--title).
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import re
import time
from pathlib import Path

import export_scenarios as ex
from cogmem.social.pack import PACKS_DIR, Pack, load_pack

ROOT = Path(__file__).resolve().parents[1]
SANDBOX_DIR = ROOT / "runs" / "sandbox"

SDQC_LABELS = ("Support", "Deny", "Query", "Comment")
BASE_KEYS = (
    "seed", "rounds", "base_public_rate", "peer_pressure", "micro_macro_coupling",
    "selective_exposure", "seed_group", "seed_count", "seed_belief",
)
BASE_LABELS = {
    "seed": "随机种子", "rounds": "总轮数", "base_public_rate": "公开发声率", "peer_pressure": "同伴压力",
    "micro_macro_coupling": "微观-宏观耦合", "selective_exposure": "选择性接触",
    "seed_group": "内部引燃组", "seed_count": "内部引燃人数", "seed_belief": "内部引燃初始信念",
}


def key_label(pack: Pack, key: str) -> str:
    """Plain-Chinese name of an editable config key (pack knobs carry their own label)."""
    if key in BASE_LABELS:
        return BASE_LABELS[key]
    spec = pack.knobs.get(key) or {}
    return str(spec.get("label") or key)


def pack_groups(pack: Pack) -> tuple[str, ...]:
    return tuple(g.group_id for g in pack.groups)


def pack_outlets(pack: Pack) -> tuple[str, ...]:
    return tuple(o.outlet_id for o in pack.outlets)


def pack_stream_targets(pack: Pack) -> tuple[str, ...]:
    return tuple(sorted(s.stream_id for s in pack.streams))


def editable_keys(pack: Pack) -> tuple[str, ...]:
    return BASE_KEYS + tuple(pack.knobs.keys())


def group_span(group_ids: tuple[str, ...]) -> str:
    """'A–E' for a run of consecutive single-letter ids, else 'A/B/C'."""
    if (
        len(group_ids) >= 2
        and all(len(g) == 1 for g in group_ids)
        and [ord(g) for g in group_ids] == list(range(ord(group_ids[0]), ord(group_ids[0]) + len(group_ids)))
    ):
        return f"{group_ids[0]}–{group_ids[-1]}"
    return "/".join(group_ids)


def _example_group(pack: Pack) -> str:
    """Group id used in error hints (the behaviour-rule group, else the first group)."""
    if pack.behavior is not None:
        for g in pack.groups:
            if g.role == pack.behavior.role:
                return g.group_id
    return pack.groups[0].group_id if pack.groups else "A"


_DEFAULT_PACK = load_pack(None)
GROUP_IDS = pack_groups(_DEFAULT_PACK)
OUTLETS = pack_outlets(_DEFAULT_PACK)
STREAM_TARGETS = pack_stream_targets(_DEFAULT_PACK)
EDITABLE_KEYS = editable_keys(_DEFAULT_PACK)
_ID_RE = re.compile(r"^[A-Za-z0-9_\-]+$")


class ConfigError(ValueError):
    """Invalid sandbox config; the message lists every problem found."""


# ---- config defaults / loading -------------------------------------------------------------


_PACK_ID_RE = re.compile(r"^[A-Za-z0-9_\-]+$")


def _pack_scenario(pack_id: str) -> dict | None:
    """Synthetic base entry for a scenario pack that is not registered in export_scenarios.SCENARIOS.

    Lets a brand-new pack run straight from the sandbox runner: base config = scenario_config
    of an empty arm on that pack (BASE + knob defaults + group counts x scale).
    """
    if not _PACK_ID_RE.match(pack_id) or not (PACKS_DIR / f"{pack_id}.json").exists():
        return None
    pack = load_pack(pack_id)
    label = pack.title or pack.pack_id
    return {"id": pack.pack_id, "short": label, "title": label, "pack": pack.pack_id, "config": {}}


def _scenario(base_id: str) -> dict:
    for scn in ex.SCENARIOS:
        if scn["id"] == base_id:
            return scn
    synthetic = _pack_scenario(base_id)
    if synthetic is not None:
        return synthetic
    known = ", ".join(s["id"] for s in ex.SCENARIOS)
    packs = ", ".join(sorted(p.stem for p in PACKS_DIR.glob("*.json"))) if PACKS_DIR.is_dir() else ""
    raise ConfigError(f"unknown base scenario {base_id!r} (library: {known}; packs: {packs})")


def scenario_event_ids(pack: Pack | None = None) -> list[str]:
    return (pack or _DEFAULT_PACK).event_ids()


def base_config(base_id: str) -> dict:
    """Default editable config of a library scenario (BASE + arm keys + group sizes/beliefs)."""
    return ex.scenario_config(_scenario(base_id))


def load_config_file(path: str | Path) -> dict:
    """Read a sandbox config: either a config JSON or a scenario JSON (its meta.config)."""
    obj = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(obj, dict) and isinstance(obj.get("meta"), dict) and "config" in obj["meta"]:
        return obj["meta"]["config"]
    if isinstance(obj, dict) and "groups" in obj:
        return obj
    raise ConfigError(f"{path}: not a sandbox config or a scenario JSON with meta.config")


def parse_value(text: str):
    """CLI --set value: JSON literal when possible (numbers / null / true / arrays), else string."""
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


def set_value(cfg: dict, dotted: str, value, pack: Pack | None = None) -> None:
    """Apply one dotted edit onto a (possibly sparse) config: key or groups.<G>.<field>."""
    pack = pack or _DEFAULT_PACK
    keys = editable_keys(pack)
    gids = pack_groups(pack)
    eg = _example_group(pack)
    parts = dotted.split(".")
    if len(parts) == 1:
        if parts[0] not in keys:
            raise ConfigError(
                f"unknown config key {dotted!r} (editable: {', '.join(keys)}; "
                f"groups via groups.{eg}.count / groups.{eg}.initial_belief)"
            )
        cfg[parts[0]] = value
        return
    if len(parts) == 3 and parts[0] == "groups":
        gid, field = parts[1].upper(), parts[2]
        if gid not in gids or field not in ("count", "initial_belief"):
            raise ConfigError(f"unknown group parameter {dotted!r} (use groups.{eg}.count / groups.{eg}.initial_belief)")
        cfg.setdefault("groups", {}).setdefault(gid, {})[field] = value
        return
    raise ConfigError(f"unknown config key {dotted!r}")


# ---- validation / normalization ------------------------------------------------------------


def _as_int(value, name: str, lo: int, hi: int, errs: list[str]) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or int(value) != value:
        errs.append(f"{name} 必须是整数（当前 {value!r}）")
        return lo
    iv = int(value)
    if not lo <= iv <= hi:
        errs.append(f"{name} 超出范围 [{lo}, {hi}]（当前 {iv}）")
    return iv


def _as_float(value, name: str, lo: float, hi: float, errs: list[str]) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        errs.append(f"{name} 必须是数字（当前 {value!r}）")
        return lo
    fv = float(value)
    if not lo <= fv <= hi:
        errs.append(f"{name} 超出范围 [{lo}, {hi}]（当前 {fv}）")
    return fv


def _normalize_interventions(
    raw_list: list, rounds: int, agent_ids: list[str], event_ids: list[str], errs: list[str], pack: Pack
) -> list[dict]:
    agent_set = set(agent_ids)
    outlets = pack_outlets(pack)
    stream_targets = pack_stream_targets(pack)
    claimed = {
        raw.get("id") for raw in raw_list if isinstance(raw, dict) and isinstance(raw.get("id"), str) and raw.get("id")
    }
    out: list[dict] = []
    seen: set[str] = set()
    publish_ids: list[str] = []
    for n, raw in enumerate(raw_list, 1):
        if not isinstance(raw, dict):
            errs.append(f"第 {n} 条干预必须是对象")
            continue
        tag = f"第 {n} 条干预"
        action = raw.get("action")
        if action not in ("publish", "retract"):
            errs.append(f"{tag}的类型必须是「发布」或「撤回」（当前 {action!r}）")
            continue
        iv_id = raw.get("id")
        if iv_id is None or iv_id == "":
            iv_id = f"iv{n:02d}"
            suffix = 1
            while iv_id in seen or iv_id in claimed:
                suffix += 1
                iv_id = f"iv{n:02d}_{suffix}"
        if not isinstance(iv_id, str) or not _ID_RE.match(iv_id):
            errs.append(f"{tag}的编号只能用字母、数字、下划线、连字符（当前 {iv_id!r}）")
            continue
        if iv_id in seen:
            errs.append(f"{tag}的编号与前面的重复：{iv_id!r}")
            continue
        seen.add(iv_id)
        rnd = _as_int(raw.get("round"), f"{tag}的轮次", 1, rounds, errs)
        if action == "retract":
            target = raw.get("target")
            if not isinstance(target, str) or not target:
                errs.append(f"{tag}缺少撤回对象")
                continue
            out.append({"id": iv_id, "action": "retract", "round": rnd, "target": target})
            continue
        via = raw.get("via", "media")
        if via not in ("media", "agent"):
            errs.append(f"{tag}的发送方式必须是「媒体」或「个体」（当前 {via!r}）")
            continue
        text = raw.get("text")
        if not isinstance(text, str) or not text.strip():
            errs.append(f"{tag}的正文不能为空")
            continue
        sdqc = raw.get("sdqc")
        if sdqc is not None and sdqc not in SDQC_LABELS:
            errs.append(f"{tag}的表达类型必须是 支持/否认/求证/评论 或留空（当前 {sdqc!r}）")
            sdqc = None
        stance = _as_float(raw.get("stance", 0.0), f"{tag}的立场", 0.0, 1.0, errs)
        cred = raw.get("credibility")
        if cred is not None:
            cred = _as_float(cred, f"{tag}的可信度", 0.0, 1.0, errs)
        if via == "media":
            outlet = raw.get("outlet_id")
            if outlet not in outlets:
                errs.append(f"{tag}的出口不在可选范围（当前 {outlet!r}）")
                continue
            kind = raw.get("kind", "media")
            if not isinstance(kind, str) or not kind.strip():
                errs.append(f"{tag}的类别不能为空")
                kind = "media"
            publish_ids.append(iv_id)
            out.append({
                "id": iv_id, "action": "publish", "round": rnd, "via": "media",
                "outlet_id": outlet, "text": text, "stance": stance,
                "credibility": cred, "kind": kind, "sdqc": sdqc,
            })
        else:
            sender = raw.get("sender")
            if sender not in agent_set:
                errs.append(f"{tag}的发送者 {sender!r} 不在当前人群里（例如 {agent_ids[0]} … {agent_ids[-1]}）")
                continue
            visibility = raw.get("visibility", "public")
            if visibility not in ("public", "private"):
                errs.append(f"{tag}的可见性必须是「公开」或「私密」（当前 {visibility!r}）")
                continue
            recipients: list[str] = []
            if visibility == "private":
                n_err = len(errs)
                recipients_raw = raw.get("recipients")
                if not isinstance(recipients_raw, list) or not recipients_raw:
                    errs.append(f"{tag}是私密消息，需要至少一位收件人（想公开可见请选公开）")
                else:
                    bad = [r for r in recipients_raw if r not in agent_set]
                    if bad:
                        errs.append(f"{tag}的收件人里有不存在的个体：{bad[:4]}")
                    recipients = [r for r in recipients_raw if r in agent_set and r != sender]
                    if not recipients and len(errs) == n_err:
                        errs.append(f"{tag}的私密消息没有有效收件人（不能只发给自己）")
            kind = raw.get("kind", "comment")
            if not isinstance(kind, str) or not kind.strip():
                kind = "comment"
            channel = raw.get("channel", "public" if visibility == "public" else "private")
            publish_ids.append(iv_id)
            out.append({
                "id": iv_id, "action": "publish", "round": rnd, "via": "agent",
                "sender": sender, "visibility": visibility, "recipients": recipients,
                "text": text, "stance": stance, "credibility": cred,
                "kind": kind, "sdqc": sdqc, "channel": str(channel),
            })
    valid_targets = set(stream_targets) | set(event_ids) | {"iv:" + i for i in publish_ids}
    for iv in out:
        if iv["action"] == "retract" and iv["target"] not in valid_targets:
            errs.append(
                f"撤回对象无效：{iv['target']!r}（可选数据流 {list(stream_targets)}、场景事件或某条发布）"
            )
    return out


def normalize_config(cfg: dict, base_id: str | None = None) -> dict:
    """Merge cfg onto the base scenario defaults, cast + validate everything; raises ConfigError."""
    if not isinstance(cfg, dict):
        raise ConfigError("config must be a JSON object")
    base_id = base_id or cfg.get("base") or "seed_b6"
    pack = ex.pack_of(_scenario(base_id))
    out = base_config(base_id)
    keys = editable_keys(pack)
    gids = pack_groups(pack)
    span = group_span(gids)
    errs: list[str] = []
    for key, value in cfg.items():
        if key == "base":
            continue
        if key in keys:
            out[key] = value
        elif key == "groups":
            if not isinstance(value, dict):
                errs.append(f"groups 必须是对象 {{{gids[0]}..{gids[-1]}: {{count, initial_belief}}}}")
                continue
            for gid, g in value.items():
                if gid not in out["groups"]:
                    errs.append(f"未知群组 groups.{gid}（应为 {span}）")
                    continue
                if not isinstance(g, dict):
                    errs.append(f"groups.{gid} 必须是含 count / initial_belief 的对象")
                    continue
                for fk in g:
                    if fk not in ("count", "initial_belief"):
                        errs.append(f"未知字段 groups.{gid}.{fk}")
                for fk in ("count", "initial_belief"):
                    if fk in g:
                        out["groups"][gid][fk] = g[fk]
        elif key == "interventions":
            if value is not None and not isinstance(value, list):
                errs.append("interventions 必须是数组")
            else:
                out["interventions"] = copy.deepcopy(list(value or []))
        else:
            errs.append(f"未知配置项 {key!r}")

    out["seed"] = _as_int(out["seed"], "seed", 0, 999999, errs)
    out["rounds"] = _as_int(out["rounds"], "rounds", 1, 60, errs)
    out["base_public_rate"] = _as_float(out["base_public_rate"], "base_public_rate", 0.0, 1.0, errs)
    out["peer_pressure"] = _as_float(out["peer_pressure"], "peer_pressure", 0.0, 1.0, errs)
    out["micro_macro_coupling"] = _as_float(out["micro_macro_coupling"], "micro_macro_coupling", 0.0, 1.0, errs)
    out["selective_exposure"] = _as_float(out["selective_exposure"], "selective_exposure", 0.0, 1.0, errs)
    # Pack-declared knobs: int -> [min, max] (max "rounds" = the rounds value); float -> [min, max],
    # nullable knobs accept null (kept as None).
    for key, spec in pack.knobs.items():
        value = out.get(key)
        typ = str(spec.get("type", "float"))
        lo = spec.get("min", 0)
        hi = spec.get("max")
        if hi == "rounds":
            hi = out["rounds"]
        if typ == "int":
            out[key] = _as_int(value, key, int(lo), int(hi), errs)
        elif value is not None:
            out[key] = _as_float(value, key, float(lo), float(hi), errs)

    total = 0
    for gid in gids:
        g = out["groups"][gid]
        g["count"] = _as_int(g["count"], f"groups.{gid}.count", 1, 60, errs)
        g["initial_belief"] = _as_float(g["initial_belief"], f"groups.{gid}.initial_belief", 0.0, 1.0, errs)
        total += int(g["count"])
    if total > 200:
        errs.append(f"总人数 {total} 超过上限 200")

    if out["seed_group"] is not None and out["seed_group"] not in gids:
        errs.append(f"seed_group 必须是 {span} 或 null（当前 {out['seed_group']!r}）")
        out["seed_group"] = None
    if out["seed_count"] is not None:
        if out["seed_group"] is None:
            errs.append("seed_count 需要同时设置 seed_group")
        else:
            out["seed_count"] = _as_int(
                out["seed_count"], "seed_count", 1, out["groups"][out["seed_group"]]["count"], errs
            )
    if out["seed_belief"] is not None:
        out["seed_belief"] = _as_float(out["seed_belief"], "seed_belief", 0.0, 1.0, errs)
        if out["seed_group"] is None:
            errs.append("seed_belief 需要同时设置 seed_group")
    if out["seed_group"] is not None:
        if out["seed_belief"] is None:
            errs.append("seed_group 需要同时设置 seed_belief（种子初始信念）")
        if out["seed_count"] is None:
            out["seed_count"] = out["groups"][out["seed_group"]]["count"]

    agent_ids = [
        f"{gid}-{i}" for gid in gids for i in range(1, int(out["groups"][gid]["count"]) + 1)
    ]
    out["interventions"] = _normalize_interventions(
        out["interventions"], out["rounds"], agent_ids, pack.event_ids(), errs, pack
    )
    if errs:
        raise ConfigError("；".join(errs))
    return out


# ---- describe / run / export ---------------------------------------------------------------


def _fmt(value) -> str:
    if value is None:
        return "默认"
    if isinstance(value, float):
        return f"{value:g}"
    return str(value)


def describe_changes(cfg: dict) -> list[str]:
    """Plain-Chinese list of differences from the base scenario's default config."""
    norm = normalize_config(cfg)
    pack = ex.pack_of(_scenario(norm["base"]))
    base = base_config(norm["base"])
    gl = pack.labels.get("groups", {})
    parts: list[str] = []
    for key in editable_keys(pack):
        if norm[key] != base[key]:
            b, n = base[key], norm[key]
            if key == "seed_group":
                b, n = b or "无", n or "无"
            parts.append(f"{key_label(pack, key)} {_fmt(b)}→{_fmt(n)}")
    for gid in pack_groups(pack):
        b, n = base["groups"][gid], norm["groups"][gid]
        gname = gl.get(gid, gid + " 组")
        if n["count"] != b["count"]:
            parts.append(f"{gname}人数 {b['count']}→{n['count']}")
        if abs(n["initial_belief"] - b["initial_belief"]) > 1e-12:
            parts.append(f"{gname}初始信念 {_fmt(b['initial_belief'])}→{_fmt(n['initial_belief'])}")
    if norm["interventions"]:
        pub = sum(1 for iv in norm["interventions"] if iv["action"] == "publish")
        ret = len(norm["interventions"]) - pub
        extra = f"发布 {pub} / 撤回 {ret}" if pub and ret else (f"发布 {pub}" if pub else f"撤回 {ret}")
        parts.append(f"手动干预 {len(norm['interventions'])} 条（{extra}）")
    return parts


def run_config(cfg: dict, collect_snapshots: bool = True, on_round=None) -> dict:
    """Run the engine for a sandbox config (condition "none"); returns run_smartwatch_p1.run's dict.

    on_round(round_no, rounds) is called after each round's snapshot (progress reporting only).
    """
    norm = normalize_config(cfg)
    pack = ex.pack_of(_scenario(norm["base"]))
    from scenario_runner import run

    return run(
        "none",
        int(norm["seed"]),
        pack=pack,
        options={key: norm[key] for key in pack.knobs},
        rounds=norm["rounds"],
        scale=ex.BASE["scale"],
        peer_pressure=norm["peer_pressure"],
        base_public_rate=norm["base_public_rate"],
        micro_macro_coupling=norm["micro_macro_coupling"],
        selective_exposure=norm["selective_exposure"],
        seed_group=norm["seed_group"],
        seed_count=norm["seed_count"],
        seed_belief=norm["seed_belief"],
        collect_snapshots=collect_snapshots,
        group_overrides={
            gid: {"count": g["count"], "initial_belief": g["initial_belief"]}
            for gid, g in norm["groups"].items()
        },
        interventions=norm["interventions"],
        on_round=on_round,
    )


def export_scenario(
    cfg: dict,
    result: dict,
    *,
    scenario_id: str | None = None,
    title: str | None = None,
    desc: str | None = None,
    short: str | None = None,
    order: int = 99,
) -> tuple[dict, list[str], list[str]]:
    """Assemble + validate a scenario JSON (same schema as export_scenarios.py) from a sandbox run."""
    norm = normalize_config(cfg)
    base = _scenario(norm["base"])
    pack = ex.pack_of(base)
    snapshots = result.get("snapshots") or []
    if not snapshots:
        raise ConfigError("engine run returned no snapshots (collect_snapshots=True required)")
    sid = scenario_id or f"custom_{norm['base']}_s{norm['seed']}"
    log = ex.build_log(snapshots, {})
    shots, skipped = ex.build_shots({"id": sid, "arm": sid}, log, pack)
    messages = list(log["messages"].values())
    expressions = log["expressions"]
    t50_rec = ex.t50_of(snapshots)
    final_mean = sum(a["belief"] for a in snapshots[-1]["agents"]) / len(snapshots[-1]["agents"])
    total = round(sum(s["dur"] for s in shots), 3)
    tmpl_n = sum(1 for m in messages if m["text_source"] == "template")
    scen_n = sum(1 for m in messages if m["text_source"] == "scenario")
    changes = describe_changes(norm)
    if title is None:
        src = (
            f"「{base['short']}」（{base['title']}）"
            if base.get("title") and base["title"] != base["short"]
            else f"「{base['short']}」"
        )
        title = f"沙盒派生：基于{src} · 随机种子 {norm['seed']}"
    if desc is None:
        desc = f"基于「{base['short']}」· " + (" · ".join(changes) if changes else "未修改参数")
    if short is None:
        short = f"{base['short']}·种子{norm['seed']}"
    stats = f"沙盒运行 · 随机种子 {norm['seed']} · " + (f"{len(changes)} 处改动" if changes else "与基准配置一致")
    display_note = f"随机种子 {norm['seed']}：终局 {final_mean:.3f} · " \
        + (f"第 {t50_rec} 轮跨线" if t50_rec else "未跨线")
    meta = {
        "scenarioId": sid,
        "order": order,
        "shortName": short,
        "title": title,
        "desc": desc,
        "source": "scripts/sandbox_runner.py",
        "arm": sid,
        "condition": "none",
        "seed": norm["seed"],
        "config": norm,
        "rounds": len(snapshots),
        "agents": len(snapshots[0]["agents"]),
        "eventCount": len(log["events"]),
        "messageCount": len(messages),
        "expressionCount": len(expressions),
        "shotCount": len(shots),
        "total": total,
        "t50": -1 if t50_rec is None else t50_rec,
        "validated": True,
        "generatedBy": "scripts/sandbox_runner.py",
        "stats": stats,
        "displayNote": display_note,
        "textNote": f"台词：模拟器模板（{tmpl_n} 条）+ 剧本原文（{scen_n} 条）",
        "textLayer": {
            "source": "", "promptVersion": "", "model": "", "temperature": 0.0,
            "generatedAt": "", "llm": 0, "scenario": scen_n, "template": tmpl_n,
        },
        **ex.pack_meta(pack),
    }
    data = {"meta": meta, "events": log["events"], "messages": messages, "shots": shots, "rounds": log["rounds"]}
    errors = ex.validate({"id": sid, "arm": sid}, data, snapshots, (final_mean, t50_rec), None)
    return data, errors, skipped


def run_and_export(cfg: dict, out_path: str | Path | None = None, on_round=None, **meta_opts) -> dict:
    """Normalize config, run the engine, validate and write the scenario JSON."""
    norm = normalize_config(cfg)
    sid = meta_opts.get("scenario_id") or f"custom_{norm['base']}_s{norm['seed']}"
    result = run_config(norm, on_round=on_round)
    data, errors, skipped = export_scenario(norm, result, **meta_opts)
    if errors:
        raise ConfigError("scenario validation failed: " + "；".join(errors))
    path = Path(out_path) if out_path else SANDBOX_DIR / f"scenario_{sid}.json"
    _atomic_write_text(path, json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    return {"path": path, "data": data, "skipped": skipped, "result": result}


def _atomic_write_text(p: Path, text: str) -> None:
    """tmp + os.replace; on Windows a reader holding p open without delete-share makes os.replace
    raise PermissionError, so retry briefly and fall back to a direct write."""
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    for attempt in range(12):
        try:
            os.replace(tmp, p)
            return
        except PermissionError:
            time.sleep(0.02 * (attempt + 1))
    p.write_text(text, encoding="utf-8")
    try:
        tmp.unlink()
    except OSError:
        pass


def _write_progress(path: str | Path | None, payload: dict) -> None:
    """Atomically write the progress JSON (tmp + os.replace) so a polling UI never reads half a file."""
    if not path:
        return
    _atomic_write_text(Path(path), json.dumps(payload, ensure_ascii=False))


# ---- CLI -----------------------------------------------------------------------------------


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Sandbox runner: editable scenario config + publish/retract interventions -> scenario JSON"
    )
    ap.add_argument("--base", default="", help="base scenario id (default seed_b6, or config.base)")
    ap.add_argument("--config", default="", help="config JSON or scenario JSON (meta.config); --set/--intervention apply on top")
    ap.add_argument("--set", action="append", default=[], metavar="KEY=VALUE",
                    help="edit a parameter, e.g. media_repetition=12 or groups.D.count=20 (repeatable)")
    ap.add_argument("--intervention", action="append", default=[], metavar="JSON",
                    help="publish/retract intervention object (repeatable)")
    ap.add_argument("--id", default="", help="scenarioId of the output (default custom_<base>_s<seed>)")
    ap.add_argument("--short", default="", help="short tab name (default <base short>·s<seed>)")
    ap.add_argument("--title", default="", help="title line (default auto)")
    ap.add_argument("--desc", default="", help="description line (default auto)")
    ap.add_argument("--order", type=int, default=99, help="meta.order (default 99, after the 8 library tabs)")
    ap.add_argument("--out", default="", help="output path (default runs/sandbox/scenario_<id>.json)")
    ap.add_argument("--progress-file", default="", help="write atomic JSON progress/status here (for a watching UI)")
    ap.add_argument("--print-config", action="store_true", help="print the normalized config and exit")
    args = ap.parse_args()

    progress = args.progress_file or None
    t0 = time.time()

    def emit(stage: str, **kw) -> None:
        payload = {"stage": stage, "elapsed": round(time.time() - t0, 1)}
        payload.update(kw)
        _write_progress(progress, payload)

    sparse: dict = {}
    base_id = args.base
    if args.config:
        try:
            loaded = load_config_file(args.config)
        except ConfigError as exc:
            emit("error", error=str(exc))
            raise SystemExit(f"config error: {exc}")
        except OSError as exc:
            emit("error", error=f"cannot read config: {exc}")
            raise SystemExit(f"config error: cannot read {args.config}: {exc}")
        base_id = base_id or str(loaded.get("base") or "")
        sparse = {k: v for k, v in loaded.items() if k != "base"}
    base_id = base_id or "seed_b6"
    try:
        pack = ex.pack_of(_scenario(base_id))
        for kv in args.set:
            key, sep, raw = kv.partition("=")
            if not sep:
                raise ConfigError(f"--set expects KEY=VALUE, got {kv!r}")
            set_value(sparse, key.strip(), parse_value(raw.strip()), pack)
        for raw in args.intervention:
            try:
                obj = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ConfigError(f"--intervention expects JSON: {exc}") from exc
            items = obj if isinstance(obj, list) else [obj]
            sparse["interventions"] = [*sparse.get("interventions", []), *items]
        norm = normalize_config(sparse, base_id)
    except ConfigError as exc:
        emit("error", error=str(exc))
        raise SystemExit(f"config error: {exc}")

    if args.print_config:
        print(json.dumps(norm, ensure_ascii=False, indent=2))
        return
    sid = args.id or f"custom_{norm['base']}_s{norm['seed']}"
    meta_opts = {
        "scenario_id": sid,
        "short": args.short or None,
        "title": args.title or None,
        "desc": args.desc or None,
        "order": args.order,
    }
    try:
        emit("run", scenarioId=sid, round=0, rounds=norm["rounds"])
        out = run_and_export(
            norm,
            args.out or None,
            on_round=lambda k, n: emit("run", scenarioId=sid, round=k, rounds=n),
            **meta_opts,
        )
    except ConfigError as exc:
        emit("error", scenarioId=sid, error=str(exc))
        raise SystemExit(f"error: {exc}")
    except Exception as exc:  # noqa: BLE001 - report any engine failure to the watching UI
        emit("error", scenarioId=sid, error=f"{type(exc).__name__}: {exc}")
        raise
    meta = out["data"]["meta"]
    path = out["path"].resolve()
    try:
        rel = path.relative_to(ROOT).as_posix()
    except ValueError:
        rel = str(path)
    emit(
        "done",
        scenarioId=sid,
        path=rel,
        title=meta["title"],
        stats=meta["stats"],
        final=round(float(out["result"]["metrics"]["mean_final_belief"]), 6),
        t50=int(meta["t50"]),
        shots=int(meta["shotCount"]),
        messages=int(meta["messageCount"]),
    )
    print(f"wrote {out['path']} ({out['path'].stat().st_size / 1024:.0f} KB)")
    print(f"  {meta['title']}")
    print(f"  {meta['desc']}")
    print(f"  {meta['stats']} | {meta['displayNote']}")
    print(
        f"  shots={meta['shotCount']} ({meta['total']:.1f}s) events={meta['eventCount']} "
        f"messages={meta['messageCount']} skipped={out['skipped'] or '-'}"
    )


if __name__ == "__main__":
    main()
