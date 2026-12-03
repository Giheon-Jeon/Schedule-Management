"""Windows 연동 — 고해상도(DPI) · 작업 영역 · 중복 실행 방지 · 창 순서 · 전역 단축키 · 자동 실행

외부 프로그램(PowerShell · git)은 절대 경로로 실행한다 — 현재 폴더에 놓인 같은 이름의 파일이
대신 실행되지 않게."""
import os
import sys
import time
import ctypes
import ctypes.wintypes as wt
import threading
import subprocess

from . import config as cfg
from .storage import log_error

IS_WIN = os.name == "nt"

GA_ROOT = 2
SW_SHOWNOACTIVATE, SW_SHOW = 4, 5
HWND_TOPMOST, HWND_NOTOPMOST = -1, -2
SWP_KEEP = 0x0001 | 0x0002 | 0x0010          # NOSIZE | NOMOVE | NOACTIVATE
WM_HOTKEY = 0x0312
SPI_GETWORKAREA = 0x30
CSIDL_STARTUP = 7
ERROR_ALREADY_EXISTS = 183
DESKTOP_CLASSES = ("WorkerW", "Progman")     # 바탕화면 보기(Win+D) 때 맨 앞에 오는 창

# 전역 ctypes.windll 설정을 건드리지 않도록 별도 인스턴스 + 인수 형식 지정
user32 = kernel32 = None
if IS_WIN:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _P, _I, _U, _B = ctypes.c_void_p, ctypes.c_int, ctypes.c_uint, wt.BOOL
    for _dll, _name, _res, _args in (
        (user32, "GetAncestor", _P, [_P, _U]),
        (user32, "GetForegroundWindow", _P, []),
        (user32, "GetClassNameW", _I, [_P, ctypes.c_wchar_p, _I]),
        (user32, "IsWindowVisible", _B, [_P]),
        (user32, "IsIconic", _B, [_P]),
        (user32, "ShowWindow", _B, [_P, _I]),
        (user32, "SetForegroundWindow", _B, [_P]),
        (user32, "SetWindowPos", _B, [_P, _P, _I, _I, _I, _I, _U]),
        (user32, "RegisterHotKey", _B, [_P, _I, _U, _U]),
        (user32, "GetMessageW", _I, [ctypes.POINTER(wt.MSG), _P, _U, _U]),
        (user32, "SystemParametersInfoW", _B, [_U, _U, ctypes.POINTER(wt.RECT), _U]),
        (kernel32, "CreateMutexW", _P, [_P, _B, ctypes.c_wchar_p]),
        (kernel32, "CloseHandle", _B, [_P]),
    ):
        _f = getattr(_dll, _name)
        _f.restype, _f.argtypes = _res, _args


# ---------- 화면 ----------
def enable_dpi_awareness():
    if not IS_WIN:
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)   # system DPI aware
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception as e:
            log_error("고해상도 설정 실패", e)


def work_area(root):
    """작업표시줄을 제외한 화면 영역 (left, top, right, bottom)"""
    if user32:
        r = wt.RECT()
        if user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(r), 0):
            return r.left, r.top, r.right, r.bottom
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight()


# ---------- 창 순서 (Win+D · 단축키) ----------
def root_hwnd(widget_id):
    return user32.GetAncestor(widget_id, GA_ROOT) if user32 else None


def foreground():
    return user32.GetForegroundWindow() if user32 else None


def is_desktop(hwnd):
    """바탕화면(WorkerW/Progman) 창인지"""
    if not (user32 and hwnd):
        return False
    buf = ctypes.create_unicode_buffer(64)
    user32.GetClassNameW(hwnd, buf, 64)
    return buf.value in DESKTOP_CLASSES


def set_topmost(hwnd, on):
    if user32 and hwnd:
        user32.SetWindowPos(hwnd, ctypes.c_void_p(HWND_TOPMOST if on else HWND_NOTOPMOST),
                            0, 0, 0, 0, SWP_KEEP)


def ensure_shown(hwnd):
    """숨겨졌거나 최소화됐으면 (포커스는 뺏지 않고) 다시 보이게"""
    if user32 and hwnd and (not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd)):
        user32.ShowWindow(hwnd, SW_SHOWNOACTIVATE)


def bring_to_front(hwnd):
    if user32 and hwnd:
        user32.ShowWindow(hwnd, SW_SHOW)
        set_topmost(hwnd, True)
        user32.SetForegroundWindow(hwnd)


