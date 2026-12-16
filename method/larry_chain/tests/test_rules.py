import numpy as np
import pandas as pd
import rules


def frame(close, spread=1.0, start="2010-01-04"):
    idx = pd.bdate_range(start, periods=len(close))
    c = pd.Series(close, index=idx, dtype=float)
    return pd.DataFrame(dict(open=c, high=c + spread / 2, low=c - spread / 2, close=c))


def test_parse_daily_offset_and_filter():
    raw = {"chart": {"result": [{"meta": {"gmtoffset": 32400},
        "timestamp": [1765152000, 1765238400],  # 2025-12-08 00:00Z, 12-09 00:00Z (KST 09:00)
        "indicators": {"quote": [{"open": [1, None], "high": [2, 2], "low": [0.5, 1], "close": [1.5, 1.6]}]}}]}}
    df = rules.parse_daily(raw)
    assert list(df.index) == [pd.Timestamp("2025-12-08")]


def test_breakout_and_breakdown():
    df = frame([10] * 12 + [12] + [10] * 11 + [8])
    bo, bd = rules.breakout(df), rules.breakdown(df)
    assert bo.iloc[12] and not bo.iloc[11]
    assert bd.iloc[-1] and not bd.iloc[-2]


def test_adx_rising_trend_near_100_and_turn():
    df = frame(np.arange(100, 160, dtype=float))
    a = rules.adx(df)
    assert a.iloc[-1] > 99
    s = pd.Series([1, 2, 3, 2, 1, 2], dtype=float)
    assert rules.paunch_turn(s).tolist() == [False, False, False, True, False, False]


def test_weekly_drop_events_first_only():
    close = [100] * 70 + [85] * 40  # 14주 뒤 첫 -15% 주, 이후 연속 주는 제외
    df = frame(close)
    ev = rules.weekly_drop_events(df)
    assert len(ev) == 1
    d = df.index[70]  # 처음 85가 된 날 → 그 주 금요일이 사건일
    assert ev[0] == d + pd.Timedelta(days=4 - d.weekday())


def test_seasonal_mean_uses_only_past_years():
    idx = pd.bdate_range("2000-01-03", "2025-12-31")
    rising_march = np.where(idx.month == 3, 0.01, -0.0001).cumsum()
    close = pd.Series(np.exp(rising_march), index=idx)
    m = rules.seasonal_mean(close, pd.Timestamp("2025-03-03"))
    assert m > 0
    assert np.isnan(rules.seasonal_mean(close, pd.Timestamp("2008-03-03")))  # 10년 미만
    assert rules.seasonal_mean(close, pd.Timestamp("2025-07-01")) < 0
