<div align="center">

# 📅 주간 일정 위젯

**바탕화면 오른쪽 아래에 조용히 떠 있는 가벼운 주간 일정 위젯**<br>
Sticky Notes에 쓰던 메모를 붙여넣으면 주간 일정 · D-day · 할 일 목록으로 정리됩니다.

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-11-0078D4)
![외부 의존성](https://img.shields.io/badge/%EC%99%B8%EB%B6%80_%EC%9D%98%EC%A1%B4%EC%84%B1-0%EA%B0%9C-22C55E)
![메모리](https://img.shields.io/badge/%EB%A9%94%EB%AA%A8%EB%A6%AC-%EC%95%BD_45MB-6366F1)
[![CI](https://github.com/Giheon-Jeon/Schedule-Management/actions/workflows/ci.yml/badge.svg)](https://github.com/Giheon-Jeon/Schedule-Management/actions/workflows/ci.yml)

**[🚀 설치](#-설치)** · [✨ 기능](#-주요-기능) · [📖 사용법](#-사용법) · [📝 메모 규칙](#-메모-작성-규칙) · [❓ 문제 해결](#-문제-해결) · [🔧 개발](#-개발)

| 주간 | 전체 목록 | 작게 보기 · 어두운 화면 | 메모 가져오기 |
|:-:|:-:|:-:|:-:|
| <img src="docs/screenshot-week.png" width="180" alt="주간 탭"> | <img src="docs/screenshot-lists.png" width="180" alt="전체 탭"> | <img src="docs/screenshot-compact.png" width="180" alt="어두운 화면으로 작게 보기"> | <img src="docs/screenshot-import.png" width="180" alt="메모 가져오기 창"> |

<sub>화면은 모두 예시 데이터입니다</sub>

</div>

---

## 🚀 설치

시작 메뉴에서 **PowerShell** 을 열고 아래 한 줄을 붙여넣으면 끝입니다.

```powershell
irm https://raw.githubusercontent.com/Giheon-Jeon/Schedule-Management/main/install.ps1 | iex
```

- Python · Git이 없으면 설치할지 물어봅니다 (winget)
- `%LOCALAPPDATA%\ScheduleWidget` 에 설치 → 자동 시작 등록 → 바로 실행
- 설치가 끝나면 화면 **오른쪽 아래**에 위젯이 뜨고, 다음부터는 컴퓨터를 켤 때 자동으로 실행됩니다
- 같은 줄을 한 번 더 실행하면 최신 버전으로 업데이트됩니다

<details>
<summary><b>다른 방법 · ZIP 다운로드 / git clone</b></summary>

<br>

**ZIP 다운로드**

1. [ZIP 다운로드](https://github.com/Giheon-Jeon/Schedule-Management/archive/refs/heads/main.zip) → 원하는 곳에 압축 풀기
2. 폴더 안의 **`setup.bat`** 더블클릭

> [!TIP]
> Git이 설치돼 있으면 `setup.bat` 이 폴더를 GitHub에 연결해서 **ZIP으로 받아도 자동 업데이트**됩니다.

**git clone**

```powershell
git clone https://github.com/Giheon-Jeon/Schedule-Management.git
.\Schedule-Management\setup.bat
```

</details>

<sub>필요 환경: Windows 11 · Python 3.13 (Microsoft Store 버전도 가능) · 자동 업데이트를 쓰려면 Git</sub>

---

## ✨ 주요 기능

#### 📋 Sticky Notes와 연동
- 메모를 복사해 두면 위젯이 알아보고 **`가져오기`** 를 제안 → 주간 일정 · 마감 · 목록으로 자동 정리
- 위젯에서 바꾼 내용은 **메모 형식 그대로 복사**해서 다시 붙여넣기

#### 🗓️ 한눈에 보기
- **주간 보기** — 월~일을 한 화면에, 오늘은 강조 · 빈 날은 한 줄로
- **D-day** — 마감에 `D-3` 배지, 위쪽 **다가오는 일정**에 모아 보기
- **진행률** — `3/12 완료` + 진행 막대 (다 끝내면 초록색)
- **작게 보기 · 크기 조절** — `—` 를 누르면 오늘 할 일 + 다가오는 마감 3개만, 가장자리를 끌면 크기 조절
- **어두운 화면** — 빈 곳 우클릭 → `어두운 화면` (고른 화면은 기억됨)
- **전체 목록** — 기말고사 준비 · 방학 계획처럼 날짜 없는 할 일

#### ✏️ 빠르게 정리
- **빠른 추가** — `내일 과제 ~12/5 **` 처럼 한 줄 쓰고 <kbd>Enter</kbd>
- **끌어서 옮기기** — 다른 요일로, 순서 바꾸기 (전체 탭에서는 다른 목록으로)
- **미루기 · 이월** — 우클릭으로 내일 / 다음 주로, 못 끝낸 일은 버튼 한 번에 오늘로
- **목록 → 주간으로** — 날짜 없는 할 일을 우클릭해 날짜를 골라 주간으로 옮기기
- **찾기** — <kbd>Ctrl</kbd>+<kbd>F</kbd> 로 모든 주와 전체 목록에서 찾고, 누르면 그 주로 가서 강조
- **반복 일정** — 헬스 · 수업처럼 매주 하는 일은 요일만 골라 두면 자동으로
- **과목 태그** — `[알고리즘] 복습` → 색 태그 (같은 과목은 항상 같은 색)
- **카테고리 관리** — 이름 · 색 바꾸기, 추가 · 삭제 · 합치기, 안 쓰는 것 한 번에 정리

#### 🛡️ 걱정 없이
- **실행 취소** — 실수로 지우거나 덮어써도 <kbd>Ctrl</kbd>+<kbd>Z</kbd> 또는 알림줄의 `되돌리기` 한 번
- **자동 백업 · 복구** — 매일 백업, 파일이 깨지면 최신 백업에서 자동 복구
- **자동 업데이트** — 새 버전은 검사를 통과해야만 적용, 고장 나면 이전 버전으로
- **단축키** — <kbd>Ctrl</kbd>+<kbd>Alt</kbd>+<kbd>W</kbd> 로 언제든 불러오기, <kbd>Win</kbd>+<kbd>D</kbd> 를 눌러도 남아 있음

---

## 📖 사용법

### 기본 흐름

| 단계 | 하는 일 |
|:-:|---|
| **① 가져오기** | Sticky Notes에서 <kbd>Ctrl</kbd>+<kbd>A</kbd> → <kbd>Ctrl</kbd>+<kbd>C</kbd> → 위젯에 마우스를 올리면 뜨는 **`가져오기`** 클릭<br>(또는 아래 **`메모 · 가져오기`**) → 넣을 주 고르고 미리보기 확인 → **`적용`** |
| **② 관리하기** | 체크하고, 옮기고, 추가하기 — 아래 표 참고 |
| **③ 돌려보내기** | 아래 **`메모 · 보내기`** → Sticky Notes에서 <kbd>Ctrl</kbd>+<kbd>A</kbd> → <kbd>Ctrl</kbd>+<kbd>V</kbd> |

> [!TIP]
> 다시 가져와도 **이미 체크한 항목은 그대로**입니다. 보낸 메모에는 완료한 항목에 `✓` 가 붙어서, 다시 가져와도 완료로 인식됩니다.

### 조작법

| 이렇게 하면 | 이렇게 됨 |
|---|---|
| 체크박스 클릭 | 완료 / 완료 해제 |
| 글자 클릭 | 편집 창 (내용 · 카테고리 · D-day · 매주 반복 · 삭제) |
| 항목 **끌기** | 다른 요일 · 다른 목록으로 옮기기 · 순서 바꾸기 (보라색 선이 놓일 자리) |
| 항목 **우클릭** | 오늘로 · 내일로 · 다음 주로 · 중요 · D-day · 삭제 |
| 반복 항목 **우클릭** | `이번만 삭제` · `반복 끝내기` (이번이 마지막) |
| 전체 목록 항목 **우클릭** | `주간으로 옮기기` ▸ 오늘 ~ 다음 주 일요일 · 다른 날짜 (마감일엔 `· 마감일` 표시) |
| 빈 곳 **우클릭** | 되돌리기 · 찾기 · 카테고리 관리 · 어두운 화면 · Windows 시작 시 자동 실행 |
| 아래 입력줄 + <kbd>Enter</kbd> | 일정 추가 ([빠른 추가 쓰는 법](#-빠른-추가-쓰는-법)) |
| 날짜 오른쪽 `＋` | 그 날짜에 일정 추가 |
| `전체` 탭 → `＋ 새 목록` / 목록의 `＋` | 날짜 없는 할 일 추가 |
| 노란 막대의 `오늘로 옮기기` | 지난 날 못 끝낸 일을 오늘로 |
| <kbd>Ctrl</kbd>+<kbd>Z</kbd> / <kbd>Ctrl</kbd>+<kbd>Y</kbd> | 되돌리기 / 다시 실행 |
| <kbd>Ctrl</kbd>+<kbd>F</kbd> (또는 위의 `찾기`) | 찾기 — 결과를 누르거나 <kbd>Enter</kbd> 로 첫 결과에 가기, <kbd>Esc</kbd> 로 닫기 |
| <kbd>Ctrl</kbd>+<kbd>Alt</kbd>+<kbd>W</kbd> | 위젯 불러오기 → 바로 입력줄에 쓰기 (한 번 더 누르면 다시 뒤로) |

<details>
<summary><b>🖱️ 화면의 버튼 한눈에 보기</b></summary>

<br>

| 위치 | 버튼 | 기능 |
|---|---|---|
| 위 | `주간` `전체` | 주간 일정 / 날짜 없는 목록 전환 |
| 위 | `‹` `›` · `오늘` | 이전 · 다음 주 / 이번 주로 |
| 위 | `찾기` | 모든 주 · 전체 목록에서 찾기 (<kbd>Ctrl</kbd>+<kbd>F</kbd>) |
| 위 | `고정` | 항상 맨 위에 고정 |
| 위 | `—` / `□` | 작게 보기 / 원래 크기로 |
| 위 | `✕` | 종료 |
| 위 | 제목 줄 끌기 | 위치 이동 (기억됨) |
| 가장자리 | 테두리 끌기 | 크기 조절 (기억됨 · 작게 보기에서는 폭만) |
| 본문 | 다가오는 일정 클릭 | 그 주로 이동 (목록 항목이면 전체 탭) |
| 본문 | 목록 이름 클릭 · `편집` | 접기/펼치기 · 이름 변경/삭제 |
| 아래 | `메모 · 가져오기` / `보내기` | Sticky Notes ↔ 위젯 |
| 아래 | `새로고침` | 최신 버전 받아서 다시 불러오기 |

</details>

### ⚡ 빠른 추가 쓰는 법

아래 입력줄에 한 줄 쓰고 <kbd>Enter</kbd>. 어떻게 들어갈지 **바로 아래에 미리** 보여 줍니다.

<img src="docs/screenshot-quickadd.png" width="340" alt="빠른 추가 입력줄과 미리보기">

| 이렇게 쓰면 | 이렇게 들어감 |
|---|---|
| `과제 제출` | 오늘 |
| `내일 과제` · `모레 영화` | 내일 · 모레 |
| `금 동아리 회의` | 이번 주 금요일 (지났으면 다음 주) |
| `다음주 월 발표 준비` | 다음 주 월요일 |
| `12/5 영화` | 12월 5일 |
| `보고서 ~12/5` | 12월 5일 **마감** (D-day) |
| `알고리즘 문제 **` | **중요** 표시 |
| `헬스 #운동` | 카테고리 `운동` (앞글자만 써도 됨, 없으면 새로 만듦) |
| `매주 화목 헬스` | 매주 화 · 목 **반복** |

> 날짜 말(`내일` · `금` · `12/5`)은 **맨 앞**에 쓸 때만 날짜로 봅니다.

---

## 📝 메모 작성 규칙

평소 Sticky Notes에 쓰던 방식 그대로입니다. **`=` 줄은 주간, `-` 줄은 전체 목록** 하나만 기억하세요.

```text
====== [ 학교 일정 ] ======          ← 주간 섹션 (이름이 카테고리가 됨)
<수요일>
⦁    [운영체제] 스케줄링 정리         ← [과목] = 색 태그
⦁    ✓ 네트워크 과제                 ← ✓ = 완료
<목요일>
⦁    알고리즘 문제 2개 **             ← ** = 중요
⦁    헬스 1시간 (매주)                ← (매주) = 매주 이 요일에 반복
⦁    -                               ← 빈 자리는 무시

====== [ 동아리 ] ======
[스터디, ~11/29 일]                  ← ~ 가 붙은 날짜 = 마감 (D-day)
⦁    발표 자료 제출
[축제, 11/27 금]                     ← ~ 없으면 그날의 일정
⦁    0900~ 부스 운영

---- [ 시험 준비 ] ----               ← 날짜 없는 전체 목록
⦁    [자료구조] 요약 노트
⦁    [운영체제] 기출 풀기 ~12/9       ← 목록 항목의 마감일
```

<details>
<summary><b>📐 규칙 전체 표</b></summary>

<br>

| 쓰는 법 | 의미 |
|---|---|
| `====== [ 이름 ] ======` | 주간 섹션 — 이름이 카테고리(색)가 됨 |
| `<월요일>` … `<일요일>` | 그 요일의 할 일 (가져올 때 고른 주에 배치) |
| `[라벨, 11/27 금]` | 그 날짜의 일정 — 라벨이 태그로 표시 |
| `[라벨, ~11/29 일]` | `~` = 마감, D-day 배지 |
| `---- [ 이름 ] ----` | 날짜 없는 전체 목록 |
| `⦁ [과목] 내용` | 과목 색 태그 |
| `⦁ 내용 ~12/15` | (전체 목록) 마감일 |
| `⦁ 내용 **` · `⦁ *내용*` | 중요 표시 |
| `⦁ ✓ 내용` | 완료된 항목 |
| `⦁ 내용 (매주)` | 매주 그 요일에 반복 (`<요일>` 아래에서) |
| `⦁ -` | 빈 자리표시 (무시) |

- 글머리표는 `⦁` `•` `-` `*` `●` `1.` 등 대부분 인식합니다.
- 연도는 오늘과 가까운 해로 자동 판단합니다. 이번 주가 아닌 날짜도 그 날짜에 저장되어 D-day가 계속 줄어듭니다.
- 반복 일정은 메모에 안 적어도 매주 자동으로 들어갑니다. `(매주)` 줄을 지워도 반복은 그대로이니, 그만하려면 위젯에서 우클릭 → `반복 끝내기`.

</details>

---

## ❓ 문제 해결

<details>
<summary><b>위젯이 안 보여요</b></summary>

<br>

1. <kbd>Ctrl</kbd>+<kbd>Alt</kbd>+<kbd>W</kbd> 로 불러오기
2. 그래도 없으면 설치 폴더의 `start_widget.bat` 실행
3. 계속 안 뜨면 `data/error.log` 를 확인하세요

</details>

<details>
<summary><b>일정이 사라졌어요 / 며칠 전 상태로 되돌리고 싶어요</b></summary>

<br>

**방금 사라졌다면** <kbd>Ctrl</kbd>+<kbd>Z</kbd> (또는 빈 곳 우클릭 → `되돌리기`). 위젯을 켠 뒤 한 일은 최근 40개까지 되돌릴 수 있습니다.

며칠 전 상태가 필요하면:

1. 위젯을 `✕` 로 끕니다
2. `data/backups/` 에서 원하는 날짜의 `schedule-YYYY-MM-DD.json` 을 골라
3. `data/schedule.json` 으로 복사(덮어쓰기)한 뒤 위젯을 다시 실행

</details>

<details>
<summary><b><code>새로고침</code> 을 눌렀더니 아래에 메시지가 떠요</b></summary>

<br>

| 메시지 | 뜻 |
|---|---|
| 이미 최신 버전 | 바뀐 코드가 없음 |
| 새 버전 적용 · 재시작 | 정상 — 잠시 후 새 버전으로 다시 뜸 |
| 새 코드 검사 실패 | 새 버전이 테스트를 통과하지 못해 지금 버전 유지 (`error.log` 참고) |
| 깃허브 확인 실패 | 인터넷 또는 Git 문제 — 위젯은 정상 동작 |
| 충돌로 받기 실패 | 설치 폴더의 코드를 직접 고친 경우 — `update.bat` 로 확인 |

</details>

<details>
<summary><b>카테고리 이름 · 색을 바꾸고 싶어요</b></summary>

<br>

일정 편집 창의 카테고리 옆 **`편집`**, 또는 빈 곳 **우클릭 → `카테고리 관리`**.

- 색 칸을 누르면 색을 고를 수 있습니다
- 이름을 바꾸면 그 카테고리의 일정과 메모 섹션 이름도 함께 바뀝니다
- 이미 있는 이름으로 바꾸면 하나로 합쳐지고, 삭제한 카테고리의 일정은 `기타`로 옮겨집니다
- 잘못 바꿨다면 <kbd>Ctrl</kbd>+<kbd>Z</kbd>

</details>

<details>
<summary><b>자동 시작을 끄거나 완전히 지우고 싶어요</b></summary>

<br>

- **자동 시작만 끄기** — 빈 곳 우클릭 → `Windows 시작 시 자동 실행` 체크 해제 (또는 `uninstall_autostart.bat`)
- **완전히 지우기** — 위젯을 끄고 `uninstall_autostart.bat` 실행 → 설치 폴더 삭제
  (한 줄 설치를 썼다면 `%LOCALAPPDATA%\ScheduleWidget`)

</details>

<details>
<summary><b>ZIP으로 받은 <code>setup.bat</code> 을 실행하니 "Windows의 PC 보호" 경고가 떠요</b></summary>

<br>

인터넷에서 받은 배치 파일이라 뜨는 일반적인 경고입니다. **추가 정보 → 실행** 을 누르세요.
경고 없이 설치하려면 [PowerShell 한 줄 설치](#-설치)를 쓰세요.

</details>

> [!NOTE]
> 개인 일정은 전부 설치 폴더의 `data/` 에만 저장되고 **GitHub에는 올라가지 않습니다.**

---

## 🔧 개발

### 기술 스택

| 영역 | 기술 | 이유 |
|---|---|---|
| 언어 · 화면 | **Python 3.13 + Tkinter** (표준 라이브러리만) | 설치할 패키지 없음 · 메모리 약 45MB |
| Windows 연동 | **ctypes + Win32 API** | 고해상도(DPI) · 중복 실행 방지 · 전역 단축키 · 창 순서 |
| 저장 | **JSON** | 사람이 읽을 수 있는 한 파일 · 원자적 저장 + 매일 백업 |
| 업데이트 | **Git** (빨리 감기만) | 새 버전을 임시 폴더에서 검사하고 통과할 때만 반영 |
| 테스트 | **unittest** | 메모 해석 · 왕복 · 백업/복구 · 반복 · 실행 취소 · 화면 · 업데이트 등 |
| CI/CD | **GitHub Actions** | 코드 검사(ruff · 보안 규칙) + Windows 테스트 · 태그 → 릴리스 ZIP |
| 설치 | **PowerShell + winget** | 한 줄 설치, Python · Git이 없으면 설치까지 |

### 동작 방식

```mermaid
flowchart LR
    SN["📝 Sticky Notes"] -- "가져오기 (붙여넣기)" --> W["🗓️ 위젯<br/>Python · Tkinter"]
    W -- "보내기 (클립보드)" --> SN
    W <--> D[("💾 data/schedule.json<br/>매일 백업")]
    GH["☁️ GitHub"] -- "git fetch" --> C{"임시 폴더에서<br/>문법 검사 + 테스트"}
    C -- "통과" --> W
    C -- "실패" --> K["기존 버전 유지<br/>error.log 기록"]
```

### 테스트 · 검사 · 릴리스

```powershell
python -m unittest discover -s tests    # 테스트 (위젯의 '새로고침'도 똑같이 실행)
pip install ruff; ruff check .          # 코드 검사 (형식 · 실수 · 보안 규칙)
```

- **CI** — `main` 에 올리면 GitHub Actions 가 코드 검사(Ubuntu)와 전체 테스트(Windows)를 돌립니다
- **릴리스** — `v` 로 시작하는 태그를 올리면 검사를 다시 통과한 뒤 설치용 ZIP + SHA-256 을 [Releases](https://github.com/Giheon-Jeon/Schedule-Management/releases)에 올립니다

  ```powershell
  git tag v1.0.0
  git push origin v1.0.0
  ```

<details>
<summary><b>📁 폴더 구성</b></summary>

<br>

```text
Schedule-Management/
├─ schedule_widget.pyw     실행 파일 (widget 패키지를 불러와 시작)
├─ widget/                 위젯 코드
│  ├─ config.py            경로 · 화면 상수 · 카테고리 색
│  ├─ theme.py             화면 색 (밝은 화면 · 어두운 화면)
│  ├─ dates.py             날짜 도우미 (주 시작 · 12/5 해석 · 11/29 (일) 표시)
│  ├─ schema.py            데이터 모양 (기본값 · 형식 검사 · 새 항목)
│  ├─ model.py             일정 조작 (추가 · 편집 · 삭제 · 옮기기 · 이월 · 목록 · 카테고리)
│  ├─ recurring.py         반복 일정
│  ├─ history.py           실행 취소 / 다시 실행
│  ├─ storage.py           저장 · 불러오기 · 매일 백업 · 오류 기록
│  ├─ notes.py             Sticky Notes 메모 ↔ 일정
│  ├─ quickadd.py          빠른 추가 한 줄 해석
│  ├─ winapi.py            Windows 연동 (DPI · 창 순서 · 단축키 · 중복 실행 방지 · 자동 실행)
│  ├─ updater.py           새 버전 반영 (git · 코드 검사 · 이전 버전 보관)
│  ├─ main.py              시작 순서 · 명령줄(--autostart on|off)
│  └─ ui/                  화면
│     ├─ app.py            위젯 본체 (기능 묶음을 합침 · 상태 · 저장)
│     ├─ layout.py         화면 뼈대 (머리 · 본문 · 푸터)
│     ├─ views.py          그리기 (주간 · 작게 보기 · 전체 목록)
│     ├─ actions.py        항목 동작 · 우클릭 메뉴 · 실행 취소
│     ├─ dragdrop.py       끌어서 옮기기
│     ├─ window.py         창 위치 · 크기 조절 · Win+D · 단축키
│     ├─ feedback.py       알림줄 · 배너
│     ├─ background.py     업데이트 · 자동 실행 · 클립보드 확인
│     ├─ quickbar.py       빠른 추가 입력줄 · 미리보기
│     ├─ search.py         찾기 (Ctrl+F · 결과로 가서 강조)
│     ├─ kit.py            공통 부품 (글자 · 버튼 · 배지 · 스크롤바)
│     └─ modal.py, dialogs.py, import_export.py, categories.py   대화상자
├─ tests/                  테스트 (모듈별 test_*.py + helpers.py)
├─ scripts/find_python.bat .bat 들이 함께 쓰는 Python 찾기
├─ install.ps1             한 줄 설치
├─ setup.bat               설치: GitHub 연결 + 자동 시작 등록 + 실행
├─ start_widget.bat        지금 바로 실행
├─ update.bat              수동 업데이트
├─ install_autostart.bat   자동 시작 등록
├─ uninstall_autostart.bat 자동 시작 해제
├─ .github/workflows/      CI (검사 · 테스트) · Release (태그 → ZIP)
├─ pyproject.toml          코드 검사(ruff) 설정 — 실행에는 필요 없음
├─ docs/                   README 스크린샷
└─ data/                   내 일정 — Git에 안 올라감
   ├─ schedule.json
   ├─ backups/             매일 백업 (14일)
   ├─ fallback/            마지막으로 정상 동작한 버전
   └─ error.log
```

</details>

<details>
<summary><b>🛡️ 안전장치</b></summary>

<br>

| 상황 | 위젯이 하는 일 |
|---|---|
| 매일 | 그날 처음 저장하기 전 상태를 `data/backups/` 에 보관 (최근 14일) |
| 일정 파일이 깨짐 | `schedule.corrupt-*.json` 으로 남기고 최신 백업에서 자동 복구 + 안내 |
| 일정 파일의 값 모양이 틀림 | 틀린 값만 걸러 내고 정상 시작 |
| 화면에 안 보이는 오류 | 전부 `data/error.log` 에 기록 |
| 새 버전이 테스트 실패 · 테스트를 못 돌림 | 설치 폴더에 반영하지 않고 지금 버전 유지 (다음에 켜도 지금 버전) |
| 새 버전이 시작하다 죽음 | 마지막으로 정상 동작한 버전(`data/fallback/`)이 대신 실행 + 빨간 안내 |
| 같은 위젯을 두 번 실행 | 두 번째는 뜨지 않음 |

</details>

<details>
<summary><b>🔒 보안 원칙</b></summary>

<br>

- 외부 프로그램(PowerShell · git · Python)을 **현재 폴더에서 찾지 않음** — 위젯 폴더에 놓인 같은 이름의 파일이 대신 실행되지 않게 (위젯 · `.bat` 모두 테스트로 확인)
- 경로는 명령 글자에 끼워 넣지 않고 **환경 변수**로 넘김 — 폴더 이름에 `'` · `&` 가 있어도 안전
- `subprocess` 는 `shell` 없이 인자 목록으로만 실행
- 새 버전은 **임시 폴더에서 문법 검사 + 테스트를 통과한 커밋만** 설치 폴더에 반영(빨리 감기만) — 검사를 못 돌리면 반영하지 않음
- git 이 비밀번호를 묻느라 멈추지 않게 함 (`GIT_TERMINAL_PROMPT=0`)
- 일정 파일을 읽을 때 값의 모양을 검사 — 틀린 색 이름 · 형식 때문에 시작하다 죽지 않게
- CI 는 읽기 권한만 쓰고, 액션은 커밋 해시로 고정 · 릴리스 단계만 쓰기 권한

</details>
