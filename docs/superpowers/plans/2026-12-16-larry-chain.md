# 래리식 매수 순서 전체 검증 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 미국 4개·한국 3개 대상의 2012년 이후 급락 사건에서 래리식 순서(계절 → Pinch/Paunch → 11일 고가 돌파 진입 → 11일 저가 이탈 청산)가 즉시 진입(S0)보다 나은지, 부품별 기여와 함께 부트스트랩으로 판정한다.

**Architecture:** `rules.py`는 시세 수집과 지표(급락 사건, 계절 평균, 8봉 ADX와 하락 전환, 돌파·이탈)를 담는다. `backtest.py`는 사건별 전략 시뮬레이션, 집계, 부트스트랩, 실행을 맡는다. 테스트는 합성 가격으로 규칙을 고정한다.

**Tech Stack:** Python 3.12, NumPy, pandas, pytest, 야후 차트 API(1d).

**스펙:** `docs/superpowers/specs/2026-12-16-larry-chain-design.md`

**주의:** `method/willtrend.py`, `will-plan.md`, `will_reference.py`, `check_will.py`는 다른 세션의 미커밋 작업이므로 건드리지 않는다.

---

## 파일 구조

| 파일 | 책임 |
|---|---|
| `method/larry_chain/rules.py` | 수집·지표 |
| `method/larry_chain/backtest.py` | 전략·집계·부트스트랩·실행 |
| `method/larry_chain/tests/conftest.py` | import 경로 |
| `method/larry_chain/tests/test_rules.py` | 지표 테스트 |
| `method/larry_chain/tests/test_backtest.py` | 전략 테스트 |
| `method/larry_chain/results.json` | 결과(커밋) |
| `method/larry_chain/report.md` | 보고서 |

---

### Task 1: 지표 규칙 (`rules.py`)

- [ ] **Step 1: 테스트 작성** — `method/larry_chain/tests/conftest.py`

```python
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
```

`method/larry_chain/tests/test_rules.py`

```python
import numpy as np
import pandas as pd
import rules


def frame(close, spread=1.0, start="2010-01-04"):
    idx = pd.bdate_range(start, periods=len(close))
    c = pd.Series(close, index=idx, dtype=float)
    return pd.DataFrame(dict(open=c, high=c + spread / 2, low=c - spread / 2, close=c))


def test_parse_daily_offset_and_filter():
    raw = {"chart": {"result": [{"meta": {"gmtoffset": 32400},
        "timestamp": [1765152000, 1765238400],  # 2025-12-08 00:00Z, 12-09 00:00Z (KST 09:00)
        "indicators": {"quote": [{"open": [1, None], "high": [2, 2], "low": [0.5, 1], "close": [1.5, 1.6]}]}}]}}
    df = rules.parse_daily(raw)
    assert list(df.index) == [pd.Timestamp("2025-12-08")]


def test_breakout_and_breakdown():
    df = frame([10] * 12 + [12] + [10] * 11 + [8])
    bo, bd = rules.breakout(df), rules.breakdown(df)
    assert bo.iloc[12] and not bo.iloc[11]
    assert bd.iloc[-1] and not bd.iloc[-2]


def test_adx_rising_trend_near_100_and_turn():
    df = frame(np.arange(100, 160, dtype=float))
    a = rules.adx(df)
    assert a.iloc[-1] > 99
    s = pd.Series([1, 2, 3, 2, 1, 2], dtype=float)
    assert rules.paunch_turn(s).tolist() == [False, False, False, True, False, False]


def test_weekly_drop_events_first_only():
    close = [100] * 70 + [85] * 40  # 14주 뒤 첫 -15% 주, 이후 연속 주는 제외
    df = frame(close)
    ev = rules.weekly_drop_events(df)
    assert len(ev) == 1
    d = df.index[70]  # 처음 85가 된 날 → 그 주 금요일이 사건일
    assert ev[0] == d + pd.Timedelta(days=4 - d.weekday())


def test_seasonal_mean_uses_only_past_years():
    idx = pd.bdate_range("2000-01-03", "2025-12-31")
    rising_march = np.where(idx.month == 3, 0.01, -0.0001).cumsum()
    close = pd.Series(np.exp(rising_march), index=idx)
    m = rules.seasonal_mean(close, pd.Timestamp("2025-03-03"))
    assert m > 0
    assert np.isnan(rules.seasonal_mean(close, pd.Timestamp("2008-03-03")))  # 10년 미만
    assert rules.seasonal_mean(close, pd.Timestamp("2025-07-01")) < 0
```

- [ ] **Step 2: 실패 확인** — `python -m pytest method/larry_chain -q` → `No module named 'rules'`

- [ ] **Step 3: 구현** — `method/larry_chain/rules.py`

