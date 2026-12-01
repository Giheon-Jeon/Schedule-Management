"""새 버전 반영 — git pull · 코드 지문 · 컴파일/테스트 검사 · 비상용 이전 버전 · 재실행

앱 코드 = 실행 파일(schedule_widget.pyw) + widget/ 패키지. 이 둘을 한 묶음으로 검사하고 보관한다."""
import os
import sys
import shutil
import hashlib
import subprocess

from . import config as cfg
from .storage import log_error
from .winapi import pythonw_exe

ENTRY = "schedule_widget.pyw"
PACKAGE = "widget"


# ---------- 코드 묶음 ----------
def code_files(root):
    """root 아래 앱 코드 파일의 상대 경로 (정렬) — 맨 위 .py/.pyw + widget/**/*.py"""
    if not os.path.isdir(root):
        return []
    files = [n for n in os.listdir(root) if n.endswith((".pyw", ".py"))]
    for d, dirs, names in os.walk(os.path.join(root, PACKAGE)):
        dirs[:] = [x for x in dirs if x != "__pycache__"]
        files += [os.path.relpath(os.path.join(d, n), root) for n in names if n.endswith(".py")]
    return sorted(f.replace(os.sep, "/") for f in files)


def code_signature(root=None):
    """코드 내용의 지문 — 디스크의 코드가 실행 중인 코드와 다른지 판별용"""
    root = root or cfg.APP_DIR
    h = hashlib.sha1()
    for rel in code_files(root):
        try:
            with open(os.path.join(root, rel), "rb") as f:
                h.update(rel.encode())
                h.update(f.read())
        except OSError:
            pass
    return h.hexdigest()


def script_compiles():
    """새 코드가 모두 문법상 올바른지 (틀리면 error.log 에 기록)"""
    try:
        for rel in code_files(cfg.APP_DIR):
            path = os.path.join(cfg.APP_DIR, rel)
            with open(path, "rb") as f:
                compile(f.read(), path, "exec")
        return True
    except Exception as e:
        log_error("새 코드에 문법 오류가 있어 재시작하지 않음", e)
        return False


def tests_pass():
    """tests/ 폴더가 있으면 새 코드로 테스트를 돌려 통과해야만 재시작 (실패 내용은 error.log)"""
    tdir = os.path.join(cfg.APP_DIR, "tests")
    if not os.path.isdir(tdir):
        return True
    py = os.path.join(os.path.dirname(sys.executable), "python.exe")
    if not os.path.exists(py):
        py = sys.executable
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    try:
        r = subprocess.run([py, "-m", "unittest", "discover", "-s", tdir, "-q"],
                           cwd=cfg.APP_DIR, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=120, env=env,
                           creationflags=cfg.CREATE_NO_WINDOW)
    except Exception as e:
        log_error("테스트를 실행하지 못함 (업데이트는 계속)", e)
        return True
    if r.returncode != 0:
        log_error("새 버전이 테스트를 통과하지 못해 재시작하지 않음\n" + (r.stderr or "")[-4000:])
        return False
    return True


# ---------- git ----------
def run_git(args, timeout=30):
    try:
        return subprocess.run(["git"] + args, cwd=cfg.APP_DIR, capture_output=True,
                              text=True, timeout=timeout, creationflags=cfg.CREATE_NO_WINDOW)
    except Exception:
        return None


def git_pull():
    """GitHub 에서 받아오기. 반환: pulled / none / conflict / error / no_remote / no_git"""
    top = run_git(["rev-parse", "--is-inside-work-tree"])
    if top is None or top.returncode != 0:
        return "no_git"
    up = run_git(["rev-parse", "--abbrev-ref", "@{u}"])
    if up is None or up.returncode != 0:
        return "no_remote"
    f = run_git(["fetch", "--quiet"])
    if f is None or f.returncode != 0:
        return "error"
    behind = run_git(["rev-list", "--count", "HEAD..@{u}"])
    try:
        n = int(behind.stdout.strip())
    except Exception:
        return "error"
    if n == 0:
        return "none"
    p = run_git(["pull", "--ff-only", "--quiet"])
    return "pulled" if (p and p.returncode == 0) else "conflict"


# ---------- 실행 · 비상용 이전 버전 ----------
def spawn(args):
    """pythonw 로 따로 실행 (이 프로세스가 끝나도 계속 돎). 성공하면 True"""
    try:
        subprocess.Popen([pythonw_exe()] + args, cwd=cfg.APP_DIR,
                         creationflags=cfg.DETACHED_PROCESS | cfg.CREATE_NEW_PROCESS_GROUP,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, close_fds=True)
        return True
    except Exception as e:
        log_error("실행 실패: " + os.path.basename(args[0]), e)
        return False


def restart():
    return spawn([cfg.SCRIPT, "--restarted"])


def save_fallback():
    """정상 실행이 확인된 코드 묶음을 data/fallback 에 보관 (새 버전이 시작하다 죽으면 대신 실행)"""
    if cfg.FALLBACK_MODE or code_signature(cfg.FALLBACK_DIR) == code_signature(cfg.APP_DIR):
        return
    tmp = cfg.FALLBACK_DIR + ".tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    for rel in code_files(cfg.APP_DIR):
        dst = os.path.join(tmp, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(os.path.join(cfg.APP_DIR, rel), dst)
    shutil.rmtree(cfg.FALLBACK_DIR, ignore_errors=True)
    os.replace(tmp, cfg.FALLBACK_DIR)


def launch_fallback():
    """보관해 둔 이전 버전을 원래 폴더의 데이터로 실행. 실행했으면 True."""
    fb = os.path.join(cfg.FALLBACK_DIR, ENTRY)
    if cfg.FALLBACK_MODE or not os.path.exists(fb):
        return False
    if code_signature(cfg.FALLBACK_DIR) == code_signature(cfg.APP_DIR):
        return False                    # 지금 코드와 같으면 다시 실행해도 소용없음
    return spawn([fb, "--app-dir", cfg.APP_DIR, "--fallback", "--restarted"])
