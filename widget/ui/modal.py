"""대화상자 공통 틀 — 모달 창 · 머리 · 위치 · 버튼 · 입력칸 · 칩"""
import tkinter as tk

from ..config import S
from ..winapi import work_area
from ..theme import C
from .kit import label


def create(app):
    """위젯 위에 뜨는 테두리 없는 모달 창. 반환: (창, 안쪽 틀)"""
    top = tk.Toplevel(app.root)
    top.overrideredirect(True)
    top.configure(bg=C["frame"])
    top.attributes("-topmost", True)
    top.grab_set()
    wrap = tk.Frame(top, bg=C["bg"])
    wrap.pack(fill="both", expand=True, padx=1, pady=1)
    return top, wrap


def header(wrap, app, text):
    """보라색 제목 줄"""
    head = tk.Frame(wrap, bg=C["accent"])
    head.pack(fill="x")
    label(head, text, app.f_date, "#ffffff", C["accent"]).pack(side="left", padx=S(14), pady=S(8))


def body(wrap, padx=16, pady=14):
    """제목 아래 안쪽 틀"""
    inner = tk.Frame(wrap, bg=C["bg"])
    inner.pack(fill="both", expand=True, padx=S(padx), pady=S(pady))
    return inner


def caption(app, parent, text):
    """입력칸 위의 작은 제목"""
    return label(parent, text, app.f_act, C["sub"])


def hint(app, parent, text, **kw):
    """흐린 안내 글자"""
    return label(parent, text, app.f_status, C["muted"], **kw)


def place(app, top, w_logical, y_offset):
    """위젯 위쪽 y_offset 위치에, 화면(작업 영역) 밖으로 나가지 않게"""
    top.update_idletasks()
    w, h = S(w_logical), top.winfo_reqheight()
    x0, y0, x1, y1 = work_area(app.root)
    px = max(x0, min(app.root.winfo_x() + (app.W - w) // 2, x1 - w))
    py = max(y0 + S(20), min(app.root.winfo_y() + S(y_offset), y1 - h - S(12)))
    top.geometry(f"{w}x{h}+{px}+{py}")


def button(app, parent, text, cmd, bg, fg):
    b = label(parent, text, app.f_date, fg, bg, padx=S(16), pady=S(5), cursor="hand2")
    b.bind("<Button-1>", lambda e: cmd())
    return b


def button_row(app, parent, ok_text, on_ok, on_cancel, cancel_text="취소"):
    """오른쪽 아래 [확인][취소] 줄. 반환: (줄, 확인 버튼) — 줄 왼쪽에 삭제 버튼을 더 붙일 수 있음"""
    row = tk.Frame(parent, bg=C["bg"])
    row.pack(fill="x")
    button(app, row, cancel_text, on_cancel, C["chip_bg"], C["text"]).pack(
        side="right", padx=(S(6), 0))
    ok = button(app, row, ok_text, on_ok, C["accent"], "#ffffff")
    ok.pack(side="right")
    return row, ok


def danger_button(app, parent, text, cmd):
    return button(app, parent, text, cmd, C["danger_bg"], C["danger_fg"])


def field(bg=None):
    """입력칸 · 글 상자 색 (정하지 않으면 Windows 기본 흰색이 됨)"""
    return {"bg": bg or C["field_bg"], "fg": C["field_fg"], "insertbackground": C["field_fg"]}


def entry(app, parent, width=None):
    """한 줄 입력칸"""
    kw = {"width": width} if width else {}
    return tk.Entry(parent, font=app.f_item, relief="solid", bd=1, highlightthickness=1,
                    highlightbackground=C["field_bd"], highlightcolor=C["accent"], **field(), **kw)


def mark_invalid(ent, bad=True):
    """입력칸 테두리를 빨갛게 (bad=False 면 원래대로)"""
    ent.configure(highlightbackground=C["danger_fg"] if bad else C["field_bd"])


# ---------- 칩 (고르는 작은 버튼) ----------
def chip(app, parent, text, cmd, padx=9):
    b = tk.Label(parent, text=text, font=app.f_act, padx=S(padx), pady=S(3), cursor="hand2")
    b.bind("<Button-1>", lambda e: cmd())
    return b


def paint(b, on, on_bg=None, on_fg="#ffffff", off_fg=None):
    """칩 색: 고른 것은 on_bg(기본 보라), 아닌 것은 회색 바탕"""
    b.configure(bg=(on_bg or C["accent"]) if on else C["chip_bg"],
                fg=on_fg if on else (off_fg or C["sub"]))


class Toggle:
    """켜고 끄는 칩 (중요 · D-day 표시) — .on 으로 상태를 읽음"""

    def __init__(self, app, parent, text, on):
        self.on = bool(on)
        self.widget = chip(app, parent, text, self.flip)
        self._paint()

    def flip(self):
        self.on = not self.on
        self._paint()

    def _paint(self):
        paint(self.widget, self.on, C["imp_bg"], C["imp_fg"])

    def pack(self, **kw):
        self.widget.pack(**kw)


def close(top):
    try:
        top.grab_release()
    except tk.TclError:
        pass
    top.destroy()
