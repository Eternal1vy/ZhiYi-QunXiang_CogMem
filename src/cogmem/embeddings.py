"""Embedding backends.

The default backend is a deterministic signed-hashing embedder. It is not
semantically strong, but it makes the entire lab runnable offline and, more
importantly, makes ablation runs bit-reproducible. Swap in a real embedding
endpoint without touching the retrieval code.
"""

from __future__ import annotations

import hashlib
import math
import os
import re
from collections import Counter
from pathlib import Path
from typing import Protocol, Sequence

import numpy as np

_LATIN = re.compile(r"[a-zA-Z0-9_']+")
_CJK = re.compile(r"[\u4e00-\u9fff]")
_INTENSIFIER = re.compile(r"[!！?？]{1,}")


class Embedder(Protocol):
    dim: int

    def embed(self, text: str) -> np.ndarray: ...

    def embed_many(self, texts: Sequence[str]) -> np.ndarray: ...


def l2_normalize(mat: np.ndarray) -> np.ndarray:
    arr = np.asarray(mat, dtype=np.float32)
    if arr.ndim == 1:
        norm = float(np.linalg.norm(arr))
        return arr / norm if norm > 1e-12 else arr
    norms = np.linalg.norm(arr, axis=1, keepdims=True)
    norms[norms < 1e-12] = 1.0
    return arr / norms


def cosine(a: np.ndarray, b: np.ndarray) -> float:
    a = np.asarray(a, dtype=np.float32)
    b = np.asarray(b, dtype=np.float32)
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom < 1e-12:
        return 0.0
    return float(np.dot(a, b) / denom)


def _tokens(text: str) -> list[str]:
    text = text.lower()
    tokens: list[str] = []
    tokens.extend(_LATIN.findall(text))
    chars = _CJK.findall(text)
    tokens.extend(chars)
    tokens.extend("".join(pair) for pair in zip(chars, chars[1:]))
    # Punctuation intensity is a cheap prosody cue, useful for affect retrieval.
    tokens.extend("!" for _ in _INTENSIFIER.findall(text))
    return tokens


