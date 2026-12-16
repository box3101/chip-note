import numpy as np
import pandas as pd
import backtest as bt
import variants as vt
from test_rules import frame


def _feats(df, adx_vals, turn_idx=()):
    f = vt.variant_feats(df)
    f["adx"] = np.asarray(adx_vals, float)
    turn = np.zeros(len(df), bool); turn[list(turn_idx)] = True
    f["turn"] = turn
    f["turn_hi"] = turn & (np.r_[np.nan, f["adx"][:-1]] >= vt.P1_LEVEL)
    f["turn_recent"] = pd.Series(turn).astype(float).rolling(vt.P3_WINDOW, min_periods=1).max().astype(bool).to_numpy()
    return f


def _always_season(monkeypatch):
    monkeypatch.setattr(bt, "season_ok", lambda df, f, t: True)


def test_p1_needs_high_adx_turn(monkeypatch):
    _always_season(monkeypatch)
    close = [10.0] * 30 + [12.0] + [12.0] * 100
    df = frame(close)
    low = _feats(df, [20.0] * len(df), turn_idx=[25])
    high = _feats(df, [35.0] * len(df), turn_idx=[25])
    assert vt.run_variant(df, 20, low, "S1")["entered"]
    assert not vt.run_variant(df, 20, low, "P1")["entered"]
    assert vt.run_variant(df, 20, high, "P1")["entry_i"] == 31


def test_p2_needs_drop_from_peak(monkeypatch):
    _always_season(monkeypatch)
    df = frame([10.0] * 30 + [12.0] + [12.0] * 100)
    flat = _feats(df, [40.0] * len(df))
    drop = _feats(df, [40.0] * 25 + [36.0] * (len(df) - 25))
    assert not vt.run_variant(df, 20, flat, "P2")["entered"]
    assert vt.run_variant(df, 20, drop, "P2")["entry_i"] == 31


def test_p3_turn_must_be_recent(monkeypatch):
    _always_season(monkeypatch)
    df = frame([10.0] * 30 + [12.0] + [12.0] * 100)
    old = _feats(df, [20.0] * len(df), turn_idx=[22])  # 돌파(30)보다 8일 앞
    new = _feats(df, [20.0] * len(df), turn_idx=[28])
    assert not vt.run_variant(df, 20, old, "P3")["entered"]
    assert vt.run_variant(df, 20, new, "P3")["entry_i"] == 31


def test_random_same_exit_flat_price():
    df = frame(np.full(300, 10.0))
    bd = np.zeros(len(df), bool)
    res = [dict(entered=True, hold=10), dict(entered=False, hold=0)]
    dist = vt.random_same_exit([(df, 20), (df, 20)], res, [bd, bd], n=20)
    assert np.allclose(dist, bt.trade_ret(10.0, 10.0) / 2)


def test_random_keeps_hold_and_zero_for_no_entry():
    df = frame(np.full(200, 10.0))
    res = [dict(entered=True, hold=10), dict(entered=False, hold=0)]
    dist = vt.random_means([(df, 20), (df, 20)], res, n=50)
    expect = bt.trade_ret(10.0, 10.0) / 2
    assert np.allclose(dist, expect)
