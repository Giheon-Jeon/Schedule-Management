"""어두운 화면 — 색 빠짐 · 읽기 쉬운 명암비 · 바꾼 뒤 밝은 색이 남은 부품이 없는지"""
import json
import re
import tkinter as tk
import unittest

import test_ui
from helpers import TODAY, WS, TempDataCase, sample_note
from widget import config as cfg, theme
from widget.dates import iso
from widget.ui import categories, dialogs, import_export


def contrast(a, b):
    """WCAG 명암비 (1 ~ 21)"""
    def lum(c):
        v = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        v = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
        return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


class PaletteTest(unittest.TestCase):
    def tearDown(self):
        theme.use("light")

    def test_same_names_and_valid_colors(self):
        self.assertEqual(theme.LIGHT.keys(), theme.DARK.keys())
        self.assertEqual(len(theme.LIGHT["tags"]), len(theme.DARK["tags"]))
        for pal in theme.THEMES.values():
            colors = [c for k, c in pal.items() if k != "tags"] + [c for pair in pal["tags"] for c in pair]
            for c in colors:
                self.assertRegex(c, re.compile(r"^#[0-9a-f]{6}$"))

    def test_dark_is_readable(self):
        d = theme.DARK
        for fg in ("title", "text", "sub", "link", "link_hi", "btn", "btn_hi"):
            for bg in ("bg", "today_bg", "up_bg"):
                self.assertGreaterEqual(contrast(d[fg], d[bg]), 4.5, (fg, bg))
        for name in ("chip", "sat", "sun", "danger", "warn", "imp", "carry", "field"):
            self.assertGreaterEqual(contrast(d[name + "_fg"], d[name + "_bg"]), 4.5, name)
        for bg, fg in d["tags"]:
            self.assertGreaterEqual(contrast(fg, bg), 4.5, (bg, fg))
        for fg in ("muted", "done", "box"):                        # 흐리게 보여야 하는 것
            self.assertGreaterEqual(contrast(d[fg], d["bg"]), 2.5, fg)
        self.assertGreaterEqual(contrast("#ffffff", d["snack"]), 4.5)

    def test_unknown_name_is_light(self):
        for bad in (None, "blue", 3, ["dark"]):
            self.assertEqual(theme.use(bad), "light")
        self.assertEqual((theme.use("dark"), theme.C["bg"]), ("dark", theme.DARK["bg"]))


class ThemeSwitchTest(TempDataCase):
    def setUp(self):
        self.addCleanup(theme.use, "light")
        test_ui.WidgetSmokeTest.setUp(self)                        # 숨긴 위젯 self.app

    def leftovers(self):
        """밝은 화면 전용 색이나 Windows 기본 색을 쓰고 있는 부품"""
        light = {v for k, v in theme.LIGHT.items() if k != "tags"} | {c for p in theme.LIGHT["tags"] for c in p}
        light -= {v for k, v in theme.DARK.items() if k != "tags"} | {"#ffffff"}
        light -= set(cfg.IMPORT_PALETTE) | set(cfg.LIST_PALETTE)   # 사용자가 고른 색
        out, todo = [], [self.root]
        while todo:
            w = todo.pop()
            todo += w.winfo_children()
            if isinstance(w, tk.Menu):
                continue
            keys = {"bg": w.cget("bg")}
            if isinstance(w, (tk.Label, tk.Entry, tk.Text)):
                keys["fg"] = w.cget("fg")
            if isinstance(w, (tk.Entry, tk.Text)):
                keys["insertbackground"] = w.cget("insertbackground")
            if isinstance(w, tk.Canvas):
                for i in w.find_all():
                    for opt in {"fill", "outline"} & set(w.itemconfigure(i)):
                        keys[f"{opt}{i}"] = w.itemcget(i, opt)
            for k, v in keys.items():
                v = str(v).lower()
                if v in light or v.startswith("system") or (k == "bg" and v in ("#ffffff", "white")):
                    out.append((w.winfo_class(), k, v, str(w)))
        return out

    def test_every_screen_is_dark(self):
        app = self.app
        app.apply_import(sample_note(), WS)
        app.add_item(TODAY, "헬스", "운동", important=True, weekdays=[TODAY.weekday()])
        app._show_banner("안내")
        app.toggle_theme()
        self.assertEqual(self.leftovers(), [], "주간")
        app.q_entry.insert(0, "내일 보고서 ~12/11 ** #새것")
        app._quick_update()
        self.assertEqual(self.leftovers(), [], "빠른 추가")
        app._quick_clear()
        app.set_tab("all")
        self.assertEqual(self.leftovers(), [], "전체")
        app.set_tab("week")
        app.toggle_compact()
        self.assertEqual(self.leftovers(), [], "작게 보기")
        it = app.data["items"][iso(TODAY)][0]
        for name, make in (("일정", lambda: dialogs.ItemDialog(app, TODAY, it)),
                           ("할 일", lambda: dialogs.TextDialog(app, "t", "x", print, on_delete=print,
                                                              important=True, show_due=True)),
                           ("카테고리", lambda: categories.CategoryDialog(app)),
                           ("가져오기", lambda: import_export.ImportDialog(app)),
                           ("보내기", lambda: import_export.ExportDialog(app))):
            dlg = make()
            self.assertEqual(self.leftovers(), [], name)
            dlg.top.destroy()

    def test_switch_keeps_state_and_is_remembered(self):
        app = self.app
        app.apply_import(sample_note(), WS)
        app._show_banner("백업으로 복구했습니다")
        undo = list(app.history.undo_stack)
        app.set_tab("all")
        app.q_entry.insert(0, "쓰던 글")
        for name in ("dark", "light", "dark"):
            app.toggle_theme()
            self.assertEqual((app.theme, app.data["window"]["theme"]), (name, name))
            self.assertEqual((app.tab, app.q_entry.get()), ("all", "쓰던 글"))
            self.assertTrue(app._banner.winfo_exists())
            self.assertEqual(len([w for w in self.root.winfo_children() if isinstance(w, tk.Frame)]), 1)
        self.assertEqual(app.history.undo_stack, undo)             # 되돌리기 대상 아님
        with open(cfg.DATA_FILE, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["window"]["theme"], "dark")
        app._banner.destroy()                                      # ✕ 로 닫은 배너는 다시 안 뜸
        app.toggle_theme()
        self.assertIsNone(app._banner)

    def test_switch_in_compact_mode(self):
        app = self.app
        app.toggle_compact()
        app.toggle_theme()
        self.assertFalse(app.footer.winfo_manager())
        app.toggle_compact()
        self.assertTrue(app.footer.winfo_manager())

    def test_starts_with_saved_theme(self):
        self.app.toggle_theme()
        theme.use("light")
        self.app.rim.destroy()
        again = test_ui.Quiet(self.root)
        self.assertEqual((again.theme, again.rim.cget("bg")), ("dark", theme.DARK["bg"]))

    def tearDown(self):
        test_ui.WidgetSmokeTest.tearDown(self)


if __name__ == "__main__":
    unittest.main()
