"""Evidence-only prompt supplements. No kernel or model dependency."""

import re
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from difflib import SequenceMatcher

from .dates import local_date, mentions

MODES = {
    "B": (False, False, False),
    "C": (True, False, False),
    "D": (True, True, False),
    "E": (True, False, True),
    "F": (True, True, True),
}
UNCERTAIN = re.compile(
    r"未提交|未批准|未完成|未到货|没获批|未签收|没提交|计划|预计|打算|准备|将要|可能|尚未|取消|没有|并未|没能|未能|未获|未通过|没去|如果|明天|后天|[?？]|\b(plan\w*|expect\w*|will|might|may be|would|tomorrow|not|never|cancel\w*|if|scheduled|going to)\b|n't\b",
    re.I,
)
EVENTS = [
    ("申请", r"提交|递交|提出申请|申请了|\b(?:applied|submitted|filed)\b"),
    ("获批", r"获批|批准|审批通过|\b(?:approved|approval came)\b"),
    ("下单", r"下单|订购|\b(?:ordered|purchased)\b"),
    ("收货", r"收货|签收|送达|到货|\b(?:delivered|received|arrived)\b"),
    ("开始", r"开始|开工|入职|\b(?:started|began|joined)\b"),
    ("结束", r"结束|完工|离职|\b(?:finished|ended|completed|resigned)\b"),
]
PAIRS = [
    (
        "申请",
        "获批",
        r"申请|提交|\b(?:appl\w*|submi\w*)\b",
        r"获批|批准|通过|\bapprov\w*\b",
    ),
    (
        "下单",
        "收货",
        r"下单|订购|\border\w*\b",
        r"收货|签收|送达|到货|\b(?:deliver|receiv|arriv)\w*\b",
    ),
    (
        "开始",
        "结束",
        r"开始|开工|入职|\b(?:start\w*|began|join\w*)\b",
        r"结束|完工|离职|\b(?:finish|end|complet|resign)\w*\b",
    ),
]
STOP = set(
    "what when where why how which have has did does were from with that about between long many days weeks last first since before after until time this there their project order application approval submitted started ended received yesterday today together".split()
)


@dataclass(frozen=True)
class Context:
    text: str
    trace: dict


def get(row, key, default=None):
    return (
        row.get(key, default)
        if isinstance(row, Mapping)
        else getattr(row, key, default)
    )


def matches(q, content, meta):
    """Conservative literal matches. Only explicit identities permit interval arithmetic."""
    q, content = q.casefold(), content.casefold()
    strong = set()
    entity = meta.get("entity")
    if (
        isinstance(entity, str)
        and re.fullmatch(r"[\w .-]{2,48}", entity)
        and entity.strip()
        and entity.casefold() in q
        and entity.casefold() in content
    ):
        strong.add(entity.casefold())
    for match in re.finditer(
        r"[\u4e00-\u9fff]{2,12}?(?:项目|工程|订单|课程|比赛|合同)", q
    ):
        word = match[0]
        for j in range(len(word) - 3):
            if word[j:] in content and (
                j == 0 or word[j - 1] in "的问于从在查对个次下"
            ):
                strong.add(word[j:])
                break
    # Match each word order separately so "for Project Apollo" cannot consume "Project".
    for pattern in (
        r"\bproject\s+([a-z0-9_-]+)\b",
        r"\b([a-z0-9_-]+)\s+project\b",
        r"(?<![a-z0-9])([a-z]+[-_]\d+)(?![a-z0-9])",
    ):
        for match in re.finditer(pattern, q):
            token = match[0]
            if match[1] in STOP or match[1] in {
                "for",
                "the",
                "was",
                "is",
                "to",
                "my",
                "on",
                "of",
                "in",
                "and",
                "be",
                "did",
                "get",
            }:
                continue
            if re.search(
                r"(?<![a-z0-9_-])" + re.escape(token) + r"(?![a-z0-9_-])", content
            ):
                strong.add(token)
    weak = (
        set(re.findall(r"\b[a-z]{4,}\b", q))
        & set(re.findall(r"\b[a-z]{4,}\b", content))
    ) - STOP
    for block in SequenceMatcher(
        None, q[:512], content[:2048], autojunk=False
    ).get_matching_blocks():
        for word in re.findall(
            r"[\u4e00-\u9fff]{2,}", q[block.a : block.a + block.size]
        ):
            if word not in {
                "昨天",
                "今天",
                "时间",
                "什么",
                "多少",
                "几天",
                "项目",
                "订单",
                "之前",
                "我的",
                "申请",
                "获批",
                "开始",
                "结束",
            }:
                weak.add(word)
    return strong, weak


