import numpy as np
import pandas as pd
import willstop as ws
from test_rules import frame


def _df(h, l, c, o=None):
    idx = pd.bdate_range("2020-01-01", periods=len(c))
    o = c if o is None else o
    return pd.DataFrame(dict(open=o, high=h, low=l, close=c), index=idx, dtype=float)


def test_inside_and_true_low():
    df = _df([10, 9, 12], [5, 6, 4], [8, 7, 11])
    assert list(ws.inside_bars(df)) == [False, True, False]
    assert list(ws.true_lows(df)) == [5, 6, 4]
    df2 = _df([10, 12], [5, 9], [8, 11])
    assert ws.true_lows(df2)[1] == 8  # 전일 종가가 더 낮음


def test_level_skips_inside_bars():
    # 봉3이 최고 종가(비안쪽), 그 앞 봉2는 안쪽 봉 → 건너뛰고 봉1, 봉0 사용
    h = [10, 11, 10.5, 13]; l = [7, 8, 8.5, 9]; c = [9, 10, 9.5, 12]
    df = _df(h, l, c)
    inside, tlow = ws.inside_bars(df), ws.true_lows(df)
    assert inside[2] and not inside[3]
    lvl = ws.willstop_level(df.close.to_numpy(), inside, tlow, 3, 3)
    assert lvl == min(tlow[3], tlow[1], tlow[0])


def test_exit_on_close_below_stop_next_open():
    c = list(np.arange(10, 30, dtype=float)) + [5.0] + [5.0] * 10
    df = frame(c)
    r = ws.willstop_exit(df, 5)
    assert r["entered"] and r["hold"] == (20 + 1) - 5 + 1  # 20번째 날 이탈 → 21번째 날 시가


def test_ad_line():
    df = _df([12, 12], [8, 10], [11, 10], o=[9, 12])
    assert np.allclose(ws.ad_line(df).to_numpy(), [0.5, 0.5 - 1.0])
