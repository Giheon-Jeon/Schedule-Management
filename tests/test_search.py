"""찾기 화면 — Ctrl+F · 입력 · 결과로 가서 강조 · 닫기 · 어두운 화면으로 바꿔도 유지"""
import time
import datetime as dt

import test_ui
from helpers import TODAY, WS, TempDataCase, sample_note
from widget.dates import monday_of
from widget.theme import C


class Key:
    def __init__(self, widget, keycode):
        self.widget, self.keycode, self.state = widget, keycode, 0


class SearchUITest(TempDataCase):
    def setUp(self):
        test_ui.WidgetSmokeTest.setUp(self)
        self.app.apply_import(sample_note(), WS)
        self.app._hide_snack()

    def tearDown(self):
        test_ui.WidgetSmokeTest.tearDown(self)

    def type(self, text):
        self.app.s_entry.delete(0, "end")
        self.app.s_entry.insert(0, text)
        self.app._search_now()

    def texts(self):
        """결과 화면에 보이는 글자들"""
        out = []

        def walk(w):
            for ch in w.winfo_children():
                if ch.winfo_class() == "Label":
                    out.append(ch.cget("text"))
                walk(ch)
        walk(self.app.body)
        return out

    def test_ctrl_f_opens_and_finds_everywhere(self):
        app = self.app
        self.assertEqual(app._on_ctrl_key(Key(app.root, 70)), "break")
        self.assertEqual(app._search, "")
        self.assertTrue(app.nav_search.winfo_manager())
        self.assertFalse(app.nav_week.winfo_manager())
        self.assertFalse(app.qbar.winfo_manager())              # 찾는 동안 입력줄은 숨김
        self.assertTrue(any("찾아요" in t for t in self.texts()))
        self.type("운영체제")
        shown = self.texts()
        self.assertIn("전체 목록", shown)
        self.assertTrue(any("기출 풀기" in t for t in shown))
        self.assertTrue(any("운영체제 복습" in t for t in shown))
        self.type("없는낱말")
        self.assertTrue(any("없어요" in t for t in self.texts()))
        app.close_search()                                          # Esc
        self.assertIsNone(app._search)
        self.assertTrue(app.nav_week.winfo_manager())
        self.assertTrue(app.qbar.winfo_manager())

    def test_go_to_week_and_flash(self):
        app = self.app
        nxt = TODAY + dt.timedelta(days=21)
        app.add_item(nxt, "치과 예약", "기타")
        it = app.data["items"][nxt.isoformat()][-1]
        app.open_search()
        self.type("치과")
        app._search_first()                                       # Enter 와 같음: 첫 결과로
        self.assertIsNone(app._search)
        self.assertEqual((app.tab, app.week_start), ("week", monday_of(nxt)))
        row = next(r for t in app._dnd_targets for r, x in t["rows"] if x is it)
        end = time.monotonic() + 1
        while row.cget("bg") != C["hit_bg"] and time.monotonic() < end:
            app.root.update()                                       # 그려진 뒤 강조
        self.assertEqual(row.cget("bg"), C["hit_bg"])
        app._flash(it, ms=10)                                       # 다시 강조해도 원래 색을 기억
        end = time.monotonic() + 1
        while row.cget("bg") == C["hit_bg"] and time.monotonic() < end:
            app.root.update()
        self.assertNotEqual(row.cget("bg"), C["hit_bg"])          # 잠깐 뒤 원래 색

    def test_go_to_folded_list(self):
        app = self.app
        L = app.data["lists"][1]                                    # 방학 계획
        L["folded"] = True
        app.open_search("포트폴리오")
        app._search_first()
        self.assertEqual(app.tab, "all")
        self.assertFalse(L["folded"])
        it = L["items"][-1]
        app._flash(it, ms=1)
        self.assertTrue(any(x is it for t in app._dnd_targets for _, x in t["rows"]))

    def test_tab_compact_and_theme_close_or_keep(self):
        app = self.app
        app.open_search("복습")
        app.toggle_theme()                                          # 어두운 화면으로 바꿔도 찾던 글자 유지
        self.assertEqual((app._search, app.s_entry.get()), ("복습", "복습"))
        app.set_tab("all")                                          # 탭을 누르면 찾기 닫힘
        self.assertIsNone(app._search)
        self.assertTrue(app.nav_all.winfo_manager())
        app.toggle_compact()
        app.open_search()                                           # 작게 보기에서 열면 크게 보기로
        self.assertFalse(app.compact)
        app.toggle_compact()
        self.assertIsNone(app._search)
        app.toggle_compact()
        app.toggle_theme()
