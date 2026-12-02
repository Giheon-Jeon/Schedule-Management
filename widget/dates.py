"""날짜 도우미 — 주 시작 · 'YYYY-MM-DD' · '11/29 (일)' · 연도 없는 'M/D' 해석"""
import re
import datetime as dt

from .config import WEEKDAYS_KR

_RE_MD = re.compile(r"(\d{1,2})\s*[/.\-]\s*(\d{1,2})")


def monday_of(date):
    return date - dt.timedelta(days=date.weekday())


def iso(date):
    return date.strftime("%Y-%m-%d")


def from_iso(s):
    try:
        return dt.date.fromisoformat(s)
    except (TypeError, ValueError):
        return None


def md(d):
    """11/29 (일)"""
    return f"{d.month}/{d.day} ({WEEKDAYS_KR[d.weekday()]})"


def weekdays_text(weekdays):
    """[1, 3] → '화목'"""
    return "".join(WEEKDAYS_KR[i] for i in weekdays)


def make_date(mm, dd, today=None):
    """연도 없는 월/일 → 오늘과 가까운 날짜 (반년 전 ~ 반년 뒤). 없는 날짜면 None"""
    today = today or dt.date.today()
    for y in (today.year, today.year + 1, today.year - 1):
        try:
            d = dt.date(y, mm, dd)
        except ValueError:
            return None
        if -180 <= (d - today).days <= 185:
            return d
    return dt.date(today.year, mm, dd)


def parse_md(text):
    """'12/5' · '12.5' · '12-5' 가 들어 있는 글 → 날짜 (없거나 틀리면 None)"""
    m = _RE_MD.search(text or "")
    return make_date(int(m.group(1)), int(m.group(2))) if m else None
