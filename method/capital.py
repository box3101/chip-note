"""Shared cash, close-time signals and next-open orders. Offline simulation only."""
import argparse
from collections import Counter, defaultdict
import json
from math import floor
from pathlib import Path
from statistics import mean, median

import numpy as np
import pandas as pd

from desks import RULE, quality, source
from panic import day, load, weekly
from paunch import vix_fix
from projection import ROOT, archive

INITIAL = 10_000_000
MODES = ("immediate","weekly","daily","confirm","half","split")


def simulate(dates, bars, events, mode, exit_mode="hold", fee=.0015, initial=INITIAL):
    scheduled = defaultdict(list)
    for i,e in enumerate(events):
        signal = e[{"split":"daily","half":"daily","immediate":"origin"}.get(mode,mode)]
        if signal:
            scheduled[signal].append((e["code"],i,False))
            if mode=="split" and e["confirm"] and e["confirm"]!=signal:
                scheduled[e["confirm"]].append((e["code"],i,True))
    live, ledger, skip = {}, [], Counter()
    nav, cashline, heldline, pending = [], [], [], []
    cash, costs = float(initial), 0.
    secondSkipped = 0

    def sell(code, price, why):
        nonlocal cash,costs
        s=live.pop(code)
        gross=s["qty"]*price
        cash+=gross*(1-fee)
        costs+=gross*fee
        rec=s["record"]
        rec.update(end=d,price=price,reason=why,ret=round(100*(gross*(1-fee)/s["cost"]-1),7),
                   low=round(min(rec["low"],100*(gross/s["cost"]-1)),5))

    for d in dates:
        # First process all opening purchases from yesterday's budget, before opening sales.
        for code,i,second,budget in pending:
            bar=bars[code].get(d)
            if second:
                if code not in live or live[code]["record"]["event"]!=i:
                    continue
                live[code]["reserve"]=0
            if not bar or bar[0]<=0:
                if second:
                    secondSkipped+=1
                else:
                    skip["halt"]+=1
                continue
            price=bar[0]
            qty=floor(budget/(price*(1+fee)))
            if not qty:
                if second:
                    secondSkipped+=1
                else:
                    skip["size"]+=1
                continue
            if not second:
                assert code not in live
                rec=dict(event=i,code=code,fills=[],held=0,end=None,low=0)
                ledger.append(rec)
                e=events[i]
                reserve=budget if mode=="split" and e["daily"]!=e["confirm"] else 0
                live[code]=dict(record=rec,qty=0,cost=0.,reserve=reserve,sale=None)
            s=live[code]
            gross=price*qty
            cash-=gross*(1+fee)
            costs+=gross*fee
            s["qty"]+=qty
            s["cost"]+=gross*(1+fee)
            s["basis"]=(s["cost"]/(1+fee))/s["qty"]
            s["high"]=s["basis"]
            s["record"]["fills"].append(dict(date=d,qty=qty,price=price))
        for code,s in list(live.items()):
            bar=bars[code].get(d)
            if s["sale"] and bar and bar[0]>0:
                sell(code,bar[0],s["sale"])
        for code,s in list(live.items()):
            rec=s["record"]
            event=events[rec["event"]]
            if d>=event["expiry"] and d!=event["confirm"]:
                s["reserve"]=0
            bar=bars[code].get(d)
            if not bar:
                continue
            close=bar[1]
            s["mark"]=close
            rec["held"]+=1
            rec["low"]=min(rec["low"],round(100*(close*s["qty"]/s["cost"]-1),5))
            s["high"]=max(s["high"],close)
            if rec["held"]==63:
                sell(code,close,"hold")
            elif exit_mode!="hold":
                if close<=s["basis"]*.90+1e-8:
                    s["sale"]="stop"
                elif exit_mode=="trail" and s["high"]>=1.20*s["basis"]-1e-8 and close<=.90*s["high"]+1e-8:
                    s["sale"]="trail"
        invested=sum(s["qty"]*s["mark"] for s in live.values())
        free=cash-sum(s["reserve"] for s in live.values())
        assert min(free,cash)>=-1e-6 and len(live)<=10
        nav.append(round(cash+invested,4))
        cashline.append(round(cash,4))
        heldline.append(len(live))
        pending=[]
        slots=10-len(live)
        for code,i,second in sorted(scheduled[d]):
            s=live.get(code)
            if second:
                if s and s["record"]["event"]==i and not s["sale"] and s["reserve"]:
                    pending.append((code,i,True,s["reserve"]))
                continue
            if s:
                skip["duplicate"]+=1
                continue
            if not slots:
                skip["slots"]+=1
                continue
            budget=(cash+invested)*.1
            half=mode=="half" or (mode=="split" and d!=events[i]["confirm"])
            need=budget/2 if mode=="half" else budget
            if free+1e-7<need:
                skip["cash"]+=1
                continue
            free-=need
            slots-=1
            pending.append((code,i,False,budget/2 if half else budget))
    return dict(nav=nav,cash=cashline,held=heldline,ledger=ledger,skip=dict(skip),
                secondSkipped=secondSkipped,pending=len(pending),fees=round(costs,4))