def listen_hotkey(mods, vk, on_press, on_fail, retries=20):
    """전역 단축키를 별도 스레드에서 기다림. 눌릴 때마다 on_press(), 등록 실패 시 on_fail().
    두 함수는 그 스레드에서 불리므로 Tk 를 직접 건드리지 말고 root.after 로 넘길 것."""
    if not user32:
        return

    def run():
        for _ in range(retries):       # 재시작 직후엔 이전 프로세스가 잠깐 잡고 있을 수 있음
            if user32.RegisterHotKey(None, 1, mods, vk):
                break
            time.sleep(0.5)
        else:
            on_fail()
            return
        msg = wt.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_HOTKEY:
                on_press()
    threading.Thread(target=run, daemon=True, name="hotkey").start()


# ---------- 중복 실행 방지 ----------
_MUTEX = None


def acquire_single_instance(wait_sec=0):
    global _MUTEX
    if not kernel32:
        return True
    deadline = time.time() + wait_sec
    while True:
        h = kernel32.CreateMutexW(None, False, cfg.MUTEX_NAME)
        if h and ctypes.get_last_error() != ERROR_ALREADY_EXISTS:
            _MUTEX = h
            return True
        if h:
            kernel32.CloseHandle(h)
        if time.time() >= deadline:
            return False
        time.sleep(0.25)


def release_single_instance():
    global _MUTEX
    if _MUTEX:
        kernel32.CloseHandle(_MUTEX)
        _MUTEX = None


# ---------- 외부 프로그램 ----------
POWERSHELL = os.path.join(os.environ.get("SYSTEMROOT", r"C:\Windows"),
                          "System32", "WindowsPowerShell", "v1.0", "powershell.exe")


def find_exe(name):
    """PATH 의 절대 경로 폴더에서만 찾음 (현재 폴더는 보지 않음). 없으면 None
    shutil.which 는 Windows 에서 path 를 따로 줘도 현재 폴더를 먼저 보기 때문에 쓰지 않는다."""
    if IS_WIN:
        name += ".exe"
    for d in os.environ.get("PATH", "").split(os.pathsep):
        d = d.strip('"')
        p = os.path.join(d, name)
        if os.path.isabs(d) and os.path.isfile(p) and os.access(p, os.X_OK):
            return p
    return None


def pythonw_exe():
    """콘솔 창 없이 실행하는 pythonw (없으면 지금 python)"""
    cand = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return cand if os.path.exists(cand) else sys.executable


# ---------- 자동 실행 (시작프로그램 바로가기) ----------
AUTOSTART_NAME = "ScheduleWidget.lnk"


def startup_dir():
    """현재 사용자의 '시작프로그램' 폴더"""
    try:
        buf = ctypes.create_unicode_buffer(520)
        if ctypes.windll.shell32.SHGetFolderPathW(None, CSIDL_STARTUP, None, 0, buf) == 0 \
                and buf.value:
            return buf.value
    except Exception as e:
        log_error("시작프로그램 폴더를 찾지 못함", e)
    return os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows",
                        "Start Menu", "Programs", "Startup")


def autostart_lnk():
    return os.path.join(startup_dir(), AUTOSTART_NAME)


def autostart_state():
    """'on' = 이 폴더의 위젯을 자동 실행 / 'other' = 다른 폴더의 위젯을 실행 / 'off' = 없음"""
    try:
        with open(autostart_lnk(), "rb") as f:
            raw = f.read()
    except OSError:
        return "off"
    # 바로가기의 인수에 스크립트 경로가 UTF-16 으로 들어 있음 (영문 대소문자 무시)
    return "on" if cfg.SCRIPT.encode("utf-16-le").lower() in raw.lower() else "other"


# 경로는 명령 글자에 끼워 넣지 않고 환경 변수로 넘김 (경로에 ' 나 ; 가 있어도 안전)
_LNK_PS = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:SW_LNK);"
           "$s.TargetPath=$env:SW_EXE;$s.Arguments=$env:SW_ARGS;"
           "$s.WorkingDirectory=$env:SW_DIR;$s.WindowStyle=7;"
           "$s.Description='Weekly Schedule Widget';$s.Save()")


def write_autostart(on):
    """자동 실행 바로가기 만들기/지우기. 성공하면 True"""
    p = autostart_lnk()
    if not on:
        if os.path.exists(p):
            os.remove(p)
        return True
    os.makedirs(os.path.dirname(p), exist_ok=True)
    env = dict(os.environ, SW_LNK=p, SW_EXE=pythonw_exe(), SW_ARGS=f'"{cfg.SCRIPT}"',
               SW_DIR=cfg.APP_DIR)
    try:
        r = subprocess.run([POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
                            "Bypass", "-Command", _LNK_PS], env=env, capture_output=True,
                           text=True, timeout=30, creationflags=cfg.CREATE_NO_WINDOW)
        err = "" if r.returncode == 0 else r.stderr
    except (OSError, subprocess.SubprocessError) as e:
        err = str(e)
    if err or not os.path.exists(p):
        log_error("자동 실행 바로가기를 만들지 못함\n" + err[-1500:])
        return False
    return True
