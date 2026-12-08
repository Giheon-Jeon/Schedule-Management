"""위젯 본체 — 기능 묶음(mixin)을 합치고, 상태 · 저장 · 탭을 관리한다.

  layout.py    화면 뼈대          views.py      그리기
  actions.py   항목 동작 · 메뉴    dragdrop.py   끌어서 옮기기
  window.py    창 · 단축키        feedback.py   알림
  background.py 업데이트 · 자동 실행 · 클립보드    quickbar.py  빠른 추가
  search.py    찾기
"""
import datetime as dt

from .. import config as cfg
from ..config import S, W_WIDTH, W_HEIGHT
from ..dates import monday_of
from ..history import History
from ..model import sort_days
from ..storage import load_data, save_data, backup_daily, log_error
from ..updater import code_signature
from ..theme import C
from .. import theme
from .kit import Kit
from .layout import LayoutMixin
from .views import ViewMixin
from .actions import ActionsMixin
from .dragdrop import DragDropMixin
from .window import WindowMixin
from .feedback import FeedbackMixin
from .background import BackgroundMixin
from .quickbar import QuickBarMixin
from .search import SearchMixin


class ScheduleWidget(Kit, LayoutMixin, ViewMixin, ActionsMixin, DragDropMixin, WindowMixin,
                     FeedbackMixin, BackgroundMixin, QuickBarMixin, SearchMixin):
    def __init__(self, root):
        self.root = root
        cfg.SCALE = root.winfo_fpixels("1i") / 96.0

        self.data, notice = load_data()
        sort_days(self.data)                          # 시간 있는 일정은 위에 시간순 (예전 데이터도)
        win = self.data["window"]
        self.W = S(win.get("w") or W_WIDTH)          # 크기는 논리 픽셀로 저장 (배율이 바뀌어도 유지)
        self.H = S(win.get("h") or W_HEIGHT)
        self.compact = win.get("mode") == "compact" or bool(win.pop("collapsed", False))
        self.topmost = bool(win.get("topmost", False))
        self.tab = win.get("tab") if win.get("tab") in ("week", "all") else "week"
        self.theme = theme.use(win.get("theme"))
        self.history = History(self.data)
        try:
            backup_daily()
        except Exception as e:
            log_error("백업 실패", e)
        self._today = dt.date.today()
        self.week_start = monday_of(self._today)
        self._sig = code_signature()
        # 화면 상태
        self._geo = self._resize = self._dnd = self._dnd_cand = None
        self._drag = {"x": 0, "y": 0}
        self._today_block = self._banner = None
        self._dnd_targets = []
        self._sb_shown = False
        self._toast_job = None
        self._search = None                           # 찾는 중이면 찾을 글자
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

        for ev, fn in (("<MouseWheel>", self._on_wheel),
                       ("<Control-KeyPress>", self._on_ctrl_key),   # Ctrl+Z / Ctrl+Y (한/영 무관)
                       ("<Button-3>", self._bg_menu),
                       ("<Escape>", self._dnd_cancel)):
            root.bind(ev, fn)
        root.bind("<Button-1>", self._take_focus, add="+")
        root.bind("<Enter>", self._clip_check, add="+")          # 마우스를 올리거나
        root.bind("<FocusIn>", self._clip_check, add="+")        # 위젯을 누르면 클립보드 확인
        root.protocol("WM_DELETE_WINDOW", self.quit)
        root.report_callback_exception = self._on_tk_error
        for ms, fn in ((150, self._scroll_to_today), (1000, self._watch_desktop),
                       (1500, self._check_autostart), (2000, self.check_update),
                       (5000, self._mark_good), (30000, self._watch_day)):
            root.after(ms, fn)
        self._start_hotkey()
        if cfg.FALLBACK_MODE:
            self._show_banner("새 버전이 시작 중 오류가 나서 이전 버전으로 실행 중입니다. "
                              "내용은 data/error.log — 고친 뒤 '새로고침'을 누르세요.")
        elif notice:
            self._show_banner(notice)

    # ---------- 탭 ----------
    def set_tab(self, key, save=True, focus=True):
        """탭 바꾸기 (찾는 중이었으면 찾기는 닫음). focus: 주간이면 오늘로 스크롤"""
        self.tab = key
        self.close_search(render=False)
        for k, (lbl, bar) in self.tab_widgets.items():
            on = k == key
            lbl.configure(fg=C["title"] if on else C["muted"])
            bar.configure(bg=C["accent"] if on else C["bg"])
        self._show_nav()
        if save:
            self.data["window"]["tab"] = key
            self._persist()
        self.render(focus_today=(key == "week" and focus))

    # ---------- 저장 ----------
    def _persist(self, label="변경"):
        """저장. label: 되돌리기 목록에 남길 이름 (None 이면 기록 안 함 — 자동 생성 등)"""
        sort_days(self.data)
        try:
            self.history.record(self.data, label)
        except Exception as e:
            log_error("되돌리기 기록 실패", e)
        try:
            save_data(self.data)
        except Exception as e:
            log_error("저장 실패", e)
            self._toast("저장 실패 — data/error.log", ms=5000)

    def _commit(self, label="변경", undo_msg=None):
        """바꾼 내용 저장 + 다시 그리기 (undo_msg 를 주면 '되돌리기' 알림도)"""
        self._persist(label)
        self.render(keep_scroll=True)
        if undo_msg:
            self._undoable(undo_msg)

    def quit(self):
        self._persist()
        self.root.destroy()

    def _on_tk_error(self, exc, val, tb):
        log_error("화면 처리 중 오류", val)
        try:
            self._toast("오류가 기록됨 (data/error.log)", ms=4000)
        except Exception:  # noqa: S110 — 알림을 띄우다 또 실패해도 기록은 이미 남김
            pass
