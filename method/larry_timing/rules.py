"""래리 사이클 선 타이밍 판정 규칙 (스펙 3절). 결과를 보기 전에 동결한다."""
from __future__ import annotations

import numpy as np
import pandas as pd

THRESHOLD = 15.0     # 0~100 정규화 선에서 꼭짓점 확정에 필요한 되돌림
MIN_GAP = 20         # 같은 종류 꼭짓점 최소 간격(평일 수)
COST = 0.001         # 편도 비용
SHIFTS = range(1, 52)  # 위약: 7k 달력일 이동
HIT_TOL = 10         # 적중 허용(거래일)


# ===== 꼭짓점 =====
def _zigzag(v: np.ndarray, thr: float) -> list[tuple[int, str]]:
    """확정된 꼭짓점만 돌려준다. 마지막 미확정 극값은 넣지 않는다."""
    out: list[tuple[int, str]] = []
    hi = lo = 0
    trend = 0
    ext = 0
    for i in range(1, len(v)):
        x = v[i]
        if trend == 0:
            if x > v[hi]:
                hi = i
            if x < v[lo]:
                lo = i
            if v[hi] - v[lo] >= thr:
                if hi > lo:
                    out.append((lo, "L")); trend, ext = 1, hi
                else:
                    out.append((hi, "H")); trend, ext = -1, lo
        elif trend == 1:
            if x > v[ext]:
                ext = i
            elif v[ext] - x >= thr:
                out.append((ext, "H")); trend, ext = -1, i
        else:
            if x < v[ext]:
                ext = i
            elif x - v[ext] >= thr:
                out.append((ext, "L")); trend, ext = 1, i
    return out


def _weekdays(a: pd.Timestamp, b: pd.Timestamp) -> int:
    return int(np.busday_count(a.date(), b.date()))


def pivots(line: pd.Series, thr: float = THRESHOLD, gap: int = MIN_GAP) -> list[tuple[pd.Timestamp, str]]:
    y = line.to_numpy(float)
    lo, hi = y.min(), y.max()
    v = (y - lo) / (hi - lo) * 100 if hi > lo else np.zeros_like(y)
    # 선의 첫 점은 예측된 꺾임이 아니라 그림의 시작이라 꼭짓점에서 뺀다
    pv = [(line.index[i], k, v[i]) for i, k in _zigzag(v, thr) if i > 0]
    # 같은 종류가 gap 평일 안에 다시 나오면 더 극단적인 하나와 번갈아 순서를 남긴다
    changed = True
    while changed:
        changed = False
        for j in range(len(pv) - 2):
            a, b = pv[j], pv[j + 2]
            if _weekdays(a[0], b[0]) < gap:
                keep_a = (a[2] <= b[2]) if a[1] == "L" else (a[2] >= b[2])
                del pv[j + 1]                 # 사이의 반대 꼭짓점
                del pv[j + 1 if keep_a else j]
                changed = True
                break
    return [(d, k) for d, k, _ in pv]


# ===== 매매 =====
def _next_session(sessions: pd.DatetimeIndex, d: pd.Timestamp):
    i = sessions.searchsorted(d, side="right")
    return sessions[i] if i < len(sessions) else None


def trades(pv, open_: pd.Series, close: pd.Series, cost: float = COST,
           start: pd.Timestamp | None = None, end: pd.Timestamp | None = None) -> list[dict]:
    """선 저점 다음 거래일 시가 매수 → 다음 선 고점 다음 거래일 시가 매도.

    start: 이 날짜 이하의 저점은 무시한다(공개일 이전 꺾임 = 미래 정보).
    end: 이 날짜까지만 거래한다. 열린 포지션은 end 이하 마지막 종가로 정리한다.
    """
    if end is not None:
        open_, close = open_.loc[:end], close.loc[:end]
    s = open_.index
    out = []
    holding = None
    for d, k in pv:
        if k == "L" and holding is None:
            if start is not None and d <= start:
                continue
            if d < s[0]:
                continue
            day = _next_session(s, d)
            if day is not None:
                holding = (d, day, float(open_[day]))
        elif k == "H" and holding is not None:
            day = _next_session(s, d)
            if day is None:
                break
            out.append(_close(holding, d, day, float(open_[day]), cost))
            holding = None
    if holding is not None:
        out.append(_close(holding, None, close.index[-1], float(close.iloc[-1]), cost))
    return out


def _close(holding, h, day, price, cost) -> dict:
    low, buy_day, buy = holding
    return {"low": low, "buy_date": buy_day, "buy": buy, "high": h, "sell_date": day,
            "sell": price, "ret": float(np.log(price * (1 - cost) / (buy * (1 + cost))))}


def score(trs: list[dict]) -> float:
    return float(sum(t["ret"] for t in trs))


def score_excess(trs: list[dict], mu: float, sessions: pd.DatetimeIndex) -> float:
    """추세 보정 성과: 거래 로그수익 − mu × 보유 거래일 수. mu 는 그 선 구간의 하루 평균 로그수익."""
    total = 0.0
    for t in trs:
        held = sessions.get_loc(t["sell_date"]) - sessions.get_loc(t["buy_date"])
        total += t["ret"] - mu * held
    return float(total)


# ===== 위약 =====
def shifted(line: pd.Series, k: int) -> pd.Series:
    """처음~끝 직선 추세를 빼고 7k 달력일 원형 이동한 뒤 다시 더한다."""
    gaps = line.index.to_series().diff().dropna()
    assert (gaps == pd.Timedelta("1D")).all(), "shifted 는 하루 간격 선만 받는다"
    y = line.to_numpy(float)
    n = len(y)
    d = (y[-1] - y[0]) * np.arange(n) / (n - 1)
    return pd.Series(np.roll(y - d, 7 * k) + d, index=line.index)


def rank_p(s: float, placebo) -> float:
    pl = np.asarray(placebo, float)
    return float((1 + (pl >= s).sum()) / (len(pl) + 1))


# ===== 보조: 저점 적중률 =====
def swing_lows(close: pd.Series, pct: float = 0.05) -> list[pd.Timestamp]:
    """주간(금) 종가 지그재그 저점 주 → 그 주 일봉 최저 종가 날짜."""
    wk = close.resample("W-FRI").last().dropna()
    lv = np.log(wk.to_numpy())
    out = []
    for i, k in _zigzag(lv, float(np.log(1 + pct))):
        if k == "L":
            end = wk.index[i]
            sub = close.loc[end - pd.Timedelta(days=6): end]
            out.append(sub.idxmin())
    return out


def hit_rate(pv, lows, sessions: pd.DatetimeIndex, tol: int = HIT_TOL) -> tuple[int, int]:
    pos_lows = np.array([sessions.searchsorted(d) for d in lows])
    hits = count = 0
    for d, k in pv:
        if k != "L" or d > sessions[-1] or d < sessions[0]:
            continue
        count += 1
        p = sessions.searchsorted(d)
        hits += int(len(pos_lows) > 0 and np.abs(pos_lows - p).min() <= tol)
    return hits, count
