"""k 扫描：不设门，只改 top-k，看准确率-成本曲线。

用同一批 60 题（6 类 × 10），保证与 held-out 可比。

用法：python ksweep.py --data data/longmemeval_s_cleaned.json --ks 3,5,8,10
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


def prep(item, emb):
    chunks = chunk_sessions(item["sessions"])
    vecs = emb.encode_batch([c["text"] for c in chunks])
    qv = emb.encode_query(item["question"]) if hasattr(emb, "encode_query") else emb.encode(item["question"])
    scores = [cosine(qv, v) for v in vecs]
    order = sorted(range(len(chunks)), key=lambda i: -scores[i])
    return {"item": item, "chunks": chunks, "scores": scores, "order": order}


def run_k(pack, k, model):
    item = pack["item"]
    picked = pack["order"][:k]
    if not picked:
        return {"qid": item["qid"], "qtype": item["qtype"], "k": 0, "judge": "WRONG",
                "gold_hit": "no", "input_tokens": 0, "answer": ""}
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
        "qid": item["qid"], "qtype": item["qtype"], "k": k,
        "judge": "CORRECT" if v["correct"] else "WRONG",
        "gold_hit": bi.gold_hit(item, [h["cid"] for h in hits]),
        "input_tokens": out["input_tokens"], "answer": out["reply"],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--ks", default="3,5,8,10")
    ap.add_argument("--per-type", type=int, default=10)
    ap.add_argument("--outdir", default="outputs/ksweep")
    args = ap.parse_args()

    ks = [int(x) for x in args.ks.split(",")]
    outdir = Path(args.outdir); outdir.mkdir(parents=True, exist_ok=True)

    items = R.stratified(D.iter_items(args.data), per_type=args.per_type)
    print(f"题数 {len(items)}｜k ∈ {ks}", flush=True)

    emb = get_embedder("local")
    model = get_model("auto")
    print("准备向量…", flush=True)
    packs = [prep(it, emb) for it in items]
    print("准备完成", flush=True)

    for k in ks:
        rows = [run_k(p, k, model) for p in packs]
        acc = sum(r["judge"] == "CORRECT" for r in rows) / len(rows)
        tok = sum(r["input_tokens"] for r in rows) / len(rows)
        print(f"  k={k:<3} acc={acc:.1%} ({sum(r['judge']=='CORRECT' for r in rows)}/{len(rows)}) "
              f"tokens={tok:.0f}", flush=True)
        (outdir / f"k{k}.jsonl").write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")


if __name__ == "__main__":
    main()
