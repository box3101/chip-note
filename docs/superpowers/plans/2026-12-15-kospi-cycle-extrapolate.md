# 코스피 사이클선 주기 외삽 시험 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 래리 코스피 사이클선의 예측 구간 12점을 11월 2일 이전 자료(L: 래리 선 과거 50점, K: 실제 코스피)만으로 사인파 합성·여러 해 평균 경로로 이어 그려, 고정 판정 3개와 우연 통과율로 평가한다.

**Architecture:** `extrapolate.py` 하나에 외삽 방법(사인파, 계절 평균, AR, 평평), 판정 지표, 무작위 기준, 실행 함수를 둔다. 기존 `scoring.detrend`, `candidates.parse_weekly/fetch_weekly`를 재사용하고, `fetch_weekly`에 시작일 인자만 추가한다.

**Tech Stack:** Python 3.12, NumPy, pandas, pytest. 야후 차트 API(`^KS11` 1wk, 2000년부터).

**스펙:** `docs/superpowers/specs/2026-12-15-kospi-cycle-extrapolate-design.md`

---

## 파일 구조

| 파일 | 책임 |
|---|---|
| `method/kospi_cycle/extrapolate.py` | 외삽 방법, 판정, 무작위 기준, 실행 |
| `method/kospi_cycle/tests/test_extrapolate.py` | 위 함수 테스트 |
| `method/kospi_cycle/candidates.py` | `fetch_weekly(symbol, start=...)` 인자 추가 |
| `method/kospi_cycle/extrapolate-results.json` | 결과(커밋) |
| `method/kospi_cycle/report.md` | "외삽 시험" 절 추가 |
| `.research/kospi_cycle/prices/KS11-long.csv` | 코스피 장기 주봉(git 제외) |

정답: `.research/kospi_cycle/target.csv` (fit 50점, holdout 12점 = 2026-11-09 ~ 2027-01-25).

---

### Task 1: 외삽 방법 4개

**Files:**
- Create: `method/kospi_cycle/tests/test_extrapolate.py`
- Create: `method/kospi_cycle/extrapolate.py`

- [ ] **Step 1: 실패하는 테스트 작성**

```python
# method/kospi_cycle/tests/test_extrapolate.py
import numpy as np
import pandas as pd
import extrapolate as ex


def test_sine_recovers_period_and_extrapolates():
    t = np.arange(60, dtype=float)
    f = lambda t: 2 + 0.1 * t + np.sin(2 * np.pi * t / 13)
    pred, chosen = ex.sine_extrapolate(f(t), 12, k=1)
    assert chosen == [13]
    assert np.abs(pred - f(np.arange(60, 72, dtype=float))).max() < 1e-8


def test_sine_period_limit():
    assert ex.allowed_periods(30) == [6, 8, 10, 13, 17, 20]
    assert max(ex.allowed_periods(50)) == 26


def test_ar_constant_and_flat():
    y = np.full(40, 5.0)
    assert np.allclose(ex.ar_extrapolate(y, 6), 5.0)
    assert ex.flat_extrapolate(np.array([1.0, 3.0]), 4).tolist() == [3.0] * 4


def test_anchor_monday():
    assert ex.anchor(2026, 11, 1) == pd.Timestamp("2026-11-02")
    assert ex.anchor(2025, 11, 1) == pd.Timestamp("2025-11-03")


def test_seasonal_path_mean_of_years():
    idx = pd.date_range("2010-01-04", "2026-03-30", freq="W-MON")
    s = pd.Series(np.exp(np.arange(len(idx)) * np.log(1.01)), index=idx)
    path, used = ex.seasonal_path(s, [2020, 2021, 2022], 11, 1, weeks=5)
    assert used == 3
    assert np.allclose(path, np.arange(5) * np.log(1.01))
```

- [ ] **Step 2: 실패 확인**

