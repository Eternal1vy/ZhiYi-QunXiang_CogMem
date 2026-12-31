"""B2（Qwen text-embedding-v4）在 60 题上跑 k=10。"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(r"C:\Users\chenz\Desktop\dsh-work")
B1B2 = ROOT / "nlp-cogmem" / "code" / "b1b2"
for p in (B1B2, HERE):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import data as D  # noqa: E402
import ksweep  # noqa: E402
import run as R  # noqa: E402
from embed import ApiEmbedder  # noqa: E402
from model import get_model  # noqa: E402

OUT = HERE / "outputs" / "b2_qwen_k10.jsonl"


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
        D.iter_items(B1B2 / "data" / "longmemeval_s_cleaned.json"), per_type=10
    )
    emb = ApiEmbedder()
    model = get_model("auto")
    print("embedder", emb.name, "n", len(items), flush=True)
    packs = []
    for i, item in enumerate(items, 1):
        t0 = time.time()
        packs.append(retry(lambda: ksweep.prep(item, emb)))
        print(f"  prep {i}/{len(items)} {round(time.time()-t0,1)}s", flush=True)
    rows = []
    for i, pack in enumerate(packs, 1):
        rows.append(retry(lambda: ksweep.run_k(pack, 10, model)))
        print(f"  answer {i}/{len(items)}", flush=True)
    OUT.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
    acc = sum(r["judge"] == "CORRECT" for r in rows) / len(rows)
    tok = sum(r["input_tokens"] for r in rows) / len(rows)
    print("k=10 acc", f"{acc:.1%}", f"({sum(r['judge']=='CORRECT' for r in rows)}/{len(rows)})",
          "tokens", round(tok), "wrote", OUT, flush=True)


if __name__ == "__main__":
    main()
