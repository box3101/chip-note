"""Same D12 entry, fixed or conditional exits over a common 126-session horizon."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
from statistics import median

import numpy as np
import pandas as pd

from absorb import sources
from collect_flow import NAMES
from panic import day, load, rnd
from projection import ROOT, archive

HORIZON = 126


def flags(p):
    # On day t only flows released through day t-1 are used.
    net = p.institution.shift().rolling(10).sum()
    weak = net.le(0)
    down = p.close.lt(p.close.shift().rolling(20).min())
    below = p.close.le(p.close.rolling(20).mean())
    return pd.DataFrame(dict(net=net,flow=weak,price=down,both=weak & down,either=weak | down,
                             delay=weak.shift(fill_value=False) & down,extend=below | weak,below=below))


def sell(p,signals):
    # bar n is 1-based. A signal after bar n executes at open n+1.
    start = p.open.iloc[0]
    close = p.close.to_numpy()
    def record(n,at_open):
        prices = np.r_[start,close[:n-1],p.open.iloc[n-1] if at_open else close[n-1]]
        assert prices.min()>0
        i = int(prices.argmin())
        recovery = np.flatnonzero(prices[i:]>=start)
        return dict(n=n,open=at_open,ret=round(float(100*(prices[-1]/start-1)),8),
                    low=rnd(100*(prices[i]/start-1)),back=int(recovery[0]) if len(recovery) else None,
                    mdd=rnd(100*(prices/np.maximum.accumulate(prices)-1).min()),
                    give=rnd(100*(prices.max()-prices[-1])/start))
    out = {f"d{n}":record(n,False) for n in (63,70,HORIZON)}
    out["d64"] = record(64,True)
    for key in ("flow","price","both","either","extend","delay"):
        mask = signals[key].iloc[:-1].to_numpy(copy=True)
        if key=="extend":
            mask[:62] = False
        hits = np.flatnonzero(mask)
        out[key] = record(int(hits[0])+2,True) if hits.size else out["d126"]
    return out


def verify(p,i,s,out):
    # Recompute directly with raw slices truncated at each decision.
    first = {}
    for n in range(1,HORIZON):
        j = i+n-1
        x = p.close.iloc[j-20:j+1].to_numpy()
        f = p.institution.iloc[j-11:j].to_numpy()
        weak = f[1:].sum()<=0
        down = x[-1]<min(x[:-1])
        tests = dict(flow=weak,price=down,both=weak and down,either=weak or down,
                     delay=down and f[:-1].sum()<=0,extend=n>=63 and (weak or x[-1]*20<=sum(x[1:])))
        for k,v in tests.items():
            if v:
                first.setdefault(k,n+1)
        assert np.isclose(s.net.iloc[n-1],f[1:].sum(),equal_nan=True)
    for k in tests:
        assert out[k]["n"]==first.get(k,HORIZON) and out[k]["open"]==(k in first)


def controls(rows):
    # Equal weight per eligible trade. Other trades supply only the exit schedule.
    peers, months = defaultdict(list), defaultdict(list)
    for r in rows:
        peers[r["code"]].append(r)
        months[r["start"][:7]].append(r["out"]["both"]["ret"]-r["out"]["d63"]["ret"])
    paired = []
    for g in peers.values():
        if len(g)<2:
            continue
        for r in g:
            comparator = []
            for other in g:
                if other is r:
                    continue
                exit_at = other["out"]["both"]
                n = exit_at["n"]
                value = r["opens"][n-1]/10000 if exit_at["open"] else r["close"][n+19]
                path = np.array([100]+[100+x for x in r["close"][20:19+n]]+[100+value])
                comparator.append([value,100*(path/np.maximum.accumulate(path)-1).min()])
            own = r["out"]["both"]
            paired.append([own["ret"],own["mdd"],*np.mean(comparator,axis=0),r["out"]["d63"]["mdd"]])
    rng = np.random.default_rng(9231)
    buckets = list(months.values())
    draws = [np.median([x for i in sample for x in buckets[i]]) for sample in
             rng.integers(len(buckets),size=(5000,len(buckets)))]
    return dict(n=len(paired),means=[rnd(x) for x in np.mean(paired,axis=0)],months=len(buckets),
                band=[rnd(x) for x in np.percentile(draws,[2.5,97.5])])


def build(root,check):
    history = archive("absorb-data.js")
    market = load(root,"KOSPI")
    rows,short,names = [],[],{}
    for code,name,raw in sources(root):
        names[code] = name
        p = raw.loc[raw.volume>0]
        sig = flags(p)
        for q in history["rows"]:
            if q["code"]!=code or not q["buy"]:
                continue
            i = p.index.get_loc(q["dates"][12])
            path = p.iloc[i:i+HORIZON]
            assert day(path.index[62])==q["end"]
            basic = dict(code=code,origin=q["origin"],start=day(path.index[0]),core=code in NAMES)
            if len(path)<HORIZON:
                short.append(dict(**basic,n=len(path)))
                continue
            s = sig.iloc[i:i+HORIZON]
            assert sig.net.iloc[i-1]==q["inst"][10] and i>=20
            out = sell(path,s)
            assert rnd(out["d63"]["ret"])==q["trades"][12][0]
            if check:
                verify(p,i,s,out)
            start = path.open.iloc[0]
            first = market.index.get_loc(path.index[0])
            ids = market.index.get_indexer(path.index)
            assert (ids>=0).all()
            offsets = ids-first-np.arange(HORIZON)
            # net[0] is the previous session's input, net[1] the first holding close's.
            net = [None if pd.isna(x) else int(x) for x in sig.net.iloc[i-1:i+125]]
            strong = False if s.below.iloc[62] else None if net[63] is None else net[63]>0
            rows.append(dict(**basic,first=first,skip=offsets.tolist() if offsets.any() else None,
                             end=day(path.index[-1]),net=net,out=out,strong=strong,
                             opens=np.rint(1e6*(path.open.to_numpy()/start-1)).astype(int).tolist(),
                             close=(100*(p.close.iloc[i-20:i+HORIZON]/start-1)).round(8).tolist(),
                             forward=rnd(100*(path.close.iloc[-1]/path.open.iloc[63]-1)),
                             market=rnd(100*(market.close.iloc[ids[-1]]/market.open.iloc[first]-1))))
    assert len(rows)+len(short)==822
    walk,control = {},{}
    for code in ("000660","005930","extra"):
        g = [r for r in rows if (not r["core"] if code=="extra" else r["code"]==code)]
        walk[code] = []
        for r in g:
            year = r["start"][:4]
            if year<("2020" if code=="extra" else "2011"):
                continue
            diff = [t["out"]["both"]["ret"]-t["out"]["d63"]["ret"] for t in g if t["end"][:4]<year]
            pick = "both" if len(diff)>=3 and median(diff)>0 else "d63"
            walk[code].append([r["code"]+r["origin"],pick])
        control[code] = controls(g)
        print(code,len(g),"strong",sum(bool(x["strong"]) for x in g),control[code])
    return dict(rows=rows,short=short,names=names,calendar=[day(d) for d in market.index],walk=walk,control=control)


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("--check",action="store_true")
    args = cli.parse_args()
    study = build(args.root,args.check)
    body = "const exitData="+json.dumps(study,ensure_ascii=False,allow_nan=False,separators=(",",":"))+";\n"
    target = ROOT/"exit-data.js"
    if args.check:
        assert target.read_text(encoding="utf8")==body
    else:
        target.write_text(body,encoding="utf8")
