"""Small real-DeepSeek pilot (not the factorial experiment).

The factorial studies use a deterministic Mock LLM so mechanism comparisons are
not confounded by generation variance.  This pilot verifies the real API path:
DeepSeek chat + local BGE retrieval, with all numbers still produced by the
deterministic engines.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

from ..agent import CognitiveAgent
from ..clock import ManualClock
from ..config import load_config
from ..embeddings import make_embedder
from ..llm import MockLLM, make_llm
from ..memory.store import SQLiteStore
from ..personas import make_profile
from ..types import Affect


def run_deepseek_pilot(out_dir: str | Path = "runs/deepseek_pilot") -> dict[str, Any]:
    if not os.getenv("COGMEM_LLM_API_KEY", "").strip():
        raise RuntimeError("COGMEM_LLM_API_KEY is not set")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    cfg = load_config()
    llm = make_llm(prefer_mock=False)
    if isinstance(llm, MockLLM):
        raise RuntimeError("real DeepSeek client was not created")
    profile = make_profile("neurotic")
    agent = CognitiveAgent(
        profile.personality,
        store=SQLiteStore(":memory:"),
        config=cfg,
        llm=llm,
        embedder=make_embedder(backend="qwen"),
        clock=ManualClock(),
        affect_cfg=profile.affect,
        retrieval_cfg=profile.retrieval,
        seed=1,
    )
    turns = [
        (
            "周一例会，我熬了几个通宵的方案被主管当众否决。最信任的同事坐在旁边，"
            "一句话也没替我说。那一刻我觉得被背叛了。",
            "周一例会",
            Affect(valence=-0.85, arousal=0.75, uncertainty=0.65),
        ),
        (
            "又到周一例会。讨论新方案时，主管问谁愿意先讲。我忽然有点走神。",
            "周一例会",
            Affect(valence=-0.10, arousal=0.40, uncertainty=0.55),
        ),
    ]
    records = []
    started = time.time()
    for text, scene, affect in turns:
        reply = agent.chat(text, scene=scene, observed_affect=affect)
        records.append(
            {
                "text": reply.text,
                "model": reply.model,
                "affect": reply.affect.model_dump(),
                "retrieved_ids": reply.retrieved_ids,
                "temperature": reply.temperature,
                "system": reply.system,
            }
        )
    result = {
        "model": getattr(llm, "name", "unknown"),
        "elapsed_seconds": round(time.time() - started, 3),
        "embedding_dim": int(getattr(agent.embedder, "dim", 0)),
        "turns": records,
        "summary": agent.summary(),
    }
    (out / "pilot.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (out / "pilot.md").write_text(
        "# DeepSeek pilot\n\n"
        f"- model: `{result['model']}`\n"
        f"- embedding dim: {result['embedding_dim']}\n"
        f"- elapsed: {result['elapsed_seconds']}s\n\n"
        + "\n\n".join(
            f"## Turn {i}\n\n{record['text']}" for i, record in enumerate(records, start=1)
        ),
        encoding="utf-8",
    )
    return result
