"""판정 계산. 스펙 5절 그대로. (동결 대상)"""
from __future__ import annotations

import numpy as np

from candidates import placebo_shifts

LAG = 5
ALPHA = 0.05 / 2  # 후보 2개 본페로니
MIN_CELLS = 180


def normalize(y: np.ndarray) -> np.ndarray:
    y = np.asarray(y, float)
    lo, hi = np.nanmin(y), np.nanmax(y)
    return (y - lo) / (hi - lo) * 100 if hi > lo else np.zeros_like(y)


def corr(a: np.ndarray, b: np.ndarray) -> float:
    """피어슨 r. 어느 한쪽 분산이 0이면 0으로 정의한다."""
    a = a - a.mean()
    b = b - b.mean()
    den = np.sqrt((a * a).sum() * (b * b).sum())
    return 0.0 if den == 0 else float((a * b).sum() / den)


def covered(measured: np.ndarray) -> int:
    return int(np.isfinite(measured).sum())


def _mask_cand(measured: np.ndarray, cand: np.ndarray) -> np.ndarray:
    """측정 안 된 칸의 후보 값은 NaN 처리해 정규화에 영향을 주지 않게 한다."""
    c = np.asarray(cand, float).copy()
    c[~np.isfinite(measured)] = np.nan
    return c


def level_corr(measured: np.ndarray, cand: np.ndarray) -> float:
    ok = np.isfinite(measured)
    return corr(normalize(measured)[ok], normalize(_mask_cand(measured, cand))[ok])


def change_corr(measured: np.ndarray, cand: np.ndarray) -> float:
    m = normalize(measured)
    c = normalize(_mask_cand(measured, cand))
    dm = m[LAG:] - m[:-LAG]
    dc = c[LAG:] - c[:-LAG]
    ok = np.isfinite(dm) & np.isfinite(dc)
    return corr(dm[ok], dc[ok])


def rank_p(m: float, placebo) -> float:
    """정확한 순위 p값. m 이 위약 전부보다 클 때만 1/(n+1) 이 된다."""
    pl = np.asarray(placebo, float)
    return float((1 + (pl >= m).sum()) / (len(pl) + 1))


def verdict(targets: list[np.ndarray], cands: list[np.ndarray], detrend: bool = False) -> dict:
    """targets[i] 와 cands[i] 는 같은 그림. 평균 변화 상관 m 과 위약 분포로 판정.

    detrend 는 위약 이동에 추세 제거를 쓸지 (C2 True, C1 False).
    """
    m = float(np.mean([change_corr(t, c) for t, c in zip(targets, cands)]))
    shifted = [placebo_shifts(c, detrend) for c in cands]
    placebo = [float(np.mean([change_corr(t, s[k]) for t, s in zip(targets, shifted)]))
               for k in range(51)]
    p = rank_p(m, placebo)
    return {"m": m, "p": p, "placebo_max": float(max(placebo)), "placebo": placebo,
            "pass": bool(p <= ALPHA and m > 0.0)}
