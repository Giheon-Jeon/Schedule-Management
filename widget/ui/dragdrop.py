"""끌어서 옮기기 — 그릴 때 등록한 self._dnd_targets(요일 · 목록 칸)의 화면 좌표로 놓을 자리를 계산"""
import tkinter as tk

from ..config import C, S, WEEKDAYS_KR
from ..model import from_iso, reorder_item, move_list_item
from .kit import ellipsize


class DragDropMixin:
    """항목을 끌어 순서 바꾸기 / 다른 요일 · 다른 목록으로 옮기기"""

    def _dnd_press(self, e, target, it, row):
        self._dnd_cand = {"x": e.x_root, "y": e.y_root, "target": target, "item": it, "row": row}

    def _dnd_motion(self, e):
        c = getattr(self, "_dnd_cand", None)
        if c is None:
            return
        if self._dnd is None:
            if abs(e.x_root - c["x"]) < S(6) and abs(e.y_root - c["y"]) < S(6):
                return
            self._dnd_begin(c)
        self._dnd_update(e.x_root, e.y_root)

    def _dnd_release(self, e, click):
        c, self._dnd_cand = getattr(self, "_dnd_cand", None), None
        if self._dnd is None:
            if c is not None and click:
                click()
            return
        self._dnd_finish(e.x_root, e.y_root)

    def _dnd_begin(self, c):
        row, it = c["row"], c["item"]
        kids = row.winfo_children()
        color = kids[0].cget("bg") if kids else C["accent"]
        for w in kids:                                   # 원래 자리는 흐리게
            if isinstance(w, tk.Label):
                w.configure(fg=C["muted"])
        g = tk.Toplevel(self.root)
        g.overrideredirect(True)
        g.attributes("-topmost", True)
        try:
            g.attributes("-alpha", 0.92)
        except tk.TclError:
            pass
        g.configure(bg=C["accent"])
        box = tk.Frame(g, bg=C["bg"])
        box.pack(padx=1, pady=1)
        tk.Frame(box, bg=color, width=S(3)).pack(side="left", fill="y")
        tk.Label(box, text=ellipsize(it.get("text", ""), self.f_item, S(220)),
                 font=self.f_item, bg=C["bg"], fg=C["text"],
                 padx=S(8), pady=S(3)).pack(side="left")
        line = tk.Frame(self.body, bg=C["accent"], height=S(2))
        self._dnd = {"src": c["target"], "item": it, "ghost": g, "line": line,
                     "drop": None, "edge": 0, "pos": (c["x"], c["y"]), "job": None}
        self._dnd["job"] = self.root.after(30, self._dnd_autoscroll)

    def _dnd_update(self, x, y):
        d = self._dnd
        d["pos"] = (x, y)
        g = d["ghost"]
        g.geometry(f"+{x + S(14)}+{y - g.winfo_reqheight() // 2}")
        g.lift()
        cv = self.canvas
        cx, cy, cw, ch = cv.winfo_rootx(), cv.winfo_rooty(), cv.winfo_width(), cv.winfo_height()
        near_x = cx - S(60) <= x <= cx + cw + S(60)
        d["edge"] = 0
        if near_x and y < cy + S(28):
            d["edge"] = -1
        elif near_x and y > cy + ch - S(28):
            d["edge"] = 1
        drop = None
        if near_x and cy <= y <= cy + ch:
            tgt = None
            for t in self._dnd_targets:
                if t["block"].winfo_rooty() <= y:
                    tgt = t
                else:
                    break
            if tgt and y <= tgt["block"].winfo_rooty() + tgt["block"].winfo_height() + S(4):
                rows = tgt["rows"]
                idx = sum(1 for r, _ in rows if r.winfo_rooty() + r.winfo_height() / 2 < y)
                if rows and idx < len(rows):
                    ly = rows[idx][0].winfo_rooty() - S(2)
                elif rows:
                    r = rows[-1][0]
                    ly = r.winfo_rooty() + r.winfo_height() + S(1)
                else:
                    b = tgt["block"]
                    ly = b.winfo_rooty() + b.winfo_height() - S(5)
                    idx = tgt["count"]
                drop = (tgt, idx)
                d["line"].place(x=S(16), y=ly - self.body.winfo_rooty(), relwidth=1,
                                width=-S(28), height=S(2))
                d["line"].lift()
        if drop is None:
            d["line"].place_forget()
        d["drop"] = drop

    def _dnd_autoscroll(self):
        d = self._dnd
        if d is None:
            return
        if d["edge"] and self._sb_shown:
            top = self.canvas.yview()[0]
            self.canvas.yview_moveto(top + d["edge"] * S(8) / max(1, self.body.winfo_height()))
            self._dnd_update(*d["pos"])
        d["job"] = self.root.after(30, self._dnd_autoscroll)

    def _dnd_cleanup(self):
        d, self._dnd = self._dnd, None
        if d is None:
            return
        if d["job"]:
            self.root.after_cancel(d["job"])
        for w in (d["ghost"], d["line"]):
            try:
                w.destroy()
            except tk.TclError:
                pass
        return d

    def _dnd_cancel(self, e=None):
        if self._dnd:
            self._dnd_cleanup()
            self.render(keep_scroll=True)

    def _dnd_finish(self, x, y):
        self._dnd_update(x, y)
        d = self._dnd_cleanup()
        if not d["drop"]:
            self.render(keep_scroll=True)
            return
        (tgt, index), src, it = d["drop"], d["src"], d["item"]
        if src["kind"] != tgt["kind"]:
            self.render(keep_scroll=True)
            return
        if tgt["kind"] == "day":
            cur = self.data["items"].get(src["key"], [])
        else:
            cur = src["key"]["items"]
        old = next((i for i, x in enumerate(cur) if x is it), None)
        same = (src["key"] == tgt["key"]) if tgt["kind"] == "day" else (src["key"] is tgt["key"])
        if same:
            if old is None or index in (old, old + 1):      # 제자리
                self.render(keep_scroll=True)
                return
            if tgt["kind"] == "day":
                reorder_item(self.data, src["key"], it, tgt["key"], index)
            else:
                move_list_item(src["key"], it, tgt["key"], index)
            self._commit("순서 바꾸기")
            return
        if tgt["kind"] == "day":
            reorder_item(self.data, src["key"], it, tgt["key"], index)
            to = from_iso(tgt["key"])
            self._commit("옮기기")
            self._undoable(f"{to.month}/{to.day}({WEEKDAYS_KR[to.weekday()]})로 옮김")
        else:
            move_list_item(src["key"], it, tgt["key"], index)
            self._commit("옮기기")
            self._undoable(f"'{tgt['key']['name']}'(으)로 옮김")
