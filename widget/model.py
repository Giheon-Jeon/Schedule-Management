"""일정 조작 — 추가 · 편집 · 삭제 · 옮기기 · 이월 · 진행률 · 전체 목록 · 카테고리
화면과 분리되어 있어 tests/ 에서 직접 검증한다. (데이터 모양은 schema.py)"""
import datetime as dt

from .clock import item_time
from .config import IMPORT_PALETTE, LIST_PALETTE
from .dates import monday_of, iso, from_iso
from .schema import new_id, new_item
from .recurring import (add_recurring, find_rule, materialize_recurring, skip_occurrence,
                        update_recurring)


# ---------- 주간 항목 ----------
def _detach(data, key, item):
    """key 날짜에서 item 을 빼고, 그날이 비면 날짜도 지움"""
    lst = [x for x in data["items"].get(key, []) if x is not item]
    if lst:
        data["items"][key] = lst
    else:
        data["items"].pop(key, None)


def add_entry(data, day, text, category, important=False, due=False, weekdays=(), until=None):
    """새 일정. weekdays 가 있으면 매주 반복 규칙을 만들고 until 까지 항목을 채움
    (반복 일정에는 중요 표시가 없음). 반환: 반복 규칙 또는 None"""
    if not weekdays:
        data["items"].setdefault(iso(day), []).append(
            new_item(text, category, important=important, due=due, deadline=due))
        return None
    r = add_recurring(data, text, category, weekdays, day)
    materialize_recurring(data, day, max(day, until or day))
    if due:                                          # 첫날 항목에 D-day
        for it in data["items"].get(iso(day), []):
            if it.get("rid") == r["id"]:
                it.update(due=True, deadline=True)
    return r


def edit_entry(data, day, item, text, category, due, weekdays=()):
    """일정 편집. 반복 항목이면 이날 이후의 반복도 바꾸고, 보통 일정에 요일을 고르면 반복으로 바꿈"""
    if not due:
        deadline = False
    elif not item.get("due"):                       # 새로 D-day 로 정하면 '마감'
        deadline = True
    else:
        deadline = item.get("deadline", False)
    item.update(text=text, category=category, due=due, deadline=deadline)
    if item.get("rid"):
        if find_rule(data, item["rid"]):
            update_recurring(data, item["rid"], day, text, category, weekdays)
    elif weekdays:
        r = add_recurring(data, text, category, weekdays, day)
        if day.weekday() in r["weekdays"]:
            item.update(rid=r["id"], rdate=iso(day))


def remove_item(data, day, item):
    """반복 항목이면 그날만 건너뛰도록 기록"""
    if item.get("rid"):
        skip_occurrence(data, item)
    _detach(data, iso(day), item)


def move_item(data, from_key, item, to_date):
    _detach(data, from_key, item)
    data["items"].setdefault(iso(to_date), []).append(item)


def reorder_item(data, from_key, item, to_key, index):
    """주간 항목을 to_key 날짜의 index 위치로 (같은 날이면 순서만 바꿈)"""
    if from_key == to_key:
        old = next((i for i, x in enumerate(data["items"].get(from_key, [])) if x is item), None)
        if old is not None and old < index:
            index -= 1
    _detach(data, from_key, item)
    dst = data["items"].setdefault(to_key, [])
    dst.insert(max(0, min(index, len(dst))), item)


def sort_day(items):
    """그날 안의 순서: 시간 있는 일정이 위에 시간순, 시간 없는 일정은 그 아래 원래 순서. 반환: 바뀌었는지"""
    def key(it):
        t = item_time(it)
        return (0, t[0]) if t else (1, 0)
    new = sorted(items, key=key)
    if all(a is b for a, b in zip(new, items, strict=True)):
        return False
    items[:] = new
    return True


def sort_days(data):
    """모든 날짜를 sort_day 로 정렬 (저장할 때마다 · 불러올 때)"""
    return sum(sort_day(lst) for lst in data["items"].values())


def rolled_week(week_start, old_day, new_day):
    """날짜가 바뀌었을 때 보여줄 주: '이번 주'를 보고 있었으면 새 이번 주, 다른 주를 보던 중이면 그대로"""
    return monday_of(new_day) if week_start == monday_of(old_day) else week_start


