"""向量化：TF-IDF 占位实现 + 可替换接口。

⚠️ 现状：DeepSeek 只提供 chat，没有 /embeddings 接口。
所以先用 TF-IDF（字面统计）顶替 cosine 的位置，把**遥测与校准的机制**跑通。
将来接真 embedding（bge / text-embedding-3 / 本地模型）时，只需换 `Embedder` 的实现，
上层 `telemetry.py` / `calibrate.py` 一行都不用改。
"""
from __future__ import annotations

import math
import os
import re
from collections import Counter

_TOKEN = re.compile(r"[a-z0-9]+")


def tok(s: str) -> list[str]:
    return _TOKEN.findall(s.lower())


class TfidfEmbedder:
    """极简 TF-IDF：fit 语料 → encode 文本 → l2 归一化向量。"""

    name = "tfidf"

    def __init__(self):
        self.idf: dict[str, float] = {}
        self.n = 0

    def fit(self, corpus: list[str]) -> "TfidfEmbedder":
        self.n = len(corpus)
        df = Counter()
        for doc in corpus:
            for w in set(tok(doc)):
                df[w] += 1
        self.idf = {w: math.log((self.n + 1) / (c + 1)) + 1.0 for w, c in df.items()}
        return self

    def encode(self, text: str) -> dict[str, float]:
        tf = Counter(tok(text))
        vec = {}
        for w, c in tf.items():
            if w not in self.idf:
                continue
            vec[w] = (1 + math.log(c)) * self.idf[w]
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        return {w: v / norm for w, v in vec.items()}


def cosine(a, b) -> float:
    """支持稀疏 dict 与稠密 list 两种向量。"""
    if isinstance(a, dict) and isinstance(b, dict):
        if len(a) > len(b):
            a, b = b, a
        return sum(v * b.get(w, 0.0) for w, v in a.items())
    if isinstance(a, list) and isinstance(b, list):
        return sum(x * y for x, y in zip(a, b))
    raise TypeError("向量类型不一致")


def _l2(v: list[float]) -> list[float]:
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


class ApiEmbedder:
    """OpenAI 兼容的 /embeddings 接口（标准库 urllib，无依赖）。

    任何提供 `POST {base}/embeddings` 的服务都能用：
      阿里百炼 compatible-mode / 硅基流动 / 智谱 / OpenAI / 自建 vLLM …

    环境变量：
      COGMEM_EMBED_BASE   例：https://api.siliconflow.cn/v1
      COGMEM_EMBED_MODEL  例：BAAI/bge-m3
      COGMEM_EMBED_KEY    该服务的 key（不设则用 OPENAI_API_KEY）
    """

    def __init__(self, base: str | None = None, model: str | None = None, key: str | None = None,
                 batch_size: int = 10):
        self.base = (base or os.environ.get("COGMEM_EMBED_BASE", "")).rstrip("/")
        self.model = model or os.environ.get("COGMEM_EMBED_MODEL", "")
        self.key = key or os.environ.get("COGMEM_EMBED_KEY") or os.environ.get("OPENAI_API_KEY", "")
        self.batch_size = int(batch_size)
        if not (self.base and self.model and self.key):
            raise RuntimeError("需要 COGMEM_EMBED_BASE / COGMEM_EMBED_MODEL / COGMEM_EMBED_KEY")
        self.name = f"api:{self.model}"

    def encode_batch(self, texts: list[str]) -> list[list[float]]:
        """按 batch_size 条一批发送（DashScope text-embedding 最多 10 条/批）。"""
        out: list[list[float]] = []
        for i in range(0, len(texts), self.batch_size):
            out.extend(self._post(texts[i:i + self.batch_size]))
        return out

    def _post(self, texts: list[str]) -> list[list[float]]:
        import json
        import time
        import urllib.error
        import urllib.request

        body = json.dumps({"model": self.model, "input": texts}).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base}/embeddings", data=body,
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {self.key}"},
        )
        last = None
        for attempt in range(6):
            try:
                with urllib.request.urlopen(req, timeout=180) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                vecs = [d["embedding"] for d in sorted(data["data"], key=lambda d: d.get("index", 0))]
                return [_l2(v) for v in vecs]
            except urllib.error.HTTPError as e:
                last = e
                if e.code not in (429, 500, 502, 503, 504) or attempt == 5:
                    raise
            except Exception as e:  # noqa: BLE001
                last = e
                if attempt == 5:
                    raise
            time.sleep(2.0 * (attempt + 1))
        raise last  # pragma: no cover

    def encode(self, text: str) -> list[float]:
        return self.encode_batch([text])[0]


class FastEmbedEmbedder:
    """本地 embedding（fastembed + ONNX，不需要显卡、不需要 API key）。

    首次运行会从 HuggingFace 下载模型（约 130MB），之后离线可用。
    默认 bge-small-en-v1.5（384 维）；要中文可换 BAAI/bge-small-zh-v1.5。
    """

    def __init__(self, model_name: str = "BAAI/bge-small-en-v1.5"):
        import sys
        from pathlib import Path

        pylibs = Path(r"C:\Users\chenz\Desktop\dsh-work\.pylibs")
        if pylibs.exists() and str(pylibs) not in sys.path:
            sys.path.insert(0, str(pylibs))

        from fastembed import TextEmbedding  # 延迟导入

        cache = Path(r"C:\Users\chenz\Desktop\dsh-work\.models")
        cache.mkdir(parents=True, exist_ok=True)
        self.model = TextEmbedding(model_name=model_name, cache_dir=str(cache))
        self.model_name = model_name
        self.name = f"local:{model_name}"

    def encode_batch(self, texts: list[str]) -> list[list[float]]:
        return [_l2([float(x) for x in v]) for v in self.model.embed(texts)]

    def encode(self, text: str) -> list[float]:
        return self.encode_batch([text])[0]

    def encode_query(self, text: str) -> list[float]:
        """BGE 系列检索时建议给 query 加指令前缀（实测能改善排序）。"""
        return self.encode(
            "Represent this sentence for searching relevant passages: " + text)


def get_embedder(kind: str = "auto"):
    """auto：有 COGMEM_EMBED_BASE 用 API，否则有 fastembed 用本地，最后退回 TF-IDF。"""
    if kind == "tfidf":
        return TfidfEmbedder()
    if kind == "local":
        return FastEmbedEmbedder()
    if kind == "auto" and os.environ.get("COGMEM_EMBED_BASE"):
        try:
            return ApiEmbedder()
        except Exception as e:
            print(f"[embed] API embedder 不可用（{e}），改用本地")
    if kind in ("auto", "api"):
        try:
            return FastEmbedEmbedder()
        except Exception as e:
            print(f"[embed] 本地模型不可用（{e}），退回 TF-IDF")
    return TfidfEmbedder()