```python
"""래리식 순서 규칙과 지표. 입력은 거래일 인덱스 DataFrame(open, high, low, close)."""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PRICES = ROOT / ".research" / "larry_chain" / "prices"
SYMBOLS = {"SPY": "미국", "QQQ": "미국", "SOXX": "미국", "TLT": "미국",
           "^KS11": "한국", "005930.KS": "한국", "000660.KS": "한국"}
END = pd.Timestamp("2026-12-11")


# ===== 시세 =====
def parse_daily(raw) -> pd.DataFrame:
    r = raw["chart"]["result"][0]
    off = pd.to_timedelta(r["meta"]["gmtoffset"], unit="s")
    ts = (pd.to_datetime(r["timestamp"], unit="s") + off).normalize()
    q = r["indicators"]["quote"][0]
    df = pd.DataFrame({k: q[k] for k in ("open", "high", "low", "close")}, index=ts, dtype=float).dropna()
    df = df[(df > 0).all(axis=1)]
    return df[~df.index.duplicated(keep="last")]


def fetch_daily(symbol: str) -> pd.DataFrame:
    p1 = int(datetime(2000, 1, 1, tzinfo=timezone.utc).timestamp())
    p2 = int(datetime(2026, 12, 12, tzinfo=timezone.utc).timestamp())
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol)}"
           f"?period1={p1}&period2={p2}&interval=1d")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as res:
        return parse_daily(json.load(res))


def load_prices(fetch: bool) -> dict[str, pd.DataFrame]:
    PRICES.mkdir(parents=True, exist_ok=True)
    out = {}
    for sym in SYMBOLS:
        path = PRICES / f"{sym.replace('^', '').replace('.', '_')}.csv"
        if fetch or not path.exists():
            fetch_daily(sym).to_csv(path, index_label="date")
        df = pd.read_csv(path, index_col="date", parse_dates=True)
        out[sym] = df[df.index <= END]
    return out


# ===== 지표 =====
def breakout(df, n: int = 11) -> pd.Series:
    return df.close > df.high.shift(1).rolling(n).max()


def breakdown(df, n: int = 11) -> pd.Series:
    return df.close < df.low.shift(1).rolling(n).min()


def adx(df, n: int = 8) -> pd.Series:
    """Wilder ADX."""
    h, l, c = df.high, df.low, df.close
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    up, dn = h.diff(), -l.diff()
    pdm = up.where((up > dn) & (up > 0), 0.0)
    ndm = dn.where((dn > up) & (dn > 0), 0.0)
    rma = lambda s: s.ewm(alpha=1 / n, adjust=False).mean()
    atr = rma(tr)
    pdi, ndi = 100 * rma(pdm) / atr, 100 * rma(ndm) / atr
    dx = (100 * (pdi - ndi).abs() / (pdi + ndi)).fillna(0)
    return rma(dx)


def paunch_turn(a: pd.Series) -> pd.Series:
    """직전에 오르거나 같았던 ADX가 오늘 내려간 날."""
    return (a < a.shift(1)) & (a.shift(1) >= a.shift(2))


def weekly_drop_events(df) -> list[pd.Timestamp]:
    """주간 종가가 13주 전보다 10% 이상 낮고 직전 13주에 같은 조건이 없던 주의 마지막 거래일."""
    wk = df.close.resample("W-FRI").last().dropna()
    last_day = df.index.to_series().resample("W-FRI").last().reindex(wk.index)
    cond = (wk / wk.shift(13) - 1) <= -0.10
    prior = cond.astype(float).shift(1).rolling(13, min_periods=1).max().fillna(0).astype(bool)
    return [last_day[w] for w in wk.index[(cond & ~prior).to_numpy()]]


def seasonal_mean(close: pd.Series, when: pd.Timestamp, years: int = 20,
                  min_years: int = 10, horizon: int = 21) -> float:
    """when 이전 해들의 같은 달·일부터 horizon 거래일 로그수익률 평균. 해 수가 모자라면 NaN."""
    idx, vals, out = close.index, close.to_numpy(), []
    for y in range(when.year - years, when.year):
        d = pd.Timestamp(y, when.month, 1) + pd.Timedelta(days=when.day - 1)
        k = idx.searchsorted(d)
        if k + horizon >= len(idx) or (idx[k] - d).days > 10 or idx[k + horizon] >= when:
            continue
        out.append(float(np.log(vals[k + horizon] / vals[k])))
    return float(np.mean(out)) if len(out) >= min_years else float("nan")
```

- [ ] **Step 4: 통과 확인** — `python -m pytest method/larry_chain -q` → `5 passed`
- [ ] **Step 5: Commit** — `git add method/larry_chain` / `git commit -m "래리식 순서 지표: 급락·계절·8봉 ADX 전환·11일 돌파"`

---

### Task 2: 전략 시뮬레이션과 부트스트랩 (`backtest.py`)

