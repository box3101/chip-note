import numpy as np
import pandas as pd
import stats as st


def test_weekly_takes_friday_last():
    idx = pd.bdate_range("2024-01-01", "2024-01-31")
    s = pd.Series(np.arange(len(idx), dtype=float), index=idx)
    w = st.weekly(s)
    assert all(d.weekday() == 4 for d in w.index)
    assert w.loc["2024-01-05"] == s.loc["2024-01-05"]


def test_signal_rate_is_difference_others_log():
    w = pd.Series([4.0, 5.0, 6.0], index=pd.date_range("2024-01-05", periods=3, freq="W-FRI"))
    assert st.signal(w, 1, "RATE").iloc[-1] == 1.0
    assert abs(st.signal(w, 1, "GOLD").iloc[-1] - np.log(6 / 5)) < 1e-12


def test_target_enters_after_friday_open_to_open():
    ses = pd.bdate_range("2024-01-01", "2024-03-29")
    op = pd.Series(np.exp(0.01 * np.arange(len(ses))), index=ses)
    fri = pd.DatetimeIndex([pd.Timestamp("2024-01-05")])
    y = st.target(op, fri, 4)
    entry = pd.Timestamp("2024-01-08")
    exit_ = pd.Timestamp("2024-02-05")
    assert abs(y.iloc[0] - np.log(op[exit_] / op[entry])) < 1e-12


def test_target_is_nan_beyond_data():
    ses = pd.bdate_range("2024-01-01", "2024-02-02")
    op = pd.Series(1.0, index=ses)
    y = st.target(op, pd.DatetimeIndex([pd.Timestamp("2024-01-26")]), 4)
    assert np.isnan(y.iloc[0])


def test_nw_t_detects_relation_and_handles_overlap():
    rng = np.random.default_rng(0)
    n = 600
    x = rng.normal(size=n)
    y = 0.5 * x + rng.normal(size=n)
    b, t, r, m = st.nw_t(x, y, 0)
    assert t > 8 and abs(b - 0.5) < 0.1 and m == n
    # 겹치는 합으로 만든 무관한 자료: 지연 보정이 t 를 줄인다
    e1, e2 = rng.normal(size=n + 12), rng.normal(size=n + 12)
    xs = np.convolve(e1, np.ones(13), "valid")
    ys = np.convolve(e2, np.ones(13), "valid")
    assert abs(st.nw_t(xs, ys, 13)[1]) <= abs(st.nw_t(xs, ys, 0)[1]) + 1e-9


def test_nw_false_positive_rate_with_overlap():
    rng = np.random.default_rng(1)
    hits = 0
    for _ in range(300):
        e1, e2 = rng.normal(size=312), rng.normal(size=312)
        xs = np.convolve(e1, np.ones(13), "valid")
        ys = np.convolve(e2, np.ones(13), "valid")
        hits += abs(st.nw_t(xs, ys, 13)[1]) >= 2.0
    assert hits / 300 < 0.15  # 보정 없이는 훨씬 높다


def test_holm():
    assert st.holm([0.01, 0.04, 0.03], 0.05) == [True, False, False]
    assert st.holm([0.001, 0.02, 0.04], 0.05) == [True, True, True]
    assert st.holm([], 0.05) == []


def test_target_with_exit_returns_exit_date():
    idx = pd.bdate_range("2024-01-01", "2024-03-29")
    o = pd.Series(np.arange(1, len(idx) + 1, dtype=float), index=idx)
    y, ex = st.target(o, pd.DatetimeIndex([pd.Timestamp("2024-01-05")]), 4, with_exit=True)
    assert ex.iloc[0] == pd.Timestamp("2024-02-05")


def test_hodrick_one_sided_size_with_overlap():
    """겹치는 신호(L=26)·H=13 독립 잡음: 한쪽 가짜 통과율이 0.065 이하."""
    rng = np.random.default_rng(1)
    n, L, H, rej, R = 560, 26, 13, 0, 600
    for _ in range(R):
        e = rng.standard_normal(n + L + H)
        x = pd.Series(np.convolve(e, np.ones(L), "valid"))
        y1 = pd.Series(rng.standard_normal(len(x)))
        S = st.hodrick_x(x, H)
        b, t, r, k = st.nw_t(S, y1, 0)
        rej += t > 1.645
    assert rej / R <= 0.065
