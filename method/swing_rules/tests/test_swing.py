import numpy as np
import pandas as pd
import pytest

import swing as S


def _df(close, high=None, low=None):
    idx = pd.bdate_range("2020-01-01", periods=len(close))
    c = pd.Series(close, index=idx, dtype=float)
    return pd.DataFrame({"open": c, "high": c if high is None else high,
                         "low": c if low is None else low, "close": c}, index=idx)


def test_pct_r():
    d = _df([10, 10, 10], high=[12, 12, 12], low=[8, 8, 8])
    r = S.pct_r(d, 3)
    assert np.isnan(r.iloc[1]) and r.iloc[2] == pytest.approx(-50)
    flat = _df([5, 5, 5])
    assert S.pct_r(flat, 3).iloc[2] == -50


def test_hold_min_max_and_next_open():
    n = 200
    entry = np.zeros(n, bool); entry[10] = True
    exit_ = np.ones(n, bool)               # 매도 신호 항상 → 최소 보유에서 매도
    pos = S.hold(entry, exit_, min_hold=5, max_hold=65)
    # 10일 종가 신호 → 11일 시가 진입. 구간 11~15 보유(5구간) → 16일 시가 매도
    assert pos[10] == 0 and pos[11:16].sum() == 5 and pos[16] == 0


def test_hold_max_and_no_overlap():
    n = 200
    entry = np.ones(n, bool)
    exit_ = np.zeros(n, bool)
    pos = S.hold(entry, exit_, min_hold=5, max_hold=65)
    # 0일 신호 → 1일 진입, 65구간 보유 → 66일 시가 매도. 66일 종가 신호 → 67일 재진입
    assert pos[0] == 0 and pos[1:66].all() and pos[66] == 0 and pos[67] == 1


def test_hold_signal_on_last_day_ignored():
    entry = np.zeros(10, bool); entry[9] = True
    pos = S.hold(entry, np.zeros(10, bool), 5, 65)
    assert pos.sum() == 0 and len(pos) == 9   # 구간 수 = 일수 − 1


def test_s3_fixed_twenty():
    c = np.r_[np.full(30, 100.0), 89.0, np.full(60, 89.0)]
    pos = S.positions(_df(c), "S3")
    assert pos[31:51].all() and pos.sum() == 20


def test_s2_breakout():
    c = np.r_[np.full(30, 100.0), 101.0, np.full(30, 101.0), 90.0, np.full(10, 90.0)]
    pos = S.positions(_df(c), "S2")
    assert pos[30] == 0 and pos[31] == 1 and pos[61] == 1 and pos[62] == 0


def test_excess_stat_and_trade_count():
    ret = np.array([0.01, 0.02, -0.01, 0.0, 0.03, 0.0])
    pos = np.array([0, 1, 1, 0, 1, 0.0])
    mu = ret.mean()
    want = ((0.02 - mu) + (-0.01 - mu) + (0.03 - mu)) / 2
    assert S.trades(pos) == 2
    assert S.excess_per_trade(ret, pos) == pytest.approx(want)


def test_trades_circular():
    assert S.trades(np.array([1, 0, 0, 1.0])) == 1      # 끝과 처음이 이어진 한 매매
    assert S.trades(np.zeros(4)) == 0


def test_placebo_zero_shift_equals_real():
    rng = np.random.default_rng(0)
    ret = rng.normal(0, 0.01, 800)
    pos = (rng.random(800) > 0.7).astype(float)
    assert S.placebo(ret, pos, np.array([0]))[0] == pytest.approx(S.stat(ret, pos))


def test_holm_and_rank_p():
    assert S.holm([0.01, 0.04, 0.03]) == [True, False, False]
    assert S.rank_p(1.0, np.array([0.5, 2.0])) == pytest.approx(2 / 3)


def test_stat_studentized():
    ret = np.array([0.01, 0.02, -0.01, 0.0, 0.03, 0.0])
    pos = np.array([0, 1, 1, 0, 1, 0.0])
    x = ret - ret.mean()
    assert S.stat(ret, pos) == pytest.approx((pos * x).sum() / np.sqrt((pos * x * x).sum()))
    assert S.stat(ret * 3, pos) == pytest.approx(S.stat(ret, pos))   # 크기에 무관


def test_no_trades_gives_p_one():
    ret = np.random.default_rng(0).normal(0, 0.01, 600)
    pos = np.zeros(600)
    assert np.isnan(S.stat(ret, pos))
    assert S.rank_p(S.stat(ret, pos), S.placebo(ret, pos, S.shifts(600))) == 1.0
