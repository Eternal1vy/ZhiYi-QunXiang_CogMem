import json
def load(p): return [json.loads(l) for l in open(p,encoding="utf-8") if l.strip()]
rows = load("outputs/qa_b2_k10.jsonl") + load("outputs/qa_b1_60k.jsonl")
def norm(s): 
    import re; return re.sub(r"\s+"," ",re.sub(r"[^a-z0-9 ]"," ",s.lower())).strip()
risky_correct = [r for r in rows if r["judge_result"]=="CORRECT" and len(r["answer"])>40]
risky_wrong = [r for r in rows if r["judge_result"]=="WRONG" and norm(r["gold"]) and norm(r["gold"]) in norm(r["answer"])]
print("判对但回答很长（判分可能过宽）：", len(risky_correct))
for r in risky_correct[:5]: print("  ", r["condition"], r["qid"], "|", r["answer"][:120].replace("\n"," "))
print("\n判错但金标出现在回答里（判分可能过严）：", len(risky_wrong))
for r in risky_wrong[:5]: print("  ", r["condition"], r["qid"], "|", r["answer"][:120].replace("\n"," "))
print("\n两条件判对/判错总数：")
for c in ("B2","B1"):
    sub=[r for r in rows if r["condition"]==c]
    print(f"  {c}: 对 {sum(r['judge_result']=='CORRECT' for r in sub)}/{len(sub)}")
