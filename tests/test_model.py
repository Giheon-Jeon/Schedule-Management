"""일정 조작 — 추가 · 편집 · 삭제 · 옮기기 · 이월 · 진행률 · 목록 · 카테고리 · 실행 취소"""
import unittest
import datetime as dt

from helpers import TODAY, WS, sample_note, fresh, imported
from widget import model, notes
from widget.dates import iso
from widget.history import History
from widget.recurring import add_recurring, find_rule


class EntryTest(unittest.TestCase):
    """일정 편집 창 · 빠른 추가가 쓰는 추가 / 편집 / 삭제"""

    def setUp(self):
        self.d = fresh()

    def test_add_plain_and_due(self):
        self.assertIsNone(model.add_entry(self.d, TODAY, "보고서", "업무", important=True, due=True))
        it = self.d["items"][iso(TODAY)][0]
        self.assertEqual((it["text"], it["important"], it["due"], it["deadline"]),
                         ("보고서", True, True, True))

    def test_add_recurring_fills_until_and_marks_first_due(self):
        r = model.add_entry(self.d, WS, "헬스", "운동", important=True, due=True,
                            weekdays=[0, 2], until=WS + dt.timedelta(days=6))
        self.assertEqual(r["weekdays"], [0, 2])
        mon, wed = self.d["items"][iso(WS)][0], self.d["items"][iso(WS + dt.timedelta(days=2))][0]
        self.assertTrue(mon["due"] and not wed["due"])
        self.assertFalse(mon["important"])                   # 반복 일정에는 중요 표시 없음

    def test_edit_deadline_rules(self):
        model.add_entry(self.d, TODAY, "a", "업무")
        it = self.d["items"][iso(TODAY)][0]
        model.edit_entry(self.d, TODAY, it, "b", "개인", due=True)
        self.assertEqual((it["text"], it["category"], it["deadline"]), ("b", "개인", True))
        it["deadline"] = False                                 # 일정(마감 아님) D-day 는 유지
        model.edit_entry(self.d, TODAY, it, "b", "개인", due=True)
        self.assertFalse(it["deadline"])
        model.edit_entry(self.d, TODAY, it, "b", "개인", due=False)
        self.assertFalse(it["due"] or it["deadline"])

    def test_edit_plain_into_recurring(self):
        model.add_entry(self.d, WS, "요가", "운동")
        it = self.d["items"][iso(WS)][0]
        model.edit_entry(self.d, WS, it, "요가", "운동", False, weekdays=[0])
        self.assertEqual(find_rule(self.d, it["rid"])["weekdays"], [0])

    def test_remove_recurring_skips_that_day(self):
        model.add_entry(self.d, WS, "헬스", "운동", weekdays=[0], until=WS)
        it = self.d["items"][iso(WS)][0]
        model.remove_item(self.d, WS, it)
        self.assertNotIn(iso(WS), self.d["items"])
        self.assertEqual(self.d["recurring"][0]["skip"], [iso(WS)])

    def test_lists(self):
        a, b = model.new_list(self.d, "A"), model.new_list(self.d, "B")
        self.assertNotEqual(a["color"], b["color"])
        a["items"].append(model.new_list_item("단어장", important=True))
        model.list_item_to_day(self.d, a, a["items"][0], TODAY)
        it = self.d["items"][iso(TODAY)][0]
        self.assertEqual((it["text"], it["category"], it["important"]), ("단어장", "A", True))
        self.assertEqual(model.category_color(self.d, "A"), a["color"])
        self.assertEqual(len(a["items"]), 1)                         # 복사라 목록에도 남음

    def test_send_list_item_moves_and_keeps_deadline_only_on_due_day(self):
        L = model.new_list(self.d, "시험 준비")
        due = TODAY + dt.timedelta(days=3)
        on_due = model.new_list_item("기출 풀기", important=True, due_date=iso(due))
        early = model.new_list_item("요약 노트", due_date=iso(due))
        plain = dict(model.new_list_item("단어장"), done=True)
        L["items"] += [on_due, early, plain]
        self.assertIsNone(model.send_list_item(self.d, L, on_due, due))
        self.assertEqual(model.send_list_item(self.d, L, early, TODAY), due)     # 빠진 마감일을 알려 줌
        self.assertIsNone(model.send_list_item(self.d, L, plain, TODAY))
        self.assertEqual(L["items"], [])                                         # 목록에서는 빠짐
        a = self.d["items"][iso(due)][0]
        self.assertEqual((a["text"], a["category"], a["important"], a["due"], a["deadline"]),
                         ("기출 풀기", "시험 준비", True, True, True))
        b, c = self.d["items"][iso(TODAY)]
        self.assertEqual((b["due"], c["done"]), (False, True))
        self.assertEqual(model.category_color(self.d, "시험 준비"), L["color"])
        notes.export_note(self.d, WS)                                            # 메모로 내보내기도 됨


