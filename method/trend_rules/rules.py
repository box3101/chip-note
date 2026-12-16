"""추세 규칙 3개와 판정 계산 (설계 2~3절). 결과를 보기 전에 동결한다."""
from __future__ import annotations

import numpy as np
import pandas as pd

COST = 0.0005
ALPHA = 0.05
CONFIRM = ("2015-01-01", "2026-12-11")
REFERENCE = ("2004-11-01", "2014-12-31")  # 200일 준비 기간 뒤


# ===== 규칙 (t일 종가로 정하는 보유 여부 0/1) =====
def t1(close: pd.Series) -> pd.Series:
    sma = close.rolling(200).mean()
    return (close > sma).astype(float)


def t2(close: pd.Series) -> pd.Series:
    return (close.rolling(50).mean() > close.rolling(200).mean()).astype(float)


def t3(close: pd.Series) -> pd.Series:
    hi = close.shift(1).rolling(50).max().to_numpy()
    lo = close.shift(1).rolling(20).min().to_numpy()
    c = close.to_numpy()
    out = np.zeros(len(c))
    state = 0.0
    for i in range(len(c)):
        if state == 0 and np.isfinite(hi[i]) and c[i] > hi[i]:
            state = 1.0
        elif state == 1 and np.isfinite(lo[i]) and c[i] < lo[i]:
            state = 0.0
        out[i] = state
    return pd.Series(out, index=close.index)


RULES = {"T1": t1, "T2": t2, "T3": t3}


# ===== 수익 =====
def interval_returns(open_: pd.Series) -> pd.Series:
    """구간 i = i일 시가 → i+1일 시가 로그 수익. 인덱스는 i일."""
    r = np.log(open_.shift(-1) / open_)
    return r.iloc[:-1]


def positions(open_: pd.Series, sig: pd.Series) -> pd.Series:
    """구간 i의 보유 = i-1일 종가 신호."""
    return sig.reindex(open_.index).shift(1).fillna(0.0).iloc[:-1]


def apply(ret: pd.Series, pos: pd.Series, cost: float = COST, prev: float | None = None) -> pd.Series:
    """보유 × 수익 − 전환 비용.

    prev 가 없으면 원형으로 센다(첫 구간 직전 = 마지막 구간). 진짜 규칙과 가짜 규칙의
    전환 횟수가 모든 밀기에서 똑같아진다. 판정은 이 방식을 쓴다.
    """
    p = np.asarray(pos, float)
    before = p[-1] if prev is None else prev
    change = np.abs(np.diff(np.r_[before, p]))
    return pd.Series(p * np.asarray(ret, float) - cost * change, index=ret.index)


def strategy(open_: pd.Series, sig: pd.Series, cost: float = COST) -> pd.Series:
    return apply(interval_returns(open_), positions(open_, sig), cost, prev=0.0)


# ===== 지표 =====
def mdd(r: pd.Series) -> float:
    eq = np.exp(np.cumsum(np.r_[0.0, np.asarray(r, float)]))
    return float(1 - (eq / np.maximum.accumulate(eq)).min())


def sharpe(r: pd.Series) -> float:
    r = np.asarray(r, float)
    sd = r.std(ddof=1)
    return float(r.mean() / sd * np.sqrt(252)) if sd > 0 else 0.0


# ===== 가짜 규칙 =====
def shifts(n: int) -> np.ndarray:
    """252일 ~ (n−252)일을 고르게 나눈 999개 밀기 값."""
    return np.round(np.linspace(252, n - 252, 999)).astype(int)


def placebo_sharpes(ret: pd.Series, pos: pd.Series, cost: float, ks: np.ndarray) -> np.ndarray:
    return placebo_stats(ret, pos, cost, ks)["sharpe"]


def placebo_stats(ret: pd.Series, pos: pd.Series, cost: float, ks: np.ndarray) -> dict:
    """가짜 규칙들의 샤프(판정), 평균 수익·MDD(참고)."""
    p = np.asarray(pos, float)
    rs = [apply(ret, np.roll(p, k), cost) for k in ks]
    return {"sharpe": np.array([sharpe(r) for r in rs]),
            "mean": np.array([float(np.mean(r)) for r in rs]),
            "mdd": np.array([mdd(r) for r in rs])}


def rank_p(real: float, fake: np.ndarray) -> float:
    return float((1 + (fake >= real).sum()) / (len(fake) + 1))


def holm(pvals, alpha: float = ALPHA) -> list[bool]:
    order = np.argsort(pvals)
    out = [False] * len(pvals)
    for rank, i in enumerate(order):
        if pvals[i] <= alpha / (len(pvals) - rank):
            out[i] = True
        else:
            break
    return out