Run: `python -m pytest method/kospi_cycle -q`
Expected: FAIL (`No module named 'extrapolate'`)

- [ ] **Step 3: 구현**

```python
# method/kospi_cycle/extrapolate.py
"""11월 2일 이전 자료만으로 예측 구간 12점을 이어 그리는 외삽 시험."""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

import candidates
import scoring

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / ".research" / "kospi_cycle"
PERIODS = [6, 8, 10, 13, 17, 20, 26, 34, 39, 52]
LAST_KNOWN = candidates.LAST_KNOWN  # 2026-10-26


# ===== 외삽 방법 =====
def allowed_periods(n: int, periods=PERIODS):
    return [p for p in periods if p <= n / 1.5]


def _design(t, periods):
    cols = [np.ones_like(t), t]
    for p in periods:
        cols += [np.sin(2 * np.pi * t / p), np.cos(2 * np.pi * t / p)]
    return np.column_stack(cols)


def sine_extrapolate(y, steps: int, k: int = 3, periods=PERIODS):
    """상수+직선+사인쌍. 잔차를 가장 줄이는 주기를 k개까지 전진 선택한 뒤 연장."""
    y = np.asarray(y, float); t = np.arange(len(y), dtype=float)
    chosen = []
    for _ in range(k):
        best = None
        for p in allowed_periods(len(y), periods):
            if p in chosen:
                continue
            X = _design(t, chosen + [p])
            coef, *_ = np.linalg.lstsq(X, y, rcond=None)
            sse = float(((X @ coef - y) ** 2).sum())
            if best is None or sse < best[0]:
                best = (sse, p)
        if best is None:
            break
        chosen.append(best[1])
    coef, *_ = np.linalg.lstsq(_design(t, chosen), y, rcond=None)
    future = np.arange(len(y), len(y) + steps, dtype=float)
    return _design(future, chosen) @ coef, chosen


def ar_extrapolate(y, steps: int, p: int = 4):
    y = np.asarray(y, float); n = len(y)
    X = np.column_stack([np.ones(n - p)] + [y[p - i - 1:n - i - 1] for i in range(p)])
    coef, *_ = np.linalg.lstsq(X, y[p:], rcond=None)
    hist, out = list(y), []
    for _ in range(steps):
        v = float(np.dot(coef, [1.0] + [hist[-i - 1] for i in range(p)]))
        out.append(v); hist.append(v)
    return np.array(out)


def flat_extrapolate(y, steps: int):
    return np.full(steps, float(np.asarray(y, float)[-1]))


def anchor(year: int, month: int, day: int) -> pd.Timestamp:
    """해당 날짜 당일 또는 이후 첫 월요일."""
    d = pd.Timestamp(year, month, day)
    return d + pd.Timedelta(days=(7 - d.weekday()) % 7)


def seasonal_path(weekly: pd.Series, years, month: int, day: int, weeks: int):
    """각 해 anchor 주부터 weeks주 누적 로그수익률(출발=0)의 평균. 빈 주는 직전 값."""
    paths = []
    for y in years:
        idx = pd.date_range(anchor(y, month, day), periods=weeks, freq="W-MON")
        v = weekly.reindex(idx).ffill()
        if v.isna().any():
            continue
        lv = np.log(v.to_numpy())
        paths.append(lv - lv[0])
    return np.mean(paths, axis=0), len(paths)
```

- [ ] **Step 4: 통과 확인**

Run: `python -m pytest method/kospi_cycle -q`
Expected: `19 passed`

- [ ] **Step 5: Commit**

```bash
git add method/kospi_cycle/extrapolate.py method/kospi_cycle/tests/test_extrapolate.py
git commit -m "코스피 사이클선 외삽용 사인파·계절 평균·AR·평평 방법 추가"
```

---

### Task 2: 판정 지표와 무작위 기준

**Files:**
- Modify: `method/kospi_cycle/extrapolate.py` (끝에 추가)
- Modify: `method/kospi_cycle/tests/test_extrapolate.py` (끝에 추가)

