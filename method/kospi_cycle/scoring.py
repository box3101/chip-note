"""모양 비교용 순수 계산 함수. 입력은 모두 같은 주 간격 배열이다."""
from __future__ import annotations

import numpy as np
import pandas as pd

LEADS = list(range(0, 27)) + [52 * k for k in range(1, 6)]
FORMS = ("raw", "detrend")


def pearson(a, b) -> float:
    a = np.asarray(a, float); b = np.asarray(b, float)
    ok = ~(np.isnan(a) | np.isnan(b))
    if ok.sum() < 8:
        return float("nan")
    a = a[ok] - a[ok].mean(); b = b[ok] - b[ok].mean()
    den = np.sqrt((a * a).sum() * (b * b).sum())
    return float((a * b).sum() / den) if den > 0 else float("nan")


def shift_forward(series, weeks: int):
    """out[t] = series[t - weeks] (weeks주 앞선 입력을 지금 자리에 놓는다)"""
    s = np.asarray(series, float)
    if weeks == 0:
        return s.copy()
    out = np.full_like(s, np.nan)
    out[weeks:] = s[:-weeks]
    return out


def detrend(series, window: int = 52):
    """과거 window주 평균을 뺀다. 미래 값은 쓰지 않는다."""
    s = pd.Series(np.asarray(series, float))
    return (s - s.rolling(window, min_periods=window).mean()).to_numpy()


def turning_points(v, gap: int = 4):
    """양옆 gap주 안의 최고점(+1)·최저점(-1). 양 끝과 결측 구간은 제외."""
    v = np.asarray(v, float); out = []
    for i in range(1, len(v) - 1):
        lo, hi = max(0, i - gap), min(len(v), i + gap + 1)
        w = v[lo:hi]
        if np.isnan(w).any():
            continue
        if v[i] == w.max():
            out.append((i, 1))
        elif v[i] == w.min():
            out.append((i, -1))
    return out


def timing_error(target, cand, gap: int = 4) -> float:
    """정답 변곡점마다 같은 종류 후보 변곡점까지의 최소 거리(주) 평균. 없으면 길이로 벌점."""
    t = turning_points(target, gap); c = turning_points(cand, gap)
    if not t:
        return float("nan")
    errs = []
    for i, k in t:
        same = [abs(i - j) for j, kk in c if kk == k]
        errs.append(min(same) if same else len(target))
    return float(np.mean(errs))


def variants(series):
    """(형태, 선행 주, 변형 배열)을 모두 만든다. 부호 반전은 허용하지 않는다."""
    for form in FORMS:
        base = np.asarray(series, float) if form == "raw" else detrend(series)
        for lead in LEADS:
            yield form, lead, shift_forward(base, lead)


def null_threshold(target_fit, fit_idx, n_series: int, length: int,
                   sets: int = 1000, seed: int = 0, q: float = 0.95):
    """무작위 보행 n_series개를 실제와 같은 격자로 시험했을 때 세트별 최고 r의 q 분위수."""
    rng = np.random.default_rng(seed)
    best = []
    for _ in range(sets):
        top = -1.0
        for _ in range(n_series):
            walk = np.cumsum(rng.standard_normal(length))
            for _, _, v in variants(walk):
                r = pearson(target_fit, v[fit_idx])
                if r == r and r > top:
                    top = r
        best.append(top)
    return float(np.quantile(best, q)), best
