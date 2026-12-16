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
