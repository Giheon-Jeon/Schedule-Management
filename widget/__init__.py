"""주간 일정 위젯 — 패키지 구성 (아래로 갈수록 위의 것을 씀)

  config.py      경로 · 화면 상수 · 카테고리 색 · 배율
  theme.py       화면 색 (밝은 화면 · 어두운 화면)
  dates.py       날짜 도우미 (주 시작 · 'YYYY-MM-DD' · '11/29 (일)' · 12/5 해석)
  clock.py       글 맨 앞의 시간 (14:00 · 오후 3시 반 · 0900~1100)
  schema.py      데이터 모양 (기본값 · 형식 검사 · 새 항목)
  storage.py     저장 · 불러오기 · 매일 백업 · 오류 기록
  recurring.py   반복 일정 (매주 같은 요일)
  model.py       일정 조작 (추가 · 편집 · 삭제 · 옮기기 · 이월 · 시간순 · 찾기 · 목록 · 카테고리)
  history.py     실행 취소 / 다시 실행
  notes.py       Sticky Notes 메모 ↔ 일정 (해석 · 가져오기 · 내보내기)
  quickadd.py    빠른 추가 한 줄 해석 (내일 · 금 · ~12/5 · ** · #카테고리 · 매주)
  winapi.py      Windows 연동 (고해상도 · 창 순서 · 단축키 · 중복 실행 방지 · 자동 실행)
  updater.py     새 버전 반영 (git · 코드 검사 · 비상용 이전 버전)
  main.py        시작 순서 · 명령줄 (--autostart on|off)
  ui/            화면 (위젯 본체 · 대화상자)
"""
