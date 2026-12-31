"""Realize the LLM voice lines of any scenario JSON (sandbox custom or library) -> text layer.

Works from the scenario JSON alone (meta / events / messages / rounds): every message the frozen
voice pipeline generates (kind=rumor private forwards, kind=comment + visibility=post public
comments) gets one line from the model, prompted exactly like runs/social_eval/llm_voice_text.json
(scripts/llm_voice.py, PROMPT_VERSION: group profile + sender state at that round + recently
received messages).  Scenario-authored texts (media, e_* events, interventions) stay verbatim.
Rebuilding the jobs from the seed_b6 scenario JSON reproduces all 409 frozen prompt digests.

Modes
  --preview N          print the header + N sample prompts (round-robin across labels; no key, no write)
  --preview-ids a,b    print the prompts of specific message ids
  --limit N            smoke: generate the first N pending lines, print template -> model samples,
                       write nothing
  (default)            batch: generate all pending lines (cached by prompt digest + model +
                       temperature + lint), write the text layer, and apply the lines to the
                       scenario JSON (text / text_source=llm / meta.textLayer / meta.textNote) for
                       files under runs/sandbox/; --no-apply skips that, --out-scenario writes a
                       renamed copy instead (for library scenarios), --apply-library explicitly
                       applies to a library scenario JSON in place (events/shots/rounds are
                       self-checked unchanged)

    python scripts/realize_scenario_voice.py runs/sandbox/scenario_custom_seq_k8_s7.json --preview 6
    COGMEM_LLM_API_KEY=... python scripts/realize_scenario_voice.py runs/sandbox/scenario_custom_seq_k8_s7.json --limit 8
    COGMEM_LLM_API_KEY=... python scripts/realize_scenario_voice.py runs/sandbox/scenario_custom_seq_k8_s7.json
    python scripts/realize_scenario_voice.py unity_viewer/Assets/StreamingAssets/scenarios/scenario_seq_k8.json \
        --out-scenario runs/sandbox/scenario_seq_k8_voice.json
    COGMEM_LLM_API_KEY=... python scripts/realize_scenario_voice.py \
        unity_viewer/Assets/StreamingAssets/scenarios/scenario_seq_k8.json --apply-library

The key is read from COGMEM_LLM_API_KEY, never stored.  After applying, press F2 in the player to
reload the sandbox tabs (or restart it).  The text layer runs/sandbox/voice_<scenarioId>.json is
the cache: rerunning after e.g. a sandbox re-run restores the lines without new API calls.
--layer must not point at the frozen runs/social_eval/llm_voice_text.json (copy it under
runs/sandbox first if you want to reuse the seed_b6 lines as cache).
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from cogmem.llm.base import OpenAICompatClient  # noqa: E402
from cogmem.social.pack import Pack, pack_for_scenario  # noqa: E402
from llm_voice import (  # noqa: E402
    STATE_KEYS, build_user_prompt, cjk_count, clean_line, is_llm_target, label_of, lint_line,
    prompt_digest, prompt_version, recent_received, system_prompt,
)

SANDBOX_DIR = ROOT / "runs" / "sandbox"
FROZEN_LAYER = ROOT / "runs" / "social_eval" / "llm_voice_text.json"
RETRY_FEEDBACK = "\n\n【重写】你上一稿写的是「{prev}」，不合格：{errs}。请严格按全部要求重写 1 句，只输出台词本身。"
LABEL_ORDER = ("Support", "Deny", "Query", "Comment", "Rumor")


def rel_to_root(p: Path) -> str:
    try:
        return p.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(p)


def is_under(p: Path, folder: Path) -> bool:
    try:
        p.resolve().relative_to(folder.resolve())
        return True
    except ValueError:
        return False


def _atomic_write_text(p: Path, text: str) -> None:
    """tmp + os.replace; retry briefly when a reader on Windows holds p open without delete-share."""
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


# ---- scenario -> prompts --------------------------------------------------------------------


def template_of(m: dict) -> str:
    t = m.get("template_text")
    return t if isinstance(t, str) and t else (m.get("text") or "")


def scenario_context(data: dict) -> dict:
    """Lookup tables derived from the scenario JSON alone (no snapshot files needed)."""
    rounds = data.get("rounds") or []
    events = data.get("events") or []
    round_by_no = {int(r["round"]): {a["id"]: a for a in r["agents"]} for r in rounds}
    group_counts: dict[str, int] = {}
    for a in (rounds[0]["agents"] if rounds else []):
        group_counts[a["group_id"]] = group_counts.get(a["group_id"], 0) + 1
    first_idx: dict[str, int] = {}
    for i, e in enumerate(events):
        first_idx.setdefault(e["message_id"], i)
    ev_idx = [
        {"idx": i, "message_id": e["message_id"], "sender": e["sender"],
         "recipient": e["recipient"], "round": int(e["round"])}
        for i, e in enumerate(events)
    ]
    # recent_received reads the engine template text (as in the frozen seed_b6 generation), so
    # prompt digests stay stable whether or not the scenario JSON was already applied.
    tpl_msgs = {
        m["message_id"]: {"sender": m["sender"], "text": template_of(m)} for m in data["messages"]
    }
    return {"round_by_no": round_by_no, "group_counts": group_counts, "first_idx": first_idx,
            "ev_idx": ev_idx, "tpl_msgs": tpl_msgs, "rounds_total": len(rounds)}


def target_messages(data: dict) -> list[dict]:
    return [m for m in data["messages"] if is_llm_target(m)]


def build_jobs(data: dict, ctx: dict, claim: str, truth: str, existing: dict,
               model: str, temperature: float, pack: Pack) -> list[dict]:
    targets = target_messages(data)
    targets.sort(key=lambda m: (int(m["round"]), ctx["first_idx"].get(m["message_id"], 0)))
    system = system_prompt(pack)
    sdqc_desc = pack.voice.sdqc_desc
    jobs: list[dict] = []
    for m in targets:
        mid = m["message_id"]
        state = ctx["round_by_no"].get(int(m["round"]), {}).get(m["sender"])
        if state is None:
            raise SystemExit(f"{mid}: no agent state for {m['sender']} @ R{m['round']} in rounds")
        label = label_of(m)
        if label != "Rumor" and label not in sdqc_desc:
            raise SystemExit(f"{mid}: comment target has unknown sdqc {m.get('sdqc')!r}")
        template = template_of(m)
        pm = {"mid": mid, "idx": ctx["first_idx"].get(mid, 0), "round": int(m["round"]),
              "sender": m["sender"], "kind": m["kind"], "visibility": m["visibility"], "sdqc": m["sdqc"]}
        received = recent_received(pm, ctx["ev_idx"], ctx["tpl_msgs"])
        group_count = ctx["group_counts"].get(state["group_id"], 1)
        user = build_user_prompt(pm, state, received, claim, truth, ctx["rounds_total"], group_count,
                                 pack=pack)
        digest = prompt_digest(system, user)
        cached = None
        old = existing.get(mid)
        if (old and old.get("source") == "llm" and old.get("prompt_sha256") == digest
                and old.get("model") == model
                and abs(float(old.get("temperature", -1)) - temperature) < 1e-9
                and old.get("text") and not lint_line(label, old["text"], template, pack=pack)):
            cached = old
        jobs.append({"mid": mid, "m": pm, "round": int(m["round"]), "sender": m["sender"],
                     "kind": m["kind"], "visibility": m["visibility"], "label": label,
                     "template": template, "state": state, "received": received,
                     "user": user, "digest": digest, "cached": cached})
    return jobs


def pick_preview(jobs: list[dict], n: int) -> list[dict]:
    """Round-robin across labels first (every voice type shows up), then the next in log order."""
    by_label: dict[str, list[dict]] = {}
    for j in jobs:
        by_label.setdefault(j["label"], []).append(j)
    labels = [l for l in LABEL_ORDER if l in by_label] + [l for l in by_label if l not in LABEL_ORDER]
    picked: list[dict] = []
    pos = 0
    while len(picked) < n and any(pos < len(by_label[l]) for l in labels):
        for l in labels:
            if len(picked) >= n:
                break
            if pos < len(by_label[l]):
                picked.append(by_label[l][pos])
        pos += 1
    return picked


def print_header(data: dict, jobs: list[dict], layer_rel: str, model: str, temperature: float,
                 n_scen: int, n_cached: int, pack: Pack) -> None:
    meta = data["meta"]
    sid = meta.get("scenarioId") or "?"
    by_label = Counter(j["label"] for j in jobs)
    labels = " · ".join(f"{l} {by_label[l]}" for l in LABEL_ORDER if by_label.get(l)) or "—"
    system = system_prompt(pack)
    print(f"场景 {sid}「{meta.get('title', '')}」")
    print(f"  {meta.get('rounds')} 轮 · {meta.get('agents')} 人 · {len(data['messages'])} 条消息 = "
          f"LLM 目标 {len(jobs)}（{labels}）+ 场景/干预原文 {n_scen}")
    print(f"  prompt {prompt_version(pack)} · system_sha256 {hashlib.sha256(system.encode('utf-8')).hexdigest()[:16]}"
          f" · model {model} · temperature {temperature:g}")
    print(f"  text layer {layer_rel} · cached {n_cached} / pending {len(jobs) - n_cached}")


def print_preview(picked: list[dict], total: int, pack: Pack) -> None:
    print()
    print(f"===== SYSTEM（prompt {prompt_version(pack)}，所有消息共用）=====")
    print(system_prompt(pack))
    for i, j in enumerate(picked, 1):
        g = j["state"]["group_id"]
        cache_note = "命中缓存（批量时不重生成）" if j["cached"] is not None else "待生成"
        print()
        print(f"===== 样例 {i}/{len(picked)} · {j['mid']} · {j['label']} · R{j['round']} · {j['sender']}"
              f"（{g} 组）· {j['kind']}/{j['visibility']} · {cache_note} =====")
        print(f"模板原文：「{j['template']}」")
        print("----- USER PROMPT -----")
        print(j["user"])
    print()
    print(f"（以上为 {len(picked)}/{total} 个待生成目标的 prompt 预览：未调用接口、未写盘）")


# ---- generation -----------------------------------------------------------------------------


def generate(job: dict, llm: OpenAICompatClient, temperature: float, max_tokens: int,
             retries: int, pack: Pack) -> dict:
    t0 = time.time()
    feedback = ""
    best = None  # (n_errs, text, errs)
    api_error = ""
    attempts = 0
    system = system_prompt(pack)
    for _ in range(1 + retries):
        attempts += 1
        try:
            raw = llm.complete(system=system, user=job["user"] + feedback,
                               temperature=temperature, max_tokens=max_tokens)
        except Exception as exc:  # noqa: BLE001 - network errors are retried, then reported
            api_error = f"{type(exc).__name__}: {exc}"
            time.sleep(1.0 + 1.5 * attempts)
            continue
        text = clean_line(raw)
        errs = lint_line(job["label"], text, job["template"], pack=pack)
        if best is None or len(errs) < best[0]:
            best = (len(errs), text, errs)
        if not errs:
            return {"text": text, "errs": [], "attempts": attempts,
                    "latency_s": round(time.time() - t0, 2)}
        feedback = RETRY_FEEDBACK.format(prev=text, errs="；".join(errs))
    if best is not None:
        return {"text": best[1], "errs": best[2], "attempts": attempts,
                "latency_s": round(time.time() - t0, 2), "error": api_error}
    return {"text": "", "errs": ["接口调用失败"], "attempts": attempts,
            "latency_s": round(time.time() - t0, 2), "error": api_error}


def assemble_layer(data: dict, jobs: list[dict], results: dict, ctx: dict, args,
                   prev_meta: dict, scn_path: Path, pack: Pack) -> dict:
    sid = data["meta"].get("scenarioId") or scn_path.stem
    llm_entries: dict[str, dict] = {}
    regenerated = 0
    for job in jobs:
        mid = job["mid"]
        res = results.get(mid)
        if res is not None:
            regenerated += 1
            entry = {
                "text": res["text"], "source": "llm", "label": job["label"],
                "template_text": job["template"], "prompt_sha256": job["digest"],
                "model": args.model, "temperature": args.temperature,
                "chars": len(res["text"]), "cjk": cjk_count(res["text"]),
                "attempts": res["attempts"], "lint": "ok" if not res["errs"] else res["errs"],
                "round": job["round"], "sender": job["sender"], "group": job["state"]["group_id"],
                "kind": job["kind"], "visibility": job["visibility"],
                "state": {k: job["state"][k] for k in STATE_KEYS},
                "received": job["received"],
            }
            if res.get("error"):
                entry["last_error"] = res["error"]
            if args.store_prompts:
                entry["user_prompt"] = job["user"]
            llm_entries[mid] = entry
        elif job["cached"] is not None:
            entry = dict(job["cached"])
            if args.store_prompts and "user_prompt" not in entry:
                entry["user_prompt"] = job["user"]
            llm_entries[mid] = entry

    scen_entries: dict[str, dict] = {}
    for m in data["messages"]:
        if is_llm_target(m):
            continue
        t = template_of(m)
        st = ctx["round_by_no"].get(int(m["round"]), {}).get(m["sender"])
        scen_entries[m["message_id"]] = {
            "text": t, "source": "scenario", "label": "scenario", "kind": m["kind"],
            "visibility": m["visibility"], "round": m["round"], "sender": m["sender"],
            "group": st["group_id"] if st else "", "template_text": t,
            "note": "场景事件 / 干预原文，不由模型生成",
        }

    texts: dict[str, dict] = {}
    for m in data["messages"]:
        mid = m["message_id"]
        if mid in llm_entries:
            texts[mid] = llm_entries[mid]
        elif mid in scen_entries:
            texts[mid] = scen_entries[mid]

    llm_ids = [j["mid"] for j in jobs]
    failed = [mid for mid in llm_ids if mid in texts and texts[mid].get("lint") != "ok"]
    ok_llm = sum(1 for mid in llm_ids if mid in texts) - len(failed)
    by_label: dict[str, int] = {}
    for j in jobs:
        by_label[j["label"]] = by_label.get(j["label"], 0) + 1
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    meta = {
        "prompt_version": prompt_version(pack),
        "system_sha256": hashlib.sha256(system_prompt(pack).encode("utf-8")).hexdigest()[:16],
        "model": args.model, "base_url": args.base_url, "temperature": args.temperature,
        "max_tokens": args.max_tokens,
        "generated_at": now if regenerated or not prev_meta.get("generated_at") else prev_meta["generated_at"],
        "updated_at": now,
        "source_scenario": rel_to_root(scn_path),
        "scenario_id": sid,
        "message_count": len(data["messages"]),
        "llm_count": len(llm_ids), "llm_ok": ok_llm, "llm_failed": len(failed),
        "scenario_count": len(scen_entries),
        "counts_by_label": dict(sorted(by_label.items())),
        "note": "台词 = 发送者当轮状态 + 群体画像 + 刚收到的消息 → 模型；场景事件 / 干预原文保留",
        "generatedBy": "scripts/realize_scenario_voice.py",
    }
    return {"meta": meta, "texts": texts}


# ---- apply / verify -------------------------------------------------------------------------


def apply_layer(data: dict, layer: dict, layer_rel: str) -> tuple[int, int]:
    """Write the layer's lines into the scenario JSON in place (mutates data)."""
    texts = layer["texts"]
    llm_n = scen_n = 0
    for m in data["messages"]:
        mid = m["message_id"]
        e = texts.get(mid)
        if is_llm_target(m):
            if not e or e.get("source") != "llm" or e.get("lint") != "ok" or not e.get("text"):
                raise SystemExit(f"{mid}: no valid llm line in layer; refusing to apply")
            if not m.get("template_text"):
                m["template_text"] = template_of(m)
            m["text"] = e["text"]
            m["text_source"] = "llm"
            llm_n += 1
        else:
            if not e or e.get("source") != "scenario" or m.get("text") != template_of(m):
                raise SystemExit(f"{mid}: scenario text mismatch in layer; refusing to apply")
            m["text_source"] = "scenario"
            scen_n += 1
    lm = layer["meta"]
    meta = data["meta"]
    meta["textLayer"] = {
        "source": layer_rel, "promptVersion": lm.get("prompt_version", ""),
        "model": lm.get("model", ""), "temperature": float(lm.get("temperature", 0.0) or 0.0),
        "generatedAt": lm.get("generated_at", ""), "llm": llm_n, "scenario": scen_n, "template": 0,
    }
    meta["textNote"] = f"台词：模型按人物设定与当轮状态撰写（{llm_n} 条）+ 剧本原文（{scen_n} 条）"
    return llm_n, scen_n


