import pytest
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


def _weekly_band_ratio(x):
    """차분 신호에서 주기 6.5~7.5칸 대역의 파워 밀도 / 나머지 대역 파워 밀도.

    백색잡음이면 약 1, 7일 톱니가 있으면 크게 커진다.
    """
    x = np.asarray(x, float) - np.mean(x)
    pw = np.abs(np.fft.rfft(x)) ** 2
    per = np.full(len(pw), np.inf)
    per[1:] = len(x) / np.arange(1, len(pw))
    band = (per >= 6.5) & (per <= 7.5)
    rest = ~band
    rest[0] = False
    return pw[band].mean() / pw[rest].mean()


def test_c2_has_no_weekly_sawtooth():
    # 무작위 걷기 잡음의 대역 비중은 약 4%라 2% 문턱이 불가능해 밀도 비율로 본다.
    # 옛 코드는 아래 시드에서 비율 5.9~36.8, 새 코드는 1.4 이하.
    for seed in (0, 1, 4):
        r = _weekly_band_ratio(np.diff(cd.c2(fake_prices(seed=seed), 2020)))
        assert r < 2.5, (seed, r)


def test_c2_raises_when_history_too_short():
    p = fake_prices(start="2005-01-01")
    with pytest.raises(ValueError):
        cd.c2(p, 2020)


def test_c1_raises_when_history_too_short():
    p = fake_prices(start="2012-01-01")
    with pytest.raises(ValueError):
        cd.c1(p, 2020)


def test_detrended_shift_has_no_wrap_jump():
    y = np.linspace(0, 10, 365) + 0.1 * np.sin(np.arange(365) / 5)
    plain = cd.placebo_shifts(y)
    det = cd.placebo_shifts(y, detrend=True)
    assert det.shape == (51, 365)
    assert np.abs(np.diff(plain, axis=1)).max() > 9
    assert np.abs(np.diff(det, axis=1)).max() < 1
