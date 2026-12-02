"""반복 일정 — 만들기 · 건너뛰기 · 끝내기 · 바꾸기 · 메모 왕복"""
import unittest
import datetime as dt

from helpers import TODAY, WS, fresh, imported
from widget import model, notes
from widget.dates import iso
from widget.recurring import (add_recurring, materialize_recurring, skip_occurrence,
                              end_recurring, update_recurring)


class RecurringTest(unittest.TestCase):
    def setUp(self):
        self.data = fresh()
        self.rule = add_recurring(self.data, "헬스", "운동", [0, 2, 4], WS)
        self.end = WS + dt.timedelta(days=6)

    def week_texts(self, ws=WS):
        return {i: [it["text"] for it in self.data["items"].get(iso(ws + dt.timedelta(days=i)), [])]
                for i in range(7)}

    def test_materialize_once_per_day(self):
        self.assertEqual(materialize_recurring(self.data, WS, self.end), 3)
        self.assertEqual(materialize_recurring(self.data, WS, self.end), 0)
        w = self.week_texts()
        self.assertEqual([i for i in range(7) if w[i]], [0, 2, 4])

    def test_not_before_start(self):
        self.rule["start"] = iso(WS + dt.timedelta(days=3))
        materialize_recurring(self.data, WS, self.end)
        self.assertEqual([i for i, t in self.week_texts().items() if t], [4])

    def test_deleted_or_moved_occurrence_not_recreated(self):
        materialize_recurring(self.data, WS, self.end)
        mon, wed = iso(WS), iso(WS + dt.timedelta(days=2))
        skip_occurrence(self.data, self.data["items"][mon][0])
        self.data["items"].pop(mon)
        moved = self.data["items"][wed][0]
        model.reorder_item(self.data, wed, moved, iso(WS + dt.timedelta(days=3)), 0)
        self.assertEqual(materialize_recurring(self.data, WS, self.end), 0)

    def test_end_recurring_drops_future_unfinished(self):
        nxt = WS + dt.timedelta(days=7)
        materialize_recurring(self.data, WS, nxt + dt.timedelta(days=6))
        self.data["items"][iso(nxt)][0]["done"] = True            # 완료한 건 남김
        end_recurring(self.data, self.rule["id"], WS + dt.timedelta(days=2))
        self.assertEqual(materialize_recurring(self.data, WS, nxt + dt.timedelta(days=6)), 0)
        days = sorted(k for k, lst in self.data["items"].items() for it in lst)
        self.assertEqual(days, [iso(WS), iso(WS + dt.timedelta(days=2)), iso(nxt)])

    def test_update_changes_future_text_and_weekdays(self):
        materialize_recurring(self.data, WS, self.end)
        self.data["items"][iso(WS)][0]["done"] = True
        update_recurring(self.data, self.rule["id"], WS, "헬스 1시간", "운동", [0, 4])
        materialize_recurring(self.data, WS, self.end)
        w = self.week_texts()
        self.assertEqual(w[0], ["헬스"])               # 이미 완료한 건 그대로
        self.assertEqual(w[2], [])                     # 뺀 요일은 사라짐
        self.assertEqual(w[4], ["헬스 1시간"])

    def test_not_carried_over(self):
        y = TODAY - dt.timedelta(days=1)
        self.rule["start"] = iso(y)
        self.rule["weekdays"] = [y.weekday()]
        materialize_recurring(self.data, y, y)
        self.assertEqual(model.carry_over_candidates(self.data, TODAY), [])

    def test_export_import_round_trip_keeps_link(self):
        materialize_recurring(self.data, WS, self.end)
        note = notes.export_note(self.data, WS)
        self.assertIn("헬스 (매주)", note)
        again = imported(note, data=self.data)
        materialize_recurring(again, WS, self.end)
        self.assertEqual(len(again["recurring"]), 1)
        w = self.week_texts()
        self.assertEqual([i for i in range(7) if w[i]], [0, 2, 4])
        self.assertTrue(all(len(t) <= 1 for t in w.values()))       # 중복 없음
        self.assertEqual(note, notes.export_note(again, WS))

    def test_import_without_repeat_lines_keeps_recurring(self):
        materialize_recurring(self.data, WS, self.end)
        imported("====== [ 학교 ] ======\n<화요일>\n⦁    과제\n", data=self.data)
        materialize_recurring(self.data, WS, self.end)
        w = self.week_texts()
        self.assertEqual(w[0], ["헬스"])
        self.assertEqual(w[1], ["과제"])

    def test_repeat_mark_in_note_creates_rule(self):
        data = imported("====== [ 운동 ] ======\n<월요일>\n⦁    요가 (매주)\n<목요일>\n⦁    요가 (매주)\n")
        self.assertEqual(len(data["recurring"]), 1)
        self.assertEqual(data["recurring"][0]["weekdays"], [0, 3])
        nxt = WS + dt.timedelta(days=7)
        materialize_recurring(data, nxt, nxt + dt.timedelta(days=6))
        self.assertEqual([it["text"] for it in data["items"][iso(nxt + dt.timedelta(days=3))]],
                         ["요가"])


if __name__ == "__main__":
    unittest.main()
