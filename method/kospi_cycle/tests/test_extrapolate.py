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