def verify_applied(data: dict, layer: dict, snapshot: dict, pack: Pack) -> list[str]:
    """Self-check of the applied scenario JSON (text layer consistency + untouched engine data)."""
    errs: list[str] = []
    meta, messages = data["meta"], data["messages"]
    ids = [m["message_id"] for m in messages]
    if len(ids) != len(set(ids)):
        errs.append("duplicate message ids")
    if len(messages) != meta.get("messageCount") or len(data["events"]) != meta.get("eventCount") \
            or len(data["shots"]) != meta.get("shotCount"):
        errs.append("meta counts mismatch")
    texts = layer["texts"]
    if set(texts) != set(ids):
        errs.append(f"layer coverage mismatch: missing {len(set(ids) - set(texts))} extra {len(set(texts) - set(ids))}")
    llm_n = 0
    for m in messages:
        mid = m["message_id"]
        e = texts.get(mid) or {}
        if is_llm_target(m):
            llm_n += 1
            if m.get("text_source") != "llm" or m.get("text") != e.get("text"):
                errs.append(f"{mid}: not applied")
            elif lint_line(label_of(m), m["text"], template_of(m), pack=pack):
                errs.append(f"{mid}: lint failed after apply")
            if not m.get("template_text"):
                errs.append(f"{mid}: template_text lost")
        elif m.get("text_source") != "scenario" or m.get("text") != template_of(m):
            errs.append(f"{mid}: scenario text changed")
    tl = meta.get("textLayer") or {}
    if tl.get("llm") != llm_n or tl.get("scenario") != len(messages) - llm_n or tl.get("template") != 0:
        errs.append("meta.textLayer counts mismatch")
    note = meta.get("textNote") or ""
    if f"（{llm_n} 条）" not in note or f"（{len(messages) - llm_n} 条）" not in note:
        errs.append("meta.textNote counts mismatch")
    for k in ("events", "shots", "rounds"):
        if json.dumps(data[k], ensure_ascii=False, separators=(",", ":")) != snapshot[k]:
            errs.append(f"{k} changed during apply")
    return errs


