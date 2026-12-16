import numpy as np
import backtest as bt
import exits as ex
from test_rules import frame


def test_fixed_hold_matches_s0():
    df = frame(np.arange(100, 300, dtype=float))
    r = ex.hold_fixed(df, 11, 63)
    s0 = bt.run_s0(df, 10)
    assert abs(r["ret"] - s0["ret"]) < 1e-12 and r["hold"] == 63 and not r["open_end"]


def test_fixed_hold_open_end():
    df = frame(np.arange(100, 150, dtype=float))
    r = ex.hold_fixed(df, 40, 126)
    assert r["open_end"] and r["hold"] == 10


def test_x1_uses_breakdown():
    close = [10.0] * 20 + [12.0] + [12.5] * 5 + [9.0] + [9.0] * 200
    df = frame(close)
    bd = bt.features(df)["bd"]
    r1 = ex.exit_with(df, 21, bd, "X1")
    r3 = ex.exit_with(df, 21, bd, "X3")
    assert r1["hold"] == 7 and r3["hold"] == 126
