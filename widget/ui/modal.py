"""대화상자 공통 틀 — 모달 창 · 머리 · 위치 · 버튼"""
import tkinter as tk

from ..config import C, S
from ..winapi import work_area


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
    tk.Label(head, text=text, font=app.f_date, bg=C["accent"],
             fg="#ffffff").pack(side="left", padx=S(14), pady=S(8))


def place(app, top, w_logical, y_offset):
    """위젯 위쪽 y_offset 위치에, 화면(작업 영역) 밖으로 나가지 않게"""
    top.update_idletasks()
    w, h = S(w_logical), top.winfo_reqheight()
    l, t, r, b = work_area(app.root)
    px = max(l, min(app.root.winfo_x() + (app.W - w) // 2, r - w))
    py = max(t + S(20), min(app.root.winfo_y() + S(y_offset), b - h - S(12)))
    top.geometry(f"{w}x{h}+{px}+{py}")


def button(app, parent, text, cmd, bg, fg):
    b = tk.Label(parent, text=text, font=app.f_date, bg=bg, fg=fg,
                 padx=S(16), pady=S(5), cursor="hand2")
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


def entry(app, parent, width=None):
    """한 줄 입력칸"""
    kw = {"width": width} if width else {}
    return tk.Entry(parent, font=app.f_item, relief="solid", bd=1, highlightthickness=1,
                    highlightbackground=C["field_bd"], highlightcolor=C["accent"], **kw)


def toggle_chip(app, parent, text, on):
    """켜고 끄는 칩 버튼. 반환: (칩, 스타일 함수)"""
    b = tk.Label(parent, text=text, font=app.f_act, padx=S(9), pady=S(3), cursor="hand2")

    def style(v):
        b.configure(bg=C["imp_bg"] if v else C["chip_bg"],
                    fg=C["imp_fg"] if v else C["sub"])
    style(on)
    return b, style


def close(top):
    try:
        top.grab_release()
    except Exception:
        pass
    top.destroy()