def bridge_ids(content):
    # Shared identifiers link an already matched entity to a second session.
    # A name alone never authorizes cross-record interval arithmetic.
    return set(
        re.findall(r"(?<![a-z0-9])[a-z]+[-_]\d+(?![a-z0-9])", content.casefold())
    )


def _interval(question, rows):
    if not re.search(
        r"几天|多少天|天数|\bhow many days\b|\bdays between\b", question, re.I
    ):
        return None
    if re.search(
        r"工作日|含首尾|包含|算上|business|inclusive|weekdays", question, re.I
    ):
        return None
    pairs = [
        (a, b)
        for a, b, x, y in PAIRS
        if re.search(x, question, re.I) and re.search(y, question, re.I)
    ]
    if len(pairs) != 1:
        return None
    a, b = pairs[0]
    left = [r for r in rows if a in r["events"]]
    right = [r for r in rows if b in r["events"]]
    if len(left) != 1 or len(right) != 1:
        return None
    start, end = left[0], right[0]
    if not start["day"] or not end["day"] or start is end or end["day"] < start["day"]:
        return None
    return dict(
        start=start["ref"], end=end["ref"], days=(end["day"] - start["day"]).days
    )


def build_context(
    question,
    selected,
    *,
    question_time=None,
    metadata=None,
    timestamps=False,
    temporal=False,
    linking=False,
    budget=650,
    use_created_at=False,
):
    """Read ordered selected items, return plain text plus a non-prompt audit trace."""
    if not isinstance(budget, int) or budget < 0:
        raise ValueError("budget is a nonnegative character limit")
    trace = {"evidence": [], "links": [], "interval": None, "omitted": 0}
    if not (timestamps or temporal or linking):
        return Context("", trace)
    qdate = local_date(question_time)
    lines = []
    if timestamps and qdate:
        lines.append(f"提问日期 {qdate}")
    if temporal:
        for label, d in mentions(question, qdate):
            if d:
                lines.append(f"问题中 {label}={d}")
    bridges = defaultdict(list)
    rows = []
    groups = defaultdict(list)
    duplicates = {}
    by_id = {}
    replacements = []
    for i, item in enumerate(selected, 1):
        m = get(item, "memory", item)
        ref = f"M{i}"
        key = get(m, "id", ref)
        meta = {**(get(m, "meta") or {}), **(metadata or {}).get(key, {})}
        # First-class Kernel memory fields; external metadata still overrides.
        for field in (
            "session_id",
            "episode_id",
            "recorded_at",
            "source_role",
            "entity",
            "timezone",
        ):
            if field not in meta:
                value = get(m, field)
                if value is not None:
                    meta[field] = value
        content = get(m, "content", "")
        by_id[key] = ref
        replaced = meta.get("supersedes", get(m, "supersedes"))
        if replaced:
            replacements.append((ref, replaced))
        stamp = meta.get("recorded_at", get(m, "recorded_at"))
        if stamp is None and use_created_at:
            stamp = get(m, "created_at")
        anchor = local_date(stamp, meta.get("timezone", get(m, "timezone")))
        dates = mentions(content, anchor) if temporal else []
        uncertain = bool(UNCERTAIN.search(content))
        events = [name for name, rx in EVENTS if re.search(rx, content, re.I)]
        day = (
            dates[0][1]
            if len(dates) == 1 and not uncertain and len(events) <= 1
            else None
        )
        # Multiple explicit subjects or clauses can attach a date to the wrong event.
        masked = re.sub(
            r"(?i)\border\s+[a-z]+[-_]\d+|订单\s*[a-zA-Z]+[-_]\d+", "订单", content
        )
        if (
            len(
                [
                    x
                    for x in re.split(r"[。！？;；]|(?<=[.!?])\s+", content)
                    if x.strip()
                ]
            )
            > 1
        ):
            day = None
        if (
            len(
                re.findall(
                    r"项目|订单|工程|课程|合同|\bproject\b|[a-z]+[-_]\d+", masked, re.I
                )
            )
            > 1
        ):
            day = None
        if anchor and day and day > anchor:
            day = None
            uncertain = True
        strong, weak = matches(question, content, meta) if linking else (set(), set())
        row = dict(ref=ref, events=events, day=day, strong=strong)
        if linking:
            for code in sorted(bridge_ids(content)):
                bridges[code].append(row)
        rows.append(row)
        for token in sorted(strong | weak):
            groups[token].append(row)
        trace["evidence"].append(
            dict(
                ref=ref,
                id=key,
                recorded_at=str(anchor) if anchor else None,
                dates=[(raw, str(d) if d else None) for raw, d in dates],
                uncertain=uncertain,
            )
        )
        details = []
        if timestamps and anchor:
            details.append(f"记录于 {anchor}")
        if linking:
            for field, label in (("session_id", "会话"),):
                value = meta.get(field, get(m, field))
                if value is not None and re.fullmatch(r"[\w.-]{1,48}", str(value)):
                    details.append(f"{label} {value}")
            role_value = meta.get("role", meta.get("source_role", get(m, "role")))
            if role_value is not None and re.fullmatch(
                r"[\w.-]{1,48}", str(role_value)
            ):
                details.append(f"角色 {role_value}")
            signature = (
                content.strip(),
                anchor,
                meta.get("role", meta.get("source_role", get(m, "role"))),
            )
            if content.strip() and signature in duplicates:
                details.append(f"与 {duplicates[signature]} 文本相同")
            duplicates[signature] = ref
        if temporal:
            for raw, d in dates:
                if d:
                    details.append(f"{raw}={d}")
            if dates and uncertain:
                details.append("非确定陈述，勿据此认定发生")
        if details:
            lines.append(ref + " " + "；".join(details))
    if temporal:
        ordered = sorted((r for r in rows if r["day"]), key=lambda r: r["day"])
        if len(ordered) > 1:
            lines.append(
                "日期顺序 " + " → ".join(f"{r['ref']}({r['day']})" for r in ordered)
            )
    if linking:
        for ref, old in replacements:
            if old in by_id and ref != by_id[old]:
                lines.append(f"明确更新 {ref} 取代 {by_id[old]}，按问题所指时间核对")
        seen = set()
        strong_groups = []
        for token, group in sorted(
            groups.items(),
            key=lambda x: (x[0] not in x[1][0]["strong"], -len(x[0]), x[0]),
        ):
            refs = tuple(r["ref"] for r in group)
            if len(refs) < 2 or refs in seen:
                continue
            seen.add(refs)
            explicit = all(token in r["strong"] for r in group)
            if explicit:
                strong_groups.append(group)
            label = "同一标识" if explicit else "共同词，待核对"
            trace["links"].append(dict(token=token, refs=list(refs), explicit=explicit))
            lines.append(f"{label} {token[:48]} " + " ".join(refs))
        for code, group in bridges.items():
            linked = [r for r in group if r["strong"]]
            if len(linked) != 1 or len(group) < 2 or code in question.casefold():
                continue
            pivot = linked[0]
            refs = [r["ref"] for r in group]
            label = sorted(pivot["strong"])[0]
            lines.append(
                f"关联线索 {label} → {pivot['ref']} → {code} → "
                + " ".join(x for x in refs if x != pivot["ref"])
            )
            trace["links"].append(
                dict(token=code, refs=refs, explicit=False, via=pivot["ref"])
            )
        if temporal and len(strong_groups) == 1 and not replacements:
            interval = _interval(question, strong_groups[0])
            if interval:
                trace["interval"] = interval
                lines.append(
                    f"{interval['start']} → {interval['end']} 相隔 {interval['days']} 个自然日（日期差）"
                )
    # Keep the compact conclusion and its references ahead of verbose per-item detail.
    lines.sort(
        key=lambda line: (
            0
            if line.startswith(("明确更新", "关联线索", "同一标识"))
            else 1
            if "个自然日" in line
            else 3
            if line.startswith(("共同词", "日期顺序"))
            else 2
        )
    )
    text = ""
    for line in dict.fromkeys(lines):
        proposed = (
            text + "\n" if text else "补充索引（M 按记忆原序编号，仅供核对）\n"
        ) + line
        if len(proposed) <= budget:
            text = proposed
        else:
            trace["omitted"] += 1
    trace["interval_in_prompt"] = bool(trace["interval"] and "个自然日" in text)
    return Context(text, trace)


def for_mode(mode, question, selected, **kwargs):
    timestamps, temporal, linking = MODES[mode]
    return build_context(
        question,
        selected,
        timestamps=timestamps,
        temporal=temporal,
        linking=linking,
        **kwargs,
    )
