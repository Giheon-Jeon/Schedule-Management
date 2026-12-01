"""Sticky Notes 메모 ↔ 일정

  ====== [ 이름 ] ======  주간 섹션 (<요일>, [라벨, MM/DD] 아래 항목을 날짜에 배치)
  [라벨, ~MM/DD]          '~' 가 있으면 마감, 없으면 일정 (둘 다 D-day 표시)
  ---- [ 이름 ] ----      전체 목록 (날짜 없는 할 일, ~MM/DD 로 마감일 지정 가능)
  ✓ 할 일                 완료된 항목
  할 일 (매주)            반복 일정
"""
import re
import hashlib
import datetime as dt

from .config import WEEKDAYS_KR, WEEKDAY_IDX, LIST_PALETTE
from .model import iso, from_iso, new_id, new_item, ensure_categories, add_recurring, occurrences


# ---------- 메모 형식 ----------
_BULLETS = "⦁•·‣◦●○▪▫■□▸▹►▻◆◇★☆➤→\\-\\*\\+"
_RE_WEEK_SECTION = re.compile(r"^={3,}\s*\[?\s*(.+?)\s*\]?\s*={3,}$")
_RE_LIST_SECTION = re.compile(r"^-{3,}\s*\[?\s*(.+?)\s*\]?\s*-{3,}$")
_RE_WEEKDAY = re.compile(r"^<\s*([월화수목금토일])\s*(?:요일)?\s*>\s*$")
_RE_WEEKDAY2 = re.compile(r"^([월화수목금토일])요일\s*[:：]?\s*$")
_RE_BRACKET = re.compile(r"^\[(.+?)\]\s*[:：]?\s*$")
_RE_BRACKET_DATE = re.compile(r"(~\s*)?(\d{1,2})\s*[/\.]\s*(\d{1,2})")
_RE_DUE_INLINE = re.compile(r"\(?\s*~\s*(\d{1,2})\s*/\s*(\d{1,2})\s*\)?")
_RE_BULLET = re.compile(r"^(?:[" + _BULLETS + r"]|\d+[.)])\s*(.*)$")
_RE_DONE = re.compile(r"^(?:[✓✔☑]|\[[xX]\])\s*")
_RE_TAG = re.compile(r"^\[([^\[\]]{1,20})\]\s*(.*)$")
_PLACEHOLDERS = {"", "-", "–", "—", ".", "x", "X"}

REPEAT_MARK = "(매주)"               # 반복 일정 표시
_RE_REPEAT = re.compile(r"\s*\((?:매주|반복)\)\s*$")
_RE_NOTE_HEAD = re.compile(r"^\s*(?:={3,}|-{3,})\s*\[[^\]\n]+\]", re.M)
BULLET_OUT = "⦁    "   # 메모로 보낼 때 쓰는 글머리표


# ---------- 메모 → 일정 ----------
def make_date(mm, dd):
    today = dt.date.today()
    for y in (today.year, today.year + 1, today.year - 1):
        try:
            d = dt.date(y, mm, dd)
        except ValueError:
            return None
        if -180 <= (d - today).days <= 185:
            return d
    try:
        return dt.date(today.year, mm, dd)
    except ValueError:
        return None


def clean_text(t):
    """(텍스트, 중요, 완료). ✓ 로 시작하면 완료, **강조**/*강조* 는 중요."""
    t = t.strip()
    done = False
    m = _RE_DONE.match(t)
    if m:
        done, t = True, t[m.end():]
    important = "**" in t or bool(re.fullmatch(r"\*[^*].*\*", t.strip()))
    t = t.replace("**", "").strip()
    if len(t) >= 2 and t.startswith("*") and t.endswith("*"):
        t = t[1:-1].strip()
    t = re.sub(r"\s+", " ", t).strip()
    return t, important, done


def _bullet_text(line):
    m = _RE_BULLET.match(line)
    return clean_text(m.group(1) if m else line)


