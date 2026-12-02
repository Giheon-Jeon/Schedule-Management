"""반복 일정 (매주 같은 요일)

주를 볼 때 그 주의 항목을 실제로 만들어 둔다(rid=규칙, rdate=원래 날짜) →
완료 체크 · 옮기기 · 메모 내보내기가 보통 항목과 똑같이 동작한다."""
import datetime as dt

from .dates import iso, from_iso
from .schema import new_id, new_item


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


def _active(r, d, k):
    return (d.weekday() in r["weekdays"] and r["start"] <= k
            and (not r.get("end") or k <= r["end"]) and k not in r.get("skip", []))


def materialize_recurring(data, start, end):
    """start~end 사이 반복 일정 항목을 만들어 둠 (이미 있거나 지운 날은 건너뜀). 반환: 만든 개수"""
    if not data["recurring"]:
        return 0
    have = occurrences(data)
    n = 0
    for i in range((end - start).days + 1):
        d = start + dt.timedelta(days=i)
        k = iso(d)
        for r in data["recurring"]:
            if _active(r, d, k) and (r["id"], k) not in have:
                data["items"].setdefault(k, []).append(
                    new_item(r["text"], r["category"], rid=r["id"], rdate=k))
                have.add((r["id"], k))
                n += 1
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
    """from_day 이후 반복 일정의 내용·요일 변경 (이미 완료한 항목은 그대로). 요일이 없으면 반복 끝"""
    r = find_rule(data, rid)
    if not r:
        return
    if not weekdays:
        end_recurring(data, rid, from_day)
        return
    k0 = iso(from_day)
    r.update(text=text, category=category, weekdays=sorted(set(weekdays)))
    _drop_future(data, rid, k0,
                 keep=lambda it: (from_iso(it.get("rdate")) or from_day).weekday() in r["weekdays"])
    for lst in data["items"].values():
        for it in lst:
            if it.get("rid") == rid and (it.get("rdate") or "") >= k0 and not it.get("done"):
                it.update(text=text, category=category)