- [ ] **Step 1: 테스트 작성** — `method/larry_chain/tests/test_backtest.py`

```python
import numpy as np
import pandas as pd
import backtest as bt
from test_rules import frame


def test_ret_cost():
    assert abs(bt.trade_ret(100, 110) - (110 * 0.999 / (100 * 1.001) - 1)) < 1e-12


def test_s0_holds_63_days():
    df = frame(np.arange(100, 300, dtype=float))
    r = bt.run_s0(df, 10)
    assert r["entered"] and r["hold"] == 63
    assert abs(r["ret"] - bt.trade_ret(df.open.iat[11], df.close.iat[73])) < 1e-12


def test_chain_enters_on_breakout_and_exits_on_breakdown():
    close = [10.0] * 20 + [12.0] + [12.5] * 5 + [9.0] + [9.0] * 80
    df = frame(close)
    feats = bt.features(df)
    r = bt.run_chain(df, 15, feats, season=False, paunch=False, breakout=True)
    assert r["entered"] and r["entry_i"] == 21  # 20번째 날 돌파 → 다음 날 시가
    assert r["exit_i"] == 27  # 26번째 날 이탈 → 다음 날 시가
    none = bt.run_chain(frame([10.0] * 120), 15, bt.features(frame([10.0] * 120)),
                        season=False, paunch=False, breakout=True)
    assert not none["entered"] and none["ret"] == 0.0


def test_bootstrap_constant():
    lo, hi = bt.bootstrap(np.full(30, 0.02), n=200)
    assert abs(lo - 0.02) < 1e-12 and abs(hi - 0.02) < 1e-12
```

- [ ] **Step 2: 실패 확인** — `No module named 'backtest'`

- [ ] **Step 3: 구현** — `method/larry_chain/backtest.py`

