"""항목 동작 — 데이터는 model.py 로 바꾸고, self._commit(이름) 으로 저장 + 다시 그리기
(이름은 되돌리기 목록에 표시)"""
import datetime as dt
import tkinter as tk

from ..dates import iso, md, weekdays_text, monday_of, from_iso, parse_md
from ..model import (add_entry, edit_entry, remove_item, move_item, carry_over,
                     new_list as create_list, new_list_item, list_item_to_day, send_list_item,
                     apply_category_edits)
from ..recurring import end_recurring
from ..notes import plan_import, merge_import
from ..winapi import autostart_state
from ..theme import C
from .dialogs import ItemDialog, TextDialog
from .import_export import ImportDialog, ExportDialog
from .categories import CategoryDialog


class ActionsMixin:
    """항목 동작 · 우클릭 메뉴 · 가져오기/보내기 · 실행 취소"""

    # ---------- 주간 항목 ----------
    def toggle_done(self, it):
        it["done"] = not it.get("done", False)
        self._commit("완료 체크" if it["done"] else "완료 해제")

    def toggle_important(self, it):
        it["important"] = not it.get("important", False)
        self._commit("중요 표시" if it["important"] else "중요 해제")

    def toggle_due(self, it):
        on = not it.get("due", False)
        it["due"] = on
        it["deadline"] = on and (it.get("deadline", False) if it.get("label") else True)
        self._commit("D-day 표시" if on else "D-day 해제")

    def move_to(self, day, it, to):
        move_item(self.data, iso(day), it, to)
        self._commit("옮기기", f"{md(to)}로 옮김")

    def add_item(self, day, text, category, important=False, due=False, weekdays=(),
                 label="추가"):
        """새 일정 (weekdays 가 있으면 매주 반복). 보고 있는 주의 끝까지 반복 항목을 채움"""
        rule = add_entry(self.data, day, text, category, important, due, sorted(set(weekdays)),
                         until=self.week_start + dt.timedelta(days=6))
        if rule:
            self._commit("반복 일정 추가", f"매주 {weekdays_text(rule['weekdays'])} 반복 추가")
        else:
            self._commit(label)

    def save_item(self, day, item, text, category, due, weekdays=()):
        """일정 편집 창의 저장 (item 이 None 이면 추가)"""
        if item is None:
            self.add_item(day, text, category, due=due, weekdays=weekdays)
        else:
            edit_entry(self.data, day, item, text, category, due, sorted(set(weekdays)))
            self._commit("편집")

    def delete_item(self, day, item):
        remove_item(self.data, day, item)
        self._commit("삭제", "삭제함")

    def stop_repeat(self, day, it):
        end_recurring(self.data, it["rid"], day)
        self._commit("반복 끝내기", "반복 끝냄")

    def carry_to_today(self):
        n = carry_over(self.data, dt.date.today())
        self._persist("못 끝낸 일 옮기기")
        self.render(focus_today=True)
        self._undoable(f"{n}개를 오늘로 옮김")

    # ---------- 전체 목록 ----------
    def toggle_fold(self, L):
        L["folded"] = not L.get("folded", False)
        self._commit("목록 접기" if L["folded"] else "목록 펼치기")

    def new_list(self):
        def save(name, _imp, _due):
            create_list(self.data, name)
            if self.tab != "all":
                self.set_tab("all")
            self._commit("새 목록")
        TextDialog(self, "새 목록", "", save, field_label="목록 이름")

    def edit_list(self, L):
        def save(name, _imp, _due):
            L["name"] = name
            self._commit("목록 이름 변경")

        def delete():
            self.data["lists"].remove(L)
            self._commit("목록 삭제", f"'{L['name']}' 목록 삭제함")
        TextDialog(self, "목록 편집", L["name"], save, on_delete=delete,
                   delete_label="목록 삭제", confirm_delete=True, field_label="목록 이름")

    def add_list_item(self, L):
        def save(text, imp, due):
            L["items"].append(new_list_item(text, imp, due))
            L["folded"] = False
            self._commit("추가")
        TextDialog(self, f"할 일 추가 · {L['name']}", "", save, important=False, show_due=True)

    def edit_list_item(self, L, it):
        def save(text, imp, due):
            it.update(text=text, important=imp, due_date=due)
            self._commit("편집")
        TextDialog(self, f"할 일 편집 · {L['name']}", it.get("text", ""), save,
                   on_delete=lambda: self.delete_list_item(L, it),
                   important=it.get("important", False), show_due=True, due=it.get("due_date"))

    def delete_list_item(self, L, it):
        L["items"].remove(it)
        self._commit("삭제", "삭제함")

    def list_item_to_today(self, L, it):
        list_item_to_day(self.data, L, it, dt.date.today())
        self._commit("오늘 할 일로 추가", "오늘 할 일로 추가함")

    def send_list_item(self, L, it, day):
        """목록 항목을 그날 일정으로 옮김 (목록에서는 빠짐)"""
        dropped = send_list_item(self.data, L, it, day)
        self._commit("주간으로 옮기기", f"{md(day)}로 옮김" + (f" · 마감 {dropped.month}/{dropped.day} 빠짐"
                                                       if dropped else ""))

    def send_list_item_ask(self, L, it):
        def save(text, _imp, _due):
            day = parse_md(text)
            if day is None:
                self._toast("날짜를 알아보지 못했어요 (예: 12/15)", ms=4000)
                return
            self.send_list_item(L, it, day)
        due = from_iso(it.get("due_date"))
        TextDialog(self, f"주간으로 옮기기 · {it.get('text', '')}", f"{due.month}/{due.day}" if due else "",
                   save, field_label="날짜 (예: 12/15)")

    # ---------- 카테고리 · 메모 가져오기/보내기 ----------
    def edit_categories(self, rows):
        """반환: {원래 이름: 새 이름}"""
        moved, ren = apply_category_edits(self.data, rows)
        self._commit("카테고리 편집", "카테고리 저장" + (f" · 일정 {moved}개 옮김" if moved else ""))
        return ren

    def open_import(self):
        ImportDialog(self)

    def open_export(self):
        ExportDialog(self)

    def apply_import(self, text, week_start=None):
        ws = week_start or self.week_start
        plan = plan_import(text, ws)
        if not plan["inweek"] and not plan["other"] and not plan["lists"]:
            self._toast("인식된 항목 없음")
            return False
        n_week, n_lists = merge_import(self.data, plan, ws)
        self._remember_clip(text)
        self._persist("메모 가져오기")
        self.week_start = ws
        self.data["window"]["tab"] = "week"
        self.set_tab("week", save=False)
        self._persist(None)
        parts = ([f"주간 {n_week}"] if n_week else []) + ([f"목록 {n_lists}"] if n_lists else [])
        self._undoable("·".join(parts) + " 가져옴")
        return True

    def copy_to_clipboard(self, text):
        self._remember_clip(text)                   # 내가 복사한 메모는 가져오라고 하지 않음
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update()

    # ---------- 실행 취소 · 키 ----------
    def undo(self):
        self._history_step(self.history.undo, "되돌림", "되돌릴 내용 없음", ("다시 실행", self.redo))

    def redo(self):
        self._history_step(self.history.redo, "다시 실행함", "다시 실행할 내용 없음",
                           ("되돌리기", self.undo))

    def _history_step(self, fn, verb, empty, action):
        if self._dnd:
            return
        res = fn(self.data)
        if res is None:
            self._toast(empty)
            return
        label, self.data = res
        self._persist(None)
        self.render(keep_scroll=True)
        self._toast(f"{verb} · {label}", action=action)

    def _on_ctrl_key(self, e):
        if e.keycode == 70:                                 # F: 찾기
            self.open_search()
            return "break"
        if e.widget in (self.q_entry, self.s_entry) and e.widget.get():
            return None                                     # 입력 중에는 글자 편집 키로 둠
        if e.keycode == 90:                                 # Z (Shift 함께면 다시 실행)
            self.redo() if e.state & 0x1 else self.undo()
            return "break"
        if e.keycode == 89:                                 # Y
            self.redo()
            return "break"
        return None

    def _take_focus(self, e):
        """클릭하면 키보드 입력(Ctrl+Z)을 받을 수 있게 — 입력줄 밖을 누르면 입력줄에서 나감"""
        if e.widget is not self.q_entry and self.root.focus_get() is self.q_entry:
            self.root.focus_set()
        elif self.root.focus_get() is None:
            try:
                self.root.focus_force()
            except tk.TclError:
                pass

    # ---------- 우클릭 메뉴 ----------
    def _menu(self, entries, parent=None):
        """entries: (글자, 함수[, 켜짐[, 단축키]]) · (글자, [하위 entries]) · {"label", "check", "cmd"}
        · None(구분선). 반환: 띄우기 전의 메뉴"""
        m = tk.Menu(parent or self.root, tearoff=0, font=self.f_act, bg=C["bg"], fg=C["text"],
                    activebackground=C["accent"], activeforeground="#ffffff", selectcolor=C["text"])
        m._vars = []
        for ent in entries:
            if ent is None:
                m.add_separator()
            elif isinstance(ent, dict):                     # 체크 표시 항목
                var = tk.BooleanVar(m, value=ent["check"])
                m._vars.append(var)
                m.add_checkbutton(label=ent["label"], command=ent["cmd"], variable=var)
            elif isinstance(ent[1], list):                  # 하위 메뉴
                m.add_cascade(label=ent[0], menu=self._menu(ent[1], m))
            else:
                label, cmd, on, key = (*ent, True, "")[:4]
                # state="disabled" 는 Windows 가 흰 그림자를 덧그려 번져 보임 → 흐린 글자로 대신함
                off = {} if on else {"foreground": C["muted"], "activeforeground": C["muted"],
                                     "activebackground": C["bg"]}
                m.add_command(label=label, command=cmd if on else "", accelerator=key, **off)
        return m

    def _popup(self, e, entries):
        m = self._menu(entries)
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()

    def _item_menu(self, e, day, it):
        today = dt.date.today()
        nxt = day + dt.timedelta(days=1)
        ents = []
        if day != today:
            ents.append(("오늘로 옮기기", lambda: self.move_to(day, it, today)))
        ents.append(("내일로 미루기" if day == today else f"다음 날 {md(nxt)}로 미루기",
                     lambda: self.move_to(day, it, nxt)))
        if not it.get("rid"):
            ents.append(("다음 주 같은 요일로",
                         lambda: self.move_to(day, it, day + dt.timedelta(days=7))))
        ents += [None,
                 ("중요 해제" if it.get("important") else "중요 표시",
                  lambda: self.toggle_important(it)),
                 ("D-day 해제" if it.get("due") else "D-day 표시", lambda: self.toggle_due(it)),
                 None,
                 ("편집…", lambda: ItemDialog(self, day, it))]
        if it.get("rid"):
            ents.append(("반복 끝내기 (이번이 마지막)", lambda: self.stop_repeat(day, it)))
            ents.append(("이번만 삭제", lambda: self.delete_item(day, it)))
        else:
            ents.append(("삭제", lambda: self.delete_item(day, it)))
        self._popup(e, ents)

    def _send_choices(self, L, it):
        """'주간으로 옮기기' 하위 메뉴 — 오늘 · 내일 · 이번 주 남은 날 / 다음 주 / 다른 날짜"""
        today = dt.date.today()
        due = from_iso(it.get("due_date"))
        names = {today: "오늘", today + dt.timedelta(days=1): "내일"}

        def entry(d):
            tag = "  · 마감일" if d == due else ""
            return (f"{names[d]}  {md(d)}{tag}" if d in names else md(d) + tag,
                    lambda: self.send_list_item(L, it, d))
        next_mon = monday_of(today) + dt.timedelta(days=7)
        days = [today + dt.timedelta(days=i) for i in range((next_mon - today).days + 7)]   # ~ 다음 주 일요일
        ents = []
        for d in days:
            if d == next_mon:
                ents.append(None)                   # 이번 주 | 다음 주
            ents.append(entry(d))
        if due and due not in days:
            ents += [None, entry(due)]
        return ents + [None, ("다른 날짜…", lambda: self.send_list_item_ask(L, it))]

    def _list_item_entries(self, L, it):
        return [
            ("주간으로 옮기기", self._send_choices(L, it)),
            ("오늘 할 일로 추가 (목록에도 남김)", lambda: self.list_item_to_today(L, it)),
            None,
            ("중요 해제" if it.get("important") else "중요 표시",
             lambda: self.toggle_important(it)),
            None,
            ("편집…", lambda: self.edit_list_item(L, it)),
            ("삭제", lambda: self.delete_list_item(L, it)),
        ]

    def _list_item_menu(self, e, L, it):
        self._popup(e, self._list_item_entries(L, it))

    def _bg_menu(self, e):
        """빈 곳 우클릭: 되돌리기 / 다시 실행 / 찾기 / 카테고리 관리 / 어두운 화면 / 자동 실행"""
        u, r = self.history.peek()
        self._popup(e, [
            ("되돌리기" + (f" · {u}" if u else ""), self.undo, bool(u), "Ctrl+Z"),
            ("다시 실행" + (f" · {r}" if r else ""), self.redo, bool(r), "Ctrl+Y"),
            None,
            ("찾기…", self.open_search, True, "Ctrl+F"),
            ("카테고리 관리…", lambda: CategoryDialog(self)),
            {"label": "어두운 화면", "check": self.theme == "dark", "cmd": self.toggle_theme},
            {"label": "Windows 시작 시 자동 실행", "check": autostart_state() == "on",
             "cmd": lambda: self.set_autostart(autostart_state() != "on")},
        ])
