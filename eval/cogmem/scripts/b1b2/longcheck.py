import json
def load(p): return [json.loads(l) for l in open(p,encoding="utf-8") if l.strip()]
rows = load("outputs/qa_b2_k10.jsonl") + load("outputs/qa_b1_60k.jsonl")
long_correct = [r for r in rows if r["judge_result"]=="CORRECT" and len(r["answer"])>40]
for r in long_correct:
    print(f"\n=== {r['condition']} {r['qid']} | {r['qtype']}")
    print("Q:", r["question"])
    print("GOLD:", r["gold"])
    print("FULL:", r["answer"].replace("\n"," "))
