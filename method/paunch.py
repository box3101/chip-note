"""Compare the Pinch/Paunch approximation with completed Korean panic episodes."""
import argparse
import json
from pathlib import Path
from statistics import median

import numpy as np
import pandas as pd
import requests

from collect_flow import NAMES
from context import matching
from desks import metrics, source, walk, trade, RULE
from panic import load, day, rnd
from paunch_reference import R, direction, smooth, reference, weekly_bars, fetch
from projection import ROOT, archive


def indicator(bars):
    signed = direction(bars,R["period"])
    adx = smooth(signed.abs(),R["period"])
    states = []
    ready = False
    prior = np.nan
    for i,(dx,value) in enumerate(zip(signed,adx,strict=True)):
        state = "none"
        if i>=R["warmup"] and prior<=R["level"]<value and dx<0:
            ready = True
        if ready:
            state = "ready"
            if value<prior:
                state = "turn"
                ready = False
        states.append(state)
        prior = value
    return pd.DataFrame(dict(close=bars.close,adx=adx,state=states))


def standalone(p,signal,market,first,groups):
    # Accept only the first available entry for each non-overlapping 63-bar trade.
    for key,mask in [("cross",signal.state.eq("ready")&signal.state.shift().ne("ready")),
                     ("turn",signal.state.eq("turn"))]:
        free = 0
        for date in signal.index[mask & (signal.index>=first)]:
            i = p.index.searchsorted(date,side="right")
            if i<free or i+R["hold"]>len(p) or p.open.iloc[i]<=0:
                continue
            free = i+R["hold"]
            groups[key].append(trade(p.iloc[i:free],market))


def charts(root,download,groups,market):
    file = root/"KOSPI-bars.csv"
    if download and not file.exists():
        r = requests.get("https://api.stock.naver.com/chart/domestic/index/KOSPI/day",
                         params=dict(startDateTime="20030101",endDateTime="20261211"),timeout=30)
        r.raise_for_status()
        b = pd.DataFrame(r.json())
        b.index = pd.to_datetime(b.localDate)
        b[["openPrice","highPrice","lowPrice","closePrice"]].to_csv(file,index_label="date")
    out = {}
    for code,name in {"KOSPI":"코스피",**NAMES}.items():
        p = load(root,code+"-bars").rename(columns={"highPrice":"high","lowPrice":"low",
                                                   "closePrice":"close","openPrice":"open"})
        base = load(root,code)
        assert p.index.equals(base.index) and p.close.eq(base.close).all()
        p = p.loc[(base.volume>0)&(p.index<=R["chartEnd"])]
        pair = out[code] = dict(name=name)
        for k,b in [("day",p),("week",weekly_bars(p))]:
            signal = indicator(b).loc[:R["chartEnd"]]
            if code in NAMES:
                standalone(p,signal,market,"2005-01-01",groups[k])
            last = signal.tail(R["samples"])
            pair[k] = [[day(t),float(x.close),rnd(x.adx),x.state] for t,x in last.iterrows()]
            assert pair[k][-1][0]==R["chartEnd"]
    return out


def vix_fix(p):
    fix = 100*(1-p.low/p.close.rolling(R["fearLength"]).max())
    threshold = fix.shift().rolling(R["fearHistory"]).quantile(R["fearPercentile"]/100)
    return fix, threshold


def signals(p):
    # A short week is used only once Friday is reached, never mid-week.
    daily,weekly = indicator(p),indicator(weekly_bars(p))
    fix,threshold = vix_fix(p)
    return daily,weekly,fix,threshold


def observe(sig,origin,date):
    daily,weekly,fix,threshold = sig
    def turn(data):
        a = data.state.loc[origin:date]
        hits = a.index[a=="turn"]
        return day(hits[0]) if len(hits) else None
    a = threshold.loc[origin:date]
    fear = bool((fix.loc[origin:date]>=a).any()) if a.notna().all() else None
    return dict(day=turn(daily),week=turn(weekly),fear=fear)


def follow(p,a,b):
    # Test a different entry on the original trade's fixed exit date.
    days = R["trendDays"]
    for j in range(a+R["decision"],a+R["confirmEnd"]+1):
        if p.close.iloc[j]>p.close.iloc[j-days:j].max():
            price = p.open.iloc[j+1]
            return dict(signal=day(p.index[j]),start=day(p.index[j+1]),
                        move=rnd(100*(price/p.open.iloc[a+R["decision"]+1]-1)),
                        ret=rnd(100*(p.close.iloc[b]/price-1)))
    return None