- [ ] **Step 1: 실패하는 테스트 추가**

```python
def test_metrics():
    T = np.array([0, 1, 2, 3, 2, 1, 0, 1, 2, 3, 4, 3], float)
    assert ex.peak_gap(T, T) == 0
    assert ex.direction_hits(T, T) == 11
    assert ex.affine_rmse(2 * T + 5, T) < 1e-9
    assert abs(ex.affine_rmse(-T, T) - T.std()) < 1e-12  # b>=0 제약
    assert abs(ex.affine_rmse(np.ones(12), T) - T.std()) < 1e-12


def test_judge_requires_all_three():
    T = np.array([0, 1, 2, 3, 2, 1, 0, 1, 2, 3, 4, 3], float)
    ok = ex.judge(T, T, base_rmse=T.std())
    assert ok["passed"] is True
    bad = ex.judge(T, T, base_rmse=0.0)  # 비교 기준보다 낫지 않음
    assert bad["passed"] is False


def test_null_rate_bounds_and_determinism():
    T = np.sin(np.linspace(0, 3, 12))
    r1 = ex.null_rate_sine(T, n=50, sims=30, seed=1, detrend_input=False)
    r2 = ex.null_rate_sine(T, n=50, sims=30, seed=1, detrend_input=False)
    assert r1 == r2 and 0.0 <= r1 <= 1.0
    r3 = ex.null_rate_seasonal(T, years=5, base_rmse=T.std(), sims=30, seed=1)
    assert 0.0 <= r3 <= 1.0
```

- [ ] **Step 2: 실패 확인**

Run: `python -m pytest method/kospi_cycle -q`
Expected: FAIL (`has no attribute 'peak_gap'`)

- [ ] **Step 3: 구현 (extrapolate.py 끝에 추가)**

```python
# ===== 판정 =====
def peak_gap(P, T) -> int:
    return abs(int(np.argmax(P)) - int(np.argmax(T)))


def direction_hits(P, T) -> int:
    return int((np.sign(np.diff(P)) == np.sign(np.diff(T))).sum())


def affine_rmse(P, T) -> float:
    """T ≈ a + b·P (b ≥ 0) 최소제곱 잔차 RMSE. b<0 이면 b=0(평균)으로 둔다."""
    P = np.asarray(P, float); T = np.asarray(T, float)
    if np.ptp(P) == 0:
        return float(T.std())
    b, a = np.polyfit(P, T, 1)
    if b < 0:
        return float(T.std())
    return float(np.sqrt(np.mean((a + b * P - T) ** 2)))


def judge(P, T, base_rmse: float) -> dict:
    gap, hits, rmse = peak_gap(P, T), direction_hits(P, T), affine_rmse(P, T)
    return dict(peak_gap=gap, dir_hits=hits, rmse=rmse, base_rmse=base_rmse,
                passed=bool(gap <= 2 and hits >= 8 and rmse < base_rmse))


def baseline_rmse(y, T, offset: int) -> float:
    """C1 평평·C2 AR(4) 중 작은 RMSE. offset: 입력 끝과 예측 구간 첫 점 사이 건너뛸 칸 수."""
    steps = len(T) + offset
    c1 = affine_rmse(flat_extrapolate(y, steps)[offset:], T)
    c2 = affine_rmse(ar_extrapolate(y, steps)[offset:], T)
    return min(c1, c2)


# ===== 무작위 기준 =====
def null_rate_sine(T, n: int, sims: int = 1000, seed: int = 0,
                   detrend_input: bool = False, offset: int = 0) -> float:
    """무작위 보행 입력(길이 n)에 사인파 외삽을 적용해 판정 통과 비율."""
    rng = np.random.default_rng(seed); hits = 0
    for _ in range(sims):
        if detrend_input:
            y = scoring.detrend(np.cumsum(rng.standard_normal(n + 52)))[-n:]
        else:
            y = np.cumsum(rng.standard_normal(n))
        P, _ = sine_extrapolate(y, len(T) + offset)
        hits += judge(P[offset:], T, baseline_rmse(y, T, offset))["passed"]
    return hits / sims


def null_rate_seasonal(T, years: int, base_rmse: float, sims: int = 1000, seed: int = 0) -> float:
    """무작위 보행 시즌 years개 평균 경로(13주)로 판정 통과 비율. 비교 기준은 실제 K 값."""
    rng = np.random.default_rng(seed); hits = 0
    for _ in range(sims):
        paths = np.cumsum(np.c_[np.zeros(years), rng.standard_normal((years, len(T)))], axis=1)
        P = paths.mean(axis=0)[1:]
        hits += judge(P, T, base_rmse)["passed"]
    return hits / sims
```

