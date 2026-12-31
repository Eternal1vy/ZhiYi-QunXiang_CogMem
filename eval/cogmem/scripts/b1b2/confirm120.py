"""120 题确认实验：k=5/10/15 与 τ=0.65，验证 60 题上的结论。

用法：python confirm120.py --data data/longmemeval_s_cleaned.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import build_input as bi
import data as D
import judge as J
import run as R
from embed import cosine, get_embedder
from model import get_model
from retrieve import chunk_sessions

CONFIGS = [
    ("k5", {"kind": "k", "k": 5}),
    ("k10", {"kind": "k", "k": 10}),
    ("k15", {"kind": "k", "k": 15}),
    ("tau065", {"kind": "tau", "tau": 0.65, "kmax": 10}),
]


def prep(item, emb):
    chunks = chunk_sessions(item["sessions"])
    if not chunks:
        return None
    vecs = emb.encode_batch([c["text"] for c in chunks])
    qv = emb.encode_query(item["question"]) if hasattr(emb, "encode_query") else emb.encode(item["question"])
    scores = [cosine(qv, v) for v in vecs]
    order = sorted(range(len(chunks)), key=lambda i: -scores[i])
    return {"item": item, "chunks": chunks, "scores": scores, "order": order}


def pick(pack, cfg):
    if cfg["kind"] == "k":
        return pack["order"][: cfg["k"]]
    return [i for i in pack["order"] if pack["scores"][i] >= cfg["tau"]][: cfg["kmax"]]


def run_one(pack, cfg, model):
    item = pack["item"]
    picked = pick(pack, cfg)
    if not picked:
        return {"qid": item["qid"], "qtype": item["qtype"], "k": 0, "judge": "WRONG",
                "gold_hit": "no", "input_tokens": 0}
    hits = [{
        "cid": pack["chunks"][i]["cid"], "sid": pack["chunks"][i]["sid"],
        "date": pack["chunks"][i]["date"], "text": pack["chunks"][i]["text"],
        "rank": n + 1, "score": pack["scores"][i],
    } for n, i in enumerate(picked)]
    built = bi.build_b2(item, hits)
    out = model.answer(built["prompt"])
    v = J.llm_judge(item["question"], item["answer"], out["reply"], model)
    return {
        "qid": item["qid"], "qtype": item["qtype"], "k": len(hits),
        "judge": "CORRECT" if v["correct"] else "WRONG",
        "gold_hit": bi.gold_hit(item, [h["cid"] for h in hits]),
        "input_tokens": out["input_tokens"],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--per-type", type=int, default=20)
    ap.add_argument("--outdir", default="outputs/confirm120")
    args = ap.parse_args()

    outdir = Path(args.outdir); outdir.mkdir(parents=True, exist_ok=True)
    items = R.stratified(D.iter_items(args.data), per_type=args.per_type)
    print(f"题数 {len(items)}", flush=True)

    emb = get_embedder("local")
    model = get_model("auto")
    print("准备向量（约 16k chunk）…", flush=True)
    packs = []
    for i, it in enumerate(items, 1):
        p = prep(it, emb)
        if p:
            packs.append(p)
        if i % 10 == 0:
            print(f"  {i}/{len(items)}", flush=True)
    print(f"准备完成：{len(packs)} 题", flush=True)

    for name, cfg in CONFIGS:
        rows = [run_one(p, cfg, model) for p in packs]
        acc = sum(r["judge"] == "CORRECT" for r in rows) / len(rows)
        tok = sum(r["input_tokens"] for r in rows) / len(rows)
        kk = sum(r["k"] for r in rows) / len(rows)
        print(f"  {name:<7} acc={acc:.1%} ({sum(r['judge']=='CORRECT' for r in rows)}/{len(rows)}) "
              f"k={kk:.1f} tokens={tok:.0f}", flush=True)
        (outdir / f"{name}.jsonl").write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")


if __name__ == "__main__":
    main()
