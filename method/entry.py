"""Monthly watchlist -> panic -> nine weekly decision points. No broker integration."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median

import numpy as np
import pandas as pd

from curve import project
from desks import RULE, quality, source, trade
from panic import day, load, rnd, weekly
from paunch import vix_fix
from projection import ROOT, archive

FILTERS = dict(buy=["buy"], fear=["fear"], turn=["turn"], cycle=["cycle"],
               fearBuy=["fear","buy"], confirm=["buy","turn"],
               three=["fear","buy","turn"], four=["fear","buy","turn","cycle"])


def close_out(path, mask):
    hits = np.flatnonzero(mask[:-1])
    if not hits.size:
        return None
    k = int(hits[0])
    entry = path.open.iloc[0]
    out = path.open.iloc[k+1]
    curve = np.r_[entry,path.close.iloc[:k+1],out]
    return dict(trigger=day(path.index[k]),date=day(path.index[k+1]),held=k+1,
                ret=rnd(100*(out/entry-1)),mdd=rnd(100*(curve/np.maximum.accumulate(curve)-1).min()))


def decision(p, ix, origin, date, w, weekly_turn, net, fix, threshold):
    history = p.close.to_numpy()[:ix+1]
    curve = None
    if ix>=195:
        wave = project(history,ix,1,h=63)
        curve = bool(wave[-1]>wave[0])
    limit = threshold.loc[origin:date]
    hits = limit.index[fix.loc[origin:date]>=limit]
    unknown = bool(limit.isna().any())
    fear = True if len(hits) else (None if unknown else False)
    amount = net.at[date]
    amount = None if pd.isna(amount) else int(amount)
    return dict(date=day(date),net=amount,buy=amount>0 if amount is not None else None,
                through=day(p.index[ix-1]) if amount is not None else None,
                turn=bool(weekly_turn) if not w.isna().any() else None,cycle=curve,
                fear=fear,unknown=unknown,fearDay=day(hits[0]) if len(hits) else None)


def verify(t,p,raw,origin,ix):
    # Independent, truncated checks against the daily observations.
    h = p.iloc[:ix+1]
    c = h.close.to_numpy()
    d = h.index[-1]
    if t["cycle"] is not None:
        def b(k):
            return sum(100*(c[k-132]/c[k-132-n]-1) for n in (21,42,63))/3
        assert (b(ix+63)>b(ix))==t["cycle"]
    last = h.close.resample("W-FRI").last().tail(3)
    if t["turn"] is not None:
        assert (last.iloc[-1]>last.iloc[:2].max())==t["turn"]
    past = raw.loc[raw.index<d].tail(20)
    if t["buy"] is not None:
        assert t["through"]==day(past.index[-1]) and t["net"]==int(past.institution_net.sum())
    start = h.index.get_loc(origin)
    first = None
    if ix>=273:
        left = max(0,start-273)
        cap = np.lib.stride_tricks.sliding_window_view(c[left:],22).max(axis=1)
        values = 100*(1-h.low.to_numpy()[left+21:]/cap)
        windows = np.lib.stride_tricks.sliding_window_view(values,253)
        hits = np.flatnonzero(windows[:,-1]>=np.percentile(windows[:,:-1],95,axis=1))
        if hits.size:
            first = day(h.index[left+273+hits[0]])
    assert t["fearDay"]==first and t["unknown"]==(start<273)
    path = p.iloc[ix+1:ix+64]
    assert t["start"]==day(path.index[0]) and t["end"]==day(path.index[-1])
    for k in ("trend","stop"):
        trigger = next((i for i in range(62) if
            (path.close.iloc[i]<p.close.iloc[ix+1+i-20:ix+1+i].min() if k=="trend"
             else 10*path.close.iloc[i]<=9*path.open.iloc[0])),None)
        if trigger is None:
            assert t[k] is None
        else:
            assert t[k]["trigger"]==day(path.index[trigger])
            assert t[k]["date"]==day(path.index[trigger+1])
            assert t[k]["ret"]==rnd(100*(path.open.iloc[trigger+1]/path.open.iloc[0]-1))


def events_for(code, raw, market, pools, excluded, check):
    p = raw.loc[raw.volume>0]
    bars = weekly(p.close)
    fix,threshold = vix_fix(p)
    valid = ~(quality(raw) | raw.volume.le(0))
    net = raw.institution_net.where(valid).shift(1).rolling(20).sum()
    down = p.close < p.close.shift(1).rolling(20).min()
    for friday,r in bars.iloc[26:].loc[RULE["start"]:].query("first").iterrows():
        origin = r.date
        month = str(origin.to_period("M")-1)
        if code not in pools[month]:
            continue
        weeks = bars.loc[friday:].iloc[:9]
        if len(weeks)<9:
            excluded["short"] += 1
            continue
        if weeks.date.isna().any():
            excluded["gap"] += 1
            continue
        positions = p.index.get_indexer(weeks.date)
        if positions[-1]+63>=len(p):
            excluded["short"] += 1
            continue
        if (p.open.iloc[positions[0]+1:positions[-1]+64]<=0).any() or (market.loc[p.index[positions+1],"open"]<=0).any():
            excluded["open"] += 1
            continue
        horizon = positions[0]+63
        assert positions[-1]<horizon
        trades = []
        for ix,(stamp,bar) in zip(positions,weeks.iterrows(),strict=True):
            path = p.iloc[ix+1:ix+64]
            entry = path.open.iloc[0]
            info = decision(p,ix,origin,bar.date,bars.loc[:stamp,"price"].tail(3),bar.turn,net,fix,threshold)
            t = dict(**info,**trade(path,market),open=int(entry),
                     common=rnd(100*(p.close.iloc[horizon]/entry-1)),
                     stop=close_out(path,path.close.to_numpy()*10<=9*entry),
                     trend=close_out(path,down.iloc[ix+1:ix+64].to_numpy()))
            if check:
                verify(t,p,raw,origin,ix)
            trades.append(t)
        signals = {k:next((i for i,t in enumerate(trades) if all(t[f] for f in flags)),-1)
                   for k,flags in FILTERS.items()}
        yield dict(code=code,origin=day(origin),trades=trades,signals=signals)


def build(root,check):
    study = archive("watch-data.js")
    pools = {m["date"][:7]:{x["code"] for x in m["list"]} for m in study["months"]}
    market = load(root,"KOSPI")
    excluded = Counter()
    rows = []
    for code,name,raw in source(root,False):
        if code in study["names"]:
            rows.extend(events_for(code,raw,market,pools,excluded,check))
    rows.sort(key=lambda r:(r["origin"],r["code"]))
    walk = []
    for year in range(2020,2027):
        prior = [r for r in rows if int(r["trades"][-1]["end"][:4])<year]
        scores = [median(r["trades"][j]["r63"] for r in prior) for j in range(9)]
        walk.append(dict(year=year,n=len(prior),week=scores.index(max(scores))))
    return dict(rows=rows,excluded=dict(excluded),total=len(rows)+sum(excluded.values()),
                names=study["names"],filters=FILTERS,walk=walk)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    result = build(args.root,args.check)
    js = "const entryData="+json.dumps(result,ensure_ascii=False,separators=(",",":"),allow_nan=False)+";\n"
    dest = ROOT/"entry-data.js"
    if args.check:
        assert dest.read_text(encoding="utf8")==js
    else:
        dest.write_text(js,encoding="utf8")
