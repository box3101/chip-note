# 코스피 사이클선 역설계 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 래리 윌리엄스 "코스피 사이클 전망"(2026-11-02 기준) 파란 선을 측정하고, 고정된 후보 11개 × 시차 32개 × 형태 2개 중 과거 가격만으로 같은 모양을 만드는 입력이 있는지 우연 기준과 비교해 판정한다.

**Architecture:** `digitize.py`가 그림에서 주 단위 정답선(target.csv)을 만든다. `scoring.py`는 상관·변곡점·시차·무작위 기준 같은 순수 계산만 담는다. `candidates.py`가 시세를 받아 후보 격자를 채점하고 results.json과 비교 마스크를 만든다. 보고서는 결과를 보고 사람이 쓴다.

**Tech Stack:** Python 3.12, NumPy 2.4, pandas 2.3, Pillow 12, pytest 9. 시세는 야후 차트 API(v8, 1wk).

**스펙:** `docs/superpowers/specs/2026-12-15-kospi-cycle-reverse-design.md`

---

## 파일 구조

| 파일 | 책임 |
|---|---|
| `method/kospi_cycle/digitize.py` | 그림 → 주 단위 정답선, 겹침 검산 PNG |
| `method/kospi_cycle/scoring.py` | pearson, 변곡점, 시차 이동, 추세 제거, 후보 변형, 무작위 기준 |
| `method/kospi_cycle/candidates.py` | 시세 수집·정렬, 후보 채점, 예측 구간 채점, 실제 코스피 대조, 마스크 |
| `method/kospi_cycle/tests/conftest.py` | 테스트에서 모듈 import 경로 추가 |
| `method/kospi_cycle/tests/test_digitize.py` | 측정 함수 테스트 |
| `method/kospi_cycle/tests/test_scoring.py` | 계산 함수 테스트 |
| `method/kospi_cycle/results.json` | 커밋되는 요약 결과 |
| `method/kospi_cycle/report.md` | 결과 보고서 |
| `.research/kospi_cycle/` | target.csv, overlay.png, prices/*.csv, masks (git 제외) |

원본 그림: `.research/kospi-cycle-ep12-2026-11-02.png` (1280×720).

그림에서 미리 측정한 상수(계획 작성 시 픽셀 조사 결과):
- 파란 선: `b>150 & r<80 & g<110`, x 267~1056, y 202~487
- 격자선: 9,000 → y 224.0, 4,000 → y 461.5
- 월 라벨 중심 x (2025-12 ~ 2027-01 각 1일): 290.0, 345.5, 402.0, 452.0, 508.0, 563.0, 619.0, 673.5, 729.0, 785.0, 840.0, 896.0, 950.5, 1006.5
- 빨간 세로선(2026-11-02, 월요일): x 897

---

### Task 1: 테스트 뼈대와 scoring 기본 함수

**Files:**
- Create: `method/kospi_cycle/tests/conftest.py`
- Create: `method/kospi_cycle/tests/test_scoring.py`
- Create: `method/kospi_cycle/scoring.py`

- [ ] **Step 1: conftest 작성**

```python
# method/kospi_cycle/tests/conftest.py
import sys
from pathlib import Path

# 테스트에서 digitize, scoring, candidates 를 바로 import 하기 위한 경로 추가
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
```

- [ ] **Step 2: 실패하는 테스트 작성**

```python
# method/kospi_cycle/tests/test_scoring.py
import numpy as np
import scoring


def test_pearson_identical_and_nan():
    a = np.arange(10, dtype=float)
    assert scoring.pearson(a, a) == 1.0
    b = a.copy(); b[3] = np.nan
    assert abs(scoring.pearson(a, b) - 1.0) < 1e-12
    assert np.isnan(scoring.pearson(a[:5], a[:5]))  # 8점 미만


def test_shift_forward():
    s = np.array([1, 2, 3, 4, 5], float)
    out = scoring.shift_forward(s, 2)
    assert np.isnan(out[:2]).all()
    assert out[2:].tolist() == [1, 2, 3]
    assert scoring.shift_forward(s, 0).tolist() == s.tolist()


def test_detrend_uses_past_window_only():
    s = np.arange(60, dtype=float)
    out = scoring.detrend(s, window=52)
    assert np.isnan(out[:51]).all()
    # 51번째 값: 51 - mean(0..51) = 51 - 25.5
    assert out[51] == 25.5


def test_turning_points_and_timing_error():
    t = np.sin(np.linspace(0, 4 * np.pi, 60))
    pts = scoring.turning_points(t, gap=4)
    kinds = [k for _, k in pts]
    assert kinds == [1, -1, 1, -1]
    shifted = scoring.shift_forward(t, 2)
    assert scoring.timing_error(t, shifted, gap=4) == 2.0
```

- [ ] **Step 3: 실패 확인**

Run: `python -m pytest method/kospi_cycle -q`
Expected: FAIL (`ModuleNotFoundError: No module named 'scoring'`)

- [ ] **Step 4: 구현**

```python
# method/kospi_cycle/scoring.py
"""모양 비교용 순수 계산 함수. 입력은 모두 같은 주 간격 배열이다."""
from __future__ import annotations

import numpy as np
import pandas as pd

LEADS = list(range(0, 27)) + [52 * k for k in range(1, 6)]
FORMS = ("raw", "detrend")


def pearson(a, b) -> float:
    a = np.asarray(a, float); b = np.asarray(b, float)
    ok = ~(np.isnan(a) | np.isnan(b))
    if ok.sum() < 8:
        return float("nan")
    a = a[ok] - a[ok].mean(); b = b[ok] - b[ok].mean()
    den = np.sqrt((a * a).sum() * (b * b).sum())
    return float((a * b).sum() / den) if den > 0 else float("nan")


def shift_forward(series, weeks: int):
    """out[t] = series[t - weeks] (weeks주 앞선 입력을 지금 자리에 놓는다)"""
    s = np.asarray(series, float)
    if weeks == 0:
        return s.copy()
    out = np.full_like(s, np.nan)
    out[weeks:] = s[:-weeks]
    return out


def detrend(series, window: int = 52):
    """과거 window주 평균을 뺀다. 미래 값은 쓰지 않는다."""
    s = pd.Series(np.asarray(series, float))
    return (s - s.rolling(window, min_periods=window).mean()).to_numpy()


def turning_points(v, gap: int = 4):
    """양옆 gap주 안의 최고점(+1)·최저점(-1). 양 끝과 결측 구간은 제외."""
    v = np.asarray(v, float); out = []
    for i in range(1, len(v) - 1):
        lo, hi = max(0, i - gap), min(len(v), i + gap + 1)
        w = v[lo:hi]
        if np.isnan(w).any():
            continue
        if v[i] == w.max():
            out.append((i, 1))
        elif v[i] == w.min():
            out.append((i, -1))
    return out


def timing_error(target, cand, gap: int = 4) -> float:
    """정답 변곡점마다 같은 종류 후보 변곡점까지의 최소 거리(주) 평균. 없으면 길이로 벌점."""
    t = turning_points(target, gap); c = turning_points(cand, gap)
    if not t:
        return float("nan")
    errs = []
    for i, k in t:
        same = [abs(i - j) for j, kk in c if kk == k]
        errs.append(min(same) if same else len(target))
    return float(np.mean(errs))


def variants(series):
    """(형태, 선행 주, 변형 배열)을 모두 만든다. 부호 반전은 허용하지 않는다."""
    for form in FORMS:
        base = np.asarray(series, float) if form == "raw" else detrend(series)
        for lead in LEADS:
            yield form, lead, shift_forward(base, lead)
```

- [ ] **Step 5: 통과 확인**

Run: `python -m pytest method/kospi_cycle -q`
Expected: `4 passed`

- [ ] **Step 6: Commit**

```bash
git add method/kospi_cycle/scoring.py method/kospi_cycle/tests
git commit -m "코스피 사이클선 비교용 상관·변곡점·시차 계산 함수 추가"
```

---

### Task 2: 무작위 기준선(우연 걸러내기)

**Files:**
- Modify: `method/kospi_cycle/scoring.py` (끝에 함수 추가)
- Modify: `method/kospi_cycle/tests/test_scoring.py` (테스트 추가)

- [ ] **Step 1: 실패하는 테스트 추가**

```python
def test_null_threshold_deterministic_and_bounded():
    rng = np.random.default_rng(1)
    length = 400
    fit_idx = np.arange(300, 348)
    target = np.cumsum(rng.standard_normal(48))
    q1, best1 = scoring.null_threshold(target, fit_idx, n_series=3, length=length, sets=20, seed=7)
    q2, _ = scoring.null_threshold(target, fit_idx, n_series=3, length=length, sets=20, seed=7)
    assert q1 == q2
    assert len(best1) == 20
    assert -1.0 <= q1 <= 1.0
```

- [ ] **Step 2: 실패 확인**

Run: `python -m pytest method/kospi_cycle -q`
Expected: FAIL (`AttributeError: module 'scoring' has no attribute 'null_threshold'`)

- [ ] **Step 3: 구현 (scoring.py 끝에 추가)**

```python
def null_threshold(target_fit, fit_idx, n_series: int, length: int,
                   sets: int = 1000, seed: int = 0, q: float = 0.95):
    """무작위 보행 n_series개를 실제와 같은 격자로 시험했을 때 세트별 최고 r의 q 분위수."""
    rng = np.random.default_rng(seed)
    best = []
    for _ in range(sets):
        top = -1.0
        for _ in range(n_series):
            walk = np.cumsum(rng.standard_normal(length))
            for _, _, v in variants(walk):
                r = pearson(target_fit, v[fit_idx])
                if r == r and r > top:
                    top = r
        best.append(top)
    return float(np.quantile(best, q)), best
```

- [ ] **Step 4: 통과 확인**

Run: `python -m pytest method/kospi_cycle -q`
Expected: `5 passed`

- [ ] **Step 5: Commit**

```bash
git add method/kospi_cycle/scoring.py method/kospi_cycle/tests/test_scoring.py
git commit -m "무작위 보행 기준선으로 후보 최고 상관의 우연 수준 계산"
```

---

### Task 3: 그림 좌표 측정

**Files:**
- Create: `method/kospi_cycle/digitize.py`
- Create: `method/kospi_cycle/tests/test_digitize.py`

- [ ] **Step 1: 실패하는 테스트 작성**

```python
# method/kospi_cycle/tests/test_digitize.py
from datetime import date
import numpy as np
import digitize as dg


def test_x_axis_matches_red_line():
    axis = dg.fit_x_axis()
    assert abs(dg.date_to_x(dg.NOW, axis) - dg.NOW_X) <= 3
    assert 1.75 < axis[1] < 1.85  # 하루당 픽셀


def test_y_to_value_grid():
    assert dg.y_to_value(224.0) == 9000
    assert dg.y_to_value(461.5) == 4000


def test_trace_synthetic_line():
    img = np.full((720, 1280, 3), 255, np.uint8)
    for x in range(300, 1000):
        y = int(300 + 50 * np.sin(x / 60))
        img[y - 1:y + 2, x] = (0, 40, 200)
    xs, ys = dg.column_trace(dg.blue_mask(img))
    assert xs.min() == 300 and xs.max() == 999
    expect = 300 + 50 * np.sin(xs / 60)
    assert np.abs(ys - np.floor(expect)).max() <= 1


def test_weekly_target_mondays_and_segments():
    axis = dg.fit_x_axis()
    xs = np.arange(300, 1000, dtype=float)
    ys = np.full_like(xs, 300.0)
    df = dg.weekly_target(xs, ys, axis)
    days = [date.fromisoformat(d) for d in df.date]
    assert all(d.weekday() == 0 for d in days)
    assert set(df.segment) == {"fit", "holdout"}
    assert df.loc[df.date == "2026-11-02", "segment"].item() == "fit"
```

- [ ] **Step 2: 실패 확인**

Run: `python -m pytest method/kospi_cycle -q`
Expected: FAIL (`No module named 'digitize'`)

- [ ] **Step 3: 구현**

```python
# method/kospi_cycle/digitize.py
"""코스피 사이클 전망 그림에서 파란 예측선을 주 단위로 측정한다."""
from __future__ import annotations

import argparse
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
IMAGE = ROOT / ".research" / "kospi-cycle-ep12-2026-11-02.png"
OUT = ROOT / ".research" / "kospi_cycle"

# 그림에서 측정한 월 라벨 중심 x (각 달 1일)
MONTH_LABEL_X = [290.0, 345.5, 402.0, 452.0, 508.0, 563.0, 619.0,
                 673.5, 729.0, 785.0, 840.0, 896.0, 950.5, 1006.5]
MONTH_STARTS = [date(2025, 12, 1)] + [date(2026, m, 1) for m in range(1, 13)] + [date(2027, 1, 1)]
NOW = date(2026, 11, 2)
NOW_X = 897
GRID_Y = {9000: 224.0, 4000: 461.5}
PLOT = dict(x0=260, x1=1060, y0=190, y1=492)


def fit_x_axis(label_x=MONTH_LABEL_X, starts=MONTH_STARTS):
    days = np.array([(d - starts[0]).days for d in starts], float)
    slope, intercept = np.polyfit(days, np.asarray(label_x, float), 1)
    return float(intercept), float(slope)


def date_to_x(d: date, axis) -> float:
    return axis[0] + axis[1] * (d - MONTH_STARTS[0]).days


def y_to_value(y: float) -> float:
    pitch = (GRID_Y[4000] - GRID_Y[9000]) / 5000
    return 4000 + (GRID_Y[4000] - y) / pitch


def blue_mask(rgb):
    r, g, b = (rgb[..., i].astype(int) for i in range(3))
    m = (b > 150) & (r < 80) & (g < 110)
    out = np.zeros_like(m)
    sl = (slice(PLOT["y0"], PLOT["y1"]), slice(PLOT["x0"], PLOT["x1"]))
    out[sl] = m[sl]
    return out


def column_trace(mask):
    """열마다 파란 픽셀 y 중앙값. 빈 열은 버린다."""
    xs, ys = [], []
    for x in range(mask.shape[1]):
        hit = np.nonzero(mask[:, x])[0]
        if hit.size:
            xs.append(x); ys.append(float(np.median(hit)))
    return np.asarray(xs, float), np.asarray(ys, float)


def weekly_target(xs, ys, axis, now: date = NOW) -> pd.DataFrame:
    first = MONTH_STARTS[0] + timedelta(days=int(np.ceil((xs.min() - axis[0]) / axis[1])))
    first += timedelta(days=(7 - first.weekday()) % 7)  # 다음 월요일
    rows, d = [], first
    while date_to_x(d, axis) <= xs.max():
        x = date_to_x(d, axis)
        y = float(np.interp(x, xs, ys))
        rows.append(dict(date=d.isoformat(), x=round(x, 2), y=round(y, 2),
                         value=round(y_to_value(y), 1),
                         segment="fit" if d <= now else "holdout"))
        d += timedelta(days=7)
    df = pd.DataFrame(rows)
    df["z"] = ((df.value - df.value.mean()) / df.value.std(ddof=0)).round(4)
    return df


def overlay(image_path: Path, df: pd.DataFrame, dest: Path):
    im = Image.open(image_path).convert("RGB")
    draw = ImageDraw.Draw(im)
    for x, y, seg in zip(df.x, df.y, df.segment):
        c = (230, 0, 0) if seg == "fit" else (255, 140, 0)
        draw.ellipse([x - 3, y - 3, x + 3, y + 3], outline=c, width=2)
    im.save(dest)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--image", type=Path, default=IMAGE)
    cli.add_argument("--out", type=Path, default=OUT)
    args = cli.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    axis = fit_x_axis()
    assert abs(date_to_x(NOW, axis) - NOW_X) <= 3, "x 눈금 보정 실패"
    rgb = np.array(Image.open(args.image).convert("RGB"))
    xs, ys = column_trace(blue_mask(rgb))
    df = weekly_target(xs, ys, axis)
    df.to_csv(args.out / "target.csv", index=False)
    overlay(args.image, df, args.out / "overlay.png")
    print(f"주 {len(df)}개 (맞추기 {sum(df.segment == 'fit')}, 채점 {sum(df.segment == 'holdout')})"
          f" {df.date.iloc[0]} ~ {df.date.iloc[-1]}, 열 {len(xs)}개")


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: 통과 확인**

Run: `python -m pytest method/kospi_cycle -q`
Expected: `9 passed`

- [ ] **Step 5: 실제 그림 측정**

Run: `python method/kospi_cycle/digitize.py`
Expected: `주 약 61개 (맞추기 약 48, 채점 약 13) 2025-11-24 무렵 ~ 2027-01-25 무렵, 열 약 780개`

- [ ] **Step 6: 겹침 검산 (눈으로)**

Read 도구로 `.research/kospi_cycle/overlay.png`를 연다. 빨간 점(맞추기)·주황 점(채점)이 파란 선 위에 놓였는지, 범례 선(y≈152)이 섞이지 않았는지 확인한다. 어긋나면 멈추고 보고한다.

- [ ] **Step 7: Commit**

```bash
git add method/kospi_cycle/digitize.py method/kospi_cycle/tests/test_digitize.py
git commit -m "코스피 사이클 전망 그림의 파란 선을 주 단위로 측정"
```

---

### Task 4: 시세 수집과 주 단위 정렬

**Files:**
- Create: `method/kospi_cycle/candidates.py`
- Create: `method/kospi_cycle/tests/test_candidates.py`

- [ ] **Step 1: 실패하는 테스트 작성**

```python
# method/kospi_cycle/tests/test_candidates.py
import pandas as pd
import candidates as cd


def test_parse_yahoo_weekly_uses_exchange_offset():
    # 코스피 주봉: 월요일 00:00 KST = 일요일 15:00 UTC
    raw = {"chart": {"result": [{
        "meta": {"gmtoffset": 32400},
        "timestamp": [1793545200, 1794150000],  # 2026-11-01 15:00Z, 2026-11-08 15:00Z
        "indicators": {"quote": [{"close": [5859.08, None]}]}}]}}
    s = cd.parse_weekly(raw)
    assert list(s.index) == [pd.Timestamp("2026-11-02")]
    assert s.iloc[0] == 5859.08


def test_align_panel_monday_index():
    a = pd.Series([1.0, 2.0], index=pd.to_datetime(["2026-01-05", "2026-01-12"]))
    panel, index = cd.align_panel({"a": a}, "2026-01-05", "2026-01-26")
    assert list(index.strftime("%Y-%m-%d")) == ["2026-01-05", "2026-01-12", "2026-01-19", "2026-01-26"]
    assert panel["a"][1] == 2.0 and panel["a"][2] != panel["a"][2]  # NaN
```

- [ ] **Step 2: 실패 확인**

Run: `python -m pytest method/kospi_cycle -q`
Expected: FAIL (`No module named 'candidates'`)

- [ ] **Step 3: 구현 (수집·정렬 부분)**

```python
# method/kospi_cycle/candidates.py
"""고정 후보 시세로 코스피 사이클선 모양을 재현할 수 있는지 채점한다."""
from __future__ import annotations

import argparse
import json
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

import scoring

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / ".research" / "kospi_cycle"
PRICES = WORK / "prices"

# 시험 전에 고정한 후보 (스펙 3.2)
SYMBOLS = {
    "WTI": "CL=F", "브렌트": "BZ=F",
    "다우": "^DJI", "S&P500": "^GSPC", "나스닥": "^IXIC", "반도체": "^SOX",
    "코스피": "^KS11", "삼성전자": "005930.KS", "SK하이닉스": "000660.KS",
    "원달러": "KRW=X", "미10년물": "^TNX",
}
START, END = "2015-01-05", "2027-02-01"
LAST_KNOWN = pd.Timestamp("2026-10-26")  # 11월 2일 기준 시점에 종가가 확정된 마지막 주


def parse_weekly(raw) -> pd.Series:
    r = raw["chart"]["result"][0]
    off = pd.to_timedelta(r["meta"]["gmtoffset"], unit="s")
    ts = pd.to_datetime(r["timestamp"], unit="s") + off
    days = ts.normalize() - pd.to_timedelta(ts.weekday, unit="D")
    s = pd.Series(r["indicators"]["quote"][0]["close"], index=days, dtype=float).dropna()
    return s[~s.index.duplicated(keep="last")]


def fetch_weekly(symbol: str) -> pd.Series:
    p1 = int(datetime(2014, 12, 29, tzinfo=timezone.utc).timestamp())
    p2 = int(datetime(2026, 12, 16, tzinfo=timezone.utc).timestamp())
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol)}"
           f"?period1={p1}&period2={p2}&interval=1wk")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as res:
        return parse_weekly(json.load(res))


def load_prices(fetch: bool) -> dict[str, pd.Series]:
    PRICES.mkdir(parents=True, exist_ok=True)
    out = {}
    for name, sym in SYMBOLS.items():
        path = PRICES / f"{sym.replace('^', '').replace('=', '_')}.csv"
        if fetch or not path.exists():
            fetch_weekly(sym).rename("close").to_csv(path, index_label="date")
        s = pd.read_csv(path, index_col="date", parse_dates=True)["close"]
        out[name] = s
    return out


def align_panel(series: dict[str, pd.Series], start=START, end=END):
    index = pd.date_range(start, end, freq="W-MON")
    return {k: v.reindex(index).to_numpy(float) for k, v in series.items()}, index
```

- [ ] **Step 4: 통과 확인**

Run: `python -m pytest method/kospi_cycle -q`
Expected: `11 passed`

- [ ] **Step 5: 시세 받기 확인**

Run: `python -c "import sys;sys.path.insert(0,'method/kospi_cycle');import candidates as c;p=c.load_prices(True);print({k:(len(v),str(v.index[-1].date())) for k,v in p.items()})"`
Expected: 11개 후보 모두 약 600주, 마지막 주 2026-12-14. 어느 하나라도 실패하면 멈추고 보고.

- [ ] **Step 6: Commit**

```bash
git add method/kospi_cycle/candidates.py method/kospi_cycle/tests/test_candidates.py
git commit -m "코스피 사이클선 후보 11개 주봉 수집과 월요일 기준 정렬"
```

---

### Task 5: 후보 채점, 예측 구간, 실제 코스피 대조

**Files:**
- Modify: `method/kospi_cycle/candidates.py` (끝에 추가)
- Modify: `method/kospi_cycle/tests/test_candidates.py` (테스트 추가)

- [ ] **Step 1: 실패하는 테스트 추가**

```python
import numpy as np


def test_rank_finds_planted_lead():
    index = pd.date_range("2020-01-06", periods=200, freq="W-MON")
    rng = np.random.default_rng(3)
    src = np.cumsum(rng.standard_normal(200))
    target_idx = np.arange(150, 198)
    target = src[target_idx - 7]  # 7주 앞선 입력과 똑같은 정답
    rows = cd.rank_candidates({"src": src, "noise": np.cumsum(rng.standard_normal(200))},
                              target, target_idx)
    top = rows[0]
    assert (top["name"], top["form"], top["lead"]) == ("src", "raw", 7)
    assert top["r_fit"] > 0.999


def test_holdout_masks_unknown_source_weeks():
    index = pd.date_range("2026-10-05", periods=12, freq="W-MON")
    src = np.arange(12, dtype=float)
    hold_idx = np.arange(5, 12)  # 2026-11-09 이후
    vals, coverage = cd.holdout_values(src, "raw", 2, hold_idx, index)
    # 출처 주 = 목표 주 - 2주. 2026-10-26 까지만 알려짐 → 목표 2026-11-09 만 가능
    assert coverage == 1 / 7
    assert vals[0] == 3.0 and np.isnan(vals[1:]).all()
```

- [ ] **Step 2: 실패 확인**

Run: `python -m pytest method/kospi_cycle -q`
Expected: FAIL (`has no attribute 'rank_candidates'`)

- [ ] **Step 3: 구현 (candidates.py 끝에 추가)**

```python
def rank_candidates(panel: dict, target_fit, fit_idx) -> list[dict]:
    rows = []
    for name, series in panel.items():
        for form, lead, v in scoring.variants(series):
            seg = v[fit_idx]
            rows.append(dict(name=name, form=form, lead=lead,
                             r_fit=scoring.pearson(target_fit, seg),
                             timing_fit=scoring.timing_error(target_fit, seg)))
    rows = [r for r in rows if r["r_fit"] == r["r_fit"]]
    return sorted(rows, key=lambda r: -r["r_fit"])


def holdout_values(series, form: str, lead: int, hold_idx, index):
    """예측 구간 값. 출처 주가 LAST_KNOWN 이후면 그 시점엔 몰랐던 값이므로 NaN."""
    base = np.asarray(series, float) if form == "raw" else scoring.detrend(series)
    v = scoring.shift_forward(base, lead)[hold_idx].copy()
    src_week = index[hold_idx] - pd.to_timedelta(7 * lead, unit="D")
    v[np.asarray(src_week > LAST_KNOWN)] = np.nan
    return v, float(np.mean(~np.isnan(v)))


def mask_png(values, path: Path, width=800, height=300):
    """REA 대조용 이진 마스크: 값의 최소~최대를 높이에 맞춰 흰 바탕 검은 선."""
    from PIL import Image, ImageDraw
    v = np.asarray(values, float); ok = ~np.isnan(v)
    lo, hi = v[ok].min(), v[ok].max()
    xs = np.linspace(10, width - 10, len(v))
    ys = height - 10 - (v - lo) / (hi - lo) * (height - 20)
    im = Image.new("RGB", (width, height), "white"); d = ImageDraw.Draw(im)
    pts = [(float(x), float(y)) for x, y, k in zip(xs, ys, ok) if k]
    d.line(pts, fill="black", width=3)
    im.save(path)


def run(fetch: bool, sets: int):
    target = pd.read_csv(WORK / "target.csv", parse_dates=["date"])
    panel, index = align_panel(load_prices(fetch))
    pos = {d: i for i, d in enumerate(index)}
    fit = target[target.segment == "fit"]; hold = target[target.segment == "holdout"]
    fit_idx = np.array([pos[d] for d in fit.date]); hold_idx = np.array([pos[d] for d in hold.date])
    rows = rank_candidates(panel, fit.value.to_numpy(), fit_idx)
    threshold, _ = scoring.null_threshold(fit.value.to_numpy(), fit_idx, len(panel), len(index),
                                          sets=sets, seed=20261215)

    def score_hold(row):
        v, cov = holdout_values(panel[row["name"]], row["form"], row["lead"], hold_idx, index)
        return dict(row, coverage=cov, r_hold=scoring.pearson(hold.value.to_numpy(), v),
                    timing_hold=scoring.timing_error(hold.value.to_numpy(), v, gap=2))

    best = score_hold(rows[0])
    full = [r for r in rows if holdout_values(panel[r["name"]], r["form"], r["lead"], hold_idx, index)[1] == 1.0]
    best_full = score_hold(full[0]) if full else None

    # 실제 코스피: 종가가 확정된 주(2026-11-02 ~ 2026-12-07)
    k = pd.Series(panel["코스피"], index=index)
    weeks = [d for d in hold.date if d <= pd.Timestamp("2026-12-07")]
    real = target[target.date.isin([pd.Timestamp("2026-11-02")] + weeks)][["date", "value"]].copy()
    real["kospi"] = [k[d] for d in real.date]
    same = (np.sign(real.value.diff()) == np.sign(real.kospi.diff())).tolist()
    real["same_direction"] = [None] + [bool(x) for x in same[1:]]  # 첫 주는 비교 대상 없음

    WORK.mkdir(parents=True, exist_ok=True)
    mask_png(target.value.to_numpy(), WORK / "mask-target.png")
    b = rows[0]
    base = panel[b["name"]] if b["form"] == "raw" else scoring.detrend(panel[b["name"]])
    all_idx = np.array([pos[d] for d in target.date])
    mask_png(scoring.shift_forward(base, b["lead"])[all_idx], WORK / "mask-best.png")

    clean = lambda x: None if isinstance(x, float) and x != x else x
    result = dict(
        target_weeks=len(target), fit_weeks=len(fit), holdout_weeks=len(hold),
        tests=len(rows), null_sets=sets, null_q95=threshold,
        passes_null=rows[0]["r_fit"] > threshold,
        top15=[{k2: clean(v2) for k2, v2 in r.items()} for r in rows[:15]],
        best_holdout={k2: clean(v2) for k2, v2 in best.items()},
        best_full_coverage=None if best_full is None else {k2: clean(v2) for k2, v2 in best_full.items()},
        actual_kospi=[dict(date=d.date().isoformat(), line=float(v), kospi=float(kk),
                           same_direction=None if s is None else bool(s))
                      for d, v, kk, s in zip(real.date, real.value, real.kospi, real.same_direction)],
    )
    dest = ROOT / "method" / "kospi_cycle" / "results.json"
    dest.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"시험 {len(rows)}개, 1등 {rows[0]['name']} {rows[0]['form']} {rows[0]['lead']}주 "
          f"r={rows[0]['r_fit']:.3f}, 무작위 95%={threshold:.3f}, 통과={result['passes_null']}")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--sets", type=int, default=1000)
    a = cli.parse_args()
    run(a.fetch, a.sets)
```

- [ ] **Step 4: 통과 확인**

Run: `python -m pytest method/kospi_cycle -q`
Expected: `13 passed`

- [ ] **Step 5: 빠른 실행(무작위 20세트)으로 동작 확인**

Run: `python method/kospi_cycle/candidates.py --sets 20`
Expected: `시험 약 704개, 1등 ... r=..., 무작위 95%=..., 통과=...` 한 줄. 예외 없이 `method/kospi_cycle/results.json` 생성.

- [ ] **Step 6: 본 실행(1,000세트)**

Run: `python method/kospi_cycle/candidates.py --sets 1000`
Expected: 같은 형식 한 줄(수 분 소요). 결과는 그대로 둔다. 숫자를 보고 기준이나 후보를 바꾸지 않는다.

- [ ] **Step 7: Commit**

```bash
git add method/kospi_cycle/candidates.py method/kospi_cycle/tests/test_candidates.py method/kospi_cycle/results.json
git commit -m "코스피 사이클선 후보 704개 채점과 무작위 기준·예측 구간·실제 코스피 대조"
```

---

### Task 6: 교차검토 (REA, Claude Code)

**Files:**
- Create (조건부): `.research/kospi_cycle/rea.json`

- [ ] **Step 1: REA 공식 CLI 확인**

Run (PowerShell): `Get-Command rea -ErrorAction SilentlyContinue; npm ls -g --depth=0 2>$null | Select-String rea`
계획 작성 시점 조사에서는 이 PC에서 REA CLI를 찾지 못했다(`method/rea/`는 일부 모듈 사본뿐).
- 찾으면: CLI 도움말에서 `compare_web_screenshots` 사용법을 확인해 `.research/kospi_cycle/mask-target.png`(before)와 `mask-best.png`(after)를 비교하고 결과를 `.research/kospi_cycle/rea.json`에 저장한다.
- 못 찾으면: 보고서에 "REA 미사용, 마스크 PNG만 생성"이라고 쓴다.

- [ ] **Step 2: Claude Code 독립 검토**

Agent 도구(general-purpose)로 비식별 수학 문제만 보낸다. 래리·코스피·영상 이름은 넣지 않는다. 프롬프트:

```
주간 시계열 61점(앞 48점은 맞추기, 뒤 13점은 처음 보는 구간)이 있다. 후보 원천 시계열 11개 각각에 대해 0~26주 선행, 52·104·156·208·260주 선행, 원값/52주 이동평균 차감 두 형태를 만들어 총 704개 변형의 피어슨 상관을 맞추기 구간에서 구한다. 1등의 우연 여부는 같은 격자를 표준정규 증분 무작위 보행 11개에 적용해 세트별 최고 상관을 1,000번 모은 95% 분위수와 비교한다. 처음 보는 구간은 1등 변형 하나만 채점하고, 기준 시점 이후 정보가 필요한 점은 결측 처리한다.
질문: (1) 무작위 보행 기준이 자기상관이 강한 가격 시계열 비교에 적절한가, 더 엄격한 대안은? (2) 13점 상관으로 처음 보는 구간 판정이 가능한가? (3) 이 설계에서 놓치기 쉬운 미래 정보 누설 경로는? 각 답은 5줄 이내.
```

답을 보고서 "교차검토" 절에 요약한다. 지적이 결론을 바꿀 수준이면 멈추고 사용자에게 보고한다.

---

### Task 7: 보고서

**Files:**
- Create: `method/kospi_cycle/report.md`

- [ ] **Step 1: 결과 읽기**

Run: `python -c "import json;print(json.dumps(json.load(open('method/kospi_cycle/results.json',encoding='utf-8')),ensure_ascii=False,indent=1)[:4000])"`

- [ ] **Step 2: report.md 작성 (아래 틀에 숫자를 results.json 그대로 채움)**

```markdown
# 코스피 사이클선 백지 역설계 결과

## 원본
- 출처: 유튜브 글로벌초대석 EP.12 (K0hJd_zg-mc) 약 10:21, "래리 윌리엄스 제공 자료 재구성"
- 2026-11-02 기준 코스피 주봉 + 파란 사이클 예측선, 가격 수준은 의미 없다는 주석

## ① 원본 측정 좌표
- 주 N개 (맞추기 N, 채점 N), 기간, 겹침 검산 결과

## ② 후보 공식 (시험 전 고정)
- 후보 11개, 시차 32개, 형태 2개 = 시험 N개, 부호 반전 미허용

## ③ 과거 자료만으로 만든 선
| 순위 | 후보 | 형태 | 선행 | r(맞추기) | 변곡점 오차(주) |
(top15 중 상위 10)

- 무작위 기준 95% = X → 1등 통과 여부
- 처음 보는 구간(채점): 1등 r, 적용 가능 비율, 변곡점 오차
- 예측 구간 전체를 과거 자료로 만들 수 있는 후보 중 1등: …

## 래리 선 vs 실제 코스피 (2026-11-02 ~ 12-07)
| 주 | 선 | 코스피 | 방향 일치 |

## 결론
- 통과/불통과에 따른 문장 하나. 불통과면 "단순 시차 입력으로는 재현 불가".

## 교차검토와 한계
- REA: 사용/미사용과 범위
- Claude Code 독립 검토 요약
- 방송사 재구성 그림, 주 단위 보간, 맞추기 구간 48점의 한계
```

- [ ] **Step 3: Commit**

```bash
git add method/kospi_cycle/report.md
git commit -m "코스피 사이클선 백지 역설계 결과 보고서"
```