- [ ] **Step 4: 통과 확인**

Run: `python -m pytest method/kospi_cycle -q`
Expected: `22 passed`

- [ ] **Step 5: Commit**

```bash
git add method/kospi_cycle/extrapolate.py method/kospi_cycle/tests/test_extrapolate.py
git commit -m "외삽 판정 3개(고점 시기·방향·비교 기준)와 무작위 통과율 계산"
```

---

### Task 3: 코스피 장기 주봉과 실행

**Files:**
- Modify: `method/kospi_cycle/candidates.py` (`fetch_weekly` 시작일 인자)
- Modify: `method/kospi_cycle/extrapolate.py` (끝에 실행부 추가)

- [ ] **Step 1: `fetch_weekly`에 시작일 인자 추가**

`candidates.py`의 함수 머리와 p1 줄을 아래로 바꾼다.

```python
def fetch_weekly(symbol: str, start: datetime = datetime(2014, 12, 29, tzinfo=timezone.utc)) -> pd.Series:
    p1 = int(start.timestamp())
```

Run: `python -m pytest method/kospi_cycle -q` → `22 passed`

- [ ] **Step 2: 실행부 추가 (extrapolate.py 끝)**

```python
# ===== 실행 =====
def load_kospi_long(fetch: bool) -> pd.Series:
    path = WORK / "prices" / "KS11-long.csv"
    if fetch or not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        s = candidates.fetch_weekly("^KS11", start=datetime(2000, 1, 3, tzinfo=timezone.utc))
        s.rename("close").to_csv(path, index_label="date")
    return pd.read_csv(path, index_col="date", parse_dates=True)["close"]


def run(fetch: bool, sims: int):
    target = pd.read_csv(WORK / "target.csv", parse_dates=["date"])
    T = target[target.segment == "holdout"].value.to_numpy()
    L = target[target.segment == "fit"].value.to_numpy()
    kos = load_kospi_long(fetch)
    hist = kos[kos.index <= LAST_KNOWN]
    K = scoring.detrend(hist.to_numpy())[-104:]
    assert len(T) == 12 and len(L) == 50 and not np.isnan(K).any()

    base_L = baseline_rmse(L, T, 0)
    base_K = baseline_rmse(K, T, 1)  # K 는 10-26 에서 끝나므로 11-02 한 칸을 건너뜀
    out, rates = {}, {}

    P, chosen = sine_extrapolate(L, 12)
    out["A-L"] = dict(input="L", periods=chosen, P=P.tolist(), **judge(P, T, base_L))
    rates["A-L"] = null_rate_sine(T, n=50, sims=sims, seed=11)

    P, chosen = sine_extrapolate(K, 13)
    out["A-K"] = dict(input="K", periods=chosen, P=P[1:].tolist(), **judge(P[1:], T, base_K))
    rates["A-K"] = null_rate_sine(T, n=104, sims=sims, seed=12, detrend_input=True, offset=1)

    fit_dates = target[target.segment == "fit"].date
    for n in (5, 10, 15, 20):
        path, used = seasonal_path(kos, range(2026 - n, 2026), 11, 1, weeks=13)
        aux, aux_used = seasonal_path(kos, range(2025 - n, 2025), 11, 24, weeks=len(fit_dates))
        key = f"B{n}"
        out[key] = dict(input="K", seasons=used, P=path[1:].tolist(),
                        fit_r=scoring.pearson(aux, L), fit_seasons=aux_used,
                        **judge(path[1:], T, base_K))
        rates[key] = null_rate_seasonal(T, years=n, base_rmse=base_K, sims=sims, seed=20 + n)

    for k2 in out:
        out[k2]["null_pass_rate"] = rates[k2]
    any_chance = 1 - float(np.prod([1 - r for r in rates.values()]))
    result = dict(target_holdout=T.tolist(), base_rmse_L=base_L, base_rmse_K=base_K,
                  sims=sims, any_chance=any_chance, methods=out,
                  reproduced_from_prices=any(out[k2]["passed"] for k2 in out if k2 != "A-L"))
    dest = ROOT / "method" / "kospi_cycle" / "extrapolate-results.json"
    dest.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for k2, v in out.items():
        print(f"{k2}: 고점차 {v['peak_gap']}주, 방향 {v['dir_hits']}/11, "
              f"RMSE {v['rmse']:.1f} (기준 {v['base_rmse']:.1f}), 통과 {v['passed']}, 우연 {v['null_pass_rate']:.3f}")
    print(f"6개 중 하나 이상 우연 통과 확률 {any_chance:.3f}, 가격 재현 {result['reproduced_from_prices']}")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--sims", type=int, default=1000)
    a = cli.parse_args()
    run(a.fetch, a.sims)
```

