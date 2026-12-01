"""시작 순서: 고해상도 설정 → 중복 실행 확인 → 위젯 → (시작하다 죽으면) 이전 버전으로"""
import sys
import tkinter as tk

from . import config as cfg
from .storage import log_error, install_error_hooks
from .winapi import enable_dpi_awareness, acquire_single_instance, release_single_instance
from .updater import launch_fallback
from .ui.app import ScheduleWidget


def main():
    enable_dpi_awareness()
    install_error_hooks()
    wait = 8 if "--restarted" in sys.argv else 0
    if not acquire_single_instance(wait):
        return      # 이미 실행 중
    root = None
    try:
        root = tk.Tk()
        root.title("주간 일정")
        ScheduleWidget(root)
    except Exception as e:
        # 시작하다 죽으면: 기록하고, 보관해 둔 이전 버전으로 대신 실행
        log_error("시작 실패" + (" (비상용 이전 버전)" if cfg.FALLBACK_MODE else ""), e)
        try:
            if root is not None:
                root.destroy()
        except Exception:
            pass
        release_single_instance()
        launch_fallback()
        return
    root.mainloop()
