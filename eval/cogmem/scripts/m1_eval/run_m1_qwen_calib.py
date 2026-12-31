"""Qwen M1 检索权重校准运行器。

用法：
  $env:M1_TAG='noconf'
  $env:M1_RETRIEVAL_UPDATES='{"lambda_confirmation":0.0}'
  python run_m1_qwen_calib.py
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_m1 as M  # noqa: E402
import run as R  # noqa: E402

TAG = os.environ.get("M1_TAG", "calib")
UPDATES = json.loads(os.environ.get("M1_RETRIEVAL_UPDATES", "{}"))
OUT = M.OUT / f"m1_en_60_qwen_{TAG}.jsonl"


def retry(fn, attempts=4, wait=2.0):
    last = None
    for i in range(attempts):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001
            last = e
            print(f"  retry {i+1}/{attempts}: {type(e).__name__}: {e}", flush=True)
            time.sleep(wait * (i + 1))
    raise last


def main():
    items = R.stratified(
        M.D.iter_items(M.B1B2 / "data" / "longmemeval_s_cleaned.json"), per_type=10
    )
    done = set()
    if OUT.exists():
        done = {json.loads(line)["qid"] for line in OUT.read_text(encoding="utf-8").splitlines()
                if line.strip()}
    print("tag", TAG, "updates", UPDATES, "n", len(items), "done", len(done), flush=True)
    emb = M.make_embedder("qwen")
    answer_model = M.get_model("auto")
    with OUT.open("a", encoding="utf-8") as f:
        for i, item in enumerate(items, 1):
            if item["qid"] in done:
                continue
            t0 = time.time()
            k, mem_to_chunk = retry(lambda: M.ingest(item, emb, retrieval_updates=UPDATES))
            row = retry(lambda: M.run_condition(item, k, mem_to_chunk, emb, answer_model, 10))
            row["variant"] = f"qwen_{TAG}"
            row["retrieval_updates"] = UPDATES
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
            k.store.close()
            print(f"[{i}/{len(items)}] {item['qid']} {item['qtype']} "
                  f"{row['judge_result']} {time.time()-t0:.1f}s", flush=True)
    print("wrote", OUT, flush=True)


if __name__ == "__main__":
    main()