- [ ] **Step 3: 빠른 실행**

Run: `python method/kospi_cycle/extrapolate.py --fetch --sims 30`
Expected: 방법 6줄 + 요약 1줄, 예외 없음. `KS11-long.csv` 첫 주가 2000년이어야 한다(아니면 멈추고 보고).

- [ ] **Step 4: 본 실행**

Run: `python method/kospi_cycle/extrapolate.py --sims 1000`
Expected: 같은 형식. 숫자를 보고 기준·방법을 바꾸지 않는다.

- [ ] **Step 5: Commit**

```bash
git add method/kospi_cycle/candidates.py method/kospi_cycle/extrapolate.py method/kospi_cycle/extrapolate-results.json
git commit -m "코스피 사이클선 예측 구간 외삽 6개 변형 판정과 우연 통과율"
```

---

### Task 4: 교차검토와 보고서

**Files:**
- Modify: `method/kospi_cycle/report.md` (끝에 "외삽 시험" 절 추가)

- [ ] **Step 1: REA 재확인** — `Get-Command rea -ErrorAction SilentlyContinue`. 없으면 보고서에 미사용을 명시한다.
- [ ] **Step 2: Claude Code 독립 검토** — Agent(general-purpose)에게 비식별 문제만 보낸다. 래리·코스피 이름은 넣지 않는다. 내용은 "12점 목표 구간, 사인파 전진 선택·여러 해 평균 경로·AR/평평 기준, 판정 3개, 무작위 통과율, 실제 결과 수치"이고, 질문은 "설계 결함, 미래 정보 누설, 결론 범위"다.
- [ ] **Step 3: report.md에 절 추가** — 6개 변형 표(고점차·방향·RMSE·기준·통과·우연 통과율), 사인파가 고른 주기, B의 맞추기 구간 보조 r, 하나 이상 우연 통과 확률, 결론, 교차검토 요약, 한계를 쓴다. 숫자는 `extrapolate-results.json` 그대로 옮긴다.
- [ ] **Step 4: Commit**

```bash
git add method/kospi_cycle/report.md
git commit -m "코스피 사이클선 외삽 시험 결과 보고"
```
