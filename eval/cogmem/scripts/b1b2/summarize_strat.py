import json, statistics
files = [("B1 200k","outputs/s_b1_200k.jsonl"),("B1 32k","outputs/s_b1_32k.jsonl"),
         ("B1 8k","outputs/s_b1_8k.jsonl"),("B2 k=1","outputs/s_b2_k1.jsonl"),
         ("B2 k=5","outputs/s_b2_k5.jsonl"),("B2 k=10","outputs/s_b2_k10.jsonl")]
for name, f in files:
    rows = [json.loads(l) for l in open(f, encoding="utf-8")]
    hit = sum(r["gold_evidence_hit"] == "yes" for r in rows)
    tok = statistics.mean(r["input_tokens"] for r in rows)
    tr = sum(r["truncated"] for r in rows)
    print(f"{name:9} {hit:>2}/{len(rows)}   {tok:>8.0f} tokens   truncated={tr}")
