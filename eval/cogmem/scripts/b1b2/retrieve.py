"""B2 用的检索：切块 + BM25。

为什么用 BM25 而不是向量：
- 零依赖、可复现、跑得动；
- 它是"普通检索"最经典的基线，符合 B2 的定位（常见的 RAG 做法）。
后续要换 embedding，只需实现同样的 `retrieve(query, chunks, k)` 接口。
"""
from __future__ import annotations

import math
import re
from collections import Counter

_TOKEN = re.compile(r"[a-z0-9]+")


def tok(s: str) -> list[str]:
    return _TOKEN.findall(s.lower())


def chunk_sessions(sessions: list[dict], chunk_size: int = 4) -> list[dict]:
    """按 session 内若干轮切块；块 id 可追溯到 session（用于 gold evidence 命中判断）。"""
    chunks = []
    for s in sessions:
        turns = s["turns"]
        for i in range(0, len(turns), chunk_size):
            part = turns[i:i + chunk_size]
            text = "\n".join(f"{t['role']}: {t['content']}" for t in part)
            chunks.append({
                "cid": f"{s['sid']}#c{i // chunk_size}",
                "sid": s["sid"],
                "date": s["date"],
                "text": text,
            })
    return chunks


class BM25:
    def __init__(self, chunks: list[dict], k1: float = 1.5, b: float = 0.75):
        self.chunks = chunks
        self.k1, self.b = k1, b
        self.docs = [tok(c["text"]) for c in chunks]
        self.df = Counter()
        for d in self.docs:
            for w in set(d):
                self.df[w] += 1
        self.n = len(self.docs) or 1
        self.avgdl = sum(len(d) for d in self.docs) / self.n or 1.0

    def _idf(self, w: str) -> float:
        df = self.df.get(w, 0)
        return math.log(1 + (self.n - df + 0.5) / (df + 0.5))

    def score_all(self, query: str) -> list[dict]:
        """返回**全部候选**（不截断），供遥测与阈值扫描用。"""
        q = tok(query)
        out = []
        for idx, d in enumerate(self.docs):
            tf = Counter(d)
            score = 0.0
            for w in q:
                if w not in tf:
                    continue
                f = tf[w]
                dl = len(d) or 1
                score += self._idf(w) * (f * (self.k1 + 1)) / (
                    f + self.k1 * (1 - self.b + self.b * dl / self.avgdl))
            c = dict(self.chunks[idx])
            c["score"] = round(score, 6)
            out.append(c)
        out.sort(key=lambda x: -x["score"])
        for rank, c in enumerate(out, start=1):
            c["rank"] = rank
        return out

    def search(self, query: str, k: int = 8) -> list[dict]:
        q = tok(query)
        scored = []
        for idx, d in enumerate(self.docs):
            tf = Counter(d)
            score = 0.0
            for w in q:
                if w not in tf:
                    continue
                f = tf[w]
                dl = len(d) or 1
                score += self._idf(w) * (f * (self.k1 + 1)) / (
                    f + self.k1 * (1 - self.b + self.b * dl / self.avgdl))
            if score > 0:
                scored.append((score, idx))
        scored.sort(reverse=True)
        out = []
        for rank, (score, idx) in enumerate(scored[:k], start=1):
            c = dict(self.chunks[idx])
            c["score"] = round(score, 4)
            c["rank"] = rank
            out.append(c)
        return out
