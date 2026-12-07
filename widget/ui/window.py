"""창 — 위치 · 크기 조절 · 작게 보기 · 바탕화면 보기(Win+D) 대응 · 전역 단축키 · 날짜 바뀜"""
import datetime as dt

from .. import config as cfg
from .. import winapi
from ..config import (S, W_MIN, W_MAX, H_MIN, COMPACT_MAX, RIM,
                      HOTKEY_LABEL, HOTKEY_MODS, HOTKEY_VK)
from ..dates import monday_of
from ..model import rolled_week
from ..storage import log_error
from ..winapi import work_area
from ..theme import C


class WindowMixin:
    """창 — 위치 · 크기 조절 · 작게 보기 · Win+D · 단축키 · 날짜 바뀜"""

    # ---------- 위치 · 고정 ----------
    def _place_window(self):
        x0, y0, x1, y1 = work_area(self.root)
        win = self.data["window"]
        self.W = max(S(W_MIN), min(self.W, x1 - x0, S(W_MAX)))
        self.H = max(S(H_MIN), min(self.H, y1 - y0))
        h = (win.get("ch") or S(200)) if self.compact else self.H
        x, y = win.get("px"), win.get("py")
        if not (isinstance(x, int) and isinstance(y, int)):      # 처음 · 잘못 저장된 값 → 오른쪽 아래
            x, y = x1 - self.W - S(12), y1 - h - S(12)
        x = max(x0, min(x, x1 - S(80)))
        y = max(y0, min(y, y1 - S(60)))
        self._set_geo(x, y, self.W, h)

    def _set_geo(self, x, y, w, h):
        self._geo = [int(x), int(y), int(w), int(h)]
        self.root.geometry(f"{int(w)}x{int(h)}+{int(x)}+{int(y)}")

    def toggle_topmost(self):
        self.topmost = not self.topmost
        self.root.attributes("-topmost", self.topmost)
        self.btn_pin.configure(fg=C["link"] if self.topmost else C["btn"])
        self.data["window"]["topmost"] = self.topmost
        self._persist()

    # ---------- 작게 보기 ----------
    def _apply_mode(self):
        """작게 보기 / 크게 보기에 맞게 헤더·푸터 배치"""
        if self.compact:
            self.tabs.pack_forget()
            self.btn_find.pack_forget()
            self.ctitle.pack(side="left")
            self.row2.pack_forget()
            self.row1.pack_configure(pady=(S(10), S(10)))
            self.footer.pack_forget()
            self.footer_sep.pack_forget()
            self.btn_mode.configure(text="□")
        else:
            self.ctitle.pack_forget()
            self.tabs.pack(side="left")
            self.btn_find.pack(side="right", padx=(0, S(12)), after=self.btn_pin)
            self.row1.pack_configure(pady=(S(10), S(4)))
            self.row2.pack(fill="x", padx=S(14), pady=(0, S(10)))
            below = self.qbar if self.qbar.winfo_manager() else self.body_wrap
            self.footer.pack(side="bottom", fill="x", before=below)      # 맨 아래: 푸터
            self.footer_sep.pack(side="bottom", fill="x", before=below)
            self.btn_mode.configure(text="—")

    def toggle_compact(self):
        """— : 오늘 할 일만 보이게 작게 / □ : 원래 크기로 (아래쪽 끝 기준)"""
        self.close_search(render=False)
        self.compact = not self.compact
        x, y, w, h = self._geo
        bottom = y + h
        self._apply_mode()
        self.data["window"]["mode"] = "compact" if self.compact else "full"
        if self.compact:
            self.render()
        else:
            top = work_area(self.root)[1]
            self._set_geo(x, max(top, bottom - self.H), w, self.H)
            self.week_start = monday_of(dt.date.today())
            self.render(focus_today=self.tab == "week")
        self.data["window"]["px"], self.data["window"]["py"] = self._geo[0], self._geo[1]
        self._persist()

    def _fit_compact(self):
        """작게 보기 높이를 내용에 맞춤 (아래쪽 끝은 그대로 두고 위로 늘거나 줄어듦)"""
        need = (self.header.winfo_reqheight() + S(3) + self.body.winfo_reqheight()
                + 2 * S(RIM) + 2)
        if self.qbar.winfo_manager():
            need += self.qbar.winfo_reqheight()
        if self._banner is not None and self._banner.winfo_exists():
            need += self._banner.winfo_reqheight()
        _, top, _, bottom = work_area(self.root)
        h = max(S(120), min(need, S(COMPACT_MAX), bottom - top))
        x, y, w, oh = self._geo
        if h != oh:
            self._set_geo(x, max(top, y + oh - h), w, h)
            self.data["window"]["py"] = self._geo[1]
        self.data["window"]["ch"] = h

    # ---------- 크기 조절 (가장자리 끌기) ----------
    def _rim_zone(self, e):
        """(왼쪽, 오른쪽, 위, 아래) 가장자리 위인지 — 작게 보기는 높이 조절 없음"""
        w, h = self.rim.winfo_width(), self.rim.winfo_height()
        m = S(16)                                       # 모서리 판정 범위
        top, bottom = (False, False) if self.compact else (e.y < m, e.y > h - m)
        return e.x < m, e.x > w - m, top, bottom

    def _rim_hover(self, e):
        left, right, top, bottom = self._rim_zone(e)
        if (top and left) or (bottom and right):
            cur = "size_nw_se"
        elif (top and right) or (bottom and left):
            cur = "size_ne_sw"
        elif left or right:
            cur = "size_we"
        elif top or bottom:
            cur = "size_ns"
        else:
            cur = ""
        self.rim.configure(cursor=cur)

    def _resize_start(self, e):
        zone = self._rim_zone(e)
        self._resize = (zone, e.x_root, e.y_root, list(self._geo)) if any(zone) else None

    def _resize_move(self, e):
        if not self._resize:
            return
        (left, right, top, bottom), sx, sy, (x, y, w, h) = self._resize
        dx, dy = e.x_root - sx, e.y_root - sy
        x0, y0, x1, y1 = work_area(self.root)

        def cw(v):
            return max(S(W_MIN), min(v, S(W_MAX), x1 - x0))

        def ch(v):
            return max(S(H_MIN), min(v, y1 - y0))
        if left:
            nw = cw(w - dx)
            x, w = x + w - nw, nw
        elif right:
            w = cw(w + dx)
        if top:
            nh = ch(h - dy)
            y, h = y + h - nh, nh
        elif bottom:
            h = ch(h + dy)
        self._set_geo(x, y, w, h)

    def _resize_end(self, e):
        if not self._resize:
            return
        self._resize = None
        x, y, w, h = self._geo
        self.W = w
        win = self.data["window"]
        win["w"] = round(w / cfg.SCALE)
        if not self.compact:
            self.H = h
            win["h"] = round(h / cfg.SCALE)
        win["px"], win["py"] = x, y
        self._persist()
        self.render(keep_scroll=True)               # 글자 줄바꿈 폭 다시 계산

    # ---------- 창 이동 · 스크롤 ----------
    def _drag_start(self, e):
        self._drag["x"] = e.x_root - self.root.winfo_x()
        self._drag["y"] = e.y_root - self.root.winfo_y()

    def _drag_move(self, e):
        x, y, w, h = self._geo
        self._set_geo(e.x_root - self._drag["x"], e.y_root - self._drag["y"], w, h)

    def _drag_end(self, e):
        self.data["window"]["px"] = self.root.winfo_x()
        self.data["window"]["py"] = self.root.winfo_y()
        self._persist()

    def _on_wheel(self, e):
        if self._sb_shown:
            self.canvas.yview_scroll(int(-e.delta / 120), "units")

    # ---------- 날짜 바뀜 ----------
    def _watch_day(self):
        """날짜가 바뀌면(자정 · 절전에서 깨어남) '오늘' · D-day · 이번 주를 갱신 (30초마다 확인)"""
        try:
            self._roll_day(dt.date.today())
        except Exception as e:
            log_error("날짜 갱신 오류", e)
        self.root.after(30000, self._watch_day)

    def _roll_day(self, today):
        if today == self._today or self._dnd or self._resize:
            return                    # 끌기 · 크기 조절 중이면 다음 확인 때
        old, self._today = self._today, today
        ws = rolled_week(self.week_start, old, today)
        moved = ws != self.week_start
        self.week_start = ws
        self.render(keep_scroll=not moved, focus_today=moved)

    # ---------- Win+D 대응 · 전역 단축키 ----------
    def _hwnd(self):
        if not self._hwnd_cache:
            self._hwnd_cache = winapi.root_hwnd(self.root.winfo_id())
        return self._hwnd_cache

    def _watch_desktop(self):
        """바탕화면 보기(Win+D)로 바탕화면이 맨 앞에 오면 위젯을 그 위로 다시 올림 (0.4초마다)"""
        if not winapi.IS_WIN:
            return
        try:
            hwnd, fg = self._hwnd(), winapi.foreground()
            desk = winapi.is_desktop(fg)
            if desk:
                winapi.ensure_shown(hwnd)
                if not self._desk_mode:
                    winapi.set_topmost(hwnd, True)
            elif self._summoned:
                # 단축키로 불러온 뒤: 위젯을 한 번 쓰고 다른 창으로 넘어가면 원래대로
                if fg == hwnd:
                    self._summon_own = True
                elif fg and (fg != self._summon_prev_fg or self._summon_own):
                    self._summoned = False
                    if not self.topmost:
                        winapi.set_topmost(hwnd, False)
            elif self._desk_mode and not self.topmost:
                winapi.set_topmost(hwnd, False)
            self._desk_mode = desk
        except Exception as e:
            if not self._watch_logged:
                self._watch_logged = True
                log_error("바탕화면 감시 오류", e)
        self.root.after(400, self._watch_desktop)

    def _start_hotkey(self):
        winapi.listen_hotkey(
            HOTKEY_MODS, HOTKEY_VK,
            on_press=lambda: self.root.after(0, self.summon),
            on_fail=lambda: self.root.after(
                0, lambda: self._toast(f"단축키 {HOTKEY_LABEL} 사용 불가", ms=6000)))

    def summon(self):
        """단축키: 위젯을 맨 앞으로 불러오기 (이미 앞에 있으면 다시 뒤로)"""
        hwnd = self._hwnd()
        if self._summoned and winapi.foreground() == hwnd:
            self._summoned = False
            if not self.topmost:
                winapi.set_topmost(hwnd, False)
            self.root.lower()
            return
        self._summon_prev_fg = winapi.foreground()
        self._summon_own = False
        self._summoned = True
        winapi.bring_to_front(hwnd)
        self.root.focus_force()
        self.focus_quick()                 # 불러오면 바로 입력할 수 있게
        self._clip_check()
