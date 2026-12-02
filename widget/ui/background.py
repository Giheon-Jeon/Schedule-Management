"""뒤에서 하는 일 — 새 버전 반영 · 자동 실행 · 클립보드 메모 알아보기"""
import time
import threading

from .. import config as cfg
from ..notes import clip_key, looks_like_note
from ..storage import log_error
from ..updater import code_signature, script_compiles, tests_pass, git_pull, save_fallback, restart
from ..winapi import (autostart_state, write_autostart, acquire_single_instance,
                      release_single_instance)


class BackgroundMixin:
    """업데이트 · 자동 실행 · 클립보드 메모 알아보기"""

    def _in_background(self, work, done):
        """work() 를 따로 실행하고(화면이 멈추지 않게), 끝나면 done(결과) 를 화면 쪽에서 호출.
        Tk 는 다른 스레드에서 건드리면 안 되므로 결과를 0.15초마다 확인한다."""
        box = []

        def run():
            try:
                box.append(work())
            except Exception as e:
                log_error("백그라운드 작업 오류", e)
                box.append(None)

        def poll():
            if box:
                done(box[0])
            else:
                self.root.after(150, poll)
        threading.Thread(target=run, daemon=True).start()
        self.root.after(150, poll)

    # ---------- 새 버전 반영 ----------
    def check_update(self, manual=False):
        """GitHub 에서 받아오고(pull), 디스크의 코드가 실행 중인 코드와 다르면 검사 후 재시작"""
        if self._updating:
            return
        self._updating = True
        if manual:
            self._toast("확인 중…", ms=60000)

        def work():
            pull = git_pull()
            changed = code_signature() != self._sig
            return pull, changed, (script_compiles() and tests_pass()) if changed else True

        def done(res):
            pull, changed, ok = res or ("error", False, True)
            self._after_update(pull, changed, ok, manual)
        self._in_background(work, done)

    def _after_update(self, pull, changed, ok, manual):
        self._updating = False
        if changed and ok:
            self._toast("새 버전 적용 · 재시작", ms=60000)
            self.root.after(600, self._restart)
            return
        if not manual:
            return
        if changed and not ok:
            self._toast("새 코드 검사 실패 — 재시작 안 함 (error.log)", ms=5000)
        elif pull == "conflict":
            self._toast("충돌로 받기 실패", ms=4000)
        elif pull in ("error", "no_remote", "no_git"):
            self._toast("깃허브 확인 실패", ms=4000)
        else:
            self._toast("이미 최신 버전")

    def _restart(self):
        self._persist()
        release_single_instance()
        if not restart():
            acquire_single_instance(0)
            self._toast("재시작 실패 — 직접 다시 실행", ms=5000)
            return
        self.root.destroy()

    def _mark_good(self):
        """5초간 정상 동작 → 지금 코드를 비상용 이전 버전으로 보관"""
        try:
            save_fallback()
        except Exception as e:
            log_error("비상용 사본 저장 실패", e)

    # ---------- 자동 실행 ----------
    def _check_autostart(self):
        """켤 때 한 번: 자동 실행이 꺼져 있으면 알려 줌 (메뉴에서 직접 끈 경우는 제외)"""
        if cfg.FALLBACK_MODE or self.data["window"].get("autostart") is False or self._snack_job:
            return
        st = autostart_state()
        if st == "off":
            self._snack("Windows 시작 시 자동으로 켜지지 않아요",
                        ("켜기", lambda: self.set_autostart(True)), ms=12000)
        elif st == "other":
            self._snack("자동 실행이 다른 폴더의 위젯을 켜고 있어요",
                        ("이 위젯으로", lambda: self.set_autostart(True)), ms=12000)

    def set_autostart(self, on):
        self.data["window"]["autostart"] = on
        self._persist(None)
        self._toast("자동 실행 설정 중…", ms=30000)

        def done(ok):
            msg = ("자동 실행 켬" if on else "자동 실행 끔") if ok else "자동 실행 설정 실패 (error.log)"
            self._toast(msg, ms=3000)
        self._in_background(lambda: write_autostart(on), done)    # PowerShell 이 1초쯤 걸림

    # ---------- 클립보드 메모 알아보기 ----------
    def clipboard_text(self):
        """클립보드의 글 (비었거나 글이 아니면 '')"""
        try:
            return self.root.clipboard_get()
        except Exception:       # TclError — 비었거나 그림 등 글이 아닌 내용
            return ""

    def _remember_clip(self, text):
        k = clip_key(text)
        self._clip_seen.add(k)
        self.data["window"]["clip"] = k

    def _clip_check(self, e=None):
        """클립보드에 아직 안 가져온 메모가 있으면 알림줄로 '가져오기' 제안 (같은 내용은 한 번만)"""
        now = time.monotonic()
        if now - self._clip_at < 1.5:
            return
        self._clip_at = now
        if (self._dnd or self._resize or self._snack_job        # 되돌리기 알림을 덮지 않음
                or self.root.grab_current() is not None):       # 대화상자가 열려 있음
            return
        text = self.clipboard_text()
        if not text:
            return
        k = clip_key(text)
        if k in self._clip_seen or k == self.data["window"].get("clip"):
            return
        self._clip_seen.add(k)
        if looks_like_note(text):
            self._snack("클립보드에 메모가 있어요", ("가져오기", self.open_import), ms=10000)
