import json
rows=[json.loads(l) for l in open("outputs/ksweep/k10.jsonl",encoding="utf-8")]
ms=[r for r in rows if r["qtype"] in ("multi-session","temporal-reasoning")]
for r in ms:
    print(f"{r['qtype'][:9]:10} {r['qid'][:12]:13} gold_hit={r['gold_hit']:7} k={r['k']:2} {r['judge']}")
