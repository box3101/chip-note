"""Freeze a stock's historical calendar path before waiting for a breakout."""
import argparse
import json
from collections import defaultdict
from pathlib import Path
from zlib import crc32
import numpy as np
import pandas as pd
from absorb import sources, outcome
from lags import proof_masks
from panic import day, load, rnd
from paunch import indicator
from paunch_reference import R, pixels, price, weekly_bars
from projection import ROOT, archive
from trace import artifact, raster


def forecast(series,cut):
    cut=pd.Timestamp(cut)
    s=series.loc[:cut]
    anchors,curves=[],[]
    for y in range(s.index[0].year,cut.year):
        date=cut-pd.DateOffset(years=cut.year-y)
        i=s.index.searchsorted(date,side="right")-1
        if i<0 or i+63>=len(s) or (date-s.index[i]).days>7:
            continue
        if (s.index[i+63]-s.index[i]).days>120:
            continue
        anchors.append(day(s.index[i]))
        v=s.iloc[i:i+64].to_numpy()
        curves.append(100*(v/v[0]-1))
    return (np.mean(curves,axis=0) if len(curves)>=3 else None),anchors


def breakout(close):
    return next((i for i in range(11,21) if close[i]>max(close[i-5:i])),None)


def screen(line,signal):
    return bool(line[-1]>line[signal-11])


def random_filter(series,cut,anchors,signal,seed):
    cut=pd.Timestamp(cut)
    s=series.loc[:cut]
    dates=s.index
    valid=(dates[63:]-dates[:-63]).days<=120
    # Omit the same calendar window even in years with a missing anniversary path.
    for year in range(dates[0].year-1,cut.year+1):
        center=cut-pd.DateOffset(years=cut.year-year)
        valid=valid & (abs((dates[:-63]-center).days)>15)
    pool=np.flatnonzero(valid)
    k=len(anchors)
    assert len(pool)>=k>0
    rng=np.random.default_rng(seed)
    ids=rng.integers(len(pool),size=(1000,k))
    # Reject duplicates within a set to sample without replacement.
    while True:
        bad=np.any(np.diff(np.sort(ids,axis=1))==0,axis=1)
        if not bad.any():
            break
        ids[bad]=rng.integers(len(pool),size=(bad.sum(),k))
    i=pool[ids]
    x=s.to_numpy()
    return ((x[i+63]-x[i+signal-11])/x[i]).mean(axis=1)>0


def observe(p,states,q,market,check):
    start=p.index.get_loc(q["origin"])
    block=p.iloc[start:start+75]
    cut=block.index[11]
    assert day(cut)==q["dates"][11] and day(block.index[-1])==q["end"]
    net=block.institution.iloc[1:11]
    assert net.notna().all() and net.sum()==q["inst"][10] and net.sum()>0
    line,anchors=forecast(p.close,cut)
    seen=states.loc[block.index[0]:cut]
    if check:
        trunc=p.loc[:cut]
        fresh,anchors2=forecast(trunc.close,cut)
        assert anchors2==anchors
        if fresh is not None:
            np.testing.assert_array_equal(fresh,line)
        assert indicator(trunc).state.loc[block.index[0]:cut].equals(seen)
    fired=seen.index[seen=="turn"]
    closes=block.close.to_numpy()
    signal=breakout(closes)
    r=dict(code=q["code"],origin=q["origin"],core=q["core"],cut=day(cut),
           through=day(block.index[10]),net=int(net.sum()),anchors=anchors,
           turn=day(fired[0]) if len(fired) else None,signal=signal,
           dates=[day(d) for d in block.index[11:]],actual=np.round(100*(closes[11:]/closes[11]-1),5).tolist(),
           line=None if line is None else line.round(7).tolist(),up=None,trade=None)
    if signal is None:
        return r,None
    i=signal+1
    if check:
        assert breakout(closes[:i])==signal
    entry=block.open.iloc[i]
    assert entry>0
    index=block.index[i]
    market_ret=100*(market.at[block.index[-1],"close"]/market.at[index,"open"]-1)
    result=outcome(closes[i:],entry,market_ret)
    r["trade"]=dict(zip(("ret","low","mdd","back","market"),result,strict=True))
    r["trade"]["open"]=round(float(100*(entry/closes[11]-1)),7)
    if line is None:
        return r,None
    r["up"]=screen(line,signal)
    assert r["up"]==screen(r["line"],signal)
    seed=crc32((q["code"]+q["origin"]).encode())
    random=random_filter(p.close,cut,anchors,signal,seed)
    return r,random


