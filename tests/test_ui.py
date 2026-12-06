"""위젯 화면 — 숨긴 창으로 주요 화면 · 대화상자를 한 번씩 그려 봄

새로고침(업데이트) 전에 화면 코드가 시작하다 죽는 버그를 잡기 위함.
데이터는 임시 폴더에만 쓰고, 클립보드 · 시작프로그램 · 단축키는 가짜로 바꿔 끼운다."""
import os
import unittest
import datetime as dt

from helpers import TODAY, WS, TempDataCase, sample_note
from widget import config as cfg, winapi
from widget.dates import iso
from widget.ui import app as app_mod, modal, dialogs, import_export, categories


class Quiet(app_mod.ScheduleWidget):
    """단축키 · 업데이트 · 바탕화면 감시는 끄고, 클립보드는 가짜(fake_clip)로"""
    fake_clip = ""

    def _start_hotkey(self):
        pass

    def _watch_desktop(self):
        pass

    def check_update(self, manual=False):
        pass

    def _mark_good(self):
        pass

    def clipboard_text(self):
        return self.fake_clip

    def copy_to_clipboard(self, text):
        self._remember_clip(text)
        self.fake_clip = text

    def _place_window(self):
        super()._place_window()
        self._set_geo(-20000, -20000, self.W, self._geo[3])


class WidgetSmokeTest(TempDataCase):
    def setUp(self):
        try:
            import tkinter as tk
            self.root = tk.Tk()
        except Exception as e:
            self.skipTest(f"화면 없음: {e}")
        self.addCleanup(self.root.destroy)
        self.root.withdraw()
        tmp = self.use_temp_data()
        self.patch(winapi, "startup_dir", lambda: os.path.join(tmp, "startup"))
        create, place = modal.create, modal.place

        def hidden_create(a):                      # 대화상자도 화면에 안 보이게
            top, wrap = create(a)
            top.attributes("-alpha", 0.0)
            return top, wrap

        def offscreen_place(a, top, w, y):
            place(a, top, w, y)
            top.geometry("+-20000+-20000")
        self.patch(modal, "create", hidden_create)
        self.patch(modal, "place", offscreen_place)
        self.app = Quiet(self.root)

    def test_screens_and_actions(self):
        app = self.app
        app.apply_import(sample_note(), WS)
        app.add_item(TODAY, "헬스", "운동", weekdays=[TODAY.weekday()])
        for step in (lambda: app.shift_week(1), lambda: app.shift_week(-1), app.goto_today,
                     lambda: app.set_tab("all"), lambda: app.set_tab("week"),
                     app.toggle_compact, app.toggle_compact, app.undo, app.redo):
            step()
        app._roll_day(TODAY + dt.timedelta(days=7))
        self.assertEqual(app.week_start, WS + dt.timedelta(days=7))
        app._roll_day(TODAY)

        app.add_item(TODAY, "보통 일정", "공부")                 # 예시 메모 항목은 요일에 따라 이미 D-day 임
        it = app.data["items"][iso(TODAY)][-1]
        app.toggle_important(it)
        app.toggle_due(it)
        self.assertTrue(it["important"] and it["due"])
        app.move_to(TODAY, it, TODAY + dt.timedelta(days=1))
        app.undo()

    def test_dialogs(self):
        app = self.app
        app.apply_import(sample_note(), WS)
        it = app.data["items"][iso(WS + dt.timedelta(days=2))][0]
        dlg = dialogs.ItemDialog(app, TODAY, it)
        cats = categories.CategoryDialog(app, on_close=dlg._cats_changed)
        cats._new()
        cats.rows[-1]["entry"].insert(0, "알바")
        cats._toggle_palette(cats.rows[0])
        cats._set_color(cats.rows[0], cfg.IMPORT_PALETTE[3])
        cats._clean()
        cats._save()
        names = [c["name"] for c in app.data["categories"]]
        self.assertIn("알바", names)
        self.assertIn(dlg.cat, names)
        dlg.due.flip()
        dlg._save()
        L = app.data["lists"][0]
        td = dialogs.TextDialog(app, "t", "x", lambda *a: None, important=True, show_due=True)
        td.due_entry.insert(0, "13/40")
        td._save()
        self.assertTrue(td.top.winfo_exists())               # 틀린 날짜면 닫히지 않음
        td.close()
        app.edit_list_item(L, L["items"][0])
        for T in (import_export.ImportDialog, import_export.ExportDialog):
            T(app).close()

    def test_quick_add(self):
        app = self.app
        app.focus_quick()
        app.q_entry.insert(0, "내일 보고서 ** #운동")
        app._quick_update()
        app._quick_submit()
        tomorrow = app.data["items"][iso(TODAY + dt.timedelta(days=1))]
        self.assertEqual((tomorrow[-1]["text"], tomorrow[-1]["important"],
                          tomorrow[-1]["category"]), ("보고서", True, "운동"))
        self.assertEqual(app.q_entry.get(), "")
        self.assertEqual(app.history.peek()[0], "빠른 추가")
        app.toggle_compact()
        app.q_entry.insert(0, "매주 화목 헬스")
        app._quick_update()
        app._quick_submit()
        app.toggle_compact()
        self.assertTrue(any(r["text"] == "헬스" for r in app.data["recurring"]))
        app._quick_clear()
        app.set_tab("all")
        self.assertFalse(app.qbar.winfo_manager())           # 전체 탭에선 입력줄 숨김

    def test_autostart_and_clipboard_prompts(self):
        app = self.app
        app._hide_snack()
        app._check_autostart()
        self.assertEqual(app.snack_btn.cget("text"), "켜기")
        app._hide_snack()
        app.apply_import(sample_note(), WS)
        app._hide_snack()

        def check(clip):
            app.fake_clip = clip
            app._clip_at = 0
            app._clip_check()
            shown = app._snack_job is not None
            app._hide_snack()
            return shown
        note2 = sample_note().replace("영어 단어", "영어 단어 2회독")
        self.assertTrue(check(note2))                         # 새 메모 → 한 번 제안
        self.assertFalse(check(note2))                        # 같은 메모는 다시 안 물음
        self.assertFalse(check(sample_note()))                # 가져온 메모
        import_export.ExportDialog(app).close()
        self.assertFalse(check(app.fake_clip))                # 내가 보낸 메모

    def tearDown(self):
        if hasattr(self, "app"):
            self.root.update_idletasks()
            self.assertFalse(os.path.exists(cfg.LOG_FILE), "error.log 에 기록됨")


if __name__ == "__main__":
    unittest.main()
