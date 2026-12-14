"""Observe D1..8 after the panic. Anchor comparisons at D12's 63rd close."""
import argparse
import json
from pathlib import Path
from statistics import median

import numpy as np

from collect_flow import NAMES
from desks import source, quality
from panic import day, load, rnd
from pressure import inputs
from projection import ROOT, archive


def sources(root):
    for code,name in NAMES.items():
        p,_ = inputs(root,code,False)
        yield code,name,p.rename(columns={"lo":"low"})
    for code,name,p in source(root,False):
        if code not in NAMES:
            p.loc[quality(p),["institution_net","foreign_net"]] = np.nan
            yield code,name,p.rename(columns={"institution_net":"institution","foreign_net":"foreign"})


def detect(obs):
    # obs starts on D1. No price after the flow observation day enters this loop.
    hits = {}
    acc = 0
    for i,x in enumerate(obs.itertuples(),1):
        acc += x.institution
        if acc<=0 or x.institution<=0:
            continue
        hits.setdefault("first",i)
        if i>=2:
            prev = obs.institution.iloc[i-2]
            hits.setdefault("two" if prev>0 else "turn",i)
        if x.foreign<0:
            hits.setdefault("cross",i)
        if x.surge>=1.5 and x.low<x.prev<=x.close:
            hits.setdefault("absorb",i)
        if i>=6:
            def rate(g):
                return g.institution.sum()/g.volume.sum()
            if rate(obs.iloc[i-3:i])>max(0,rate(obs.iloc[i-6:i-3])):
                hits.setdefault("speed",i)
    return hits


def outcome(prices,entry,market):
    track = np.r_[entry,prices]
    low = int(track.argmin())
    back = np.flatnonzero(track[low:]>=entry)
    return [rnd(100*(track[-1]/entry-1)),rnd(100*(track[low]/entry-1)),
            rnd(100*(track/np.maximum.accumulate(track)-1).min()),
            int(back[0]) if back.size else None,rnd(market)]


def study(code,p,market,group,check):
    traded = p.loc[p.volume>0].copy()
    traded["prev"] = traded.close.shift()
    traded["surge"] = traded.volume/traded.volume.shift().rolling(20).mean()
    traded["breakout"] = traded.close>traded.close.shift().rolling(5).max()
    for q in group:
        i = traded.index.get_loc(q["origin"])
        path = traded.iloc[i:i+75]
        assert len(path)==75 and day(path.index[74])==q["end"] and day(path.index[12])==q["start"]
        assert path.index[:13].equals(market.loc[path.index[0]:path.index[12]].index)
        obs = path.iloc[1:11]
        assert obs[["institution","foreign","surge"]].notna().all().all()
        hit = detect(obs.iloc[:8])
        if check:
            for k in range(1,9):
                assert detect(obs.iloc[:k])=={key:j for key,j in hit.items() if j<=k}
                assert np.isclose(traded.volume.iloc[i+k-20:i+k].mean()*obs.surge.iloc[k-1],obs.volume.iloc[k-1])
        def cumulative(key):
            return [0]+obs[key].cumsum().astype(int).tolist()
        base = path.close.iloc[0]
        def relative(x):
            return round(100*(float(x)/base-1),8)
        # Position after the 10-day window is a separate label only, never a trading input.
        j = p.index.get_loc(q["origin"])
        future = p.iloc[j+11:j+21]
        valid = future.institution.notna().all() and future.volume.gt(0).all()
        follow = bool(future.institution.sum()>0) if valid else None
        close = path.close.to_numpy()
        opens = path.open.to_numpy()
        assert min(opens[3:13])>0
        trades = [None]*3
        for k in range(3,13):
            m = 100*(market.close[path.index[-1]]/market.open[path.index[k]]-1)
            trades.append(outcome(close[k:],opens[k],m))
        assert trades[12][:4]==[q[key] for key in ("r63","low","mdd","recovery")]
        assert trades[12][4]==q["market"]
        yield dict(code=code,core=code in NAMES,origin=q["origin"],end=q["end"],hit=hit,
                   dates=[day(d) for d in path.index[:13]],inst=cumulative("institution"),
                   foreign=cumulative("foreign"),vol=cumulative("volume"),
                   ratio=[None]+obs.surge.round(9).tolist(),dip=[None]+(obs.low<obs.prev).tolist(),
                   close=[relative(x) for x in close[:12]],open=[relative(x) for x in opens[:13]],
                   last=relative(close[-1]),breakout=path.breakout.iloc[:12].tolist(),
                   buy=bool(obs.institution.sum()>0),tail=bool(obs.institution.iloc[8:].sum()>0),
                   follow=follow,trades=trades)


def walk(rows,start):
    def vote(g):
        return 2*sum(x["trades"][12][0]>0 for x in g)>=len(g)
    n = always = base = classified = 0
    for year in range(start,2027):
        past = [x for x in rows if int(x["end"][:4])<year]
        test = [x for x in rows if int(x["origin"][:4])==year]
        for side in (False,True):
            g = [r for r in past if ("two" in r["hit"])==side]
            choice = vote(g if len(g)>=3 else past)
            pool = vote(past)
            for r in test:
                if ("two" in r["hit"])!=side:
                    continue
                up = r["trades"][12][0]>0
                n += 1
                always += up
                base += pool==up
                classified += choice==up
    return [n,always,base,classified]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    events = archive("pressure-data.js")["rows"]+[q for q in archive("desks-data.js")["windows"]["10"]["rows"]
                                                if q["code"] not in NAMES]
    market = load(args.root,"KOSPI")
    names,rows = {},[]
    for code,name,p in sources(args.root):
        names[code] = name
        rows.extend(study(code,p,market,[q for q in events if q["code"]==code],args.check))
    assert len(rows)==len(events)==1924 and len(names)==199
    votes = {}
    for code in ["000660","005930","extra"]:
        g = [r for r in rows if (not r["core"] if code=="extra" else r["code"]==code)]
        votes[code] = walk(g,2020 if code=="extra" else 2011)
        for key in ["first","two","turn","cross","absorb","speed"]:
            a = [x for x in g if key in x["hit"]]
            ret = [x["trades"][x["hit"][key]+2][0] for x in a]
            print(code,key,len(a),sum(x["buy"] for x in a),sum(v>0 for v in ret),rnd(median(ret)) if a else None)
    file = ROOT/"absorb-data.js"
    js = "const absorbData="+json.dumps(dict(names=names,rows=rows,walk=votes),ensure_ascii=False,
                                       allow_nan=False,separators=(",",":"))+";\n"
    if args.check:
        assert file.read_text(encoding="utf8")==js
    else:
        file.write_text(js,encoding="utf8")


if __name__=="__main__":
    main()