def reference(root):
    y=pixels(root)
    fitted=indicator(weekly_bars(price(root,"spy",True))).adx.loc[:R["referenceEnd"]].tail(len(y))
    z=R["y40"]-(fitted.to_numpy()-40)*R["scale"]
    ref=archive("paunch-data.js")["ref"]["points"]
    assert [day(t) for t in fitted.index]==[r[0] for r in ref]
    assert np.allclose(fitted,[r[1] for r in ref],rtol=0,atol=.000051)
    assert np.allclose(y,[R["y40"]-(r[2]-40)*R["scale"] for r in ref],rtol=0,atol=.0005)
    nodes=np.rint(R["x0"]+R["dx"]*np.arange(len(y)))
    x=np.arange(int(nodes[0]),int(nodes[-1])+1)
    a,b=[raster(x,nodes,v,972,1340,1.5) for v in [y,z]]
    artifact(root,"spy-seasonref",a)
    artifact(root,"spy-seasonadx",b)
    return [dict(year="spy",cases={"adx":dict(png=dict(changed=int((a^b).sum())))})]


def build(root,check):
    previous=archive("absorb-data.js")
    grouped=defaultdict(list)
    for q in previous["rows"]:
        if q["buy"]:
            grouped[q["code"]].append(q)
    market=load(root,"KOSPI")
    rows=[]
    for code,name,raw in sources(root):
        if code not in grouped:
            continue
        p=raw.loc[raw.volume>0].rename(columns={"hi":"high"})
        states=indicator(p).state
        for q in grouped[code]:
            r,null=observe(p,states,q,market,check)
            if null is not None:
                r["random"]=np.packbits(null).tobytes().hex()
            rows.append(r)
    assert len(rows)==822
    return dict(names=previous["names"],rows=rows)


def stats(g):
    if not g:
        return (0,)
    v=[r["trade"] for r in g]
    ret=np.array([a["ret"] for a in v])
    back=[a["back"] for a in v if a["back"] is not None]
    return (len(g),int((ret>0).sum()),rnd(ret.mean()),rnd(np.median(ret)),
            rnd(min(a["mdd"] for a in v)),rnd(np.median([a["low"] for a in v])),
            rnd(np.median(back)) if back else None,len(g)-len(back),sum(a["ret"]>a["market"] for a in v))


def report(rows):
    for label in ["new","core","000660","005930"]:
        group=[r for r in rows if (not r["core"] if label=="new" else r["core"] if label=="core" else r["code"]==label)]
        ready=[r for r in group if r["line"] is not None]
        active=[r for r in ready if r["signal"] is not None]
        print(label,"buy/history/breakout/both",len(group),len(ready),sum(r["signal"] is not None for r in group),len(active))
        for name,g in [("all",active),("early",[r for r in active if r["cut"]<"2022"]),
                       ("late",[r for r in active if r["cut"]>="2022"]),
                       ("pp",[r for r in active if r["turn"]])]:
            if not g:
                continue
            yes,no=[[r for r in g if r["up"]==s] for s in [True,False]]
            value=sum(r["trade"]["ret"] for r in yes)/len(g)
            other=np.mean([r["trade"]["ret"]*np.unpackbits(np.frombuffer(bytes.fromhex(r["random"]),dtype=np.uint8)).astype(float) for r in g],axis=0)
            print(name,stats(g),stats(yes),stats(no),"cash",rnd(value),"random",rnd(np.median(other)),int((other>=value-1e-9).sum()))
        same=defaultdict(lambda:[[],[]])
        for r in active:
            same[r["origin"]][int(r["up"])].append(r["trade"]["ret"]-r["trade"]["market"])
        pairs=[np.mean(y)-np.mean(n) for n,y in same.values() if y and n]
        print("matched dates",len(pairs),rnd(np.mean(pairs)) if pairs else None)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("--check",action="store_true")
    cli.add_argument("--rea",action="store_true")
    args=cli.parse_args()
    screens=reference(args.root)
    obj=build(args.root,args.check)
    report(obj["rows"])
    files={ROOT/"seasonflow-data.js":"const seasonFlowData="+json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(",",":"))+";\n"}
    if args.rea:
        files[ROOT/"method"/"seasonflow-rea.json"]=json.dumps(proof_masks(args.root,screens,"season","seasonref"),indent=2)+"\n"
    for path,body in files.items():
        if args.check:
            assert path.read_text(encoding="utf8")==body
        else:
            path.write_text(body,encoding="utf8")
