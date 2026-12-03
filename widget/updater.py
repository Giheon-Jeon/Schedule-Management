"""새 버전 반영 — git pull · 코드 지문 · 컴파일/테스트 검사 · 비상용 이전 버전 · 재실행

앱 코드 = 실행 파일(schedule_widget.pyw) + widget/ 패키지. 이 둘을 한 묶음으로 검사하고 보관한다.
새 버전은 임시 폴더에 풀어 문법 검사와 tests/ 를 돌려 보고, 통과한 커밋만 설치 폴더에 반영한다.
(먼저 받고 나중에 검사하면, 실패한 코드가 남아 다음에 켤 때 실행됨)"""
import os
import sys
import shutil
import hashlib
import zipfile
import tempfile
import subprocess

from . import config as cfg
from .storage import log_error
from .winapi import pythonw_exe, find_exe

ENTRY = "schedule_widget.pyw"
PACKAGE = "widget"
TEST_TIMEOUT = 180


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
    """코드 내용의 지문 — 디스크의 코드가 실행 중인 코드와 다른지 판별용 (보안 용도 아님)"""
    root = root or cfg.APP_DIR
    h = hashlib.sha1(usedforsecurity=False)
    for rel in code_files(root):
        try:
            with open(os.path.join(root, rel), "rb") as f:
                h.update(rel.encode())
                h.update(f.read())
        except OSError:
            continue
    return h.hexdigest()


def script_compiles(root=None):
    """root 의 코드가 모두 문법상 올바른지 (틀리면 error.log 에 기록)"""
    root = root or cfg.APP_DIR
    try:
        for rel in code_files(root):
            path = os.path.join(root, rel)
            with open(path, "rb") as f:
                compile(f.read(), path, "exec")
        return True
    except Exception as e:
        log_error("새 코드에 문법 오류가 있어 적용하지 않음", e)
        return False


def tests_pass(root=None):
    """root 에 tests/ 가 있으면 돌려서 통과해야만 True (실패 · 실행 못 함은 error.log)"""
    root = root or cfg.APP_DIR
    tdir = os.path.join(root, "tests")
    if not os.path.isdir(tdir):
        return True
    py = os.path.join(os.path.dirname(sys.executable), "python.exe")
    try:
        r = subprocess.run([py if os.path.exists(py) else sys.executable,
                            "-m", "unittest", "discover", "-s", tdir, "-q"],
                           cwd=root, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=TEST_TIMEOUT,
                           env=dict(os.environ, PYTHONIOENCODING="utf-8"),
                           creationflags=cfg.CREATE_NO_WINDOW)
    except (OSError, subprocess.SubprocessError) as e:
        log_error("테스트를 실행하지 못해 적용하지 않음", e)
        return False
    if r.returncode != 0:
        log_error("새 버전이 테스트를 통과하지 못해 적용하지 않음\n" + (r.stderr or "")[-4000:])
        return False
    return True


# ---------- git ----------
def _git(*args, timeout=30):
    """git 실행 → 성공하면 출력 글자, 실패하면 None. 비밀번호를 묻느라 멈추지 않게 함."""
    exe = find_exe("git")
    if not exe:
        return None
    try:
        r = subprocess.run([exe, *args], cwd=cfg.APP_DIR, capture_output=True, text=True,
                           timeout=timeout, creationflags=cfg.CREATE_NO_WINDOW,
                           env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def _check_commit(commit):
    """commit 을 임시 폴더에 풀어 검사. 통과하면 그 코드의 지문, 아니면 None"""
    with tempfile.TemporaryDirectory(prefix="schedule-widget-", ignore_cleanup_errors=True) as tmp:
        pack, root = os.path.join(tmp, "new.zip"), os.path.join(tmp, "new")
        if _git("archive", "--format=zip", "-o", pack, commit) is None:
            log_error("새 버전을 검사용으로 풀지 못해 적용하지 않음")
            return None
        with zipfile.ZipFile(pack) as z:
            z.extractall(root)
        return code_signature(root) if script_compiles(root) and tests_pass(root) else None


def git_pull():
    """GitHub 의 새 버전을 검사한 뒤에만 받아오기 (빨리 감기만). 반환: (결과, 검사를 통과한 코드의 지문)
    결과: pulled / none / rejected(검사 실패 — 폴더는 그대로) / conflict / error / no_remote / no_git"""
    if _git("rev-parse", "--is-inside-work-tree") != "true":
        return "no_git", None
    if _git("rev-parse", "--abbrev-ref", "@{u}") is None:
        return "no_remote", None
    if _git("fetch", "--quiet") is None:
        return "error", None
    new = _git("rev-parse", "@{u}")             # 검사한 바로 그 커밋만 반영하도록 고정
    behind = _git("rev-list", "--count", f"HEAD..{new}") if new else None
    if not (behind or "").isdigit():
        return "error", None
    if behind == "0":
        return "none", None
    if _git("merge-base", "--is-ancestor", "HEAD", new) is None:
        return "conflict", None                 # 여기서 따로 커밋한 것이 있음
    sig = _check_commit(new)
    if sig is None:
        return "rejected", None
    if _git("merge", "--ff-only", "--quiet", new) is None:
        return "conflict", None                 # 받을 파일을 여기서 고친 상태
    return "pulled", sig


def update(running_sig):
    """새 버전 확인. 반환: (git 결과, 디스크의 코드가 실행 중인 것과 다른지, 그 코드를 실행해도 되는지)"""
    pull, checked_sig = git_pull()
    sig = code_signature()
    if sig == running_sig:
        return pull, False, True
    # 방금 검사한 코드 그대로면 끝. 폴더에서 직접 고친 코드가 섞여 있으면 그 상태로 검사
    return pull, True, sig == checked_sig or (script_compiles() and tests_pass())


# ---------- 실행 · 비상용 이전 버전 ----------
def spawn(args):
    """pythonw 로 따로 실행 (이 프로세스가 끝나도 계속 돎). 성공하면 True"""
    try:
        subprocess.Popen([pythonw_exe(), *args], cwd=cfg.APP_DIR,
                         creationflags=cfg.DETACHED_PROCESS | cfg.CREATE_NEW_PROCESS_GROUP,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, close_fds=True)
        return True
    except OSError as e:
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
