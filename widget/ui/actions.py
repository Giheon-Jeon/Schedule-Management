"""항목 동작 — 바꾼 뒤에는 항상 self._commit(이름) 으로 저장 + 다시 그리기 (이름은 되돌리기 목록에 표시)"""
import datetime as dt
import tkinter as tk

from ..config import C, WEEKDAYS_KR, LIST_PALETTE
from ..model import (iso, new_id, new_item, move_item, carry_over, ensure_categories, add_recurring,
                     materialize_recurring, find_rule, update_recurring, skip_occurrence,
                     end_recurring, apply_category_edits)
from ..notes import plan_import, merge_import
from ..winapi import autostart_state
from .dialogs import ItemDialog, TextDialog
from .import_export import ImportDialog, ExportDialog
from .categories import CategoryDialog


class ActionsMixin:
    """항목 동작 · 우클릭 메뉴 · 가져오기/보내기 · 실행 취소"""

    # ---------- 항목 ----------
    def toggle_done(self, it):
        it["done"] = not it.get("done", False)
        self._commit("완료 체크" if it["done"] else "완료 해제")

    def _flip(self, it, key):
        it[key] = not it.get(key, False)
        self._commit("중요 표시" if it[key] else "중요 해제")

    def _flip_due(self, it):
        on = not it.get("due", False)
        it["due"] = on
        it["deadline"] = on and (it.get("deadline", False) if it.get("label") else True)
        self._commit("D-day 표시" if on else "D-day 해제")

    def _move(self, day, it, to):
        move_item(self.data, iso(day), it, to)
        self._commit("옮기기")
        self._undoable(f"{to.month}/{to.day}({WEEKDAYS_KR[to.weekday()]})로 옮김")

    def save_item(self, day, item, text, category, due, weekdays=()):
        """weekdays: 매주 반복할 요일 (비어 있으면 반복 안 함)"""
        weekdays = sorted(set(weekdays))
        if item is None:
            if weekdays:
                r = add_recurring(self.data, text, category, weekdays, day)
                materialize_recurring(self.data, day, self.week_start + dt.timedelta(days=6))
                for lst in self.data["items"].values():     # 그날 항목에 D-day 반영
                    for it in lst:
                        if due and it.get("rid") == r["id"] and it.get("rdate") == iso(day):
                            it.update(due=True, deadline=True)
                self._commit("반복 일정 추가")
                days = "".join(WEEKDAYS_KR[i] for i in weekdays)
                self._undoable(f"매주 {days} 반복 추가")
                return
            self.data["items"].setdefault(iso(day), []).append(
                new_item(text, category, due=due, deadline=due))
            self._commit("추가")
            return
        if due and not item.get("due"):
            item["deadline"] = True
        item.update(text=text, category=category, due=due)
        if not due:
            item["deadline"] = False
        if item.get("rid"):
            if find_rule(self.data, item["rid"]):
                update_recurring(self.data, item["rid"], day, text, category, weekdays)
        elif weekdays:                                       # 보통 일정을 반복으로 바꿈
            r = add_recurring(self.data, text, category, weekdays, day)
            if day.weekday() in weekdays:
                item.update(rid=r["id"], rdate=iso(day))
        self._commit("편집")

    def delete_item(self, day, item):
        key = iso(day)
        if item.get("rid"):
            skip_occurrence(self.data, item)
        self.data["items"][key] = [x for x in self.data["items"].get(key, [])
                                   if x.get("id") != item.get("id")]
        if not self.data["items"][key]:
            self.data["items"].pop(key, None)
        self._commit("삭제")
        self._undoable("삭제함")

    def stop_repeat(self, day, it):
        end_recurring(self.data, it["rid"], day)
        self._commit("반복 끝내기")
        self._undoable("반복 끝냄")

    def carry_to_today(self):
        n = carry_over(self.data, dt.date.today())
        self._persist("못 끝낸 일 옮기기")
        self.render(focus_today=True)
        self._undoable(f"{n}개를 오늘로 옮김")

    def list_item_to_today(self, L, it):
        today = dt.date.today()
        ensure_categories(self.data, [L["name"]], color=L.get("color"))
        self.data["items"].setdefault(iso(today), []).append(
            new_item(it.get("text", ""), L["name"], important=it.get("important", False)))
        self._commit("오늘 할 일로 추가")
        self._undoable("오늘 할 일로 추가함")

    # ---------- 전체 목록 ----------
    def toggle_fold(self, L):
        L["folded"] = not L.get("folded", False)
        self._commit("목록 접기" if L["folded"] else "목록 펼치기")

    def new_list(self):
        def save(name, _imp, _due):
            used = {L.get("color") for L in self.data["lists"]}
            color = next((c for c in LIST_PALETTE if c not in used),
                         LIST_PALETTE[len(self.data["lists"]) % len(LIST_PALETTE)])
            self.data["lists"].append({"id": new_id(), "name": name, "color": color,
                                       "folded": False, "items": []})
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
            self._commit("목록 삭제")
            self._undoable(f"'{L['name']}' 목록 삭제함")
        TextDialog(self, "목록 편집", L["name"], save, on_delete=delete,
                   delete_label="목록 삭제", confirm_delete=True, field_label="목록 이름")

    def add_list_item(self, L):
        def save(text, imp, due):
            L["items"].append({"id": new_id(), "text": text, "important": imp,
                               "done": False, "due_date": due})
            L["folded"] = False
            self._commit("추가")
        TextDialog(self, f"할 일 추가 · {L['name']}", "", save, important=False,
                   show_due=True)

    def edit_list_item(self, L, it):
        def save(text, imp, due):
            it.update(text=text, important=imp, due_date=due)
            self._commit("편집")

        def delete():
            L["items"].remove(it)
            self._commit("삭제")
            self._undoable("삭제함")
        TextDialog(self, f"할 일 편집 · {L['name']}", it.get("text", ""), save,
                   on_delete=delete, important=it.get("important", False),
                   show_due=True, due=it.get("due_date"))

    def _delete_list_item(self, L, it):
        L["items"].remove(it)
        self._commit("삭제")
        self._undoable("삭제함")

    # ---------- 카테고리 · 메모 가져오기/보내기 ----------
    def edit_categories(self, rows):
        """반환: {원래 이름: 새 이름}"""
        moved, ren = apply_category_edits(self.data, rows)
        self._commit("카테고리 편집")
        self._undoable("카테고리 저장" + (f" · 일정 {moved}개 옮김" if moved else ""))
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
        self._history_step(self.history.undo, "되돌림", ("다시 실행", self.redo))

    def redo(self):
        self._history_step(self.history.redo, "다시 실행함", ("되돌리기", self.undo))

    def _history_step(self, fn, verb, action):
        if self._dnd:
            return
        res = fn(self.data)
        if res is None:
            self._toast("되돌릴 내용 없음" if verb == "되돌림" else "다시 실행할 내용 없음")
            return
        label, self.data = res
        self._persist(None)
        self.render(keep_scroll=True)
        self._toast(f"{verb} · {label}", action=action)

    def _on_ctrl_key(self, e):
        if e.widget is self.q_entry and self.q_entry.get():
            return                                          # 입력 중에는 글자 편집 키로 둠
        if e.keycode == 90:                                 # Z (Shift 함께면 다시 실행)
            self.redo() if e.state & 0x1 else self.undo()
            return "break"
        if e.keycode == 89:                                 # Y
            self.redo()
            return "break"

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
    def _popup(self, e, entries):
        m = tk.Menu(self.root, tearoff=0, font=self.f_act, bg=C["bg"], fg=C["text"],
                    activebackground=C["accent"], activeforeground="#ffffff")
        m._vars = []
        for ent in entries:
            if ent is None:
                m.add_separator()
            elif isinstance(ent, dict):                     # 체크 표시 항목
                var = tk.BooleanVar(m, value=ent["check"])
                m._vars.append(var)
                m.add_checkbutton(label=ent["label"], command=ent["cmd"], variable=var)
            else:
                label, cmd = ent[0], ent[1]
                on = ent[2] if len(ent) > 2 else True
                m.add_command(label=label, command=cmd, state="normal" if on else "disabled",
                              accelerator=ent[3] if len(ent) > 3 else "")
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()

    def _item_menu(self, e, day, it):
        today = dt.date.today()
        nxt = day + dt.timedelta(days=1)
        ents = []
        if day != today:
            ents.append(("오늘로 옮기기", lambda: self._move(day, it, today)))
        ents.append(("내일로 미루기" if day == today else
                     f"다음 날 {nxt.month}/{nxt.day}({WEEKDAYS_KR[nxt.weekday()]})로 미루기",
                     lambda: self._move(day, it, nxt)))
        if not it.get("rid"):
            ents.append(("다음 주 같은 요일로",
                         lambda: self._move(day, it, day + dt.timedelta(days=7))))
        ents.append(None)
        ents.append(("중요 해제" if it.get("important") else "중요 표시",
                     lambda: self._flip(it, "important")))
        ents.append(("D-day 해제" if it.get("due") else "D-day 표시", lambda: self._flip_due(it)))
        ents.append(None)
        ents.append(("편집…", lambda: ItemDialog(self, day, it)))
        if it.get("rid"):
            ents.append(("반복 끝내기 (이번이 마지막)", lambda: self.stop_repeat(day, it)))
            ents.append(("이번만 삭제", lambda: self.delete_item(day, it)))
        else:
            ents.append(("삭제", lambda: self.delete_item(day, it)))
        self._popup(e, ents)

    def _list_item_menu(self, e, L, it):
        self._popup(e, [
            ("오늘 할 일로 추가", lambda: self.list_item_to_today(L, it)),
            None,
            ("중요 해제" if it.get("important") else "중요 표시", lambda: self._flip(it, "important")),
            None,
            ("편집…", lambda: self.edit_list_item(L, it)),
            ("삭제", lambda: self._delete_list_item(L, it)),
        ])

    def _bg_menu(self, e):
        """빈 곳 우클릭: 되돌리기 / 다시 실행 / 카테고리 관리"""
        h = self.history
        self._popup(e, [
            ("되돌리기" + (f" · {h.undo_stack[-1][0]}" if h.undo_stack else ""), self.undo,
             bool(h.undo_stack), "Ctrl+Z"),
            ("다시 실행" + (f" · {h.redo_stack[-1][0]}" if h.redo_stack else ""), self.redo,
             bool(h.redo_stack), "Ctrl+Y"),
            None,
            ("카테고리 관리…", lambda: CategoryDialog(self)),
            {"label": "Windows 시작 시 자동 실행", "check": autostart_state() == "on",
             "cmd": lambda: self.set_autostart(autostart_state() != "on")},
        ])
