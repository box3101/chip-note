import numpy as np
import pandas as pd
import extrapolate as ex


def test_sine_recovers_period_and_extrapolates():
    t = np.arange(60, dtype=float)
    f = lambda t: 2 + 0.1 * t + np.sin(2 * np.pi * t / 13)
    pred, chosen = ex.sine_extrapolate(f(t), 12, k=1)
    assert chosen == [13]
    assert np.abs(pred - f(np.arange(60, 72, dtype=float))).max() < 1e-8


def test_sine_period_limit():
    assert ex.allowed_periods(30) == [6, 8, 10, 13, 17, 20]
    assert max(ex.allowed_periods(50)) == 26


def test_ar_constant_and_flat():
    y = np.full(40, 5.0)
    assert np.allclose(ex.ar_extrapolate(y, 6), 5.0)
    assert ex.flat_extrapolate(np.array([1.0, 3.0]), 4).tolist() == [3.0] * 4


def test_anchor_monday():
    assert ex.anchor(2026, 11, 1) == pd.Timestamp("2026-11-02")
    assert ex.anchor(2025, 11, 1) == pd.Timestamp("2025-11-03")


def test_seasonal_path_mean_of_years():
    idx = pd.date_range("2010-01-04", "2026-03-30", freq="W-MON")
    s = pd.Series(np.exp(np.arange(len(idx)) * np.log(1.01)), index=idx)
    path, used = ex.seasonal_path(s, [2020, 2021, 2022], 11, 1, weeks=5)
    assert used == 3
    assert np.allclose(path, np.arange(5) * np.log(1.01))


def test_metrics():
    T = np.array([0, 1, 2, 3, 2, 1, 0, 1, 2, 3, 4, 3], float)
    assert ex.peak_gap(T, T) == 0
    assert ex.direction_hits(T, T) == 11
    assert ex.affine_rmse(2 * T + 5, T) < 1e-9
    assert abs(ex.affine_rmse(-T, T) - T.std()) < 1e-12  # b>=0 제약
    assert abs(ex.affine_rmse(np.ones(12), T) - T.std()) < 1e-12


def test_judge_requires_all_three():
    T = np.array([0, 1, 2, 3, 2, 1, 0, 1, 2, 3, 4, 3], float)
    ok = ex.judge(T, T, base_rmse=T.std())
    assert ok["passed"] is True
    bad = ex.judge(T, T, base_rmse=0.0)  # 비교 기준보다 낫지 않음
    assert bad["passed"] is False


def test_null_rate_bounds_and_determinism():
    T = np.sin(np.linspace(0, 3, 12))
    r1 = ex.null_rate_sine(T, n=50, sims=30, seed=1, detrend_input=False)
    r2 = ex.null_rate_sine(T, n=50, sims=30, seed=1, detrend_input=False)
    assert r1 == r2 and 0.0 <= r1 <= 1.0
    r3 = ex.null_rate_seasonal(T, years=5, base_rmse=T.std(), sims=30, seed=1)
    assert 0.0 <= r3 <= 1.0
