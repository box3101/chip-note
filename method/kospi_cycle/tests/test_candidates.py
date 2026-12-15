import numpy as np
import pandas as pd
import candidates as cd


def test_parse_yahoo_weekly_uses_exchange_offset():
    # 코스피 주봉: 월요일 00:00 KST = 일요일 15:00 UTC
    raw = {"chart": {"result": [{
        "meta": {"gmtoffset": 32400},
        "timestamp": [1793545200, 1794150000],  # 2026-11-01 15:00Z, 2026-11-08 15:00Z
        "indicators": {"quote": [{"close": [5859.08, None]}]}}]}}
    s = cd.parse_weekly(raw)
    assert list(s.index) == [pd.Timestamp("2026-11-02")]
    assert s.iloc[0] == 5859.08


def test_parse_yahoo_weekly_survives_daylight_saving():
    # 미국 서머타임 주봉: 월요일 00:00 EDT = 월요일 04:00 UTC, 그런데 meta 오프셋은 EST(-5h)
    raw = {"chart": {"result": [{
        "meta": {"gmtoffset": -18000},
        "timestamp": [1783310400],  # 2026-07-06 04:00Z
        "indicators": {"quote": [{"close": [100.0]}]}}]}}
    assert list(cd.parse_weekly(raw).index) == [pd.Timestamp("2026-07-06")]


def test_align_panel_monday_index():
    a = pd.Series([1.0, 2.0], index=pd.to_datetime(["2026-01-05", "2026-01-12"]))
    panel, index = cd.align_panel({"a": a}, "2026-01-05", "2026-01-26")
    assert list(index.strftime("%Y-%m-%d")) == ["2026-01-05", "2026-01-12", "2026-01-19", "2026-01-26"]
    assert panel["a"][1] == 2.0 and panel["a"][2] != panel["a"][2]  # NaN
