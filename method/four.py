"""Four weeks after a first panic: reproduce flow_study and compare other stocks."""
import argparse
from collections import Counter, defaultdict
from functools import lru_cache
import json
from pathlib import Path
from statistics import mean, median

import pandas as pd

from collect_flow import NAMES
from desks import COLUMNS, PARTS, RULE, quality, source, trade
from flow_study import signals
from panic import day, load, rnd
from paunch import indicator
from projection import ROOT, archive


def calendar(root):
    history = pd.DataFrame(json.loads((root/"long.raw").read_bytes()))
    prices = pd.Series(history.closePrice.to_numpy(), index=pd.to_datetime(history.localDate))
    assert prices.index.is_unique and prices.index.is_monotonic_increasing

    @lru_cache(None)
    def prior(d):
        # Match the last close on or before each anniversary. No current-year return.
        out = []
        for n in range(1, 16):
            i = prices.index.searchsorted(d-pd.DateOffset(years=n), side="right")-1
            assert i >= 0 and prices.index[i+63] < d
            out.append(rnd(100*(prices.iloc[i+63]/prices.iloc[i]-1)))
        return out
    return prior


def inputs(root):
    for code, name in NAMES.items():
        p = load(root, code+"-bars").rename(columns=dict(openPrice="open",highPrice="high",
            lowPrice="low",closePrice="close",accumulatedTradingVolume="volume"))
        f = load(root, code+"-flow")
        if code == "005930":
            f.loc[:"2018-05-03"] *= 50
        yield code, name, p.join(f), False
    for code, name, p in source(root, False):
        if code=="000660":
            yield code, name, p, True
        if code in NAMES:
            continue
        p.loc[quality(p), COLUMNS] = float("nan")
        yield code, name, p.rename(columns={"institution_net":"institution","foreign_net":"foreign"}), False


def audit_detail(root, rows, p):
    # Follow-up after inspecting the aggregate results. Keep source discrepancies visible.
    base = load(root,"000660-flow").institution
    for r in rows:
        if r["origin"]<RULE["start"] or r["end"]>RULE["cutoff"]:
            continue
        group = p.loc[:r["through"]].tail(20)
        assert len(group)==20 and not quality(group).any()
        assert group.index.equals(base.loc[:r["through"]].tail(20).index)
        r["detail"] = [int(group[k].sum()) for k in PARTS]
        delta = group.institution_net-base.loc[group.index]
        r["diff"] = [[day(t),int(v)] for t,v in delta.items() if v]
        assert sum(r["detail"]) == r["a"]+r["b"]+delta.sum()
        if r["diff"]:
            print("source discrepancy",r["date"],r["diff"])


def ordinary(w, p, market):
    result = []
    for x in w.dropna(subset=["date","base","early","late","fall"]).itertuples():
        if not pd.isna(x.origin):
            continue
        j = p.index.get_loc(x.date)
        if j+63 >= len(p) or p.open.iloc[j+1] <= 0:
            continue
        end = p.index[j+63]
        result.append(dict(date=day(x.date), end=day(end), buy=bool(x.early+x.late>0),
            fall=rnd(x.fall), bounce=rnd(x.bounce),
            index=rnd(100*(market.close[x.date]/market.close[x.base]-1)),
            r63=rnd(100*(p.close[end]/p.open.iloc[j+1]-1)),
            market=rnd(100*(market.close[end]/market.open.iloc[j+1]-1))))
    return result


def pair(row, pool):
    out = {"date": row["date"]}
    for key in ("yes","no"):
        candidates = []
        for q in pool:
            if q["end"] >= row["origin"] or q["buy"] != (key=="yes"):
                continue
            gaps = [abs(row[k]-q[k]) for k in ("fall","bounce","index")]
            candidates.append(q | dict(distance=rnd(sum(gaps)), close=max(gaps)<=5))
        out[key] = min(candidates, key=lambda q:q["distance"], default=None)
    return out


