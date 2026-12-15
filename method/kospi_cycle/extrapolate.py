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