def metrics(dates,nav,initial=INITIAL):
    values=np.r_[initial,nav]
    dd=values/np.maximum.accumulate(values)-1
    trough=int(dd.argmin())
    peak=int(values[:trough+1].argmax())
    recovered=np.flatnonzero(values[trough:]>=values[peak])
    days=(pd.Timestamp(dates[-1])-pd.Timestamp(dates[0])).days
    return dict(total=round(100*(values[-1]/initial-1),4),
                annual=round(100*((values[-1]/initial)**(365.25/days)-1),4),
                mdd=round(100*dd[trough],4),peak=dates[max(0,peak-1)],trough=dates[max(0,trough-1)],
                recovery=int(recovered[0]) if recovered.size else None)


def summarize(dates,result):
    closed=[x for x in result["ledger"] if x["end"]]
    ret=[t["ret"] for t in closed]
    return dict(**metrics(dates,result["nav"]),exposure=round(100*mean(1-c/n for c,n in zip(result["cash"],result["nav"])),4),
                buys=len(result["ledger"]),closed=len(closed),up=sum(x>0 for x in ret),
                avg=round(mean(ret),4) if ret else None,median=round(median(ret),4) if ret else None,
                low=min((t["low"] for t in closed),default=None),cost=result["fees"],
                peakHeld=max(result["held"]),skipped=sum(result["skip"].values()))


def candidates(code,raw,calendar,pools,lag,check):
    p=raw[raw.volume>0]
    bars=weekly(p.close)
    fix,line=vix_fix(p)
    tradable=~quality(raw)&raw.volume.gt(0)
    net=raw.institution_net.where(tradable).shift(lag).rolling(20).sum()
    turn=p.close>p.close.shift(1).rolling(10).max()
    weekclose=calendar.to_series().resample("W-FRI").last()
    last=set(weekclose.dropna())
    for friday,r in bars.iloc[26:].loc[RULE["start"]:].query("first").iterrows():
        origin=weekclose.at[friday]
        if code not in pools[str(origin.to_period("M")-1)]:
            continue
        expiry=friday+pd.Timedelta(weeks=8)
        event=dict(code=code,origin=day(origin),expiry=day(expiry),fear=None,first=None,
                   daily=None,weekly=None,confirm=None,flip=None)
        for d in p.loc[origin:expiry].index:
            j=p.index.get_loc(d)
            k=raw.index.get_loc(d)
            if not event["fear"] and fix[d]>=line[d]:
                history=fix.iloc[j-252:j]
                assert len(history)==252 and history.notna().all()
                event.update(fear=day(d),rank=round(100*float((history<=fix[d]).mean()),4),fix=round(float(fix[d]),4))
            if not net[d]>0:
                continue
            if check:
                observed=raw.iloc[k-lag-19:k-lag+1]
                assert len(observed)==20 and observed.index[-1]<d
                assert observed.institution_net.sum()==net[d]
                assert bool(turn[d])==(p.close.iloc[j]>p.close.iloc[j-10:j].max())
            if not event["first"]:
                prior=net.iloc[k-1]
                event.update(first=day(d),flip=None if pd.isna(prior) else bool(prior<=0))
            if not event["fear"]:
                continue
            if not event["daily"]:
                event.update(daily=day(d),through=day(raw.index[k-lag]),net=int(net[d]))
            if not event["weekly"] and d in last:
                event["weekly"]=day(d)
            if not event["confirm"] and turn[d]:
                event["confirm"]=day(d)
        yield event


