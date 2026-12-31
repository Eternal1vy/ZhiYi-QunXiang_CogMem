"""Calendar-day helpers. The caller supplies the historical local date."""

import re
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

MONTHS = (
    "january february march april may june july august september october november december"
).split()
MONTH = "|".join(m[:3] + "(?:" + m[3:] + ")?" for m in MONTHS)
ABS = rf"(?<!\d)\d{{4}}[-/年]\d{{1,2}}[-/月]\d{{1,2}}日?(?!\d)|\b(?:{MONTH})\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+\d{{4}}\b"
NUM = {
    "一": 1,
    "两": 2,
    "二": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
    "十": 10,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
}
REL = {
    "今天": 0,
    "昨天": -1,
    "前天": -2,
    "明天": 1,
    "后天": 2,
    "today": 0,
    "yesterday": -1,
    "the day before yesterday": -2,
    "tomorrow": 1,
    "the day after tomorrow": 2,
}
TOKEN = re.compile(
    rf"(?P<absolute>{ABS})|(?P<weekday>上周[一二三四五六日天]|\blast (?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b)|(?P<offset>(?<![零一两二三四五六七八九十\d.])(?:\d{{1,4}}|[一两二三四五六七八九十])(?:天|周)[前后]|(?<![\w.])(?:\d{{1,4}}|one|two|three|four|five|six|seven|eight|nine|ten) (?:days?|weeks?) ago\b)|(?P<relative>今天|昨天|前天|明天|后天|\b(?:the day before yesterday|the day after tomorrow|today|yesterday|tomorrow)\b)",
    re.I,
)


def local_date(raw, zone=None):
    """Preserve civil date. Never substitute machine time on parse failure."""
    if isinstance(raw, datetime):
        dt = raw
    elif isinstance(raw, date):
        return raw
    elif isinstance(raw, str):
        value = raw.strip()
        # LongMemEval style 2023/05/30 (Tue) 14:30
        match = re.fullmatch(
            r"(\d{4})[-/年](\d{1,2})[-/月](\d{1,2})日?(?:\s*\([A-Za-z]+\))?(?:\s+\d{1,2}:\d{2}(?::\d{2})?)?",
            value,
        )
        try:
            if match:
                return date(*map(int, match.groups()))
            dt = datetime.fromisoformat(value)
        except ValueError:
            return None
    else:
        return None
    if zone and dt.tzinfo:
        try:
            offset = re.fullmatch(r"([+-])(\d{2}):(\d{2})", zone)
            if offset:
                delta = timedelta(hours=int(offset[2]), minutes=int(offset[3]))
                tz = timezone(delta if offset[1] == "+" else -delta)
            else:
                tz = ZoneInfo(zone)
            dt = dt.astimezone(tz)
        except (ZoneInfoNotFoundError, ValueError, OverflowError):
            return None
    return dt.date()


def resolve(match, anchor):
    s = match[0].lower()
    if match.lastgroup == "absolute":
        if s[0].isdigit():
            return local_date(s)
        day, year = map(int, re.findall(r"\d+", s))
        return date(
            year, next(i for i, m in enumerate(MONTHS, 1) if m.startswith(s[:3])), day
        )
    if not anchor:
        return None
    if match.lastgroup == "relative":
        offset = REL[s]
    elif match.lastgroup == "weekday":
        names = "monday tuesday wednesday thursday friday saturday sunday".split()
        weekday = (
            names.index(s.split()[1])
            if s.startswith("last")
            else "一二三四五六日".index(s[-1].replace("天", "日"))
        )
        offset = (
            weekday - anchor.weekday() - 7
            if s.startswith("上周")
            else -((anchor.weekday() - weekday) % 7 or 7)
        )
    else:
        n = re.match(r"\d+|[a-z]+|.", s)[0]
        offset = (int(n) if n.isdigit() else NUM[n]) * (
            7 if "周" in s or "week" in s else 1
        )
        if not s.endswith("后"):
            offset = -offset
    return anchor + timedelta(days=offset)


def mentions(text, anchor):
    result = []
    for match in TOKEN.finditer(text):
        try:
            day = resolve(match, anchor)
        except (ValueError, OverflowError):
            day = None
        result.append((match[0], day))
    return result