def study(root,check,groups,market):
    w = archive("desks-data.js")["windows"][str(R["flowDays"])]
    base = [x for x in w["rows"] if x["code"] not in NAMES and x["peak"]<=0]
    assert RULE["cutoff"]==R["cutoff"] and RULE["hold"]==R["hold"] and R["decision"]==R["flowDays"]+1
    assert len(base)==422
    events,full = [],[]
    for code,name,bars in source(root,False):
        if code in NAMES:
            continue
        group = [x for x in base if x["code"]==code]
        p = bars.loc[bars.volume>0]
        sig = signals(p)
        for k,b in zip(("day","week"),sig[:2],strict=True):
            standalone(p,b,market,"2017-01-01",groups[k])
        for x in group:
            a = p.index.get_loc(x["origin"])
            b = a+R["decision"]+R["hold"]
            assert day(p.index[b])==x["end"] and day(p.index[a+R["decision"]])==x["date"]
            assert day(p.index[a+R["flowDays"]])==x["through"]
            obs = observe(sig,x["origin"],x["date"])
            if check:
                cut = p.loc[:x["date"]]
                assert obs==observe(signals(cut),x["origin"],x["date"])
                assert x["r63"]==rnd(100*(p.close.iloc[b]/p.open.iloc[a+R["decision"]+1]-1))
            r = dict(code=code,name=name,origin=x["origin"],buy=x["flow"][0]>0,r63=x["r63"],
                     trend=follow(p,a,b),**obs)
            events.append(r)
            full.append(x|r)
    summary = {}
    for k in ("day","week","fear"):
        valid = [r for r in full if r[k] is not None] if k=="fear" else full
        for label,g in [(k,[r for r in valid if r[k]]),(k+"Buy",[r for r in valid if r[k] and r["buy"]]),
                        (k+"Rest",[r for r in valid if not r[k]]),
                        (k+"NoSignalBuy",[r for r in valid if not r[k] and r["buy"]])]:
            summary[label] = metrics(g)
        for flag in (False,True):
            sample = [r|{"flow":[int(bool(r[k]) and (not flag or r["buy"]))]} for r in valid]
            summary[k+("BuyWalk" if flag else "Walk")] = walk(sample,0)
        hits = [r for r in valid if r[k]]
        print(k,summary[k],summary[k+"Buy"])
        print("walk",summary[k+"Walk"],summary[k+"BuyWalk"],"other",summary[k+"Rest"]["up"],summary[k+"Rest"]["n"])
        for label,group in [("all",hits),("buy",[r for r in hits if r["buy"]])]:
            confirmed = [r for r in group if r["trend"]]
            late = [r["trend"]["ret"] if r["trend"] else 0 for r in group]
            print(label, "split",[(sum(r["r63"]>0 for r in a),len(a)) for a in
                  [[r for r in group if r["end"]<R["split"]],[r for r in group if r["date"]>=R["split"]]]],
                  "trend",len(confirmed),sum(x>0 for x in late),median(late) if late else None,
                  "better",sum(r["trend"]["ret"]>r["r63"] for r in confirmed))
    extra = {}
    for key in ["buy","fear"]:
        other = "fear" if key=="buy" else "buy"
        same = [dict(origin=r["origin"],buy=r[other],up=r["r63"]>0,alpha=r["r63"]-r["market"])
                for r in full if r[key] and r["fear"] is not None]
        extra[key] = matching(same,["origin"])
    extra["omit2020"] = [metrics([r for r in full if r["buy"] and r["fear"] is flag
                                  and not r["origin"].startswith("2020")]) for flag in [True,False]]
    print("controls",extra)
    return dict(events=events,summary=summary,extra=extra)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("--fetch",action="store_true")
    cli.add_argument("--check",action="store_true")
    args = cli.parse_args()
    if args.fetch:
        fetch(args.root)
    ref = reference(args.root)
    print(ref["fit"],ref["runner"],ref["controls"],ref["tlt"])
    groups = {s:{k:dict(cross=[],turn=[]) for k in ["day","week"]} for s in ["core","new"]}
    market = load(args.root,"KOSPI")
    payload = dict(ref=ref,charts=charts(args.root,args.fetch,groups["core"],market),
                   **study(args.root,args.check,groups["new"],market))
    payload["standalone"] = {s:{k:{t:metrics(rows) for t,rows in g.items()}
                                 for k,g in sub.items()} for s,sub in groups.items()}
    for s,sub in payload["standalone"].items():
        for k,g in sub.items():
            print(s,k,[(a["up"],a["n"],a["median"],a["beat"]) for a in g.values()])
    body = "const paunchData="+json.dumps(payload,ensure_ascii=False,allow_nan=False,separators=(",",":"))+";\n"
    path = ROOT/"paunch-data.js"
    if args.check:
        assert path.read_text(encoding="utf8")==body
    else:
        path.write_text(body,encoding="utf8")


if __name__=="__main__":
    main()
