"""처음 보는 그림 채점용 후보. 그림은 이 파일에 들어오지 않는다. (동결 대상)"""
from __future__ import annotations

import numpy as np
import pandas as pd

import natural  # method/natural.py

DAYS = 365


# ===== 입력 =====
def cut_prices(p: pd.Series, year: int) -> pd.Series:
    """대상 연도 전년 12월 11일 종가까지만 남긴다."""
    return p.loc[: pd.Timestamp(year - 1, 12, 11)]


def day_bins(index: pd.DatetimeIndex) -> np.ndarray:
    """natural.aggregate 와 같은 달력 365칸 번호."""
    return ((index.dayofyear - 1) * DAYS // (365 + index.is_leap_year.astype(int))).to_numpy()


# ===== 후보 =====
def c1(p: pd.Series, year: int) -> np.ndarray:
    """자연주기선 최근 10년: 182일 EMA 대비 비율, 달력 평균, 12차 배음."""
    q = cut_prices(p, year)
    return natural.build(q, q.index.max(), year, "fast", False, "ema182", "linear")


def c2(p: pd.Series, year: int) -> np.ndarray:
    """직전 20개 연도의 '첫 거래일 대비 로그 누적 수익률'을 달력 365칸에서 평균."""
    q = cut_prices(p, year)
    rows = []
    for y in range(year - 20, year):
        s = q[q.index.year == y]
        if len(s) < 200:
            continue
        v = np.log(s / s.iloc[0])
        a = pd.Series(v.to_numpy(), index=day_bins(s.index)).groupby(level=0).mean()
        rows.append(a.reindex(range(DAYS)))
    m = pd.concat(rows, axis=1).mean(axis=1)
    return m.interpolate(limit_direction="both").to_numpy()


# ===== 기준선 =====
def b1() -> np.ndarray:
    return np.arange(DAYS, dtype=float)


def placebo_shifts(y: np.ndarray) -> np.ndarray:
    """1~51주(7일 단위) 원형 이동한 51개 선."""
    return np.stack([np.roll(y, 7 * k) for k in range(1, 52)])
