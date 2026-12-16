"""코스피 일봉 시가·고가·저가·종가 (2004-01-02 ~ 2026-12-11). `.research/swing_rules/`에 캐시."""
from __future__ import annotations

import json
import urllib.request
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / ".research" / "swing_rules" / "KOSPI.csv"
START, END = "2004-01-02", "2026-12-11"


def fetch() -> pd.DataFrame:
    p1 = int(pd.Timestamp(START).timestamp())
    p2 = int((pd.Timestamp(END) + pd.Timedelta(days=2)).timestamp())
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/%5EKS11"
           f"?period1={p1}&period2={p2}&interval=1d")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    r = json.load(urllib.request.urlopen(req, timeout=60))["chart"]["result"][0]
    q = r["indicators"]["quote"][0]
    dates = (pd.to_datetime(r["timestamp"], unit="s", utc=True)
             .tz_convert(r["meta"]["exchangeTimezoneName"]).tz_localize(None).normalize())
    df = pd.DataFrame({k: q[k] for k in ("open", "high", "low", "close")}, index=dates)
    df = df[(df > 0).all(axis=1)].dropna()
    df = df[~df.index.duplicated(keep="last")].loc[START:END]
    df.index.name = "date"
    return df


def load() -> pd.DataFrame:
    if not PATH.exists():
        PATH.parent.mkdir(parents=True, exist_ok=True)
        fetch().to_csv(PATH)
    return pd.read_csv(PATH, index_col="date", parse_dates=["date"])


if __name__ == "__main__":
    d = load()
    print(len(d), d.index.min().date(), d.index.max().date())
