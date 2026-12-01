"""일정 편집 (카테고리 · D-day · 매주 반복) / 목록 · 목록 항목 편집"""
import re
import tkinter as tk

from ..config import C, S, WEEKDAYS_KR
from ..model import iso, from_iso, find_rule, category_fallback
from ..notes import make_date
from . import modal
from .categories import CategoryDialog


class TextDialog:
    def __init__(self, app, title, initial, on_save, on_delete=None, important=None,
                 delete_label="삭제", confirm_delete=False, field_label="할 일",
                 show_due=False, due=None):
        self.app, self.on_save, self.on_delete = app, on_save, on_delete
        self.confirm_delete, self._armed = confirm_delete, False
        top, wrap = modal.create(app)
        self.top = top
        modal.header(wrap, app, title)

        inner = tk.Frame(wrap, bg=C["bg"])
        inner.pack(fill="both", expand=True, padx=S(16), pady=S(14))

        tk.Label(inner, text=field_label, font=app.f_act, bg=C["bg"],
                 fg=C["sub"]).pack(anchor="w")
        self.entry = modal.entry(app, inner)
        self.entry.pack(fill="x", pady=(S(4), S(4)), ipady=S(4))
        self.entry.insert(0, initial)
        if field_label == "할 일":
            tk.Label(inner, text="앞에 [과목] 을 붙이면 색 태그로 표시됩니다",
                     font=app.f_status, bg=C["bg"], fg=C["muted"]).pack(anchor="w")
        tk.Frame(inner, bg=C["bg"], height=S(8)).pack()

        self.due_entry = None
        if show_due:
            r = tk.Frame(inner, bg=C["bg"])
            r.pack(fill="x", pady=(0, S(10)))
            tk.Label(r, text="마감일", font=app.f_act, bg=C["bg"], fg=C["sub"]).pack(side="left")
            self.due_entry = modal.entry(app, r, width=7)
            self.due_entry.pack(side="left", padx=(S(8), S(6)), ipady=S(2))
            d = from_iso(due)
            if d:
                self.due_entry.insert(0, f"{d.month}/{d.day}")
            tk.Label(r, text="예) 12/15  · 비우면 없음", font=app.f_status, bg=C["bg"],
                     fg=C["muted"]).pack(side="left")

        self.imp = important
        if important is not None:
            self.imp_btn, self._imp_style = modal.toggle_chip(app, inner, "중요 표시", important)
            self.imp_btn.pack(anchor="w", pady=(0, S(14)))
            self.imp_btn.bind("<Button-1>", lambda e: self._toggle_imp())

        btns, _ = modal.button_row(app, inner, "저장", self._save, lambda: modal.close(top))
        if on_delete:
            self.del_btn = modal.button(app, btns, delete_label, self._delete,
                                        C["danger_bg"], C["danger_fg"])
            self.del_btn.pack(side="left")

        modal.place(app, top, 320, 110)
        self.entry.focus_set()
        self.entry.icursor("end")
        top.bind("<Return>", lambda e: self._save())
        top.bind("<Escape>", lambda e: modal.close(top))

    def _toggle_imp(self):
        self.imp = not self.imp
        self._imp_style(self.imp)

    def _save(self):
        text = self.entry.get().strip()
        if not text:
            self.entry.configure(highlightbackground=C["danger_fg"])
            return
        due = None
        if self.due_entry is not None and self.due_entry.get().strip():
            m = re.search(r"(\d{1,2})\s*[/\.\-]\s*(\d{1,2})", self.due_entry.get())
            d = make_date(int(m.group(1)), int(m.group(2))) if m else None
            if not d:
                self.due_entry.configure(highlightbackground=C["danger_fg"])
                return
            due = iso(d)
        modal.close(self.top)
        self.on_save(text, bool(self.imp), due)

    def _delete(self):
        if self.confirm_delete and not self._armed:
            self._armed = True
            self.del_btn.configure(text="한 번 더 누르면 삭제")
            return
        modal.close(self.top)
        self.on_delete()


