"""Post-panic fund flows. Decisions at day 11 close, execution at next open."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from collect_flow import NAMES, fetch
from early import outcome, stats
from panic import END, day, load, rnd, weekly
from projection import ROOT

R = json.loads(Path(__file__).with_name("pressure-rules.json").read_text())
D, HOLD = R["signal"], R["hold"]
assert D==11 and HOLD==63 and R["end"]==day(END) and R["low"]==5


def inputs(root,code,download):
    file = root/(code+"-bars.csv")
    if download and not file.exists():
        with requests.Session() as s:
            raw = fetch(s,"https://api.stock.naver.com/chart/domestic/item/"+code+"/day",
                        startDateTime="20030101",endDateTime=END.strftime("%Y%m%d"))
        b = pd.DataFrame(raw)
        b.index = pd.to_datetime(b.localDate)
        b[["openPrice","highPrice","lowPrice","closePrice","accumulatedTradingVolume"]].to_csv(file,index_label="date")
    p = load(root,code)
    bars = load(root,code+"-bars")
    for field,col in [("open","openPrice"),("close","closePrice"),("volume","accumulatedTradingVolume")]:
        assert p.index.equals(bars.index) and (p[field]==bars[col]).all(),(code,field)
    p["hi"],p["lo"] = bars.highPrice,bars.lowPrice
    p = p.join(load(root,code+"-flow"))
    cols = R["actors"]
    # The three share counts must stay in the same units.
    if code=="005930":
        p.loc[:"2018-05-03",[*cols,"volume"]] *= 50
    bad = p[cols].abs().gt(p.volume,axis=0).any(axis=1)
    p.loc[bad,cols] = np.nan
    return p, [day(t) for t in p.index[bad]]


def phase(x,y):
    if x>0:
        return "persistent" if y>0 else "lost"
    if y>0:
        return "switch"
    return "slowing" if y>x else "selling"


def profile(observed):
    # Last record is decision day. Market and fund comparisons stop one day earlier.
    past = observed.iloc[:-1]
    z = past.iloc[-10:]
    previous = past.close.shift(1).iloc[-10:]
    rising = z.close-np.minimum(z.lo,previous)
    falling = z.close-np.maximum(z.hi,previous)
    wad = np.where(z.close>previous,rising,np.where(z.close<previous,falling,0.)).sum()
    # A few adjusted highs are 1-2 KRW below the close. Check sensitivity
    # against candles expanded to include the open and close. Keep the raw bars.
    hi = z[["hi","close","open"]].max(axis=1)
    lo = z[["lo","close","open"]].min(axis=1)
    assert max((hi-z.hi).max(),(z.lo-lo).max())<=2
    adjusted = np.where(z.close>previous,z.close-np.minimum(lo,previous),
                        np.where(z.close<previous,z.close-np.maximum(hi,previous),0.)).sum()
    assert wad==adjusted
    n = R["pro"]
    pro = (past.close-past.open).iloc[-n:].mean()
    gap = (past.open-past.close.shift()).iloc[-n:].mean()
    r = dict(origin=day(past.index[-11]),through=day(z.index[-1]),date=day(observed.index[-1]),
             close=observed.close.iloc[-12:].tolist(),lo=z.lo.tolist(),hi=z.hi.tolist(),
             volume=z.volume.tolist(),prev14=float(past.close.iloc[-n-1]),
             pro=float(pro),gap=float(gap),wad=float(wad))
    for k in R["actors"]:
        def ratio(segment):
            return float(100*segment[k].sum()/segment.volume.sum())
        x,y = ratio(z.iloc[:5]),ratio(z.iloc[5:])
        strength = [ratio(z.iloc[-size:]) for size in R["sizes"]]
        r[k] = dict(qty=z[k].tolist(),before=x,strength=strength,phase=phase(x,y),
                    absorb=bool(y<=-R["strong"] and z.close.iloc[-1]>=previous.iloc[5]))
    return r


def follow(frame,decision,end):
    # Simulate the price confirmation and flow exits separately on one common calendar.
    idx = frame.index
    start = decision+1
    period = frame.iloc[:end+1]
    close = float(period.close.iloc[-1])
    entry = float(period.open.iloc[start])
    trend = None
    for i in range(decision,decision+R["confirmThrough"]-D+1):
        if period.close.iloc[i]>period.close.iloc[i-R["trendDays"]:i].max():
            price = float(period.open.iloc[i+1])
            trend = dict(signal=day(idx[i]),start=day(idx[i+1]),price=price,ret=rnd(100*(close/price-1)))
            break
    stops = {}
    for k in R["actors"]:
        qty = period[k]
        stop = None
        n = R["exitDays"]
        for i in range(start,end):
            # The two 5-session windows end at i-2 and i-1, respectively.
            a = qty.iloc[i-n-1:i-1]
            b = qty.iloc[i-n:i]
            if a.isna().any() or b.isna().any():
                stop = "missing"
                break
            if a.sum()>0 and b.sum()<=0:
                price = float(period.open.iloc[i+1])
                stop = dict(through=day(idx[i-1]),signal=day(idx[i]),date=day(idx[i+1]),
                            price=price,ret=rnd(100*(price/entry-1)))
                break
        stops[k] = stop
    return trend,stops


def verify_timing(path,trend,stops):
    # path.iloc[5] is the day-11 decision. Recalculate dates with shifted windows.
    x = path.close.shift().rolling(R["trendDays"]).max()
    flags = (path.close>x).loc[path.index[5]:].iloc[:R["confirmThrough"]-D+1]
    t = flags[flags].index
    assert (trend["signal"] if trend else None)==(day(t[0]) if len(t) else None)
    if trend:
        assert trend["start"]==day(path.index[path.index.get_loc(t[0])+1])
    for k,stop in stops.items():
        prev = path[k].shift().rolling(R["exitDays"]).sum()
        flip = (prev.shift()>0)&(prev<=0)
        missing = prev.isna()|prev.shift().isna()
        eligible = (flip|missing).iloc[6:-1]
        dates = eligible[eligible].index
        if not len(dates):
            assert stop is None
        elif missing.at[dates[0]]:
            assert stop=="missing"
        else:
            assert stop["signal"]==day(dates[0])
            assert stop["date"]==day(path.index[path.index.get_loc(dates[0])+1])


def study(p,code,check):
    origins = weekly(p.close[p.volume>0]).iloc[26:].loc[R["start"]:END]
    rows,excluded = [],[]
    traded = p[p.volume>0]
    for origin in origins.date[origins["first"]].dropna():
        anchor = p.index.get_loc(origin)
        i = anchor+D
        reason = None
        if i>=len(p) or len(traded.loc[traded.index>p.index[i]])<HOLD:
            reason = "short"
        elif (p.volume.iloc[anchor:i+1]<=0).any():
            reason = "halt"
        elif p[R["actors"]].iloc[anchor+1:i].isna().any().any():
            reason = "missing"
        if reason:
            excluded.append([code,day(origin),reason])
            continue
        d = p.index[i]
        obs = traded.loc[:d].iloc[-R["pro"]-2:]
        assert len(obs)==R["pro"]+2 and obs.index[-12]==origin
        row = profile(obs)
        if check:
            changed = obs.copy()
            changed.loc[d,R["actors"]] = 1e12
            assert row==profile(changed)
        row["plunge"] = rnd(origins.loc[origins.date==origin,"ret"].iloc[0])
        row["volRatio"] = rnd(obs.volume.iloc[-11:-1].mean()/traded.loc[:origin].volume.iloc[-21:-1].mean())
        trade = outcome(traded,d,D)
        j = traded.index.get_loc(d)
        assert trade and trade["start"]==day(traded.index[j+1]) and trade["end"]==day(traded.index[j+HOLD])
        trend,stops = follow(traded,j,j+HOLD)
        if check:
            verify_timing(traded.iloc[j-5:j+HOLD+1],trend,stops)
        row.update(code=code,trend=trend,**trade)
        for k in R["actors"]:
            row[k]["stopMissing"] = stops[k]=="missing"
            row[k]["stop"] = None if stops[k]=="missing" else stops[k]
        rows.append(row)
    return rows,excluded


def walk(rows,k):
    def vote(data):
        return sum(r["r63"]>0 for r in data)*2>=len(data)
    out = dict(n=0,base=0,up=0,classified=0)
    for r in rows:
        if int(r["date"][:4])<R["walkStart"]:
            continue
        past = [a for a in rows if a["code"]==r["code"] and a["end"][:4]<r["date"][:4]]
        group = [a for a in past if a[k]["phase"]==r[k]["phase"]]
        up = r["r63"]>0
        out["n"]+=1
        out["up"]+=int(up)
        out["base"]+=int(vote(past)==up)
        out["classified"]+=int(vote(group or past)==up)
    return out


def compare(rows,k):
    """Exploratory sensitivity: preserve each calendar year's clustered market moves."""
    def summarize(a):
        excess = [r["r63"]-r["market"] for r in a]
        return dict(**stats(a),outperform=sum(x>0 for x in excess),excess=rnd(np.median(excess)))
    buy = [r for r in rows if r[k]["strength"][2]>0]
    other = [r for r in rows if r[k]["strength"][2]<=0]
    years = sorted({r["date"][:4] for r in rows})
    counts = np.zeros((len(years),2,2))
    for r in rows:
        counts[years.index(r["date"][:4]),int(r[k]["strength"][2]>0)]+=[r["r63"]>0,1]
    draws = np.random.default_rng(11).integers(len(years),size=(10000,len(years)))
    totals = counts[draws].sum(axis=1)
    both = totals[(totals[:,:,1]>0).all(axis=1)]
    rates = both[:,:,0]/both[:,:,1]
    ci = np.percentile(100*(rates[:,1]-rates[:,0]),[2.5,97.5])
    return dict(positive=summarize(buy),other=summarize(other),ci=ci.round(2).tolist())


