"""Point-in-time price proxies versus the Korean institutional share counts."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from collect_flow import NAMES
from desks import source, metrics, walk, RULE
from money_reference import R, FILES, fetch, insider, money, result, weekly
from panic import day, load, rnd
from projection import archive, ROOT


def curves(p):
    return money(p), insider(p), money(weekly(p))


def observe(i,series):
    mf,ia,w = series
    j = i+R["flowDays"]
    v = mf.iloc[j]
    last_week = w.loc[:mf.index[j]].iloc[-1] if len(w.loc[:mf.index[j]]) else np.nan
    return dict(money=None if pd.isna(v) else bool(v>R["upper"]),
                cross=None if pd.isna(v) or pd.isna(mf.iloc[j-1]) else bool(mf.iloc[j-1]<=R["upper"]<v),
                week=None if pd.isna(last_week) else bool(last_week>R["upper"]),
                insider=None if pd.isna(ia.iloc[i]) or pd.isna(ia.iloc[j]) else bool(ia.iloc[j]>ia.iloc[i]),
                value=rnd(v),weekly=rnd(last_week),change=rnd(ia.iloc[j]-ia.iloc[i]))


def stop(p,mf,start,end):
    for i in range(start,end):
        if mf.iloc[i]<R["lower"]<=mf.iloc[i-1]:
            return dict(signal=day(p.index[i]),date=day(p.index[i+1]),
                        ret=rnd(100*(p.open.iloc[i+1]/p.open.iloc[start]-1)))
    return None


def events(root,check):
    assert RULE["cutoff"]==R["domesticEnd"] and R["hold"]==RULE["hold"]
    rows = archive("desks-data.js")["windows"][str(R["flowDays"])]["rows"]
    groups = {}
    for r in rows:
        groups.setdefault(r["code"],[]).append(r)
    for code,name,raw in source(root,False):
        p = raw.loc[raw.volume>0]
        series = curves(p)
        for r in groups.get(code,[]):
            i = p.index.get_loc(r["origin"])
            j = i+R["flowDays"]
            start = j+2
            end = start+R["hold"]-1
            assert r["through"]==day(p.index[j]) and r["date"]==day(p.index[j+1])
            assert (r["start"],r["end"])==(day(p.index[start]),day(p.index[end]))
            obs = observe(i,series)
            price = bool(p.close.iloc[j]>p.close.iloc[i])
            buy = bool(p.institution_net.iloc[i+1:j+1].sum()>0)
            assert buy==(r["flow"][0]>0)
            if check:
                assert obs==observe(i,curves(p.iloc[:j+1]))
                assert r["r63"]==rnd(100*(p.close.iloc[end]/p.open.iloc[start]-1))
            exit_signal = stop(p,series[0],start,end) if obs["money"] else None
            yield dict(r,name=name,price=price,buy=buy,decline=bool(p.close.iloc[j]<p.close.iloc[i]),
                       stop=exit_signal,**obs)


def compare(group,key):
    g = [r for r in group if r[key] is not None]
    yes,no = [[r for r in g if r[key]==flag] for flag in (True,False)]
    def period(a):
        return [sum(r["r63"]>0 for r in a),len(a)]
    return dict(n=len(g),yes=metrics(yes),no=metrics(no),institution=sum(r["buy"] for r in yes),
                negative=sum(not r["buy"] for r in g),agree=sum(r["buy"]==r[key] for r in g),
                positive=sum(r["buy"] for r in g),joint=metrics([r for r in yes if r["buy"]]),
                before=period([r for r in yes if r["end"]<R["split"]]),
                after=period([r for r in yes if r["date"]>=R["split"]]),
                walk=walk([r|{"flow":[int(r[key])]} for r in g],0))


def domestic(root,check):
    rows = list(events(root,check))
    core = [r for r in rows if r["code"] in NAMES]
    group = [r for r in rows if r["code"] not in NAMES and r["peak"]<=0]
    broad = [r for r in rows if r["code"] not in NAMES]
    fall = [r for r in group if r["decline"]]
    assert len(group)==422
    keys = ["price","money","cross","week","insider"]
    summary = {k:compare(group,k) for k in keys}
    decline = compare(fall,"insider")
    other = {label:{k:compare(g,k) for k in keys} for label,g in [("core",core),("all",broad)]}
    for k,v in summary.items():
        print(k,v["n"],v["agree"],v["negative"],v["institution"],v["yes"],v["before"],v["after"],v["walk"])
    for tag,g in [("main",group),("all",broad)]:
        signal = [r for r in g if r["money"]]
        exits = [r for r in signal if r["stop"]]
        print("exit",tag,len(signal),len(exits),sum(r["stop"]["ret"]>r["r63"] for r in exits),
              np.median([r["stop"]["ret"] if r["stop"] else r["r63"] for r in signal]) if signal else None)
    keep = ("name","code","origin","through","r63","buy","decline","stop","value","change","weekly",*keys)
    return dict(summary=summary,decline=decline,other=other,
                events=[{k:r[k] for k in keep} for r in group])


def charts(root):
    out = {}
    for code,name in {"KOSPI":"코스피",**NAMES}.items():
        daily = load(root,code+"-bars").rename(columns={"highPrice":"high","lowPrice":"low",
                                                         "closePrice":"close","openPrice":"open"})
        p = daily.loc[load(root,code).volume>0].loc[:R["chartEnd"]]
        d,ia,w = curves(p)
        out[code] = dict(name=name)
        for key,v in [("day",d),("week",w),("insider",ia)]:
            close = weekly(p).close if key=="week" else p.close
            rows = v.loc[:R["chartEnd"]].tail(120)
            assert rows.notna().all() and day(rows.index[-1])==R["chartEnd"]
            out[code][key] = [[day(t),rnd(value),float(close.at[t])] for t,value in rows.items()]
    return out


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("--fetch",action="store_true")
    cli.add_argument("--check",action="store_true")
    args = cli.parse_args()
    if args.fetch:
        fetch(args.root)
    refs = {s:result(args.root,s) for s in FILES}
    payload = dict(reference=refs,charts=charts(args.root),**domestic(args.root,args.check))
    js = "const moneyData="+json.dumps(payload,ensure_ascii=False,allow_nan=False,separators=(",",":"))+";\n"
    output = ROOT/"money-data.js"
    if args.check:
        assert output.read_text(encoding="utf8")==js
    else:
        output.write_text(js,encoding="utf8")


if __name__=="__main__":
    main()
