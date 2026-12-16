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


def test_rank_p_exact_alpha():
    placebo = list(np.linspace(0.0, 1.0, 51))
    # 위약 51개 중 49개만 넘으면 p = 3/52 > 0.025 → 불통과
    m49 = (placebo[48] + placebo[49]) / 2
    p = sc.rank_p(m49, placebo)
    assert abs(p - 3 / 52) < 1e-12 and not (p <= sc.ALPHA)
    # 전부 넘으면 p = 1/52 <= 0.025
    assert abs(sc.rank_p(2.0, placebo) - 1 / 52) < 1e-12
    assert sc.rank_p(2.0, placebo) <= sc.ALPHA


def test_verdict_keys():
    t = np.linspace(0, 12, 365)
    v = sc.verdict([np.sin(t)], [np.sin(t)])
    assert set(v) == {"m", "p", "placebo_max", "placebo", "pass"}
