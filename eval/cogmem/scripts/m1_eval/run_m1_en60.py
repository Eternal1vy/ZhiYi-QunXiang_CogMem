"""M1（英文词典解析版）在 LongMemEval 60 题上跑 k=10；支持断点续跑。"""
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

EMB_KIND = (os.environ.get("M1_EMBED", "local") or "local").lower()
_SUFFIX = "" if EMB_KIND == "local" else f"_{EMB_KIND}"
OUT = M.OUT / f"m1_en_60{_SUFFIX}.jsonl"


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
        for line in OUT.read_text(encoding="utf-8").splitlines():
            if line.strip():
                done.add(json.loads(line)["qid"])
    print("n", len(items), "done", len(done), flush=True)
    emb = M.make_embedder(EMB_KIND)
    answer_model = M.get_model("auto")
    rows = []
    with OUT.open("a", encoding="utf-8") as f:
        for idx, item in enumerate(items, 1):
            if item["qid"] in done:
                continue
            t0 = time.time()
            k, mem_to_chunk = retry(lambda: M.ingest(item, emb))
            row = retry(lambda: M.run_condition(item, k, mem_to_chunk, emb, answer_model, 10))
            row["variant"] = "lexicon_en_bare"
            rows.append(row)
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
            k.store.close()
            print(f"[{idx}/{len(items)}] {item['qid']} {item['qtype']} "
                  f"{row['judge_result']} {time.time()-t0:.1f}s", flush=True)
    print("wrote", OUT, "new", len(rows), flush=True)


if __name__ == "__main__":
    main()
