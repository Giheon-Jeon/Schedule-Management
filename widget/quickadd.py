"""빠른 추가 — 입력줄에 쓴 한 줄을 일정으로 해석

  과제 제출              → 오늘
  내일 과제 / 모레 영화   → 내일 / 모레
  금 동아리 회의          → 이번 주 금요일 (이미 지났으면 다음 주)
  내일 14시 면접          → 내일 · 14:00 (시간은 글에 그대로 두고 화면에서 따로 표시 — clock.py)
  다음주 월 발표 준비     → 다음 주 월요일
  12/5 영화              → 12월 5일
  보고서 ~12/5           → 12월 5일 마감 (D-day 표시)
  알고리즘 문제 **        → 중요 표시
  헬스 #운동              → 카테고리 '운동' (없으면 새로 만듦)
  매주 화목 헬스          → 매주 화 · 목 반복

날짜를 나타내는 말(오늘 · 내일 · 요일 · 12/5 · 다음주 · 매주)은 맨 앞에 쓸 때만 날짜로 본다
('매출 월말 정리' 처럼 글 중간의 말은 그대로 둠). ~12/5 · ** · #카테고리 는 어디에 써도 된다.
"""
import re
import datetime as dt

from .config import WEEKDAY_IDX
from .dates import monday_of, make_date

RELATIVE = {"오늘": 0, "내일": 1, "모레": 2}
_RE_MD = re.compile(r"^(\d{1,2})\s*[/.]\s*(\d{1,2})$")
_RE_DUE = re.compile(r"~\s*(\d{1,2})\s*[/.]\s*(\d{1,2})")
_RE_CAT = re.compile(r"(?:^|\s)#(\S+)")
_RE_WEEKDAY = re.compile(r"^([월화수목금토일])(?:요일)?$")
_RE_WEEKDAYS = re.compile(r"^[월화수목금토일]+$")
EXAMPLES = ("예)  내일 3시 회의  ·  금 과제  ·  매주 화목 헬스\n"
            "      보고서 ~12/5 (마감)  ·  ** (중요)  ·  #카테고리")


def _category(name, categories):
    """#이름 → 있는 카테고리 (정확히 같거나, 그 글자로 시작하는 것이 하나뿐이면 그것). 반환: (이름, 새로 만드는지)"""
    names = [c["name"] for c in categories]
    if name in names:
        return name, False
    starts = [n for n in names if n.startswith(name)]
    return (starts[0], False) if len(starts) == 1 else (name, True)


def parse_quick(line, today, categories, default_category):
    """반환: {text, date, due, important, category, new_category, weekdays} — 할 일 글자가 없으면 None"""
    s = " ".join((line or "").split())
    important = "**" in s
    s = s.replace("**", " ")

    due = None
    m = _RE_DUE.search(s)
    if m:
        due = make_date(int(m.group(1)), int(m.group(2)), today)
        s = s[:m.start()] + " " + s[m.end():]

    category, new_cat = default_category, False
    m = _RE_CAT.search(s)
    if m:
        category, new_cat = _category(m.group(1), categories)
        s = s[:m.start()] + " " + s[m.end():]

    # 맨 앞의 날짜 말
    words = s.split()
    date, next_week, weekday, weekdays, repeat = None, False, None, [], False
    while words:
        w = words[0]
        if w in RELATIVE:
            date = today + dt.timedelta(days=RELATIVE[w])
        elif w in ("다음주", "담주"):
            next_week = True
        elif w == "다음" and len(words) > 1 and words[1] == "주":
            next_week = True
            words.pop(0)
        elif w == "매주":
            repeat = True
            if len(words) > 1 and _RE_WEEKDAYS.match(words[1]):
                weekdays = sorted({WEEKDAY_IDX[c] for c in words[1]})
                words.pop(0)
        elif _RE_WEEKDAY.match(w):
            weekday = WEEKDAY_IDX[w[0]]
        elif _RE_MD.match(w):
            mm, dd = _RE_MD.match(w).groups()
            date = make_date(int(mm), int(dd), today) or date
        else:
            break
        words.pop(0)

    text = " ".join(words)
    if not text:
        return None
    if due:                                  # ~마감일이 있으면 그 날짜에 D-day 로
        date = due
    elif date is None and weekday is not None:
        date = monday_of(today) + dt.timedelta(days=weekday + (7 if next_week else 0))
        if not next_week and date < today:
            date += dt.timedelta(days=7)
    elif date is None and next_week:
        date = monday_of(today) + dt.timedelta(days=7)
    date = date or today
    if repeat and not weekdays:
        weekdays = [date.weekday()]
    if weekdays and date.weekday() not in weekdays:      # 반복 시작: 그 요일 중 가장 가까운 날
        date = min(date + dt.timedelta(days=(w - date.weekday()) % 7) for w in weekdays)
    return {"text": text, "date": date, "due": bool(due), "important": important,
            "category": category, "new_category": new_cat, "weekdays": weekdays}