# ---- CLI ------------------------------------------------------------------------------------


def main() -> None:
    ap = argparse.ArgumentParser(
        description="LLM voice lines for a scenario JSON (sandbox custom or library) -> text layer")
    ap.add_argument("scenario", help="scenario JSON path, e.g. runs/sandbox/scenario_custom_seq_k8_s7.json")
    ap.add_argument("--model", default=os.getenv("COGMEM_LLM_MODEL", "deepseek-chat"))
    ap.add_argument("--base-url", default=os.getenv("COGMEM_LLM_BASE_URL", "https://api.deepseek.com/v1"))
    ap.add_argument("--temperature", type=float, default=0.9)
    ap.add_argument("--max-tokens", type=int, default=80)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--retries", type=int, default=2, help="extra attempts after a line fails lint")
    ap.add_argument("--layer", default="", help="text layer path (default runs/sandbox/voice_<scenarioId>.json)")
    ap.add_argument("--preview", type=int, default=0, metavar="N",
                    help="print N sample prompts and exit (no key, nothing written)")
    ap.add_argument("--preview-ids", default="", help="comma-separated message ids whose prompts to print")
    ap.add_argument("--limit", type=int, default=0,
                    help="smoke: generate only the first N pending lines, print samples, write nothing")
    ap.add_argument("--apply", action="store_true",
                    help="apply to the scenario JSON in place (default for files under runs/sandbox/)")
    ap.add_argument("--apply-library", action="store_true",
                    help="explicitly allow applying in place to a library scenario JSON "
                         "(unity_viewer/Assets/StreamingAssets/scenarios/); events/shots/rounds are "
                         "self-checked unchanged before the file is rewritten")
    ap.add_argument("--no-apply", action="store_true", help="never touch the scenario JSON (text layer only)")
    ap.add_argument("--out-scenario", default="",
                    help="write the applied scenario to a new path (for library scenarios)")
    ap.add_argument("--scenario-id", default="", help="with --out-scenario: new scenarioId (default <id>_voice)")
    ap.add_argument("--short", default="", help="with --out-scenario: new shortName (default <short>·台词)")
    ap.add_argument("--title", default="", help="with --out-scenario: new title (default <title>（LLM 台词）)")
    ap.add_argument("--order", type=int, default=None, help="with --out-scenario: meta.order (default 99)")
    ap.add_argument("--refresh", action="store_true", help="ignore cached lines and regenerate everything")
    ap.add_argument("--only", default="", help="comma-separated target message ids to regenerate")
    ap.add_argument("--store-prompts", action="store_true", help="also store the full user prompt per line")
    args = ap.parse_args()

    scn_path = Path(args.scenario).resolve()
    try:
        data = json.loads(scn_path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise SystemExit(f"cannot read {scn_path}: {exc}")
    if not isinstance(data, dict) or not isinstance(data.get("meta"), dict) or not isinstance(data.get("messages"), list):
        raise SystemExit(f"{scn_path}: not a scenario JSON (meta / messages missing)")
    meta = data["meta"]
    sid = str(meta.get("scenarioId") or scn_path.stem)
    pack = pack_for_scenario(data)
    claim, truth = pack.script["claim_text"], pack.script["truth"]
    ctx = scenario_context(data)

    layer_path = Path(args.layer).resolve() if args.layer else SANDBOX_DIR / f"voice_{sid}.json"
    layer_rel = rel_to_root(layer_path)
    existing: dict = {}
    prev_meta: dict = {}
    if layer_path.exists() and not args.refresh:
        try:
            old = json.loads(layer_path.read_text(encoding="utf-8"))
            existing = old.get("texts", {}) or {}
            prev_meta = old.get("meta", {}) or {}
        except (json.JSONDecodeError, OSError):
            existing, prev_meta = {}, {}

    jobs = build_jobs(data, ctx, claim, truth, existing, args.model, args.temperature, pack)
    n_scen = len(data["messages"]) - len(jobs)

    if args.only:
        only = {x.strip() for x in args.only.split(",") if x.strip()}
        known = {m["message_id"] for m in data["messages"]}
        unknown = sorted(only - known)
        if unknown:
            raise SystemExit(f"--only: unknown message ids {unknown}")
        tset = {j["mid"] for j in jobs}
        for x in sorted(only - tset):
            print(f"note: {x} 是场景 / 干预原文（不走模型），已跳过")
        for j in jobs:
            if j["mid"] in only:
                j["cached"] = None

    n_cached = sum(1 for j in jobs if j["cached"] is not None)

    # ---- preview: prompts only, no key, no write ----
    preview_ids = [x.strip() for x in args.preview_ids.split(",") if x.strip()]
    if args.preview or preview_ids:
        print_header(data, jobs, layer_rel, args.model, args.temperature, n_scen, n_cached, pack)
        if not jobs:
            print("这个场景没有 LLM 目标（全是场景原文 / 干预）。")
            return
        if preview_ids:
            by_id = {j["mid"]: j for j in jobs}
            unknown = [x for x in preview_ids if x not in by_id]
            if unknown:
                print(f"--preview-ids: 跳过 {unknown}（未知 id 或场景原文 / 干预，不走模型）")
            picked = [by_id[x] for x in preview_ids if x in by_id]
        else:
            picked = pick_preview(jobs, max(1, args.preview))
        print_preview(picked, len(jobs), pack)
        print("后续：先用 --limit N 出样例；确认后去掉 --preview 批量（需要 COGMEM_LLM_API_KEY）。")
        return

    # ---- generate (smoke or batch) ----
    pending = [j for j in jobs if j["cached"] is None]
    smoke = bool(args.limit)
    if smoke:
        pending = pending[:args.limit]
    print(f"场景 {sid} · messages={len(data['messages'])} · llm targets={len(jobs)} · scenario kept={n_scen} · "
          f"cached={n_cached} · to generate={len(pending)}"
          + ("  [smoke: nothing will be written]" if smoke else ""), flush=True)

    results: dict[str, dict] = {}
    if pending:
        key = os.getenv("COGMEM_LLM_API_KEY", "").strip()
        if not key:
            raise SystemExit("COGMEM_LLM_API_KEY is required to generate lines")
        llm = OpenAICompatClient(base_url=args.base_url, api_key=key, model=args.model, timeout=60.0)
        llm._client_or_create()
        progress = [0]

        def run(job: dict):
            res = generate(job, llm, args.temperature, args.max_tokens, args.retries, pack)
            progress[0] += 1
            status = "ok" if not res["errs"] else "FAIL " + "；".join(res["errs"])
            err = f" err={res['error']}" if res.get("error") and not res["text"] else ""
            print(f"[{progress[0]:>3d}/{len(pending)}] {job['mid']:<16s} {job['label']:<7s} "
                  f"{res['attempts']}try {status}{err} 「{res['text']}」", flush=True)
            return job["mid"], res

        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            for mid, res in pool.map(run, pending):
                results[mid] = res

    if smoke:
        if not pending:
            print("没有待生成的行（全部命中缓存）。")
            return
        print("\n样例（模板 → 模型）：")
        for j in pending:
            res = results.get(j["mid"])
            if not res:
                continue
            bad = "FAIL " + "；".join(res["errs"]) if res["errs"] else "ok"
            print(f"  {j['mid']}  {j['label']}  R{j['round']}  {j['sender']}（{j['state']['group_id']} 组）"
                  f"  {res['attempts']}try {bad}  {res.get('latency_s', 0)}s")
            print(f"    模板「{j['template']}」")
            print(f"    模型「{res['text']}」")
        print("\nsmoke run: text layer 与场景 JSON 均未写入")
        return

    # ---- batch: summary, write layer, apply ----
    layer = assemble_layer(data, jobs, results, ctx, args, prev_meta, scn_path, pack)
    lm, texts = layer["meta"], layer["texts"]
    llm_ids = [j["mid"] for j in jobs]
    job_by_mid = {j["mid"]: j for j in jobs}
    failed = [mid for mid in llm_ids if mid in texts and texts[mid].get("lint") != "ok"]
    missing = [mid for mid in llm_ids if mid not in texts]
    ok_llm = len(llm_ids) - len(failed) - len(missing)
    by_label = lm["counts_by_label"]

    print()
    print(f"llm ok {ok_llm}/{len(llm_ids)} · failed lint {len(failed)} · missing {len(missing)} · scenario {n_scen}")
    for lab in sorted(by_label):
        vals = [texts[mid] for mid in llm_ids if job_by_mid[mid]["label"] == lab and mid in texts]
        lens = [v["chars"] for v in vals] or [0]
        print(f"  {lab:<7s} n={len(vals):<3d} chars avg {sum(lens) / len(lens):.1f} max {max(lens)}")
    dup: dict[str, list[str]] = {}
    for mid in llm_ids:
        if mid in texts and texts[mid].get("source") == "llm":
            dup.setdefault(texts[mid]["text"], []).append(mid)
    repeated = sorted(((len(v), k, v) for k, v in dup.items() if len(v) > 1), key=lambda x: -x[0])
    print(f"distinct llm lines {len(dup)} / {ok_llm} · repeated texts {len(repeated)}"
          + (f" (max ×{repeated[0][0]})" if repeated else ""))
    for n, k, v in repeated[:6]:
        print(f"  ×{n} 「{k}」 {','.join(v[:6])}")
    if failed:
        print("FAILED lint (rerun with --only to retry):")
        for mid in failed:
            print(f"  {mid} {texts[mid].get('label')} {texts[mid].get('lint')} 「{texts[mid]['text']}」")
    if missing:
        print(f"MISSING ({len(missing)}): {', '.join(missing[:12])}{' …' if len(missing) > 12 else ''}")
    print()
    for lab in sorted(by_label):
        picks = [mid for mid in llm_ids if job_by_mid[mid]["label"] == lab and mid in texts][:4]
        for mid in picks:
            e = texts[mid]
            print(f"  [{lab:<7s}] {mid:<15s} R{e['round']:<2d} {e['group']} {e['sender']:<5s} 「{e['text']}」")

    if layer_path.resolve() == FROZEN_LAYER:
        raise SystemExit("runs/social_eval/llm_voice_text.json 是 seed_b6 的冻结文本层，不能写；"
                         "默认会写到 runs/sandbox/voice_<scenarioId>.json（要复用冻结台词可先复制到那里作缓存）")
    _atomic_write_text(layer_path, json.dumps(layer, ensure_ascii=False, indent=1))
    print(f"\nwrote {layer_rel} · {len(texts)} texts · regenerated {len(results)}")

    if failed or missing:
        print(f"未应用到场景 JSON：{len(failed)} 行未通过 lint、{len(missing)} 行缺失（--only 重试后重跑）")
        raise SystemExit(2)

    snapshot = {k: json.dumps(data[k], ensure_ascii=False, separators=(",", ":")) for k in ("events", "shots", "rounds")}
    if args.out_scenario:
        out_path = Path(args.out_scenario).resolve()
        merged = copy.deepcopy(data)
        llm_n, scen_n = apply_layer(merged, layer, layer_rel)
        m2 = merged["meta"]
        new_id = args.scenario_id or f"{sid}_voice"
        m2["scenarioId"] = new_id
        m2["arm"] = new_id
        m2["shortName"] = args.short or ((meta.get("shortName") or sid) + "·台词")
        m2["title"] = args.title or ((meta.get("title") or sid) + "（LLM 台词）")
        m2["order"] = 99 if args.order is None else args.order
        errs = verify_applied(merged, layer, snapshot, pack)
        if errs:
            raise SystemExit("applied scenario failed self-check: " + "；".join(errs[:6]))
        _atomic_write_text(out_path, json.dumps(merged, ensure_ascii=False, separators=(",", ":")))
        print(f"wrote {rel_to_root(out_path)} · scenarioId {new_id} · 短名 {m2['shortName']} · "
              f"台词 模型 {llm_n} / 场景 {scen_n} · {m2['textNote']}")
        return

    want_apply = args.apply or args.apply_library or (not args.no_apply and is_under(scn_path, SANDBOX_DIR))
    if not want_apply:
        print("场景 JSON 未改动（只写了文本层）。runs/sandbox/ 下的场景默认会直接应用；"
              "库场景可加 --out-scenario runs/sandbox/scenario_<id>_voice.json，"
              "或加 --apply-library 原位改写库场景")
        return
    if not is_under(scn_path, SANDBOX_DIR) and not args.apply_library:
        raise SystemExit("--apply 只改写 runs/sandbox/ 下的场景 JSON（库场景 JSON 是冻结资产）；"
                         "库场景请用 --out-scenario runs/sandbox/scenario_<id>_voice.json 另存，"
                         "或用 --apply-library 显式原位改写")
    llm_n, scen_n = apply_layer(data, layer, layer_rel)
    errs = verify_applied(data, layer, snapshot, pack)
    if errs:
        raise SystemExit("applied scenario failed self-check: " + "；".join(errs[:6]))
    _atomic_write_text(scn_path, json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    print(f"applied {rel_to_root(scn_path)} · 台词 模型 {llm_n} / 场景 {scen_n} · {data['meta']['textNote']}")
    if is_under(scn_path, SANDBOX_DIR):
        print("在观测台按 F2 刷新沙盒页签（或重启程序）即可看到模型台词与新的来源行。")
    else:
        print("库场景已原位改写（events / shots / rounds 已自检未变）：重新构建或运行 unity_viewer/Build 时，"
              "把本文件同步到 Build/SmartwatchLogDriven_Data/StreamingAssets/scenarios/ 即可看到模型台词。")


if __name__ == "__main__":
    main()
