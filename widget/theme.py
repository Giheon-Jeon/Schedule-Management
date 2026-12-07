"""화면 색 — 밝은 화면 · 어두운 화면

화면 코드는 C["이름"] 으로만 색을 쓴다. use() 가 C 의 내용을 통째로 바꾸므로, 바꾼 뒤에는
화면을 다시 만들어야 한다 (ui/layout.py 의 toggle_theme).
카테고리 · 목록의 색은 사용자가 고른 데이터라 테마와 상관없이 그대로 쓴다 (config.py)."""

LIGHT = {
    "frame":    "#cdd5e3",
    "bg":       "#ffffff",
    "sep":      "#edf0f5",
    "title":    "#0f172a",
    "sub":      "#64748b",
    "muted":    "#a3adbb",
    "text":     "#1f2937",
    "accent":   "#6366f1", "accent_dk": "#4f46e5",     # 채우는 색 (버튼 바탕 · 막대)
    "link":     "#6366f1", "link_hi":  "#4f46e5",      # 글자 색 (누르는 글자 · 강조)
    "today_bg": "#f5f6ff",
    "hit_bg":   "#e0e7ff",                             # 찾은 항목을 잠깐 강조
    "up_bg":    "#fbfcfe",
    "chip_bg":  "#eef1f6", "chip_fg":  "#64748b",
    "done":     "#c3cbd8", "check":    "#ffffff",      # 완료 항목 · 체크 표시
    "box":      "#b3bdca",                             # 빈 체크박스 테두리
    "btn":      "#64748b", "btn_hi":   "#0f172a",
    "field_bg": "#ffffff", "field_fg": "#000000", "field_bd": "#dbe1ea",
    "scroll":   "#d3d9e2", "scroll_hi": "#aeb8c6",
    "sat_bg":   "#e4edff", "sat_fg":   "#2563eb",
    "sun_bg":   "#ffe4e6", "sun_fg":   "#dc2626",
    "danger_bg": "#fee2e2", "danger_fg": "#dc2626",
    "warn_bg":  "#ffedd5", "warn_fg":  "#c2410c",
    "imp_bg":   "#fff7e6", "imp_fg":   "#b45309",
    "carry_bg": "#fffbeb", "carry_fg": "#92400e",
    "good":     "#22c55e",
    "snack":    "#1f2937", "snack_fg": "#a5b4fc",
    # 과목 태그 (배경, 글자) — 이름 해시로 항상 같은 순번
    "tags": [("#eef2ff", "#4338ca"), ("#e0f2fe", "#0369a1"), ("#dcfce7", "#15803d"),
             ("#fce7f3", "#be185d"), ("#ede9fe", "#6d28d9"), ("#ccfbf1", "#0f766e"),
             ("#f1f5f9", "#334155")],
}
DARK = {
    "frame":    "#3d4558",
    "bg":       "#1c202b",
    "sep":      "#2c3241",
    "title":    "#f1f4f9",
    "sub":      "#a6b0c0",
    "muted":    "#7d889c",
    "text":     "#dde2ea",
    "accent":   "#6366f1", "accent_dk": "#4f46e5",
    "link":     "#979dff", "link_hi":  "#bcc0ff",
    "today_bg": "#262b41",
    "hit_bg":   "#373d72",
    "up_bg":    "#21252f",
    "chip_bg":  "#2f3647", "chip_fg":  "#a9b3c4",
    "done":     "#667085", "check":    "#1c202b",
    "box":      "#69748a",
    "btn":      "#a6b0c0", "btn_hi":   "#f1f4f9",
    "field_bg": "#252a37", "field_fg": "#eef1f6", "field_bd": "#424b5f",
    "scroll":   "#414a5d", "scroll_hi": "#5d6880",
    "sat_bg":   "#1f3458", "sat_fg":   "#93bbff",
    "sun_bg":   "#4a2331", "sun_fg":   "#ff9fac",
    "danger_bg": "#4d2429", "danger_fg": "#ff9d9d",
    "warn_bg":  "#49311c", "warn_fg":  "#ffb680",
    "imp_bg":   "#43361b", "imp_fg":   "#f6c96f",
    "carry_bg": "#342d1b", "carry_fg": "#f0d18e",
    "good":     "#34c77b",
    "snack":    "#3b4459", "snack_fg": "#c5c9ff",
    "tags": [("#2c3160", "#b3b9ff"), ("#173a52", "#8ad0f7"), ("#1a3f2b", "#8fe0ad"),
             ("#4c2139", "#f7a8cd"), ("#3a2a5e", "#cbb5ff"), ("#143f3c", "#7fe0d3"),
             ("#333b4c", "#c5cedc")],
}
THEMES = {"light": LIGHT, "dark": DARK}

C = dict(LIGHT)         # 지금 쓰는 색


def use(name):
    """색을 name("light" / "dark")으로 바꿈. 모르는 이름이면 밝은 화면. 반환: 실제로 쓴 이름"""
    name = name if isinstance(name, str) and name in THEMES else "light"
    C.update(THEMES[name])
    return name
