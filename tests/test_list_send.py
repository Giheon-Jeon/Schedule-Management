"""전체 목록 → 주간으로 옮기기 (우클릭 하위 메뉴 · 다른 날짜 입력)"""
import datetime as dt

import test_ui
from helpers import TODAY, WS, TempDataCase, sample_note
from widget.dates import iso, md, monday_of
from widget.ui import actions, dialogs


class ListSendTest(TempDataCase):
    def setUp(self):
        test_ui.WidgetSmokeTest.setUp(self)                        # 숨긴 위젯 self.app
        self.app.apply_import(sample_note(), WS)
        self.app.set_tab("all")
        self.L = self.app.data["lists"][0]                          # 시험 준비
        self.dialogs = []
        made = self.dialogs

        class Recorded(dialogs.TextDialog):
            def __init__(dlg, *a, **k):
                made.append(dlg)
                super().__init__(*a, **k)
        self.patch(actions, "TextDialog", Recorded)

    def tearDown(self):
        test_ui.WidgetSmokeTest.tearDown(self)

    def choices(self, it):
        sub = dict((e[0], e[1]) for e in self.app._list_item_entries(self.L, it) if e)["주간으로 옮기기"]
        return [e for e in sub if e]

    def test_menu_lists_rest_of_week_and_next_week(self):
        it = self.L["items"][0]
        labels = [label for label, _ in self.choices(it)]
        rest = 7 - TODAY.weekday()
        self.assertEqual(labels[0], f"오늘  {md(TODAY)}")
        self.assertEqual(labels[1], f"내일  {md(TODAY + dt.timedelta(days=1))}")
        next_mon = monday_of(TODAY) + dt.timedelta(days=7)
        self.assertEqual(len(labels), rest + 7 + 1)                 # 이번 주 남은 날 + 다음 주 + 다른 날짜
        self.assertIn(md(next_mon + dt.timedelta(days=6)), labels[-2])
        self.assertEqual(labels[-1], "다른 날짜…")
        menu = self.app._menu(self.app._list_item_entries(self.L, it))      # 실제 Tk 메뉴로도 만들어짐
        self.assertEqual(menu.type(0), "cascade")
        menu.destroy()

    def test_due_date_is_marked_and_send_moves_item(self):
        far = next(it for it in self.L["items"] if it.get("due_date"))
        labels = [label for label, _ in self.choices(far)]
        self.assertTrue(any(label.endswith("· 마감일") for label in labels))
        n = len(self.L["items"])
        dict(self.choices(far))["다른 날짜…"]()                   # 대화상자에 마감일이 미리 들어감
        dlg = self.dialogs[-1]
        self.assertEqual(dlg.entry.get(), f"{dt.date.fromisoformat(far['due_date']).month}/"
                                          f"{dt.date.fromisoformat(far['due_date']).day}")
        dlg._save()
        self.assertEqual(len(self.L["items"]), n - 1)
        moved = self.app.data["items"][far["due_date"]][-1]
        self.assertTrue(moved["due"] and moved["deadline"])
        self.app.undo()                                             # 되돌리면 목록으로 돌아옴
        self.assertEqual(len(self.app.data["lists"][0]["items"]), n)

    def test_bad_date_keeps_item(self):
        it = self.L["items"][0]
        n = len(self.L["items"])
        dict(self.choices(it))["다른 날짜…"]()
        dlg = self.dialogs[-1]
        dlg.entry.delete(0, "end")
        dlg.entry.insert(0, "언젠가")
        dlg._save()
        self.assertEqual(len(self.L["items"]), n)
        self.assertIn("날짜", self.app.lbl_status.cget("text"))
        self.choices(it)[0][1]()                                    # 오늘로
        self.assertEqual(self.app.data["items"][iso(TODAY)][-1]["text"], it["text"])
        self.assertIn("옮김", self.app.snack_msg.cget("text"))
