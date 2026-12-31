"""M1 接入 LongMemEval：把历史 chunk 逐个喂给 CogMem 内核，再用内核检索结果回答。

与 B1/B2 的差别只在「上下文从哪来」：
- B1：全部历史
- B2：BM25 / BGE top-k
- M1：内核记忆库 + 内核统一检索（trace/情绪/信念/MMR）

同一批 60 题（6 类 × 10，seed=13），同一套 answer/judge 模型。
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(r"C:\Users\chenz\Desktop\dsh-work")
KERNEL = ROOT / "nlp-cogmem" / "kernel" / "cogmem-kernel-0.1.0-alpha"
B1B2 = ROOT / "nlp-cogmem" / "code" / "b1b2"
for p in (B1B2, KERNEL, KERNEL / "src", ROOT / ".pylibs"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np  # noqa: E402

import build_input as bi  # noqa: E402
import data as D  # noqa: E402
import judge as J  # noqa: E402
import run as R  # noqa: E402
from embed import FastEmbedEmbedder  # noqa: E402
from model import get_model  # noqa: E402
from retrieve import chunk_sessions  # noqa: E402

from cogmem.clock import ManualClock  # noqa: E402
from cogmem.core import CoreConfig  # noqa: E402
from cogmem.kernel import Kernel  # noqa: E402
from cogmem.llm import MockLLM  # noqa: E402
from cogmem.memory.store import SQLiteStore  # noqa: E402
from cogmem.personas import make_profile  # noqa: E402

OUT = Path(__file__).resolve().parent / "outputs"
OUT.mkdir(parents=True, exist_ok=True)

START = datetime(2023, 6, 1, tzinfo=timezone.utc)


def parse_date(s: str | None):
    if not s:
        return None
    try:
        return datetime.strptime(s, "%Y/%m/%d (%a) %H:%M").replace(tzinfo=timezone.utc)
    except Exception:
        return None


class BgeEmbedder:
    """把 fastembed 包成内核 Embedder 协议；带缓存，避免 step 里同文本算两次。"""

    def __init__(self):
        self.inner = FastEmbedEmbedder()
        self.query_mode = False
        self.cache: dict[str, np.ndarray] = {}

    def embed(self, text: str) -> np.ndarray:
        if text in self.cache:
            return self.cache[text]
        if self.query_mode and hasattr(self.inner, "encode_query"):
            v = self.inner.encode_query(text)
        else:
            v = self.inner.encode(text)
        arr = np.asarray(v, dtype=np.float32)
        self.cache[text] = arr
        return arr

    def embed_many(self, texts):
        return np.asarray(self.inner.encode_batch(list(texts)), dtype=np.float32)

    def precompute(self, texts):
        """Batch-encode chunk texts once and fill the cache used by Kernel.step."""
        texts = list(texts)
        vectors = np.asarray(self.inner.encode_batch(texts), dtype=np.float32)
        for text, vector in zip(texts, vectors):
            self.cache[text] = vector
        return vectors


class QwenEmbedder:
    """DashScope OpenAI-compatible embedding (text-embedding-v4) adapter."""

    def __init__(self):
        from embed import ApiEmbedder

        self.inner = ApiEmbedder()
        self.query_mode = False
        self.cache: dict[str, np.ndarray] = {}

    def embed(self, text: str) -> np.ndarray:
        if text in self.cache:
            return self.cache[text]
        arr = np.asarray(self.inner.encode(text), dtype=np.float32)
        self.cache[text] = arr
        return arr

    def embed_many(self, texts):
        return np.asarray(self.inner.encode_batch(list(texts)), dtype=np.float32)

    def precompute(self, texts):
        texts = list(texts)
        vectors = np.asarray(self.inner.encode_batch(texts), dtype=np.float32)
        for text, vector in zip(texts, vectors):
            self.cache[text] = vector
        return vectors


def make_embedder(kind: str | None = None):
    kind = (kind or os.environ.get("M1_EMBED", "local")).lower()
    if kind in ("qwen", "api"):
        return QwenEmbedder()
    return BgeEmbedder()


def ingest(item: dict, emb: BgeEmbedder, retrieval_updates: dict | None = None):
    chunks = chunk_sessions(item["sessions"])
    emb.precompute([c["text"] for c in chunks])
    k = Kernel(
        make_profile("balanced").personality,
        core_config=CoreConfig(),
        store=SQLiteStore(":memory:"),
        embedder=emb,
        llm=MockLLM(),
        clock=ManualClock(START),
        agent_id=f"m1-{item['qid']}",
        seed=0,
    )
    if retrieval_updates:
        k.retrieval_cfg = k.retrieval_cfg.model_copy(update=retrieval_updates)
    mem_to_chunk = {}
    for c in chunks:
        dt = parse_date(c["date"])
        reply = k.step(c["text"], now=dt) if dt else k.step(c["text"])
        mem_to_chunk[reply.meta["memory_id"]] = c
    return k, mem_to_chunk


def run_condition(item, k, mem_to_chunk, emb, answer_model, top_k: int):
    k.retrieval_cfg = k.retrieval_cfg.model_copy(update={"top_k": top_k})
    emb.query_mode = True
    # LongMemEval 有少数题（本批 9/60）存在 session 时间晚于 question_date 的情况；
    # 这些 session 仍属于 haystack 历史，若用 question_date 做 now，内核 valid_at 会把它们当“未来记忆”过滤掉。
    # 因此检索时间取 max(question_date, 最晚 session 时间)。
    qdt = parse_date(item.get("question_date"))
    session_dates = [parse_date(s.get("date")) for s in item.get("sessions", [])]
    recall_now = max([d for d in [qdt, *session_dates] if d], default=None)
    res = k.recall(item["question"], now=recall_now) if recall_now else k.recall(item["question"])
    emb.query_mode = False

    sel = res.selected[:top_k]
    hits = []
    for rank, s in enumerate(sel, start=1):
        c = mem_to_chunk.get(s.memory.id)
        cid = c["cid"] if c else s.memory.id
        hits.append({
            "cid": cid,
            "sid": c["sid"] if c else "",
            "date": c["date"] if c else "",
            "text": s.memory.content,
            "rank": rank,
            "score": s.score,
        })
    built = bi.build_b2(item, hits)
    out = answer_model.answer(built["prompt"])
    v = J.llm_judge(item["question"], item["answer"], out["reply"], answer_model)
    return {
        "qid": item["qid"],
        "qtype": item["qtype"],
        "condition": f"M1_k{top_k}",
        "top_k": top_k,
        "k": len(hits),
        "question": item["question"],
        "gold": item["answer"],
        "answer": out["reply"],
        "judge_result": "CORRECT" if v["correct"] else "WRONG",
        "judge_reason": v["reason"],
        "input_tokens": out["input_tokens"],
        "latency_ms": out["latency_ms"],
        "retrieved_ids": [h["cid"] for h in hits],
        "gold_evidence_hit": bi.gold_hit(item, [h["cid"] for h in hits]),
        "scores": [round(float(s.score), 4) for s in sel],
        "memories": len(mem_to_chunk),
    }


def main():
    n_per_type = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    items = R.stratified(D.iter_items(B1B2 / "data" / "longmemeval_s_cleaned.json"), per_type=n_per_type)
    print(f"M1 题数 {len(items)}（{n_per_type}/类）", flush=True)
    emb = BgeEmbedder()
    answer_model = get_model("auto")
    rows = []
    out_path = OUT / f"m1_{n_per_type * 6}.jsonl"
    with out_path.open("w", encoding="utf-8") as f:
        for idx, item in enumerate(items, 1):
            t0 = time.time()
            k, mem_to_chunk = ingest(item, emb)
            for top_k in (6, 10, 15):
                row = run_condition(item, k, mem_to_chunk, emb, answer_model, top_k)
                rows.append(row)
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            k.store.close()
            print(f"[{idx}/{len(items)}] {item['qid']} {item['qtype']} "
                  f"ingest+qa {time.time()-t0:.1f}s", flush=True)
    print("wrote", out_path, "rows", len(rows), flush=True)


if __name__ == "__main__":
    main()
