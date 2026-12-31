"""Qwen text-embedding-v4 复测：B2 / M1 裸核 / M1+MR，对照 BGE 结果。"""
from __future__ import annotations

import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = Path(r"C:\Users\chenz\Desktop\dsh-work\nlp-cogmem")


def load(path: Path):
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def stat(rows, judge_key="judge_result", hit_key="gold_evidence_hit"):
    n = len(rows)
    k = sum(r[judge_key] == "CORRECT" for r in rows)
    p = k / n if n else 0
    z = 1.96
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return {"n": n, "correct": k, "acc": round(p, 4),
            "ci": [round(c - h, 4), round(c + h, 4)],
            "tokens": round(sum(r["input_tokens"] for r in rows) / n),
            "gold_hit": sum(r[hit_key] == "yes" for r in rows)}


def mcnemar(a, b, key_a="judge_result", key_b="judge_result"):
    A = {r["qid"]: r[key_a] == "CORRECT" for r in a}
    B = {r["qid"]: r[key_b] == "CORRECT" for r in b}
    common = sorted(set(A) & set(B))
    both = sum(A[q] and B[q] for q in common)
    only_a = sum(A[q] and not B[q] for q in common)
    only_b = sum(not A[q] and B[q] for q in common)
    nd = only_a + only_b
    k = min(only_a, only_b)
    p = (sum(math.comb(nd, i) for i in range(k + 1)) / (2 ** nd) * 2) if nd else 1.0
    return {"both": both, "only_a": only_a, "only_b": only_b,
            "neither": len(common) - both - only_a - only_b, "p": round(min(p, 1.0), 4)}


def per_type(rows):
    out = {}
    for r in rows:
        out.setdefault(r["qtype"], [0, 0])[1] += 1
        out[r["qtype"]][0] += int(r["judge_result"] == "CORRECT")
    return {t: f"{c}/{n}" for t, (c, n) in sorted(out.items())}


def main():
    qwen_bare = load(HERE / "outputs" / "m1_en_60_qwen.jsonl")
    qwen_mr = load(HERE / "outputs" / "m1_mr_60_qwen.jsonl")
    qwen_b2 = load(HERE / "outputs" / "b2_qwen_k10.jsonl")
    bge_m1 = load(HERE / "outputs" / "m1_en_60.jsonl")
    bge_b2 = load(BASE / "code" / "b1b2" / "outputs" / "ksweep" / "k10.jsonl")

    out = {}
    for name, rows in (("qwen_m1_bare", qwen_bare), ("qwen_m1_mr", qwen_mr),
                       ("bge_m1_bare", bge_m1)):
        out[name] = stat(rows)
        out[name]["per_type"] = per_type(rows)
    out["qwen_b2_k10"] = stat(qwen_b2, judge_key="judge", hit_key="gold_hit")
    out["bge_b2_k10"] = {"n": len(bge_b2),
                         "correct": sum(r["judge"] == "CORRECT" for r in bge_b2),
                         "acc": round(sum(r["judge"] == "CORRECT" for r in bge_b2) / len(bge_b2), 4),
                         "tokens": round(sum(r["input_tokens"] for r in bge_b2) / len(bge_b2)),
                         "gold_hit": sum(r["gold_hit"] == "yes" for r in bge_b2)}
    out["paired"] = {
        "qwen_m1_bare_vs_mr": mcnemar(qwen_bare, qwen_mr),
        "qwen_bare_vs_bge_bare": mcnemar(qwen_bare, bge_m1),
        "qwen_bare_vs_qwen_b2": mcnemar(qwen_bare, qwen_b2, key_b="judge"),
        "qwen_bare_vs_bge_b2": mcnemar(qwen_bare, bge_b2, key_b="judge"),
        "qwen_b2_vs_bge_b2": mcnemar(qwen_b2, bge_b2, key_a="judge", key_b="judge"),
    }
    # retrieval differences
    qb = {r["qid"]: r for r in qwen_bare}
    bb = {r["qid"]: r for r in bge_m1}
    out["retrieval_diff_qwen_vs_bge"] = sum(
        set(qb[q]["retrieved_ids"]) != set(bb[q]["retrieved_ids"]) for q in qb
    )
    qmr = {r["qid"]: r for r in qwen_mr}
    out["retrieval_diff_qwen_bare_vs_mr"] = sum(
        set(qb[q]["retrieved_ids"]) != set(qmr[q]["retrieved_ids"]) for q in qb
    )
    out["judge_diff_qwen_bare_vs_mr"] = sum(
        qb[q]["judge_result"] != qmr[q]["judge_result"] for q in qb
    )
    print(json.dumps(out, ensure_ascii=False, indent=2))
    (HERE / "outputs" / "summary_qwen_compare.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