def strip_repeat(text):
    m = _RE_REPEAT.search(text)
    return (text[:m.start()].strip(), True) if m else (text, False)


def parse_sticky_note(text):
    res = {"weekday": [], "dated": [], "lists": [], "sections": [], "day_sections": []}
    mode = "week"
    section = weekday = cur_date = label = cur_list = None
    deadline = False

    def add_section(name):
        if name not in res["sections"]:
            res["sections"].append(name)

    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line:
            cur_date = None
            continue

        m = _RE_WEEK_SECTION.match(line)
        if m and re.search(r"[^=\s\[\]]", m.group(1)):
            mode, section = "week", m.group(1).strip()
            add_section(section)
            weekday = cur_date = cur_list = None
            continue

        m = _RE_LIST_SECTION.match(line)
        if m and re.search(r"[^\-\s\[\]]", m.group(1)):
            mode = "list"
            cur_list = {"name": m.group(1).strip(), "items": []}
            res["lists"].append(cur_list)
            weekday = cur_date = None
            continue

        if mode == "list":
            txt, imp, done = _bullet_text(line)
            if txt in _PLACEHOLDERS:
                continue
            due = None
            dm = _RE_DUE_INLINE.search(txt)
            if dm:
                due = make_date(int(dm.group(1)), int(dm.group(2)))
                if due:
                    txt = re.sub(r"\s+", " ", txt[:dm.start()] + " " + txt[dm.end():]).strip()
            if txt:
                cur_list["items"].append({"text": txt, "important": imp, "done": done,
                                          "due_date": iso(due) if due else None})
            continue

        m = _RE_WEEKDAY.match(line) or _RE_WEEKDAY2.match(line)
        if m:
            weekday, cur_date = WEEKDAY_IDX[m.group(1)], None
            sec = section or "기타"
            add_section(sec)
            if sec not in res["day_sections"]:
                res["day_sections"].append(sec)
            continue

        m = _RE_BRACKET.match(line)
        if m:
            inside = m.group(1).strip()
            dm = _RE_BRACKET_DATE.search(inside)
            if dm:
                first = inside.split(",")[0].strip()
                label = None if _RE_BRACKET_DATE.search(first) else first
                deadline = bool(dm.group(1))
                cur_date = make_date(int(dm.group(2)), int(dm.group(3)))
                weekday = None
            else:
                section, weekday, cur_date = inside, None, None
                add_section(section)
            continue

        txt, imp, done = _bullet_text(line)
        if txt in _PLACEHOLDERS:
            continue
        txt, rep = strip_repeat(txt)
        cat = section or "기타"
        if weekday is not None:
            res["weekday"].append({"widx": weekday, "text": txt, "category": cat,
                                   "important": imp, "done": done, "repeat": rep})
        elif cur_date is not None:
            res["dated"].append({"date": cur_date, "text": txt, "category": cat,
                                 "important": imp, "done": done,
                                 "label": label, "deadline": deadline, "repeat": False})
            add_section(cat)
    return res


def plan_import(text, week_start):
    """{"inweek": [...], "other": [...], "lists": [...], "sections": [...], "day_sections": [...]}
       inweek/other 항목: dict(date, text, category, important, done, label, deadline, due)"""
    res = parse_sticky_note(text)
    week_end = week_start + dt.timedelta(days=6)
    inweek, other = [], []
    for e in res["weekday"]:
        inweek.append(dict(e, date=week_start + dt.timedelta(days=e["widx"]),
                           label=None, deadline=False, due=False))
    for e in res["dated"]:
        e = dict(e, due=True)
        (inweek if week_start <= e["date"] <= week_end else other).append(e)
    inweek.sort(key=lambda e: e["date"])
    other.sort(key=lambda e: e["date"])
    return {"inweek": inweek, "other": other, "lists": res["lists"],
            "sections": res["sections"], "day_sections": res["day_sections"]}


