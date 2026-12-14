"""Which institutional categories bought before closes recovered after a panic?"""
import argparse
from collections import Counter
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd
import requests

from collect_flow import NAMES
from context import matching
from early import stats
from panic import day, load, rnd, weekly
from projection import ROOT

RULE = json.loads(Path(__file__).with_name("desks-rules.json").read_text())
ACTORS = RULE["actors"]
COLUMNS = [k+"_net" for k in ACTORS]
PARTS = [k+"_net" for k in ("pension", "trust", "privateequity", "financial",
                              "insurance", "bank", "other_finance")]
HOLD = RULE["hold"]
assert HOLD == 63 and RULE["near"] == 5


def source(root, fetch):
    file = root/"investors.zip"
    if fetch and not file.exists():
        r = requests.get("https://codeload.github.com/chanrran/stock_db/zip/"+RULE["source"], timeout=90)
        r.raise_for_status()
        file.write_bytes(r.content)
    with ZipFile(file) as z:
        assert z.comment.decode() == RULE["source"]
        for name in sorted(z.namelist()):
            if "/data/" not in name or not name.endswith(".csv"):
                continue
            code, title = Path(name).stem.split("_", 1)
            with z.open(name) as f:
                p = pd.read_csv(f, parse_dates=["date"], index_col="date").loc[:RULE["cutoff"]]
            yield code, title, p


def quality(p):
    raw = p.filter(regex="_net$")
    invalid = raw.isna().any(axis=1) | raw.abs().sum(axis=1).eq(0)
    invalid |= raw.abs().gt(p.volume, axis=0).any(axis=1)
    invalid |= p[PARTS].sum(axis=1).ne(p.institution_net)
    return invalid


def observe(block):
    # D0..D(n+1). Only prices are observed on the last day.
    past = block.iloc[1:-1]
    prices = block.close.to_numpy()
    values = 100*(prices[1:]/prices[0]-1)
    ratio = 100*past[COLUMNS].sum()/past.volume.sum()
    flow = [round(float(x), 9) for x in ratio]
    assert all(np.sign(x) == np.sign(y) for x,y in zip(flow,ratio))
    result = dict(origin=day(block.index[0]), through=day(past.index[-1]), date=day(block.index[-1]),
                  flow=flow, peak=rnd(values.max()), last=rnd(values[-1]))
    assert (result["peak"] <= 0) == (prices[1:].max() <= prices[0])
    return result


def trade(p, market):
    entry = p.open.iloc[0]
    track = np.r_[entry, p.close.to_numpy()]
    low = int(track.argmin())
    back = np.flatnonzero(track[low:] >= entry)
    start, end = p.index[0], p.index[-1]
    assert len(p) == HOLD and entry > 0 and (track > 0).all()
    return dict(start=day(start), end=day(end), r63=rnd(100*(track[-1]/entry-1)),
                market=rnd(100*(market.at[end,"close"]/market.at[start,"open"]-1)),
                lowDay=int(track[1:].argmin()+1), low=rnd(100*(track.min()/entry-1)),
                recovery=int(back[0]) if back.size else None,
                mdd=rnd(100*(track/np.maximum.accumulate(track)-1).min()))


def study(root, code, p, market, windows, check):
    assert p.index.is_unique and p.index.equals(market.loc[p.index[0]:RULE["cutoff"]].index),code
    traded = p[p.volume>0]
    bars = weekly(traded.close).iloc[26:].loc[RULE["start"]:]
    invalid = quality(p)
    if code in NAMES:
        naver = load(root,code+"-flow").institution.reindex(p.index)
    for n, w in windows.items():
        if check:
            lagged = p[COLUMNS].shift().rolling(n).sum().div(p.volume.shift().rolling(n).sum(),axis=0)
        for origin in bars.loc[bars["first"],"date"]:
            w["total"] += 1
            i = p.index.get_loc(origin)
            j = i+n+1
            reason = None
            if j+1 >= len(p):
                reason = "short"
            elif (p.volume.iloc[i:j+1] <= 0).any() or p.open.iloc[j+1] <= 0 or p.volume.iloc[j+1] <= 0:
                reason = "halt"
            elif invalid.iloc[i+1:j].any():
                reason = "flow"
            else:
                start = traded.index.searchsorted(p.index[j+1])
                path = traded.iloc[start:start+HOLD]
                if len(path) < HOLD:
                    reason = "short"
            if reason:
                w["excluded"][reason] += 1
                continue
            obs = p.iloc[i:j+1]
            row = observe(obs)
            if check:
                changed = obs.copy()
                changed.loc[obs.index[-1],COLUMNS] = 10**12
                assert observe(changed) == row
                assert np.allclose(row["flow"], 100*lagged.iloc[j], rtol=0, atol=1e-8)
                assert path.index[0] == p.index[j+1]
            if code in NAMES:
                x = p.institution_net.iloc[i+1:j]
                y = naver.iloc[i+1:j]
                row["match"] = bool(x.eq(y).all())
                row["sameSign"] = bool(y.notna().all() and (x.sum()>0) == (y.sum()>0))
            row.update(code=code, **trade(path,market))
            if n==5 and row["peak"]<=0 and row["flow"][0]>0:
                late = p.iloc[i+12]
                row["wait"] = None
                if late.open>0 and late.volume>0:
                    row["wait"] = dict(date=day(p.index[i+12]),
                                       move=rnd(100*(late.open/path.open.iloc[0]-1)),
                                       ret=rnd(100*(path.close.iloc[-1]/late.open-1)))
            w["rows"].append(row)


