"""Windows 연동 — 고해상도(DPI) · 작업 영역 · 중복 실행 방지 · 창 순서/단축키 · 자동 실행"""
import os
import sys
import time
import ctypes
import ctypes.wintypes
import subprocess

from . import config as cfg
from .storage import log_error

# 창 순서 / 전역 단축키용 user32 — 전역 ctypes.windll 설정을 건드리지 않도록 별도 인스턴스
if os.name == "nt":
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetAncestor.restype = ctypes.c_void_p
    user32.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    user32.GetForegroundWindow.restype = ctypes.c_void_p
    user32.GetClassNameW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
    user32.IsWindowVisible.argtypes = [ctypes.c_void_p]
    user32.IsIconic.argtypes = [ctypes.c_void_p]
    user32.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
    user32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
    user32.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
                                    ctypes.c_int, ctypes.c_int, ctypes.c_uint]
    user32.RegisterHotKey.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_uint, ctypes.c_uint]
    user32.GetMessageW.argtypes = [ctypes.POINTER(ctypes.wintypes.MSG), ctypes.c_void_p,
                                   ctypes.c_uint, ctypes.c_uint]
else:
    user32 = None


# ---------- 화면 ----------
def enable_dpi_awareness():
    if os.name != "nt":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)   # system DPI aware
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def work_area(root):
    """작업표시줄을 제외한 화면 영역 (left, top, right, bottom)"""
    try:
        class RECT(ctypes.Structure):
            _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long),
                        ("r", ctypes.c_long), ("b", ctypes.c_long)]
        r = RECT()
        if ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0):
            return r.l, r.t, r.r, r.b
    except Exception:
        pass
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight()


# ---------- 중복 실행 방지 ----------
_MUTEX = None


def acquire_single_instance(wait_sec=0):
    global _MUTEX
    if os.name != "nt":
        return True
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateMutexW.restype = ctypes.c_void_p
    k.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
    k.CloseHandle.argtypes = [ctypes.c_void_p]
    deadline = time.time() + wait_sec
    while True:
        h = k.CreateMutexW(None, False, cfg.MUTEX_NAME)
        err = ctypes.get_last_error()
        if h and err != 183:          # 183 = ERROR_ALREADY_EXISTS
            _MUTEX = (k, h)
            return True
        if h:
            k.CloseHandle(h)
        if time.time() >= deadline:
            return False
        time.sleep(0.25)


def release_single_instance():
    global _MUTEX
    if _MUTEX:
        k, h = _MUTEX
        k.CloseHandle(h)
        _MUTEX = None


# ---------- 자동 실행 (시작프로그램 바로가기) ----------
AUTOSTART_NAME = "ScheduleWidget.lnk"


def pythonw_exe():
    """콘솔 창 없이 실행하는 pythonw (없으면 지금 python)"""
    exe = sys.executable
    cand = os.path.join(os.path.dirname(exe), "pythonw.exe")
    return cand if os.path.exists(cand) else exe


def startup_dir():
    """현재 사용자의 '시작프로그램' 폴더 (설치 스크립트의 SpecialFolders('Startup') 와 같은 곳)"""
    try:
        buf = ctypes.create_unicode_buffer(520)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 7, None, 0, buf) == 0 and buf.value:
            return buf.value                                  # CSIDL_STARTUP
    except Exception:
        pass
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


def write_autostart(on):
    """자동 실행 바로가기 만들기/지우기. 성공하면 True"""
    p = autostart_lnk()
    if not on:
        if os.path.exists(p):
            os.remove(p)
        return True
    os.makedirs(os.path.dirname(p), exist_ok=True)
    ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:SW_LNK);"
          "$s.TargetPath=$env:SW_EXE;$s.Arguments=$env:SW_ARGS;"
          "$s.WorkingDirectory=$env:SW_DIR;$s.WindowStyle=7;"
          "$s.Description='Weekly Schedule Widget';$s.Save()")
    env = dict(os.environ, SW_LNK=p, SW_EXE=pythonw_exe(), SW_ARGS=f'"{cfg.SCRIPT}"',
               SW_DIR=cfg.APP_DIR)
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
                        "Bypass", "-Command", ps], env=env, capture_output=True, text=True,
                       timeout=30, creationflags=cfg.CREATE_NO_WINDOW)
    if r.returncode != 0 or not os.path.exists(p):
        log_error("자동 실행 바로가기를 만들지 못함\n" + (r.stderr or "")[-1500:])
        return False
    return True
