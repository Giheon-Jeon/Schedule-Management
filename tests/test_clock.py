"""시간 알아보기 · 그날 안의 시간순 정렬 · 화면 표시 · 메모로 보내면 쓴 그대로"""
import unittest
import datetime as dt

import test_ui
from helpers import TODAY, WS, TempDataCase, fresh, sample_note
from widget import model, notes
from widget.clock import parse_time, item_time, fmt
from widget.dates import iso


def t(text):
    r = parse_time(text)
    return (fmt(r[0], r[1]), r[2]) if r else None


class ParseTest(unittest.TestCase):
    def test_forms(self):
        cases = {
            "0900~ 부스 운영": ("09:00", "부스 운영"),
            "0900~1100 시험": ("09:00–11:00", "시험"),
            "14:00 면접": ("14:00", "면접"),
            "9:30 회의": ("09:30", "회의"),
            "오후 3시 반 회의": ("15:30", "회의"),
            "오전 11시 수업": ("11:00", "수업"),
            "3시 20분 약속": ("15:20", "약속"),          # 오전/오후 없는 1~6시는 오후
            "7시 아침 운동": ("07:00", "아침 운동"),
            "10시~12시 시험": ("10:00–12:00", "시험"),
            "오후 2시~4시 알바": ("14:00–16:00", "알바"),
            "11시~1시 점심": ("11:00–13:00", "점심"),
            "14시에 면접": ("14:00", "면접"),
            "오전 12시 자정": ("00:00", "자정"),
            "14:00": ("14:00", ""),
        }
        for text, want in cases.items():
            self.assertEqual(t(text), want, text)

    def test_not_times(self):
        for text in ("1500 단어 외우기", "2026 계획", "2시간 공부", "25:00 x", "0960~ x",
                     "1:1 면담", "과제 14:00 까지", "", "[운영체제] 복습"):
            self.assertIsNone(parse_time(text), text)
        self.assertEqual(t("3시 반성문"), ("15:00", "반성문"))      # '반' 뒤에 글이 붙으면 반 아님

    def test_after_subject_tag(self):
        self.assertEqual(item_time({"text": "[운영체제] 10:30 퀴즈"})[0], 10 * 60 + 30)
        self.assertIsNone(item_time({"text": "[운영체제] 퀴즈"}))


class SortTest(unittest.TestCase):
    def test_timed_first_in_time_order_rest_keep_order(self):
        d = fresh()
        for text in ("빨래", "14:00 면접", "장보기", "0900~ 부스", "오후 1시 점심"):
            model.add_entry(d, TODAY, text, "개인")
        self.assertEqual(model.sort_days(d), 1)
        day = d["items"][iso(TODAY)]
        self.assertEqual([it["text"] for it in day],
                         ["0900~ 부스", "오후 1시 점심", "14:00 면접", "빨래", "장보기"])
        self.assertEqual(model.sort_days(d), 0)                     # 이미 정렬됨

    def test_export_keeps_written_time(self):
        d = fresh()
        notes.merge_import(d, notes.plan_import(sample_note(), WS), WS)
        model.sort_days(d)
        self.assertIn("0900~ 부스 운영", notes.export_note(d, WS))


class TimeUITest(TempDataCase):
    def setUp(self):
        test_ui.WidgetSmokeTest.setUp(self)

    def tearDown(self):
        test_ui.WidgetSmokeTest.tearDown(self)

    def labels(self):
        out = []

        def walk(w):
            for ch in w.winfo_children():
                if ch.winfo_class() == "Label":
                    out.append(ch.cget("text"))
                walk(ch)
        walk(self.app.body)
        return out

    def test_added_item_shows_time_and_sorts(self):
        app = self.app
        app.add_item(TODAY, "빨래", "개인")
        app.focus_quick()
        app.q_entry.insert(0, "오늘 오후 3시 반 상담")
        app._quick_update()
        self.assertIn(" 15:30", [w.cget("text") for w in app.q_prev.winfo_children()[0].winfo_children()])
        app._quick_submit()
        day = app.data["items"][iso(TODAY)]
        self.assertEqual(day[0]["text"], "오후 3시 반 상담")          # 시간 있는 일정이 위로, 글은 그대로
        shown = self.labels()
        self.assertIn("15:30", shown)
        self.assertIn("상담", shown)
        app.undo()                                                     # 되돌려도 순서가 어긋나지 않음
        self.assertEqual([it["text"] for it in app.data["items"][iso(TODAY)]][-1], "빨래")
        app.toggle_compact()
        self.assertNotIn("15:30", self.labels())
        app.redo()
        self.assertIn("15:30", self.labels())                          # 작게 보기에서도 표시
        app.toggle_compact()

    def test_search_and_upcoming_show_time(self):
        app = self.app
        app.add_item(TODAY + dt.timedelta(days=2), "14:00 발표", "개인", due=True)
        self.assertTrue(any(s.endswith(" 14:00  마감") for s in self.labels()))   # 다가오는 일정
        app.open_search("발표")
        self.assertIn("14:00 발표", self.labels())
