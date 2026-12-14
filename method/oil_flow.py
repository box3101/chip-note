"""Four weeks after panic. Reuse the original Korean events and weekly US observations."""
import argparse
from bisect import bisect_right
from collections import Counter, defaultdict
from datetime import date, timedelta
import json
from pathlib import Path
from statistics import mean, median

import pandas as pd

from collect_flow import NAMES
from desks import RULE, quality, source, trade
from panic import day, load, rnd, weekly
from projection import ROOT, archive

KEYS = ("oil", "macro", "turn", "combo")


def conditions(oil, decision, lag):
    # The publication buffer is measured from the actual Korean decision date.
    limit = (date.fromisoformat(decision)-timedelta(days=lag)).isoformat()
    dates = oil["dates"]
    j = bisect_right(dates, limit)-1
    assert 22 <= j < len(oil["us"]["oil"]["v"])
    prices = [oil["us"][k]["v"] for k in ("oil", "rate", "gold")]
    w = prices[0]
    recent = next((dates[t] for t in range(j-2, j-15, -1)
                   if w[t] < min(w[t-8:t]) and w[t] <= min(w[t+1:t+3])), None)
    return dict(asof=dates[j], bottom=recent, down=[v[j] < v[j-4] for v in prices])


def external(root, fetch, check=False):
    market = load(root, "KOSPI")
    rows, names, excluded = [], {}, Counter()
    for code, name, p in source(root, fetch):
        if code in NAMES:
            continue
        names[code] = name
        assert p.index.is_unique and p.index.equals(market.loc[p.index[0]:RULE["cutoff"]].index)
        traded = p.loc[p.volume > 0]
        bars = weekly(traded.close)
        invalid = quality(p)
        for friday, shock in bars.iloc[26:].loc[RULE["start"]:].query("first").iterrows():
            at = friday + pd.Timedelta(weeks=4)
            if at > bars.index[-1]:
                excluded["short"] += 1
                continue
            before = bars.loc[:at].tail(3)
            if before.date.isna().any():
                excluded["missing"] += 1
                continue
            d = before.date.iloc[-1]
            j = p.index.get_loc(d)
            past = p.iloc[j-20:j]
            if len(past) != 20 or invalid.iloc[j-20:j].any() or (past.volume <= 0).any():
                excluded["flow"] += 1
                continue
            path = traded.loc[d:].iloc[1:64]
            if len(path) < 63:
                excluded["short"] += 1
                continue
            if path.open.iloc[0] <= 0 or market.loc[path.index[0],"open"] <= 0:
                excluded["halt"] += 1
                continue
            r = dict(code=code, origin=day(shock.date), date=day(d), through=day(past.index[-1]),
                     buy=bool(past.institution_net.sum()>0), turn=bool(before.turn.iloc[-1]),
                     **trade(path, market))
            if check:
                prices = traded.loc[:d].close.resample("W-FRI").last()
                assert prices.index[-1]==at and prices.index[-5]==friday
                hit = prices <= .9*prices.shift(13)
                assert hit.iloc[-5] and not hit.iloc[-18:-5].any()
                assert (prices.iloc[-1]>max(prices.iloc[-3:-1]))==r["turn"]
                assert (p.loc[p.index<d,"institution_net"].tail(20).sum()>0)==r["buy"]
                assert r["through"] < r["date"] < r["start"] < r["end"] <= RULE["cutoff"]
                track = [path.open.iloc[0], *path.close]
                assert rnd(100*(track[-1]/track[0]-1)) == r["r63"]
                assert rnd(100*(min(track)/track[0]-1)) == r["low"]
                assert rnd(100*min(x/max(track[:k+1])-1 for k,x in enumerate(track)))==r["mdd"]
                low = track.index(min(track))
                assert next((k for k,x in enumerate(track[low:]) if x>=track[0]),None)==r["recovery"]
            rows.append(r)
    return rows, names, dict(excluded)


