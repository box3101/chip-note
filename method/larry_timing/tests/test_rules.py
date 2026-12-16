import numpy as np
import pandas as pd
import rules as rl


def line_from(values, start="2024-01-01"):
    return pd.Series(np.asarray(values, float), index=pd.date_range(start, periods=len(values)))


def sessions(start="2023-12-01", end="2025-03-01"):
    return pd.bdate_range(start, end)


# ===== 꼭짓점 =====
def test_pivots_one_per_cycle_and_ignore_ripples():
    t = np.arange(365)
    y = np.sin(2 * np.pi * t / 120) + 0.05 * np.sin(2 * np.pi * t / 7)  # 잔물결은 문턱 미만
    pv = rl.pivots(line_from(y))
    kinds = [k for _, k in pv]
    assert all(a != b for a, b in zip(kinds, kinds[1:]))  # 번갈아 나온다
    lows = [d for d, k in pv if k == "L"]
    assert len(lows) == 3  # 120일 주기 저점: 90, 210, 330일 근처
    for d, expect in zip(lows, [90, 210, 330]):
        assert abs((d - pd.Timestamp("2024-01-01")).days - expect) <= 6


def test_close_same_type_pivots_keep_more_extreme():
    # 저점 두 개가 10일 간격(20거래일 미만): 더 낮은 쪽만 남고 사이 고점도 빠진다
    y = np.r_[np.linspace(100, 0, 50), np.linspace(0, 30, 5), np.linspace(30, -5, 5),
              np.linspace(-5, 100, 60), np.linspace(100, 50, 60)]
    pv = rl.pivots(line_from(y))
    lows = [d for d, k in pv if k == "L"]
    assert len(lows) == 1
    assert (lows[0] - pd.Timestamp("2024-01-01")).days == 59


# ===== 매매 =====
def test_trades_buy_after_low_sell_after_high():
    s = sessions()
    open_ = pd.Series(100.0, index=s)
    close = pd.Series(100.0, index=s)
    buy_day = s[s > pd.Timestamp("2024-03-01")][0]
    sell_day = s[s > pd.Timestamp("2024-06-03")][0]
    open_[buy_day] = 50.0
    open_[sell_day] = 80.0
    pv = [(pd.Timestamp("2024-02-01"), "H"), (pd.Timestamp("2024-03-01"), "L"),
          (pd.Timestamp("2024-06-03"), "H")]
    trs = rl.trades(pv, open_, close, cost=0.001)
    assert len(trs) == 1
    assert trs[0]["buy_date"] == buy_day and trs[0]["sell_date"] == sell_day
    assert abs(trs[0]["ret"] - np.log(80 * 0.999 / (50 * 1.001))) < 1e-12


def test_trades_open_position_closes_at_last_close():
    s = sessions(end="2024-06-28")
    open_ = pd.Series(100.0, index=s)
    close = pd.Series(100.0, index=s)
    close.iloc[-1] = 120.0
    trs = rl.trades([(pd.Timestamp("2024-03-01"), "L")], open_, close, cost=0.0)
    assert trs[0]["sell_date"] == s[-1]
    assert abs(trs[0]["ret"] - np.log(1.2)) < 1e-12


def test_trades_low_after_data_end_is_skipped():
    s = sessions(end="2024-06-28")
    px = pd.Series(100.0, index=s)
    assert rl.trades([(pd.Timestamp("2024-07-15"), "L")], px, px) == []


def test_trade_dates_do_not_depend_on_prices():
    s = sessions()
    rng = np.random.default_rng(0)
    a = pd.Series(rng.uniform(50, 150, len(s)), index=s)
    b = pd.Series(rng.uniform(50, 150, len(s)), index=s)
    pv = [(pd.Timestamp("2024-03-01"), "L"), (pd.Timestamp("2024-06-03"), "H"),
          (pd.Timestamp("2024-09-02"), "L")]
    da = [(t["buy_date"], t["sell_date"]) for t in rl.trades(pv, a, a)]
    db = [(t["buy_date"], t["sell_date"]) for t in rl.trades(pv, b, b)]
    assert da == db


# ===== 위약 =====
def test_shifted_has_no_jump_and_k0_is_identity():
    t = np.arange(365)
    line = line_from(10 * t / 364 + np.sin(2 * np.pi * t / 90))
    pd.testing.assert_series_equal(rl.shifted(line, 0), line)
    for k in (1, 13, 51):
        s = rl.shifted(line, k)
        assert np.abs(np.diff(s.to_numpy())).max() < 0.2
        assert s.index.equals(line.index)


def test_rank_p():
    assert rl.rank_p(1.0, [0.5] * 51) == 1 / 52
    assert rl.rank_p(0.5, [0.5] + [0.1] * 50) == 2 / 52


# ===== 적중률 =====
def test_hit_rate_tolerance_is_10_sessions():
    s = sessions()
    p = pd.Timestamp("2024-04-01")
    i = s.get_loc(p)
    pv = [(p, "L")]
    assert rl.hit_rate(pv, [s[i + 10]], s) == (1, 1)
    assert rl.hit_rate(pv, [s[i + 11]], s) == (0, 1)


def test_swing_lows_finds_v_bottom():
    s = sessions("2024-01-01", "2024-12-31")
    v = np.r_[np.linspace(100, 70, 100), np.linspace(70, 110, len(s) - 100)]
    close = pd.Series(v, index=s)
    lows = rl.swing_lows(close, 0.05)
    assert len(lows) == 1
    assert abs(s.get_loc(lows[0]) - 99) <= 5


# ===== 검토 반영 =====
def test_trades_respect_end_and_start():
    s = sessions()
    open_ = pd.Series(100.0, index=s)
    close = pd.Series(100.0, index=s)
    end = pd.Timestamp("2024-06-28")
    close[s[s <= end][-1]] = 130.0
    trs = rl.trades([(pd.Timestamp("2024-03-01"), "L")], open_, close, cost=0.0, end=end)
    assert trs[0]["sell_date"] == s[s <= end][-1]
    assert abs(trs[0]["ret"] - np.log(1.3)) < 1e-12
    # 공개일(start) 이하의 저점은 무시
    assert rl.trades([(pd.Timestamp("2024-03-01"), "L")], open_, close,
                     start=pd.Timestamp("2024-03-01"), end=end) == []


def test_low_before_price_start_is_ignored():
    s = sessions("2024-03-01", "2024-12-31")
    px = pd.Series(100.0, index=s)
    assert rl.trades([(pd.Timestamp("2024-02-01"), "L")], px, px) == []


def test_shifted_rejects_weekly_index():
    import pytest
    weekly = pd.Series(np.arange(52.0), index=pd.date_range("2024-01-01", periods=52, freq="7D"))
    with pytest.raises(AssertionError):
        rl.shifted(weekly, 1)


def test_score_excess_removes_drift():
    s = sessions()
    mu = 0.001
    px = pd.Series(np.exp(mu * np.arange(len(s))), index=s)
    pv = [(pd.Timestamp("2024-03-01"), "L"), (pd.Timestamp("2024-06-03"), "H")]
    trs = rl.trades(pv, px, px, cost=0.0)
    assert abs(rl.score_excess(trs, mu, s)) < 1e-9