def carry_over_candidates(data, today, days=30):
    """오늘 이전(최근 days일) 날짜의 미완료 항목 — D-day 항목(날짜가 의미 있음)과
    반복 일정(어차피 또 돌아옴)은 제외"""
    out = []
    for k, lst in data["items"].items():
        d = from_iso(k)
        if d and d < today and (today - d).days <= days:
            out += [(k, it) for it in lst
                    if not it.get("done") and not it.get("due") and not it.get("rid")]
    return sorted(out, key=lambda x: x[0])


def carry_over(data, today):
    cands = carry_over_candidates(data, today)
    for k, it in cands:
        move_item(data, k, it, today)
    return len(cands)


def _progress(items):
    return sum(1 for it in items if it.get("done")), len(items)


def week_progress(data, week_start):
    return _progress([it for i in range(7)
                      for it in data["items"].get(iso(week_start + dt.timedelta(days=i)), [])])


def list_progress(data):
    return _progress([it for L in data["lists"] for it in L["items"]])


def upcoming(data, today, back=14, ahead=30):
    """완료 안 된 D-day 항목 [(날짜, 항목, 목록 또는 None)] — 지난 back일 ~ 앞으로 ahead일, 날짜순"""
    def near(d):
        return d and -back <= (d - today).days <= ahead
    ups = [(d, it, None) for k, lst in data["items"].items() for d in [from_iso(k)] if near(d)
           for it in lst if it.get("due") and not it.get("done")]
    ups += [(d, it, L) for L in data["lists"] for it in L["items"]
            for d in [from_iso(it.get("due_date"))] if near(d) and not it.get("done")]
    return sorted(ups, key=lambda x: x[0])


# ---------- 전체 목록 ----------
def new_list(data, name):
    used = {L.get("color") for L in data["lists"]}
    color = next((c for c in LIST_PALETTE if c not in used),
                 LIST_PALETTE[len(data["lists"]) % len(LIST_PALETTE)])
    L = {"id": new_id(), "name": name, "color": color, "folded": False, "items": []}
    data["lists"].append(L)
    return L


def new_list_item(text, important=False, due_date=None):
    return {"id": new_id(), "text": text, "important": important, "done": False,
            "due_date": due_date}


def list_item_to_day(data, L, it, day):
    """목록 항목을 그날 할 일로 복사 (목록 이름이 카테고리가 됨)"""
    ensure_categories(data, [L["name"]], color=L.get("color"))
    data["items"].setdefault(iso(day), []).append(
        new_item(it.get("text", ""), L["name"], important=it.get("important", False)))


def send_list_item(data, L, it, day):
    """목록 항목을 그날 일정으로 옮김 (목록에서는 빠지고, 목록 이름이 카테고리가 됨).
    마감일이 그날이면 D-day 마감으로 남음. 다른 날로 옮겨 마감일이 빠지면 그 날짜를 반환"""
    due = from_iso(it.get("due_date"))
    L["items"] = [x for x in L["items"] if x is not it]
    ensure_categories(data, [L["name"]], color=L.get("color"))
    data["items"].setdefault(iso(day), []).append(
        new_item(it.get("text", ""), L["name"], important=it.get("important", False),
                 done=it.get("done", False), due=due == day, deadline=due == day))
    return due if due and due != day else None


def search(data, query, today):
    """일정 · 목록 항목 찾기 — 띄어 쓴 낱말이 모두 (내용 · 카테고리 · 그룹 라벨 · 목록 이름에) 들어 있으면.
    반환: (앞으로 [(날짜, 항목)] 가까운 순, 지난 [(날짜, 항목)] 최근 순, 목록 [(목록, 항목)])
    반복 일정은 같은 규칙에서 하나만 (오늘 이후 가장 가까운 날, 없으면 가장 최근)"""
    terms = query.casefold().split()
    if not terms:
        return [], [], []

    def hit(*fields):
        s = " ".join(f for f in fields if isinstance(f, str)).casefold()
        return all(t in s for t in terms)
    dated = sorted(((d, it) for k, lst in data["items"].items() for d in [from_iso(k)] if d
                    for it in lst if hit(it.get("text"), it.get("category"), it.get("label"))),
                   key=lambda x: x[0])
    best = {}
    for d, it in dated:
        r = it.get("rid")
        if r and (r not in best or best[r][0] < today):
            best[r] = (d, it)
    dated = [(d, it) for d, it in dated if not it.get("rid") or best[it["rid"]][1] is it]
    ahead = [x for x in dated if x[0] >= today]
    past = [x for x in reversed(dated) if x[0] < today]
    lists = [(L, it) for L in data["lists"] for it in L["items"] if hit(it.get("text"), L["name"])]
    return ahead, past, lists


