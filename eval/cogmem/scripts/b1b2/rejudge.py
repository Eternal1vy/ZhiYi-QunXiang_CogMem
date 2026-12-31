"""用收紧后的 judge 规则重判 preference 类，并输出修正后的准确率。"""
from __future__ import annotations

import json
from pathlib import Path

import judge as J
from model import get_model


def main():
    model = get_model("auto")
    for src in ["outputs/qa_b2_k10.jsonl", "outputs/qa_b1_60k.jsonl"]:
        p = Path(src)
        rows = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
        flipped = 0
        for r in rows:
            if r["qtype"] != "single-session-preference":
                continue
            v = J.llm_judge(r["question"], r["gold"], r["answer"], model)
            new = "CORRECT" if v["correct"] else "WRONG"
            if new != r["judge_result"]:
                flipped += 1
                print(f"  改判 {r['condition']} {r['qid']}: {r['judge_result']} -> {new}")
            r["judge_result"] = new
            r["judge_reason"] = v["reason"] + "(v2)"

        out = p.with_name(p.stem + "_v2.jsonl")
        out.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")

        n = len(rows)
        acc = sum(r["judge_result"] == "CORRECT" for r in rows) / n
        print(f"{p.name}: 改判 {flipped} 条 -> 准确率 {acc:.1%} ({sum(r['judge_result']=='CORRECT' for r in rows)}/{n}) -> {out.name}")


if __name__ == "__main__":
    main()
