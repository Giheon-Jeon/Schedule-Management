"""Sticky Notes 메모 ↔ 일정 — 해석 · 가져오기 · 내보내기 · 클립보드 판별"""
import unittest
import datetime as dt

from helpers import WS, FAR, sample_note, imported, snapshot
from widget import notes
from widget.dates import iso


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
        self.assertEqual(exam[1]["due_date"], iso(FAR))
        self.assertTrue(exam[2]["done"])
        plan = self.res["lists"][1]["items"]
        self.assertEqual([(i["text"], i["important"]) for i in plan],
                         [("자격증 공부", True), ("여행가기", True), ("포트폴리오 정리", False)])

    def test_clean_text(self):
        self.assertEqual(notes.clean_text("✓ 할 일 **"), ("할 일", True, True))
        self.assertEqual(notes.clean_text("  보통   항목 "), ("보통 항목", False, False))

    def test_split_tags(self):
        self.assertEqual(notes.split_tags({"text": "[자료구조] 복습", "label": "기말"}),
                         (["기말", "자료구조"], "복습"))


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
        thu = iso(WS + dt.timedelta(days=3))
        data["items"][thu][0]["done"] = True
        data["lists"][1]["items"][0]["done"] = True
        imported(sample_note(), data=data)
        self.assertTrue(data["items"][thu][0]["done"])
        self.assertTrue(data["lists"][1]["items"][0]["done"])

    def test_other_week_item_saved_once_with_deadline(self):
        data = imported(sample_note())
        imported(sample_note(), data=data)
        far = data["items"][iso(FAR)]
        self.assertEqual(len(far), 1)
        self.assertTrue(far[0]["due"] and far[0]["deadline"])

    def test_import_into_next_week(self):
        nxt = WS + dt.timedelta(days=7)
        data = imported(sample_note(), ws=nxt)
        wed = data["items"][iso(nxt + dt.timedelta(days=2))]
        self.assertEqual([i["text"] for i in wed], ["운영체제 복습", "네트워크 과제"])


class ClipNoteTest(unittest.TestCase):
    def test_looks_like_note(self):
        self.assertTrue(notes.looks_like_note(sample_note()))
        self.assertTrue(notes.looks_like_note("---- [방학 계획] ----\n⦁ 운전면허"))
        self.assertFalse(notes.looks_like_note("그냥 복사한 글\n- 항목 하나"))
        self.assertFalse(notes.looks_like_note("====== [ 빈 섹션 ] ======\n"))
        self.assertFalse(notes.looks_like_note(""))
        self.assertFalse(notes.looks_like_note(sample_note() * 200))      # 너무 긴 글

    def test_clip_key_ignores_newline_style(self):
        a = sample_note()
        self.assertEqual(notes.clip_key(a), notes.clip_key(a.replace("\n", "\r\n") + "\n\n"))
        self.assertNotEqual(notes.clip_key(a), notes.clip_key(a + "x"))


if __name__ == "__main__":
    unittest.main()
