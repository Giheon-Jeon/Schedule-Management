# -*- coding: utf-8 -*-
"""
위젯 핵심 로직 테스트 (화면 없이 실행)
    python -m unittest discover -s tests
위젯의 '새로고침'도 재시작 전에 이 테스트를 돌려, 실패하면 새 버전으로 바꾸지 않습니다.
"""
import os
import json
import shutil
import tempfile
import unittest
import sys
import datetime as dt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from widget import config as cfg, model, notes, storage, winapi, updater, quickadd  # noqa: E402
from widget.ui import kit, modal, dialogs, import_export, categories, app  # noqa: E402

TODAY = dt.date.today()
WS = model.monday_of(TODAY)
FAR = WS + dt.timedelta(days=16)


def _md(d):
    return f"{d.month}/{d.day}"


def sample_note():
    """실제 사용하는 메모와 같은 형식의 예시 (날짜는 오늘 기준으로 생성)"""
    fri, sun = WS + dt.timedelta(days=4), WS + dt.timedelta(days=6)
    return f"""====== [ 동아리 ] ======
[스터디, ~{_md(sun)} 일]
⦁    5주차 발표 자료 제출

[축제, {_md(fri)} 금]
⦁    0900~ 부스 운영

[기말, ~{_md(FAR)}]
⦁    [자료구조] 시험

====== [ 학교 일정 ] ======
<월요일>
⦁    -
<화요일>
⦁    -
<수요일>
⦁    운영체제 복습
⦁    ✓ 네트워크 과제

<목요일>
⦁    영어 단어

<일요일>
⦁    -


---- [시험 준비] ----
⦁    [자료구조] 요약 노트
⦁    [운영체제] 기출 풀기 ~{_md(FAR)}
⦁    ✓ [영어] 단어장



---- [방학 계획] ----
⦁    자격증 공부 **
⦁    *여행가기*
⦁    포트폴리오 정리
"""


def fresh():
    return model.with_defaults({})


def imported(text, ws=WS, data=None):
    data = data if data is not None else fresh()
    notes.merge_import(data, notes.plan_import(text, ws), ws)
    return data


def snapshot(data):
    week = sorted((k, it["text"], it.get("category"), it.get("label"), bool(it.get("due")),
                   bool(it.get("deadline")), bool(it.get("important")), bool(it.get("done")))
                  for k, lst in data["items"].items() for it in lst)
    lists = [(L["name"], [(it["text"], bool(it.get("important")), bool(it.get("done")),
                           it.get("due_date")) for it in L["items"]]) for L in data["lists"]]
    return week, lists


class ParserTest(unittest.TestCase):
    def setUp(self):
        self.res = notes.parse_sticky_note(sample_note())

    def test_weekday_items_strip_bullets_and_skip_placeholders(self):
        got = [(e["widx"], e["text"], e["done"]) for e in self.res["weekday"]]
        self.assertEqual(got, [(2, "운영체제 복습", False), (2, "네트워크 과제", True),
                               (3, "영어 단어", False)])

    def test_sections(self):
        self.assertEqual(self.res["sections"], ["동아리", "학교 일정"])
        self.assertEqual(self.res["day_sections"], ["학교 일정"])

    def test_dated_groups_label_and_deadline(self):
        d = {e["label"]: e for e in self.res["dated"]}
        self.assertTrue(d["스터디"]["deadline"])
        self.assertFalse(d["축제"]["deadline"])
        self.assertEqual(d["축제"]["date"], WS + dt.timedelta(days=4))
        self.assertEqual(d["기말"]["text"], "[자료구조] 시험")

    def test_lists_due_done_important(self):
        self.assertEqual([L["name"] for L in self.res["lists"]], ["시험 준비", "방학 계획"])
        exam = self.res["lists"][0]["items"]
        self.assertEqual(exam[1]["text"], "[운영체제] 기출 풀기")
        self.assertEqual(exam[1]["due_date"], model.iso(FAR))
        self.assertTrue(exam[2]["done"])
        plan = self.res["lists"][1]["items"]
        self.assertEqual([(i["text"], i["important"]) for i in plan],
                         [("자격증 공부", True), ("여행가기", True), ("포트폴리오 정리", False)])

    def test_clean_text(self):
        self.assertEqual(notes.clean_text("✓ 할 일 **"), ("할 일", True, True))
        self.assertEqual(notes.clean_text("  보통   항목 "), ("보통 항목", False, False))


