import numpy as np
import pandas as pd
import backtest as bt
from test_rules import frame


def test_ret_cost():
    assert abs(bt.trade_ret(100, 110) - (110 * 0.999 / (100 * 1.001) - 1)) < 1e-12


def test_s0_holds_63_days():
    df = frame(np.arange(100, 300, dtype=float))
    r = bt.run_s0(df, 10)
    assert r["entered"] and r["hold"] == 63
    assert abs(r["ret"] - bt.trade_ret(df.open.iat[11], df.close.iat[73])) < 1e-12


def test_chain_enters_on_breakout_and_exits_on_breakdown():
    close = [10.0] * 20 + [12.0] + [12.5] * 5 + [9.0] + [9.0] * 80
    df = frame(close)
    feats = bt.features(df)
    r = bt.run_chain(df, 15, feats, season=False, paunch=False, breakout=True)
    assert r["entered"] and r["entry_i"] == 21  # 20번째 날 돌파 → 다음 날 시가
    assert r["exit_i"] == 27  # 26번째 날 이탈 → 다음 날 시가
    none = bt.run_chain(frame([10.0] * 120), 15, bt.features(frame([10.0] * 120)),
                        season=False, paunch=False, breakout=True)
    assert not none["entered"] and none["ret"] == 0.0


def test_bootstrap_constant():
    lo, hi = bt.bootstrap(np.full(30, 0.02), n=200)
    assert abs(lo - 0.02) < 1e-12 and abs(hi - 0.02) < 1e-12
