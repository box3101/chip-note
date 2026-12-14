"""First observable joint condition, independent of the four-week outcome."""
import argparse
import json
from pathlib import Path
from statistics import mean, median

import pandas as pd

from collect_flow import NAMES
from confirmation import market_data, R as BASE
from flow_study import path_metrics
from panic import END, day, load, rnd, weekly
from projection import ROOT, archive

RULE = json.loads(Path(__file__).with_name("early-rules.json").read_text())
LAST, HOLD = RULE["lastDay"], RULE["hold"]
assert [RULE[k] for k in ("netDays","breadthDays","vixDays")] == BASE["laggedWindows"]
assert RULE["cutoff"] == day(END) and HOLD == BASE["horizon"]


def inputs(root, market, code, info):
    qty = load(root, code+"-flow").institution
    if code == "005930":
        qty.loc[:"2018-05-03"] *= 50
    frame = info.copy()
    frame["qty"] = qty.reindex(market.index).shift()
    frame["net"] = frame.qty.rolling(RULE["netDays"]).sum()
    frame.loc[(frame.index-frame.us).dt.days>6,"delta"] = float("nan")
    return frame


def observe(p, data, origin):
    # Include day 0 for lag sensitivity. All quantity fields are shifted one KRX day.
    dates = data.loc[origin:].index[:LAST+1]
    days = []
    for i,d in enumerate(dates):
        x = data.loc[d]
        post = data.qty.loc[dates[2]:d].sum(skipna=False) if i>=2 else None
        days.append([day(d),rnd(p.at[d,"close"]),day(x.us),day(x.through),
                     rnd(x.net),rnd(x.delta),rnd(x.breadth),rnd(post)])
    return days


def qualifies(row):
    net,delta,width = row[4:7]
    if None in (net,delta,width):
        return None
    return net>0 and delta<0 and width>0


def trigger(days,lag=0,required=1):
    streak = 0
    for i in range(RULE["firstDay"],len(days)):
        state = qualifies(days[i-lag])
        if state is None:
            return None,"missing"
        streak = streak+1 if state else 0
        if streak==required:
            return i,"hit"
    return None, "none" if len(days)==LAST+1 else "pending"


def outcome(p,d,offset):
    after = p.loc[p.index>d]
    after = after[after.volume>0].iloc[:HOLD]
    if len(after)<HOLD or after.open.iloc[0]<=0:
        return None
    entry = after.open.iloc[0]
    path = after.close
    return dict(date=day(d),offset=int(offset),start=day(path.index[0]),end=day(path.index[-1]),
                open=rnd(entry),exit=rnd(path.iloc[-1]),r63=rnd(100*(path.iloc[-1]/entry-1)),
                lowDay=int(path.argmin())+1,**path_metrics(path,entry))


def early(p,days,lag,required=1):
    i,state = trigger(days,lag,required)
    if i is None:
        return None,state
    d = pd.Timestamp(days[i][0])
    r = outcome(p,d,i)
    if r is None:
        return None,"short"
    anchor = days[0][1]
    r.update(pre=all(100*x[1]<(100+RULE["reboundPct"])*anchor for x in days[1:i+1]),
             below=days[i][1]<=anchor,post=days[i-lag][7],
             bounce=rnd(100*(days[i][1]/anchor-1)))
    return r,state


def event(code,p,data,origin,wdate,check):
    days = observe(p,data,origin)
    a,state = early(p,days,0)
    b,late = early(p,days,1)
    # Additional exploratory two-consecutive-day check, not part of the fixed plan.
    repeat,_ = early(p,days,0,2)
    result = dict(code=code,origin=day(origin),days=days,first=a,delayed=b,state=state,
                  lateState=late,week=None,repeat=repeat)
    if check:
        for lag in RULE["delays"]:
            i,_ = trigger(days,lag)
            limit = i or len(days)-1
            end = pd.Timestamp(days[limit][0])
            truncated = observe(p.loc[:end],data.loc[:end],origin)
            assert trigger(truncated,lag)==trigger(days,lag)
            for k in range(1,limit):
                assert trigger(days[:k+1],lag)[0] is None
    if pd.notna(wdate):
        offset = data.index.get_loc(wdate)-data.index.get_loc(origin)
        w = outcome(p,wdate,offset)
        if w:
            x = data.loc[wdate]
            w["joint"] = qualifies([None]*4+[rnd(x.net),rnd(x.delta),rnd(x.breadth)])
            result["week"] = w
            if a:
                result.update(lead=int(offset-a["offset"]),cheaper=a["open"]<w["open"],
                              common=rnd(100*(w["exit"]/a["open"]-1)))
    return result