def walk(rows, i):
    counts = dict(n=0, up=0, base=0, hit=0, fallback=0)
    def vote(g):
        return 2*sum(x["r63"]>0 for x in g) >= len(g)
    for year in range(RULE["walk"],int(RULE["cutoff"][:4])+1):
        train = [r for r in rows if int(r["end"][:4]) < year]
        base = vote(train)
        groups = {b:[r for r in train if (r["flow"][i]>0)==b] for b in (True,False)}
        for r in rows:
            if int(r["date"][:4]) != year:
                continue
            g = groups[r["flow"][i]>0]
            fallback = len(g)<RULE["minimum"]
            up = r["r63"] > 0
            counts["n"] += 1
            counts["up"] += up
            counts["base"] += base == up
            counts["hit"] += (base if fallback else vote(g)) == up
            counts["fallback"] += fallback
    return counts


def metrics(g):
    return dict(stats(g),beat=sum(r["r63"]>r["market"] for r in g))


def compare(rows,i):
    a,b = [[r for r in rows if (r["flow"][i]>0)==flag] for flag in (True,False)]
    return dict(buy=metrics(a),rest=metrics(b))


def report(rows,i):
    result = compare(rows,i)
    months = sorted({r["date"][:7] for r in rows})
    counts = np.zeros((len(months),4))
    for r in rows:
        j = months.index(r["date"][:7])
        k = 0 if r["flow"][i]>0 else 2
        counts[j,k] += 1
        counts[j,k+1] += r["r63"]>0
    rng = np.random.default_rng(RULE["seed"])
    sample = rng.integers(len(months),size=(RULE["replicates"],len(months)))
    n,x,m,y = counts[sample].sum(axis=1).T
    assert n.min() and m.min()
    result["band"] = [rnd(t) for t in np.percentile(100*(x/n-y/m),[2.5,97.5])]
    result["walk"] = walk(rows,i)
    return result


def show(rows):
    def pair(g):
        s = metrics(g)
        return f"{s['up']}/{s['n']} {s['median']}"
    for label,g in [
        ("main",rows), ("early",[r for r in rows if r["end"]<RULE["split"]]),
        ("late",[r for r in rows if r["date"]>=RULE["split"]]),
        ("institution+",[r for r in rows if r["flow"][0]>0]),
        ("retail-",[r for r in rows if r["flow"][5]<0]),
        ("foreign-",[r for r in rows if r["flow"][6]<0])]:
        print(label,len(g),*[pair([r for r in g if r["flow"][i]>0])+" vs "+
                             pair([r for r in g if r["flow"][i]<=0]) for i in range(4)])


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("--fetch",action="store_true")
    cli.add_argument("--check",action="store_true")
    args = cli.parse_args()
    market = load(args.root,"KOSPI")
    names = {}
    windows = {n:dict(rows=[],excluded=Counter(),total=0) for n in RULE["days"]}
    for code,title,p in source(args.root,args.fetch):
        assert code not in names
        names[code] = title
        study(args.root,code,p,market,windows,args.check)
    assert len(names)==199 and set(NAMES)<=names.keys()
    for n,w in windows.items():
        original = [r for r in w["rows"] if r["code"] in NAMES]
        rows = [r for r in w["rows"] if r["peak"]<=0 and r["code"] not in NAMES]
        w["results"] = {k:report(rows,i) for i,k in enumerate(ACTORS)}
        matched = [dict(origin=r["origin"], buy=r["flow"][0]>0, up=r["r63"]>0,
                        alpha=r["r63"]-r["market"]) for r in rows]
        w["matched"] = matching(matched,["origin"])
        print("same day",w["matched"])
        if n==5:
            paired = [r for r in rows if r.get("wait")]
            print("D7 v D12",len(paired),sum(r["r63"]>r["wait"]["ret"] for r in paired),
                  np.median([r["r63"] for r in paired]),np.median([r["wait"]["ret"] for r in paired]))
        print(n,w["total"],w["excluded"],len(original),sum(r["match"] for r in original),
              sum(r["sameSign"] for r in original),len({r["code"] for r in rows}))
        show(rows)
        for k,result in w["results"].items():
            print(k,result["band"],result["walk"])
    body = dict(names=names,core=list(NAMES),actors=ACTORS,windows=windows)
    js = "const desksData="+json.dumps(body,ensure_ascii=False,allow_nan=False,separators=(",",":"))+";\n"
    file = ROOT/"desks-data.js"
    if args.check:
        assert file.read_text(encoding="utf8")==js
    else:
        file.write_text(js,encoding="utf8")


if __name__ == "__main__":
    main()
