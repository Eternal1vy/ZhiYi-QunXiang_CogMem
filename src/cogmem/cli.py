"""CogMem command line interface."""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

from . import __version__
from .agent import CognitiveAgent
from .clock import ManualClock
from .config import load_config
from .experiments.dose_affect_runner import run_dose_affect_all
from .experiments.embedding_runner import run_embedding_compare_all
from .experiments.rehearsal_runner import run_rehearsal_all
from .experiments.robustness_runner import run_robustness_all
from .experiments.runner import run_all
from .experiments.schema_stress_runner import run_schema_stress_all
from .experiments.spacing_runner import run_spacing_all
from .experiments.weight_runner import run_weight_all
from .llm import make_llm
from .memory.store import SQLiteStore
from .personas import make_profile
from .types import Affect


def _utf8_stdout() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, OSError):
        pass


def doctor() -> int:
    checks = {
        "numpy": "numpy",
        "pydantic": "pydantic",
        "networkx": "networkx",
        "matplotlib (optional)": "matplotlib",
        "httpx (optional)": "httpx",
    }
    print(f"cogmem {__version__}")
    for label, module in checks.items():
        print(f"  {label:24s} {'ok' if importlib.util.find_spec(module) else 'missing'}")
    try:
        cfg = load_config()
        print(f"  config                  ok (seed={cfg.seed}, embed_dim={cfg.embed_dim})")
        print(f"  trace mode              {cfg.trace.mode}")
        print(f"  default db              {cfg.db_path}")
    except Exception as exc:  # pragma: no cover - diagnostic path
        print(f"  config                  FAILED: {exc}")
        return 1
    return 0


def demo(*, use_llm: bool = False) -> int:
    _utf8_stdout()
    cfg = load_config()
    profile = make_profile("neurotic")
    agent = CognitiveAgent(
        profile.personality,
        store=SQLiteStore(":memory:"),
        config=cfg,
        llm=make_llm(prefer_mock=not use_llm),
        clock=ManualClock(),
        affect_cfg=profile.affect,
        retrieval_cfg=profile.retrieval,
        seed=cfg.seed,
    )
    turns = [
        (
            "周一例会，我熬了几个通宵的方案被主管当众否决。最信任的同事坐在旁边，"
            "一句话也没替我说。那一刻我觉得被背叛了。",
            "周一例会",
            Affect(valence=-0.85, arousal=0.75, uncertainty=0.65),
        ),
        (
            "周五团建，大家一起去吃饭。我讲了个笑话，居然有人笑了。",
            "团建",
            Affect(valence=0.45, arousal=0.40, uncertainty=0.20),
        ),
        (
            "又到周一例会。主管问谁愿意先讲新方案，我忽然有点走神。",
            "周一例会",
            Affect(valence=-0.10, arousal=0.40, uncertainty=0.55),
        ),
    ]
    for idx, (text, scene, affect) in enumerate(turns, start=1):
        reply = agent.chat(text, scene=scene, observed_affect=affect)
        print(f"\n[turn {idx}] user: {text}")
        print(f"[affect] {reply.affect.label}  V={reply.affect.valence:+.2f} "
              f"A={reply.affect.arousal:.2f} U={reply.affect.uncertainty:.2f}  "
              f"temp={reply.temperature:.2f}  system={reply.system}")
        if reply.retrieved_ids:
            print(f"[recall] {len(reply.retrieved_ids)} memories; "
                  f"top={reply.retrieved_ids[0]}")
        else:
            print("[recall] none (cold start)")
        print(f"[assistant] {reply.text}")
    print("\n[state]", json.dumps(agent.summary(), ensure_ascii=False, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cogmem", description="Cognitive memory agent lab")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("doctor", help="check optional dependencies and config")
    demo_parser = sub.add_parser("demo", help="run a short scripted conversation")
    demo_parser.add_argument("--llm", action="store_true", help="use the configured real LLM")

    exp = sub.add_parser("exp", help="run experiments")
    exp.add_argument(
        "experiment",
        choices=(
            "all",
            "flashback",
            "ablation",
            "calibration",
            "robustness",
            "retention",
            "rehearsal",
            "embedding",
            "spacing",
            "weights",
            "dose-affect",
            "schema",
        ),
        nargs="?",
        default="all",
    )
    exp.add_argument("--mock", action="store_true", help="use the deterministic mock LLM")
    exp.add_argument("--out", default="runs/mvp")
    exp.add_argument("--seeds", type=int, default=16)

    args = parser.parse_args(argv)
    if args.command == "doctor":
        return doctor()
    if args.command == "demo":
        return demo(use_llm=args.llm)
    if args.command == "exp":
        if args.experiment == "robustness":
            result = run_robustness_all(Path(args.out), seeds=max(2, args.seeds))
        elif args.experiment == "retention":
            result = run_robustness_all(
                Path(args.out),
                seeds=max(2, args.seeds),
                silent_fillers=True,
            )
        elif args.experiment == "rehearsal":
            result = run_rehearsal_all(Path(args.out), seeds=max(2, args.seeds))
        elif args.experiment == "embedding":
            result = run_embedding_compare_all(Path(args.out), seeds=max(2, args.seeds))
        elif args.experiment == "spacing":
            result = run_spacing_all(Path(args.out), seeds=max(2, args.seeds))
        elif args.experiment == "weights":
            result = run_weight_all(Path(args.out), seeds=max(2, args.seeds))
        elif args.experiment == "dose-affect":
            result = run_dose_affect_all(Path(args.out), seeds=max(2, args.seeds))
        elif args.experiment == "schema":
            result = run_schema_stress_all(Path(args.out), seeds=max(2, args.seeds))
        else:
            result = run_all(Path(args.out), seeds=max(2, args.seeds))
        print(f"wrote {args.out}/results.json")
        print(f"wrote {args.out}/summary.md")
        print(f"runs: {result['meta']['n_runs']}")
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
