"""스윙 규칙 3개와 판정 계산 (설계 2~3절). 결과를 보기 전에 동결한다."""
from __future__ import annotations

import numpy as np
import pandas as pd

MIN_HOLD, MAX_HOLD = 5, 65
COST = 0.001  # 매매 한 번(왕복), 보고용
ALPHA = 0.05
MIN_TRADES = 10
CONFIRM = ("2015-01-01", "2026-12-11")
REFERENCE = ("2004-11-01", "2014-12-31")


# ===== 지표 =====
def pct_r(df: pd.DataFrame, n: int = 10) -> pd.Series:
    """래리 %R: (n일 최고가 − 종가) / (n일 최고가 − n일 최저가) × (−100)."""
    hh = df.high.rolling(n).max()
    ll = df.low.rolling(n).min()
    rng = hh - ll
    r = (hh - df.close) / rng.where(rng > 0) * -100
    return r.where(~((rng == 0) & hh.notna()), -50.0)


# ===== 보유 열 =====
def hold(entry, exit_, min_hold: int = MIN_HOLD, max_hold: int = MAX_HOLD) -> np.ndarray:
    """t일 종가 신호 → t+1일 시가 매매. 돌려주는 값은 구간(i일 시가 → i+1일 시가)별 보유 0/1."""
    entry = np.asarray(entry, bool)
    exit_ = np.asarray(exit_, bool)
    n = len(entry)
    pos = np.zeros(n - 1)
    e = None
    for t in range(n - 1):
        if e is None:
            if entry[t]:
                e = t + 1
        else:
            held = t + 1 - e  # t+1일 시가에 팔면 보유한 구간 수
            if held >= max_hold or (held >= min_hold and exit_[t]):
                pos[e:t + 1] = 1
                e = None  # 판 날(t+1) 종가부터 다시 매수 신호를 본다
    if e is not None:
        pos[e:] = 1
    return pos


def positions(df: pd.DataFrame, name: str) -> np.ndarray:
    c = df.close
    if name == "S1":
        r = pct_r(df, 10)
        entry = (c > c.rolling(200).mean()) & (r <= -90)
        return hold(entry.fillna(False), (r >= -20).fillna(False))
    if name == "S2":
        entry = c > c.shift(1).rolling(20).max()
        exit_ = c < c.shift(1).rolling(10).min()
        return hold(entry.fillna(False), exit_.fillna(False))
    if name == "S3":
        entry = c <= c.rolling(20).max() * 0.9
        return hold(entry.fillna(False), np.zeros(len(c), bool), 20, 20)
    raise ValueError(name)


RULES = ("S1", "S2", "S3")


# ===== 판정 지표 =====
def trades(pos) -> int:
    """원형으로 센 현금→보유 전환 수."""
    p = np.asarray(pos, float)
    return int(((p == 1) & (np.roll(p, 1) == 0)).sum())


def excess_per_trade(ret, pos) -> float:
    r = np.asarray(ret, float)
    p = np.asarray(pos, float)
    k = trades(p)
    return float((p * (r - r.mean())).sum() / k) if k else float("nan")


def stat(ret, pos) -> float:
    """판정 지표: 보유 구간 초과 수익 합을 그 제곱합의 제곱근으로 나눈 값(스튜던트화).

    보유 구간의 변동성이 가짜 규칙과 다를 때(하락 뒤 변동성 확대) 생기는 치우침을 줄인다.
    매매가 없으면 NaN.
    """
    r = np.asarray(ret, float)
    p = np.asarray(pos, float)
    x = r - r.mean()
    den = np.sqrt((p * x * x).sum())
    return float((p * x).sum() / den) if trades(p) and den > 0 else float("nan")


def shifts(n: int) -> np.ndarray:
    return np.round(np.linspace(252, n - 252, 999)).astype(int)


def placebo(ret, pos, ks) -> np.ndarray:
    p = np.asarray(pos, float)
    return np.array([stat(ret, np.roll(p, k)) for k in ks])


def rank_p(real: float, fake: np.ndarray) -> float:
    """매매가 없어 지표가 NaN 이면 p = 1."""
    if not np.isfinite(real):
        return 1.0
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
