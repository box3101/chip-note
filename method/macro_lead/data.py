"""야후 일봉 수집 (2004-01-02 ~ 2026-12-11). `.research/macro_lead/`에 캐시한다."""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / ".research" / "macro_lead"
START, END = "2004-01-02", "2026-12-11"
SYMBOLS = {"RATE": "^TNX", "GOLD": "GC=F", "KRW": "KRW=X", "DXY": "DX-Y.NYB",
           "OIL": "CL=F", "KOSPI": "^KS11"}


def fetch(sym: str) -> pd.DataFrame:
    p1 = int(pd.Timestamp(START).timestamp())
    p2 = int((pd.Timestamp(END) + pd.Timedelta(days=2)).timestamp())
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}"
           f"?period1={p1}&period2={p2}&interval=1d")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    r = json.load(urllib.request.urlopen(req, timeout=60))["chart"]["result"][0]
    tz = r["meta"]["exchangeTimezoneName"]
    q = r["indicators"]["quote"][0]
    # 거래소 시간대(서머타임 포함)로 현지 날짜를 만든다
    dates = (pd.to_datetime(r["timestamp"], unit="s", utc=True)
             .tz_convert(tz).tz_localize(None).normalize())
    df = pd.DataFrame({"open": q["open"], "close": q["close"]}, index=dates)
    # 0 이하·결측 제외
    df = df[(df.open > 0) & (df.close > 0)].dropna()
    df = df[~df.index.duplicated(keep="last")].loc[START:END]
    df.index.name = "date"
    return df


def load(key: str) -> pd.DataFrame:
    sym = SYMBOLS[key]
    path = CACHE / f"{key}.csv"
    if not path.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        fetch(sym).to_csv(path)
        time.sleep(1)
    return pd.read_csv(path, index_col="date", parse_dates=["date"])


if __name__ == "__main__":
    for k in SYMBOLS:
        d = load(k)
        print(k, len(d), d.index.min().date(), d.index.max().date(), round(d.close.iloc[-1], 2))