def windows(prices,rows):
    # Secondary analysis: retain only events observable through all four horizons.
    sizes = (5,10,15,20)
    panels = {k:{n:[] for n in sizes} for k in R["actors"]}
    for r in rows:
        p = prices[r["code"]]
        i = p.index.get_loc(r["origin"])
        block = p.iloc[i+1:i+22]
        if len(block)<21 or (block.volume<=0).any() or block[R["actors"]].iloc[:20].isna().any().any():
            continue
        paths = {n:outcome(p,block.index[n],n+1) for n in sizes}
        if any(v is None for v in paths.values()):
            continue
        assert paths[10]["r63"]==r["r63"]
        for k in R["actors"]:
            for n in sizes:
                panels[k][n].append((block[k].iloc[:n].sum()>0,paths[n]))
    return {k:{n:dict(n=len(pairs),pos=stats([v for b,v in pairs if b]),
                      rest=stats([v for b,v in pairs if not b]))
               for n,pairs in table.items()} for k,table in panels.items()}


def controls(rows,k):
    # Descriptive OLS on subsequent excess return, no fitted value enters a decision.
    def estimate(sample):
        x = [[r[k]["strength"][2]>0, r["plunge"],100*(r["close"][-1]/r["close"][0]-1),
              np.log(r["volRatio"]),*[r["code"]==code for code in NAMES]] for r in sample]
        y = [r["r63"]-r["market"] for r in sample]
        return rnd(np.linalg.lstsq(x,y,rcond=None)[0][0])
    return dict(coef=estimate(rows),omit={c:estimate([r for r in rows if r["code"]!=c]) for c in NAMES})


