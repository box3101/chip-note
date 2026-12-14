"""Reconstruct information available before each Korean panic close."""
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
from statistics import median

import requests

from context import days, sox_prices
from desks import metrics, trade
from four import inputs
from flow_study import path_metrics
from panic import day, load, rnd
from projection import ROOT, archive

HASH = "a8b088c2111daef36536e53c81fef4c0f01220c64933e126a665b00a9257f882"
SOURCES = {"facts.raw":f"https://canlicapital.com/company-data/sources/{HASH}.json.gz",
           "mu.raw":"https://query1.finance.yahoo.com/v8/finance/chart/MU?period1=1041379200&period2=1797206400&interval=1d"}
CODES = ("000660","005930")


def fetch(folder):
    for name,url in SOURCES.items():
        if (folder/name).exists():
            continue
        r = requests.get(url,headers={"User-Agent":"Mozilla/5.0"},timeout=40)
        r.raise_for_status()
        body = gzip.decompress(r.content) if r.content[:2]==b"\x1f\x8b" else r.content
        (folder/name).write_bytes(body)


def quarters(folder):
    original = (folder/"facts.raw").read_bytes()
    assert hashlib.sha256(original).hexdigest()==HASH
    facts = json.loads(original)["facts"]["us-gaap"]
    def amounts(tag):
        return [x for x in facts[tag]["units"]["USD"] if x["form"] in ("10-Q","10-K")]
    revenue, components = {}, {}
    for tag in ("SalesRevenueNet","Revenues","RevenueFromContractWithCustomerExcludingAssessedTax"):
        values = amounts(tag)
        for x in values:
            if 83<=days(x["end"],x["start"])<=99:
                revenue[x["accn"],x["end"]] = x["val"]
        for x in values:
            key = (x["accn"],x["end"])
            if x["form"]!="10-K" or key in revenue:
                continue
            for y in values:
                if (y["form"]=="10-Q" and y["fp"]=="Q3" and y["start"]==x["start"]
                        and y["filed"]<x["filed"] and 84<=days(x["end"],y["end"])<=100):
                    revenue[key] = x["val"]-y["val"]
                    components[key] = [x["val"]//1000000,y["val"]//1000000,y["accn"],y["filed"]]
                    break
    # Only original contemporaneous quarters. Never use next year's comparative figures.
    series = {}
    for x in sorted(amounts("InventoryNet"),key=lambda x:x["filed"]):
        end = x["end"]
        if end in series or not 0<days(x["filed"],end)<=75:
            continue
        series[end] = dict(end=end,filed=x["filed"],id=x["accn"],stock=x["val"]//1000000,
                           sales=revenue.get((x["accn"],end),0)//1000000)
        if (x["accn"],end) in components:
            series[end]["parts"] = components[x["accn"],end]
    return [series[k] for k in sorted(series)]


def prices(folder, download):
    sox = sox_prices(folder,download)
    raw = json.loads((folder/"mu.raw").read_bytes())["chart"]["result"][0]
    assert raw["meta"]["symbol"]=="MU"
    mu = {datetime.fromtimestamp(t,timezone.utc).date().isoformat():v
          for t,v in zip(raw["timestamp"],raw["indicators"]["quote"][0]["close"],strict=True)}
    assert all(mu.get(t,0)>0 for t,p in sox)
    return [dict(date=t,mu=mu[t],sox=p) for t,p in sox]


def relative(d, quotes):
    prior = [x for x in quotes if x["date"]<d]
    latest = prior[-1]
    assert 0<days(d,latest["date"])<=6
    return [p | {k+"Ret":rnd(100*(latest[k]/p[k]-1)) for k in ("mu","sox")}
            for p in [prior[-64],prior[-22],latest]]


def observe(code,d,quotes,reports,asp):
    us = relative(d,quotes)
    inv = [x for x in reports if days(d,x["filed"])>=2][-2:]
    if len(inv)<2 or days(d,inv[-1]["end"])>150 or not 84<=days(inv[1]["end"],inv[0]["end"])<=100:
        inv = None
    lighter = None
    if inv and all(x["sales"] for x in inv):
        a,b = inv
        lighter = b["stock"]*a["sales"]<a["stock"]*b["sales"]
    pair = [x for x in asp if x["release"]<d][-2:]
    if code!="000660" or len(pair)<2 or days(d,pair[1]["release"])>=110:
        pair = None
    else:
        a,b = [int(x["quarter"][:4])*4+int(x["quarter"][-1]) for x in pair]
        assert b==a+1
    return dict(us=us,strong=us[0]["muRet"]>us[0]["soxRet"],inv=inv,lighter=lighter,asp=pair)


def votes(g,key):
    n = always = base = correct = 0
    def majority(s):
        return 2*sum(x[key] for x in s)>=len(s)
    for r in g:
        if r["origin"]<"2011":
            continue
        past = [x for x in g if x["end"][:4]<r["origin"][:4]]
        same = [x for x in past if x["strong"]==r["strong"]]
        n += 1
        always += r[key]
        base += majority(past)==r[key]
        correct += majority(same if len(same)>=3 else past)==r[key]
    return [n,always,base,correct]


def timing(root, rows, events, market, check):
    offsets = (0,1,5,10)
    groups = {k:{n:[] for n in offsets} for k in (*CODES,"extra")}
    lookup = {(r["code"],r["origin"]):r for r in rows}
    for code,_,raw,detail in inputs(root):
        if detail:
            continue
        name = code if code in CODES else "extra"
        cases = [r for r in events if r["code"]==code and (not r["core"] or code in CODES)]
        if not cases:
            continue
        p = raw[raw.volume>0]
        for q in cases:
            i = raw.index.get_loc(q["origin"])
            stages = {}
            for n in offsets:
                j = i+n+1 if n else i
                past = raw.iloc[i+1:j] if n else raw.iloc[i-20:i]
                a = p.index.searchsorted(raw.index[j],side="right")
                path = p.iloc[a:a+63]
                if (len(past)!=(n or 20) or past.institution.isna().any()
                        or (raw.volume.iloc[j-len(past):j+2]<=0).any()
                        or len(path)!=63 or path.open.iloc[0]<=0):
                    continue
                price = float(path.open.iloc[0])
                result = dict(through=day(past.index[-1]),date=day(raw.index[j]),
                              qty=int(past.institution.sum()),open=price,
                              same=rnd(100*(p.close[q["end"]]/price-1)),
                              **trade(path,market))
                if n==10:
                    b = p.index.get_loc(q["end"])
                    result["length"] = int(b-a+1)
                    result["sensitivity"] = {k:rnd(100*(p.close.iloc[t]/price-1)) if t<len(p) else None
                        for k,t in [("before",b-5),("same",b),("after",b+5),("fixed",a+69)]}
                    assert result["sensitivity"]["same"]==result["same"]
                    result["sameRisk"] = path_metrics(p.close.iloc[a:b+1],price)
                if check:
                    assert raw.index[j+1]==path.index[0] and result["end"]<q["end"]
                    assert raw.institution.iloc[:j].tail(n or 20).sum()==result["qty"]
                stages[n] = result
                groups[name][n].append(result)
            if code in CODES:
                lookup[code,q["origin"]]["stages"] = stages
    def describe(g):
        out = metrics(g) | dict(same=rnd(median(x["same"] for x in g)) if g else None)
        if g and "sensitivity" in g[0]:
            out["sensitivity"] = {}
            for k in g[0]["sensitivity"]:
                a = [x["sensitivity"][k] for x in g if x["sensitivity"][k] is not None]
                out["sensitivity"][k] = dict(n=len(a),up=sum(v>0 for v in a),median=rnd(median(a)))
        return out
    out = {}
    for key,by_day in groups.items():
        size = sum((not r["core"] if key=="extra" else r["code"]==key) for r in events)
        out[key] = {}
        for n,g in by_day.items():
            out[key][n] = dict(yes=describe([x for x in g if x["qty"]>0]),
                               no=describe([x for x in g if x["qty"]<=0]),omit=size-len(g))
    return out


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("--fetch",action="store_true")
    cli.add_argument("--check",action="store_true")
    args = cli.parse_args()
    if args.fetch:
        fetch(args.root)
    quotes = prices(args.root,args.fetch)
    reports = quarters(args.root)
    asp = json.loads(Path(__file__).with_name("memory-asp.json").read_bytes())
    market = load(args.root,"KOSPI")
    events = archive("four-data.js")["rows"]
    rows,walk = [],{}
    for code in CODES:
        p = load(args.root,code)
        p = p[p.volume>0]
        g = []
        for q in events:
            if q["code"]!=code:
                continue
            d = q["origin"]
            inputs = observe(code,d,quotes,reports,asp)
            if args.check:
                assert inputs==observe(code,d,[x for x in quotes if x["date"]<d]+[dict(date=d)],
                    [x for x in reports if days(d,x["filed"])>=2]+[dict(filed=d)],
                    [x for x in asp if x["release"]<d]+[dict(release=d)])
            path = p.loc[d:q["end"]].iloc[1:]
            early = trade(path.iloc[:63],market)
            entry = path.open.iloc[0]
            wait,last = p.open[q["start"]],path.close.iloc[-1]
            assert entry>0 and day(path.index[-63])==q["start"]
            r = {k:q[k] for k in ("code","origin","date","buy","post","start","end","r63","market")}
            r.update(**inputs,late=relative(q["date"],quotes),postBuy=q["post"]>0,up=q["r63"]>0,
                     early=early,open=float(entry),wait=float(wait),last=float(last),
                     same=rnd(100*(last/entry-1)),head=rnd(100*(wait/entry-1)))
            g.append(r)
        rows.extend(g)
        walk[code] = {k:votes(g,k) for k in ("up","buy","postBuy")}
        print(code,walk[code])
        for flag in (True,False):
            z = [x for x in g if x["strong"]==flag]
            print(flag,len(z),sum(x["buy"] for x in z),sum(x["up"] for x in z),median(x["r63"] for x in z))
    file = ROOT/"memory-data.js"
    stages = timing(args.root,rows,events,market,args.check)
    js = "const memoryData="+json.dumps(dict(rows=rows,walk=walk,timing=stages),ensure_ascii=False,
                                       allow_nan=False,separators=(",",":"))+";\n"
    if args.check:
        assert file.read_text(encoding="utf8")==js
    else:
        file.write_text(js,encoding="utf8")


if __name__=="__main__":
    main()