class HashingEmbedder:
    """Signed feature hashing over word / CJK uni- and bi-grams."""

    def __init__(self, dim: int = 384) -> None:
        if dim < 16:
            raise ValueError("dim must be >= 16")
        self.dim = dim

    def _index(self, token: str) -> tuple[int, float]:
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        value = int.from_bytes(digest, "little")
        idx = value % self.dim
        sign = 1.0 if (value >> 63) & 1 else -1.0
        return idx, sign

    def embed(self, text: str) -> np.ndarray:
        vec = np.zeros(self.dim, dtype=np.float32)
        counts = Counter(_tokens(text))
        for token, count in counts.items():
            idx, sign = self._index(token)
            vec[idx] += sign * (1.0 + math.log(count))
        if not np.any(vec):
            vec[0] = 1.0
        return l2_normalize(vec)

    def embed_many(self, texts: Sequence[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        return np.vstack([self.embed(t) for t in texts])


class SentenceTransformerEmbedder:
    """Local Chinese sentence embedding, used for the real-embedding study.

    DeepSeek's public API exposes chat models but no embeddings endpoint (checked
    against `/models` and `/embeddings`).  We therefore use a local BGE model for
    *embeddings* and keep every LLM API call on DeepSeek.  The model is lazy,
    cached, and optional: the rest of the lab still runs with hashing embeddings.
    """

    def __init__(
        self,
        model_path: str = "models/bge-small-zh-v1.5",
        *,
        device: str = "cpu",
    ) -> None:
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise RuntimeError(
                "pip install 'cogmem[embed]' and put bge-small-zh-v1.5 under models/"
            ) from exc
        path = Path(model_path)
        if not path.exists():
            raise FileNotFoundError(f"embedding model not found: {path}")
        self.model_path = str(path)
        self.model = SentenceTransformer(self.model_path, device=device, local_files_only=True)
        if hasattr(self.model, "get_embedding_dimension"):
            self.dim = int(self.model.get_embedding_dimension())
        else:  # older sentence-transformers
            self.dim = int(self.model.get_sentence_embedding_dimension())
        self._cache: dict[str, np.ndarray] = {}

    def embed(self, text: str) -> np.ndarray:
        cached = self._cache.get(text)
        if cached is not None:
            return cached
        vector = self.model.encode(
            [text],
            normalize_embeddings=True,
            show_progress_bar=False,
        )[0]
        vector = l2_normalize(np.asarray(vector, dtype=np.float32))
        self._cache[text] = vector
        return vector

    def embed_many(self, texts: Sequence[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        missing = [text for text in dict.fromkeys(texts) if text not in self._cache]
        if missing:
            vectors = self.model.encode(
                missing,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
            for text, vector in zip(missing, vectors):
                self._cache[text] = l2_normalize(np.asarray(vector, dtype=np.float32))
        return np.vstack([self._cache[text] for text in texts])


class OpenAICompatEmbedder:
    """OpenAI-compatible /embeddings endpoint.

    Verified with Qwen3.7 at
    ``https://maas.qianwenaiapi.com/compatible-mode/v1``.  The client caches
    vectors by text so a factorial run only pays for unique strings.
    """

    def __init__(
        self,
        model: str,
        base_url: str,
        api_key: str,
        dim: int = 1024,
        dimensions: int | None = None,
        timeout: float = 60.0,
    ) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.dim = dim
        self.dimensions = dimensions
        self.timeout = timeout
        self._client = None
        self._cache: dict[str, np.ndarray] = {}

    def _post(self, texts: list[str]) -> np.ndarray:
        try:
            import httpx
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise RuntimeError("pip install 'cogmem[llm]' to use API embeddings") from exc
        if self._client is None:
            self._client = httpx.Client(timeout=self.timeout)
        payload: dict[str, object] = {"model": self.model, "input": texts}
        if self.dimensions is not None:
            payload["dimensions"] = self.dimensions
        resp = self._client.post(
            f"{self.base_url}/embeddings",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json=payload,
        )
        resp.raise_for_status()
        data = resp.json()["data"]
        vecs = np.asarray([row["embedding"] for row in data], dtype=np.float32)
        self.dim = int(vecs.shape[1])
        return l2_normalize(vecs)

    def embed(self, text: str) -> np.ndarray:
        cached = self._cache.get(text)
        if cached is not None:
            return cached
        vector = self._post([text])[0]
        self._cache[text] = vector
        return vector

    def embed_many(self, texts: Sequence[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        missing = [text for text in dict.fromkeys(texts) if text not in self._cache]
        if missing:
            vectors = self._post(missing)
            for text, vector in zip(missing, vectors):
                self._cache[text] = vector
        return np.vstack([self._cache[text] for text in texts])


_LOCAL_EMBEDDERS: dict[str, SentenceTransformerEmbedder] = {}
_API_EMBEDDERS: dict[tuple[str, str, int, str], OpenAICompatEmbedder] = {}


def make_embedder(
    dim: int = 384,
    *,
    backend: str | None = None,
    model_path: str | None = None,
) -> Embedder:
    """Build the configured embedder.

    Defaults to hashing so tests are offline and reproducible.  Set
    ``COGMEM_EMBED_BACKEND=bge`` (or pass ``backend="bge"``) for the local
    Chinese sentence-transformer used in the real-embedding study.
    """

    chosen = (backend or os.getenv("COGMEM_EMBED_BACKEND", "hash")).strip().lower()
    if chosen in {"bge", "sentence", "local"}:
        path = (
            model_path
            or os.getenv("COGMEM_EMBED_MODEL_PATH", "").strip()
            or "models/bge-small-zh-v1.5"
        )
        if path not in _LOCAL_EMBEDDERS:
            _LOCAL_EMBEDDERS[path] = SentenceTransformerEmbedder(path)
        return _LOCAL_EMBEDDERS[path]
    if chosen == "qwen":
        key = (
            os.getenv("QWEN_API_KEY", "").strip()
            or os.getenv("COGMEM_EMBED_API_KEY", "").strip()
        )
        model = os.getenv("COGMEM_EMBED_MODEL", "qwen3.7-text-embedding").strip()
        base = os.getenv(
            "COGMEM_EMBED_BASE_URL",
            "https://maas.qianwenaiapi.com/compatible-mode/v1",
        ).strip()
        dimensions = int(os.getenv("COGMEM_EMBED_DIM", "1024"))
        if not key:
            raise RuntimeError("COGMEM_EMBED_BACKEND=qwen requires QWEN_API_KEY")
        cache_key = (base, model, dimensions, hashlib.sha256(key.encode()).hexdigest()[:8])
        if cache_key not in _API_EMBEDDERS:
            _API_EMBEDDERS[cache_key] = OpenAICompatEmbedder(
                model=model,
                base_url=base,
                api_key=key,
                dim=dimensions,
                dimensions=dimensions,
            )
        return _API_EMBEDDERS[cache_key]
    if chosen == "api":
        model = os.getenv("COGMEM_EMBED_MODEL", "").strip()
        key = os.getenv("COGMEM_LLM_API_KEY", "").strip()
        base = os.getenv("COGMEM_LLM_BASE_URL", "https://api.deepseek.com/v1").strip()
        dimensions = int(os.getenv("COGMEM_EMBED_DIM", "1024"))
        if model and key:
            return OpenAICompatEmbedder(
                model=model,
                base_url=base,
                api_key=key,
                dim=dimensions,
                dimensions=dimensions,
            )
        raise RuntimeError("COGMEM_EMBED_BACKEND=api requires COGMEM_EMBED_MODEL and a key")
    return HashingEmbedder(dim=dim)
