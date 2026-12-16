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
    if p.index.min() > pd.Timestamp(year - 11, 1, 1):
        raise ValueError(f"C1 가격 시작일 {p.index.min().date()} 이 {year - 11}-01-01 보다 늦다 (EMA 준비 구간 부족)")
    q = cut_prices(p, year)
    return natural.build(q, q.index.max(), year, "fast", False, "ema182", "linear")


def c2(p: pd.Series, year: int) -> np.ndarray:
    """직전 20개 연도의 '첫 거래일 대비 로그 누적 수익률'을 달력 365칸에서 평균.

    주말이 해마다 다른 칸에 떨어지는 톱니를 막기 위해, 연도별로 달력일 전부를
    앞값 채움(맨 앞은 뒤값 채움 = 0)한 뒤 칸에 평균한다.
    """
    q = cut_prices(p, year)
    rows = []
    for y in range(year - 20, year):
        s = q[q.index.year == y]
        if len(s) < 200 or s.index[0] > pd.Timestamp(y, 1, 7):
            continue
        v = np.log(s / s.iloc[0])
        days = pd.date_range(pd.Timestamp(y, 1, 1), s.index.max(), freq="D")
        v = v.reindex(days).ffill().bfill()
        a = pd.Series(v.to_numpy(), index=day_bins(days)).groupby(level=0).mean()
        rows.append(a.reindex(range(DAYS)))
    if len(rows) != 20:
        raise ValueError(f"C2 연도 수 {len(rows)} != 20")
    m = pd.concat(rows, axis=1).mean(axis=1)
    return m.interpolate(limit_direction="both").to_numpy()


# ===== 기준선 =====
def b1() -> np.ndarray:
    return np.arange(DAYS, dtype=float)


def placebo_shifts(y: np.ndarray, detrend: bool = False) -> np.ndarray:
    """1~51주(7일 단위) 원형 이동한 51개 선.

    C2 는 detrend=True, C1 은 False 로 쓴다. detrend 는 처음~끝 직선 추세를
    빼고 이동한 뒤 다시 더해, 이동 경계에서 생기는 인위적 점프를 없앤다.
    """
    y = np.asarray(y, float)
    if detrend:
        d = (y[-1] - y[0]) * np.arange(len(y)) / (len(y) - 1)
        r = y - d
        return np.stack([np.roll(r, 7 * k) + d for k in range(1, 52)])
    return np.stack([np.roll(y, 7 * k) for k in range(1, 52)])
