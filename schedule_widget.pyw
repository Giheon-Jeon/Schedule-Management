"""주간 일정 위젯 — 실행 파일 (pythonw 로 콘솔 없이 실행)
코드는 widget/ 패키지에 있습니다. 구성은 widget/__init__.py 를 보세요."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _rescue():
    """패키지를 불러오지도 못할 때: data/error.log 에 남기고 보관해 둔 이전 버전으로 실행"""
    import traceback
    import subprocess
    import datetime as dt
    if "--autostart" in sys.argv:          # 설치용 명령줄이면 창을 띄우지 않고 오류만 보여 줌
        traceback.print_exc()
        sys.exit(1)
    i = sys.argv.index("--app-dir") + 1 if "--app-dir" in sys.argv else 0
    app = sys.argv[i] if 0 < i < len(sys.argv) else os.path.dirname(os.path.abspath(__file__))
    try:
        os.makedirs(os.path.join(app, "data"), exist_ok=True)
        with open(os.path.join(app, "data", "error.log"), "a", encoding="utf-8") as f:
            f.write(f"[{dt.datetime.now():%Y-%m-%d %H:%M:%S}] 위젯 코드를 불러오지 못함\n"
                    f"{traceback.format_exc()}\n")
    except OSError:
        pass
    fb = os.path.join(app, "data", "fallback", "schedule_widget.pyw")
    if "--fallback" not in sys.argv and os.path.exists(fb):
        subprocess.Popen([sys.executable, fb, "--app-dir", app, "--fallback", "--restarted"],
                         cwd=app, creationflags=0x00000208, close_fds=True)   # 따로 실행 (DETACHED)


if __name__ == "__main__":
    try:
        from widget.main import main
    except Exception:
        _rescue()
    else:
        sys.exit(main())
