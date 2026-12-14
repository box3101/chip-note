"""Chip Note experiments inspired by public Q-Spectrum documentation."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from collect_flow import NAMES
from harmonics import wave
from panic import END, day, load
from projection import ROOT, archive, dates, spectrum, spectrum_scores
from timing import extrema

HERE = Path(__file__).parent
R = json.loads((HERE/"confirmation-rules.json").read_text())
H = R["horizon"]
MINIMUM = max(R["periods"][1]*5, R["formation"]+H*R["folds"]+max(R["oscillator"]))
BREADTH = "https://www.chunsystem.com/free/updown-cnt-info"
assert day(END) == R["asOf"] and H == 63 and R["formation"] == 504 and R["folds"] == 8


def select(periods, scores):
    # A possible implementation of "high and narrow", not a vendor formula.
    peaks = {}
    for i in range(1, len(periods)-1):
        left, center, right = scores[i-1:i+2]
        if center > max(left, right, 0):
            peaks[int(periods[i])] = float(center*(center-(left+right)/2))
    ordered = sorted(peaks, key=peaks.get, reverse=True)
    picks = []
    for p in ordered:
        other = next((q for q in ordered if any(abs(k*p-q)<=3 for k in R["multiples"])), None)
        picks.append((p, other, peaks[p]))
    return picks


def project(p, grid):
    assert len(p)>=MINIMUM and p.index[-1]==grid[0]
    n = len(grid)-1
    base, periods = spectrum(p.to_numpy(), n)
    short, long = R["oscillator"]
    ratio = (p.rolling(short).mean()/p.rolling(long).mean()).dropna()
    ts, scores, _ = spectrum_scores(ratio.to_numpy(), n)
    assert ts.tolist() == list(range(R["periods"][0], R["periods"][1]+1, R["periods"][2]))
    _, _, matrix = spectrum_scores(p.to_numpy(), n, by_power=True)
    options = select(ts, scores)
    paths = dict(legacy=base)
    picks = dict(legacy=[[q, None] for q in periods])
    for name, group in [("peaks", options), ("confirmed", [x for x in options if x[1]])]:
        group = group[:R["maxPeaks"]]
        if not group:
            continue
        weights = np.array([v for _,_,v in group])
        weights /= weights.sum()
        picks[name] = [[q, m] for q,m,v in group]
        signals = np.array([matrix[ts==q][0] for q,_,_ in group])
        paths[name] = signals.mean(axis=0)
        if name == "confirmed":
            paths["weighted"] = weights @ signals
            for key, memory in (("short", 3), ("long", 5)):
                paths[key] = weights @ np.array([wave(p, grid, q, memory, 1, "sessions")
                                                  for q,_,_ in group])
            for key in ("weighted", "short", "long"):
                picks[key] = picks[name]
    return paths, picks


def replay(p):
    grid = dates()
    paths, picks = project(p.loc[:grid[0]], grid)
    return {k:dict(path=np.round((v-v[0])/v.std(), 6).tolist(), picks=picks[k])
            for k,v in paths.items()}


def describe(v, minimum=0.):
    return [int(v[i]>v[0]) for i in (21,42,H)] + [extrema(v, minimum)[1]]


def blocks(p, offset):
    start = max(MINIMUM-1, p.index.searchsorted(R["primaryStart"]))+offset
    result = []
    for i in range(start, len(p)-H, H):
        grid = p.index[i:i+H+1]
        paths, _ = project(p.iloc[:i+1], grid)
        truth = describe(np.log(p.iloc[i:i+H+1].to_numpy()), np.log1p(.03))
        calls = [describe(paths[k]) if k in paths else None for k in R["test"]]
        result.append([day(grid[0]), day(grid[-1]), truth, *calls])
    return result


def score(rows, j):
    pairs = [(a[2], a[3+j], a[3]) for a in rows if a[3+j] is not None]
    def hits(k):
        return sum(t[3] is not None and b[k][3] is not None and abs(b[k][3]-t[3])<=5
                   for t,*b in pairs)
    correct = [sum(t[h]==m[h] for t,m,b in pairs) for h in range(3)]
    return dict(n=len(pairs), abstain=len(rows)-len(pairs), up=sum(t[2] for t,m,b in pairs),
                right=correct[2], earlier=correct[:2], base=sum(t[2]==b[2] for t,m,b in pairs),
                lows=sum(t[3] is not None for t,m,b in pairs), hits=hits(0), baseHits=hits(1))


def market_data(root, market):
    raw = json.loads((root/"updown-cnt-info.json").read_bytes())["kospi"]
    b = pd.DataFrame(raw)
    b.index = pd.to_datetime(b.std_date)
    assert b.index.is_unique and b.index.is_monotonic_increasing
    b = b.reindex(market.index)
    diff = (b.end_price.astype(float)-market.close).abs()
    bad = diff>R["marketTolerance"]
    width = (b.up_cnt-b.down_cnt).where(~bad)
    us = pd.read_csv(root/"vix.csv")
    us.index = pd.to_datetime(us.DATE, format="%m/%d/%Y")
    assert us.index.is_monotonic_increasing and us.index.is_unique
    _, w, v = R["laggedWindows"]
    table = pd.DataFrame(index=market.index)
    table["breadth"] = width.shift(1).rolling(w).sum()
    table["through"] = market.index.to_series().shift()
    # A US date matching the Korean decision date is still in the future.
    lag = us.index.searchsorted(market.index, side="left")-1
    assert lag.min()>=v
    table["us"] = us.index[lag]
    table["delta"] = us.CLOSE.to_numpy()[lag]-us.CLOSE.to_numpy()[lag-v]
    assert (table.us<table.index).all()
    return table, [day(t) for t in market.index[bad]]


def bottom(p, d):
    y = p.loc[p.index>d].iloc[:H]
    assert len(y)==H
    return int(y.argmin())+1


def panel(root, stocks, market, frozen):
    info, bad = market_data(root, market)
    rows, excluded = [], []
    for asset in frozen:
        code = asset["code"]
        p = stocks[code]
        f = load(root, code+"-flow").institution
        if code=="005930":
            f.loc[:"2018-05-03"] *= 50
        buy = f.reindex(market.index).shift().rolling(R["laggedWindows"][0]).sum()
        for a in asset["rows"]:
            if a["date"]<R["panelStart"]:
                continue
            d = pd.Timestamp(a["date"])
            x = info.loc[d]
            if x.isna().any() or pd.isna(buy[d]) or (d-x.us).days>6:
                excluded.append([code, day(d)])
                continue
            assert day(x.through)==a["through"] and bool(buy[d]>0)==a["buy"]
            grid = p.index[p.index>=d][:H+1]
            assert day(grid[1])==a["start"] and day(grid[-1])==a["end"]
            paths, _ = project(p.loc[:d], grid)
            cycle = paths.get("weighted")
            expected = int(cycle[1:].argmin())+1 if cycle is not None else None
            low = bottom(p, d)
            peers = [bottom(q, d) for k,q in stocks.items() if k not in (code, "KOSPI")
                     and d in q.index and q.index[q.index>d][:H].equals(grid[1:])]
            vix, breadth = bool(x.delta<0), bool(x.breadth>0)
            joint = vix and breadth and a["buy"]
            # Post-hoc lag check. Keep the trade fixed and move all three inputs back
            # to the previous Korean decision date, including its last known US close.
            prev = info.loc[x.through]
            lagged = None
            if not prev.isna().any() and pd.notna(buy[x.through]) and (x.through-prev.us).days<=6:
                lagged = bool(prev.delta<0 and prev.breadth>0 and buy[x.through]>0)
            early = expected is not None and expected<=R["bottomDays"]
            rows.append(dict(code=code, date=day(d), through=day(x.through), us=day(x.us),
                             net=int(x.breadth), delta=round(x.delta, 3), vix=vix, breadth=breadth,
                             institution=a["buy"], market=vix and breadth, joint=joint, cycle=early,
                             jointCycle=joint and early, prediction=expected, low=low, lagged=lagged,
                             draw=a["low"],
                             near=low<=R["bottomDays"], peerN=len(peers),
                             peerHits=sum(v<=R["bottomDays"] for v in peers),
                             **{k:a[k] for k in ("end","r63","mdd","recovery")}))
    return rows, excluded, bad


def summarize(rows):
    def med(a):
        return round(float(np.median(a)),2) if a else None
    ret = [r["r63"] for r in rows]
    matched = [r for r in rows if r["peerN"]]
    return dict(n=len(rows), near=sum(r["near"] for r in rows), up=sum(v>0 for v in ret),
                median=med(ret), mean=round(float(np.mean(ret)),2) if ret else None,
                worst=min((r["mdd"] for r in rows), default=None),
                draw=med([r["draw"] for r in rows]),
                recovery=med([r["recovery"] for r in rows if r["recovery"] is not None]),
                unrecovered=sum(r["recovery"] is None for r in rows),
                matched=len(matched), matchedNear=sum(r["near"] for r in matched),
                peers=round(100*float(np.mean([r["peerHits"]/r["peerN"] for r in matched])),1) if matched else None)

def paired_years(audits):
    # Keep all names from a calendar year together. Do not pool the staggered grids.
    rows = [r for name,grids in audits.items() if name!="KOSPI" for r in grids[0]]
    def hit(x,y):
        return int(x is not None and y is not None and abs(x-y)<=5)
    years = sorted(set(a[0][:4] for a in rows))
    draws = np.random.default_rng(63).integers(len(years),size=(10000,len(years)))
    results = {}
    for j,key in enumerate(R["test"]):
        counts = np.zeros((len(years), 4), dtype=int)
        for start,_,truth,*calls in rows:
            call = calls[j]
            if call is None:
                continue
            i = years.index(start[:4])
            counts[i,0] += int(call[2]==truth[2])-truth[2]
            counts[i,1] += 1
            if truth[3] is not None:
                counts[i,2] += hit(call[3],truth[3])-hit(calls[0][3],truth[3])
                counts[i,3] += 1
        samples = counts[draws].sum(axis=1)
        results[key] = [np.percentile(100*samples[:,i]/samples[:,i+1],[2.5,97.5]).round(2).tolist()
                        for i in (0,2)]
    return results


def build(root, check=False):
    market = load(root,"KOSPI")
    stocks = dict(KOSPI=market.close)
    for code in NAMES:
        prices = load(root,code)
        stocks[code] = prices.close[prices.volume>0]
    audits, tests, views = {}, {}, {}
    for code,p in stocks.items():
        grids = [blocks(p, offset) for offset in R["offsets"]]
        audits[code] = grids
        tests[code] = [{key:score(rows,j) for j,key in enumerate(R["test"])} for rows in grids]
        if code in ("KOSPI","005930","000660"):
            views[code] = replay(p)
            if check:
                altered = p.copy()
                altered.loc["2026-11":] *= 10
                assert replay(altered)==views[code]
                altered.loc["2022":] *= 10
                for a,b in zip(grids[0],blocks(altered,0)):
                    if a[0]<R["split"]:
                        assert a[3:]==b[3:]
    rows, excluded, bad = panel(root, stocks, market, archive("flow-data.js"))
    groups = {k:summarize([r for r in rows if k=="all" or r[k]]) for k in R["groups"]}
    delayed = summarize([r for r in rows if r["lagged"]])
    return dict(replay=views, tests=tests, panel=rows, excluded=excluded, bad=bad,
                groups=groups, delayed=delayed, intervals=paired_years(audits)), audits


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    raw = args.root/"updown-cnt-info.json"
    if args.fetch and not raw.exists():
        response = requests.get(BREADTH,timeout=60)
        response.raise_for_status()
        response.json()["kospi"]
        raw.write_bytes(response.content)
    result, audit = build(args.root, args.check)
    def encode(v):
        return json.dumps(v, allow_nan=False, separators=(",",":"))
    for path, body in [(ROOT/"confirmation-data.js", "const confirmationData="+encode(result)+";"),
                       (HERE/"confirmation-audit.json", encode(audit))]:
        if args.check:
            assert path.read_text(encoding="utf8").strip()==body
        else:
            path.write_text(body+"\n",encoding="utf8")
    print(result["bad"],result["excluded"])
    for key, group in result["groups"].items():
        print(key,group)
    for code, models in result["replay"].items():
        print(code,models.get("weighted",{}).get("picks"),
              [k for k,v in models.items() if v["path"][71]>v["path"][26]])
