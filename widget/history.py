"""실행 취소 / 다시 실행 — 바뀔 때마다 내용(창 설정 제외)의 JSON 스냅샷을 쌓는다"""
import json

from .schema import with_defaults


def _content(data):
    return json.dumps({k: v for k, v in data.items() if k != "window"},
                      ensure_ascii=False, sort_keys=True)


class History:
    def __init__(self, data, limit=40):
        self.limit = limit
        self.undo_stack, self.redo_stack = [], []
        self._cur = _content(data)

    def record(self, data, label):
        """바뀐 게 있으면 바뀌기 전 상태를 기억. label 이 None 이면 자동 변경(기록 안 함). 반환: 기록 여부"""
        s = _content(data)
        if s == self._cur:
            return False
        if label is not None:
            self.undo_stack.append((label, self._cur))
            del self.undo_stack[:-self.limit]
            self.redo_stack.clear()
        self._cur = s
        return label is not None

    def _swap(self, data, src, dst):
        if not src:
            return None
        label, s = src.pop()
        dst.append((label, self._cur))
        self._cur = s
        new = json.loads(s)
        new["window"] = data.get("window", {})
        return label, with_defaults(new)

    def undo(self, data):
        """반환: (이름, 되돌린 데이터) 또는 None"""
        return self._swap(data, self.undo_stack, self.redo_stack)

    def redo(self, data):
        return self._swap(data, self.redo_stack, self.undo_stack)

    def peek(self):
        """(되돌릴 이름, 다시 실행할 이름) — 없으면 None"""
        return ((self.undo_stack or [(None,)])[-1][0], (self.redo_stack or [(None,)])[-1][0])
