import json, random
def load(p): return [json.loads(l) for l in open(p,encoding="utf-8") if l.strip()]
rows = load("outputs/qa_b2_k10.jsonl") + load("outputs/qa_b1_60k.jsonl")
rng = random.Random(2026)
picked = []
for cond in ("B2","B1"):
    sub = [r for r in rows if r["condition"]==cond]
    picked += rng.sample(sub, 4)
for i,r in enumerate(picked,1):
    print(f"\n===== #{i} {r['condition']} | {r['qtype']} | {r['qid']}")
    print("Q:", r["question"])
    print("GOLD:", r["gold"])
    print("MODEL:", r["answer"][:400].replace("\n"," "))
    print("LLM_JUDGE:", r["judge_result"], "|", r["judge_reason"])
