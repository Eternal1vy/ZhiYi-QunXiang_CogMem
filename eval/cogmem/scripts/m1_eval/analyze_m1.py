"""汇总 M1 与 B1/B2 在同一批 60 题上的结果。"""
from __future__ import annotations

import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs"
B1B2 = Path(r"C:\Users\chenz\Desktop\dsh-work\nlp-cogmem\code\b1b2") / "outputs"


def load(path: Path):
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def stat(rows, correct_key, token_key="input_tokens", hit_key="gold_evidence_hit"):
    n = len(rows)
    k = sum(r[correct_key] in ("CORRECT", True, "yes") for r in rows)
    p = k / n if n else 0
    z = 1.96
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    tok = sum(r[token_key] for r in rows) / n if n else 0
    hit = sum(r[hit_key] in ("yes", True) for r in rows) if hit_key in rows[0] else None
    return {"n": n, "correct": k, "acc": round(p, 4), "ci": [round(c - h, 4), round(c + h, 4)],
            "tokens": round(tok), "gold_hit": hit}


def mcnemar(a_rows, b_rows, a_key, b_key):
    a = {r["qid"]: r[a_key] in ("CORRECT", True) for r in a_rows}
    b = {r["qid"]: r[b_key] in ("CORRECT", True) for r in b_rows}
    common = sorted(set(a) & set(b))
    both = sum(a[q] and b[q] for q in common)
    only_a = sum(a[q] and not b[q] for q in common)
    only_b = sum(not a[q] and b[q] for q in common)
    neither = sum(not a[q] and not b[q] for q in common)
    n_disc = only_a + only_b
    k = min(only_a, only_b)
    p = (sum(math.comb(n_disc, i) for i in range(k + 1)) / (2 ** n_disc) * 2) if n_disc else 1.0
    return {"both": both, "only_a": only_a, "only_b": only_b, "neither": neither,
            "p": round(min(p, 1.0), 4)}


def per_type(rows, key):
    out = {}
    for r in rows:
        t = r["qtype"]
        out.setdefault(t, [0, 0])
        out[t][1] += 1
        out[t][0] += int(r[key] in ("CORRECT", True))
    return {t: f"{c}/{n}" for t, (c, n) in sorted(out.items())}


def main():
    m1_path = OUT / "m1_60_timefix.jsonl"
    if not m1_path.exists():
        m1_path = OUT / "m1_60.jsonl"
    m1 = load(m1_path)
    conds = {}
    for name in ("M1_k6", "M1_k10", "M1_k15"):
        conds[name] = [r for r in m1 if r["condition"] == name]
    b2k10 = load(B1B2 / "ksweep" / "k10.jsonl")
    b2k15 = load(B1B2 / "ksweep2" / "k15.jsonl")
    conds["B2_k10"] = b2k10
    conds["B2_k15"] = b2k15
    if (OUT / "b1_full_60.jsonl").exists():
        conds["B1_full"] = load(OUT / "b1_full_60.jsonl")

    summary = {"conditions": {}, "paired": {}, "per_type": {}}
    for name, rows in conds.items():
        ck = "judge_result" if "judge_result" in rows[0] else "judge"
        hk = "gold_evidence_hit" if "gold_evidence_hit" in rows[0] else "gold_hit"
        summary["conditions"][name] = stat(rows, ck, hit_key=hk)
        summary["per_type"][name] = per_type(rows, ck)

    # paired comparisons with matched B2
    for m1_name, b2_name in (("M1_k10", "B2_k10"), ("M1_k15", "B2_k15")):
        summary["paired"][f"{m1_name}_vs_{b2_name}"] = mcnemar(
            conds[m1_name], conds[b2_name], "judge_result", "judge")
    if "B1_full" in conds:
        summary["paired"]["M1_k10_vs_B1_full"] = mcnemar(
            conds["M1_k10"], conds["B1_full"], "judge_result", "judge_result")

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    (OUT / "summary_m1_60.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