class OperationsTest(unittest.TestCase):
    def test_carry_over_moves_only_unfinished_plain_items(self):
        data = fresh()
        y = TODAY - dt.timedelta(days=1)
        a = {"id": "a", "text": "어제 할 일", "done": False}
        b = {"id": "b", "text": "끝낸 일", "done": True}
        c = {"id": "c", "text": "마감 지난 일", "done": False, "due": True}
        data["items"][iso(y)] = [a, b, c]
        self.assertEqual([it["id"] for _, it in model.carry_over_candidates(data, TODAY)], ["a"])
        self.assertEqual(model.carry_over(data, TODAY), 1)
        self.assertEqual([i["id"] for i in data["items"][iso(TODAY)]], ["a"])
        self.assertEqual([i["id"] for i in data["items"][iso(y)]], ["b", "c"])

    def test_move_item_removes_empty_day(self):
        data = fresh()
        it = {"id": "x", "text": "t"}
        data["items"]["2026-01-05"] = [it]
        model.move_item(data, "2026-01-05", it, dt.date(2026, 1, 6))
        self.assertNotIn("2026-01-05", data["items"])
        self.assertEqual(data["items"]["2026-01-06"], [it])

    def test_progress_and_upcoming(self):
        data = imported(sample_note())
        self.assertEqual(model.week_progress(data, WS), (1, 5))
        self.assertEqual(model.list_progress(data), (1, 6))
        ups = model.upcoming(data, WS)
        self.assertEqual([d for d, _, _ in ups], sorted(d for d, _, _ in ups))
        self.assertTrue(any(L is not None for _, _, L in ups))          # 목록 마감도 포함


class ReorderTest(unittest.TestCase):
    def test_reorder_within_day_and_move_to_other_day(self):
        data = fresh()
        a, b, c = ({"id": x, "text": x} for x in "abc")
        data["items"]["2026-01-05"] = [a, b, c]
        model.reorder_item(data, "2026-01-05", a, "2026-01-05", 3)        # 맨 아래로
        self.assertEqual([i["id"] for i in data["items"]["2026-01-05"]], ["b", "c", "a"])
        model.reorder_item(data, "2026-01-05", a, "2026-01-05", 0)        # 맨 위로
        self.assertEqual([i["id"] for i in data["items"]["2026-01-05"]], ["a", "b", "c"])
        model.reorder_item(data, "2026-01-05", b, "2026-01-06", 0)
        self.assertEqual([i["id"] for i in data["items"]["2026-01-06"]], ["b"])
        self.assertEqual([i["id"] for i in data["items"]["2026-01-05"]], ["a", "c"])

    def test_move_list_item(self):
        L1 = {"name": "1", "items": [{"id": "a"}, {"id": "b"}]}
        L2 = {"name": "2", "items": [{"id": "c"}]}
        model.move_list_item(L1, L1["items"][0], L1, 2)
        self.assertEqual([i["id"] for i in L1["items"]], ["b", "a"])
        model.move_list_item(L1, L1["items"][1], L2, 0)
        self.assertEqual([i["id"] for i in L2["items"]], ["a", "c"])
        self.assertEqual([i["id"] for i in L1["items"]], ["b"])


