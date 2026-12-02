"""빠른 추가 한 줄 해석 · 날짜 도우미"""
import unittest
import datetime as dt

import helpers  # noqa: F401  (저장소 경로 추가)
from widget import quickadd
from widget.dates import make_date, parse_md, md, weekdays_text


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
        self.assertEqual(self.when("1/3 신년회"), ("신년회", D(32)))      # 해 넘김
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
        self.assertEqual((p["text"], p["weekdays"], p["date"]),
                         ("헬스", [1, 3], dt.date(2026, 12, 3)))
        self.assertEqual(self.q("매주 수영")["weekdays"], [2])


class DatesTest(unittest.TestCase):
    def test_make_date_picks_nearest_year(self):
        today = dt.date(2026, 12, 2)
        self.assertEqual(make_date(1, 10, today), dt.date(2027, 1, 10))
        self.assertEqual(make_date(7, 1, today), dt.date(2026, 7, 1))
        self.assertIsNone(make_date(2, 30, today))

    def test_parse_and_format(self):
        self.assertIsNotNone(parse_md("마감 12/15"))
        self.assertIsNone(parse_md("없음"))
        self.assertIsNone(parse_md("13/40"))
        self.assertEqual(md(dt.date(2026, 11, 29)), "11/29 (일)")
        self.assertEqual(weekdays_text([1, 3]), "화목")


if __name__ == "__main__":
    unittest.main()
