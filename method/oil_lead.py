"""Lagged WTI turning points and walk-forward Korean return forecasts."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from collect_flow import collect
from continuation import macro_prices
from match import fetch, wti_spot
from panic import END
from projection import prices, ROOT

GRID = pd.date_range("2003-01-03", END, freq="W-FRI")
N = len(GRID)
START = GRID.searchsorted("2011-01-01")
SOURCE = GRID[:-1]  # One full week to observe the US series.


def weekly(series, dates):
    s = series.copy()
    s.index = pd.to_datetime(s.index)
    assert s.index.is_monotonic_increasing and s.index.is_unique
    loc = s.index.searchsorted(dates, side="right")-1
    assert loc.min() >= 0
    used = s.index[loc]
    assert ((dates-used).days <= 11).all()
    v = s.to_numpy()[loc]
    assert (v > 0).all()
    return dict(v=v.tolist(), asof=used.strftime("%Y-%m-%d").tolist())


def turns(x, side, wait):
    """The extremum is dated at i, but only observable after i+wait."""
    s = side*np.asarray(x)
    result = np.zeros(len(s), dtype=bool)
    windows = np.lib.stride_tricks.sliding_window_view(s, 9+wait)
    result[8:len(s)-wait] = ((windows[:, 8] > windows[:, :8].max(axis=1)) &
                             (windows[:, 8] >= windows[:, 9:].max(axis=1)))
    return result


def count(rows):
    events = [r for r in rows if r[0]]
    target = np.array([bool(r[1]) for r in rows], dtype=int)
    signals = np.flatnonzero([r[0] for r in rows])
    hits = int(target[signals].sum())
    # Rotate the entire outcome series to retain clustering and window overlap.
    rotated = target[(np.arange(len(rows))[:, None]+signals) % len(rows)].sum(axis=1)
    return dict(hits=hits, calls=len(events), base=int(target.sum()), n=len(rows),
                caught=len({j for _, found in events for j in found}),
                total=len({j for _, found in rows for j in found}),
                p=round(float(np.mean(rotated >= hits)), 7))


def bounds(lo, hi, calendar):
    idx = np.arange(N)
    if not calendar:
        return idx+lo, idx+hi
    start = ((GRID+pd.DateOffset(months=3)-GRID[0]).days+6)//7
    end = (GRID+pd.DateOffset(months=6)-GRID[0]).days//7
    return np.asarray(start), np.asarray(end)


def risk_summary(p, events, right, delay):
    # Descriptive close-to-close paths from the first decision week.
    adverse, drawdowns, recovered, selected, separate = [], [], [], [], []
    last = -1
    for t, result in events:
        if result is None:
            continue
        selected.append(t)
        if t+delay >= last:
            separate.append(t)
            last = right[t]
        x = p[t+delay:right[t]+1]
        low = x.argmin()
        adverse.append(100*(x[low]/x[0]-1))
        drawdowns.append(100*(x/np.maximum.accumulate(x)-1).min())
        back = np.flatnonzero(x[low:] >= x[0])
        if low and back.size:
            recovered.append(int(back[0]))
    def summary(indices, early=False):
        idx = np.asarray(indices)
        if early:
            idx = idx[GRID.year[right[idx]] < 2025]
        ret = 100*(p[right[idx]]/p[idx+delay]-1)
        return dict(n=len(idx), positive=int((ret>0).sum()), mean=np.mean(ret), median=np.median(ret))
    all_weeks = np.flatnonzero((np.arange(N)>=8) & (right+8<N))
    return dict(**summary(selected), base=summary(all_weeks), separate=summary(separate),
                before=summary(selected, True), beforeBase=summary(all_weeks, True),
                worst=min(adverse), drawdown=min(drawdowns),
                under=int(np.sum(np.array(adverse)<0)), recovered=len(recovered),
                weeks=np.median(recovered) if recovered else None)


def study(signals, target, edges, p):
    left, right = edges
    events, rows = [], []
    for t in range(8, len(signals)):
        found = None
        if right[t]+8 < N:
            found = (left[t]+np.flatnonzero(target[left[t]:right[t]+1])).tolist()
            rows.append((signals[t], found))
        if signals[t]:
            events.append([t, found])
    return dict(events=events, all=count(rows), early=count(rows[:START-8]), late=count(rows[START-8:]),
                risk=[risk_summary(p, events, right, delay) for delay in (3,4)])


def changes(x):
    oil, rate, gold = [np.array(x[k]["v"]) for k in ("oil", "rate", "gold")]
    return np.column_stack([np.ones(len(oil)-4), np.log(oil[4:]/oil[:-4]),
                            rate[4:]-rate[:-4], np.log(gold[4:]/gold[:-4])])


def fit(p, X, lo, hi, year):
    # p ends in the previous year. Features at index i refer to oil week i+4.
    y = np.log(p[4+hi:]/p[4+lo-1:len(p)-hi+lo-1])
    assert len(y) == len(p)-hi-4
    def estimate(k):
        beta, _, rank, _ = np.linalg.lstsq(X[:len(y), :k], y, rcond=None)
        assert rank == k
        return beta.tolist()
    return dict(year=year, n=len(y), mean=float(y.mean()), oil=estimate(2), combo=estimate(4))


def forecast(p, X, lo, hi, inputs, check):
    stride = hi-lo+1
    all_idx = np.arange(4, N-hi)
    corr = np.corrcoef(X[all_idx-4, 1], np.log(p[all_idx+hi]/p[all_idx+lo-1]))[0, 1]
    fits, predictions = [], []
    for year in range(2011, 2027):
        first = GRID.searchsorted(str(year))
        f = fit(p[:first], X[:first-4], lo, hi, year)
        fits.append(f)
        idx = all_idx[GRID.year[all_idx] == year]
        x = X[idx-4]
        raw = np.column_stack([idx, x[:, 1], x[:, :2] @ f["oil"], x @ f["combo"],
                               np.full(len(idx), f["mean"])])
        if check:
            for t, _, a, b, _ in raw:
                current = changes({k: {"v": v["v"][int(t)-4:int(t)+1]}
                                   for k,v in inputs.items()})[0]
                assert np.allclose([current[:2] @ f["oil"], current @ f["combo"]], [a,b])
        predictions.append(raw)
    out = np.vstack(predictions)
    assert np.array_equal(out[:, 0], np.arange(START, N-hi))

    def score(rows):
        t, x, oil, combo, baseline = rows.T
        t = t.astype(int)
        real = np.log(p[t+hi]/p[t+lo-1])
        up = real > 0
        def correct(v):
            return int(((v > 0) == up).sum())
        def r2(v):
            return round(float(1-((real-v)**2).sum()/((real-baseline)**2).sum()), 7)
        return dict(n=len(t), up=int(up.sum()), same=correct(x), inverse=correct(-x),
                    oil=correct(oil), combo=correct(combo), rOil=r2(oil), rCombo=r2(combo))
    main = out[::stride]
    split = GRID.year[main[:, 0].astype(int)] < 2019
    return dict(corr=round(float(corr), 7), fits=fits, early=score(main[split]), late=score(main[~split]),
                phases=[score(out[j::stride]) for j in range(stride)],
                cases=[[int(t), a, b] for t, _, a, b, _ in main])


def build(root, download, check):
    if download:
        fetch(root, ("long.raw","WTI.xls"))
        for code in ("005930","000660"):
            collect(root, code, prices_only=True)
    sources = dict(oil=wti_spot(root), **macro_prices(root, download, ("rate","gold")))
    us = {k:weekly(v, SOURCE) for k,v in sources.items()}
    X = changes(us)
    signals = {name:turns(us["oil"]["v"], side, 2) for name, side in (("high",1),("low",-1))}
    if check:
        for key, values in sources.items():
            values = values.copy()
            values.index = pd.to_datetime(values.index)
            for year in range(2004, 2027):
                end = GRID.searchsorted(str(year))
                subset = weekly(values.loc[:SOURCE[end]], SOURCE[:end+1])
                assert subset["v"] == us[key]["v"][:end+1]
        for i in range(10, len(SOURCE)):
            x = np.array(us["oil"]["v"][i-10:i+1])
            for name,side in (("high",1),("low",-1)):
                v = side*x
                assert signals[name][i-2] == (v[8] > max(v[:8]) and v[8] >= max(v[9:]))
    markets = []
    for code,name in (("KOSPI","코스피"),("005930","삼성전자"),("000660","SK하이닉스")):
        close = weekly(prices(root, code), GRID)
        p = np.array(close["v"])
        targets = {k:turns(p, side, 8) for k,side in (("high",1),("low",-1))}
        windows = []
        for lo,hi in ((6,10),(13,26)):
            def measure(calendar):
                edges = bounds(lo, hi, calendar)
                return {k:study(v, targets[k], edges, p) for k,v in signals.items()}
            w = dict(lo=lo, hi=hi, **measure(False), direction=forecast(p, X, lo, hi, us, check))
            if lo == 13:
                w["calendar"] = measure(True)
            windows.append(w)
        markets.append(dict(code=code, name=name, close=close["v"], asof=close["asof"], windows=windows))
    return dict(dates=GRID.strftime("%Y-%m-%d").tolist(), us=us, markets=markets)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("--fetch",action="store_true")
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    result = build(args.root, args.fetch, args.check)
    js = "const oilLeadData=" + json.dumps(result, allow_nan=False, ensure_ascii=False, separators=(",",":")) + ";\n"
    dest = ROOT/"oil-lead-data.js"
    if args.check:
        assert dest.read_text(encoding="utf8") == js
    else:
        dest.write_text(js,encoding="utf8")
