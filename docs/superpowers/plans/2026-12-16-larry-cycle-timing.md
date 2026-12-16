# 래리 사이클 선 타이밍 검증 1단계 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans 또는 subagent-driven-development. 체크박스(`- [ ]`)로 진행을 기록한다.

**Goal:** 래리가 공개한 사이클 선 7장의 저점 매수·고점 매도가, 날짜를 옮긴 같은 선보다 나은지 판정한다.

**Architecture:** 판정 규칙(`rules.py`)을 먼저 테스트와 함께 만들고 독립 검토 뒤 동결한다. 그다음 선 7개를 불러오고(`lines.py`), 가격을 받아(`prices.py`), 실행한다(`run.py`).

**Tech Stack:** Python 3, NumPy, pandas, Pillow, pytest, 야후 chart API

**Spec:** `docs/superpowers/specs/2026-12-16-larry-cycle-timing-design.md`

**순서 규칙:** Task 1~2 커밋 전에는 선과 가격을 합쳐 계산하지 않는다. Task 2 이후 `rules.py`는 고치지 않는다. 버그가 나오면 멈추고 사용자에게 보고한다.

---

## 파일

| 파일 | 책임 |
|---|---|
| `method/larry_timing/rules.py` | 꼭짓점, 매매, 위약 이동, 적중률, 순위 p (동결) |
| `method/larry_timing/lines.py` | 7개 선 → 달력일 index의 pd.Series |
| `method/larry_timing/prices.py` | 야후 일봉 Open/Close 수집과 캐시(`.research/larry_timing/prices/`) |
| `method/larry_timing/run.py` | 실행, `results.json` |
| `method/larry_timing/tests/` | 단위 테스트 |
| `method/larry_timing/report.md` | 보고서 |

## 선 자료 출처 (Task 3)

| 기호 | 출처 | 날짜 |
|---|---|---|
| L20 | `method/larry_unseen/reference_2020.py`의 `red_columns`·`x_of_dates` | 거래일 보정 |
| L23 | `trace-data.js` year 2023 `values` | `axis-data.js` year 2023 `dates` |
| L24D | `.research/larry_unseen/extra/Dow-against-forecast-640pxWidth.png` 청록 선 | 새 측정: 월 격자선 → 거래일 보정 |
| L24S | `.research/larry_unseen/extra/Chart-2-Results-640pxWidth.png` 주황 선 | 새 측정: 월 격자선 → 거래일 보정 |
| L26 | `trace-data.js` year 2026 `values` | `axis-data.js` year 2026 `dates` |
| N26 | `annual-data.js` `lines[1].trace` (엔비디아 적색 중기선, `annual.py` 91행 순서 `[dj, mid, long]`) | `annual-data.js` `dates` (2026 금요일 52개) |
| K26 | `.research/kospi_cycle/target.csv` `date,value` | 주 월요일 |

---

### Task 1: rules.py (TDD)

정의 (스펙 3절):
- `pivots(line: pd.Series) -> list[(Timestamp, "L"|"H")]`: 0~100 정규화, 지그재그 문턱 15, 같은 종류가 20거래일 미만으로 이어지면 더 극단적인 것만. 선 index는 달력일이고 "거래일 간격"은 선 index를 평일(월~금) 개수로 센다.
- `trades(pv, open_, close, cost=0.001) -> list[dict]`: 첫 L부터 시작. L 다음 거래일 시가 매수, 다음 H 다음 거래일 시가 매도. 매도일이 가격 끝을 넘으면 마지막 종가로 청산. 수익은 `log(sell*(1-c)/(buy*(1+c)))`.
- `score(trs) -> float`: 로그 수익 합.
- `shifted(line, k) -> pd.Series`: 달력일 선을 처음~끝 직선 추세 제거 → 7k일 원형 이동 → 추세 재가산.
- `rank_p(s, placebo) = (1 + #(placebo >= s)) / (len+1)`
- `swing_lows(close, pct=0.05)`: 주간(금요일) 종가 지그재그 저점 주 → 그 주 일봉 최저 종가 날짜
- `hit_rate(pv, lows, sessions, tol=10)`: 선 저점 중 ±10거래일 안에 실제 저점이 있는 비율

테스트:
- 사인파 선에서 꼭짓점이 주기마다 하나씩 나온다. 문턱 미만의 잔물결은 무시한다.
- 20거래일 안의 두 저점은 더 낮은 하나만 남는다.
- 매매: 알려진 시가·종가로 수익을 정확히 계산한다. H로 시작하면 건너뛴다. 마지막 L 뒤 H가 없으면 마지막 종가로 청산한다.
- 매매일 결정에는 선 꼭짓점 날짜와 가격 달력만 쓴다(가격 값을 바꿔도 매매일이 같다).
- shifted: 추세선 + 사인에서 이동 후 점프가 없다. k=0이면 원래 선과 같다.
- rank_p: 경계값.
- hit_rate: 정확히 10거래일 떨어진 저점은 적중이고 11거래일은 아니다.

### Task 2: 동결 전 독립 검토 → 동결 커밋

비식별 설명(사람·시장 이름 없이)과 `rules.py`·테스트를 Claude Code 에이전트에 넘긴다. 미래 정보 누설, 위약 공정성, 판정력, 버그를 묻는다. 버그는 고치고, 설계 변경은 사용자에게 묻는다. `review-before.md` 저장 뒤 커밋하고 해시를 스펙 끝에 기록한다.

### Task 3: lines.py와 새 측정 2장

- 위 표대로 불러온다. 새 측정 2장은 `reference_2020.py`의 방식(색 마스크 → 열 중앙값 → 월 격자 → 거래일 순번 직선 보정)을 쓴다. 겹쳐 그린 확인 그림을 `.research/larry_timing/overlay-*.png`로 저장한다.
- 각 선을 달력일 index로 선형 보간한다. 테스트: 각 선의 시작·끝 날짜, 결측 없음.

### Task 4: prices.py

- 야후 `https://query1.finance.yahoo.com/v8/finance/chart/{sym}?period1=..&period2=..&interval=1d`에서 받는다. 일반 User-Agent를 쓰고, 개인정보는 넣지 않는다. 날짜는 거래소 현지 날짜로 둔다.
- ^DJI, ^GSPC, NVDA, ^KS11. 2019-01-01 ~ 2026-12-11. 시가나 종가가 0이거나 없는 날은 제외한다.

### Task 5: run.py → results.json

- 선마다 꼭짓점 → 매매 → 성과. 위약 51개. S와 위약 평균. 순위 p.
- 보조: 적중률과 위약 적중률 순위. 계속 보유 수익.
- 코스피 적용(탐색): 미국 선 6개의 꼭짓점 날짜로 ^KS11 매매.
- 출력: 선별 표, 매매 목록(날짜·가격·수익).

### Task 6: 결과 후 독립 검토, 보고서, 커밋

- 비식별 수치로 해석 검토를 받는다.
- `report.md`: 한 줄 결론 → 판정 → 선별 표 → 코스피 적용 → 한계(스펙 5절) → 교차검토(REA 실행 범위 포함).