class CategoryTest(unittest.TestCase):
    def setUp(self):
        self.d = imported(sample_note())
        self.d["items"].setdefault(iso(TODAY), []).append(
            {"id": "x", "text": "헬스", "category": "운동", "done": False})
        add_recurring(self.d, "수업", "학교 일정", [0], TODAY)

    def rows(self, **change):
        out = []
        for c in self.d["categories"]:
            r = {"orig": c["name"], "name": c["name"], "color": c["color"], "deleted": False}
            r.update(change.get(c["name"], {}))
            out.append(r)
        return out

    def cats_of(self, name):
        return [it for lst in self.d["items"].values() for it in lst if it.get("category") == name]

    def test_rename_follows_items_rules_and_sections(self):
        n = len(self.cats_of("학교 일정"))
        moved, ren = model.apply_category_edits(self.d, self.rows(**{"학교 일정": {"name": "학교"}}))
        self.assertEqual((moved, ren), (0, {"학교 일정": "학교"}))
        self.assertEqual(len(self.cats_of("학교")), n)
        self.assertEqual(self.d["recurring"][0]["category"], "학교")
        self.assertIn("학교", self.d["section_order"])
        self.assertNotIn("학교 일정", self.d["section_order"])
        self.assertIn("[ 학교 ]", notes.export_note(self.d, WS))

    def test_delete_moves_items_to_etc(self):
        moved, _ = model.apply_category_edits(self.d, self.rows(운동={"deleted": True}))
        self.assertEqual(moved, 1)
        self.assertNotIn("운동", [c["name"] for c in self.d["categories"]])
        self.assertEqual(len(self.cats_of("기타")), 1)

    def test_merge_same_name(self):
        n = len(self.cats_of("동아리")) + len(self.cats_of("운동"))
        model.apply_category_edits(self.d, self.rows(운동={"name": "동아리"}))
        names = [c["name"] for c in self.d["categories"]]
        self.assertEqual(names.count("동아리"), 1)
        self.assertEqual(len(self.cats_of("동아리")), n)

    def test_add_recolor_and_guards(self):
        rows = self.rows(공부={"color": "#000000"}) + [
            {"orig": None, "name": "알바", "color": "#ec4899", "deleted": False}]
        model.apply_category_edits(self.d, rows)
        cats = {c["name"]: c["color"] for c in self.d["categories"]}
        self.assertEqual((cats["공부"], cats["알바"]), ("#000000", "#ec4899"))
        with self.assertRaises(ValueError):
            model.apply_category_edits(self.d, [dict(r, deleted=True) for r in self.rows()])
        with self.assertRaises(ValueError):
            model.apply_category_edits(self.d, self.rows(공부={"name": "  "}))

    def test_usage_counts_rules(self):
        use = model.category_usage(self.d)
        self.assertEqual(use["운동"], 1)
        self.assertIn("학교 일정", use)
        self.assertNotIn("업무", use)


