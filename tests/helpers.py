"""테스트 공통 — 예시 메모 · 빈 데이터 · 임시 폴더 · 바꿔 끼우기

테스트는 실제 data/ · 클립보드 · 시작프로그램 폴더를 절대 건드리지 않는다.
경로는 TempDataCase.use_temp_data() 로 임시 폴더에, 함수는 self.patch() 로 가짜를 끼운다."""
import os
import sys
import stat
import shutil
import tempfile
import unittest
import datetime as dt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from widget import config as cfg, notes  # noqa: E402
from widget.dates import monday_of  # noqa: E402
from widget.schema import with_defaults  # noqa: E402

TODAY = dt.date.today()
WS = monday_of(TODAY)
FAR = WS + dt.timedelta(days=16)


def _md(d):
    return f"{d.month}/{d.day}"


def sample_note():
    """실제 사용하는 메모와 같은 형식의 예시 (날짜는 오늘 기준으로 생성)"""
    fri, sun = WS + dt.timedelta(days=4), WS + dt.timedelta(days=6)
    return f"""====== [ 동아리 ] ======
[스터디, ~{_md(sun)} 일]
⦁    5주차 발표 자료 제출

[축제, {_md(fri)} 금]
⦁    0900~ 부스 운영

[기말, ~{_md(FAR)}]
⦁    [자료구조] 시험

====== [ 학교 일정 ] ======
<월요일>
⦁    -
<화요일>
⦁    -
<수요일>
⦁    운영체제 복습
⦁    ✓ 네트워크 과제

<목요일>
⦁    영어 단어

<일요일>
⦁    -


---- [시험 준비] ----
⦁    [자료구조] 요약 노트
⦁    [운영체제] 기출 풀기 ~{_md(FAR)}
⦁    ✓ [영어] 단어장



---- [방학 계획] ----
⦁    자격증 공부 **
⦁    *여행가기*
⦁    포트폴리오 정리
"""


def fresh():
    return with_defaults({})


def imported(text, ws=WS, data=None):
    data = data if data is not None else fresh()
    notes.merge_import(data, notes.plan_import(text, ws), ws)
    return data


def snapshot(data):
    """비교용: 주간 항목 · 목록을 정렬된 튜플로"""
    week = sorted((k, it["text"], it.get("category"), it.get("label"), bool(it.get("due")),
                   bool(it.get("deadline")), bool(it.get("important")), bool(it.get("done")))
                  for k, lst in data["items"].items() for it in lst)
    lists = [(L["name"], [(it["text"], bool(it.get("important")), bool(it.get("done")),
                           it.get("due_date")) for it in L["items"]]) for L in data["lists"]]
    return week, lists


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def remove_tree(path):
    """폴더 지우기 (git 이 만든 읽기 전용 파일도). 백신 등이 잡고 있어 못 지워도 테스트 실패는 아님"""
    def retry(fn, p, _exc):
        try:
            os.chmod(p, stat.S_IWRITE)
            fn(p)
        except OSError:
            pass
    shutil.rmtree(path, onexc=retry)


class TempDataCase(unittest.TestCase):
    """임시 폴더 · 바꿔 끼우기를 테스트가 끝나면 자동으로 되돌림"""

    def patch(self, obj, name, value):
        old = getattr(obj, name)
        setattr(obj, name, value)
        self.addCleanup(setattr, obj, name, old)

    def make_tmp(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(remove_tree, tmp)
        return tmp

    def use_temp_data(self):
        """data/ 경로를 모두 임시 폴더로. 반환: 임시 폴더"""
        tmp = self.make_tmp()
        for k, v in (("DATA_DIR", tmp), ("DATA_FILE", os.path.join(tmp, "schedule.json")),
                     ("BACKUP_DIR", os.path.join(tmp, "backups")),
                     ("FALLBACK_DIR", os.path.join(tmp, "fallback")),
                     ("LOG_FILE", os.path.join(tmp, "error.log"))):
            self.patch(cfg, k, v)
        return tmp
