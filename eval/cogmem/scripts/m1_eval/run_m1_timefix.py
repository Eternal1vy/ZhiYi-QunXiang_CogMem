"""重跑受时间口径影响的题：now = max(question_date, 最晚 session 时间)。"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import run_m1 as M  # noqa: E402
import run as R  # noqa: E402


def affected(item) -> bool:
    qdt = M.parse_date(item.get("question_date"))
    for s in item.get("sessions", []):
        dt = M.parse_date(s.get("date"))
        if qdt and dt and dt > qdt:
            return True
    return False


def main():
    items = R.stratified(
        M.D.iter_items(M.B1B2 / "data" / "longmemeval_s_cleaned.json"), per_type=10
    )
    old_path = M.OUT / "m1_60.jsonl"
    rows = [json.loads(l) for l in old_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    affected_qids = {it["qid"] for it in items if affected(it)}
    print("affected questions", len(affected_qids), sorted(affected_qids), flush=True)

    emb = M.BgeEmbedder()
    answer_model = M.get_model("auto")
    new_rows = [r for r in rows if r["qid"] not in affected_qids]
    with (M.OUT / "m1_60_timefix.jsonl").open("w", encoding="utf-8") as f:
        for r in new_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
        for idx, item in enumerate([it for it in items if it["qid"] in affected_qids], 1):
            t0 = time.time()
            k, mem_to_chunk = M.ingest(item, emb)
            for top_k in (6, 10, 15):
                row = M.run_condition(item, k, mem_to_chunk, emb, answer_model, top_k)
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
            k.store.close()
            print(f"[{idx}/{len(affected_qids)}] {item['qid']} {item['qtype']} "
                  f"done {time.time()-t0:.1f}s", flush=True)
    print("wrote", M.OUT / "m1_60_timefix.jsonl", flush=True)


if __name__ == "__main__":
    main()
