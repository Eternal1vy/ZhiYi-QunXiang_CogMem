"""比较英文解析层下的裸核 M1 与 M1+MR；并对照旧 M1 / B2。"""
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
    return {
        "n": n, "correct": k, "acc": round(p, 4),
        "ci": [round(c - h, 4), round(c + h, 4)],
        "tokens": round(sum(r["input_tokens"] for r in rows) / n),
        "gold_hit": sum(r[hit_key] == "yes" for r in rows),
    }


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
    return {"both": both, "only_a": only_a, "only_b": only_b, "neither": len(common) - both - only_a - only_b,
            "p": round(min(p, 1.0), 4)}


def per_type(rows):
    out = {}
    for r in rows:
        t = r["qtype"]
        out.setdefault(t, [0, 0])
        out[t][1] += 1
        out[t][0] += int(r["judge_result"] == "CORRECT")
    return {t: f"{c}/{n}" for t, (c, n) in sorted(out.items())}


def main():
    bare = load(HERE / "outputs" / "m1_en_60.jsonl")
    mr = load(HERE / "outputs" / "m1_mr_60.jsonl")
    old = load(HERE / "outputs" / "m1_60_timefix.jsonl")
    old = [r for r in old if r["condition"] == "M1_k10"]
    b2 = load(BASE / "code" / "b1b2" / "outputs" / "ksweep" / "k10.jsonl")

    out = {}
    for name, rows in (("m1_en_bare", bare), ("m1_en_mr", mr)):
        out[name] = stat(rows)
        out[name]["per_type"] = per_type(rows)
    out["old_m1_timefix"] = stat(old)
    out["b2_k10"] = {"n": len(b2), "correct": sum(r["judge"] == "CORRECT" for r in b2),
                     "acc": round(sum(r["judge"] == "CORRECT" for r in b2) / len(b2), 4),
                     "tokens": round(sum(r["input_tokens"] for r in b2) / len(b2)),
                     "gold_hit": sum(r["gold_hit"] == "yes" for r in b2)}
    out["paired"] = {
        "en_bare_vs_en_mr": mcnemar(bare, mr),
        "en_bare_vs_old": mcnemar(bare, old, key_b="judge_result"),
        "en_bare_vs_b2": mcnemar(bare, b2, key_b="judge"),
        "en_mr_vs_b2": mcnemar(mr, b2, key_b="judge"),
    }
    # retrieval differences between bare and MR
    bare_by = {r["qid"]: r for r in bare}
    mr_by = {r["qid"]: r for r in mr}
    diff_q = []
    for q in sorted(set(bare_by) & set(mr_by)):
        if bare_by[q]["retrieved_ids"] != mr_by[q]["retrieved_ids"]:
            diff_q.append(q)
    out["retrieval_diff_questions"] = len(diff_q)
    out["retrieval_diff_qids"] = diff_q
    print(json.dumps(out, ensure_ascii=False, indent=2))
    (HERE / "outputs" / "summary_en_compare.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
