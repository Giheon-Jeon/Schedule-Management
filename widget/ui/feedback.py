"""알림 — 짧은 글은 푸터에, '되돌리기' 같은 버튼이 있으면 본문 아래 알림줄, 중요한 건 위쪽 배너"""
import tkinter as tk

from ..config import S
from ..theme import C
from .kit import ellipsize, label


class FeedbackMixin:
    """알림 — 푸터 글자 · 누를 수 있는 알림줄 · 배너"""

    def _build_snack(self):
        """알림줄 — 본문 아래쪽에 잠깐 떠 있는 검은 줄 (되돌리기 · 가져오기 등 버튼 하나)"""
        sb = C["snack"]
        self.snack = tk.Frame(self.main, bg=sb)
        self.snack_msg = label(self.snack, "", self.f_act, "#ffffff", sb, anchor="w")
        self.snack_btn = label(self.snack, "", self.f_act_b, C["snack_fg"], sb, cursor="hand2")
        self.snack_btn.pack(side="right", padx=(S(8), S(12)))
        self.snack_msg.pack(side="left", fill="x", expand=True, padx=(S(12), 0), pady=S(7))
        self.snack_btn.bind("<Enter>", lambda e: self.snack_btn.configure(fg="#ffffff"))
        self.snack_btn.bind("<Leave>", lambda e: self.snack_btn.configure(fg=C["snack_fg"]))
        self.snack_btn.bind("<Button-1>", lambda e: self._snack_click())
        self._snack_cmd = self._snack_job = None

    def _toast(self, msg, ms=2600, action=None):
        """짧은 알림은 푸터에, 누를 수 있는 동작(action=(글자, 함수))이 있으면 알림줄로"""
        if action:
            self._snack(msg, action)
            return
        self.lbl_status.configure(text=msg)
        if self._toast_job:
            self.root.after_cancel(self._toast_job)
        self._toast_job = self.root.after(ms, lambda: self.lbl_status.configure(text=""))

    def _snack(self, msg, action, ms=6000):
        self._snack_cmd = action[1]
        room = self.W - S(20 + 32) - self.f_act_b.measure(action[0])
        self.snack_msg.configure(text=ellipsize(msg, self.f_act, room))
        self.snack_btn.configure(text=action[0])
        self.snack.place(in_=self.body_wrap, relx=0.5, rely=1.0, anchor="s",
                         relwidth=1.0, width=-S(20), y=-S(8))
        self.snack.lift()
        if self._snack_job:
            self.root.after_cancel(self._snack_job)
        self._snack_job = self.root.after(ms, self._hide_snack)

    def _hide_snack(self):
        self._snack_job = self._snack_cmd = None
        self.snack.place_forget()

    def _snack_click(self):
        cmd = self._snack_cmd
        self._hide_snack()
        if cmd:
            cmd()

    def _undoable(self, msg):
        """되돌리기 버튼이 붙은 알림"""
        self._toast(msg, action=("되돌리기", self.undo))

    def _show_banner(self, msg):
        """푸터에 다 안 들어가는 중요한 알림을 본문 위에 표시 (✕ 로 닫기)"""
        if self._banner is not None:
            self._banner.destroy()
        b = tk.Frame(self.main, bg=C["danger_bg"])
        b.pack(side="top", fill="x", before=self.body_wrap)
        self._txt(b, "✕", b.destroy, font=self.f_status, fg=C["danger_fg"],
                  hi=C["title"], bg=C["danger_bg"]).pack(side="right", anchor="n",
                                                           padx=S(10), pady=S(7))
        label(b, msg, self.f_status, C["danger_fg"], C["danger_bg"],
              justify="left", anchor="w", wraplength=self.W - S(60)).pack(
            side="left", fill="x", padx=(S(13), 0), pady=S(7))
        self._banner, self._banner_msg = b, msg
