"""LLM boundary.

The agent only needs two operations from a model: a free-form reply and a JSON
proposal.  Keeping this boundary tiny makes the deterministic engines testable
without a network and makes a real API a drop-in replacement.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Protocol


class LLMClient(Protocol):
    name: str

    def complete(
        self,
        *,
        system: str,
        user: str,
        temperature: float = 0.7,
        max_tokens: int = 500,
    ) -> str: ...

    def complete_json(
        self,
        *,
        system: str,
        user: str,
        temperature: float = 0.3,
        max_tokens: int = 500,
    ) -> dict[str, Any]: ...


class MockLLM:
    """Deterministic, offline stand-in used by every test and default demo."""

    name = "mock"

    def complete(
        self,
        *,
        system: str,
        user: str,
        temperature: float = 0.7,
        max_tokens: int = 500,
    ) -> str:
        memories = re.findall(r"\[记忆 \d+\][^\n]*?内容=(.+)", user)
        state = re.search(r"当前内在状态：(.+)", user)
        label = re.search(r"当前内在状态：.*?（(.+?)）", user)
        state_line = label.group(1).strip() if label else (
            state.group(1).strip() if state else "有点复杂"
        )
        if "JSON" in system or "json" in user.lower():
            return json.dumps(
                {
                    "one_line": "这件事让我有点在意，我想再想一想。",
                    "felt_sense": "一种还没完全说清楚的感觉。",
                },
                ensure_ascii=False,
            )
        if memories:
            first = memories[0].strip()[:48]
            return (
                f"你这么说，我想起之前那件事：{first}。"
                f"现在我心里是「{state_line}」的感觉。"
                "我不想假装已经放下了，但也不想让过去替我把话说完。"
            )
        return (
            f"我听见了。现在我心里是「{state_line}」的感觉。"
            "我想先确认一下：你最在意的是哪一部分？"
        )

    def complete_json(
        self,
        *,
        system: str,
        user: str,
        temperature: float = 0.3,
        max_tokens: int = 500,
    ) -> dict[str, Any]:
        raw = self.complete(
            system=system, user=user, temperature=temperature, max_tokens=max_tokens
        )
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {}


class OpenAICompatClient:
    """Minimal OpenAI-compatible chat client (DeepSeek, Qwen, vLLM, ...)."""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        timeout: float = 90.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.name = model
        self._client = None

    def _client_or_create(self):
        if self._client is None:
            try:
                import httpx
            except ImportError as exc:  # pragma: no cover - optional dependency
                raise RuntimeError("pip install 'cogmem[llm]' to use a real model") from exc
            self._client = httpx.Client(timeout=self.timeout)
        return self._client

    def complete(
        self,
        *,
        system: str,
        user: str,
        temperature: float = 0.7,
        max_tokens: int = 500,
    ) -> str:
        client = self._client_or_create()
        response = client.post(
            f"{self.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "temperature": round(float(temperature), 3),
                "max_tokens": int(max_tokens),
            },
        )
        response.raise_for_status()
        data = response.json()
        return str(data["choices"][0]["message"]["content"]).strip()

    def complete_json(
        self,
        *,
        system: str,
        user: str,
        temperature: float = 0.3,
        max_tokens: int = 500,
    ) -> dict[str, Any]:
        raw = self.complete(
            system=system, user=user, temperature=temperature, max_tokens=max_tokens
        )
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip())
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start == -1 or end == -1:
            return {}
        try:
            parsed = json.loads(cleaned[start : end + 1])
        except json.JSONDecodeError:
            return {}
        return parsed if isinstance(parsed, dict) else {}


def make_llm(*, prefer_mock: bool = True) -> LLMClient:
    """Create a real client only when explicitly requested and configured."""

    if prefer_mock:
        return MockLLM()
    key = os.getenv("COGMEM_LLM_API_KEY", "").strip()
    base = os.getenv("COGMEM_LLM_BASE_URL", "https://api.deepseek.com/v1").strip()
    model = os.getenv("COGMEM_LLM_MODEL", "deepseek-flash").strip()
    if not key:
        return MockLLM()
    return OpenAICompatClient(base_url=base, api_key=key, model=model)
