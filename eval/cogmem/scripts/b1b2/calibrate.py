"""门控阈值扫描：给定遥测长表，扫 τ，出 gold recall / false recall / 平均 k / utility。

用法：
  python calibrate.py --telem outputs/telem.jsonl --score gate_score --kmax 10
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict


def load(path: str):
    by_q = defaultdict(list)
    for line in open(path, encoding="utf-8"):
        if not line.strip():
            continue
        r = json.loads(line)
        by_q[r["qid"]].append(r)
    return by_q


def sweep(by_q, score_key: str, k_max: int, lam: float = 1.0):
    results = []
    taus = [round(0.02 * i, 2) for i in range(0, 51)]  # 0.00 ~ 1.00
    for tau in taus:
        gold_hit_q = 0
        false_q = 0
        ks = []
        for qid, rows in by_q.items():
            passed = [r for r in rows if r[score_key] >= tau]
            passed.sort(key=lambda r: -r[score_key])
            sel = passed[:k_max]
            ks.append(len(sel))
            has_gold = any(r["is_gold"] for r in sel)
            has_false = any(not r["is_gold"] for r in sel)
            gold_hit_q += has_gold
            false_q += has_false
        n = len(by_q)
        results.append({
            "tau": tau,
            "gold_recall": gold_hit_q / n,
            "false_recall": false_q / n,
            "avg_k": sum(ks) / n,
            "utility": gold_hit_q / n - lam * (false_q / n),
        })
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--telem", default="outputs/telem.jsonl")
    ap.add_argument("--score", default="gate_score", choices=["gate_score", "cos_query_memory", "bm25_score"])
    ap.add_argument("--kmax", type=int, default=10)
    ap.add_argument("--lam", type=float, default=1.0)
    args = ap.parse_args()

    by_q = load(args.telem)
    res = sweep(by_q, args.score, args.kmax, args.lam)

    print(f"题数 {len(by_q)}｜分数 {args.score}｜k_max {args.kmax}｜λ {args.lam}\n")
    print(f"{'τ':<6}{'gold recall':<13}{'false recall':<14}{'avg k':<8}{'utility'}")
    for r in res:
        if abs(r["tau"] * 100) % 10 == 0:  # 每 0.1 打一行
            print(f"{r['tau']:<6.2f}{r['gold_recall']:<13.1%}{r['false_recall']:<14.1%}"
                  f"{r['avg_k']:<8.1f}{r['utility']:+.3f}")

    best = max(res, key=lambda r: r["utility"])
    print(f"\n最优 utility：τ={best['tau']:.2f}  gold={best['gold_recall']:.1%}  "
          f"false={best['false_recall']:.1%}  k={best['avg_k']:.1f}  u={best['utility']:+.3f}")


if __name__ == "__main__":
    main()
