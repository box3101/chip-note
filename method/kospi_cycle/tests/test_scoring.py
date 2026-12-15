import numpy as np
import scoring


def test_pearson_identical_and_nan():
    a = np.arange(10, dtype=float)
    assert scoring.pearson(a, a) == 1.0
    b = a.copy(); b[3] = np.nan
    assert abs(scoring.pearson(a, b) - 1.0) < 1e-12
    assert np.isnan(scoring.pearson(a[:5], a[:5]))  # 8점 미만


def test_shift_forward():
    s = np.array([1, 2, 3, 4, 5], float)
    out = scoring.shift_forward(s, 2)
    assert np.isnan(out[:2]).all()
    assert out[2:].tolist() == [1, 2, 3]
    assert scoring.shift_forward(s, 0).tolist() == s.tolist()


def test_detrend_uses_past_window_only():
    s = np.arange(60, dtype=float)
    out = scoring.detrend(s, window=52)
    assert np.isnan(out[:51]).all()
    # 51번째 값: 51 - mean(0..51) = 51 - 25.5
    assert out[51] == 25.5


def test_turning_points_and_timing_error():
    t = np.sin(np.linspace(0, 4 * np.pi, 60))
    pts = scoring.turning_points(t, gap=4)
    kinds = [k for _, k in pts]
    assert kinds == [1, -1, 1, -1]
    shifted = scoring.shift_forward(t, 2)
    assert scoring.timing_error(t, shifted, gap=4) == 2.0


def test_null_threshold_deterministic_and_bounded():
    rng = np.random.default_rng(1)
    length = 400
    fit_idx = np.arange(300, 348)
    target = np.cumsum(rng.standard_normal(48))
    q1, best1 = scoring.null_threshold(target, fit_idx, n_series=3, length=length, sets=20, seed=7)
    q2, _ = scoring.null_threshold(target, fit_idx, n_series=3, length=length, sets=20, seed=7)
    assert q1 == q2
    assert len(best1) == 20
    assert -1.0 <= q1 <= 1.0
