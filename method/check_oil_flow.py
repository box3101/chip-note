"""Rebuild from daily records, verify point-in-time joins and annual scores."""
from pathlib import Path
import sys
from statistics import median

import pandas as pd
from projection import ROOT, archive

assert (ROOT/"oil-flow-data.js").exists(), "Missing panic and US market comparison"
from oil_flow import build, conditions, summarize, walk, external

root = Path(sys.argv[1])
published = archive("oil-flow-data.js")
assert "matched" in published, "Missing same-day comparison"
oil = archive("oil-lead-data.js")
flow = archive("flow-data.js")
assert published == build(root, False)
rows, names, excluded = external(root, False, check=True)
assert len(names) == 191 and not set(names).intersection(a["code"] for a in flow)
assert excluded == published["excluded"]
df = pd.DataFrame(rows)
df["oil"] = df.date.map(lambda d: bool(conditions(oil,d,7)["bottom"]))
df["alpha"] = df.r63-df.market
for i,flag in enumerate((True,False)):
    g=df[df.oil==flag]
    m=published["matched"][i]
    assert abs(g[g.buy].market.mean()-m["index"])<.0001
    for col in ("r63","alpha"):
        pivot=g.pivot_table(index="date",columns="buy",values=col,aggfunc="mean").dropna()
        diff=pivot[True]-pivot[False]
        assert len(diff)==m["n"] and abs(diff.mean()-m[col])<.0001
for a in flow:
    rows.extend(dict(r,code=a["code"]) for r in a["rows"])
assert len(rows)==published["outside"]+181
dates = pd.to_datetime(oil["dates"][:-1])
us = pd.DataFrame({k:v["v"] for k,v in oil["us"].items()},index=dates)
candidate = (us.oil>0) & (us.oil < us.oil.shift().rolling(8).min())
confirmed = candidate.shift(2,fill_value=False) & (us.oil.shift(2) <= us.oil.rolling(2).min())
for lag in (7,14):
    for d in {r["date"] for r in rows}:
        cutoff = pd.Timestamp(d)-pd.Timedelta(days=lag)
        hist = us.loc[:cutoff]
        recent = confirmed.loc[:cutoff].tail(13)
        expected = str((recent[recent].index[-1]-pd.Timedelta(weeks=2)).date()) if recent.any() else None
        obs = conditions(oil,d,lag)
        assert obs["asof"]==str(hist.index[-1].date()) and obs["bottom"]==expected
        assert obs["down"]==[bool(hist[k].iloc[-1]<hist[k].iloc[-5]) for k in ("oil","rate","gold")]
    for i, group in enumerate([a["rows"] for a in flow]+[[r for r in rows if r["code"] in names]]):
        pool=[]
        for r in group:
            c=conditions(oil,r["date"],lag)
            pool.append(dict(r,oil=bool(c["bottom"]),macro=sum(c["down"])>=2,
                             combo=bool(c["bottom"] and sum(c["down"])>=2 and r["turn"])))
        for key in ("oil","macro","turn","combo"):
            s=walk(pool,key,2020 if i==8 else 2011)
            tally=[0]*6
            for r in pool:
                y=r["date"][:4]
                if int(y)<(2020 if i==8 else 2011):
                    continue
                past=[a for a in pool if a["end"][:4]<y]
                same=[a for a in past if a["buy"]==r["buy"]]
                sub=[a for a in same if a[key]==r[key]]
                def vote(a):
                    return sum(1 if x["r63"]>0 else -1 for x in a)>=0
                b=vote(same or past)
                v=vote(sub) if len(sub)>=5 else b
                up=r["r63"]>0
                tally=[a+int(b) for a,b in zip(tally,[1,up,b==up,v==up,v!=b,len(sub)<5])]
            assert tally==[s[k] for k in ("n","up","base","hit","changed","fallback")]
            for sign in (True,False):
                g=[r for r in pool if r["buy"] and r[key]==sign]
                summary=summarize(g)
                assert summary["n"]==len(g)
                if g:
                    assert summary["up"]==sum(x["r63"]>0 for x in g)
                    assert summary["beat"]==sum(x["r63"]>x["market"] for x in g)
                    assert abs(summary["median"]-median(x["r63"] for x in g))<.0001
                    assert summary["worst"]==min(x["low"] for x in g)
print("OK: raw external events, decision cutoffs, US observations, 7/14 days and annual votes")
