"""Qwen preference 10 题：逐项关闭内核检索打分项。"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_m1 as M  # noqa: E402
import run as R  # noqa: E402

CONFIGS = {
    "no_mmr": dict(mmr_lambda=1.0),
    "no_trace": dict(lambda_trace=0.0),
    "no_context": dict(lambda_context=0.0),
    "no_confirmation": dict(lambda_confirmation=0.0),
    "no_unfinished": dict(lambda_unfinished=0.0),
}


def main():
    items = [it for it in R.stratified(
        M.D.iter_items(M.B1B2 / "data" / "longmemeval_s_cleaned.json"), per_type=10
    ) if it["qtype"] == "single-session-preference"]
    emb = M.make_embedder("qwen")
    answer_model = M.get_model("auto")
    rows = []
    for i, item in enumerate(items, 1):
        t0 = time.time()
        k, mem_to_chunk = M.ingest(item, emb)
        base = k.retrieval_cfg
        for name, updates in CONFIGS.items():
            k.retrieval_cfg = base.model_copy(update=updates)
            row = M.run_condition(item, k, mem_to_chunk, emb, answer_model, 10)
            row["condition"] = name
            rows.append(row)
        k.store.close()
        print(f"[{i}/{len(items)}] {item['qid']} {round(time.time()-t0,1)}s", flush=True)
    path = M.OUT / "m1_qwen_pref_components.jsonl"
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
    for name in CONFIGS:
        sub = [r for r in rows if r["condition"] == name]
        print(name, sum(r["judge_result"] == "CORRECT" for r in sub), "/", len(sub), flush=True)


if __name__ == "__main__":
    main()
