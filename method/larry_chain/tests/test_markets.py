import numpy as np
import pandas as pd
import markets as mk
from test_rules import frame


def test_bear_flag_below_40w_average():
    up = frame(np.linspace(100, 200, 400))
    down = frame(np.linspace(200, 100, 400))
    assert not mk.bear_flags(up).dropna().astype(bool).iloc[-1]
    assert mk.bear_flags(down).dropna().astype(bool).iloc[-1]
    assert mk.bear_flags(up).iloc[:30].isna().all()  # 40주 미만은 판정 없음


def test_interaction_ci_constant_groups():
    d = np.array([0.05, 0.05, 0.01, 0.01] * 5)
    bear = np.array([True, True, False, False] * 5)
    cid = np.repeat(np.arange(10), 2)
    lo, hi = mk.interaction_ci(d, bear, cid, n=500)
    assert abs(lo - 0.04) < 1e-9 and abs(hi - 0.04) < 1e-9