def evaluate(code, raw, market, season, excluded, check):
    core = code in NAMES
    p = raw[raw.volume>0]
    assert raw.index.equals(market.loc[raw.index[0]:raw.index[-1]].index)
    w = signals(p, raw, market)
    w["base"] = w.date.shift(4)
    w["fall"] = w.ret.shift(4)
    turns = indicator(p).state.eq("turn")
    breaks = p.close.lt(p.close.shift().rolling(20).min())
    rows = []
    for x in w.dropna(subset=["origin"]).itertuples():
        o, d = x.origin, x.date
        if not core and day(o)<RULE["start"]:
            continue
        if pd.isna(d) or pd.isna(x.fall):
            excluded["week"] += 1
            continue
        if pd.isna(x.early+x.late+x.foreign):
            excluded["flow"] += 1
            continue
        i, j = raw.index.get_loc(d), p.index.get_loc(d)
        path = p.iloc[j+1:j+64]
        if len(path)<63:
            excluded["short"] += 1
            continue
        if path.open.iloc[0]<=0 or (not core and (raw.volume.iloc[i-20:i+2]<=0).any()):
            excluded["halt"] += 1
            continue
        f = raw.iloc[i-20:i]
        post = raw.institution.loc[o:d].iloc[1:-1]
        assert 0<len(post)<=20 and post.notna().all()
        hit = turns.loc[o:d]
        pinch = day(hit.idxmax()) if hit.any() else None
        past = season(d)
        good = median(past)>0
        buy = bool(x.early+x.late>0)
        if check:
            assert market.loc[d:x.Index].index[-1]==d, (code,d)
            assert x.through == f.index[-1] and x.base==o
            assert x.early==f.institution.iloc[:10].sum() and x.late==f.institution.iloc[10:].sum()
            assert turns.loc[o:d].equals(indicator(p.loc[:d]).state.eq("turn").loc[o:d])
            assert path.index[0]>d and path.index[-1]==p.index[j+63]
            assert x.turn==(p.close[d]>w.price.loc[:x.Index].iloc[-3:-1].max(skipna=False))
        r = dict(code=code, core=core, origin=day(o), date=day(d), through=day(x.through),
                 a=int(x.early), b=int(x.late), buy=buy, post=int(post.sum()), days=len(post),
                 pinch=pinch, good=good, season=past, turn=bool(x.turn),
                 all=bool(buy and pinch and good and x.turn),
                 fall=rnd(x.fall), bounce=rnd(x.bounce),
                 index=rnd(100*(market.close[d]/market.close[o]-1)),
                 actors=[] if core else [bool(f[c].sum()>0) for c in COLUMNS[1:4]],
                 **trade(path,market))
        r["exit"] = None
        flags = breaks.loc[path.index[:-1]]
        if flags.any():
            k = int(flags.argmax())
            price = path.open.iloc[k+1]
            assert price>0
            r["exit"] = [day(path.index[k]), day(path.index[k+1]), rnd(100*(price/path.open.iloc[0]-1))]
        rows.append(r)
    pool = ordinary(w,p,market) if code=="000660" else []
    return rows, pool


def walk(rows, start):
    totals = Counter()
    for year in range(start, 2027):
        past = [x for x in rows if int(x["end"][:4])<year]
        test = [x for x in rows if int(x["date"][:4])==year]
        totals["n"] += len(test)
        totals["up"] += sum(x["r63"]>0 for x in test)
        for k in ["buy","pinch","good","turn","all"]:
            def flag(r):
                return bool(r["buy"] and r[k])
            for side in (False, True):
                group = [r for r in past if flag(r)==side] or past
                vote = 2*sum(r["r63"]>0 for r in group)>=len(group)
                totals[k] += sum((r["r63"]>0)==vote for r in test if flag(r)==side)
    return totals


def matched(rows):
    cells = defaultdict(lambda: [[],[]])
    for x in rows:
        cells[x["date"], x["bounce"]>0][x["buy"]].append(x["r63"]-x["market"])
    both = [(a,b) for a,b in cells.values() if a and b]
    diff = [mean(b)-mean(a) for a,b in both]
    return dict(n=len(diff), events=sum(len(a)+len(b) for a,b in both),
                positive=sum(d>0 for d in diff), gap=rnd(mean(diff)), med=rnd(median(diff)))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    market, season = load(args.root,"KOSPI"), calendar(args.root)
    rows, names, excluded = [], {}, {"core":Counter(),"ext":Counter()}
    for code,name,raw,detail in inputs(args.root):
        if detail:
            audit_detail(args.root,hy,raw)
            continue
        names[code] = name
        group, pool = evaluate(code,raw,market,season,excluded["core" if code in NAMES else "ext"],args.check)
        if code=="000660":
            hy = group
            pairs = [pair(x,pool) for x in hy if x["buy"]]
        rows.extend(group)
    assert len(names)==199
    old = {(s["code"],x["origin"]):x for s in archive("flow-data.js") for x in s["rows"]}
    core = {(x["code"],x["origin"]):x for x in rows if x["core"]}
    assert old.keys()==core.keys(),old.keys()^core.keys()
    assert all(core[k][t]==r[t] for k,r in old.items() for t in ("r63","buy","date","turn","mdd"))
    ext = [x for x in rows if not x["core"]]
    report = dict(walk=dict(hy=walk(hy,2011),ext=walk(ext,2020)), matched=matched(ext),excluded=excluded)
    print(len(ext), report)
    body = "const fourData="+json.dumps(dict(rows=rows,names=names,pairs=pairs,**report),
        ensure_ascii=False,allow_nan=False,separators=(",",":"))+";\n"
    file = ROOT/"four-data.js"
    if args.check:
        assert file.read_text(encoding="utf8")==body
    else:
        file.write_text(body,encoding="utf8")


if __name__=="__main__":
    main()
