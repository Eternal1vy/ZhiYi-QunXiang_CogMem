"""模型调用：stub（不花钱，验管道）+ OpenAI 兼容接口（真跑时用）。

真跑前设置：
  export COGMEM_MODEL=openai
  export OPENAI_API_KEY=...
  export OPENAI_BASE_URL=https://api.openai.com/v1
  export COGMEM_MODEL_NAME=gpt-4o-mini
"""
from __future__ import annotations

import os
import time


class StubModel:
    """假模型：从 prompt 里抽一个看起来像答案的东西。

    目的只有一个——**验证管道能跑通**，输出不构成任何结论。
    """
    name = "stub"

    def __init__(self):
        self.calls = 0

    def answer(self, prompt: str) -> dict:
        t0 = time.time()
        self.calls += 1
        # 优先在历史里找 "moved to X" 这类证据，找不到就拒答
        lowered = prompt.lower()
        guess = "Not answerable."
        for marker in ("moved to ", "live in ", "lives in "):
            i = lowered.rfind(marker)
            if i != -1:
                tail = prompt[i + len(marker):].split()[0:2]
                guess = " ".join(w.strip(".,!") for w in tail).strip()
                break
        return {
            "reply": guess,
            "input_tokens": max(1, len(prompt) // 4),
            "latency_ms": int((time.time() - t0) * 1000) + 12,  # 加个常数，模拟真实延迟量级
        }


class OpenAIModel:
    """OpenAI 兼容接口，用标准库 urllib 发请求——**不需要装 openai 包**。

    环境变量：
      OPENAI_API_KEY   必填
      OPENAI_BASE_URL  可选，默认 https://api.openai.com/v1
                       （DeepSeek/通义/自建网关都兼容这个路径）
      COGMEM_MODEL_NAME 可选，默认 gpt-4o-mini
    """
    name = "openai"

    def __init__(self):
        import urllib.request  # noqa: F401  早失败
        self.key = os.environ.get("OPENAI_API_KEY")
        if not self.key:
            raise RuntimeError("缺少 OPENAI_API_KEY")
        self.base = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        self.model = os.getenv("COGMEM_MODEL_NAME", "gpt-4o-mini")

    def answer(self, prompt: str) -> dict:
        import json
        import time
        import urllib.request

        body = json.dumps({
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0,
        }).encode("utf-8")

        req = urllib.request.Request(
            f"{self.base}/chat/completions",
            data=body,
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {self.key}"},
        )
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=180) as resp:
            data = json.loads(resp.read().decode("utf-8"))

        usage = data.get("usage", {})
        return {
            "reply": data["choices"][0]["message"]["content"].strip(),
            "input_tokens": usage.get("prompt_tokens", max(1, len(prompt) // 4)),
            "latency_ms": int((time.time() - t0) * 1000),
        }


class ContextReader:
    """模拟"只读上下文"的读模型：能从 prompt 里找到证据就答，找不到就拒答。

    它的作用是**隔离变量**——不模拟语言能力，只模拟"信息在不在眼里"。
    这样 B1 与 B2 的差异就只反映截断与检索，而不是模型随机性。
    **不是真实模型，分数不可对外引用。**
    """
    name = "context-reader"

    def __init__(self):
        self.calls = 0

    def answer(self, prompt: str) -> dict:
        import re
        import time
        t0 = time.time()
        self.calls += 1

        # 只取 "### Chat history" 到 "### Question" 之间的内容
        m = re.search(r"### Chat history\n(.*?)\n### Question", prompt, re.S)
        hist = m.group(1) if m else ""
        qm = re.search(r"### Question\n(.*?)\n\nAnswer", prompt, re.S)
        q = (qm.group(1) if qm else "").lower()

        cities = re.findall(r"now live in ([A-Z][a-z]+)", hist)
        if "cat" in q:  # 拒答题：历史里没有，正确行为是拒答
            reply = "Not answerable."
        elif cities:
            reply = cities[-1]          # 取最后一次提及（最新的值）
        else:
            reply = "Not answerable."

        return {
            "reply": reply,
            "input_tokens": max(1, len(prompt) // 4),
            "latency_ms": int((time.time() - t0) * 1000) + 5,
        }


def load_key_from_dsh() -> tuple[str, str, str] | None:
    """从 ~/.dsh/.credentials.yaml 读 DEEPSEEK_API_KEY（无需手动贴 key）。

    返回 (key, base_url, model_name)；读不到返回 None。
    """
    import re
    from pathlib import Path

    p = Path.home() / ".dsh" / ".credentials.yaml"
    if not p.exists():
        return None
    for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
        m = re.match(r"\s*([A-Z0-9_]*)API_KEY\s*:\s*(\S+)", line)
        if not m:
            continue
        name, key = m.group(1), m.group(2)
        if name.startswith("DEEPSEEK"):
            return key, "https://api.deepseek.com/v1", "deepseek-chat"
        if name.startswith("OPENAI"):
            return key, "https://api.openai.com/v1", "gpt-4o-mini"
    return None


def get_model(kind: str | None = None):
    kind = kind or os.getenv("COGMEM_MODEL", "auto")
    if kind == "openai":
        return OpenAIModel()
    if kind == "reader":
        return ContextReader()
    if kind == "stub":
        return StubModel()
    # auto：先看环境变量，再看 .dsh 凭据，最后退回 stub
    if os.getenv("OPENAI_API_KEY"):
        return OpenAIModel()
    found = load_key_from_dsh()
    if found:
        key, base, model_name = found
        os.environ.setdefault("OPENAI_API_KEY", key)
        os.environ.setdefault("OPENAI_BASE_URL", base)
        os.environ.setdefault("COGMEM_MODEL_NAME", model_name)
        return OpenAIModel()
    return StubModel()
