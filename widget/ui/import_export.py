"""메모 가져오기 (붙여넣기 + 미리보기) / 메모로 보내기 (클립보드 복사)"""
import datetime as dt
import tkinter as tk

from ..config import C, S, WEEKDAYS_KR
from ..model import monday_of
from ..notes import parse_sticky_note, plan_import, export_note
from . import modal
from .kit import dday_info


class ImportDialog:
    def __init__(self, app):
        self.app = app
        top, wrap = modal.create(app)
        self.top = top
        modal.header(wrap, app, "메모 가져오기")

        inner = tk.Frame(wrap, bg=C["bg"])
        inner.pack(fill="both", expand=True, padx=S(14), pady=S(12))

        # 어느 주에 넣을지: 이번 주 / 다음 주 (+ 다른 주를 보고 있으면 그 주)
        this_ws = monday_of(dt.date.today())
        next_ws = this_ws + dt.timedelta(days=7)
        opts = [(this_ws, "이번 주"), (next_ws, "다음 주")]
        if app.week_start not in (this_ws, next_ws):
            opts.append((app.week_start, "보는 주"))
            self.target = app.week_start
        elif app.week_start == next_ws or dt.date.today().weekday() >= 5:
            self.target = next_ws            # 주말엔 보통 다음 주 계획을 씀
        else:
            self.target = this_ws
        seg = tk.Frame(inner, bg=C["bg"])
        seg.pack(fill="x", pady=(0, S(10)))
        self.seg_btns = {}
        for ws_, name in opts:
            b = tk.Label(seg, text=f"{name} {ws_.month}/{ws_.day}~", font=app.f_act,
                         padx=S(9), pady=S(3), cursor="hand2")
            b.pack(side="left", padx=(0, S(5)))
            b.bind("<Button-1>", lambda e, w=ws_: self._pick_week(w))
            self.seg_btns[ws_] = b
        self._style_seg()

        tk.Label(inner, text="Sticky Notes 내용을 붙여넣으세요 (Ctrl+V)",
                 font=app.f_act, bg=C["bg"], fg=C["sub"]).pack(anchor="w")
        self.text = tk.Text(inner, height=6, font=app.f_item, wrap="word",
                            relief="solid", bd=1, highlightthickness=1,
                            highlightbackground=C["field_bd"],
                            highlightcolor=C["accent"], padx=S(6), pady=S(5))
        self.text.pack(fill="x", pady=(S(5), S(8)))
        self.text.bind("<KeyRelease>", lambda e: self._refresh())
        self.text.bind("<<Paste>>", lambda e: self.top.after(20, self._refresh))

        tk.Label(inner, text="인식된 내용", font=app.f_act, bg=C["bg"],
                 fg=C["sub"]).pack(anchor="w")
        self.preview = tk.Text(inner, height=10, font=app.f_act, wrap="word",
                               relief="flat", bd=0, bg=C["today_bg"],
                               state="disabled", padx=S(8), pady=S(6))
        self.preview.tag_configure("h", font=app.f_act_b, foreground=C["accent_dk"])
        self.preview.tag_configure("m", foreground=C["muted"])
        self.preview.pack(fill="x", pady=(S(4), S(6)))

        tk.Label(inner, text="※ 선택한 주의 일정과 전체 목록이 메모 내용으로 바뀝니다 (완료 체크는 유지)",
                 font=app.f_status, bg=C["bg"], fg=C["muted"], justify="left",
                 wraplength=S(300)).pack(anchor="w", pady=(0, S(8)))

        _, self.apply_btn = modal.button_row(app, inner, "적용", self._apply,
                                             lambda: modal.close(top))

        try:
            clip = app.root.clipboard_get()
        except Exception:
            clip = ""
        res = parse_sticky_note(clip) if clip else None
        if res and (res["weekday"] or res["dated"] or res["lists"]):   # 메모 형식일 때만 채움
            self.text.insert("1.0", clip)
        self._refresh()
        modal.place(app, top, 340, 30)
        self.text.focus_set()
        top.bind("<Escape>", lambda e: modal.close(top))

    def _pick_week(self, ws):
        self.target = ws
        self._style_seg()
        self._refresh()

    def _style_seg(self):
        for ws_, b in self.seg_btns.items():
            on = ws_ == self.target
            b.configure(bg=C["accent"] if on else C["chip_bg"], fg="#ffffff" if on else C["sub"])

    def _line(self, e):
        tag = (e["label"] + " · ") if e.get("label") else ""
        t = tag + e["text"]
        t = t if len(t) <= 20 else t[:19] + "…"
        due = "  " + dday_info(e["date"])[0] if e.get("due") else ""
        d = e["date"]
        return f"  {WEEKDAYS_KR[d.weekday()]} {d.month}/{d.day}   {t}{due}\n"

    def _refresh(self):
        plan = plan_import(self.text.get("1.0", "end"), self.target)
        inweek, other, lists = plan["inweek"], plan["other"], plan["lists"]
        p = self.preview
        p.configure(state="normal")
        p.delete("1.0", "end")
        if not inweek and not other and not lists:
            p.insert("end", "아직 인식된 항목이 없습니다.\n\n", "m")
            p.insert("end", "====== [ 학교 일정 ] ======   → 주간\n<수요일>\n⦁ 할 일\n"
                            "[혜윰, ~11/29 일]   → 마감 D-day\n\n"
                            "---- [ 종강 후 할 일 ] ----   → 전체 목록\n⦁ 할 일", "m")
        else:
            p.insert("end", f"주간 {self.target.month}/{self.target.day}~  {len(inweek)}개\n", "h")
            for e in inweek:
                p.insert("end", self._line(e))
            if not inweek:
                p.insert("end", "  (없음)\n", "m")
            if other:
                p.insert("end", f"\n다른 주  {len(other)}개  (그 날짜에 추가)\n", "h")
                for e in other:
                    p.insert("end", self._line(e))
            if lists:
                p.insert("end", f"\n전체 목록  {len(lists)}개\n", "h")
                for L in lists:
                    dues = sum(1 for e in L["items"] if e["due_date"])
                    extra = f"  (마감 {dues})" if dues else ""
                    p.insert("end", f"  {L['name']}  ·  {len(L['items'])}개{extra}\n")
        p.configure(state="disabled")
        n = len(inweek) + len(other) + sum(len(L["items"]) for L in lists)
        self.apply_btn.configure(text=f"적용 ({n})" if n else "적용")

    def _apply(self):
        if self.app.apply_import(self.text.get("1.0", "end"), self.target):
            modal.close(self.top)


