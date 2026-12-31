"""temporal 专项 2x2：M1 默认检索 vs 纯 BGE 检索；基础 prompt vs 带 question_date。"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_m1 as M  # noqa: E402
import build_input as bi  # noqa: E402
import judge as J  # noqa: E402
import run as R  # noqa: E402

OUT = M.OUT
DATE_PROMPT = """You are a helpful assistant. Below is the user's chat history.
Current date: {question_date}

### Chat history
{history}

### Question
{question}

Answer the question as concisely as possible, using only information from the chat history.
If the answer is not present in the history, reply exactly: Not answerable.
"""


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


def effective_now(item):
    qdt = M.parse_date(item.get("question_date"))
    dates = [M.parse_date(s.get("date")) for s in item.get("sessions", [])]
    return max([d for d in [qdt, *dates] if d], default=None)


def recall_hits(item, k, mem_to_chunk, emb, *, mode, top_k=10):
    if mode == "m1":
        upd = dict(top_k=top_k)
    elif mode == "bge":
        upd = dict(top_k=top_k, candidate_k=1000, w_relevance=2.2,
                   lambda_trace=0.0, lambda_context=0.0,
                   lambda_confirmation=0.0, lambda_unfinished=0.0,
                   mmr_lambda=1.0)
    else:
        raise ValueError(mode)
    k.retrieval_cfg = k.retrieval_cfg.model_copy(update=upd)
    emb.query_mode = True
    res = k.recall(item["question"], now=effective_now(item))
    emb.query_mode = False
    hits = []
    for rank, s in enumerate(res.selected[:top_k], start=1):
        c = mem_to_chunk.get(s.memory.id)
        hits.append({
            "cid": c["cid"] if c else s.memory.id,
            "sid": c["sid"] if c else "",
            "date": c["date"] if c else "",
            "text": s.memory.content,
            "rank": rank,
            "score": s.score,
        })
    return hits


def main():
    items = [it for it in R.stratified(
        M.D.iter_items(M.B1B2 / "data" / "longmemeval_s_cleaned.json"), per_type=10
    ) if it["qtype"] == "temporal-reasoning"]
    print("temporal n", len(items), flush=True)
    emb = M.BgeEmbedder()
    answer_model = M.get_model("auto")
    rows = []
    for i, item in enumerate(items, 1):
        t0 = time.time()
        k, mem_to_chunk = M.ingest(item, emb)
        for mode in ("m1", "bge"):
            hits = recall_hits(item, k, mem_to_chunk, emb, mode=mode)
            built_base = bi.build_b2(item, hits)
            hist = "\n\n".join(f"[{h['cid']} | {h['date']}]\n{h['text']}" for h in hits)
            prompt_date = DATE_PROMPT.format(
                question_date=item.get("question_date", ""),
                history=hist,
                question=item["question"],
            )
            for prompt_kind, prompt in (("base", built_base["prompt"]), ("date", prompt_date)):
                out = retry(lambda: answer_model.answer(prompt))
                v = retry(lambda: J.llm_judge(item["question"], item["answer"], out["reply"], answer_model))
                rows.append({
                    "qid": item["qid"], "qtype": item["qtype"],
                    "condition": f"{mode}_{prompt_kind}",
                    "judge_result": "CORRECT" if v["correct"] else "WRONG",
                    "judge_reason": v["reason"],
                    "gold_evidence_hit": bi.gold_hit(item, [h["cid"] for h in hits]),
                    "input_tokens": out["input_tokens"],
                    "answer": out["reply"],
                    "retrieved_ids": [h["cid"] for h in hits],
                })
        k.store.close()
        print(f"[{i}/{len(items)}] {item['qid']} {time.time()-t0:.1f}s", flush=True)

    out_path = OUT / "temporal_10.jsonl"
    out_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
    print("wrote", out_path, flush=True)
    for cond in ("m1_base", "m1_date", "bge_base", "bge_date"):
        sub = [r for r in rows if r["condition"] == cond]
        print(cond, sum(r["judge_result"] == "CORRECT" for r in sub), "/", len(sub),
              "gold", sum(r["gold_evidence_hit"] == "yes" for r in sub), "/", len(sub), flush=True)


if __name__ == "__main__":
    main()