def stats(a):
    def med(key):
        values = [x[key] for x in a if x[key] is not None]
        return rnd(median(values)) if values else None
    return dict(n=len(a),up=sum(x["r63"]>0 for x in a),near=sum(x["lowDay"]<=RULE["earlyLow"] for x in a),
                median=med("r63"),mean=rnd(mean(x["r63"] for x in a)) if a else None,
                draw=med("low"),worst=min((x["mdd"] for x in a),default=None),
                recovery=med("recovery"),unrecovered=sum(x["recovery"] is None for x in a))


def verify_windows(root,market,events):
    """Read raw files again and slice strictly before each decision, without rolling shifts."""
    us = pd.read_csv(root/"vix.csv")
    us.index = pd.to_datetime(us.DATE,format="%m/%d/%Y")
    raw = json.loads((root/"updown-cnt-info.json").read_bytes())["kospi"]
    width = {r["std_date"]:r["up_cnt"]-r["down_cnt"] for r in raw
             if r["std_date"] in market.index and
             abs(float(r["end_price"])-market.at[pd.Timestamp(r["std_date"]),"close"])<=BASE["marketTolerance"]}
    flows = {c:load(root,c+"-flow").institution for c in NAMES}
    flows["005930"].loc[:"2018-05-03"] *= 50
    for e in events:
        flow = flows[e["code"]]
        for i,(date,_,american,through,net,delta,adv,post) in enumerate(e["days"]):
            d = pd.Timestamp(date)
            prior = market.index[market.index<d][-RULE["netDays"]:]
            v = us.CLOSE[us.index<d]
            assert through==day(prior[-1]) and american==day(v.index[-1])
            assert delta==rnd(v.iloc[-1]-v.iloc[-1-RULE["vixDays"]])
            assert net==rnd(flow.reindex(prior).sum(skipna=False))
            days = [day(x) for x in prior[-RULE["breadthDays"]:]]
            assert adv==(sum(width[k] for k in days) if all(k in width for k in days) else None)
            span = prior[prior>pd.Timestamp(e["origin"])]
            assert post==(rnd(flow.reindex(span).sum(skipna=False)) if i>=2 else None)


def build(root,check):
    market = load(root,"KOSPI")
    info,_ = market_data(root,market)
    control = {(r["code"],r["date"]):r for r in archive("confirmation-data.js")["panel"]}
    events = []
    for code in NAMES:
        p = load(root,code)
        data = inputs(root,market,code,info)
        w = weekly(p.close[p.volume>0])
        w["later"] = w.date.shift(-RULE["controlWeeks"])
        for x in w.loc[RULE["from"]:END].itertuples():
            if not x.first or pd.isna(x.date):
                continue
            row = event(code,p,data,x.date,x.later,check)
            ref = control.get((code,day(x.later))) if pd.notna(x.later) else None
            row["primary"] = ref is not None
            if ref:
                assert row["week"]["joint"]==ref["joint"] and row["week"]["r63"]==ref["r63"]
                assert row["state"] in ("hit","none")
            events.append(row)
    if check:
        verify_windows(root,market,events)
    main = [r for r in events if r["primary"]]
    assert len(main)==len(control)
    first = [e["first"] for e in main if e["first"]]
    week = [e["week"] for e in main if e["week"]["joint"]]
    matched = [e for e in main if e["first"] and e["week"]["joint"]]
    groups = dict(first=first,week=week,delayed=[e["delayed"] for e in main if e["delayed"]],
                  full=[e["first"] for e in events if e["first"]],
                  repeat=[e["repeat"] for e in main if e["repeat"]],
                  repeatBase=[e["first"] for e in main if e["repeat"]],
                  belowPost=[a for a in first if a["below"] and (a["post"] or 0)>0],
                  pre=[a for a in first if a["pre"]],below=[a for a in first if a["below"]],
                  post=[a for a in first if (a["post"] or 0)>0],
                  before=[a for a in first if a["end"]<RULE["split"]],
                  after=[a for a in first if a["date"]>=RULE["split"]],
                  paired=[e["first"] for e in matched],pairedWeek=[e["week"] for e in matched],
                  interim=[e["first"] for e in main if e["first"] and not e["week"]["joint"]],
                  unconditional=[e["week"] for e in main if e["first"]])
    for i in range(1,LAST,5):
        groups[str(i)] = [a for a in first if i<=a["offset"]<i+5]
    return dict(events=events,stats={k:stats(v) for k,v in groups.items()})


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    report = build(args.root,args.check)
    out = ROOT/"early-data.js"
    body = "const earlyData="+json.dumps(report,allow_nan=False,separators=(",",":"))+";"
    if args.check:
        assert out.read_text(encoding="utf8").strip()==body
    else:
        out.write_text(body+"\n",encoding="utf8")
    for key,x in report["stats"].items():
        print(key,*x.values())
    print("outside panel",[(e["code"],e["origin"],e["state"]) for e in report["events"] if not e["primary"]])