def merge_import(data, plan, week_start):
    """가져오기 계획을 데이터에 반영. 반환: (주간 항목 수, 목록 수)"""
    inweek, other, lists = plan["inweek"], plan["other"], plan["lists"]

    def make(e, was_done):
        return new_item(e["text"], e["category"], important=e["important"],
                        done=e["done"] or was_done, label=e["label"], due=e["due"],
                        deadline=e["deadline"])

    ensure_categories(data, [e["category"] for e in inweek + other])

    # 주간: 선택한 주는 메모 내용으로 교체 (같은 날짜·내용이면 완료 체크 유지)
    #  - "(매주)" 항목은 반복 일정으로 연결 (없으면 새로 만듦)
    #  - 반복 일정은 메모에 없어도 지우지 않음 (자동으로 들어가는 일정이므로)
    if inweek:
        keys = [iso(week_start + dt.timedelta(days=i)) for i in range(7)]
        was_done = {(k, x.get("text"), x.get("label")) for k in keys
                    for x in data["items"].get(k, []) if x.get("done")}
        prev_rep = [(k, x) for k in keys for x in data["items"].get(k, []) if x.get("rid")]
        for k in keys:
            data["items"].pop(k, None)
        for e in inweek:
            k = iso(e["date"])
            it = make(e, (k, e["text"], e["label"]) in was_done)
            same = next((x for pk, x in prev_rep if pk == k and x.get("text") == e["text"]), None)
            if same is not None:
                it.update(rid=same["rid"], rdate=same.get("rdate", k))
            elif e.get("repeat"):
                r = next((r for r in data["recurring"]
                          if r["text"] == e["text"] and r["category"] == e["category"]
                          and (not r.get("end") or r["end"] >= k)), None)
                if r is None:
                    r = add_recurring(data, e["text"], e["category"], [], e["date"])
                if e["date"].weekday() not in r["weekdays"]:
                    r["weekdays"] = sorted(r["weekdays"] + [e["date"].weekday()])
                r["start"] = min(r["start"], k)
                if k in r.get("skip", []):
                    r["skip"].remove(k)
                it.update(rid=r["id"], rdate=k)
            data["items"].setdefault(k, []).append(it)
        have = occurrences(data)
        for k, x in prev_rep:
            if (x["rid"], x.get("rdate")) not in have:
                data["items"].setdefault(k, []).append(x)

    # 다른 주의 날짜 항목(마감 등): 그 날짜에 추가 (이미 있으면 갱신)
    for e in other:
        k = iso(e["date"])
        lst = data["items"].setdefault(k, [])
        ex = next((x for x in lst if x.get("text") == e["text"]
                   and x.get("label") == e["label"]), None)
        if ex:
            ex.update(category=e["category"], important=e["important"],
                      label=e["label"], due=True, deadline=e["deadline"])
            if e["done"]:
                ex["done"] = True
        else:
            lst.append(make(e, False))

    # 전체: 메모의 목록으로 교체 (같은 목록·내용이면 완료 체크, 색, 접힘 유지)
    if lists:
        prev = {L["name"]: L for L in data["lists"]}
        was_done = {(L["name"], it.get("text")) for L in data["lists"]
                    for it in L["items"] if it.get("done")}
        new_lists = []
        for i, L in enumerate(lists):
            p = prev.get(L["name"], {})
            new_lists.append({
                "id": p.get("id", new_id()), "name": L["name"],
                "color": p.get("color", LIST_PALETTE[i % len(LIST_PALETTE)]),
                "folded": p.get("folded", False),
                "items": [{"id": new_id(), "text": e["text"], "important": e["important"],
                           "done": e["done"] or (L["name"], e["text"]) in was_done,
                           "due_date": e["due_date"]}
                          for e in L["items"]],
            })
        data["lists"] = new_lists

    if plan["sections"]:
        data["section_order"] = plan["sections"]
        data["day_sections"] = plan["day_sections"]
    return len(inweek) + len(other), len(lists)


