"""CloneMem 100k-English 小样本试点：B2 Qwen vs M1 Qwen（可加 M1 no_conf）。

CloneMem: 非对话数字痕迹（日记/邮件/社媒）→ 选择题；这里只跑 100k 的 3 个英文 persona。
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(r"C:\Users\chenz\Desktop\dsh-work")
M1 = ROOT / "nlp-cogmem" / "code" / "m1_eval"
for p in (M1, ROOT / "nlp-cogmem" / "kernel" / "cogmem-kernel-0.1.0-alpha", ROOT / ".pylibs"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np  # noqa: E402
import run_m1 as M  # noqa: E402
from cogmem.clock import ManualClock  # noqa: E402
from cogmem.core import CoreConfig  # noqa: E402
from cogmem.kernel import Kernel  # noqa: E402
from cogmem.llm import MockLLM  # noqa: E402
from cogmem.memory.store import SQLiteStore  # noqa: E402
from cogmem.personas import make_profile  # noqa: E402

DATA = ROOT / "nlp-cogmem" / "external" / "CloneMemBench-main" / "data" / "releases" / "100k"
OUT = HERE / "outputs"


def parse_iso(s: str) -> datetime:
    d = datetime.fromisoformat(s)
    return d.replace(tzinfo=timezone.utc) if d.tzinfo is None else d


def build_prompt(q: dict, traces: list[dict]) -> str:
    ctx = "\n\n".join(
        f"[{t['event_date']} | {t.get('medium', '')}]\n{t['content']}" for t in traces
    )
    choices = "\n".join(f"{c['id']}. {c['text']}" for c in q["choices"])
    return (
        "You are answering a question about the person based on their personal digital traces.\n"
        f"Question time: {q['question_time']}\n\n"
        "Relevant traces:\n"
        f"{ctx}\n\n"
        f"Question: {q['question']}\n\n"
        f"Choices:\n{choices}\n\n"
        "Choose the single best option based on the traces. "
        "If the traces do not contain enough information, choose the option that says it cannot be determined. "
        "Reply with exactly one uppercase letter (A-E)."
    )


def parse_choice(text: str) -> str | None:
    m = re.search(r"(?<![A-Za-z])([A-E])(?![A-Za-z])", text.upper())
    return m.group(1) if m else None


def retry(fn, attempts=4, wait=2.0):
    last = None
    for i in range(attempts):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001
            last = e
            print(f"  retry {i+1}/{attempts}: {type(e).__name__}: {e}", flush=True)
            time.sleep(wait * (i + 1))
    raise last


def trace_set(traces):
    return {t["id"]: t for t in traces}


def embedder_prepare(emb, traces):
    emb.precompute([t["content"] for t in traces])


def recall_b2(emb, q, traces_so_far, top_k=10):
    qv = emb.embed(q["question"])
    scored = []
    for t in traces_so_far:
        v = emb.cache[t["content"]]
        scored.append((float(np.dot(qv, v)), t))
    scored.sort(key=lambda x: -x[0])
    return [t for _, t in scored[:top_k]]


def make_kernel(emb, person: str, noconf: bool):
    p = make_profile("balanced")
    k = Kernel(
        p.personality,
        core_config=CoreConfig(),
        store=SQLiteStore(":memory:"),
        embedder=emb,
        llm=MockLLM(),
        clock=ManualClock(datetime(2020, 1, 1, tzinfo=timezone.utc)),
        agent_id=f"clonemem-{person}",
        seed=0,
    )
    if noconf:
        k.retrieval_cfg = k.retrieval_cfg.model_copy(update={"lambda_confirmation": 0.0})
    return k


def run_condition_person(emb, answer_model, person: str, qa, traces, condition: str):
    if condition in ("b2", "m1", "m1_noconf"):
        pass
    else:
        raise ValueError(condition)
    questions = sorted(qa["qa_items"], key=lambda q: parse_iso(q["question_time"]))
    fname = f"clonemem_100k_{condition}_en.jsonl"
    out_path = OUT / fname

    if condition == "b2":
        available = []
        t_idx = 0
        rows = []
        per_path = OUT / f"clonemem_100k_{condition}_{person.replace(' ', '_')}_en.jsonl"
        with per_path.open("w", encoding="utf-8") as pf:
            for q in questions:
                qt = parse_iso(q["question_time"])
                while t_idx < len(traces) and parse_iso(traces[t_idx]["event_date"]) <= qt:
                    available.append(traces[t_idx])
                    t_idx += 1
                picked = recall_b2(emb, q, available)
                row = answer_one(q, picked, condition, person, answer_model)
                rows.append(row)
                pf.write(json.dumps(row, ensure_ascii=False) + "\n")
                pf.flush()
                print(f"[B2] {person} {len(rows)}/{len(questions)}", flush=True)
        return rows

    k = make_kernel(emb, person, condition == "m1_noconf")
    mem_to_trace = {}
    t_idx = 0
    rows = []
    per_path = OUT / f"clonemem_100k_{condition}_{person.replace(' ', '_')}_en.jsonl"
    with per_path.open("w", encoding="utf-8") as pf:
        for q in questions:
            qt = parse_iso(q["question_time"])
            while t_idx < len(traces) and parse_iso(traces[t_idx]["event_date"]) <= qt:
                t = traces[t_idx]
                reply = k.step(t["content"], now=parse_iso(t["event_date"]), scene="")
                mem_to_trace[reply.meta["memory_id"]] = t
                t_idx += 1
            res = k.recall(q["question"], now=qt, scene="")
            picked = [mem_to_trace[s.memory.id] for s in res.selected if s.memory.id in mem_to_trace]
            row = answer_one(q, picked, condition, person, answer_model)
            rows.append(row)
            pf.write(json.dumps(row, ensure_ascii=False) + "\n")
            pf.flush()
            print(f"[{condition}] {person} {len(rows)}/{len(questions)}", flush=True)
    k.store.close()
    return rows


def answer_one(q, picked, condition, person, answer_model):
    prompt = build_prompt(q, picked)
    out = retry(lambda: answer_model.answer(prompt))
    pred = parse_choice(out["reply"])
    gold = set(q.get("digital_trace_ids") or [])
    for ev in q.get("evidence", []) or []:
        gold.update(ev.get("digital_trace_ids") or [])
    ids = {t["id"] for t in picked}
    return {
        "person": person,
        "condition": condition,
        "qid": q["id"],
        "qtype": q["question_type"],
        "dimension": q["dimension"],
        "question": q["question"],
        "correct_choice": q.get("correct_choice_id"),
        "pred_choice": pred,
        "correct": pred == q.get("correct_choice_id"),
        "gold_hit_at10": bool(gold & ids),
        "input_tokens": out["input_tokens"],
        "selected_ids": sorted(ids),
        "reply": out["reply"],
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    conditions = [c.strip() for c in os.environ.get("CLONEMEM_CONDITIONS", "b2,m1").split(",") if c.strip()]
    limit = int(os.environ.get("CLONEMEM_LIMIT", "0") or 0)
    print("conditions", conditions, "limit", limit, flush=True)
    emb = M.make_embedder("qwen")
    answer_model = M.get_model("auto")
    all_rows = []
    for path in sorted(DATA.glob("*_en.json")):
        d = json.loads(path.read_text(encoding="utf-8"))
        person = d.get("person_name") or path.stem
        traces = sorted(d["context"], key=lambda t: parse_iso(t["event_date"]))
        qa = {"qa_items": d["qa_items"]}
        if limit:
            qa = {"qa_items": sorted(qa["qa_items"], key=lambda q: parse_iso(q["question_time"]))[:limit]}
        embedder_prepare(emb, traces)
        print("person", person, "traces", len(traces), "qa", len(qa["qa_items"]), flush=True)
        for condition in conditions:
            t0 = time.time()
            rows = run_condition_person(emb, answer_model, person, qa, traces, condition)
            all_rows.extend(rows)
            print("done", person, condition, len(rows), "in", round(time.time()-t0, 1), "s", flush=True)
    out_path = OUT / f"clonemem_100k_{'_'.join(conditions)}_en.jsonl"
    out_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in all_rows), encoding="utf-8")
    print("wrote", out_path, "rows", len(all_rows), flush=True)


if __name__ == "__main__":
    main()
