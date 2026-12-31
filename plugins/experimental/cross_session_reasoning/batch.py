"""Prepare prompt supplements for frozen retrieval outputs. No LLM or kernel required."""

import argparse
import json
from pathlib import Path

from .context import MODES, for_mode


def prepare(sample, modes, budget):
    q = sample["question"]
    rows = sample["selected"]
    if not isinstance(q, str) or not isinstance(rows, list):
        raise ValueError("Expected string question and list selected")
    if any(
        not isinstance(row, dict) or not isinstance(row.get("content"), str)
        for row in rows
    ):
        raise ValueError("Each selected item needs content")
    ids = [row.get("id", f"M{i}") for i, row in enumerate(rows, 1)]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate memory IDs")
    for mode in modes:
        result = for_mode(
            mode,
            q,
            rows,
            question_time=sample.get("question_time"),
            metadata=sample.get("metadata"),
            budget=budget,
        )
        yield dict(
            question_id=sample["question_id"],
            mode=mode,
            selected_ids=ids,
            supplement=result.text,
            characters=len(result.text),
            diagnostics=result.trace,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--modes", default="BCDEF")
    parser.add_argument("--budget", type=int, default=650)
    args = parser.parse_args()
    if (
        not args.modes
        or not set(args.modes) <= set(MODES)
        or len(set(args.modes)) != len(args.modes)
    ):
        parser.error("Use each letter from BCDEF at most once")
    if args.output.exists():
        parser.error("Choose a new output path")
    count = 0
    with (
        args.source.open(encoding="utf-8-sig") as source,
        args.output.open("x", encoding="utf8") as out,
    ):
        for n, line in enumerate(source, 1):
            if not line.strip():
                continue
            try:
                for row in prepare(json.loads(line), args.modes, args.budget):
                    out.write(json.dumps(row, ensure_ascii=False) + "\n")
                    count += 1
            except (ValueError, KeyError, TypeError) as exc:
                raise ValueError(
                    f"Check line {n}. Output may be partial: {exc}"
                ) from exc
    print(f"{count} supplements written to {args.output}")


if __name__ == "__main__":
    main()
