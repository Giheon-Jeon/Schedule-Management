"""빠른 추가 입력줄 — 본문 아래에 한 줄로 쓰고 Enter (해석 규칙은 widget/quickadd.py)"""
import datetime as dt
import tkinter as tk

from ..config import C, S, WEEKDAYS_KR
from ..model import md, iso, new_item, ensure_categories
from ..quickadd import parse_quick, EXAMPLES
from .kit import dday_info

PLACEHOLDER = "할 일 추가  ·  Enter"


class QuickBarMixin:
    """빠른 추가 입력줄"""

    def _build_quickbar(self):
        self.qbar = bar = tk.Frame(self.main, bg=C["bg"])
        bar.pack(side="bottom", fill="x")
        tk.Frame(bar, bg=C["sep"], height=max(1, S(1))).pack(fill="x")
        row = tk.Frame(bar, bg=C["bg"])
        row.pack(fill="x", padx=(S(14), S(12)), pady=(S(7), S(7)))
        self.q_plus = tk.Label(row, text="＋", font=self.f_add, bg=C["bg"], fg=C["muted"])
        self.q_plus.pack(side="left")
        self.q_entry = tk.Entry(row, font=self.f_item, relief="flat", bd=0, bg=C["bg"],
                                fg=C["text"], insertbackground=C["accent"],
                                highlightthickness=0)
        self.q_entry.pack(side="left", fill="x", expand=True, padx=(S(8), 0), ipady=S(2))
        self.q_hint = tk.Label(row, text=PLACEHOLDER, font=self.f_item, bg=C["bg"],
                               fg=C["muted"], anchor="w", cursor="xterm")
        self.q_hint.bind("<Button-1>", lambda e: self.q_entry.focus_set())
        self.q_plus.bind("<Button-1>", lambda e: self.q_entry.focus_set())
        # 해석 미리보기 (입력 중에만)
        self.q_prev = tk.Frame(bar, bg=C["bg"])
        e = self.q_entry
        e.bind("<KeyRelease>", lambda ev: self._quick_update())
        e.bind("<FocusIn>", lambda ev: self.root.after_idle(self._quick_update))
        e.bind("<FocusOut>", lambda ev: self.root.after_idle(self._quick_update))
        e.bind("<Return>", lambda ev: self._quick_submit())
        e.bind("<Escape>", lambda ev: self._quick_clear())
        self._q_shown = None
        self._quick_update()

    def _quick_parse(self):
        cats = self.data["categories"]
        last = self.data["window"].get("quick_cat")
        default = last if any(c["name"] == last for c in cats) else cats[0]["name"]
        return parse_quick(self.q_entry.get(), dt.date.today(), cats, default)

    def _quick_update(self):
        """자리 표시 글자 · 미리보기를 지금 입력에 맞게"""
        text = self.q_entry.get()
        focused = self.root.focus_get() is self.q_entry
        if text or focused:
            self.q_hint.place_forget()
        else:
            self.q_hint.place(in_=self.q_entry, x=0, y=0, relwidth=1, relheight=1)
        self.q_plus.configure(fg=C["accent"] if focused or text else C["muted"])
        if not focused and not text:
            self._quick_preview(None)
        elif not text.strip():
            self._quick_preview(("hint", EXAMPLES))
        else:
            p = self._quick_parse()
            self._quick_preview(("plan", p) if p else ("hint", "할 일 내용을 적어 주세요"))

    def _quick_preview(self, what):
        key = repr(what)
        if key == self._q_shown:
            return
        self._q_shown = key
        box = self.q_prev
        for w in box.winfo_children():
            w.destroy()
        if what is None:
            box.pack_forget()
        else:
            kind, v = what
            inner = tk.Frame(box, bg=C["bg"])
            inner.pack(fill="x", padx=(S(38), S(12)), pady=(0, S(8)))
            if kind == "hint":
                tk.Label(inner, text=v, font=self.f_status, bg=C["bg"], fg=C["muted"],
                         anchor="w", justify="left", wraplength=self.W - S(70)).pack(anchor="w")
            else:
                self._quick_plan_labels(inner, v)
            box.pack(fill="x", after=self.q_entry.master)
        if self.compact:
            self.root.after_idle(lambda: (self.root.update_idletasks(), self._fit_compact()))

    def _quick_plan_labels(self, parent, p):
        """'12/5 (금) · 마감 D-3 · 중요 · 매주 화목 · [카테고리]'"""
        def lab(text, fg=C["sub"], font=None):
            tk.Label(parent, text=text, font=font or self.f_status, bg=C["bg"],
                     fg=fg).pack(side="left")

        def dot():
            lab("  ·  ", C["muted"])
        lab(md(p["date"]), C["accent_dk"], self.f_act_b)
        if p["due"]:
            dot()
            txt, _, (_, fg) = dday_info(p["date"])
            lab("마감 " + txt, fg)
        if p["important"] and not p["weekdays"]:      # 반복 일정에는 중요 표시가 없음
            dot()
            lab("중요", C["imp_fg"])
        if p["weekdays"]:
            dot()
            lab("매주 " + "".join(WEEKDAYS_KR[i] for i in p["weekdays"]))
        dot()
        color = self._cat_color(p["category"]) if not p["new_category"] else C["muted"]
        self._badge(parent, p["category"] + (" (새로)" if p["new_category"] else ""),
                    color, "#ffffff").pack(side="left")

    def _quick_submit(self):
        p = self._quick_parse()
        if not p:
            self._quick_update()
            return "break"
        day = p["date"]
        if p["new_category"]:
            ensure_categories(self.data, [p["category"]])
        self.data["window"]["quick_cat"] = p["category"]
        if p["weekdays"]:
            self.save_item(day, None, p["text"], p["category"], p["due"], p["weekdays"])
        else:
            self.data["items"].setdefault(iso(day), []).append(
                new_item(p["text"], p["category"], important=p["important"],
                         due=p["due"], deadline=p["due"]))
            self._commit("빠른 추가")
            self._undoable(f"{md(day)}에 추가함")
        self.q_entry.delete(0, "end")
        self._quick_update()
        return "break"

    def _quick_clear(self):
        """Esc: 입력을 지우고 입력줄에서 나감"""
        self.q_entry.delete(0, "end")
        self.root.focus_set()
        self._quick_update()
        return "break"

    def focus_quick(self):
        if self.qbar.winfo_manager():
            self.q_entry.focus_set()
        self._quick_update()

    def _show_quickbar(self, show):
        """전체 탭에서는 숨김 (주간 일정에 넣는 입력줄이라)"""
        if show and not self.qbar.winfo_manager():
            self.qbar.pack(side="bottom", fill="x", before=self.body_wrap)
        elif not show and self.qbar.winfo_manager():
            self.qbar.pack_forget()
