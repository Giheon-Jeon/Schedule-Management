"""일정 데이터 조작 — 화면과 분리되어 tests/ 에서 직접 검증한다.

데이터 구조 (data/schedule.json)
  items       {"YYYY-MM-DD": [항목]}         주간 일정
  lists       [{id, name, color, folded, items}]  날짜 없는 전체 목록
  categories  [{name, color}]                 카테고리 = 메모의 주간 섹션 이름
  recurring   [{id, text, category, weekdays, start, end, skip}]  반복 규칙
  window      창 위치 · 크기 · 설정 (실행 취소 대상 아님)
"""
import json
import uuid
import datetime as dt

from .config import DEFAULT_CATEGORIES, WEEKDAYS_KR, IMPORT_PALETTE


# ---------- 날짜 · 공통 ----------
def monday_of(date):
    return date - dt.timedelta(days=date.weekday())


def iso(date):
    return date.strftime("%Y-%m-%d")


def from_iso(s):
    try:
        return dt.date.fromisoformat(s)
    except (TypeError, ValueError):
        return None


def new_id():
    return uuid.uuid4().hex


def md(d):
    """11/29 (일) 형태"""
    return f"{d.month}/{d.day} ({WEEKDAYS_KR[d.weekday()]})"


def with_defaults(d):
    d.setdefault("categories", [dict(c) for c in DEFAULT_CATEGORIES])
    d.setdefault("items", {})          # 주간: {"YYYY-MM-DD": [item]}
    d.setdefault("lists", [])          # 전체: [{id,name,color,folded,items:[item]}]
    d.setdefault("section_order", [])  # 메모의 주간 섹션 순서 (내보내기용)
    d.setdefault("day_sections", [])   # <요일> 블록을 쓰는 섹션
    d.setdefault("recurring", [])      # 반복 일정 규칙
    d.setdefault("window", {})
    return d


def new_item(text, category, **kw):
    """주간 항목 하나 (kw 로 준 칸만 기본값을 덮어씀)"""
    it = {"id": new_id(), "text": text, "category": category, "important": False,
          "done": False, "label": None, "due": False, "deadline": False}
    it.update(kw)
    return it


# ---------- 카테고리 (= 메모의 주간 섹션 이름) ----------
def ensure_categories(data, names, color=None):
    existing = {c["name"] for c in data["categories"]}
    idx = len(data["categories"])
    for n in names:
        if n and n not in existing:
            data["categories"].append(
                {"name": n, "color": color or IMPORT_PALETTE[idx % len(IMPORT_PALETTE)]})
            existing.add(n)
            idx += 1


def category_usage(data):
    """카테고리 이름 → 그 카테고리 일정 수. 반복 규칙만 있는 카테고리도 키는 있음(0)."""
    use = {}
    for lst in data["items"].values():
        for it in lst:
            n = it.get("category")
            if n:
                use[n] = use.get(n, 0) + 1
    for r in data.get("recurring", []):
        if r.get("category"):
            use.setdefault(r["category"], 0)
    return use


def category_fallback(names):
    """삭제한 카테고리의 일정이 옮겨 갈 곳: '기타', 없으면 맨 위 카테고리"""
    return "기타" if "기타" in names else names[0]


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
    cats, seen = [], []
    for r, n in zip(kept, names):
        if n not in seen:
            seen.append(n)
            cats.append({"name": n, "color": r["color"]})
    fb = category_fallback(seen)
    ren, gone = {}, set()
    for r in rows:
        o = r.get("orig")
        if not o:
            continue
        if not r.get("deleted"):
            ren[o] = r["name"].strip()
        elif o in seen:                      # 지우고 같은 이름을 새로 만든 경우 → 그대로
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
    for r in data.get("recurring", []):
        if r.get("category") in ren:
            r["category"] = ren[r["category"]]

    def remap(seq):
        out = []
        for n in seq:
            if n in gone:
                continue
            n = ren.get(n, n)
            if n not in out:
                out.append(n)
        return out

    data["section_order"] = remap(data.get("section_order", []))
    data["day_sections"] = remap(data.get("day_sections", []))
    data["categories"] = cats
    return moved, {o: n for o, n in ren.items() if o != n}


# ---------- 주 · 옮기기 · 이월 · 진행률 ----------
def rolled_week(week_start, old_day, new_day):
    """날짜가 바뀌었을 때 보여줄 주: '이번 주'를 보고 있었으면 새 이번 주, 다른 주를 보던 중이면 그대로"""
    return monday_of(new_day) if week_start == monday_of(old_day) else week_start


def move_item(data, from_key, item, to_date):
    lst = data["items"].get(from_key, [])
    data["items"][from_key] = [x for x in lst if x is not item]
    if not data["items"][from_key]:
        data["items"].pop(from_key, None)
    data["items"].setdefault(iso(to_date), []).append(item)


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


def week_progress(data, week_start):
    items = [it for i in range(7)
             for it in data["items"].get(iso(week_start + dt.timedelta(days=i)), [])]
    return sum(1 for it in items if it.get("done")), len(items)


def list_progress(data):
    items = [it for L in data["lists"] for it in L["items"]]
    return sum(1 for it in items if it.get("done")), len(items)


def upcoming(data, today, back=14, ahead=30):
    """완료 안 된 D-day 항목 [(날짜, 항목, 목록 또는 None)] — 지난 back일 ~ 앞으로 ahead일, 날짜순"""
    near = lambda d: d and -back <= (d - today).days <= ahead
    ups = [(d, it, None) for k, lst in data["items"].items() for d in [from_iso(k)] if near(d)
           for it in lst if it.get("due") and not it.get("done")]
    ups += [(d, it, L) for L in data["lists"] for it in L["items"]
            for d in [from_iso(it.get("due_date"))] if near(d) and not it.get("done")]
    return sorted(ups, key=lambda x: x[0])


