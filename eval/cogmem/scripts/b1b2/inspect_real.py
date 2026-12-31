import json
p = r"data/longmemeval_s_cleaned.json"
with open(p, encoding="utf-8") as f:
    buf = f.read(20_000_000)
d = json.JSONDecoder()
i = buf.index("{")
obj, end = d.raw_decode(buf[i:])
print("首条字段：")
for k, v in obj.items():
    print(f"  {k:24} {type(v).__name__:6} {str(v)[:80]}")
print()
hs = obj.get("haystack_sessions") or []
if hs:
    print("haystack_sessions: 段数 =", len(hs), "| 第一段轮数 =", len(hs[0]))
    print("  首条:", json.dumps(hs[0][0], ensure_ascii=False)[:160])
print("answer_session_ids:", obj.get("answer_session_ids"))
print("haystack_session_ids[:3]:", (obj.get("haystack_session_ids") or [])[:3])
print("question_type:", obj.get("question_type"))
