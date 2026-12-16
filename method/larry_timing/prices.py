"""야후 일봉 시가·종가. 거래소 현지 날짜로 저장한다."""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / ".research" / "larry_timing" / "prices"
SYMBOLS = ["^DJI", "^GSPC", "NVDA", "^KS11"]
START, END = "2019-01-01", "2026-12-11"


def fetch(sym: str) -> pd.DataFrame:
    p1 = int(pd.Timestamp(START).timestamp())
    p2 = int((pd.Timestamp(END) + pd.Timedelta(days=2)).timestamp())
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}"
           f"?period1={p1}&period2={p2}&interval=1d")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    r = json.load(urllib.request.urlopen(req, timeout=60))["chart"]["result"][0]
    off = r["meta"]["gmtoffset"]
    q = r["indicators"]["quote"][0]
    dates = pd.to_datetime([t + off for t in r["timestamp"]], unit="s").normalize()
    df = pd.DataFrame({"open": q["open"], "close": q["close"]}, index=dates)
    df = df[(df.open > 0) & (df.close > 0)].dropna()
    df = df[~df.index.duplicated(keep="last")].loc[:END]
    df.index.name = "date"
    return df


def load(sym: str) -> pd.DataFrame:
    path = CACHE / f"{sym.strip('^')}.csv"
    if not path.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        fetch(sym).to_csv(path)
        time.sleep(1)
    return pd.read_csv(path, index_col="date", parse_dates=["date"])


if __name__ == "__main__":
    import urllib.parse  # noqa: F401
    for s in SYMBOLS:
        d = load(s)
        print(s, len(d), d.index.min().date(), d.index.max().date(), d.close.iloc[-1])
