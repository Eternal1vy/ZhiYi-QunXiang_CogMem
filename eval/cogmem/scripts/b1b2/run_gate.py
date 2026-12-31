"""门控的 QA 判决：同一批题，不同 τ 下跑真模型，看答对率。

用法：
  python run_gate.py --data ... --telem outputs/telem_bge.jsonl --taus 0 0.55 0.60 0.65 0.70

输出：outputs/gate_tau<τ>.jsonl，每行一题。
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
from model import get_model
from retrieve import chunk_sessions


def load_telem(path: str) -> dict[str, list[dict]]:
    by_q = defaultdict(list)
    for line in open(path, encoding="utf-8"):
        if line.strip():
            r = json.loads(line)
            by_q[r["qid"]].append(r)
    return by_q


def chunks_of(item: dict) -> dict[str, dict]:
    return {c["cid"]: c for c in chunk_sessions(item["sessions"])}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--telem", default="outputs/telem_bge.jsonl")
    ap.add_argument("--taus", nargs="+", type=float, default=[0.0, 0.55, 0.60, 0.65, 0.70])
    ap.add_argument("--kmax", type=int, default=10)
    ap.add_argument("--outdir", default="outputs")
    args = ap.parse_args()

    items = R.stratified(D.iter_items(args.data))
    telem = load_telem(args.telem)
    model = get_model("auto")
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    for tau in args.taus:
        rows_out = []
        for item in items:
            cmap = chunks_of(item)
            cand = [r for r in telem[item["qid"]] if r["gate_score"] >= tau]
            cand.sort(key=lambda r: -r["gate_score"])
            sel = cand[: args.kmax]

            hits = [{
                "cid": r["memory_id"],
                "sid": r["source_session_id"],
                "date": cmap[r["memory_id"]]["date"],
                "text": cmap[r["memory_id"]]["text"],
                "rank": i + 1,
                "score": r["gate_score"],
            } for i, r in enumerate(sel)]

            built = bi.build_b2(item, hits)
            out = model.answer(built["prompt"])
            v = J.llm_judge(item["question"], item["answer"], out["reply"], model)

            rows_out.append({
                "qid": item["qid"],
                "qtype": item["qtype"],
                "tau": tau,
                "k": len(hits),
                "answer": out["reply"],
                "judge": "CORRECT" if v["correct"] else "WRONG",
                "gold_hit": bi.gold_hit(item, [h["cid"] for h in hits]),
                "input_tokens": out["input_tokens"],
            })
            print(f"  τ={tau:.2f} {item['qid'][:12]:14} k={len(hits):2d} {rows_out[-1]['judge']}", flush=True)

        path = outdir / f"gate_tau{tau:.2f}.jsonl"
        path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows_out), encoding="utf-8")
        acc = sum(r["judge"] == "CORRECT" for r in rows_out) / len(rows_out)
        print(f"τ={tau:.2f}: {acc:.1%} ({sum(r['judge']=='CORRECT' for r in rows_out)}/{len(rows_out)}) "
              f"平均 k={sum(r['k'] for r in rows_out)/len(rows_out):.1f} -> {path}", flush=True)


if __name__ == "__main__":
    main()
