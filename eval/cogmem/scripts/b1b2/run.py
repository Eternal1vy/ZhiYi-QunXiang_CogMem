"""B1 / B2 最小可运行 runner。

用法：
  # 1) 不花钱，先用 fixture 验管道
  python run.py --fixture --n 30 --conditions B1 B2 --out outputs/dryrun.jsonl

  # 2) 真跑（需要 OPENAI_API_KEY）
  python run.py --data path/to/longmemeval_s.json --n 30 \
                --conditions B1 B2 --model openai --max-tokens 120000 \
                --out outputs/b1b2_30.jsonl

输出：每题每条件一条 JSONL，字段按 pilot 计划 §3.1。
"""
from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path

import build_input as bi
import data as D
import judge as J
from model import get_model
from retrieve import BM25, chunk_sessions
from truncate import truncate


def run_one(item, condition, model, max_tokens, strategy, top_k, bm25_cache,
            retrieval_only=False, judge_llm=False):
    if condition == "B1":
        kept, meta = truncate(item["sessions"], max_tokens, strategy)
        built = bi.build_b1(item, kept)
        used_sids = built["used_ids"]
    else:
        hits = bm25_cache.search(item["question"], k=top_k)
        built = bi.build_b2(item, hits)
        meta = {"truncated": False, "dropped_tokens": 0, "kept_ratio": 1.0, "total_tokens": 0}
        used_sids = [h["cid"] for h in hits]

    if retrieval_only:
        from truncate import approx_tokens
        out = {"reply": "", "input_tokens": approx_tokens(built["prompt"]), "latency_ms": 0}
        verdict = {"correct": False, "reason": "skipped(no model)"}
        jr = "SKIP"
    else:
        out = model.answer(built["prompt"])
        if judge_llm:
            v = J.llm_judge(item["question"], item["answer"], out["reply"], model)
        else:
            v = J.exact_judge(item["question"], item["answer"], out["reply"])
        verdict, jr = v, ("CORRECT" if v["correct"] else "WRONG")

    return {
        "qid": item["qid"],
        "qtype": item["qtype"],
        "condition": condition,
        "question": item["question"],
        "gold": item["answer"],
        "answer": out["reply"],
        "judge_result": jr,
        "judge_reason": verdict["reason"],
        "input_tokens": out["input_tokens"],
        "latency_ms": out["latency_ms"],
        "retrieved_ids": built["used_ids"],
        "gold_evidence_hit": bi.gold_hit(item, used_sids),
        "truncated": meta["truncated"],
        "dropped_tokens": meta["dropped_tokens"],
        "kept_ratio": meta["kept_ratio"],
        "read_only": condition != "M1",
    }


def stratified(items, per_type=4, abstention=6, seed=13):
    """按题型分层抽样：6 类各 per_type 题 + abstention 若干。"""
    import random
    rng = random.Random(seed)
    buckets: dict[str, list] = {}
    for it in items:
        buckets.setdefault(it["qtype"], []).append(it)
    picked = []
    for t, lst in buckets.items():
        n = abstention if t == "abstention" else per_type
        picked += rng.sample(lst, min(n, len(lst)))
    picked.sort(key=lambda x: (x["qtype"], x["qid"]))
    return picked


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", help="官方 LongMemEval JSON")
    ap.add_argument("--fixture", action="store_true", help="用假数据验管道")
    ap.add_argument("--n", type=int, default=30, help="题数（pilot = 30）")
    ap.add_argument("--conditions", nargs="+", default=["B1", "B2"], choices=["B1", "B2"])
    ap.add_argument("--model", default="auto", choices=["auto", "stub", "reader", "openai"])
    ap.add_argument("--judge", default="exact", choices=["exact", "llm"],
                    help="llm = 用同一个模型判分（更像官方做法，多一次调用）")
    ap.add_argument("--max-tokens", type=int, default=120000, help="B1 截断窗口")
    ap.add_argument("--strategy", default="keep_recent", choices=["keep_recent", "keep_early"])
    ap.add_argument("--top-k", type=int, default=8)
    ap.add_argument("--out", default="outputs/run.jsonl")
    ap.add_argument("--retrieval-only", action="store_true",
                    help="不调模型，只算证据命中与 token（无需 API key）")
    ap.add_argument("--stratify", action="store_true",
                    help="按题型分层抽样（官方数据按题型排列，直接取前 N 会只抽到一类）")
    args = ap.parse_args()

    if args.fixture:
        items = D.make_fixture(args.n)
    elif args.stratify:
        items = stratified(D.iter_items(args.data))  # 扫全量再分层
    else:
        items = D.load_longmemeval(args.data, limit=args.n)
    if not args.stratify:
        items = items[: args.n]

    model = get_model(args.model)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    rows = []
    with out_path.open("w", encoding="utf-8") as f:
        for item in items:
            cache = BM25(chunk_sessions(item["sessions"])) if "B2" in args.conditions else None
            for cond in args.conditions:
                row = run_one(item, cond, model, args.max_tokens, args.strategy,
                              args.top_k, cache, args.retrieval_only,
                              judge_llm=(args.judge == "llm"))
                rows.append(row)
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

    # 汇总
    print(f"\n模型={model.name}  题数={len(items)}  条件={args.conditions}")
    print(f"{'条件':<6}{'准确率':<10}{'均输入token':<14}{'截断题数':<10}{'证据命中'}")
    for cond in args.conditions:
        sub = [r for r in rows if r["condition"] == cond]
        acc = sum(r["judge_result"] == "CORRECT" for r in sub) / max(1, len(sub))
        tok = statistics.mean(r["input_tokens"] for r in sub)
        trunc = sum(r["truncated"] for r in sub)
        hit = sum(r["gold_evidence_hit"] == "yes" for r in sub)
        print(f"{cond:<6}{acc:<10.1%}{tok:<14.0f}{trunc:<10}{hit}/{len(sub)}")

    print(f"\n日志：{out_path}")
    print("⚠️ stub 模式下分数无意义，只用于验证管道。")


if __name__ == "__main__":
    main()
