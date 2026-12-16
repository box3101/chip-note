import numpy as np
import score as sc


def test_normalize_0_100_ignores_nan():
    y = np.array([np.nan, 2.0, 4.0, 6.0])
    n = sc.normalize(y)
    assert np.isnan(n[0])
    np.testing.assert_allclose(n[1:], [0, 50, 100])


def test_corr_of_constant_is_zero():
    assert sc.corr(np.ones(10), np.arange(10.0)) == 0.0


def test_change_corr_identical_is_one():
    t = np.linspace(0, 6, 365)
    y = np.sin(t) + 0.1 * t
    assert abs(sc.change_corr(y, y) - 1) < 1e-12


def test_change_corr_uses_only_measured_cells():
    t = np.linspace(0, 6, 365)
    truth = np.sin(t)
    measured = truth.copy()
    measured[:100] = np.nan
    cand = truth.copy()
    cand[:100] = -999  # 측정 안 된 칸은 결과에 영향 없어야 함
    assert abs(sc.change_corr(measured, cand) - 1) < 1e-12


def test_covered_cells():
    m = np.full(365, np.nan)
    m[:179] = 1.0
    assert sc.covered(m) == 179


def test_verdict_pass_and_fail():
    rng = np.random.default_rng(0)
    t = np.linspace(0, 12, 365)
    targets = [np.sin(t + k) for k in range(4)]
    good = [np.sin(t + k) for k in range(4)]
    v = sc.verdict(targets, good)
    assert v["m"] > 0.99 and v["pass"] is True
    noise = [rng.normal(size=365) for _ in range(4)]
    v2 = sc.verdict(targets, noise)
    assert v2["pass"] is False
    assert len(v2["placebo"]) == 51