def build(root,download,check):
    rows,excluded,invalid = [],[],{}
    prices = {}
    for code in NAMES:
        p,bad = inputs(root,code,download)
        prices[code] = p
        if bad:
            invalid[code] = bad
        events,skipped = study(p,code,check)
        rows.extend(events)
        excluded.extend(skipped)
    market = load(root,"KOSPI")
    for r in rows:
        a,b = float(market.at[pd.Timestamp(r["start"]),"open"]),float(market.at[pd.Timestamp(r["end"]),"close"])
        assert a>0 and b>0
        r.update(marketEntry=a,marketExit=b,market=rnd(100*(b/a-1)))
    below = [r for r in rows if r["close"][11]<=r["close"][0]]
    diagnostics = {k:dict(all=compare(rows,k),below=compare(below,k)) for k in R["actors"]}
    summary = {k:{phase:stats([r for r in rows if r[k]["phase"]==phase]) for phase in R["phases"]}
               for k in R["actors"]}
    return dict(rows=rows,excluded=excluded,invalid=invalid,stats=summary,diagnostics=diagnostics,
                windows=windows(prices,rows),control={k:controls(rows,k) for k in R["actors"]},
                walk={k:walk(rows,k) for k in R["actors"]})


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("--fetch",action="store_true")
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    report = build(args.root,args.fetch,args.check)
    out = ROOT/"pressure-data.js"
    body = "const pressureData="+json.dumps(report,allow_nan=False,separators=(",",":"))+";"
    if args.check:
        assert out.read_text(encoding="utf8").strip()==body
    else:
        out.write_text(body+"\n",encoding="utf8")
    print(len(report["rows"]),report["excluded"],report["invalid"],report["walk"])
    for k,t in report["stats"].items():
        for key,m in t.items():
            print(k,key,*m.values())