class ImportExportTest(unittest.TestCase):
    def test_round_trip_is_lossless_and_stable(self):
        a = imported(sample_note())
        a["lists"][1]["items"][2]["done"] = True
        out1 = notes.export_note(a, WS)
        b = imported(out1)
        self.assertEqual(snapshot(a), snapshot(b))
        self.assertEqual(out1, notes.export_note(b, WS))

    def test_reimport_keeps_checkmarks(self):
        data = imported(sample_note())
        thu = model.iso(WS + dt.timedelta(days=3))
        data["items"][thu][0]["done"] = True
        data["lists"][1]["items"][0]["done"] = True
        imported(sample_note(), data=data)
        self.assertTrue(data["items"][thu][0]["done"])
        self.assertTrue(data["lists"][1]["items"][0]["done"])

    def test_other_week_item_saved_once_with_deadline(self):
        data = imported(sample_note())
        imported(sample_note(), data=data)
        far = data["items"][model.iso(FAR)]
        self.assertEqual(len(far), 1)
        self.assertTrue(far[0]["due"] and far[0]["deadline"])

    def test_import_into_next_week(self):
        nxt = WS + dt.timedelta(days=7)
        data = imported(sample_note(), ws=nxt)
        wed = data["items"][model.iso(nxt + dt.timedelta(days=2))]
        self.assertEqual([i["text"] for i in wed], ["운영체제 복습", "네트워크 과제"])


class DataSafetyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.saved = {k: getattr(cfg, k) for k in ("DATA_DIR", "DATA_FILE", "BACKUP_DIR", "LOG_FILE")}
        cfg.DATA_DIR = self.tmp
        cfg.DATA_FILE = os.path.join(self.tmp, "schedule.json")
        cfg.BACKUP_DIR = os.path.join(self.tmp, "backups")
        cfg.LOG_FILE = os.path.join(self.tmp, "error.log")

    def tearDown(self):
        for k, v in self.saved.items():
            setattr(cfg, k, v)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _write(self, path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def test_corrupt_file_recovers_from_latest_backup(self):
        old, good = fresh(), fresh()
        good["lists"] = [{"name": "최신 백업", "items": []}]
        self._write(os.path.join(cfg.BACKUP_DIR, "schedule-2026-01-01.json"), json.dumps(old))
        self._write(os.path.join(cfg.BACKUP_DIR, "schedule-2026-01-02.json"), json.dumps(good))
        self._write(cfg.DATA_FILE, '{ "items": ')                 # 깨진 파일
        data, notice = storage.load_data()
        self.assertEqual(data["lists"][0]["name"], "최신 백업")
        self.assertIn("2026-01-02", notice)
        corrupt = [n for n in os.listdir(self.tmp) if n.startswith("schedule.corrupt-")]
        self.assertEqual(len(corrupt), 1)
        self.assertTrue(os.path.exists(cfg.LOG_FILE))

    def test_corrupt_file_without_backup_is_preserved(self):
        self._write(cfg.DATA_FILE, "not json")
        data, notice = storage.load_data()
        self.assertEqual(data["items"], {})
        self.assertIsNotNone(notice)
        corrupt = [n for n in os.listdir(self.tmp) if n.startswith("schedule.corrupt-")]
        with open(os.path.join(self.tmp, corrupt[0]), encoding="utf-8") as f:
            self.assertEqual(f.read(), "not json")

    def test_daily_backup_and_prune(self):
        for i in range(20):
            self._write(os.path.join(cfg.BACKUP_DIR, f"schedule-2000-01-{i + 1:02d}.json"), "{}")
        storage.save_data(fresh())        # 파일이 없을 땐 백업할 것도 없음
        storage.save_data(fresh())        # 오늘 첫 백업 + 오래된 것 정리
        names = sorted(os.listdir(cfg.BACKUP_DIR))
        self.assertEqual(len(names), cfg.BACKUP_KEEP)
        self.assertIn(f"schedule-{TODAY:%Y-%m-%d}.json", names)

    def test_backup_once_per_day(self):
        storage.save_data(fresh())
        storage.save_data(fresh())
        first = fresh()
        first["lists"] = [{"name": "나중 변경", "items": []}]
        storage.save_data(first)
        with open(os.path.join(cfg.BACKUP_DIR, f"schedule-{TODAY:%Y-%m-%d}.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["lists"], [])      # 그날 처음 상태가 유지됨


class OperationsTest(unittest.TestCase):
    def test_carry_over_moves_only_unfinished_plain_items(self):
        data = fresh()
        y = TODAY - dt.timedelta(days=1)
        a = {"id": "a", "text": "어제 할 일", "done": False}
        b = {"id": "b", "text": "끝낸 일", "done": True}
        c = {"id": "c", "text": "마감 지난 일", "done": False, "due": True}
        data["items"][model.iso(y)] = [a, b, c]
        self.assertEqual([it["id"] for _, it in model.carry_over_candidates(data, TODAY)], ["a"])
        self.assertEqual(model.carry_over(data, TODAY), 1)
        self.assertEqual([i["id"] for i in data["items"][model.iso(TODAY)]], ["a"])
        self.assertEqual([i["id"] for i in data["items"][model.iso(y)]], ["b", "c"])

    def test_move_item_removes_empty_day(self):
        data = fresh()
        it = {"id": "x", "text": "t"}
        data["items"]["2026-01-05"] = [it]
        model.move_item(data, "2026-01-05", it, dt.date(2026, 1, 6))
        self.assertNotIn("2026-01-05", data["items"])
        self.assertEqual(data["items"]["2026-01-06"], [it])

    def test_progress(self):
        data = imported(sample_note())
        self.assertEqual(model.week_progress(data, WS), (1, 5))
        self.assertEqual(model.list_progress(data), (1, 6))

    def test_dday_info(self):
        self.assertEqual(kit.dday_info(TODAY)[0], "D-day")
        self.assertEqual(kit.dday_info(TODAY + dt.timedelta(days=3))[0], "D-3")
        self.assertEqual(kit.dday_info(TODAY - dt.timedelta(days=2))[0], "D+2")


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


class RecurringTest(unittest.TestCase):
    def setUp(self):
        self.data = fresh()
        self.rule = model.add_recurring(self.data, "헬스", "운동", [0, 2, 4], WS)
        self.end = WS + dt.timedelta(days=6)

    def week_texts(self, ws=WS):
        return {i: [it["text"] for it in self.data["items"].get(model.iso(ws + dt.timedelta(days=i)), [])]
                for i in range(7)}

    def test_materialize_once_per_day(self):
        self.assertEqual(model.materialize_recurring(self.data, WS, self.end), 3)
        self.assertEqual(model.materialize_recurring(self.data, WS, self.end), 0)
        w = self.week_texts()
        self.assertEqual([i for i in range(7) if w[i]], [0, 2, 4])

    def test_not_before_start(self):
        self.rule["start"] = model.iso(WS + dt.timedelta(days=3))
        model.materialize_recurring(self.data, WS, self.end)
        self.assertEqual([i for i, t in self.week_texts().items() if t], [4])

    def test_deleted_or_moved_occurrence_not_recreated(self):
        model.materialize_recurring(self.data, WS, self.end)
        mon, wed = model.iso(WS), model.iso(WS + dt.timedelta(days=2))
        it = self.data["items"][mon][0]
        model.skip_occurrence(self.data, it)
        self.data["items"].pop(mon)
        moved = self.data["items"][wed][0]
        model.reorder_item(self.data, wed, moved, model.iso(WS + dt.timedelta(days=3)), 0)
        self.assertEqual(model.materialize_recurring(self.data, WS, self.end), 0)

    def test_end_recurring_drops_future_unfinished(self):
        nxt = WS + dt.timedelta(days=7)
        model.materialize_recurring(self.data, WS, nxt + dt.timedelta(days=6))
        self.data["items"][model.iso(nxt)][0]["done"] = True            # 완료한 건 남김
        model.end_recurring(self.data, self.rule["id"], WS + dt.timedelta(days=2))
        self.assertEqual(model.materialize_recurring(self.data, WS, nxt + dt.timedelta(days=6)), 0)
        days = sorted(k for k, lst in self.data["items"].items() for it in lst)
        self.assertEqual(days, [model.iso(WS), model.iso(WS + dt.timedelta(days=2)), model.iso(nxt)])

    def test_update_changes_future_text_and_weekdays(self):
        model.materialize_recurring(self.data, WS, self.end)
        self.data["items"][model.iso(WS)][0]["done"] = True
        model.update_recurring(self.data, self.rule["id"], WS, "헬스 1시간", "운동", [0, 4])
        model.materialize_recurring(self.data, WS, self.end)
        w = self.week_texts()
        self.assertEqual(w[0], ["헬스"])               # 이미 완료한 건 그대로
        self.assertEqual(w[2], [])                     # 뺀 요일은 사라짐
        self.assertEqual(w[4], ["헬스 1시간"])

    def test_not_carried_over(self):
        y = TODAY - dt.timedelta(days=1)
        self.rule["start"] = model.iso(y)
        self.rule["weekdays"] = [y.weekday()]
        model.materialize_recurring(self.data, y, y)
        self.assertEqual(model.carry_over_candidates(self.data, TODAY), [])

    def test_export_import_round_trip_keeps_link(self):
        model.materialize_recurring(self.data, WS, self.end)
        note = notes.export_note(self.data, WS)
        self.assertIn("헬스 (매주)", note)
        again = imported(note, data=self.data)
        model.materialize_recurring(again, WS, self.end)
        self.assertEqual(len(again["recurring"]), 1)
        w = self.week_texts()
        self.assertEqual([i for i in range(7) if w[i]], [0, 2, 4])
        self.assertTrue(all(len(t) <= 1 for t in w.values()))       # 중복 없음
        self.assertEqual(note, notes.export_note(again, WS))

    def test_import_without_repeat_lines_keeps_recurring(self):
        model.materialize_recurring(self.data, WS, self.end)
        imported("====== [ 학교 ] ======\n<화요일>\n⦁    과제\n", data=self.data)
        model.materialize_recurring(self.data, WS, self.end)
        w = self.week_texts()
        self.assertEqual(w[0], ["헬스"])
        self.assertEqual(w[1], ["과제"])

    def test_repeat_mark_in_note_creates_rule(self):
        data = imported("====== [ 운동 ] ======\n<월요일>\n⦁    요가 (매주)\n<목요일>\n⦁    요가 (매주)\n")
        self.assertEqual(len(data["recurring"]), 1)
        self.assertEqual(data["recurring"][0]["weekdays"], [0, 3])
        nxt = WS + dt.timedelta(days=7)
        model.materialize_recurring(data, nxt, nxt + dt.timedelta(days=6))
        self.assertEqual([it["text"] for it in data["items"][model.iso(nxt + dt.timedelta(days=3))]], ["요가"])


class HistoryTest(unittest.TestCase):
    def test_undo_redo(self):
        data = fresh()
        h = model.History(data)
        data["items"]["2026-01-05"] = [{"id": "a", "text": "첫 일정"}]
        self.assertTrue(h.record(data, "추가"))
        data["items"]["2026-01-05"][0]["done"] = True
        h.record(data, "완료 체크")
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
        h = model.History(data)
        data["window"]["px"] = 10
        self.assertFalse(h.record(data, "창 이동"))
        data["items"]["x"] = []
        self.assertFalse(h.record(data, None))           # 자동 생성은 기록 안 함
        self.assertEqual(h.undo_stack, [])

    def test_undo_keeps_window_and_new_change_clears_redo(self):
        data = fresh()
        h = model.History(data)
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
        h = model.History(data, limit=5)
        for i in range(12):
            data["items"][str(i)] = []
            h.record(data, "추가")
        self.assertEqual(len(h.undo_stack), 5)


class CategoryTest(unittest.TestCase):
    def setUp(self):
        self.d = imported(sample_note())
        self.d["items"].setdefault(model.iso(TODAY), []).append(
            {"id": "x", "text": "헬스", "category": "운동", "done": False})
        model.add_recurring(self.d, "수업", "학교 일정", [0], TODAY)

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


class DayRollTest(unittest.TestCase):
    def test_monday_rollover(self):
        sun = WS + dt.timedelta(days=6)
        mon = sun + dt.timedelta(days=1)
        self.assertEqual(model.rolled_week(WS, sun, mon), mon)            # 이번 주 보던 중 → 새 주
        self.assertEqual(model.rolled_week(WS - dt.timedelta(weeks=1), sun, mon),
                         WS - dt.timedelta(weeks=1))                      # 다른 주 보던 중 → 그대로
        self.assertEqual(model.rolled_week(WS, WS, WS + dt.timedelta(days=1)), WS)


class WidgetSmokeTest(unittest.TestCase):
    """실제 위젯 화면을 (보이지 않게) 띄워 주요 화면을 한 번씩 그려 봄 — 새로고침 전에
    화면 코드가 시작하다 죽는 버그를 잡기 위함. 데이터는 임시 폴더에만 씀."""

    def setUp(self):
        try:
            import tkinter as tk
            self.root = tk.Tk()
        except Exception as e:
            self.skipTest(f"화면 없음: {e}")
        self.root.withdraw()
        self.tmp = tempfile.mkdtemp()
        names = ("DATA_DIR", "DATA_FILE", "BACKUP_DIR", "FALLBACK_DIR", "LOG_FILE")
        self.saved = {k: getattr(cfg, k) for k in names}
        self.saved_fn = [(modal, "create", modal.create), (modal, "place", modal.place),
                         (winapi, "startup_dir", winapi.startup_dir)]
        winapi.startup_dir = lambda: os.path.join(self.tmp, "startup")   # 실제 시작프로그램은 안 건드림
        cfg.DATA_DIR = self.tmp
        cfg.DATA_FILE = os.path.join(self.tmp, "schedule.json")
        cfg.BACKUP_DIR = os.path.join(self.tmp, "backups")
        cfg.FALLBACK_DIR = os.path.join(self.tmp, "fallback")
        cfg.LOG_FILE = os.path.join(self.tmp, "error.log")
        create, place = modal.create, modal.place

        def hidden_modal(a):                      # 대화상자도 화면에 안 보이게
            top, wrap = create(a)
            top.attributes("-alpha", 0.0)
            return top, wrap

        def offscreen_place(a, top, w, y):
            place(a, top, w, y)
            top.geometry("+-20000+-20000")
        modal.create, modal.place = hidden_modal, offscreen_place

        class Quiet(app.ScheduleWidget):           # 단축키 · 업데이트 · 바탕화면 감시는 끔
            def _start_hotkey(self): pass
            def _watch_desktop(self): pass
            def check_update(self, manual=False): pass
            def _mark_good(self): pass
            # 실제 클립보드는 건드리지 않음 (테스트용 가짜 클립보드)
            fake_clip = ""
            def copy_to_clipboard(self, text):
                self._remember_clip(text)
                self.fake_clip = text
            def _clip_text(self):
                return self.fake_clip
            def _place_window(self):
                super()._place_window()
                self._set_geo(-20000, -20000, self.W, self._geo[3])
        self.Quiet = Quiet

    def tearDown(self):
        try:
            self.root.destroy()
        except Exception:
            pass
        for k, v in self.saved.items():
            setattr(cfg, k, v)
        for mod, k, v in self.saved_fn:
            setattr(mod, k, v)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_widget_screens(self):
        self.assertNotEqual(cfg.DATA_FILE, self.saved["DATA_FILE"])
        app = self.Quiet(self.root)
        app.root.clipboard_get = lambda: app._clip_text()
        app.root.clipboard_clear = app.root.clipboard_append = lambda *a, **k: None
        app.apply_import(sample_note(), WS)
        app.save_item(TODAY, None, "헬스", "운동", False, [TODAY.weekday()])
        app.shift_week(1)
        app.shift_week(-1)
        app.goto_today()
        app.set_tab("all")
        app.set_tab("week")
        app.toggle_compact()
        app.toggle_compact()
        app.undo()
        app.redo()
        app._roll_day(TODAY + dt.timedelta(days=7))
        self.assertEqual(app.week_start, WS + dt.timedelta(days=7))
        app._roll_day(TODAY)
        it = app.data["items"][model.iso(TODAY)][0]
        dlg = dialogs.ItemDialog(app, TODAY, it)
        cats = categories.CategoryDialog(app, on_close=dlg._cats_changed)
        cats._new()
        cats.rows[-1]["entry"].insert(0, "알바")
        cats._toggle_palette(cats.rows[0])
        cats._set_color(cats.rows[0], cfg.IMPORT_PALETTE[3])
        cats._clean()
        cats._save()
        self.assertIn("알바", [c["name"] for c in app.data["categories"]])
        self.assertIn(dlg.cat, [c["name"] for c in app.data["categories"]])
        dlg._save()
        # 빠른 추가: 입력 → 미리보기 → Enter → 그 날짜에 들어가고 입력줄은 비워짐
        app.focus_quick()
        app.q_entry.insert(0, "내일 보고서 ** #운동")
        app._quick_update()
        app._quick_submit()
        tomorrow = app.data["items"][model.iso(TODAY + dt.timedelta(days=1))]
        self.assertEqual((tomorrow[-1]["text"], tomorrow[-1]["important"], tomorrow[-1]["category"]),
                         ("보고서", True, "운동"))
        self.assertEqual(app.q_entry.get(), "")
        app.toggle_compact()
        app.q_entry.insert(0, "매주 화목 헬스")
        app._quick_update()
        app._quick_submit()
        app.toggle_compact()
        self.assertTrue(any(r["text"] == "헬스" for r in app.data["recurring"]))
        app._quick_clear()
        # 자동 실행: 꺼져 있으면 알림줄로 '켜기' 제안
        app._hide_snack()
        app._check_autostart()
        self.assertEqual(app.snack_btn.cget("text"), "켜기")
        app._hide_snack()
        # 클립보드 메모: 새 메모면 한 번만 제안, 가져온 메모 · 내가 보낸 메모는 제안 안 함
        note2 = sample_note().replace("영어 단어", "영어 단어 2회독")
        app.fake_clip = note2
        app._clip_at = 0
        app._clip_check()
        self.assertEqual(app.snack_btn.cget("text"), "가져오기")
        app._hide_snack()
        app._clip_at = 0
        app._clip_check()
        self.assertIsNone(app._snack_job)
        app.fake_clip = sample_note()
        app._clip_at = 0
        app._clip_check()
        self.assertIsNone(app._snack_job)
        import_export.ExportDialog(app).top.destroy()
        app._clip_at = 0
        app._clip_check()
        self.assertIsNone(app._snack_job)
        for T in (import_export.ImportDialog, import_export.ExportDialog):
            w = T(app)
            modal.close(w.top)
        self.root.update_idletasks()
        self.assertFalse(os.path.exists(cfg.LOG_FILE), "error.log 에 기록됨")
        self.assertTrue(os.path.exists(cfg.DATA_FILE))


class ClipNoteTest(unittest.TestCase):
    def test_looks_like_note(self):
        self.assertTrue(notes.looks_like_note(sample_note()))
        self.assertTrue(notes.looks_like_note("---- [방학 계획] ----\n⦁ 운전면허"))
        self.assertFalse(notes.looks_like_note("그냥 복사한 글\n- 항목 하나"))
        self.assertFalse(notes.looks_like_note("====== [ 빈 섹션 ] ======\n"))
        self.assertFalse(notes.looks_like_note(""))

    def test_clip_key_ignores_newline_style(self):
        a = sample_note()
        self.assertEqual(notes.clip_key(a), notes.clip_key(a.replace("\n", "\r\n") + "\n\n"))
        self.assertNotEqual(notes.clip_key(a), notes.clip_key(a + "x"))


class AutostartTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.saved = winapi.startup_dir
        winapi.startup_dir = lambda: self.tmp

    def tearDown(self):
        winapi.startup_dir = self.saved
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_state(self):
        self.assertEqual(winapi.autostart_state(), "off")
        with open(winapi.autostart_lnk(), "wb") as f:
            f.write(b"xx" + cfg.SCRIPT.upper().encode("utf-16-le") + b"yy")
        self.assertEqual(winapi.autostart_state(), "on")
        with open(winapi.autostart_lnk(), "wb") as f:
            f.write(r"C:\other\schedule_widget.pyw".encode("utf-16-le"))
        self.assertEqual(winapi.autostart_state(), "other")
        self.assertTrue(winapi.write_autostart(False))
        self.assertEqual(winapi.autostart_state(), "off")

    @unittest.skipUnless(os.name == "nt", "Windows 전용")
    def test_real_shortcut(self):
        self.assertTrue(winapi.write_autostart(True))
        self.assertEqual(winapi.autostart_state(), "on")


class UpdaterTest(unittest.TestCase):
    """코드 묶음(실행 파일 + widget/ 패키지)을 한 덩어리로 검사 · 보관하는지"""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.saved = {k: getattr(cfg, k) for k in ("APP_DIR", "FALLBACK_DIR", "FALLBACK_MODE")}
        cfg.APP_DIR = self.tmp
        cfg.FALLBACK_DIR = os.path.join(self.tmp, "data", "fallback")
        cfg.FALLBACK_MODE = False
        for rel in ("schedule_widget.pyw", "widget/__init__.py", "widget/ui/app.py",
                    "widget/__pycache__/x.py", "tests/test_x.py"):
            self._write(rel, "x = 1\n")

    def tearDown(self):
        for k, v in self.saved.items():
            setattr(cfg, k, v)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _write(self, rel, text):
        path = os.path.join(self.tmp, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def test_code_files_and_signature(self):
        self.assertEqual(updater.code_files(self.tmp),
                         ["schedule_widget.pyw", "widget/__init__.py", "widget/ui/app.py"])
        before = updater.code_signature()
        self._write("widget/ui/app.py", "x = 2\n")             # 패키지 안만 바뀌어도 감지
        self.assertNotEqual(before, updater.code_signature())
        self.assertTrue(updater.script_compiles())

    def test_fallback_copies_whole_bundle(self):
        updater.save_fallback()
        self.assertEqual(updater.code_files(cfg.FALLBACK_DIR), updater.code_files(self.tmp))
        self.assertEqual(updater.code_signature(cfg.FALLBACK_DIR), updater.code_signature())
        launched = []
        saved_spawn = updater.spawn
        updater.spawn = lambda args: launched.append(args) or True
        try:
            self.assertFalse(updater.launch_fallback())         # 지금 코드와 같으면 실행 안 함
            self._write("widget/ui/app.py", "x = 2\n")
            self.assertTrue(updater.launch_fallback())
        finally:
            updater.spawn = saved_spawn
        self.assertEqual(launched[0][0], os.path.join(cfg.FALLBACK_DIR, "schedule_widget.pyw"))
        self.assertIn("--fallback", launched[0])


class QuickAddTest(unittest.TestCase):
    WED = dt.date(2026, 12, 2)                    # 수요일 기준
    CATS = [{"name": "공부", "color": "#000"}, {"name": "운동", "color": "#000"},
            {"name": "학교 일정", "color": "#000"}]

    def q(self, line):
        return quickadd.parse_quick(line, self.WED, self.CATS, "공부")

    def when(self, line):
        p = self.q(line)
        return (p["text"], p["date"] - self.WED)

    def test_dates(self):
        D = dt.timedelta
        self.assertEqual(self.when("과제 제출"), ("과제 제출", D(0)))
        self.assertEqual(self.when("내일 과제"), ("과제", D(1)))
        self.assertEqual(self.when("모레 영화"), ("영화", D(2)))
        self.assertEqual(self.when("금 동아리 회의"), ("동아리 회의", D(2)))
        self.assertEqual(self.when("월요일 발표"), ("발표", D(5)))       # 지난 요일 → 다음 주
        self.assertEqual(self.when("다음주 금 회식"), ("회식", D(9)))
        self.assertEqual(self.when("다음 주 월 발표"), ("발표", D(5)))
        self.assertEqual(self.when("12/5 영화"), ("영화", D(3)))
        self.assertEqual(self.when("매출 월말 정리"), ("매출 월말 정리", D(0)))  # 중간 말은 그대로

    def test_flags(self):
        p = self.q("보고서 ~12/5 ** #운동")
        self.assertEqual((p["text"], p["date"], p["due"], p["important"], p["category"]),
                         ("보고서", dt.date(2026, 12, 5), True, True, "운동"))
        self.assertEqual(self.q("공부 #학교")["category"], "학교 일정")      # 앞글자로 찾기
        p = self.q("새 일 #알바")
        self.assertEqual((p["category"], p["new_category"]), ("알바", True))
        self.assertIsNone(self.q("내일"))
        self.assertIsNone(self.q("  ** ~12/9 "))

    def test_repeat(self):
        p = self.q("매주 화목 헬스")
        self.assertEqual((p["text"], p["weekdays"], p["date"]), ("헬스", [1, 3], dt.date(2026, 12, 3)))
        self.assertEqual(self.q("매주 수영")["weekdays"], [2])


if __name__ == "__main__":
    unittest.main()
