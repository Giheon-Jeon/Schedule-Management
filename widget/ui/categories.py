"""카테고리 관리 — 추가 · 이름 · 색 · 삭제 · 합치기"""
import tkinter as tk

from ..config import C, S, IMPORT_PALETTE
from ..model import category_usage, category_fallback
from . import modal


class CategoryDialog:
    def __init__(self, app, on_close=None):
        self.app, self.on_close = app, on_close
        self.use = category_usage(app.data)
        self.rows = []
        self._pal_row = None
        top, wrap = modal.create(app)
        self.top = top
        modal.header(wrap, app, "카테고리 관리")

        inner = tk.Frame(wrap, bg=C["bg"])
        inner.pack(fill="both", expand=True, padx=S(16), pady=S(14))
        tk.Label(inner, text="색 칸을 누르면 색을 바꿀 수 있습니다", font=app.f_status,
                 bg=C["bg"], fg=C["muted"]).pack(anchor="w", pady=(0, S(8)))
        self.box = tk.Frame(inner, bg=C["bg"])
        self.box.pack(fill="x")
        for c in app.data["categories"]:
            self._add_row(c["name"], c["color"], c["name"])

        tools = tk.Frame(inner, bg=C["bg"])
        tools.pack(fill="x", pady=(S(4), 0))
        app._txt(tools, "＋ 새 카테고리", self._new, font=app.f_act_b, fg=C["accent"],
                 hi=C["accent_dk"]).pack(side="left")
        self.btn_clean = app._txt(tools, "", self._clean, font=app.f_act, fg=C["sub"])
        self.msg = tk.Label(inner, text="", font=app.f_status, bg=C["bg"], fg=C["muted"],
                            wraplength=S(288), justify="left", anchor="w")
        self.msg.pack(fill="x", pady=(S(10), S(14)))

        modal.button_row(app, inner, "저장", self._save, self._close)
        self._refresh()
        top.bind("<Return>", lambda e: self._save())
        top.bind("<Escape>", lambda e: self._close())

    # ----- 줄 -----
    def _add_row(self, name, color, orig):
        app = self.app
        r = {"orig": orig, "color": color, "deleted": False}
        f = tk.Frame(self.box, bg=C["bg"])
        f.pack(fill="x", pady=(0, S(6)))
        line = tk.Frame(f, bg=C["bg"])
        line.pack(fill="x")
        sw = tk.Frame(line, bg=color, width=S(20), height=S(20), cursor="hand2",
                      highlightthickness=0)
        sw.pack(side="left")
        sw.pack_propagate(False)
        sw.bind("<Button-1>", lambda e: self._toggle_palette(r))
        dl = app._txt(line, "삭제", lambda: self._toggle_del(r), font=app.f_act,
                      fg=C["muted"], hi=C["danger_fg"])
        dl.pack(side="right", padx=(S(8), 0))
        info = tk.Label(line, text="", font=app.f_status, bg=C["bg"], fg=C["muted"],
                        width=5, anchor="e")
        info.pack(side="right")
        e = tk.Entry(line, font=app.f_item, relief="flat", bd=0, width=1,
                     highlightthickness=1, highlightbackground=C["field_bd"],
                     highlightcolor=C["accent"], disabledbackground=C["sep"],
                     disabledforeground=C["muted"])
        e.pack(side="left", fill="x", expand=True, padx=(S(8), S(4)), ipady=S(4))
        e.insert(0, name)
        e.bind("<KeyRelease>", lambda ev: self._refresh(refit=False))
        r.update(frame=f, swatch=sw, entry=e, info=info, delbtn=dl, pal=None)
        self.rows.append(r)
        self._style_row(r)
        return r

    def _style_row(self, r):
        if r["deleted"]:
            r["entry"].configure(state="disabled")
            r["swatch"].configure(bg=C["done"])
            r["delbtn"].configure(text="복구")
            r["info"].configure(text="삭제됨", fg=C["danger_fg"])
        else:
            r["entry"].configure(state="normal")
            r["swatch"].configure(bg=r["color"])
            r["delbtn"].configure(text="삭제")
            if r["orig"] is None:
                r["info"].configure(text="새로", fg=C["accent"])
            else:
                n = self.use.get(r["orig"])
                r["info"].configure(text=f"{n}개" if n else ("반복" if n == 0 else "안 씀"),
                                    fg=C["muted"])

    def _toggle_del(self, r):
        if r["orig"] is None:                  # 방금 추가한 줄은 그냥 없앰
            r["frame"].destroy()
            self.rows.remove(r)
            if self._pal_row is r:
                self._pal_row = None
        else:
            r["deleted"] = not r["deleted"]
            if r["deleted"] and self._pal_row is r:
                self._close_palette()
            self._style_row(r)
        self._refresh()

    # ----- 색 고르기 -----
    def _toggle_palette(self, r):
        if r["deleted"]:
            return
        same = self._pal_row is r
        self._close_palette()
        if not same:
            pal = tk.Frame(r["frame"], bg=C["bg"])
            pal.pack(fill="x", pady=(S(6), S(2)))
            for col in IMPORT_PALETTE:
                on = col.lower() == r["color"].lower()
                b = tk.Frame(pal, bg=col, width=S(20), height=S(20), cursor="hand2",
                             highlightthickness=S(2) if on else 0,
                             highlightbackground=C["title"], highlightcolor=C["title"])
                b.pack(side="left", padx=(0, S(5)))
                b.bind("<Button-1>", lambda e, col=col: self._set_color(r, col))
            r["pal"] = pal
            self._pal_row = r
        self._refit()

    def _close_palette(self):
        r = self._pal_row
        if r is not None and r["pal"] is not None and r["pal"].winfo_exists():
            r["pal"].destroy()
        if r is not None:
            r["pal"] = None
        self._pal_row = None

    def _set_color(self, r, col):
        r["color"] = col
        self._close_palette()
        self._style_row(r)
        self._refit()

    # ----- 추가 · 정리 -----
    def _new(self):
        used = {r["color"].lower() for r in self.rows}
        col = next((c for c in IMPORT_PALETTE if c.lower() not in used),
                   IMPORT_PALETTE[len(self.rows) % len(IMPORT_PALETTE)])
        r = self._add_row("", col, None)
        self._refresh()
        r["entry"].focus_set()

    def _unused(self):
        return [r for r in self.rows
                if r["orig"] is not None and not r["deleted"] and r["orig"] not in self.use]

    def _clean(self):
        for r in self._unused():
            r["deleted"] = True
            self._style_row(r)
        self._refresh()

    # ----- 안내 문구 -----
    def _rows_out(self):
        return [{"orig": r["orig"], "name": r["entry"].get().strip(), "color": r["color"],
                 "deleted": r["deleted"]}
                for r in self.rows if r["orig"] is not None or r["entry"].get().strip()]

    def _refresh(self, refit=True):
        n = len(self._unused())
        if n:
            self.btn_clean.configure(text=f"안 쓰는 것 정리 ({n})")
            self.btn_clean.pack(side="right")
        else:
            self.btn_clean.pack_forget()
        rows = self._rows_out()
        kept = [x["name"] for x in rows if not x["deleted"] and x["name"]]
        moving = sum(self.use.get(x["orig"]) or 0 for x in rows
                     if x["deleted"] and x["orig"] not in kept)
        dup = len(kept) != len(set(kept))
        tips, warn = [], False
        if moving and kept:
            tips.append(f"삭제하면 쓰던 일정 {moving}개는 '{category_fallback(kept)}'(으)로 옮겨집니다")
            warn = True
        if dup:
            tips.append("이름이 같은 카테고리는 저장할 때 하나로 합쳐집니다")
            warn = True
        if not tips:
            tips.append("이름을 바꾸면 그 카테고리의 일정과 메모 섹션 이름도 함께 바뀝니다")
        self.msg.configure(text="\n".join(tips), fg=C["warn_fg"] if warn else C["muted"])
        if refit:
            self._refit()

    def _refit(self):
        modal.place(self.app, self.top, 320, 60)

    # ----- 저장 · 닫기 -----
    def _save(self):
        rows = self._rows_out()
        bad = [r for r in self.rows if r["orig"] is not None and not r["deleted"]
               and not r["entry"].get().strip()]
        for r in self.rows:
            r["entry"].configure(highlightbackground=C["danger_fg"] if r in bad else C["field_bd"])
        if bad:
            self.msg.configure(text="이름을 비울 수 없습니다", fg=C["danger_fg"])
            return
        if not any(not x["deleted"] for x in rows):
            self.msg.configure(text="카테고리가 하나는 있어야 합니다", fg=C["danger_fg"])
            return
        before = [{"orig": c["name"], "name": c["name"], "color": c["color"], "deleted": False}
                  for c in self.app.data["categories"]]
        ren = {}
        if rows != before:
            ren = self.app.edit_categories(rows)
        self._close(ren)

    def _close(self, ren=None):
        modal.close(self.top)
        if self.on_close:
            self.on_close(ren or {})