class ItemDialog:
    def __init__(self, app, day, item):
        self.app, self.day, self.item = app, day, item
        top, wrap = modal.create(app)
        self.top = top
        title = "일정 편집" if item else "일정 추가"
        label = f" · {item['label']}" if item and item.get("label") else ""
        when = f"{day.month}/{day.day} ({WEEKDAYS_KR[day.weekday()]})"
        modal.header(wrap, app, f"{title} · {when}{label}")

        inner = tk.Frame(wrap, bg=C["bg"])
        inner.pack(fill="both", expand=True, padx=S(16), pady=S(14))

        tk.Label(inner, text="할 일", font=app.f_act, bg=C["bg"], fg=C["sub"]).pack(anchor="w")
        self.entry = modal.entry(app, inner)
        self.entry.pack(fill="x", pady=(S(4), S(4)), ipady=S(4))
        self.entry.insert(0, item.get("text", "") if item else "")
        tk.Label(inner, text="앞에 [과목] 을 붙이면 색 태그로 표시됩니다",
                 font=app.f_status, bg=C["bg"], fg=C["muted"]).pack(anchor="w", pady=(0, S(10)))

        head = tk.Frame(inner, bg=C["bg"])
        head.pack(fill="x")
        tk.Label(head, text="카테고리", font=app.f_act, bg=C["bg"], fg=C["sub"]).pack(side="left")
        app._txt(head, "편집", self._edit_cats, font=app.f_act, fg=C["accent"],
                 hi=C["accent_dk"]).pack(side="right")
        self.cat_frame = tk.Frame(inner, bg=C["bg"])
        self.cat_frame.pack(fill="x", pady=(S(6), S(12)))
        self.cat = item.get("category") if item else app.data["categories"][0]["name"]
        self._build_cats()

        self.due = bool(item.get("due")) if item else False
        self.due_btn, self._due_style = modal.toggle_chip(app, inner, "D-day 표시 (이 날짜가 마감)",
                                                          self.due)
        self.due_btn.pack(anchor="w", pady=(0, S(12)))
        self.due_btn.bind("<Button-1>", lambda e: self._toggle_due())

        # 매주 반복: 요일 선택
        rule = find_rule(app.data, item.get("rid")) if item else None
        self.weekdays = set(rule["weekdays"]) if rule else set()
        tk.Label(inner, text="매주 반복", font=app.f_act, bg=C["bg"], fg=C["sub"]).pack(anchor="w")
        wd = tk.Frame(inner, bg=C["bg"])
        wd.pack(fill="x", pady=(S(6), S(4)))
        self.wd_btns = []
        for i, name in enumerate(WEEKDAYS_KR):
            b = tk.Label(wd, text=name, font=app.f_act, padx=S(7), pady=S(3), cursor="hand2")
            b.pack(side="left", padx=(0, S(4)))
            b.bind("<Button-1>", lambda e, i=i: self._toggle_wd(i))
            self.wd_btns.append(b)
        self._style_wd()
        hint = ("이 날 이후의 반복 일정이 모두 바뀝니다\n요일을 모두 끄면 반복이 끝납니다"
                if rule else "요일을 고르면 매주 그 요일에 자동으로 들어갑니다")
        tk.Label(inner, text=hint, font=app.f_status, bg=C["bg"], fg=C["muted"],
                 wraplength=S(290), justify="left").pack(anchor="w", pady=(0, S(14)))

        btns, _ = modal.button_row(app, inner, "저장", self._save, lambda: modal.close(top))
        if item:
            modal.button(app, btns, "이번만 삭제" if item.get("rid") else "삭제", self._delete,
                         C["danger_bg"], C["danger_fg"]).pack(side="left")

        modal.place(app, top, 320, 90)
        self.entry.focus_set()
        top.bind("<Return>", lambda e: self._save())
        top.bind("<Escape>", lambda e: modal.close(top))

    def _toggle_due(self):
        self.due = not self.due
        self._due_style(self.due)

    def _toggle_wd(self, i):
        self.weekdays ^= {i}
        self._style_wd()

    def _style_wd(self):
        for i, b in enumerate(self.wd_btns):
            on = i in self.weekdays
            b.configure(bg=C["accent"] if on else C["chip_bg"], fg="#ffffff" if on else C["sub"])

    def _build_cats(self):
        app = self.app
        for w in self.cat_frame.winfo_children():
            w.destroy()
        self.cat_btns = {}
        row = tk.Frame(self.cat_frame, bg=C["bg"])
        row.pack(fill="x")
        for i, c in enumerate(app.data["categories"]):
            if i and i % 4 == 0:
                row = tk.Frame(self.cat_frame, bg=C["bg"])
                row.pack(fill="x", pady=(S(5), 0))
            b = tk.Label(row, text=c["name"], font=app.f_act, bg=C["chip_bg"],
                         fg=C["text"], padx=S(9), pady=S(3), cursor="hand2")
            b.pack(side="left", padx=(0, S(5)))
            b.bind("<Button-1>", lambda e, n=c["name"]: self._pick(n))
            self.cat_btns[c["name"]] = (b, c["color"])
        self._pick(self.cat)

    def _edit_cats(self):
        CategoryDialog(self.app, on_close=self._cats_changed)

    def _cats_changed(self, ren):
        """카테고리 관리 창을 닫은 뒤: 고른 카테고리 이름을 따라가고 칩을 다시 그림"""
        if not self.top.winfo_exists():
            return
        names = [c["name"] for c in self.app.data["categories"]]
        self.cat = ren.get(self.cat, self.cat)
        if self.cat not in names:
            self.cat = category_fallback(names)
        self._build_cats()
        modal.place(self.app, self.top, 320, 90)
        self.top.grab_set()
        self.entry.focus_set()

    def _pick(self, name):
        self.cat = name
        for n, (b, color) in self.cat_btns.items():
            if n == name:
                b.configure(bg=color, fg="#ffffff")
            else:
                b.configure(bg=C["chip_bg"], fg=C["text"])

    def _save(self):
        text = self.entry.get().strip()
        if not text:
            self.entry.configure(highlightbackground=C["danger_fg"])
            return
        modal.close(self.top)
        self.app.save_item(self.day, self.item, text, self.cat, self.due, self.weekdays)

    def _delete(self):
        modal.close(self.top)
        if self.item:
            self.app.delete_item(self.day, self.item)
