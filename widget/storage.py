"""저장 · 불러오기 · 매일 백업 · 오류 기록 (data/ 폴더)"""
import os
import sys
import json
import shutil
import threading
import traceback
import datetime as dt

from . import config as cfg
from .schema import with_defaults


def log_error(context, exc=None):
    """콘솔이 없어서(pythonw) 보이지 않는 오류를 data/error.log 에 기록"""
    try:
        os.makedirs(cfg.DATA_DIR, exist_ok=True)
        if os.path.exists(cfg.LOG_FILE) and os.path.getsize(cfg.LOG_FILE) > 256 * 1024:
            os.replace(cfg.LOG_FILE, cfg.LOG_FILE + ".old")
        with open(cfg.LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{dt.datetime.now():%Y-%m-%d %H:%M:%S}] {context}\n")
            if exc is not None:
                f.write("".join(traceback.format_exception(type(exc), exc, exc.__traceback__)))
            f.write("\n")
    except Exception:  # noqa: S110 — 기록 자체가 실패하면 더 남길 곳이 없음
        pass


def install_error_hooks():
    sys.excepthook = lambda t, v, tb: log_error("처리되지 않은 오류", v)
    threading.excepthook = lambda a: log_error("백그라운드 작업 오류", a.exc_value)


def _read_json(path):
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    if not isinstance(d, dict):
        raise ValueError("일정 데이터 형식이 아님")
    return d


def _backups():
    try:
        return sorted(os.path.join(cfg.BACKUP_DIR, n) for n in os.listdir(cfg.BACKUP_DIR)
                      if n.startswith("schedule-") and n.endswith(".json"))
    except FileNotFoundError:
        return []


def backup_daily():
    """하루 한 번, 그날 처음 저장하기 전 데이터를 data/backups 에 보관 (최근 BACKUP_KEEP개)"""
    if not os.path.exists(cfg.DATA_FILE):
        return
    target = os.path.join(cfg.BACKUP_DIR, f"schedule-{dt.date.today():%Y-%m-%d}.json")
    if os.path.exists(target):
        return
    try:
        _read_json(cfg.DATA_FILE)            # 깨진 파일은 백업하지 않음
    except Exception:
        return
    os.makedirs(cfg.BACKUP_DIR, exist_ok=True)
    shutil.copy2(cfg.DATA_FILE, target)
    for old in _backups()[:-cfg.BACKUP_KEEP]:
        try:
            os.remove(old)
        except OSError:
            pass


def load_data():
    """반환: (data, 알림 문구 또는 None).
    파일이 깨졌으면 schedule.corrupt-*.json 으로 복사해 두고 가장 최근 백업에서 복구."""
    if not os.path.exists(cfg.DATA_FILE):
        return with_defaults({}), None
    try:
        return with_defaults(_read_json(cfg.DATA_FILE)), None
    except Exception as e:
        log_error("일정 파일을 읽지 못함", e)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    try:
        shutil.copy2(cfg.DATA_FILE, os.path.join(cfg.DATA_DIR, f"schedule.corrupt-{stamp}.json"))
    except OSError as e:
        log_error("손상된 파일 보관 실패", e)
    for b in reversed(_backups()):
        try:
            d = _read_json(b)
        except Exception as e:
            log_error(f"백업도 읽지 못함: {os.path.basename(b)}", e)
            continue
        day = os.path.basename(b)[len("schedule-"):-len(".json")]
        return (with_defaults(d),
                f"일정 파일이 손상되어 {day} 백업으로 복구했습니다. (손상된 파일은 data 폴더에 보관)")
    return (with_defaults({}),
            "일정 파일이 손상되었고 백업이 없습니다. 손상된 파일은 data 폴더에 보관했습니다.")


def save_data(d):
    os.makedirs(cfg.DATA_DIR, exist_ok=True)
    try:
        backup_daily()
    except Exception as e:
        log_error("백업 실패", e)
    tmp = cfg.DATA_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    os.replace(tmp, cfg.DATA_FILE)
