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
    # 서머타임 차이(±1시간)로 일요일 밤이 되는 경우를 막기 위해 12시간 더한 뒤 월요일로 내림
    ts = pd.to_datetime(r["timestamp"], unit="s") + off + pd.Timedelta(hours=12)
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
