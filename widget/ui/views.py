"""그리기 — 매번 본문을 지우고 데이터로부터 다시 그린다"""
import datetime as dt
import tkinter as tk

from ..config import S, WEEKDAYS_KR
from ..dates import monday_of, iso, from_iso, md
from ..model import (week_progress, list_progress, carry_over_candidates, upcoming,
                     category_color)
from ..recurring import materialize_recurring
from ..notes import split_tags
from ..clock import parse_time, fmt
from ..theme import C
from .kit import dday_info, tag_colors, hline, ellipsize, label, spacer
from .dialogs import ItemDialog

# 요일 칩 색 (배경, 글자) — 토 · 일 · 평일
_DAY_CHIP = {5: ("sat_bg", "sat_fg"), 6: ("sun_bg", "sun_fg")}


class ViewMixin:
    """그리기 — 주간 · 작게 보기 · 전체 목록 · 항목 한 줄"""

    # ---------- 스크롤 ----------
    def _on_canvas_resize(self, e):
        self.canvas.itemconfig(self._body_id, width=e.width)
        self._update_scroll()

    def _update_scroll(self):
        bbox = self.canvas.bbox("all")
        if not bbox:
            return
        self.canvas.configure(scrollregion=bbox)
        need = (bbox[3] - bbox[1]) > self.canvas.winfo_height() + 2
        if need and not self._sb_shown:
            self.scroll.pack(side="right", fill="y", padx=(0, S(3)), pady=S(4),
                             before=self.canvas)
            self._sb_shown = True
        elif not need and self._sb_shown:
            self.scroll.pack_forget()
            self._sb_shown = False
            self.canvas.yview_moveto(0)

    # ---------- 다시 그리기 ----------
    def _week_range_text(self):
        ws = self.week_start
        we = ws + dt.timedelta(days=6)
        fmt = "%m.%d" if ws.year == dt.date.today().year else "%Y.%m.%d"
        return f"{ws.strftime(fmt)}  –  {we.strftime('%m.%d')}"

    def render(self, keep_scroll=False, focus_today=False):
        if self._dnd:
            self._dnd_cleanup()
        pos = self.canvas.yview()[0] if keep_scroll else 0.0
        for ch in self.body.winfo_children():
            ch.destroy()
        self._today_block = None
        self._dnd_targets = []
        self._show_quickbar((self.compact or self.tab == "week") and self._search is None)
        if self.compact:
            self._render_compact()
        elif self._search is not None:
            self._render_search()
        elif self.tab == "week":
            self._fill_recurring()
            self.lbl_week.configure(text=self._week_range_text())
            done, total = week_progress(self.data, self.week_start)
            self.lbl_prog.configure(text=f"·  {done}/{total} 완료" if total else "")
            self._set_progress(done, total)
            self._render_carry()
            self._render_upcoming()
            today = dt.date.today()
            for i in range(7):
                day = self.week_start + dt.timedelta(days=i)
                self._render_day(day, i, is_today=(day == today))
        else:
            self._set_progress(*list_progress(self.data))
            self._render_lists()
        spacer(self.body, 6)
        self.body.update_idletasks()
        if self.compact:
            self._fit_compact()
        self._update_scroll()
        self.canvas.yview_moveto(pos)
        if focus_today and not self.compact:
            self.root.after(30, self._scroll_to_today)

    def _fill_recurring(self):
        """보고 있는 주의 반복 일정을 만들어 둠 (자동 생성이라 되돌리기 대상 아님)"""
        if materialize_recurring(self.data, self.week_start,
                                 self.week_start + dt.timedelta(days=6)):
            self._persist(None)

    def _render_compact(self):
        """작게 보기: 못 끝낸 일 + 오늘 할 일 + 다가오는 마감 3개"""
        today = dt.date.today()
        self.week_start = monday_of(today)
        self._fill_recurring()
        items = self.data["items"].get(iso(today), [])
        done = sum(1 for it in items if it.get("done"))
        self.lbl_cdate.configure(text=md(today))
        self.lbl_cprog.configure(text=f"·  {done}/{len(items)}" if items else "")
        self._set_progress(done, len(items))
        self._render_carry()
        self._render_day(today, today.weekday(), is_today=True, plain=True)
        self._render_upcoming(limit=3)

    # ---------- 칸 ----------
    def _render_upcoming(self, limit=5):
        ups = upcoming(self.data, dt.date.today())
        if not ups:
            return
        bg = C["up_bg"]
        box = tk.Frame(self.body, bg=bg)
        box.pack(fill="x")
        head = tk.Frame(box, bg=bg)
        head.pack(fill="x", padx=(S(13), S(10)), pady=(S(8), S(3)))
        label(head, "다가오는 일정", self.f_date, C["sub"], bg).pack(side="left")
        label(head, str(len(ups)), self.f_status, C["muted"], bg).pack(side="left", padx=(S(5), 0))

        badge_w = self.f_tag.measure("D-30") + S(10)
        for d, it, L in ups[:limit]:
            t, _, (b, f) = dday_info(d)
            row = tk.Frame(box, bg=bg, cursor="hand2")
            row.pack(fill="x", padx=(S(13), S(10)), pady=S(2))
            holder = tk.Frame(row, bg=bg, width=badge_w,
                              height=self.f_tag.metrics("linespace") + S(2))
            holder.pack_propagate(False)
            holder.pack(side="left")
            self._badge(holder, t, b, f).pack(side="left")
            chips, body = split_tags(it)
            t = parse_time(body)
            if t:
                body = t[2]
            when = md(d) + (f" {fmt(t[0])}" if t else "") + ("  마감" if it.get("deadline") or L else "")
            wl = label(row, when, self.f_status, C["muted"], bg)
            wl.pack(side="right")
            widgets = [row, holder, wl]
            used = 0
            for c in chips:
                cl = self._badge(row, c, *tag_colors(c))
                cl.pack(side="left", padx=(S(4), 0))
                widgets.append(cl)
                used += self.f_tag.measure(c) + S(12)
            avail = self.W - S(13 + 10 + 24) - badge_w - self.f_status.measure(when) - used
            tl = label(row, ellipsize(body, self.f_act, max(S(30), avail)), self.f_act,
                       C["text"], bg, anchor="w")
            tl.pack(side="left", fill="x", expand=True, padx=(S(5), 0))
            widgets.append(tl)
            go = ((lambda e, d=d: self._goto_week(d)) if L is None
                  else (lambda e: self._goto_lists()))
            for w in widgets:
                w.bind("<Button-1>", go)
                w.configure(cursor="hand2")
        if len(ups) > limit:
            label(box, f"외 {len(ups) - limit}개", self.f_status, C["muted"], bg).pack(
                anchor="w", padx=S(13))
        spacer(box, 6, bg)
        hline(self.body)

    def _render_carry(self):
        today = dt.date.today()
        if not (self.week_start <= today <= self.week_start + dt.timedelta(days=6)):
            return
        cands = carry_over_candidates(self.data, today)
        if not cands:
            return
        bg = C["carry_bg"]
        bar = tk.Frame(self.body, bg=bg)
        bar.pack(fill="x")
        inner = tk.Frame(bar, bg=bg)
        inner.pack(fill="x", padx=(S(13), S(10)), pady=S(7))
        label(inner, f"지난 날 못 끝낸 일 {len(cands)}개", self.f_date, C["carry_fg"], bg).pack(
            side="left")
        self._txt(inner, "오늘로 옮기기", self.carry_to_today, font=self.f_act_b,
                  fg=C["link"], hi=C["link_hi"], bg=bg).pack(side="right")
        hline(self.body)

    def _render_day(self, day, idx, is_today, plain=False):
        items = self.data["items"].get(iso(day), [])
        bg = C["today_bg"] if is_today and not plain else C["bg"]

        block = tk.Frame(self.body, bg=bg)
        block.pack(fill="x")
        if is_today:
            self._today_block = block
        tk.Frame(block, bg=C["accent"] if is_today and not plain else bg, width=S(3)).pack(
            side="left", fill="y")
        inner = tk.Frame(block, bg=bg)
        inner.pack(side="left", fill="both", expand=True)

        head = tk.Frame(inner, bg=bg)
        head.pack(fill="x", padx=(S(10), S(10)),
                  pady=(S(7), S(3)) if items else S(5))

        if plain:                                       # 작게 보기: 날짜는 제목에 있으니 '할 일'만
            label(head, "할 일", self.f_date, C["sub"], bg).pack(side="left")
            if items:
                label(head, str(len(items)), self.f_status, C["muted"], bg).pack(
                    side="left", padx=(S(5), 0))
        else:
            cbg, cfg = (("accent", None) if is_today
                        else _DAY_CHIP.get(idx, ("chip_bg", "chip_fg")))
            label(head, WEEKDAYS_KR[idx], self.f_chip, C[cfg] if cfg else "#ffffff", C[cbg],
                  padx=S(6), pady=0).pack(side="left")
            label(head, day.strftime("%m/%d"), self.f_date, C["sub"] if items else C["muted"],
                  bg).pack(side="left", padx=(S(8), 0))
            if is_today:
                label(head, "오늘", self.f_status, C["link"], bg).pack(side="left", padx=(S(6), 0))
        self._txt(head, "＋", lambda d=day: ItemDialog(self, d, None), font=self.f_add,
                  fg=C["muted"], hi=C["link"], bg=bg).pack(side="right")

        target = {"kind": "day", "key": iso(day), "block": block, "rows": [], "count": 0}
        self._dnd_targets.append(target)
        for it in items:
            self._render_item(inner, bg, category_color(self.data, it.get("category")), it,
                              on_edit=lambda d=day, i=it: ItemDialog(self, d, i),
                              due_date=day if it.get("due") else None,
                              on_menu=lambda e, d=day, i=it: self._item_menu(e, d, i),
                              drag=target)
        if items:
            spacer(inner, 6, bg)
        elif plain:
            label(inner, "오늘 일정 없음  ·  ＋ 로 추가", self.f_status, C["muted"], bg).pack(
                anchor="w", padx=S(13), pady=(0, S(8)))

        hline(self.body, padx=S(12))

    def _render_lists(self):
        lists = self.data["lists"]
        remain = sum(1 for L in lists for it in L["items"] if not it.get("done"))
        self.lbl_summary.configure(
            text=f"목록 {len(lists)}개  ·  남은 할 일 {remain}개" if lists else "목록 없음")
        if not lists:
            box = tk.Frame(self.body, bg=C["bg"])
            box.pack(fill="x", padx=S(16), pady=S(28))
            label(box, "아직 전체 목록이 없습니다", self.f_date, C["sub"]).pack()
            label(box, "메모에  ---- [ 목록 이름 ] ----  아래로\n"
                       "할 일을 적고 '메모 가져오기' 하거나\n위의 '＋ 새 목록'을 누르세요",
                  self.f_status, C["muted"], justify="center").pack(pady=(S(8), 0))
            return
        for L in lists:
            self._render_list(L)

    def _render_list(self, L):
        bg = C["bg"]
        items = L["items"]
        folded = L.get("folded", False)
        done_n = sum(1 for it in items if it.get("done"))

        block = tk.Frame(self.body, bg=bg)
        block.pack(fill="x")
        head = tk.Frame(block, bg=bg)
        head.pack(fill="x", padx=(S(12), S(10)), pady=(S(9), S(4) if not folded else S(9)))

        def toggle():
            self.toggle_fold(L)
        self._txt(head, "▸" if folded else "▾", toggle, font=self.f_date,
                  fg=C["muted"], hi=C["link"]).pack(side="left")
        tk.Frame(head, bg=L.get("color", C["accent"]), width=S(8), height=S(8)).pack(
            side="left", padx=(S(6), 0))
        name = label(head, L["name"], self.f_list, C["title"], bg, cursor="hand2")
        name.pack(side="left", padx=(S(7), 0))
        name.bind("<Button-1>", lambda e: toggle())
        label(head, f"{done_n}/{len(items)}", self.f_status, C["muted"], bg).pack(
            side="left", padx=(S(7), 0))
        self._txt(head, "＋", lambda L=L: self.add_list_item(L), font=self.f_add,
                  fg=C["muted"], hi=C["link"]).pack(side="right")
        self._txt(head, "편집", lambda L=L: self.edit_list(L), font=self.f_status,
                  fg=C["muted"], hi=C["link"]).pack(side="right", padx=(0, S(10)))

        target = {"kind": "list", "key": L, "block": block, "rows": [],
                  "count": len(items) if folded else 0}
        self._dnd_targets.append(target)
        if not folded:
            if not items:
                label(block, "할 일 없음", self.f_status, C["muted"], bg).pack(
                    anchor="w", padx=S(34), pady=(0, S(4)))
            for it in items:
                self._render_item(block, bg, L.get("color", C["accent"]), it,
                                  on_edit=lambda L=L, i=it: self.edit_list_item(L, i),
                                  due_date=from_iso(it.get("due_date")),
                                  on_menu=lambda e, L=L, i=it: self._list_item_menu(e, L, i),
                                  drag=target)
            spacer(block, 6, bg)

        hline(self.body, padx=S(12))

    # ---------- 항목 한 줄 ----------
    def _render_item(self, parent, bg, color, it, on_edit, due_date=None, on_menu=None,
                     drag=None):
        done = it.get("done", False)
        imp = it.get("important", False)

        chips, text = split_tags(it)                # 그룹 라벨(혜윰 등) + 글자 앞의 [과목]
        t = parse_time(text)                        # 글 맨 앞의 시간 → 따로 표시
        when = fmt(t[0], t[1]) if t else None
        if t:
            text = t[2]

        right = []                                  # 오른쪽 배지 (먼저 넣은 것이 가장 오른쪽)
        if due_date and not done:
            t, _, (b, f) = dday_info(due_date)
            right.append((t, b, f))
        if imp and not done:
            right.append(("중요", C["imp_bg"], C["imp_fg"]))
        if it.get("rid") and not done:
            right.append(("매주", C["chip_bg"], C["sub"]))

        row = tk.Frame(parent, bg=bg)
        row.pack(fill="x", padx=(S(13), S(10)), pady=S(2))

        tk.Frame(row, bg=C["done"] if done else color, width=S(3)).pack(side="left", fill="y")

        chk = self._checkbox(row, bg, done, lambda i=it: self.toggle_done(i))
        line_h = self.f_item.metrics("linespace")
        off = max(0, (line_h - chk.winfo_reqheight()) // 2) + S(2)
        chk.pack(side="left", anchor="n", padx=(S(8), 0), pady=(off, 0))

        tag_off = max(0, (line_h - self.f_tag.metrics("linespace")) // 2) + S(1)
        if when:
            time_off = max(0, line_h - self.f_act_b.metrics("linespace")) // 2 + S(1)
            label(row, when, self.f_act_b, C["done"] if done else C["link"], bg).pack(
                side="left", anchor="n", padx=(S(7), 0), pady=(time_off, 0))
        for c in chips:
            cb, cf = (C["chip_bg"], C["done"]) if done else tag_colors(c)
            lbl = self._badge(row, c, cb, cf)
            lbl.configure(cursor="hand2")
            lbl.pack(side="left", anchor="n", padx=(S(7), 0), pady=(tag_off, 0))

        for t, b, f in right:
            self._badge(row, t, b, f).pack(side="right", anchor="n",
                                           padx=(S(4), 0), pady=(tag_off, 0))

        if text or not (chips or when):
            if done:
                font, fg = self.f_item_done, C["done"]
            elif imp:
                font, fg = self.f_item_b, C["title"]
            else:
                font, fg = self.f_item, C["text"]
            extra = ((self.f_act_b.measure(when) + S(7) if when else 0) +
                     sum(self.f_tag.measure(c) + S(15) for c in chips) +
                     sum(self.f_tag.measure(t) + S(12) for t, _, _ in right))
            txt = label(row, text, font, fg, bg, cursor="hand2", anchor="w", justify="left",
                        wraplength=max(S(80), self.W - S(85) - extra))
            txt.pack(side="left", fill="x", expand=True, padx=(S(6), 0))

        # 누르면 편집, 끌면 옮기기 (체크박스는 제외)
        parts = [w for w in [row] + list(row.winfo_children()) if w is not chk]
        for w in parts:
            if drag is not None:
                w.bind("<ButtonPress-1>", lambda e, r=row: self._dnd_press(e, drag, it, r))
                w.bind("<B1-Motion>", self._dnd_motion)
                w.bind("<ButtonRelease-1>", lambda e: self._dnd_release(e, on_edit))
            elif isinstance(w, tk.Label):
                w.bind("<Button-1>", lambda e: on_edit())
        if drag is not None:
            drag["rows"].append((row, it))

        if on_menu:                                  # 우클릭 메뉴
            for w in [row] + list(row.winfo_children()):
                w.bind("<Button-3>", lambda e: (on_menu(e), "break")[1])

    # ---------- 진행률 · 이동 ----------
    def _set_progress(self, done, total):
        if not total or not done:
            self.prog_fill.place_forget()
            return
        self.prog_fill.configure(bg=C["good"] if done == total else C["accent"])
        self.prog_fill.place(x=0, y=0, relheight=1, relwidth=done / total)

    def _scroll_to_today(self):
        """오늘이 화면 아래로 밀려 있으면 오늘이 맨 위에 오도록 스크롤"""
        b = self._today_block
        if self.tab != "week" or b is None or not b.winfo_exists():
            return
        self.root.update_idletasks()
        view_h = self.canvas.winfo_height()
        total = max(1, self.body.winfo_height())
        y, h = b.winfo_y(), b.winfo_height()
        if y + h > view_h and total > view_h:
            self.canvas.yview_moveto(max(0.0, (y - S(4)) / total))

    def shift_week(self, delta):
        self.week_start += dt.timedelta(weeks=delta)
        self.render()

    def goto_today(self):
        self.week_start = monday_of(dt.date.today())
        self.render(focus_today=True)

    def _goto_week(self, d):
        if self.compact:
            self.toggle_compact()
        self.week_start = monday_of(d)
        self.render()

    def _goto_lists(self):
        if self.compact:
            self.toggle_compact()
        self.set_tab("all")