class ExportDialog:
    def __init__(self, app):
        self.app = app
        top, wrap = modal.create(app)
        self.top = top
        ws = app.week_start
        we = ws + dt.timedelta(days=6)
        modal.header(wrap, app, f"메모로 보내기 · {ws.strftime('%m/%d')}~{we.strftime('%m/%d')} 주")

        self.content = export_note(app.data, ws)
        app.copy_to_clipboard(self.content)

        inner = tk.Frame(wrap, bg=C["bg"])
        inner.pack(fill="both", expand=True, padx=S(14), pady=S(12))
        tk.Label(inner, text="클립보드에 복사했습니다.", font=app.f_act_b, bg=C["bg"],
                 fg=C["accent_dk"]).pack(anchor="w")
        tk.Label(inner, text="Sticky Notes 메모에서 Ctrl+A → Ctrl+V 하면 바뀐 내용이 반영됩니다.\n"
                             "완료한 항목은 '✓' 로 표시되고, 다시 가져와도 완료로 인식됩니다.",
                 font=app.f_status, bg=C["bg"], fg=C["sub"], justify="left",
                 wraplength=S(310)).pack(anchor="w", pady=(S(2), S(8)))

        box = tk.Text(inner, height=16, font=app.f_act, wrap="word", relief="flat", bd=0,
                      bg=C["today_bg"], padx=S(8), pady=S(6))
        box.insert("1.0", self.content)
        box.configure(state="disabled")
        box.pack(fill="x", pady=(0, S(10)))

        modal.button_row(app, inner, "다시 복사", self._copy, lambda: modal.close(top), "닫기")

        modal.place(app, top, 340, 20)
        top.bind("<Escape>", lambda e: modal.close(top))
        top.bind("<Return>", lambda e: modal.close(top))
        app._toast("메모 형식으로 복사됨")

    def _copy(self):
        self.app.copy_to_clipboard(self.content)
        self.app._toast("다시 복사됨")
