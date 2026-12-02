"""위젯 본체 — 기능 묶음(mixin)을 합치고 화면 뼈대를 만든다.

화면 구성 (위에서 아래로)
  머리  탭(주간 · 전체) / 작게 보기 제목 · 고정 · — · ✕
        주 이동 · 진행률 / 목록 요약 · ＋ 새 목록
  진행 막대
  본문  스크롤되는 캔버스 (views.py 가 매번 다시 그림) + 알림줄
  빠른 추가 입력줄 (quickbar.py)
  푸터  메모 가져오기 · 보내기 · 상태 글자 · 새로고침
"""
import datetime as dt
import tkinter as tk

from .. import config as cfg
from ..config import C, S, W_WIDTH, W_HEIGHT, RIM
from ..model import monday_of, History
from ..storage import load_data, save_data, backup_daily, log_error
from ..updater import code_signature
from .kit import Kit, ThinScroll
from .views import ViewMixin
from .actions import ActionsMixin
from .dragdrop import DragDropMixin
from .window import WindowMixin
from .feedback import FeedbackMixin
from .background import BackgroundMixin
from .quickbar import QuickBarMixin


class ScheduleWidget(Kit, ViewMixin, ActionsMixin, DragDropMixin, WindowMixin,
                     FeedbackMixin, BackgroundMixin, QuickBarMixin):
    def __init__(self, root):
        self.root = root
        cfg.SCALE = root.winfo_fpixels("1i") / 96.0

        self.data, notice = load_data()
        win = self.data["window"]
        self.W = S(win.get("w") or W_WIDTH)          # 크기는 논리 픽셀로 저장 (배율이 바뀌어도 유지)
        self.H = S(win.get("h") or W_HEIGHT)
        self.compact = win.get("mode") == "compact" or bool(win.pop("collapsed", False))
        self.topmost = bool(win.get("topmost", False))
        self.tab = win.get("tab", "week")
        self.history = History(self.data)
        try:
            backup_daily()
        except Exception as e:
            log_error("백업 실패", e)
        self.week_start = monday_of(dt.date.today())
        self._today = dt.date.today()
        self._sig = code_signature()
        # 화면 상태
        self._geo = self._resize = self._dnd = None
        self._drag = {"x": 0, "y": 0}
        self._today_block = self._banner = None
        self._sb_shown = False
        self._toast_job = None
        # 뒤에서 하는 일 상태
        self._updating = False
        self._hwnd_cache = None
        self._desk_mode = self._summoned = self._summon_own = self._watch_logged = False
        self._summon_prev_fg = None
        self._clip_at = 0.0
        self._clip_seen = set()

        root.overrideredirect(True)
        root.configure(bg=C["frame"])
        root.attributes("-topmost", self.topmost)
        self._init_fonts()
        self._place_window()
        self._build()
        self.set_tab(self.tab, save=False)

        root.bind("<MouseWheel>", self._on_wheel)
        root.bind("<Control-KeyPress>", self._on_ctrl_key)       # Ctrl+Z / Ctrl+Y (한/영 무관)
        root.bind("<Button-1>", self._take_focus, add="+")
        root.bind("<Button-3>", self._bg_menu)
        root.bind("<Escape>", self._dnd_cancel)
        root.bind("<Enter>", self._clip_check, add="+")          # 마우스를 올리거나
        root.bind("<FocusIn>", self._clip_check, add="+")        # 위젯을 누르면 클립보드 확인
        root.protocol("WM_DELETE_WINDOW", self.quit)
        root.report_callback_exception = self._on_tk_error
        root.after(150, self._scroll_to_today)
        root.after(1000, self._watch_desktop)
        root.after(1500, self._check_autostart)
        root.after(2000, lambda: self.check_update(manual=False))
        root.after(5000, self._mark_good)
        root.after(30000, self._watch_day)
        self._start_hotkey()
        if cfg.FALLBACK_MODE:
            self._show_banner("새 버전이 시작 중 오류가 나서 이전 버전으로 실행 중입니다. "
                              "내용은 data/error.log — 고친 뒤 '새로고침'을 누르세요.")
        elif notice:
            self._show_banner(notice)

    # ---------- 화면 뼈대 ----------
    def _build(self):
        # 테두리 안쪽 얇은 여백(rim)을 끌면 크기 조절
        self.rim = tk.Frame(self.root, bg=C["bg"])
        self.rim.pack(fill="both", expand=True, padx=1, pady=1)
        self.rim.bind("<Motion>", self._rim_hover)
        self.rim.bind("<ButtonPress-1>", self._resize_start)
        self.rim.bind("<B1-Motion>", self._resize_move)
        self.rim.bind("<ButtonRelease-1>", self._resize_end)
        outer = tk.Frame(self.rim, bg=C["bg"], cursor="arrow")    # 안쪽은 크기 조절 커서를 물려받지 않게
        outer.pack(fill="both", expand=True, padx=S(RIM), pady=S(RIM))

        self._build_header(outer)
        # 진행률 막대 (헤더 아래 구분선 겸용)
        self.prog_track = tk.Frame(outer, bg=C["sep"], height=S(3))
        self.prog_track.pack(fill="x")
        self.prog_fill = tk.Frame(self.prog_track, bg=C["accent"])
        self.main = tk.Frame(outer, bg=C["bg"])
        self.main.pack(fill="both", expand=True)
        self._build_footer()
        self._build_quickbar()
        self._build_body()
        self._build_snack()
        self._apply_mode()

    def _build_header(self, outer):
        self.header = header = tk.Frame(outer, bg=C["bg"])
        header.pack(fill="x")

        self.row1 = row1 = tk.Frame(header, bg=C["bg"])
        row1.pack(fill="x", padx=S(14), pady=(S(10), S(4)))
        self.tabs = tk.Frame(row1, bg=C["bg"])
        self.tabs.pack(side="left")
        self.tab_widgets = {}
        for key, label in (("week", "주간"), ("all", "전체")):
            f = tk.Frame(self.tabs, bg=C["bg"])
            f.pack(side="left", padx=(0, S(16)))
            lbl = tk.Label(f, text=label, font=self.f_tab, bg=C["bg"], cursor="hand2")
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
        tk.Label(self.ctitle, text="오늘", font=self.f_tab, bg=C["bg"],
                 fg=C["title"]).pack(side="left")
        self.lbl_cdate = tk.Label(self.ctitle, text="", font=self.f_sub, bg=C["bg"], fg=C["sub"])
        self.lbl_cdate.pack(side="left", padx=(S(8), 0), pady=(S(3), 0))
        self.lbl_cprog = tk.Label(self.ctitle, text="", font=self.f_status, bg=C["bg"],
                                  fg=C["muted"])
        self.lbl_cprog.pack(side="left", padx=(S(6), 0), pady=(S(3), 0))
        self.btn_pin = self._txt(row1, "고정", self.toggle_topmost,
                                 fg=C["accent"] if self.topmost else C["btn"], hi=C["accent_dk"])
        self.btn_pin.pack(side="right")

        self.row2 = row2 = tk.Frame(header, bg=C["bg"])
        row2.pack(fill="x", padx=S(14), pady=(0, S(10)))
        self.nav_week = tk.Frame(row2, bg=C["bg"])
        self._txt(self.nav_week, "‹", lambda: self.shift_week(-1), font=self.f_nav,
                  fg=C["sub"], hi=C["accent"]).pack(side="left")
        self.lbl_week = tk.Label(self.nav_week, text="", font=self.f_sub, bg=C["bg"], fg=C["sub"])
        self.lbl_week.pack(side="left", padx=S(6))
        self._txt(self.nav_week, "›", lambda: self.shift_week(1), font=self.f_nav,
                  fg=C["sub"], hi=C["accent"]).pack(side="left")
        self.lbl_prog = tk.Label(self.nav_week, text="", font=self.f_status, bg=C["bg"],
                                 fg=C["muted"])
        self.lbl_prog.pack(side="left", padx=(S(8), 0))
        self._solid(self.nav_week, "오늘", self.goto_today).pack(side="right")

        self.nav_all = tk.Frame(row2, bg=C["bg"])
        self.lbl_summary = tk.Label(self.nav_all, text="", font=self.f_sub, bg=C["bg"], fg=C["sub"])
        self.lbl_summary.pack(side="left", pady=S(3))
        self._solid(self.nav_all, "＋ 새 목록", self.new_list).pack(side="right")

        # 머리의 빈 곳을 끌면 창 이동
        for w in (header, row1, row2, self.nav_week, self.nav_all,
                  self.lbl_week, self.lbl_summary, self.lbl_prog,
                  self.ctitle, *self.ctitle.winfo_children()):
            w.bind("<Button-1>", self._drag_start)
            w.bind("<B1-Motion>", self._drag_move)
            w.bind("<ButtonRelease-1>", self._drag_end)

    def _build_footer(self):
        self.footer = footer = tk.Frame(self.main, bg=C["bg"])
        footer.pack(side="bottom", fill="x")
        self.footer_sep = tk.Frame(self.main, bg=C["sep"], height=max(1, S(1)))
        self.footer_sep.pack(side="bottom", fill="x")
        fin = tk.Frame(footer, bg=C["bg"])
        fin.pack(fill="x", padx=S(14), pady=S(8))
        tk.Label(fin, text="메모", font=self.f_act, bg=C["bg"], fg=C["muted"]).pack(side="left")
        self._txt(fin, "가져오기", self.open_import, font=self.f_act_b,
                  fg=C["accent"], hi=C["accent_dk"]).pack(side="left", padx=(S(6), 0))
        tk.Label(fin, text="·", font=self.f_act, bg=C["bg"], fg=C["muted"]).pack(
            side="left", padx=S(4))
        self._txt(fin, "보내기", self.open_export, font=self.f_act_b,
                  fg=C["accent"], hi=C["accent_dk"]).pack(side="left")
        self._txt(fin, "새로고침", lambda: self.check_update(manual=True),
                  font=self.f_act, fg=C["sub"], hi=C["title"]).pack(side="right")
        self.lbl_status = tk.Label(fin, text="", font=self.f_status, bg=C["bg"],
                                   fg=C["muted"], anchor="center")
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

    def _build_snack(self):
        """알림줄 — 본문 아래쪽에 잠깐 떠 있는 검은 줄 (되돌리기 · 가져오기 등 버튼 하나)"""
        sb = C["snack"]
        self.snack = tk.Frame(self.main, bg=sb)
        self.snack_msg = tk.Label(self.snack, text="", font=self.f_act, bg=sb, fg="#ffffff",
                                  anchor="w")
        self.snack_btn = tk.Label(self.snack, text="", font=self.f_act_b, bg=sb,
                                  fg=C["snack_fg"], cursor="hand2")
        self.snack_btn.pack(side="right", padx=(S(8), S(12)))
        self.snack_msg.pack(side="left", fill="x", expand=True, padx=(S(12), 0), pady=S(7))
        self.snack_btn.bind("<Enter>", lambda e: self.snack_btn.configure(fg="#ffffff"))
        self.snack_btn.bind("<Leave>", lambda e: self.snack_btn.configure(fg=C["snack_fg"]))
        self.snack_btn.bind("<Button-1>", lambda e: self._snack_click())
        self._snack_cmd = self._snack_job = None

    # ---------- 탭 ----------
    def set_tab(self, key, save=True):
        self.tab = key
        for k, (lbl, bar) in self.tab_widgets.items():
            on = k == key
            lbl.configure(fg=C["title"] if on else C["muted"])
            bar.configure(bg=C["accent"] if on else C["bg"])
        (self.nav_all if key == "week" else self.nav_week).pack_forget()
        (self.nav_week if key == "week" else self.nav_all).pack(fill="x")
        if save:
            self.data["window"]["tab"] = key
            self._persist()
        self.render(focus_today=(key == "week"))

    # ---------- 저장 ----------
    def _persist(self, label="변경"):
        """저장. label: 되돌리기 목록에 남길 이름 (None 이면 기록 안 함 — 자동 생성 등)"""
        try:
            self.history.record(self.data, label)
        except Exception as e:
            log_error("되돌리기 기록 실패", e)
        try:
            save_data(self.data)
        except Exception as e:
            log_error("저장 실패", e)
            self._toast("저장 실패 — data/error.log", ms=5000)

    def _commit(self, label="변경"):
        """바꾼 내용 저장 + 다시 그리기"""
        self._persist(label)
        self.render(keep_scroll=True)

    def quit(self):
        self._persist()
        self.root.destroy()

    def _on_tk_error(self, exc, val, tb):
        log_error("화면 처리 중 오류", val)
        try:
            self._toast("오류가 기록됨 (data/error.log)", ms=4000)
        except Exception:
            pass