class SearchTest(unittest.TestCase):
    """찾기 — 모든 주 · 전체 목록, 낱말은 모두 들어 있어야, 반복 일정은 하나만"""

    def setUp(self):
        self.d = fresh()
        model.add_entry(self.d, TODAY - dt.timedelta(days=20), "운영체제 과제", "공부")
        model.add_entry(self.d, TODAY - dt.timedelta(days=3), "운영체제 복습", "공부")
        model.add_entry(self.d, TODAY + dt.timedelta(days=9), "네트워크 과제", "공부", due=True)
        model.add_entry(self.d, TODAY - dt.timedelta(days=14), "헬스", "운동", weekdays=[0, 3],
                        until=TODAY + dt.timedelta(days=14))
        L = model.new_list(self.d, "시험 준비")
        L["items"].append(model.new_list_item("[운영체제] 기출 풀기"))

    def find(self, q):
        return model.search(self.d, q, TODAY)

    def test_dated_and_lists_split_and_ordered(self):
        ahead, past, lists = self.find("운영체제")
        self.assertEqual(ahead, [])
        self.assertEqual([it["text"] for _, it in past], ["운영체제 복습", "운영체제 과제"])  # 최근 순
        self.assertEqual([it["text"] for _, it in lists], ["[운영체제] 기출 풀기"])

    def test_all_words_and_case_and_category(self):
        ahead, past, _ = self.find("과제  공부")                     # 카테고리도 찾음
        self.assertEqual(len(ahead) + len(past), 2)
        self.assertEqual(self.find("과제 복습")[:2], ([], []))
        model.add_entry(self.d, TODAY, "OS Quiz", "공부")
        self.assertEqual(len(self.find("os quiz")[0]), 1)
        self.assertEqual(self.find("   "), ([], [], []))
        self.assertEqual(len(self.find("시험")[2]), 1)                 # 목록 이름

    def test_recurring_shows_once_nearest_upcoming(self):
        ahead, past, _ = self.find("헬스")
        self.assertEqual(len(ahead) + len(past), 1)
        d = ahead[0][0]
        self.assertTrue(TODAY <= d < TODAY + dt.timedelta(days=7))
        self.assertIn(d.weekday(), (0, 3))
        for k in [k for k in self.d["items"] if k >= iso(TODAY)]:      # 앞으로 없으면 가장 최근
            self.d["items"][k] = [it for it in self.d["items"][k] if not it.get("rid")]
        ahead, past, _ = self.find("헬스")
        self.assertEqual((len(ahead), len(past)), (0, 1))
        self.assertTrue(TODAY - dt.timedelta(days=7) <= past[0][0] < TODAY)


class DayRollTest(unittest.TestCase):
    def test_monday_rollover(self):
        sun = WS + dt.timedelta(days=6)
        mon = sun + dt.timedelta(days=1)
        self.assertEqual(model.rolled_week(WS, sun, mon), mon)            # 이번 주 보던 중 → 새 주
        self.assertEqual(model.rolled_week(WS - dt.timedelta(weeks=1), sun, mon),
                         WS - dt.timedelta(weeks=1))                      # 다른 주 보던 중 → 그대로
        self.assertEqual(model.rolled_week(WS, WS, WS + dt.timedelta(days=1)), WS)


class HistoryTest(unittest.TestCase):
    def test_undo_redo(self):
        data = fresh()
        h = History(data)
        data["items"]["2026-01-05"] = [{"id": "a", "text": "첫 일정"}]
        self.assertTrue(h.record(data, "추가"))
        data["items"]["2026-01-05"][0]["done"] = True
        h.record(data, "완료 체크")
        self.assertEqual(h.peek(), ("완료 체크", None))
        label, data = h.undo(data)
        self.assertEqual(label, "완료 체크")
        self.assertFalse(data["items"]["2026-01-05"][0].get("done"))
        label, data = h.undo(data)
        self.assertEqual(data["items"], {})
        self.assertIsNone(h.undo(data))
        label, data = h.redo(data)
        self.assertEqual(label, "추가")
        self.assertEqual(data["items"]["2026-01-05"][0]["text"], "첫 일정")

    def test_window_changes_and_auto_changes_not_recorded(self):
        data = fresh()
        h = History(data)
        data["window"]["px"] = 10
        self.assertFalse(h.record(data, "창 이동"))
        data["items"]["x"] = []
        self.assertFalse(h.record(data, None))           # 자동 생성은 기록 안 함
        self.assertEqual(h.undo_stack, [])

    def test_undo_keeps_window_and_new_change_clears_redo(self):
        data = fresh()
        h = History(data)
        data["lists"].append({"name": "L", "items": []})
        h.record(data, "새 목록")
        data["window"]["px"] = 99
        _, data = h.undo(data)
        self.assertEqual(data["window"]["px"], 99)
        data["lists"].append({"name": "M", "items": []})
        h.record(data, "새 목록")
        self.assertIsNone(h.redo(data))

    def test_limit(self):
        data = fresh()
        h = History(data, limit=5)
        for i in range(12):
            data["items"][str(i)] = []
            h.record(data, "추가")
        self.assertEqual(len(h.undo_stack), 5)


if __name__ == "__main__":
    unittest.main()
