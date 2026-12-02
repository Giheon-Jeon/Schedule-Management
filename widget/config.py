"""경로 · 화면 상수 · 색 · 배율.
경로는 테스트에서 바꿔 끼울 수 있도록 다른 모듈에서 `cfg.DATA_FILE` 처럼 모듈 이름으로 참조한다."""
import os
import sys
import zlib


def arg_value(name):
    """명령줄에서 'name 값' 의 값 (없으면 None)"""
    if name in sys.argv:
        i = sys.argv.index(name)
        if i + 1 < len(sys.argv):
            return sys.argv[i + 1]
    return None


# ---------- 경로 ----------
# --app-dir: 비상용 이전 버전(data/fallback)이 원래 폴더의 데이터를 쓰도록 할 때 사용
APP_DIR = os.path.abspath(arg_value("--app-dir")
                          or os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(APP_DIR, "schedule_widget.pyw")      # 재시작 시 실행할 원래 스크립트
FALLBACK_MODE = "--fallback" in sys.argv
DATA_DIR = os.path.join(APP_DIR, "data")
DATA_FILE = os.path.join(DATA_DIR, "schedule.json")
BACKUP_DIR = os.path.join(DATA_DIR, "backups")
FALLBACK_DIR = os.path.join(DATA_DIR, "fallback")
LOG_FILE = os.path.join(DATA_DIR, "error.log")
BACKUP_KEEP = 14
MUTEX_NAME = f"Local\\WeeklyScheduleWidget-{zlib.crc32(APP_DIR.lower().encode()):08x}"

if os.name == "nt":
    CREATE_NO_WINDOW = 0x08000000
    DETACHED_PROCESS = 0x00000008
    CREATE_NEW_PROCESS_GROUP = 0x00000200
else:
    CREATE_NO_WINDOW = DETACHED_PROCESS = CREATE_NEW_PROCESS_GROUP = 0

# ---------- 일정 ----------
DEFAULT_CATEGORIES = [
    {"name": "공부", "color": "#6366f1"},
    {"name": "업무", "color": "#22c55e"},
    {"name": "개인", "color": "#f59e0b"},
    {"name": "운동", "color": "#ef4444"},
    {"name": "기타", "color": "#94a3b8"},
]
WEEKDAYS_KR = ["월", "화", "수", "목", "금", "토", "일"]
WEEKDAY_IDX = {d: i for i, d in enumerate(WEEKDAYS_KR)}

# ---------- 색 ----------
IMPORT_PALETTE = ["#6366f1", "#22c55e", "#f59e0b", "#ef4444", "#8b5cf6",
                  "#ec4899", "#14b8a6", "#f97316", "#0ea5e9", "#64748b"]
LIST_PALETTE = ["#6366f1", "#0ea5e9", "#14b8a6", "#f59e0b",
                "#ec4899", "#8b5cf6", "#22c55e", "#f97316"]
# 과목 태그 색 (배경, 글자) — 이름 해시로 항상 같은 색
TAG_COLORS = [("#eef2ff", "#4338ca"), ("#e0f2fe", "#0369a1"), ("#dcfce7", "#15803d"),
              ("#fce7f3", "#be185d"), ("#ede9fe", "#6d28d9"), ("#ccfbf1", "#0f766e"),
              ("#f1f5f9", "#334155")]
C = {
    "frame":    "#cdd5e3",
    "bg":       "#ffffff",
    "sep":      "#edf0f5",
    "title":    "#0f172a",
    "sub":      "#64748b",
    "muted":    "#a3adbb",
    "text":     "#1f2937",
    "accent":   "#6366f1",
    "accent_dk": "#4f46e5",
    "today_bg": "#f5f6ff",
    "up_bg":    "#fbfcfe",
    "chip_bg":  "#eef1f6",
    "chip_fg":  "#64748b",
    "done":     "#c3cbd8",
    "btn":      "#64748b",
    "btn_hi":   "#0f172a",
    "field_bd": "#dbe1ea",
    "sat_bg":   "#e4edff", "sat_fg": "#2563eb",
    "sun_bg":   "#ffe4e6", "sun_fg": "#dc2626",
    "danger_bg": "#fee2e2", "danger_fg": "#dc2626",
    "warn_bg":  "#ffedd5", "warn_fg": "#c2410c",
    "imp_bg":   "#fff7e6", "imp_fg": "#b45309",
    "carry_bg": "#fffbeb", "carry_fg": "#92400e",
    "good":     "#22c55e",
    "snack":    "#1f2937", "snack_fg": "#a5b4fc",
}

# ---------- 화면 크기 (논리 픽셀 — 배율 SCALE 이 곱해짐) ----------
FONT = "Malgun Gothic"
W_WIDTH, W_HEIGHT = 340, 600     # 처음 크기
W_MIN, W_MAX = 290, 600          # 폭 조절 범위
H_MIN = 320
COMPACT_MAX = 380                # 작게 보기 최대 높이
RIM = 3                          # 창 가장자리 크기 조절 영역 두께

HOTKEY_LABEL = "Ctrl+Alt+W"
HOTKEY_MODS = 0x0001 | 0x0002 | 0x4000      # MOD_ALT | MOD_CONTROL | MOD_NOREPEAT
HOTKEY_VK = ord("W")

SCALE = 1.0                      # 위젯을 만들 때 화면 DPI 로 정해짐


def S(v):
    """논리 픽셀 → 실제 픽셀"""
    return int(round(v * SCALE))
