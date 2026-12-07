"""화면 뼈대 (위에서 아래로)

  머리    탭(주간 · 전체) / 작게 보기 제목 · 찾기 · 고정 · — · ✕
          주 이동 · 진행률 / 목록 요약 · ＋ 새 목록 / 찾기 입력줄(search.py)
  진행 막대
  본문    스크롤되는 캔버스 (views.py 가 매번 다시 그림) + 알림줄(feedback.py)
  입력줄  빠른 추가 (quickbar.py)
  푸터    메모 가져오기 · 보내기 · 상태 글자 · 새로고침
"""
import tkinter as tk

from ..config import S, RIM
from ..theme import C
from .. import theme
from .kit import ThinScroll, label


class LayoutMixin:
    """위젯의 고정된 틀을 한 번 만든다 (내용은 views.py 가 그림)"""

    def _build(self):
        # 테두리 안쪽 얇은 여백(rim)을 끌면 크기 조절
        self.rim = tk.Frame(self.root, bg=C["bg"])
        self.rim.pack(fill="both", expand=True, padx=1, pady=1)
        for ev, fn in (("<Motion>", self._rim_hover), ("<ButtonPress-1>", self._resize_start),
                       ("<B1-Motion>", self._resize_move), ("<ButtonRelease-1>", self._resize_end)):
            self.rim.bind(ev, fn)
        outer = tk.Frame(self.rim, bg=C["bg"], cursor="arrow")    # 안쪽은 크기 조절 커서를 물려받지 않게
        outer.pack(fill="both", expand=True, padx=S(RIM), pady=S(RIM))

        self._build_header(outer)
        self.prog_track = tk.Frame(outer, bg=C["sep"], height=S(3))   # 진행률 막대 겸 구분선
        self.prog_track.pack(fill="x")
        self.prog_fill = tk.Frame(self.prog_track, bg=C["accent"])
        self.main = tk.Frame(outer, bg=C["bg"])
        self.main.pack(fill="both", expand=True)
        self._build_footer()
        self._build_quickbar()
        self._build_body()
        self._build_snack()
        self._apply_mode()

    def toggle_theme(self):
        """밝은 화면 ↔ 어두운 화면: 색을 바꾸고 틀부터 다시 만듦 (쓰던 글 · 스크롤 · 배너는 그대로)"""
        self._dnd_cleanup()
        self.theme = theme.use("light" if self.theme == "dark" else "dark")
        self.data["window"]["theme"] = self.theme
        self._persist(None)
        typed, pos, query = self.q_entry.get(), self.canvas.yview()[0], self._search
        banner = self._banner_msg if self._banner is not None and self._banner.winfo_exists() else None
        for job in (self._toast_job, self._snack_job, self._search_job, self._flash_job):
            if job:
                self.root.after_cancel(job)
        self._toast_job = self._snack_job = self._search_job = self._banner = None
        self._sb_shown = False
        self.root.configure(bg=C["frame"])
        self.rim.destroy()
        self._build()
        self.q_entry.insert(0, typed)
        self._quick_update()
        if banner:
            self._show_banner(banner)
        self.set_tab(self.tab, save=False)
        if query is not None:
            self.open_search(query)
        self.canvas.yview_moveto(pos)

    # ---------- 머리 ----------
    def _build_header(self, outer):
        self.header = header = tk.Frame(outer, bg=C["bg"])
        header.pack(fill="x")

        self.row1 = row1 = tk.Frame(header, bg=C["bg"])
        row1.pack(fill="x", padx=S(14), pady=(S(10), S(4)))
        self.tabs = tk.Frame(row1, bg=C["bg"])
        self.tabs.pack(side="left")
        self.tab_widgets = {}
        for key, text in (("week", "주간"), ("all", "전체")):
            f = tk.Frame(self.tabs, bg=C["bg"])
            f.pack(side="left", padx=(0, S(16)))
            lbl = label(f, text, self.f_tab, None, cursor="hand2")
            lbl.pack()
            bar = tk.Frame(f, bg=C["bg"], height=S(2))
            bar.pack(fill="x", pady=(S(2), 0))
            lbl.bind("<Button-1>", lambda e, k=key: self.set_tab(k))
            self.tab_widgets[key] = (lbl, bar)

        self._txt(row1, "✕", self.quit).pack(side="right", padx=(S(12), 0))
        self.btn_mode = self._txt(row1, "—", self.toggle_compact)
        self.btn_mode.pack(side="right", padx=(S(12), 0))

        # 작게 보기 제목: 오늘 · 11/29 (일) · 2/5
        self.ctitle = tk.Frame(row1, bg=C["bg"])
        label(self.ctitle, "오늘", self.f_tab, C["title"]).pack(side="left")
        self.lbl_cdate = label(self.ctitle, "", self.f_sub, C["sub"])
        self.lbl_cdate.pack(side="left", padx=(S(8), 0), pady=(S(3), 0))
        self.lbl_cprog = label(self.ctitle, "", self.f_status, C["muted"])
        self.lbl_cprog.pack(side="left", padx=(S(6), 0), pady=(S(3), 0))
        self.btn_pin = self._txt(row1, "고정", self.toggle_topmost,
                                 fg=C["link"] if self.topmost else C["btn"], hi=C["link_hi"])
        self.btn_pin.pack(side="right")
        self.btn_find = self._txt(row1, "찾기", self.open_search)      # 작게 보기에서는 숨김 (Ctrl+F 는 됨)

        self.row2 = row2 = tk.Frame(header, bg=C["bg"])
        row2.pack(fill="x", padx=S(14), pady=(0, S(10)))
        self.nav_week = tk.Frame(row2, bg=C["bg"])
        self._txt(self.nav_week, "‹", lambda: self.shift_week(-1), font=self.f_nav,
                  fg=C["sub"], hi=C["link"]).pack(side="left")
        self.lbl_week = label(self.nav_week, "", self.f_sub, C["sub"])
        self.lbl_week.pack(side="left", padx=S(6))
        self._txt(self.nav_week, "›", lambda: self.shift_week(1), font=self.f_nav,
                  fg=C["sub"], hi=C["link"]).pack(side="left")
        self.lbl_prog = label(self.nav_week, "", self.f_status, C["muted"])
        self.lbl_prog.pack(side="left", padx=(S(8), 0))
        self._solid(self.nav_week, "오늘", self.goto_today).pack(side="right")

        self.nav_all = tk.Frame(row2, bg=C["bg"])
        self.lbl_summary = label(self.nav_all, "", self.f_sub, C["sub"])
        self.lbl_summary.pack(side="left", pady=S(3))
        self._solid(self.nav_all, "＋ 새 목록", self.new_list).pack(side="right")
        self._build_search(row2)

        # 머리의 빈 곳을 끌면 창 이동
        for w in (header, row1, row2, self.nav_week, self.nav_all,
                  self.lbl_week, self.lbl_summary, self.lbl_prog,
                  self.ctitle, *self.ctitle.winfo_children()):
            w.bind("<Button-1>", self._drag_start)
            w.bind("<B1-Motion>", self._drag_move)
            w.bind("<ButtonRelease-1>", self._drag_end)

    # ---------- 푸터 · 본문 ----------
    def _build_footer(self):
        self.footer = footer = tk.Frame(self.main, bg=C["bg"])
        footer.pack(side="bottom", fill="x")
        self.footer_sep = tk.Frame(self.main, bg=C["sep"], height=max(1, S(1)))
        self.footer_sep.pack(side="bottom", fill="x")
        fin = tk.Frame(footer, bg=C["bg"])
        fin.pack(fill="x", padx=S(14), pady=S(8))
        label(fin, "메모", self.f_act, C["muted"]).pack(side="left")
        self._txt(fin, "가져오기", self.open_import, font=self.f_act_b,
                  fg=C["link"], hi=C["link_hi"]).pack(side="left", padx=(S(6), 0))
        label(fin, "·", self.f_act, C["muted"]).pack(side="left", padx=S(4))
        self._txt(fin, "보내기", self.open_export, font=self.f_act_b,
                  fg=C["link"], hi=C["link_hi"]).pack(side="left")
        self._txt(fin, "새로고침", lambda: self.check_update(manual=True),
                  font=self.f_act, fg=C["sub"], hi=C["title"]).pack(side="right")
        self.lbl_status = label(fin, "", self.f_status, C["muted"], anchor="center")
        self.lbl_status.pack(side="left", fill="x", expand=True, padx=S(6))

    def _build_body(self):
        self.body_wrap = tk.Frame(self.main, bg=C["bg"])
        self.body_wrap.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(self.body_wrap, bg=C["bg"], highlightthickness=0, bd=0)
        self.scroll = ThinScroll(self.body_wrap, self.canvas)
        self.canvas.configure(yscrollcommand=self.scroll.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.body = tk.Frame(self.canvas, bg=C["bg"])
        self._body_id = self.canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.body.bind("<Configure>", lambda e: self._update_scroll())
        self.canvas.bind("<Configure>", self._on_canvas_resize)
