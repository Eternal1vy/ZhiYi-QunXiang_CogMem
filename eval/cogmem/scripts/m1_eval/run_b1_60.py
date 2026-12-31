"""同一批 60 题上的 B1 完整版（与 M1 对照）。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(r"C:\Users\chenz\Desktop\dsh-work")
B1B2 = ROOT / "nlp-cogmem" / "code" / "b1b2"
for p in (B1B2, ROOT / ".pylibs"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import data as D  # noqa: E402
import run as R  # noqa: E402
from model import get_model  # noqa: E402

OUT = Path(__file__).resolve().parent / "outputs"
OUT.mkdir(parents=True, exist_ok=True)


def main():
    items = R.stratified(D.iter_items(B1B2 / "data" / "longmemeval_s_cleaned.json"), per_type=10)
    model = get_model("auto")
    out_path = OUT / "b1_full_60.jsonl"
    with out_path.open("w", encoding="utf-8") as f:
        for i, item in enumerate(items, 1):
            row = R.run_one(
                item, "B1", model, max_tokens=200000, strategy="keep_recent",
                top_k=8, bm25_cache=None, retrieval_only=False, judge_llm=True,
            )
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            print(f"[{i}/{len(items)}] {item['qid']} {row['judge_result']} "
                  f"truncated={row.get('truncated')} tokens={row['input_tokens']}", flush=True)
    print("wrote", out_path, flush=True)


if __name__ == "__main__":
    main()
