import numpy as np
import pandas as pd
import pytest

import rules as R


def _idx(n):
    return pd.bdate_range("2020-01-01", periods=n)


def test_t1_above_sma200():
    c = pd.Series(np.r_[np.full(200, 100.0), 101.0, 99.0], index=_idx(202))
    s = R.t1(c)
    assert s.iloc[:199].sum() == 0        # 자료 부족 → 현금
    assert s.iloc[199] == 0               # 평균과 같음 → 보유 아님
    assert s.iloc[200] == 1 and s.iloc[201] == 0


def test_t2_golden_cross():
    c = pd.Series(np.r_[np.full(200, 100.0), np.full(10, 120.0)], index=_idx(210))
    s = R.t2(c)
    assert s.iloc[199] == 0 and s.iloc[209] == 1


def test_t3_breakout_and_exit_keeps_state():
    c = np.full(80, 100.0)
    c[60] = 110          # 직전 50일 최고(100) 돌파 → 보유
    c[61:70] = 105       # 유지
    c[70] = 90           # 직전 20일 최저(100) 아래 → 매도
    c[71:] = 95
    s = R.t3(pd.Series(c, index=_idx(80)))
    assert s.iloc[59] == 0 and s.iloc[60] == 1 and s.iloc[69] == 1
    assert s.iloc[70] == 0 and s.iloc[79] == 0


def test_strategy_returns_next_open_and_cost():
    o = pd.Series([100, 100, 110, 121, 121.0], index=_idx(5))
    sig = pd.Series([1, 1, 0, 0, 0], index=o.index)   # 0일 종가 신호 → 1일 시가 진입
    r = R.strategy(o, sig, cost=0.001)
    # 구간 i: 시가 i → 시가 i+1, 보유 = sig[i-1]
    assert r.index[0] == o.index[0]
    assert r.iloc[0] == 0                                    # 0일 시가 구간: 이전 신호 없음 → 현금
    assert r.iloc[1] == pytest.approx(np.log(1.1) - 0.001)   # 진입 비용
    assert r.iloc[2] == pytest.approx(np.log(1.1))
    assert r.iloc[3] == pytest.approx(-0.001)                # 2일 종가 매도 신호 → 3일 시가 매도: 비용만
    assert len(r) == 4                                       # 마지막 시가 이후 구간 없음


def test_mdd_and_sharpe():
    r = pd.Series(np.log([1.1, 0.5, 1.2]))
    assert R.mdd(r) == pytest.approx(0.5)
    assert R.sharpe(pd.Series([0.01, -0.01, 0.01, -0.01])) == pytest.approx(0.0)


def test_placebo_keeps_exposure_and_count():
    pos = pd.Series(np.r_[np.zeros(300), np.ones(400), np.zeros(300)])
    ks = R.shifts(len(pos))
    assert len(ks) == 999 and ks.min() == 252 and ks.max() == len(pos) - 252
    roll = np.roll(pos.to_numpy(), ks[0])
    assert roll.sum() == pos.sum()


def test_placebo_sharpe_matches_strategy_on_zero_shift():
    rng = np.random.default_rng(0)
    ret = pd.Series(rng.normal(0, 0.01, 600))
    pos = pd.Series((rng.random(600) > 0.5).astype(float))
    a = R.sharpe(R.apply(ret, pos, 0.0005))
    b = R.placebo_sharpes(ret, pos, 0.0005, np.array([0]))[0]
    assert a == pytest.approx(b)


def test_holm():
    assert R.holm([0.01, 0.04, 0.03]) == [True, False, False]
    assert R.holm([0.001, 0.02, 0.04]) == [True, True, True]


def test_apply_circular_counts_equal_across_shifts():
    p = np.r_[np.zeros(300), np.ones(400), np.zeros(300)]
    ret = pd.Series(np.zeros(1000))
    base = R.apply(ret, p, 1.0).sum()
    for k in (252, 500, 748):
        assert R.apply(ret, np.roll(p, k), 1.0).sum() == pytest.approx(base)


def test_evaluate_window_drops_interval_ending_outside():
    import run
    idx = pd.bdate_range("2014-01-01", "2015-12-31")
    o = pd.Series(np.linspace(100, 200, len(idx)), index=idx)
    out = run.evaluate(o, o, ("2014-06-02", "2015-06-30"), placebo=False)
    ret = R.interval_returns(o)
    nxt = o.index[1:]
    m = (ret.index >= pd.Timestamp("2014-06-02")) & (nxt <= pd.Timestamp("2015-06-30"))
    assert out["BH"]["n"] == m.sum()
    assert ret.index[m][-1] == pd.Timestamp("2015-06-29")


def test_positions_use_previous_close_signal():
    idx = _idx(5)
    o = pd.Series(np.arange(1.0, 6.0), index=idx)
    sig = pd.Series([0, 1, 0, 0, 0.0], index=idx)
    pos = R.positions(o, sig)
    assert list(pos) == [0, 0, 1, 0]
