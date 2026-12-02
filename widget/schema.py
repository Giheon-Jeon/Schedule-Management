"""일정 데이터의 모양 — 기본값 · 형식 검사 · 새 항목

data/schedule.json
  items       {"YYYY-MM-DD": [항목]}              주간 일정
  lists       [{id, name, color, folded, items}]  날짜 없는 전체 목록
  categories  [{name, color}]                     카테고리 = 메모의 주간 섹션 이름
  recurring   [{id, text, category, weekdays, start, end, skip}]  반복 규칙
  section_order / day_sections                    메모로 내보낼 때 섹션 순서 · <요일> 쓰는 섹션
  window      창 위치 · 크기 · 설정 (실행 취소 대상 아님)
"""
import re
import uuid

from .config import DEFAULT_CATEGORIES

FALLBACK_COLOR = "#94a3b8"
_HEX = re.compile(r"#[0-9a-fA-F]{6}")


def new_id():
    return uuid.uuid4().hex


def new_item(text, category, **kw):
    """주간 항목 하나 (kw 로 준 칸만 기본값을 덮어씀)"""
    it = {"id": new_id(), "text": text, "category": category, "important": False,
          "done": False, "label": None, "due": False, "deadline": False}
    it.update(kw)
    return it


# ---------- 형식 검사 ----------
# 손으로 고친 파일 · 이상한 백업 · 다른 버전의 데이터라도 위젯이 시작하다 죽지 않게,
# 모양이 틀린 값은 버리거나 기본값으로 바꾼다.
def _dicts(v, need=()):
    """dict 만 남김 (need 의 칸은 문자열이어야 함)"""
    return [x for x in (v if isinstance(v, list) else [])
            if isinstance(x, dict) and all(isinstance(x.get(k), str) for k in need)]


def _strs(v):
    return [x for x in (v if isinstance(v, list) else []) if isinstance(x, str)]


def color(v):
    """'#rrggbb' 이 아니면 회색 (Tk 가 모르는 색 이름으로 그리다 죽지 않게)"""
    return v if isinstance(v, str) and _HEX.fullmatch(v) else FALLBACK_COLOR


def _items(v):
    out = _dicts(v)
    for it in out:
        if not isinstance(it.get("text"), str):
            it["text"] = ""
        if not isinstance(it.get("category"), (str, type(None))):
            it["category"] = None
    return out


def _rule(r):
    days = sorted({d for d in r.get("weekdays", []) if isinstance(d, int) and 0 <= d <= 6})
    if not days:
        return None
    end = r.get("end")
    return dict(r, weekdays=days, end=end if isinstance(end, str) else None,
                skip=_strs(r.get("skip")))


def with_defaults(d):
    """빠진 칸은 기본값으로, 모양이 틀린 값은 걸러서 반환"""
    d = d if isinstance(d, dict) else {}
    cats = [dict(c, color=color(c.get("color"))) for c in _dicts(d.get("categories"), ["name"])
            if c["name"].strip()]
    d["categories"] = cats or [dict(c) for c in DEFAULT_CATEGORIES]
    items = d.get("items") if isinstance(d.get("items"), dict) else {}
    d["items"] = {k: _items(v) for k, v in items.items() if isinstance(k, str)
                  and isinstance(v, list)}
    d["lists"] = [dict(L, color=color(L.get("color")), items=_items(L.get("items")))
                  for L in _dicts(d.get("lists"), ["name"])]
    d["recurring"] = [r for r in map(_rule, _dicts(d.get("recurring"),
                                                    ["id", "text", "category", "start"])) if r]
    d["section_order"] = _strs(d.get("section_order"))
    d["day_sections"] = _strs(d.get("day_sections"))
    if not isinstance(d.get("window"), dict):
        d["window"] = {}
    return d
