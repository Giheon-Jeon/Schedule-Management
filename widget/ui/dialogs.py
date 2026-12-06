"""일정 편집 (카테고리 · D-day · 매주 반복) / 목록 · 목록 항목 편집"""
import tkinter as tk

from ..config import S, WEEKDAYS_KR
from ..dates import iso, from_iso, md, parse_md
from ..model import category_fallback
from ..recurring import find_rule
from ..theme import C
from . import modal
from .kit import spacer
from .categories import CategoryDialog

TAG_HINT = "앞에 [과목] 을 붙이면 색 태그로 표시됩니다"


class TextDialog:
    """글 한 줄 (+ 마감일 · 중요) 편집 — 목록 이름 · 목록 항목"""

    def __init__(self, app, title, initial, on_save, on_delete=None, important=None,
                 delete_label="삭제", confirm_delete=False, field_label="할 일",
                 show_due=False, due=None):
        self.app, self.on_save, self.on_delete = app, on_save, on_delete
        self.confirm_delete, self._armed = confirm_delete, False
        self.top, wrap = modal.create(app)
        modal.header(wrap, app, title)
        inner = modal.body(wrap)

        modal.caption(app, inner, field_label).pack(anchor="w")
        self.entry = modal.entry(app, inner)
        self.entry.pack(fill="x", pady=(S(4), S(4)), ipady=S(4))
        self.entry.insert(0, initial)
        if field_label == "할 일":
            modal.hint(app, inner, TAG_HINT).pack(anchor="w")
        spacer(inner, 8)

        self.due_entry = None
        if show_due:
            r = tk.Frame(inner, bg=C["bg"])
            r.pack(fill="x", pady=(0, S(10)))
            modal.caption(app, r, "마감일").pack(side="left")
            self.due_entry = modal.entry(app, r, width=7)
            self.due_entry.pack(side="left", padx=(S(8), S(6)), ipady=S(2))
            d = from_iso(due)
            if d:
                self.due_entry.insert(0, f"{d.month}/{d.day}")
            modal.hint(app, r, "예) 12/15  · 비우면 없음").pack(side="left")

        self.imp = None
        if important is not None:
            self.imp = modal.Toggle(app, inner, "중요 표시", important)
            self.imp.pack(anchor="w", pady=(0, S(14)))

        btns, _ = modal.button_row(app, inner, "저장", self._save, self.close)
        if on_delete:
            self.del_btn = modal.danger_button(app, btns, delete_label, self._delete)
            self.del_btn.pack(side="left")

        modal.place(app, self.top, 320, 110)
        self.entry.focus_set()
        self.entry.icursor("end")
        self.top.bind("<Return>", lambda e: self._save())
        self.top.bind("<Escape>", lambda e: self.close())

    def close(self):
        modal.close(self.top)

    def _save(self):
        text = self.entry.get().strip()
        if not text:
            modal.mark_invalid(self.entry)
            return
        due = None
        if self.due_entry is not None and self.due_entry.get().strip():
            d = parse_md(self.due_entry.get())
            if not d:
                modal.mark_invalid(self.due_entry)
                return
            due = iso(d)
        self.close()
        self.on_save(text, bool(self.imp and self.imp.on), due)

    def _delete(self):
        if self.confirm_delete and not self._armed:
            self._armed = True
            self.del_btn.configure(text="한 번 더 누르면 삭제")
            return
        self.close()
        self.on_delete()


