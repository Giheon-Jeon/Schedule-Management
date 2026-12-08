"""일정 글 맨 앞의 시간 알아보기 — '0900~ 부스 운영' · '14:00 면접' · '오후 3시 반 회의' · '10시~12시 시험'

시간은 글에 그대로 둔다 (메모로 보내도 쓴 그대로). 화면은 시간을 떼어 '09:00' 으로 보여 주고,
그날 안에서는 시간 있는 일정이 위에 시간순으로 온다 (model.sort_days).

  14:00 · 9:30           시:분
  14시 · 3시 반 · 3시 20분  시 (오전/오후를 붙여도 됨)
  0900~ · 0900~1100       네 자리는 뒤에 ~ 가 있을 때만 (1500 단어 외우기 는 시간 아님)
  ~ 또는 - 뒤에 끝나는 시간

오전/오후 없이 1~6시라고 쓰면 오후로 본다 (새벽 일정은 드물어서). 네 자리는 쓴 그대로.
'[과목] 14:00 ...' 처럼 과목 태그 뒤에 써도 된다. 글 중간의 시간은 그대로 둔다.
"""
import re

_ONE = (r"(?:(?P<ap{n}>오전|오후)\s*)?"
        r"(?:(?P<h{n}>\d{{1,2}}):(?P<m{n}>\d{{2}})"
        r"|(?P<kh{n}>\d{{1,2}})\s*시(?:\s*(?P<km{n}>\d{{1,2}})\s*분|\s*(?P<half{n}>반))?"
        r"|(?P<dh{n}>[0-2]\d)(?P<dm{n}>[0-5]\d))")
_RE = re.compile(r"^\s*" + _ONE.format(n=1) +
                 r"(?:\s*(?P<sep>[~\-–])\s*(?:" + _ONE.format(n=2) + r")?)?"
                 r"(?:에|부터)?(?=[\s,·]|$)[\s,·]*")
_RE_TAG = re.compile(r"^\[[^\[\]]{1,20}\]\s*")


def _minutes(m, n, after=None):
    """n 번째 시간 → 하루 중 분 (틀린 시간이면 None). after: 시작 시간(끝 시간을 고를 때)"""
    g = m.groupdict()
    ap = g[f"ap{n}"]
    if g[f"dh{n}"] is not None:
        h, mi, guess = int(g[f"dh{n}"]), int(g[f"dm{n}"]), False
    elif g[f"h{n}"] is not None:
        h, mi, guess = int(g[f"h{n}"]), int(g[f"m{n}"]), True
    elif g[f"kh{n}"] is not None:
        h = int(g[f"kh{n}"])
        mi = 30 if g[f"half{n}"] else int(g[f"km{n}"] or 0)
        guess = True
    else:
        return None
    if h > 24 or mi > 59 or (h == 24 and mi):
        return None
    if ap == "오후" and h < 12:
        h += 12
    elif ap == "오전" and h == 12:
        h = 0
    elif ap is None and guess:
        if after is not None:                      # 끝 시간: 시작보다 앞이면 오후로
            if h * 60 + mi <= after and h < 12:
                h += 12
        elif 1 <= h <= 6:
            h += 12
    return h * 60 + mi if h * 60 + mi < 24 * 60 else None


def parse_time(text):
    """글 맨 앞의 시간 → (시작 분, 끝 분 또는 None, 나머지 글) — 시간이 없으면 None"""
    text = text or ""
    m = _RE.match(text)
    if not m:
        return None
    if m.group("dh1") is not None and not m.group("sep"):
        return None                                # 네 자리 숫자만 있으면 시간 아님
    start = _minutes(m, 1)
    if start is None:
        return None
    end = _minutes(m, 2, after=start)
    if end is not None and end <= start:
        end = None
    return start, end, text[m.end():].strip()


def item_time(it):
    """항목의 시간 (과목 태그 뒤에 써도 됨) → parse_time 결과"""
    text = it.get("text") or ""
    m = _RE_TAG.match(text)
    return parse_time(text[m.end():] if m else text)


def fmt(start, end=None):
    """'09:00' · '09:00–11:00'"""
    s = f"{start // 60:02d}:{start % 60:02d}"
    return s + (f"–{end // 60:02d}:{end % 60:02d}" if end is not None else "")