```python
"""급락 사건별 S0~S4 전략 시뮬레이션과 부트스트랩 판정."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

import rules

COST, WATCH, HOLD = 0.001, 63, 126
START = pd.Timestamp("2012-01-02")
SEEN_END = pd.Timestamp("2026-08-21")
STRATS = {"S1": dict(season=True, paunch=True, breakout=True),
          "S2": dict(season=False, paunch=True, breakout=True),
          "S3": dict(season=True, paunch=False, breakout=True),
          "S4": dict(season=True, paunch=True, breakout=False)}


# ===== 거래 =====
def trade_ret(entry_px: float, exit_px: float) -> float:
    return exit_px * (1 - COST) / (entry_px * (1 + COST)) - 1


def features(df) -> dict:
    return dict(bo=rules.breakout(df).to_numpy(), bd=rules.breakdown(df).to_numpy(),
                turn=rules.paunch_turn(rules.adx(df)).to_numpy(), season={})


def season_ok(df, feats, t: int) -> bool:
    cache = feats["season"]
    if t not in cache:
        cache[t] = rules.seasonal_mean(df.close, df.index[t])
    return bool(cache[t] > 0)  # NaN 이면 False


def _hold(df, i: int, bd) -> dict:
    o = df.open.iat[i]; n = len(df)
    for u in range(i, n):
        if bd[u] and u + 1 < n:
            j, px = u + 1, df.open.iat[u + 1]; break
        if u - i + 1 >= HOLD:
            j, px = u, df.close.iat[u]; break
    else:
        j, px = n - 1, df.close.iat[n - 1]
    return dict(entered=True, entry_i=i, exit_i=j, ret=trade_ret(o, px), hold=j - i + 1,
                mdd=float(df.low.iloc[i:j + 1].min() / o - 1), open_end=(j == n - 1))


def run_s0(df, e: int) -> dict:
    i, j = e + 1, e + WATCH
    o = df.open.iat[i]
    return dict(entered=True, entry_i=i, exit_i=j, ret=trade_ret(o, df.close.iat[j]), hold=WATCH,
                mdd=float(df.low.iloc[i:j + 1].min() / o - 1), open_end=False)


def run_chain(df, e: int, feats, season: bool, paunch: bool, breakout: bool) -> dict:
    seen_turn = False
    for t in range(e + 1, min(e + 1 + WATCH, len(df) - 1)):
        seen_turn |= bool(feats["turn"][t])
        if paunch and not seen_turn:
            continue
        if breakout and not feats["bo"][t]:
            continue
        if season and not season_ok(df, feats, t):
            continue
        return _hold(df, t + 1, feats["bd"])
    return dict(entered=False, entry_i=None, exit_i=None, ret=0.0, hold=0, mdd=0.0, open_end=False)


# ===== 집계 =====
def bootstrap(x, n: int = 10000, seed: int = 20261216):
    x = np.asarray(x, float)
    rng = np.random.default_rng(seed)
    means = x[rng.integers(0, len(x), (n, len(x)))].mean(axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def summarize(events: list[dict]) -> dict:
    out = dict(n=len(events))
    for s in ["S0", *STRATS]:
        rs = [e[s] for e in events]; ent = [r for r in rs if r["entered"]]
        out[s] = dict(mean=float(np.mean([r["ret"] for r in rs])) if rs else None,
                      entry_rate=len(ent) / len(rs) if rs else None,
                      win_rate=float(np.mean([r["ret"] > 0 for r in ent])) if ent else None,
                      mdd=float(np.mean([r["mdd"] for r in ent])) if ent else None,
                      hold=float(np.mean([r["hold"] for r in ent])) if ent else None)
    return out


def diffs(events: list[dict]) -> dict:
    out = {}
    for a, b in [("S1", "S0"), ("S1", "S2"), ("S1", "S3"), ("S1", "S4")]:
        d = [e[a]["ret"] - e[b]["ret"] for e in events]
        if len(d) < 2:
            out[f"{a}-{b}"] = None; continue
        lo, hi = bootstrap(d)
        out[f"{a}-{b}"] = dict(mean=float(np.mean(d)), lo=lo, hi=hi)
    return out


def collect(prices: dict) -> list[dict]:
    events = []
    for sym, df in prices.items():
        feats = features(df)
        pos = {d: i for i, d in enumerate(df.index)}
        for d in rules.weekly_drop_events(df):
            e = pos[d]
            if d < START or e + WATCH >= len(df):
                continue
            ev = dict(symbol=sym, market=rules.SYMBOLS[sym], date=d.date().isoformat(),
                      seen=bool(d <= SEEN_END), S0=run_s0(df, e))
            for s, kw in STRATS.items():
                ev[s] = run_chain(df, e, feats, **kw)
            events.append(ev)
    return events


def run(fetch: bool):
    events = collect(rules.load_prices(fetch))
    sel = lambda f: [e for e in events if f(e)]
    groups = {"전체": events, "미국": sel(lambda e: e["market"] == "미국"),
              "한국": sel(lambda e: e["market"] == "한국"),
              "2012-2018": sel(lambda e: e["date"] < "2019-01-01"),
              "2019-2026": sel(lambda e: e["date"] >= "2019-01-01"),
              "처음 보는 구간": sel(lambda e: not e["seen"])}
    groups.update({s: sel(lambda e, s=s: e["symbol"] == s) for s in rules.SYMBOLS})
    result = dict(groups={k: dict(summary=summarize(v), diffs=diffs(v)) for k, v in groups.items()},
                  events=[{k: (v if not isinstance(v, dict) else
                               {k2: v2 for k2, v2 in v.items() if k2 in ("entered", "ret", "hold", "mdd", "open_end")})
                           for k, v in e.items()} for e in events])
    d = result["groups"]["전체"]["diffs"]["S1-S0"]
    result["success"] = bool(d is not None and d["lo"] > 0)
    dest = Path(__file__).resolve().parent / "results.json"
    dest.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for k in ("전체", "미국", "한국"):
        g = result["groups"][k]
        print(k, g["summary"]["n"], {s: round(g["summary"][s]["mean"] * 100, 2) for s in ["S0", *STRATS]},
              {p: None if v is None else [round(v[x] * 100, 2) for x in ("mean", "lo", "hi")]
               for p, v in g["diffs"].items()})
    print("성공", result["success"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--fetch", action="store_true")
    run(cli.parse_args().fetch)
```

- [ ] **Step 4: 통과 확인** — `python -m pytest method/larry_chain -q` → `9 passed`
- [ ] **Step 5: Commit** — `git commit -m "래리식 순서 S0~S4 사건별 시뮬레이션과 부트스트랩"`

---

### Task 3: 실행

- [ ] **Step 1:** `python method/larry_chain/backtest.py --fetch` — 전체·미국·한국 줄과 성공 여부. 각 CSV의 첫 날짜가 2000년 무렵(TLT 2002)인지 확인하고 아니면 멈춘다.
- [ ] **Step 2:** 숫자를 보고 규칙을 바꾸지 않는다. `git add method/larry_chain/results.json` 커밋.

### Task 4: 교차검토와 보고서

- [ ] **Step 1:** REA CLI 확인(`Get-Command rea`). 없으면 미사용 명시.
- [ ] **Step 2:** Agent(general-purpose)에게 비식별 문제(규칙·판정·수치만, 래리·종목명 없음)로 설계 결함·누설·결론 범위 검토 요청.
- [ ] **Step 3:** `method/larry_chain/report.md` 작성: 규칙표, 그룹별 평균·진입률·승률·낙폭·보유일, 차이와 신뢰구간, 대상별 표, 처음 보는 구간, 결론, 교차검토, 한계. 숫자는 results.json 그대로.
- [ ] **Step 4:** 커밋.