class ItemDialog:
    """주간 일정 추가 · 편집"""

    def __init__(self, app, day, item):
        self.app, self.day, self.item = app, day, item
        self.top, wrap = modal.create(app)
        title = "일정 편집" if item else "일정 추가"
        label = f" · {item['label']}" if item and item.get("label") else ""
        modal.header(wrap, app, f"{title} · {md(day)}{label}")
        inner = modal.body(wrap)

        modal.caption(app, inner, "할 일").pack(anchor="w")
        self.entry = modal.entry(app, inner)
        self.entry.pack(fill="x", pady=(S(4), S(4)), ipady=S(4))
        self.entry.insert(0, item.get("text", "") if item else "")
        modal.hint(app, inner, TAG_HINT).pack(anchor="w", pady=(0, S(10)))

        head = tk.Frame(inner, bg=C["bg"])
        head.pack(fill="x")
        modal.caption(app, head, "카테고리").pack(side="left")
        app._txt(head, "편집", self._edit_cats, font=app.f_act, fg=C["link"],
                 hi=C["link_hi"]).pack(side="right")
        self.cat_frame = tk.Frame(inner, bg=C["bg"])
        self.cat_frame.pack(fill="x", pady=(S(6), S(12)))
        self.cat = item.get("category") if item else app.data["categories"][0]["name"]
        self._build_cats()

        self.due = modal.Toggle(app, inner, "D-day 표시 (이 날짜가 마감)",
                                bool(item and item.get("due")))
        self.due.pack(anchor="w", pady=(0, S(12)))

        # 매주 반복: 요일 선택
        rule = find_rule(app.data, item.get("rid")) if item else None
        self.weekdays = set(rule["weekdays"]) if rule else set()
        modal.caption(app, inner, "매주 반복").pack(anchor="w")
        wd = tk.Frame(inner, bg=C["bg"])
        wd.pack(fill="x", pady=(S(6), S(4)))
        self.wd_btns = []
        for i, name in enumerate(WEEKDAYS_KR):
            b = modal.chip(app, wd, name, lambda i=i: self._toggle_wd(i), padx=7)
            b.pack(side="left", padx=(0, S(4)))
            self.wd_btns.append(b)
        self._style_wd()
        tip = ("이 날 이후의 반복 일정이 모두 바뀝니다\n요일을 모두 끄면 반복이 끝납니다"
               if rule else "요일을 고르면 매주 그 요일에 자동으로 들어갑니다")
        modal.hint(app, inner, tip, wraplength=S(290), justify="left").pack(
            anchor="w", pady=(0, S(14)))

        btns, _ = modal.button_row(app, inner, "저장", self._save, self.close)
        if item:
            modal.danger_button(app, btns, "이번만 삭제" if item.get("rid") else "삭제",
                                self._delete).pack(side="left")

        modal.place(app, self.top, 320, 90)
        self.entry.focus_set()
        self.top.bind("<Return>", lambda e: self._save())
        self.top.bind("<Escape>", lambda e: self.close())

    def close(self):
        modal.close(self.top)

    def _toggle_wd(self, i):
        self.weekdays ^= {i}
        self._style_wd()

    def _style_wd(self):
        for i, b in enumerate(self.wd_btns):
            modal.paint(b, i in self.weekdays)

    # ----- 카테고리 칩 (4개씩 한 줄) -----
    def _build_cats(self):
        for w in self.cat_frame.winfo_children():
            w.destroy()
        self.cat_btns = {}
        row = None
        for i, c in enumerate(self.app.data["categories"]):
            if i % 4 == 0:
                row = tk.Frame(self.cat_frame, bg=C["bg"])
                row.pack(fill="x", pady=(S(5) if i else 0, 0))
            b = modal.chip(self.app, row, c["name"], lambda n=c["name"]: self._pick(n))
            b.pack(side="left", padx=(0, S(5)))
            self.cat_btns[c["name"]] = (b, c["color"])
        self._pick(self.cat)

    def _pick(self, name):
        self.cat = name
        for n, (b, color) in self.cat_btns.items():
            modal.paint(b, n == name, on_bg=color, off_fg=C["text"])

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

    def _save(self):
        text = self.entry.get().strip()
        if not text:
            modal.mark_invalid(self.entry)
            return
        self.close()
        self.app.save_item(self.day, self.item, text, self.cat, self.due.on, self.weekdays)

    def _delete(self):
        self.close()
        if self.item:
            self.app.delete_item(self.day, self.item)
