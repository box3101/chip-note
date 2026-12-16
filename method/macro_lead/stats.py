"""거시 신호 → 코스피 다음 수익 판정 계산 (스펙 3~4절). 결과를 보기 전에 동결한다."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import norm

LOOKBACKS = (4, 13, 26)
HORIZONS = (4, 13)
ASSETS = ("RATE", "GOLD", "KRW", "DXY", "OIL")
PICK_T = 2.0
ALPHA = 0.05
SELECT = ("2004-01-01", "2014-12-31")
CONFIRM = ("2015-01-01", "2026-12-11")


# ===== 자료 =====
def weekly(close: pd.Series) -> pd.Series:
    return close.resample("W-FRI").last().dropna()


def signal(wk: pd.Series, lookback: int, asset: str) -> pd.Series:
    """금리는 차이(퍼센트포인트), 나머지는 로그 변화."""
    if asset == "RATE":
        return wk - wk.shift(lookback)
    return np.log(wk / wk.shift(lookback))


def target(kospi_open: pd.Series, fridays: pd.DatetimeIndex, horizon: int,
           with_exit: bool = False):
    """금요일 다음 코스피 거래일 시가 진입 → 진입일 + 7H일 이후 첫 거래일 시가 청산 (로그).

    with_exit=True 이면 (수익, 청산일) 을 돌려준다. 구간 자르기는 청산일로 한다.
    """
    ses = kospi_open.index
    out = np.full(len(fridays), np.nan)
    ex = pd.Series(pd.NaT, index=fridays)
    for i, f in enumerate(fridays):
        a = ses.searchsorted(f, side="right")
        if a >= len(ses):
            continue
        b = ses.searchsorted(ses[a] + pd.Timedelta(days=7 * horizon), side="left")
        if b >= len(ses):
            continue
        out[i] = np.log(kospi_open.iloc[b] / kospi_open.iloc[a])
        ex.iloc[i] = ses[b]
    y = pd.Series(out, index=fridays)
    return (y, ex) if with_exit else y


def hodrick_x(x: pd.Series, horizon: int) -> pd.Series:
    """Hodrick(1992) 1B: H주 앞 수익 대신 1주 수익을 최근 H주 신호 합에 회귀한다.

    겹치는 H주 수익 + Newey-West 는 이 표본 크기에서 가짜 통과가 7~10% 로 커서 바꿨다.
    """
    return x.rolling(horizon).sum()


# ===== 검정 =====
# 판정은 hodrick_x(신호, H) 와 1주 수익으로 nw_t(lag=0, 이분산 강건) 을 쓴다.
# 기준 분포는 정규 근사.
def nw_t(x, y, lag: int):
    """OLS y=a+bx 의 기울기, Newey-West(Bartlett) t, 피어슨 r, 표본 수."""
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    n = len(x)
    xc = x - x.mean()
    b = (xc * (y - y.mean())).sum() / (xc * xc).sum()
    e = (y - y.mean()) - b * xc
    u = xc * e
    s = (u * u).sum()
    for j in range(1, lag + 1):
        w = 1 - j / (lag + 1)
        s += 2 * w * (u[j:] * u[:-j]).sum()
    se = np.sqrt(s) / (xc * xc).sum()
    r = float(np.corrcoef(x, y)[0, 1])
    return float(b), float(b / se), r, n


def one_sided_p(t: float, sign: int) -> float:
    return float(norm.sf(sign * t))


def holm(pvals, alpha: float = ALPHA) -> list[bool]:
    k = len(pvals)
    order = np.argsort(pvals)
    out = [False] * k
    for rank, i in enumerate(order):
        if pvals[i] <= alpha / (k - rank):
            out[i] = True
        else:
            break
    return out
