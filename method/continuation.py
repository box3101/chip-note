"""Point-in-time inputs for the second 63 trading days and the separate winter test."""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
from urllib.parse import quote

import numpy as np
import pandas as pd
import requests

from absorb import sources, outcome
from context import sox_prices
from curve import project
from panic import day, load, rnd
from projection import ROOT, archive

SYMBOLS = dict(rate="^TNX",gold="GC=F",oil="CL=F")


def macro_prices(root, fetch, names):
    us = {}
    for name in names:
        symbol = SYMBOLS[name]
        file = root/(name+".json")
        if fetch and not file.exists():
            url = "https://query1.finance.yahoo.com/v8/finance/chart/"+quote(symbol,safe="")
            response = requests.get(url,params=dict(period1=1041379200,period2=1797206400,interval="1d"),
                                    headers={"User-Agent":"Mozilla/5.0"},timeout=40)
            response.raise_for_status()
            assert response.json()["chart"]["result"][0]["meta"]["symbol"]==symbol
            file.write_bytes(response.content)
        q = json.loads(file.read_bytes())["chart"]["result"][0]
        assert q["meta"]["symbol"]==symbol
        stamps = [datetime.fromtimestamp(t,timezone.utc).date().isoformat() for t in q["timestamp"]]
        us[name] = pd.Series(q["indicators"]["quote"][0]["close"],index=stamps).dropna()
    for x in us.values():
        assert x.index.is_unique and x.index.is_monotonic_increasing
    return us


def prices(root, fetch):
    return dict(sox=pd.Series(dict(sox_prices(root,fetch))), **macro_prices(root,fetch,SYMBOLS))


def observe(history, us, h, flow=None):
    date = history.index[-1]
    close = history.to_numpy()
    cycle = slope = None
    if len(close)>=196:
        cycle = [[float(close[-133+j-n]) for n in (0,21,42,63)] for j in (0,h)]
        line = project(close,len(close)-1,1,h)
        slope = float(line[-1]-line[0])
    pair = {}
    for key,values in us.items():
        lag,n = (1,63) if key=="sox" else (7,21)
        past = values.loc[:day(date-pd.Timedelta(days=lag))]
        assert lag<=(date-pd.Timestamp(past.index[-1])).days<=15
        pair[key] = [past.index[-1-n],float(past.iloc[-1-n]),past.index[-1],float(past.iloc[-1])]
    macro = sum(pair[k][3]<pair[k][1] for k in SYMBOLS)
    flags = [None if cycle is None else slope>0,pair["sox"][3]>pair["sox"][1],macro>=2]
    if flow is not None:
        flags.append(None if any(None in b for b in flow) else all(sum(b)>0 for b in flow))
    passed = None if None in flags else sum(flags)>=len(flags)-1
    refs = [day(history.index[-133+j]) for j in (0,h)] if cycle else None
    return dict(date=day(date),cycle=cycle,refs=refs,slope=slope,us=pair,flags=flags,flow=flow,**{"pass":passed})


def comparison_days(close):
    # Retrospective distribution only. This contains later dates in the same year.
    past = close.shift(132)
    future_proxy = close.shift(69)
    change = sum(future_proxy/future_proxy.shift(n)-past/past.shift(n) for n in (21,42,63))
    valid = change.dropna()
    return {year:[int((v>0).sum()),len(v)] for year,v in valid.groupby(valid.index.year)}


def winters(market, us):
    out = []
    for y in range(2006,2027):
        m = market.close.loc[:f"{y}-12-11"]
        c = observe(m,us,41)
        c.update(first=float(m.iloc[-1]),last=None,ret=None,end=None)
        if y<2026:
            future = market.close.loc[:f"{y+1}-02-15"]
            c.update(last=float(future.iloc[-1]),ret=rnd(100*(future.iloc[-1]/m.iloc[-1]-1)),end=day(future.index[-1]))
        out.append(c)
    return out


def build(root, fetch, check):
    us = prices(root,fetch)
    market = load(root,"KOSPI")
    exits = archive("exit-data.js")
    source = exits["rows"]
    reports = {x["code"]+x["origin"]:x["report"] for x in archive("context-data.js")["rows"]}
    groups = defaultdict(list)
    for q in source:
        groups[q["code"]].append(q)
    cases = []
    for code,_,raw in sources(root):
        p = raw.loc[raw.volume>0]
        controls = comparison_days(p.close)
        for r in groups[code]:
            i = p.index.get_loc(r["start"])+62
            ident = code+r["origin"]
            obs = p.iloc[:i+1]
            def block(end):
                b = obs.iloc[end-10:end]
                return [None if b[k].isna().any() else int(b[k].sum()) for k in ("institution","foreign")]
            flow = [block(i-10),block(i)]
            c = observe(obs.close,us,63,flow)
            assert day(obs.index[i-74])==r["origin"]
            assert c["refs"]==[day(obs.index[i-74+t]) for t in (-58,5)]
            if check:
                truncated = {k:v.loc[:day(obs.index[-1]-pd.Timedelta(days=1 if k=="sox" else 7))]
                             for k,v in us.items()}
                assert c==observe(obs.close,truncated,63,flow)
            rep = reports.get(ident)
            if rep:
                assert rep["release"]<r["start"]
            future = p.iloc[i+1:i+64]
            assert len(future)==63 and day(future.index[-1])==r["end"]
            index_ret = 100*(market.close.loc[future.index[-1]]/market.open.loc[future.index[0]]-1)
            ret,low,mdd,back,benchmark = outcome(future.close.to_numpy(),future.open.iloc[0],index_ret)
            assert ret==r["forward"]
            cases.append(dict(**c,id=ident,core=r["core"],through=day(obs.index[-2]),end=r["end"],
                              control=controls[obs.index[-1].year],
                              bounce=r["out"]["d63"]["ret"]>0,profit=rep["improved"] if rep else None,
                              ret=ret,low=low,mdd=mdd,back=back,market=benchmark))
    assert len(cases)==len(source)==804
    g = [x for x in cases if not x["core"] and x["bounce"] and x["pass"] is not None]
    walk = []
    def majority(sub):
        return 2*sum(t["ret"]>0 for t in sub)>=len(sub)
    for r in g:
        if r["date"]<"2020":
            continue
        past = [x for x in g if x["end"]<r["date"][:4]]
        same = [x for x in past if x["pass"]==r["pass"]]
        walk.append([r["id"],majority(past),majority(same if len(same)>=10 else past),len(same)])
    return dict(names=exits["names"],cases=cases,winters=winters(market,us),walk=walk)


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("--fetch",action="store_true")
    cli.add_argument("--check",action="store_true")
    args = cli.parse_args()
    data = build(args.root,args.fetch,args.check)
    js = "const continuationData="+json.dumps(data,allow_nan=False,separators=(",",":"))+";\n"
    target = ROOT/"continuation-data.js"
    if args.check:
        assert target.read_text(encoding="utf8")==js
    else:
        target.write_text(js,encoding="utf8")
    print("OK",len(data["cases"]),"observations",len(data["winters"]),"winters")
