"""检索遥测：把每次检索的**全部候选**落盘（长表，一行一候选）。

为什么要全量：阈值扫描需要知道"0.5 分以下还有什么"，
只存 top-k 就等于把阈值扫描建立在残缺数据上。

用法：
  python telemetry.py --data data/longmemeval_s_cleaned.json --stratify --out outputs/telem.jsonl
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import data as D
from embed import TfidfEmbedder, cosine, get_embedder
from retrieve import BM25, chunk_sessions


def embed_texts(texts: list[str], kind: str):
    """返回 (query_vec, chunk_vecs)。最后一条是 query。"""
    if kind == "tfidf":
        emb = TfidfEmbedder().fit(texts)
        return emb.encode(texts[-1]), [emb.encode(t) for t in texts[:-1]]
    emb = get_embedder(kind)
    vecs = emb.encode_batch(texts[:-1])
    qv = emb.encode_query(texts[-1]) if hasattr(emb, "encode_query") else emb.encode(texts[-1])
    return qv, vecs


def rows_for(item: dict, k_max: int, embedder: str = "tfidf") -> list[dict]:
    chunks = chunk_sessions(item["sessions"])
    if not chunks:
        return []

    texts = [c["text"] for c in chunks] + [item["question"]]
    qv, cvs = embed_texts(texts, embedder)
    cos = [cosine(qv, v) for v in cvs]

    bm = BM25(chunks).score_all(item["question"])
    bm_map = {c["cid"]: c for c in bm}

    gold_sids = set(item["gold_evidence_ids"])
    order = sorted(range(len(chunks)), key=lambda i: -cos[i])

    rows = []
    for rank, i in enumerate(order, start=1):
        c = chunks[i]
        rows.append({
            "qid": item["qid"],
            "question_type": item["qtype"],
            "query": item["question"],
            "gold_evidence_ids": item["gold_evidence_ids"],
            "candidate_memory_ids": [c2["cid"] for c2 in chunks],  # 池子清单（每行重复，便于单行自足）
            "memory_id": c["cid"],
            "source_session_id": c["sid"],
            "is_gold": c["sid"] in gold_sids,
            "cos_query_memory": round(cos[i], 6),
            "gate_score": round(cos[i], 6),      # 现在门控就用 cos；换 embedding 后语义不变
            "bm25_score": bm_map[c["cid"]]["score"],
            "rank": rank,                         # 按 gate_score 的名次
            "rank_bm25": bm_map[c["cid"]]["rank"],
            "selected": False,                    # 由 calibrate.py 按 τ 与 k 填
            "k": 0,
            "judge_correct": None,
            "abstention": False,
        })
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--stratify", action="store_true")
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--out", default="outputs/telem.jsonl")
    ap.add_argument("--embedder", default="local", choices=["auto", "tfidf", "api", "local"],
                    help="local=fastembed 本地模型（默认）；api=OpenAI 兼容接口；tfidf=占位")
    args = ap.parse_args()

    items = (D.iter_items(args.data) if args.stratify else D.load_longmemeval(args.data, args.n))
    if args.stratify:
        import run as R
        items = R.stratified(items)
    else:
        items = items[: args.n]

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    n_rows = 0
    with out.open("w", encoding="utf-8") as f:
        for it in items:
            rs = rows_for(it, k_max=50, embedder=args.embedder)
            n_rows += len(rs)
            for r in rs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"题数 {len(items)}，候选行 {n_rows} -> {out}")
    print(f"平均每题候选 {n_rows / max(1, len(items)):.1f} 条")


if __name__ == "__main__":
    main()
