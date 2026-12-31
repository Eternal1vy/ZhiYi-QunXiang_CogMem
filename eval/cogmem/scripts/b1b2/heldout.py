"""Held-out 门控校准：60 题 = 30 校准 + 30 验证。

流程：
  1. 6 类 × 10 题 = 60，类内交替分到 calib / test（各 5/类）
  2. 本地 BGE 算候选池与分数
  3. 在 calib 上扫 τ（用 QA 准确率挑）
  4. 在 test 上只验证挑出来的 τ 和无门基线

用法：
  python heldout.py --data data/longmemeval_s_cleaned.json --grid 0.45,0.50,0.55,0.60,0.65
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

import build_input as bi
import data as D
import judge as J
import run as R
from embed import cosine, get_embedder
from model import get_model
from retrieve import chunk_sessions


def prep(item, emb):
    chunks = chunk_sessions(item["sessions"])
    vecs = emb.encode_batch([c["text"] for c in chunks])
    qv = emb.encode_query(item["question"]) if hasattr(emb, "encode_query") else emb.encode(item["question"])
    scores = [cosine(qv, v) for v in vecs]
    order = sorted(range(len(chunks)), key=lambda i: -scores[i])
    gold = set(item["gold_evidence_ids"])
    return {
        "item": item,
        "chunks": chunks,
        "scores": scores,
        "order": order,
        "gold": gold,
    }


def run_tau(pack, tau, kmax, model, cache):
    item = pack["item"]
    picked = [i for i in pack["order"] if pack["scores"][i] >= tau][:kmax]
    if not picked:
        return None  # 空输入，跳过（记为拒答）

    hits = [{
        "cid": pack["chunks"][i]["cid"],
        "sid": pack["chunks"][i]["sid"],
        "date": pack["chunks"][i]["date"],
        "text": pack["chunks"][i]["text"],
        "rank": n + 1,
        "score": pack["scores"][i],
    } for n, i in enumerate(picked)]

    built = bi.build_b2(item, hits)
    out = model.answer(built["prompt"])
    v = J.llm_judge(item["question"], item["answer"], out["reply"], model)
    return {
        "qid": item["qid"], "qtype": item["qtype"], "tau": tau, "k": len(hits),
        "answer": out["reply"], "judge": "CORRECT" if v["correct"] else "WRONG",
        "gold_hit": bi.gold_hit(item, [h["cid"] for h in hits]),
        "input_tokens": out["input_tokens"],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--grid", default="0.45,0.50,0.55,0.60,0.65")
    ap.add_argument("--per-type", type=int, default=10)
    ap.add_argument("--kmax", type=int, default=10)
    ap.add_argument("--outdir", default="outputs/heldout")
    args = ap.parse_args()

    grid = [float(x) for x in args.grid.split(",")]
    outdir = Path(args.outdir); outdir.mkdir(parents=True, exist_ok=True)

    items = R.stratified(D.iter_items(args.data), per_type=args.per_type)
    by_type = defaultdict(list)
    for it in items:
        by_type[it["qtype"]].append(it)
    calib, test = [], []
    for t, lst in by_type.items():
        for i, it in enumerate(sorted(lst, key=lambda x: x["qid"])):
            (calib if i % 2 == 0 else test).append(it)
    print(f"总计 {len(items)} 题：校准 {len(calib)} / 验证 {len(test)}", flush=True)

    emb = get_embedder("local")
    model = get_model("auto")
    print("准备候选池与向量…", flush=True)
    packs = {it["qid"]: prep(it, emb) for it in items}
    print("准备完成", flush=True)

    # ---- 校准 ----
    calib_rows = {}
    for tau in grid:
        rows = []
        for it in calib:
            r = run_tau(packs[it["qid"]], tau, args.kmax, model, None)
            if r is None:
                r = {"qid": it["qid"], "qtype": it["qtype"], "tau": tau, "k": 0,
                     "answer": "", "judge": "WRONG", "gold_hit": "no", "input_tokens": 0}
            rows.append(r)
        acc = sum(r["judge"] == "CORRECT" for r in rows) / len(rows)
        calib_rows[tau] = rows
        print(f"  [calib] τ={tau:.2f} acc={acc:.1%} k={sum(r['k'] for r in rows)/len(rows):.1f}", flush=True)
        (outdir / f"calib_tau{tau:.2f}.jsonl").write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")

    # 选 τ：准确率最高，平手取更省（k 小）
    def key(tau):
        rows = calib_rows[tau]
        acc = sum(r["judge"] == "CORRECT" for r in rows) / len(rows)
        k = sum(r["k"] for r in rows) / len(rows)
        return (acc, -k)

    best_tau = max(grid, key=key)
    print(f"\n选中 τ* = {best_tau:.2f}（校准集最优，平手取更省）", flush=True)

    # ---- 验证 ----
    for tau in (0.0, best_tau):
        rows = []
        for it in test:
            r = run_tau(packs[it["qid"]], tau, args.kmax, model, None)
            if r is None:
                r = {"qid": it["qid"], "qtype": it["qtype"], "tau": tau, "k": 0,
                     "answer": "", "judge": "WRONG", "gold_hit": "no", "input_tokens": 0}
            rows.append(r)
        acc = sum(r["judge"] == "CORRECT" for r in rows) / len(rows)
        tok = sum(r["input_tokens"] for r in rows) / len(rows)
        print(f"  [test] τ={tau:.2f} acc={acc:.1%} k={sum(r['k'] for r in rows)/len(rows):.1f} "
              f"tokens={tok:.0f}", flush=True)
        (outdir / f"test_tau{tau:.2f}.jsonl").write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")


if __name__ == "__main__":
    main()
