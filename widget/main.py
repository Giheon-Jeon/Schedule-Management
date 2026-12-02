"""시작 순서: 고해상도 설정 → 중복 실행 확인 → 위젯 → (시작하다 죽으면) 이전 버전으로

명령줄 (설치용 .bat 에서 사용, 콘솔 python 으로 실행):
  python schedule_widget.pyw --autostart on|off    Windows 시작 시 자동 실행 켜기/끄기
"""
import sys
import tkinter as tk

from . import config as cfg
from .storage import log_error, install_error_hooks
from .winapi import (enable_dpi_awareness, acquire_single_instance, release_single_instance,
                     write_autostart)
from .updater import launch_fallback
from .ui.app import ScheduleWidget


def main():
    if "--autostart" in sys.argv:
        return autostart_cli(cfg.arg_value("--autostart"))
    enable_dpi_awareness()
    install_error_hooks()
    if not acquire_single_instance(8 if "--restarted" in sys.argv else 0):
        return 0        # 이미 실행 중
    root = None
    try:
        root = tk.Tk()
        root.title("주간 일정")
        ScheduleWidget(root)
    except Exception as e:
        # 시작하다 죽으면: 기록하고, 보관해 둔 이전 버전으로 대신 실행
        log_error("시작 실패" + (" (비상용 이전 버전)" if cfg.FALLBACK_MODE else ""), e)
        if root is not None:
            try:
                root.destroy()
            except tk.TclError:
                pass
        release_single_instance()
        launch_fallback()
        return 1
    root.mainloop()
    return 0


def autostart_cli(value):
    if value not in ("on", "off"):
        print("usage: python schedule_widget.pyw --autostart on|off")
        return 2
    ok = write_autostart(value == "on")
    print(("Autostart " + value) if ok else "Failed - see data/error.log")
    return 0 if ok else 1
