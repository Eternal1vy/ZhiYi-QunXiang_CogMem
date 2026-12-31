import json
rows=[json.loads(l) for l in open("outputs/real_b2_k5.jsonl",encoding="utf-8")]
for r in rows[:5]:
    print(r["qid"], "| Q:", r["question"][:50])
    print("   gold_sid:", r["gold_evidence_hit"], "| top5:", [x.split("#")[0][:14] for x in r["retrieved_ids"]])
