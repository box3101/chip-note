"""Which projection, if any, passed a trailing walk-forward check at the cutoff?"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from continuation import prices as us_prices
from panic import day, load
from phase import METHODS, corrs, forecast
from projection import ROOT, archive, prices


def choose(prior,good,key):
    if len(prior)<16:
        return None
    assert len(prior)==16
    values = np.array([r[key] for r in prior])
    same = values[[r["good"]==good for r in prior]]
    avg = values.mean(axis=0)
    positive = (values>0).sum(axis=0)
    recent = (values[-3:]>0).sum(axis=0)
    matched = same.mean(axis=0) if len(same) else np.zeros(len(METHODS))
    ok = (positive>8)&(avg>0)&(recent>=2)
    def winner(scores,eligible):
        if not eligible.any():
            return None
        return METHODS[np.argmax(np.where(eligible,scores,-np.inf))]
    stats = [[int(n),float(m),int(l),float(v) if len(same) else None]
             for n,m,l,v in zip(positive,avg,recent,matched)]
    return dict(base=winner(avg,ok),pick=winner(matched,ok&(len(same)>=4)&(matched>0)),
                same=len(same),stats=stats)


def apply(row,prior):
    assert not prior or prior[-1]["end"]==row["date"]
    return {k+"Pick":choose(prior,row["good"],k) for k in ("full","short")}


def context(p,vix,rate):
    # Keep identical cutoffs for all four series, including SOX.
    def at(series,lag,n):
        loc = series.index.searchsorted(p.index-pd.Timedelta(days=lag),side="right")-1
        dates = series.index.strftime("%Y-%m-%d").to_numpy()
        vals = series.to_numpy()
        return dates[loc-n],vals[loc-n],dates[loc],vals[loc],loc>=n
    streams = [at(p,0,63),at(vix,1,5),at(rate,7,21)]
    def row(i):
        inputs = []
        for start,x,end,y,valid in streams:
            assert valid[i]
            inputs.append([start[i],float(x[i]),end[i],float(y[i])])
        (a,b,c) = inputs
        good = sum([a[3]>a[1],b[3]<b[1],c[3]<c[1]])>=2
        return dict(date=a[2],inputs=inputs,good=good)
    return row


def trade(p,i,entry):
    track = np.r_[entry,p[i+1:i+64]]
    low = int(track.argmin())
    back = np.flatnonzero(track[low:]>=entry)
    return [float(100*(track[-1]/entry-1)),float(100*(track[low]/entry-1)),
            float(100*(track/np.maximum.accumulate(track)-1).min()),int(back[0]) if back.size else None]


def evaluate(history,key):
    # total, positive, selected, correct selected, positive selected, correct with
    # bullish fallback, no-context baseline, majority vote, context only.
    out = [0]*9
    for i in range(16,len(history)):
        r,signals = history[i]
        prior = [q for q,_ in history[i-16:i]]
        assert prior[-1]["end"]==r["date"]
        gate = choose(prior,r["good"],key)
        predictions,up = signals[key]
        def hit(k):
            return (k is None or predictions[METHODS.index(k)])==up
        active = gate["pick"] is not None
        correct = hit(gate["pick"])
        stats = [1,up,active,active and correct,active and up,correct,hit(gate["base"]),
                 (sum(predictions)>=3)==up,r["good"]==up]
        out = [a+int(b) for a,b in zip(out,stats)]
    return out


def study(p,opens,ref,vix,rate,days,check):
    t0 = p.index.searchsorted("2014-01-01")
    stop = p.index.searchsorted("2026-10-30",side="right")
    market = context(p,vix,rate)
    x = p.to_numpy()
    def sample(i):
        known = p.iloc[:i+1]
        paths = forecast(known,63)["paths"]
        arr = np.array([paths[k] for k in METHODS])
        row = market(i)
        row["end"] = day(p.index[i+63])
        signals = {}
        for key,n in [("full",63),("short",days)]:
            actual = 100*np.log(x[i:i+n+1]/x[i])
            row[key] = np.round(corrs(arr[:,:n+1],actual),7).tolist()
            signals[key] = ((arr[:,n]>0).tolist(),bool(actual[-1]>0))
        return row,signals
    offsets,history = [],[]
    for offset in range(63):
        seq = []
        for i in range(t0+offset,stop-63,63):
            r,signals = sample(i)
            if not offset:
                # A halt can leave zero opens elsewhere in the price history.
                # Validate the exact entry date, never shift it silently.
                assert np.isfinite(opens.iloc[i+1]) and opens.iloc[i+1]>0,day(p.index[i+1])
                r.update(**apply(r,history[-16:]),open=float(opens.iloc[i+1]),last=float(x[i+63]),
                         trade=trade(x,i,opens.iloc[i+1]))
                history.append(r)
            seq.append((r,signals))
        offsets.append({key:evaluate(seq,key) for key in ("full","short")})
    assert [r["date"] for r in history]==[q["dates"][0] for q in ref["history"]]
    views = []
    for source in ref["views"]:
        i = p.index.get_loc(source["dates"][0])
        r = market(i)
        prior = [sample(j)[0] for j in range(i-16*63,i,63)]
        views.append(dict(**r,past=prior,**apply(r,prior)))
    if check:
        for i,r in enumerate(history):
            prior = history[max(0,i-16):i]
            for key in ("full","short"):
                assert r[key+"Pick"]==choose(prior,r["good"],key)
            # Rebuild all input dates after truncating the three underlying series.
            t = pd.Timestamp(r["date"])
            for series,lag,n,inputs in zip((p,vix,rate),(0,1,7),(63,5,21),r["inputs"]):
                past = series.loc[:t-pd.Timedelta(days=lag)]
                assert inputs==[day(past.index[-1-n]),past.iloc[-1-n],day(past.index[-1]),past.iloc[-1]]
    print(ref["name"],offsets[0],flush=True)
    return dict(name=ref["name"],days=days,history=history,views=views,offsets=offsets)


def build(root,check):
    vix = pd.read_csv(root/"vix.csv")
    vix.index = pd.to_datetime(vix.DATE,format="%m/%d/%Y")
    assert vix.index.is_monotonic_increasing and vix.index.is_unique
    us = us_prices(root,False)
    rate = us["rate"]
    rate.index = pd.to_datetime(rate.index)
    result = []
    for code,ref in zip(("KOSPI","005930","000660","SOX"),archive("phase-data.js")["assets"],strict=True):
        if code=="SOX":
            p = us["sox"]
            p.index = pd.to_datetime(p.index)
            q = json.loads((root/"sox.json").read_bytes())["chart"]["result"][0]
            opens = pd.Series(q["indicators"]["quote"][0]["open"][:len(p)],index=p.index)
        else:
            p = prices(root,code)
            opens = load(root,code).open.reindex(p.index)
        result.append(study(p,opens,ref,vix.CLOSE,rate,43 if code=="SOX" else 41,check))
    return result


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("--check",action="store_true")
    args = cli.parse_args()
    body = "const selectionData="+json.dumps(build(args.root,args.check),ensure_ascii=False,
                                           allow_nan=False,separators=(",",":"))+";\n"
    target = ROOT/"selection-data.js"
    if args.check:
        assert target.read_text(encoding="utf8")==body
    else:
        target.write_text(body,encoding="utf8")