# ---------- 일정 → 메모 ----------
def _item_line(it, with_due=False):
    t = it.get("text", "")
    if it.get("rid"):
        t += " " + REPEAT_MARK
    if with_due and it.get("due_date"):
        d = from_iso(it["due_date"])
        if d:
            t += f" ~{d.month}/{d.day}"
    if it.get("important"):
        t += " **"
    if it.get("done"):
        t = "✓ " + t
    return t


def export_note(data, week_start):
    """보고 있는 주의 일정 + (지난 30일~미래의) 날짜 항목 + 전체 목록을 메모 형식으로."""
    week_end = week_start + dt.timedelta(days=6)
    secs = {}

    def sec(name):
        return secs.setdefault(name, {"groups": {}, "days": {}})

    for k, lst in data["items"].items():
        d = from_iso(k)
        if not d:
            continue
        inweek = week_start <= d <= week_end
        for it in lst:
            name = it.get("category") or "기타"
            if it.get("due") or it.get("label"):
                keep = (inweek or d > week_end or
                        (not it.get("done") and (week_start - d).days <= 30))
                if keep:
                    key = (it.get("label") or "", k, bool(it.get("deadline")))
                    sec(name)["groups"].setdefault(key, []).append(it)
            elif inweek:
                sec(name)["days"].setdefault(d.weekday(), []).append(it)

    order = list(data.get("section_order", []))
    day_secs = set(data.get("day_sections", []))
    for n in order:
        sec(n)
    rank = {n: i for i, n in enumerate(order)}
    names = sorted(secs, key=lambda n: (rank.get(n, len(rank)), n))

    blocks = []
    for n in names:
        s = secs[n]
        parts = []
        for (label, k, dl), its in sorted(s["groups"].items(), key=lambda kv: (kv[0][1], kv[0][0])):
            d = from_iso(k)
            ds = f"{'~' if dl else ''}{d.month}/{d.day} {WEEKDAYS_KR[d.weekday()]}"
            head = f"[{label}, {ds}]" if label else f"[{ds}]"
            parts.append("\n".join([head] + [BULLET_OUT + _item_line(it) for it in its]))
        if s["days"] or n in day_secs:
            lines = []
            for i in range(7):
                lines.append(f"<{WEEKDAYS_KR[i]}요일>")
                its = s["days"].get(i, [])
                lines += [BULLET_OUT + _item_line(it) for it in its] or [BULLET_OUT + "-"]
            parts.append("\n".join(lines))
        if not parts and n not in order:
            continue
        blocks.append(f"====== [ {n} ] ======" + ("\n" + "\n\n".join(parts) if parts else ""))

    for L in data.get("lists", []):
        blocks.append("\n".join([f"---- [{L['name']}] ----"] +
                                [BULLET_OUT + _item_line(it, True) for it in L["items"]]))
    return "\n\n".join(blocks) + "\n"


# ---------- 클립보드 ----------
def clip_key(text):
    """클립보드 내용 비교용 짧은 지문 (줄바꿈 · 앞뒤 공백 차이는 무시)"""
    t = (text or "").replace("\r\n", "\n").strip()
    return hashlib.sha1(t.encode("utf-8")).hexdigest()[:16]


def looks_like_note(text):
    """'====== [ 섹션 ] ======' 같은 머리줄이 있고 일정이 하나라도 읽히면 메모로 봄"""
    if not text or len(text) > 50000 or not _RE_NOTE_HEAD.search(text):
        return False
    r = parse_sticky_note(text)
    return bool(r["weekday"] or r["dated"] or r["lists"])


# ---------- 화면용 ----------
def split_tags(it):
    """([그룹 라벨, 과목 태그], 나머지 글자) — '[자료구조] 복습' → (['자료구조'], '복습')"""
    chips = [it["label"]] if it.get("label") else []
    text = it.get("text", "")
    m = _RE_TAG.match(text)
    if m:
        chips.append(m.group(1))
        text = m.group(2)
    return chips, text
