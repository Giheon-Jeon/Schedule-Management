"""공통 화면 부품 — 글꼴 · 글자 버튼 · 배지 · 체크박스 · 구분선 · 얇은 스크롤바"""
import zlib
import datetime as dt
import tkinter as tk
from tkinter import font as tkfont

from ..config import S, FONT
from ..theme import C

FONTS = {                         # self.f_<이름>
    "tab": dict(size=12, weight="bold"), "nav": dict(size=13, weight="bold"),
    "sub": dict(size=9), "ctrl": dict(size=9), "act": dict(size=9),
    "act_b": dict(size=9, weight="bold"), "chip": dict(size=9, weight="bold"),
    "date": dict(size=9, weight="bold"), "list": dict(size=10, weight="bold"),
    "add": dict(size=12), "item": dict(size=10), "item_b": dict(size=10, weight="bold"),
    "item_done": dict(size=10, overstrike=1), "tag": dict(size=8, weight="bold"),
    "status": dict(size=8),
}


def dday_info(d):
    """(표시 글자, 남은 일수, (배경, 글자색))"""
    n = (d - dt.date.today()).days
    txt = "D-day" if n == 0 else (f"D-{n}" if n > 0 else f"D+{-n}")
    if n <= 1:
        col = (C["danger_bg"], C["danger_fg"])
    elif n <= 3:
        col = (C["warn_bg"], C["warn_fg"])
    else:
        col = (C["chip_bg"], C["chip_fg"])
    return txt, n, col


def tag_colors(name):
    """과목 태그 색 — 이름이 같으면 항상 같은 색"""
    return C["tags"][zlib.crc32(name.encode("utf-8")) % len(C["tags"])]


def label(parent, text, font, fg, bg=None, **kw):
    """글자 한 줄 (배경 기본값은 화면 바탕색)"""
    return tk.Label(parent, text=text, font=font, fg=fg, bg=bg or C["bg"], **kw)


def spacer(parent, h, bg=None):
    """세로 여백"""
    tk.Frame(parent, bg=bg or C["bg"], height=S(h)).pack()


def hline(parent, **pack):
    """1px 구분선"""
    tk.Frame(parent, bg=C["sep"], height=max(1, S(1))).pack(fill="x", **pack)


def ellipsize(text, font, width):
    """width 픽셀에 안 들어가면 뒤를 … 로 줄임"""
    if font.measure(text) <= width:
        return text
    while text and font.measure(text + "…") > width:
        text = text[:-1]
    return text + "…"


class Kit:
    """위젯 본체가 쓰는 부품 만들기"""

    def _init_fonts(self):
        for name, kw in FONTS.items():
            setattr(self, "f_" + name, tkfont.Font(family=FONT, **kw))

    def _txt(self, parent, text, cmd, font=None, fg=None, hi=None, bg=None):
        """글자 버튼 (마우스를 올리면 hi 색)"""
        font, fg = font or self.f_ctrl, fg or C["btn"]
        hi, bg = hi or C["btn_hi"], bg or C["bg"]
        b = tk.Label(parent, text=text, font=font, bg=bg, fg=fg, cursor="hand2")
        b.bind("<Button-1>", lambda e: cmd())
        b.bind("<Enter>", lambda e: b.configure(fg=hi))
        b.bind("<Leave>", lambda e: b.configure(fg=fg))
        return b

    def _solid(self, parent, text, cmd):
        """색이 채워진 작은 버튼"""
        b = tk.Label(parent, text=text, font=self.f_act, bg=C["accent"],
                     fg="#ffffff", cursor="hand2", padx=S(10), pady=S(2))
        b.bind("<Button-1>", lambda e: cmd())
        b.bind("<Enter>", lambda e: b.configure(bg=C["accent_dk"]))
        b.bind("<Leave>", lambda e: b.configure(bg=C["accent"]))
        return b

    def _badge(self, parent, text, bg, fg, font=None):
        return tk.Label(parent, text=text, font=font or self.f_tag, bg=bg, fg=fg,
                        padx=S(4), pady=0)

    def _checkbox(self, parent, bg, done, cmd):
        sz = S(14)
        cv = tk.Canvas(parent, width=sz, height=sz, bg=bg, highlightthickness=0,
                       bd=0, cursor="hand2")
        if done:
            cv.create_rectangle(0, 0, sz, sz, fill=C["done"], outline="")
            cv.create_line(sz * 0.24, sz * 0.52, sz * 0.43, sz * 0.71, sz * 0.78, sz * 0.31,
                           fill=C["check"], width=max(2, S(1.6)),
                           capstyle="round", joinstyle="round")
        else:
            w = max(1, S(1.2))
            cv.create_rectangle(w // 2 + 1, w // 2 + 1, sz - w // 2 - 1, sz - w // 2 - 1,
                                outline=C["box"], width=w)
            cv.bind("<Enter>", lambda e: cv.itemconfig("all", outline=C["accent"]))
            cv.bind("<Leave>", lambda e: cv.itemconfig("all", outline=C["box"]))
        cv.bind("<Button-1>", lambda e: cmd())
        return cv


class ThinScroll(tk.Canvas):
    """얇은 스크롤바 (Tk 기본 스크롤바는 두껍고 투박함)"""

    def __init__(self, parent, target):
        super().__init__(parent, width=S(5), bg=C["bg"], highlightthickness=0, bd=0)
        self.target = target
        self.first, self.last = 0.0, 1.0
        self._color = C["scroll"]
        self._grab = None
        self.bind("<Configure>", lambda e: self._draw())
        self.bind("<Enter>", lambda e: self._hover(C["scroll_hi"]))
        self.bind("<Leave>", lambda e: self._hover(C["scroll"]))
        self.bind("<Button-1>", self._press)
        self.bind("<B1-Motion>", self._move)

    def set(self, first, last):
        self.first, self.last = float(first), float(last)
        self._draw()

    def _hover(self, color):
        self._color = color
        self._draw()

    def _draw(self):
        self.delete("all")
        h, w = self.winfo_height(), self.winfo_width()
        if self.last - self.first >= 1.0 or h <= 1:
            return
        y1 = self.first * h
        y2 = max(y1 + S(24), self.last * h)
        self.create_rectangle(0, y1, w, y2, fill=self._color, outline="")

    def _press(self, e):
        h = max(1, self.winfo_height())
        span = self.last - self.first
        if not (self.first * h <= e.y <= self.last * h):     # 트랙 클릭 → 그 위치로 이동
            self.target.yview_moveto(e.y / h - span / 2)
        self._grab = (e.y, self.first)

    def _move(self, e):
        if self._grab:
            y0, f0 = self._grab
            self.target.yview_moveto(f0 + (e.y - y0) / max(1, self.winfo_height()))
