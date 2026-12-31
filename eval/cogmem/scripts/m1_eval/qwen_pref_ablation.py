"""Qwen 下的偏好类 10 题：M1 默认检索 vs 纯 relevance 检索。"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_m1 as M  # noqa: E402
import run as R  # noqa: E402


def main():
    items = [it for it in R.stratified(
        M.D.iter_items(M.B1B2 / "data" / "longmemeval_s_cleaned.json"), per_type=10
    ) if it["qtype"] == "single-session-preference"]
    emb = M.make_embedder("qwen")
    answer_model = M.get_model("auto")
    out = []
    for i, item in enumerate(items, 1):
        t0 = time.time()
        k, mem_to_chunk = M.ingest(item, emb)
        k.retrieval_cfg = k.retrieval_cfg.model_copy(update=dict(
            candidate_k=1000, top_k=10, w_relevance=2.2,
            lambda_trace=0.0, lambda_context=0.0,
            lambda_confirmation=0.0, lambda_unfinished=0.0, mmr_lambda=1.0,
        ))
        row = M.run_condition(item, k, mem_to_chunk, emb, answer_model, 10)
        row["condition"] = "M1_qwen_relevance_only"
        out.append(row)
        k.store.close()
        print(f"[{i}/{len(items)}] {item['qid']} {row['judge_result']} {time.time()-t0:.1f}s", flush=True)
    path = M.OUT / "m1_qwen_pref_relevance.jsonl"
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in out), encoding="utf-8")
    print("correct", sum(r["judge_result"] == "CORRECT" for r in out), "/", len(out), flush=True)


if __name__ == "__main__":
    main()
