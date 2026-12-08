"""찾기 — Ctrl+F 또는 머리의 '찾기'. 모든 주의 일정과 전체 목록에서 찾고(model.search),
결과를 누르면 그 주(또는 전체 탭)로 가서 그 항목을 잠깐 강조한다."""
import datetime as dt
import tkinter as tk

from ..config import S
from ..dates import md, monday_of, from_iso
from ..model import search, category_color
from ..notes import split_tags
from ..clock import parse_time, fmt
from ..theme import C
from .kit import dday_info, ellipsize, hline, label, spacer

LIMIT = 30                      # 묶음마다 보여줄 결과 수


class SearchMixin:
    """찾기 입력줄 (머리 두 번째 줄) · 결과 그리기 · 결과로 가기"""

    def _build_search(self, row2):
        self.nav_search = f = tk.Frame(row2, bg=C["bg"])
        label(f, "찾기", self.f_act_b, C["link"]).pack(side="left", padx=(0, S(8)))
        self._txt(f, "닫기", self.close_search, font=self.f_act, fg=C["sub"],
                  hi=C["title"]).pack(side="right", padx=(S(10), 0))
        self.s_entry = e = tk.Entry(f, font=self.f_item, relief="flat", bd=0, bg=C["field_bg"],
                                    fg=C["field_fg"], insertbackground=C["field_fg"],
                                    highlightthickness=1, highlightbackground=C["field_bd"],
                                    highlightcolor=C["accent"])
        e.pack(side="left", fill="x", expand=True, ipady=S(2))
        e.bind("<KeyRelease>", lambda ev: self._search_later())
        e.bind("<Return>", lambda ev: (self._search_now(), self._search_first and self._search_first(),
                                       "break")[-1])
        e.bind("<Escape>", lambda ev: (self.close_search(), "break")[1])
        self._search_job = self._search_first = self._flash_job = None
        self._flashed = ()

    def _show_nav(self):
        """머리 두 번째 줄: 찾는 중이면 찾기 입력줄, 아니면 탭에 맞는 줄"""
        for f in (self.nav_week, self.nav_all, self.nav_search):
            f.pack_forget()
        if self._search is not None:
            self.nav_search.pack(fill="x")
        else:
            (self.nav_week if self.tab == "week" else self.nav_all).pack(fill="x")

    # ---------- 열고 닫기 ----------
    def open_search(self, text=None):
        """찾기 시작 (이미 찾는 중이면 입력칸으로 돌아가 글자를 모두 선택)"""
        if self.compact:
            self.toggle_compact()
        if self._search is None:
            self._search = ""
            self.s_entry.delete(0, "end")
            self._show_nav()
        if text is not None:
            self.s_entry.delete(0, "end")
            self.s_entry.insert(0, text)
        self.s_entry.focus_set()
        self.s_entry.select_range(0, "end")
        self._search = self.s_entry.get()
        self.render()

    def close_search(self, render=True):
        if self._search_job:
            self.root.after_cancel(self._search_job)
            self._search_job = None
        if self._search is None:
            return
        self._search = None
        self._show_nav()
        self.root.focus_set()
        if render:
            self.render(focus_today=self.tab == "week")

    def _search_later(self):
        """글자를 칠 때마다 바로 찾지 않고 잠깐 멈추면 찾음"""
        if self._search_job:
            self.root.after_cancel(self._search_job)
        self._search_job = self.root.after(150, self._search_now)

    def _search_now(self):
        self._search_job = None
        if self._search is not None and self.s_entry.get() != self._search:
            self._search = self.s_entry.get()
            self.render()

    # ---------- 결과 ----------
    def _render_search(self):
        self._set_progress(0, 0)
        self._search_first = None
        q = self._search.strip()
        if not q:
            self._search_note("일정 내용 · 카테고리 · 목록 이름으로 찾아요",
                              "모든 주와 전체 목록에서 찾고, 띄어 쓰면 모두 들어 있는 것만")
            return
        ahead, past, lists = search(self.data, q, dt.date.today())
        if not (ahead or past or lists):
            self._search_note(f"'{q}' 와 맞는 일정이 없어요", "다른 낱말로 찾아보세요")
            return
        date_w = max([self.f_status.measure(self._search_when(d)) for d, _ in ahead + past] +
                     [self.f_status.measure("12/30 (수)")]) + S(10)
        for title, rows in (("앞으로", ahead), ("지난 일정", past), ("전체 목록", lists)):
            if rows:
                self._search_group(title, rows, date_w)

    def _search_note(self, big, small):
        box = tk.Frame(self.body, bg=C["bg"])
        box.pack(fill="x", padx=S(16), pady=S(28))
        label(box, big, self.f_date, C["sub"]).pack()
        label(box, small, self.f_status, C["muted"], justify="center").pack(pady=(S(6), 0))

    @staticmethod
    def _search_when(d):
        """'12/9 (수)' — 다른 해면 '25. 12/9 (화)'"""
        return md(d) if d.year == dt.date.today().year else f"{d.year % 100}. {md(d)}"

    def _search_group(self, title, rows, date_w):
        head = tk.Frame(self.body, bg=C["bg"])
        head.pack(fill="x", padx=(S(13), S(10)), pady=(S(9), S(3)))
        label(head, title, self.f_date, C["sub"]).pack(side="left")
        label(head, str(len(rows)), self.f_status, C["muted"]).pack(side="left", padx=(S(5), 0))
        for a, it in rows[:LIMIT]:
            if isinstance(a, dt.date):
                self._search_row(it, self._search_when(a), C["muted"],
                                 category_color(self.data, it.get("category")), date_w,
                                 due=a if it.get("due") else None,
                                 go=lambda d=a, i=it: self._search_go(i, day=d))
            else:
                self._search_row(it, a["name"], C["sub"], a.get("color", C["accent"]), date_w,
                                 due=from_iso(it.get("due_date")),
                                 go=lambda L=a, i=it: self._search_go(i, lst=L))
        if len(rows) > LIMIT:
            label(self.body, f"외 {len(rows) - LIMIT}개  ·  낱말을 더 적으면 줄어들어요",
                  self.f_status, C["muted"]).pack(anchor="w", padx=S(13), pady=(S(2), 0))
        spacer(self.body, 4)
        hline(self.body, padx=S(12))

    def _search_row(self, it, when, when_fg, color, date_w, due, go):
        if self._search_first is None:
            self._search_first = go
        bg, hover = C["bg"], C["today_bg"]
        done = it.get("done", False)
        row = tk.Frame(self.body, bg=bg, cursor="hand2")
        row.pack(fill="x", padx=(S(13), S(10)), pady=S(1))
        holder = tk.Frame(row, bg=bg, width=date_w, height=self.f_item.metrics("linespace") + S(4))
        holder.pack_propagate(False)
        holder.pack(side="left")
        wl = label(holder, ellipsize(when, self.f_status, date_w - S(8)), self.f_status, when_fg, bg,
                   anchor="w")
        wl.pack(side="left", fill="x")
        tk.Frame(row, bg=C["done"] if done else color, width=S(3)).pack(side="left", fill="y", pady=S(2))

        right = []
        if due and not done:
            t, _, (b, f) = dday_info(due)
            right.append(self._badge(row, t, b, f))
        if it.get("rid"):
            right.append(self._badge(row, "매주", C["chip_bg"], C["sub"]))
        for b in right:
            b.pack(side="right", padx=(S(4), 0))
        chips, text = split_tags(it)
        t = parse_time(text)
        if t:
            text = fmt(t[0], t[1]) + (" " + t[2] if t[2] else "")
        text = " ".join(f"[{c}]" for c in chips) + (" " if chips and text else "") + text
        font, fg = ((self.f_item_done, C["done"]) if done else
                    (self.f_item_b, C["title"]) if it.get("important") else (self.f_item, C["text"]))
        room = self.W - S(13 + 10 + 30) - date_w - sum(b.winfo_reqwidth() + S(4) for b in right)
        tl = label(row, ellipsize(text, font, max(S(40), room)), font, fg, bg, anchor="w")
        tl.pack(side="left", fill="x", expand=True, padx=(S(8), 0))

        plain = [row, holder, wl, tl]

        def paint(c):
            for w in plain:
                w.configure(bg=c)
        for w in [row, holder, wl, tl, *right]:
            w.configure(cursor="hand2")
            w.bind("<Button-1>", lambda e: go())
            w.bind("<Enter>", lambda e: paint(hover))
            w.bind("<Leave>", lambda e: paint(bg))

    # ---------- 결과로 가기 ----------
    def _search_go(self, it, day=None, lst=None):
        self.close_search(render=False)
        if lst is None:
            self.week_start = monday_of(day)
            self.set_tab("week", focus=False)
        else:
            if lst.get("folded"):                       # 접힌 목록이면 펼쳐서 보여줌
                lst["folded"] = False
                self._persist(None)
            self.set_tab("all", focus=False)
        self.root.after(30, lambda: self._flash(it))

    def _flash(self, it, ms=1600):
        """그 항목이 보이게 스크롤하고 잠깐 배경색을 바꿈"""
        row = next((r for t in self._dnd_targets for r, x in t["rows"] if x is it), None)
        if row is None or not row.winfo_exists():
            return
        self.root.update_idletasks()
        y, w = 0, row
        while w is not self.body:
            y += w.winfo_y()
            w = w.master
        view, total = self.canvas.winfo_height(), max(1, self.body.winfo_height())
        top = self.canvas.yview()[0] * total
        if y < top or y + row.winfo_height() > top + view:
            self.canvas.yview_moveto(max(0.0, (y - view / 3) / total))
        self._unflash()
        old = row.cget("bg")
        self._flashed = [(w, old) for w in (row, *row.winfo_children()) if w.cget("bg") == old]
        for w, _ in self._flashed:
            w.configure(bg=C["hit_bg"])
        self._flash_job = self.root.after(ms, self._unflash)

    def _unflash(self):
        if self._flash_job:
            self.root.after_cancel(self._flash_job)
        self._flash_job = None
        for w, old in self._flashed:
            if w.winfo_exists():
                w.configure(bg=old)
        self._flashed = ()
