"""참고 채점: 처음 보는 2020년 다우 Natural Cycle 그림 1장 (chart1.jpg).

그림이 1장이라 정식 판정(3장 이상)이 아니다. 동결된 candidates·score 를 그대로 쓰고,
위약 51개 중 순위만 보고한다 (계획 Task 10 과 같은 방식).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import candidates as cd  # noqa: E402
import natural  # noqa: E402
import score as sc  # noqa: E402

ROOT = HERE.parents[1]
IMG = ROOT / ".research" / "larry_unseen" / "extra" / "chart1.jpg"
YEAR = 2020
# 월 격자선 x (그림의 옅은 회색 세로선). 2019-12 ~ 2021-01 각 달 첫 거래일
GRID = [23, 63.5, 104, 140, 182, 222.5, 261, 303, 345, 385, 425.5, 467.5, 508, 552]
MONTHS = pd.period_range("2019-12", "2021-01", freq="M")


# ===== 측정 =====
def red_columns(path: Path) -> np.ndarray:
    a = np.asarray(Image.open(path).convert("RGB")).astype(int)
    mask = (a[:, :, 0] > 180) & (a[:, :, 1] < 90) & (a[:, :, 2] < 90)
    h = mask.shape[0]
    cols = np.full(mask.shape[1], np.nan)
    for x in range(mask.shape[1]):
        rows = np.flatnonzero(mask[:, x])
        if rows.size:
            cols[x] = h - np.median(rows)
    return cols


def x_of_dates(sessions: pd.DatetimeIndex, dates: pd.DatetimeIndex) -> np.ndarray:
    """x 축은 거래일 간격이다. 거래일 순번 → x 를 월 격자선으로 맞춘 직선으로 바꾼다."""
    firsts = [sessions[sessions.to_period("M") == m][0] for m in MONTHS]
    idx = np.array([sessions.get_loc(d) for d in firsts], float)
    b, a = np.polyfit(idx, GRID, 1)
    resid = np.array(GRID) - (a + b * idx)
    # 비거래일은 앞뒤 거래일 사이 소수 순번
    pos = np.interp(dates.asi8, sessions.asi8, np.arange(len(sessions), dtype=float))
    return a + b * pos, float(np.abs(resid).max()), float(b)


def measure_2020(p: pd.Series) -> tuple[np.ndarray, dict]:
    cols = red_columns(IMG)
    sessions = p.loc["2019-11-01":"2021-02-28"].index
    days = pd.date_range(f"{YEAR}-01-01", f"{YEAR}-12-31")
    xs, worst, px = x_of_dates(sessions, days)
    known = np.flatnonzero(np.isfinite(cols))
    v = np.interp(xs, known, cols[known])
    v[np.abs(xs[:, None] - known[None, :]).min(axis=1) > 2] = np.nan
    # 366일 → 365칸 (natural.aggregate 와 같은 칸 번호)
    cell = pd.Series(v, index=cd.day_bins(days)).groupby(level=0).mean().reindex(range(365))
    info = {"grid_resid_max_px": worst, "px_per_session": px,
            "red_x": [int(known.min()), int(known.max())]}
    return cell.to_numpy(), info


# ===== 채점 =====
def rank(measured: np.ndarray, cand: np.ndarray, detrend: bool) -> dict:
    m = sc.change_corr(measured, cand)
    placebo = [sc.change_corr(measured, s) for s in cd.placebo_shifts(cand, detrend)]
    return {"change": m, "level": sc.level_corr(measured, cand),
            "p": sc.rank_p(m, placebo), "placebo_max": max(placebo),
            "rank": 1 + sum(x >= m for x in placebo)}


def main() -> None:
    p = natural.load(ROOT / ".research")
    y, info = measure_2020(p)
    out = {"image": IMG.name, "year": YEAR, "cells": sc.covered(y), **info,
           "C1": rank(y, cd.c1(p, YEAR), False),
           "C2": rank(y, cd.c2(p, YEAR), True),
           "B1_level": sc.level_corr(y, cd.b1()),
           "C1_C2_change": sc.change_corr(cd.c1(p, YEAR), cd.c2(p, YEAR))}
    (HERE / "reference-2020.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    np.save(ROOT / ".research" / "larry_unseen" / "work" / "measured-2020.npy", y)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