def move_list_item(src, item, dst, index):
    """전체 목록 항목을 dst 목록의 index 위치로"""
    if src is dst:
        old = next((i for i, x in enumerate(src["items"]) if x is item), None)
        if old is not None and old < index:
            index -= 1
    src["items"] = [x for x in src["items"] if x is not item]
    dst["items"].insert(max(0, min(index, len(dst["items"]))), item)


# ---------- 카테고리 (= 메모의 주간 섹션 이름) ----------
def category_color(data, name, default="#94a3b8"):
    return next((c["color"] for c in data["categories"] if c["name"] == name), default)


def ensure_categories(data, names, color=None):
    existing = {c["name"] for c in data["categories"]}
    for n in names:
        if n and n not in existing:
            idx = len(data["categories"])
            data["categories"].append(
                {"name": n, "color": color or IMPORT_PALETTE[idx % len(IMPORT_PALETTE)]})
            existing.add(n)


def category_usage(data):
    """카테고리 이름 → 그 카테고리 일정 수. 반복 규칙만 있는 카테고리도 키는 있음(0)."""
    use = {}
    for lst in data["items"].values():
        for it in lst:
            if it.get("category"):
                use[it["category"]] = use.get(it["category"], 0) + 1
    for r in data["recurring"]:
        if r.get("category"):
            use.setdefault(r["category"], 0)
    return use


def category_fallback(names):
    """삭제한 카테고리의 일정이 옮겨 갈 곳: '기타', 없으면 맨 위 카테고리"""
    return "기타" if "기타" in names else names[0]


def _remap(seq, ren, gone):
    out = []
    for n in seq:
        n = None if n in gone else ren.get(n, n)
        if n is not None and n not in out:
            out.append(n)
    return out


def apply_category_edits(data, rows):
    """카테고리 편집 반영.
    rows: [{"orig": 원래 이름(새로 추가면 None), "name", "color", "deleted"}] (화면 순서)
    - 이름을 바꾸면 그 카테고리의 일정 · 반복 규칙 · 메모 섹션 이름도 함께 바뀜
    - 이미 있는 이름으로 바꾸면 하나로 합침 (색은 위쪽 것)
    - 삭제한 카테고리의 일정은 '기타'(없으면 맨 위 카테고리)로 옮기고 메모 섹션에서도 뺌
    반환: (삭제로 옮겨진 일정 수, {원래 이름: 새 이름})"""
    kept = [r for r in rows if not r.get("deleted")]
    names = [(r.get("name") or "").strip() for r in kept]
    if not kept or not all(names):
        raise ValueError("카테고리는 하나 이상, 이름은 비울 수 없음")
    cats = {}
    for r, n in zip(kept, names, strict=True):
        cats.setdefault(n, r["color"])
    fb = category_fallback(list(cats))
    ren, gone = {}, set()
    for r in rows:
        o = r.get("orig")
        if not o:
            continue
        if not r.get("deleted"):
            ren[o] = r["name"].strip()
        elif o in cats:                          # 지우고 같은 이름을 새로 만든 경우 → 그대로
            ren[o] = o
        else:
            ren[o] = fb
            gone.add(o)
    moved = 0
    for lst in data["items"].values():
        for it in lst:
            o = it.get("category")
            if o in ren:
                moved += o in gone
                it["category"] = ren[o]
    for r in data["recurring"]:
        r["category"] = ren.get(r["category"], r["category"])
    data["section_order"] = _remap(data["section_order"], ren, gone)
    data["day_sections"] = _remap(data["day_sections"], ren, gone)
    data["categories"] = [{"name": n, "color": c} for n, c in cats.items()]
    return moved, {o: n for o, n in ren.items() if o != n}