def summarize(rows):
    if not rows:
        return dict(n=0)
    ret = [x["r63"] for x in rows]
    below = [r for r in rows if r["low"]<0]
    back = [r["recovery"] for r in below if r["recovery"] is not None]
    groups = defaultdict(list)
    for r in rows:
        groups[date.fromisoformat(r["date"]).isocalendar()[:2]].append(r["r63"]>0)
    return dict(n=len(rows), up=sum(x>0 for x in ret), beat=sum(r["r63"]>r["market"] for r in rows),
                mean=rnd(mean(ret)), median=rnd(median(ret)), worst=min(r["low"] for r in rows),
                mdd=min(r["mdd"] for r in rows), below=len(below), recovered=len(back),
                days=median(back) if back else None, weeks=len(groups),
                weekUp=rnd(100*mean(mean(x) for x in groups.values())))


def walk(rows, key, start):
    def vote(g):
        return sum(x["r63"]>0 for x in g)*2 >= len(g)
    s = dict(n=0, up=0, base=0, hit=0, changed=0, fallback=0)
    for year in sorted({r["date"][:4] for r in rows if int(r["date"][:4])>=start}):
        past = [r for r in rows if r["end"][:4]<year]
        base, votes = {}, {}
        for b in (True,False):
            group = [r for r in past if r["buy"]==b]
            base[b] = vote(group or past)
            for f in (True,False):
                sub = [r for r in group if r[key]==f]
                votes[b,f] = vote(sub) if len(sub)>=5 else None
        for r in rows:
            if r["date"][:4]!=year:
                continue
            b = base[r["buy"]]
            extra = votes[r["buy"],r[key]]
            pred = b if extra is None else extra
            up = r["r63"]>0
            s["n"] += 1
            s["up"] += up
            s["base"] += b==up
            s["hit"] += pred==up
            s["changed"] += pred!=b
            s["fallback"] += extra is None
    return s


def compare(rows, start):
    result = {}
    for key in KEYS:
        parts = [[summarize([r for r in rows if r["buy"]==buy and r[key]==flag])
                  for flag in (True,False)] for buy in (True,False)]
        result[key] = dict(parts=parts, walk=walk(rows,key,start))
    return result


def matched(rows):
    # Follow-up: compare stocks on shared decision dates, each date weighted once.
    groups = defaultdict(lambda: ([], []))
    for r in rows:
        groups[r["date"]][int(r["buy"])].append(r)
    dates = [(a,b) for a,b in groups.values() if a and b]
    def spread(group, adjust):
        return mean(r["r63"]-adjust*r["market"] for r in group)
    def diff(adjust):
        return rnd(mean(spread(b,adjust)-spread(a,adjust) for a,b in dates))
    return dict(n=len(dates), index=rnd(mean(r["market"] for r in rows if r["buy"])),
                r63=diff(False), alpha=diff(True))


def build(root, fetch):
    oil = archive("oil-lead-data.js")
    core = archive("flow-data.js")
    rows, names, excluded = external(root, fetch)
    assert len(names)==191 and sum(len(x["rows"]) for x in core)==181
    output = dict(outside=len(rows), companies=len({r["code"] for r in rows}), excluded=excluded, delays=[])
    for lag in (7,14):
        memo = {}
        def add(r):
            d = r["date"]
            if d not in memo:
                memo[d] = conditions(oil,d,lag)
            c = memo[d]
            low, macro = bool(c["bottom"]),sum(c["down"])>=2
            return dict(r,**c,oil=low,macro=macro,combo=low and macro and r["turn"])
        groups = []
        for a in core:
            events = list(map(add,a["rows"]))
            cases = [{k:r[k] for k in ("date","asof","bottom","down","oil","macro","combo")} for r in events]
            groups.append(dict(name=a["name"],code=a["code"],cases=cases,results=compare(events,2011)))
        more = list(map(add,rows))
        if lag == 7:
            output["matched"] = [matched([r for r in more if r["oil"]==flag]) for flag in (True,False)]
        groups.append(dict(name="추가 191종목",results=compare(more,2020)))
        late = [r for r in more if r["date"]>=RULE["split"]]
        groups[-1]["late"] = {k:v["parts"] for k,v in compare(late,2022).items()}
        output["delays"].append(groups)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("--fetch",action="store_true")
    args = parser.parse_args()
    result = build(args.root,args.fetch)
    (ROOT/"oil-flow-data.js").write_text("const oilFlowData="+json.dumps(
        result,ensure_ascii=False,separators=(",",":"),allow_nan=False)+";\n",encoding="utf8")
