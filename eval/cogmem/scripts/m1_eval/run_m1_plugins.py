"""M1 + 单个插件，在 LongMemEval 60 题上逐个加（k=10，时间口径已修正）。"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_m1 as M  # noqa: E402
import run as R  # noqa: E402
from cogmem.clock import ManualClock  # noqa: E402
from cogmem.core import CoreConfig  # noqa: E402
from cogmem.kernel import Kernel, PluginManifest, PluginRegistry  # noqa: E402
from cogmem.llm import MockLLM  # noqa: E402
from cogmem.memory.store import SQLiteStore  # noqa: E402
from cogmem.personas import make_profile  # noqa: E402

EMB_KIND = (os.environ.get("M1_EMBED", "local") or "local").lower()
_SUFFIX = "" if EMB_KIND == "local" else f"_{EMB_KIND}"


def retry(fn, attempts=4, wait=2.0):
    last = None
    for i in range(attempts):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001
            last = e
            print(f"  retry {i+1}/{attempts}: {type(e).__name__}: {e}", flush=True)
            time.sleep(wait * (i + 1))
    raise last


def build_kernel(item, emb, variant):
    p = make_profile("balanced")
    store = SQLiteStore(":memory:")
    kwargs = dict(store=store, embedder=emb, llm=MockLLM(),
                  clock=ManualClock(M.START), agent_id=f"m1-{variant}-{item['qid']}")
    if variant == "mr":
        from plugins.motivated_reasoning.extension import bundle
        cfg = CoreConfig().to_app_config()
        return Kernel(p.personality, **kwargs, **bundle(cfg, seed=0)), store, True
    reg = PluginRegistry()
    if variant == "sr":
        from plugins.suppression_rebound.plugin import MANIFEST, SuppressionReboundPlugin
        reg.register(MANIFEST, SuppressionReboundPlugin())
    elif variant == "si":
        from plugins.social_influence.plugin import register
        register(reg)
    elif variant == "peak_end":
        from cogmem.kernel.examples import PeakEndPlugin
        reg.register(
            PluginManifest(name="peak_end_example", hooks=("post_episode",), state_namespace="peak_end"),
            PeakEndPlugin(),
        )
    elif variant == "rumination":
        from cogmem.kernel.examples import RuminationPlugin
        reg.register(
            PluginManifest(name="rumination_example", hooks=("post_retrieval", "post_turn"),
                           state_namespace="rumination"),
            RuminationPlugin(),
        )
    else:
        raise ValueError(variant)
    return (Kernel(p.personality, core_config=CoreConfig(), plugin_registry=reg,
                   seed=0, **kwargs),
            store, False)


def ingest_variant(item, emb, variant):
    k, store, is_mr = build_kernel(item, emb, variant)
    from retrieve import chunk_sessions
    chunks = chunk_sessions(item["sessions"])
    emb.precompute([c["text"] for c in chunks])
    mem_to_chunk = {}
    for c in chunks:
        dt = M.parse_date(c["date"])
        reply = k.step(c["text"], now=dt) if dt else k.step(c["text"])
        mem_to_chunk[reply.meta["memory_id"]] = c
    if variant == "peak_end":
        k.end_episode()
    return k, mem_to_chunk


def main():
    variant = sys.argv[1]
    items = R.stratified(M.D.iter_items(M.B1B2 / "data" / "longmemeval_s_cleaned.json"), per_type=10)
    print("variant", variant, "n", len(items), flush=True)
    emb = M.make_embedder(EMB_KIND)
    answer_model = M.get_model("auto")
    out_path = M.OUT / f"m1_{variant}_60{_SUFFIX}.jsonl"
    done = set()
    if out_path.exists():
        done = {json.loads(line)["qid"] for line in out_path.read_text(encoding="utf-8").splitlines()
                if line.strip()}
    print("done", len(done), flush=True)
    rows = []
    with out_path.open("a", encoding="utf-8") as f:
        for i, item in enumerate(items, 1):
            if item["qid"] in done:
                continue
            t0 = time.time()
            k, mem_to_chunk = retry(lambda: ingest_variant(item, emb, variant))
            row = retry(lambda: M.run_condition(item, k, mem_to_chunk, emb, answer_model, 10))
            row["variant"] = variant
            rows.append(row)
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
            k.store.close()
            print(f"[{i}/{len(items)}] {item['qid']} {item['qtype']} "
                  f"{row['judge_result']} {time.time()-t0:.1f}s", flush=True)
    print("wrote", out_path, "new", len(rows), flush=True)


if __name__ == "__main__":
    main()