def blend(market,dates,weight):
    units=0.
    cash=INITIAL
    values=[]
    for i,x in enumerate(market.itertuples()):
        if not i or dates[i][:7]!=dates[i-1][:7]:
            balance=cash+units*x.open
            units=balance*weight/x.open
            cash=balance*(1-weight)
        values.append(round(cash+units*x.close,4))
    return dict(weight=weight,nav=values,summary=metrics(dates,values))


def build(root,check):
    watch=archive("watch-data.js")
    pools={m["date"][:7]:{x["code"] for x in m["list"]} for m in watch["months"]}
    market=load(root,"KOSPI").loc[RULE["start"]:RULE["cutoff"]]
    dates=[day(x) for x in market.index]
    bars={}
    signals={1:[],2:[]}
    for code,name,raw in source(root,False):
        if code not in watch["names"]:
            continue
        # KAI 2017-10-11 has 141 shares but zero open, high and low.
        # No regular-session price: no execution, WVF observation or new mark.
        raw.loc[~(raw[["open","high","low","close"]]>0).all(axis=1),"volume"]=0
        matches=list(candidates(code,raw,market.index,pools,1,check))
        if not matches:
            continue
        signals[1].extend(matches)
        signals[2].extend(candidates(code,raw,market.index,pools,2,check))
        p=raw.loc[RULE["start"]:].query("volume>0")
        assert (p.open>0).all() and (p.close>0).all()
        bars[code]={d:(int(o),int(c)) for d,o,c in zip(p.index.strftime("%Y-%m-%d"),p.open,p.close)}
    for events in signals.values():
        events.sort(key=lambda e:(e["origin"],e["code"]))
    assert [(x["origin"],x["code"]) for x in signals[1]]==[(x["origin"],x["code"]) for x in signals[2]]
    if check:
        (root/"capital-prices.json").write_text(json.dumps(bars,separators=(",",":")),encoding="utf8")
    events=signals[1]
    runs={}
    for mode in MODES:
        for exit_mode in (("hold","stop","trail") if mode in ("daily","split") else ("hold",)):
            key=mode if exit_mode=="hold" else mode+"_"+exit_mode
            result=simulate(dates,bars,events,mode,exit_mode)
            if check:
                for y in (2020,2023,2025):
                    past=[d for d in dates if int(d[:4])<=y]
                    cutoff=past[-1]
                    masked=[{k:None if k in ("daily","confirm","weekly") and v and v>cutoff else v
                             for k,v in e.items()} for e in events if e["origin"]<=cutoff]
                    prefix=simulate(past,bars,masked,mode,exit_mode)
                    assert prefix["nav"]==result["nav"][:len(past)]
            cases={}
            for label,fee,lag in (("free",0,1),("double",.003,1),("delayed",.0015,2)):
                alt=simulate(dates,bars,signals[lag],mode,exit_mode,fee)
                cases[label]=metrics(dates,alt["nav"])["total"]
            omit=simulate(dates,bars,[e for e in events if e["code"]!="003230"],mode,exit_mode)
            cases["omit"]=metrics(dates,omit["nav"])["total"]
            runs[key]=dict(nav=result["nav"],ledger=result["ledger"],summary=summarize(dates,result),
                           skip=result["skip"],secondSkipped=result["secondSkipped"],pending=result["pending"],cases=cases)
    benchmark=(INITIAL*market.close/market.open.iloc[0]).round(4).tolist()
    return dict(dates=dates,events=events,names=watch["names"],initial=INITIAL,runs=runs,
                blends=[blend(market,dates,w) for w in (.25,.20)],
                index=dict(nav=benchmark,summary=metrics(dates,benchmark)))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    result=build(args.root,args.check)
    data="const capitalData="+json.dumps(result,allow_nan=False,ensure_ascii=False,separators=(",",":"))+";\n"
    dest=ROOT/"capital-data.js"
    if args.check:
        assert dest.read_text(encoding="utf8")==data
    else:
        dest.write_text(data,encoding="utf8")
