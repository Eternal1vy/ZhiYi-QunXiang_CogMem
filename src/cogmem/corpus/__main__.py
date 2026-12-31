"""Build a scenario corpus with a real LLM.

Example:
    $env:COGMEM_LLM_API_KEY = "..."
    $env:QWEN_API_KEY = "..."
    python -m cogmem.corpus --out data/scenario_corpus --n 10
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from ..embeddings import make_embedder
from ..llm import MockLLM, make_llm
from .export import export_corpus
from .forge import ScenarioForge, domain_plan
from .models import CorpusRecord
from .prompts import PROMPT_VERSION


def _load_existing(path: Path) -> list[CorpusRecord]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return [CorpusRecord.model_validate(item) for item in data]
    except Exception:
        return []


def _make_embedder(choice: str):
    if choice == "none":
        return None
    if choice == "qwen":
        try:
            return make_embedder(backend="qwen")
        except Exception as exc:
            print(f"[warn] Qwen embedding unavailable ({exc}); falling back to bge", file=sys.stderr)
    if choice in {"qwen", "bge"}:
        try:
            return make_embedder(backend="bge")
        except Exception as exc:
            print(f"[warn] BGE embedding unavailable ({exc}); continuing without embeddings", file=sys.stderr)
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m cogmem.corpus")
    parser.add_argument("--out", default="data/scenario_corpus")
    parser.add_argument("--n", type=int, default=10)
    parser.add_argument("--embedding", choices=("qwen", "bge", "none"), default="qwen")
    parser.add_argument("--max-attempts", type=int, default=3)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--sleep", type=float, default=0.0)
    args = parser.parse_args(argv)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    llm = make_llm(prefer_mock=False)
    if isinstance(llm, MockLLM):
        print("error: COGMEM_LLM_API_KEY is not set; refusing to write a mock corpus", file=sys.stderr)
        return 1
    embedder = _make_embedder(args.embedding)
    forge = ScenarioForge(llm, embedder=embedder, max_attempts=args.max_attempts)

    records = _load_existing(out / "scenarios.json") if args.resume else []
    existing = {record.scenario.id for record in records}
    domains = domain_plan(args.n)
    started = time.time()
    for variant, domain in enumerate(domains):
        scenario_id = f"scn_{domain}_{variant:02d}"
        if scenario_id in existing:
            print(f"[skip] {scenario_id}")
            continue
        print(f"[{variant + 1}/{len(domains)}] generating {domain} ...", flush=True)
        try:
            record = forge.build_one(domain, variant)
        except Exception as exc:
            print(f"[fail] {domain}: {type(exc).__name__}: {exc}", file=sys.stderr)
            continue
        records.append(record)
        existing.add(scenario_id)
        # Checkpoint after every scenario so an API failure does not lose work.
        (out / "checkpoint.json").write_text(
            json.dumps([r.model_dump(mode="json") for r in records], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        flags = record.audit_flags
        print(f"  -> {scenario_id} flags={flags if flags else 'none'}", flush=True)
        if args.sleep:
            time.sleep(args.sleep)

    manifest = {
        "models": {
            "generation": getattr(llm, "name", "unknown"),
            "annotation": getattr(llm, "name", "unknown"),
        },
        "prompt_version": PROMPT_VERSION,
        "count": len(records),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "elapsed_seconds": round(time.time() - started, 2),
        "domains": [record.scenario.domain for record in records],
        "embedding_backend": args.embedding,
        "embedding_dim": int(getattr(embedder, "dim", 0)) if embedder else 0,
        "human_review_status": "pending",
    }
    export_corpus(records, out, manifest=manifest)
    print(f"wrote {out}/scenarios.json, review.csv, review.md ({len(records)} scenarios)")
    print(f"elapsed {manifest['elapsed_seconds']}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
