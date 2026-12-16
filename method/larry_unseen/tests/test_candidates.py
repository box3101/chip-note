import numpy as np
import pandas as pd
import candidates as cd


def fake_prices(start="1990-01-01", end="2023-06-30", seed=0):
    idx = pd.bdate_range(start, end)
    rng = np.random.default_rng(seed)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.01, len(idx)))), index=idx)


def test_cut_is_prior_december_11():
    p = fake_prices()
    q = cd.cut_prices(p, 2020)
    assert q.index.max() <= pd.Timestamp("2019-12-11")
    assert q.index.max() >= pd.Timestamp("2019-12-05")


def test_candidates_ignore_future_prices():
    p = fake_prices()
    changed = p.copy()
    changed.loc["2019-12-12":] *= 3.0  # 기준일 뒤만 바꾼다
    for fn in (cd.c1, cd.c2):
        a, b = fn(p, 2020), fn(changed, 2020)
        assert a.shape == (365,)
        np.testing.assert_allclose(a, b)


def test_c2_uses_exactly_20_prior_years():
    p = fake_prices()
    # 2000년 이전 가격을 바꿔도 2020년 C2(1999 제외, 2000~2019 사용)는 같아야 한다
    changed = p.copy()
    changed.loc[:"1999-12-31"] *= np.linspace(1, 2, len(changed.loc[:"1999-12-31"]))
    np.testing.assert_allclose(cd.c2(p, 2020), cd.c2(changed, 2020))
    # 2000년 안쪽을 바꾸면 달라져야 한다
    changed2 = p.copy()
    sl = changed2.loc["2000-03-01":"2000-06-30"]
    changed2.loc[sl.index] = sl * np.linspace(1, 1.5, len(sl))
    assert not np.allclose(cd.c2(p, 2020), cd.c2(changed2, 2020))


def test_c2_starts_near_zero():
    p = fake_prices()
    assert abs(cd.c2(p, 2020)[0]) < 0.01


def test_b1_is_straight():
    b = cd.b1()
    assert b.shape == (365,)
    assert np.allclose(np.diff(b), np.diff(b)[0])


def test_shifts_are_51_weekly_rolls():
    y = np.arange(365, dtype=float)
    s = cd.placebo_shifts(y)
    assert s.shape == (51, 365)
    np.testing.assert_array_equal(s[0], np.roll(y, 7))
    np.testing.assert_array_equal(s[50], np.roll(y, 357))
