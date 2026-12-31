"""补跑 M1 缺失的题（断点续跑），带 API 重试。"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

# 复用 run_m1 的导入与函数
import run_m1 as M  # noqa: E402
import run as R  # noqa: E402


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
    out_path = M.OUT / "m1_60.jsonl"
    rows = [json.loads(l) for l in out_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    done = {}
    for r in rows:
        done.setdefault(r["qid"], set()).add(r["condition"])
    missing = [it for it in items if len(done.get(it["qid"], ())) < 3]
    print("missing questions", len(missing), [it["qid"] for it in missing], flush=True)

    emb = M.BgeEmbedder()
    answer_model = M.get_model("auto")
    with out_path.open("a", encoding="utf-8") as f:
        for idx, item in enumerate(missing, 1):
            t0 = time.time()
            k, mem_to_chunk = M.ingest(item, emb)
            for top_k in (6, 10, 15):
                cond = f"M1_k{top_k}"
                if cond in done.get(item["qid"], set()):
                    continue
                row = retry(lambda: M.run_condition(item, k, mem_to_chunk, emb, answer_model, top_k))
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                f.flush()
            k.store.close()
            print(f"[{idx}/{len(missing)}] {item['qid']} {item['qtype']} "
                  f"done {time.time()-t0:.1f}s", flush=True)
    print("resume complete", flush=True)


if __name__ == "__main__":
    main()
