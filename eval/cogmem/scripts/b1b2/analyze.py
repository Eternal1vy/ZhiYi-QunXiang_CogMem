"""汇总 Q1 结果：总准确率、分题型、以及「证据命中 → 答对」的转化率。"""
from __future__ import annotations

import json
import statistics
from collections import defaultdict
from pathlib import Path


def load(p: str) -> list[dict]:
    f = Path(p)
    return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]


def summarize(path: str, label: str) -> dict:
    rows = load(path)
    n = len(rows)
    correct = sum(r["judge_result"] == "CORRECT" for r in rows)
    hit = [r for r in rows if r["gold_evidence_hit"] == "yes"]
    hit_correct = sum(r["judge_result"] == "CORRECT" for r in hit)
    tok = statistics.mean(r["input_tokens"] for r in rows)
    trunc = sum(r["truncated"] for r in rows)

    by_type = defaultdict(lambda: [0, 0])
    for r in rows:
        by_type[r["qtype"]][1] += 1
        if r["judge_result"] == "CORRECT":
            by_type[r["qtype"]][0] += 1

    return {
        "label": label, "n": n, "acc": correct / n if n else 0,
        "evidence_hit": len(hit) / n if n else 0,
        "conversion": (hit_correct / len(hit)) if hit else 0,
        "tokens": tok, "truncated": trunc, "by_type": dict(by_type),
    }


def main():
    runs = [
        ("outputs/qa_b2_k10.jsonl", "B2 (k=10)"),
        ("outputs/qa_b1_60k.jsonl", "B1 (60k 截断)"),
    ]
    stats = []
    for path, label in runs:
        if Path(path).exists():
            stats.append(summarize(path, label))

    if not stats:
        print("还没有结果文件")
        return

    print(f"{'条件':<14}{'n':<4}{'Q1 准确率':<12}{'证据命中':<12}{'命中→答对':<12}{'均tokens'}")
    for s in stats:
        print(f"{s['label']:<14}{s['n']:<4}{s['acc']:<12.1%}{s['evidence_hit']:<12.1%}"
              f"{s['conversion']:<12.1%}{s['tokens']:<10.0f}")

    print("\n分题型：")
    for s in stats:
        print(f"  {s['label']}")
        for t, (c, tot) in sorted(s["by_type"].items()):
            print(f"    {t:<28} {c}/{tot}  {c/tot:.0%}")


if __name__ == "__main__":
    main()