def reorder_item(data, from_key, item, to_key, index):
    """주간 항목을 to_key 날짜의 index 위치로 (같은 날이면 순서만 바꿈)"""
    src = data["items"].get(from_key, [])
    if from_key == to_key:
        old = next((i for i, x in enumerate(src) if x is item), None)
        if old is not None and old < index:
            index -= 1
    data["items"][from_key] = [x for x in src if x is not item]
    if not data["items"][from_key]:
        data["items"].pop(from_key, None)
    dst = data["items"].setdefault(to_key, [])
    dst.insert(max(0, min(index, len(dst))), item)


def move_list_item(src, item, dst, index):
    """전체 목록 항목을 dst 목록의 index 위치로"""
    if src is dst:
        old = next((i for i, x in enumerate(src["items"]) if x is item), None)
        if old is not None and old < index:
            index -= 1
    src["items"] = [x for x in src["items"] if x is not item]
    dst["items"].insert(max(0, min(index, len(dst["items"]))), item)


# ---------- 반복 일정 (매주 같은 요일) ----------
#   주를 볼 때 그 주의 항목을 실제로 만들어 둠(rid=규칙, rdate=원래 날짜) →
#   완료 체크 · 옮기기 · 메모 내보내기가 보통 항목과 똑같이 동작
def find_rule(data, rid):
    return next((r for r in data["recurring"] if r["id"] == rid), None)


def add_recurring(data, text, category, weekdays, start):
    r = {"id": new_id(), "text": text, "category": category,
         "weekdays": sorted(set(weekdays)), "start": iso(start), "end": None, "skip": []}
    data["recurring"].append(r)
    return r


def occurrences(data):
    return {(it["rid"], it.get("rdate")) for lst in data["items"].values()
            for it in lst if it.get("rid")}


def materialize_recurring(data, start, end):
    """start~end 사이 반복 일정 항목을 만들어 둠 (이미 있거나 지운 날은 건너뜀). 반환: 만든 개수"""
    if not data["recurring"]:
        return 0
    have = occurrences(data)
    n = 0
    d = start
    while d <= end:
        k = iso(d)
        for r in data["recurring"]:
            if (d.weekday() in r["weekdays"] and r["start"] <= k
                    and (not r.get("end") or k <= r["end"])
                    and k not in r.get("skip", []) and (r["id"], k) not in have):
                data["items"].setdefault(k, []).append(
                    new_item(r["text"], r["category"], rid=r["id"], rdate=k))
                have.add((r["id"], k))
                n += 1
        d += dt.timedelta(days=1)
    return n


def skip_occurrence(data, item):
    """반복 항목 하나를 지울 때: 그 날은 다시 만들지 않도록 기록"""
    r = find_rule(data, item.get("rid"))
    if r and item.get("rdate") and item["rdate"] not in r.setdefault("skip", []):
        r["skip"].append(item["rdate"])


def _drop_future(data, rid, after_key, keep=lambda it: False):
    """rid 반복 항목 중 원래 날짜가 after_key 이후이고 완료 안 된 것을 지움"""
    for k in list(data["items"]):
        lst = [it for it in data["items"][k]
               if not (it.get("rid") == rid and (it.get("rdate") or k) > after_key
                       and not it.get("done") and not keep(it))]
        if lst:
            data["items"][k] = lst
        else:
            data["items"].pop(k)


def end_recurring(data, rid, last_day):
    """last_day 까지만 하고 반복 끝내기 (그 뒤의 미완료 항목은 지움)"""
    r = find_rule(data, rid)
    if r:
        r["end"] = iso(last_day)
        _drop_future(data, rid, iso(last_day))


def update_recurring(data, rid, from_day, text, category, weekdays):
    """from_day 이후 반복 일정의 내용·요일 변경 (이미 완료한 항목은 그대로)"""
    r = find_rule(data, rid)
    if not r:
        return
    k0 = iso(from_day)
    if not weekdays:
        end_recurring(data, rid, from_day)
        return
    r.update(text=text, category=category, weekdays=sorted(set(weekdays)))
    _drop_future(data, rid, k0,
                 keep=lambda it: (from_iso(it.get("rdate")) or from_day).weekday() in r["weekdays"])
    for lst in data["items"].values():
        for it in lst:
            if it.get("rid") == rid and (it.get("rdate") or "") >= k0 and not it.get("done"):
                it.update(text=text, category=category)


# ---------- 실행 취소 / 다시 실행 (창 위치 같은 설정은 빼고 내용만 기억) ----------
def _content(data):
    return json.dumps({k: v for k, v in data.items() if k != "window"},
                      ensure_ascii=False, sort_keys=True)


class History:
    def __init__(self, data, limit=40):
        self.limit = limit
        self.undo_stack, self.redo_stack = [], []
        self._cur = _content(data)

    def record(self, data, label):
        """바뀐 게 있으면 바뀌기 전 상태를 기억. 반환: 기록 여부"""
        s = _content(data)
        if s == self._cur:
            return False
        if label is None:              # 자동 생성(반복 일정 등) — 되돌릴 대상 아님
            self._cur = s
            return False
        self.undo_stack.append((label, self._cur))
        del self.undo_stack[:-self.limit]
        self.redo_stack.clear()
        self._cur = s
        return True

    def _swap(self, data, src, dst):
        if not src:
            return None
        label, s = src.pop()
        dst.append((label, self._cur))
        self._cur = s
        new = json.loads(s)
        new["window"] = data.get("window", {})
        return label, with_defaults(new)

    def undo(self, data):
        return self._swap(data, self.undo_stack, self.redo_stack)

    def redo(self, data):
        return self._swap(data, self.redo_stack, self.undo_stack)
