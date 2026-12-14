"""Separate lag identification on chart traces from walk-forward market tests."""
import argparse
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
import json

import numpy as np
import pandas as pd
import requests

from absorb import sources
from context import sox_prices
from curve import wave
from panic import day
from projection import ROOT, archive, prices
from timing import extrema

LAGS = np.arange(66,199)
PERIODS = np.arange(21,127)
METHODS = ("fixed","lag","phase","calendar","blend")


def pack(a):
    return np.round(a,9).tolist()


def norm(a):
    delta = a-a[0]
    return delta/np.sqrt(np.mean(delta**2))


def corrs(a,b):
    x = a-a.mean(axis=-1,keepdims=True)
    y = b-b.mean(axis=-1,keepdims=True)
    return (x*y).sum(axis=-1)/np.maximum(1e-15,np.linalg.norm(x,axis=-1)*np.linalg.norm(y,axis=-1))


@lru_cache(maxsize=1)
def basis():
    t = np.arange(-755,1).reshape(3,252)
    angle = 2*np.pi*t[None,:,:]/PERIODS[:,None,None]
    design = np.stack([np.cos(angle),np.sin(angle)],axis=-1)
    trend = np.stack([np.ones(252),np.linspace(-1,1,252)],axis=1)
    return np.linalg.pinv(design)@(np.eye(252)-trend@np.linalg.pinv(trend))


def stable(close,h):
    # All three regressions share a time origin at the cutoff.
    y = np.log(close[-756:]).reshape(3,252)
    coefs = np.einsum("pjkt,jt->pjk",basis(),y)
    z = coefs[:,:,0]+1j*coefs[:,:,1]
    vector = (z/np.maximum(1e-14,np.abs(z))).mean(axis=1)
    scores = np.median(np.abs(z),axis=1)*np.abs(vector)**2
    parts = []
    result = np.zeros(h+1)
    for k in np.argsort(-scores,kind="stable"):
        period = int(PERIODS[k])
        if any(abs(1/period-1/p)<1/252 for p,*_ in parts):
            continue
        angle = float(np.angle(vector[k]))
        parts.append([period,float(scores[k]),angle,float(abs(vector[k]))])
        result += scores[k]*np.cos(2*np.pi*np.arange(h+1)/period-angle)
        if len(parts)==3:
            break
    assert len(parts)==3
    return norm(result),parts


def stock(root,symbol,fetch):
    file = root/f"daily-{symbol}.json"
    if fetch and not file.exists():
        r = requests.get("https://query1.finance.yahoo.com/v8/finance/chart/"+symbol,
                         params=dict(period1=1167609600,period2=1640995200,interval="1d"),
                         headers={"User-Agent":"Mozilla/5.0"},timeout=40)
        r.raise_for_status()
        assert r.json()["chart"]["result"][0]["meta"]["symbol"]==symbol
        file.write_bytes(r.content)
    raw = json.loads(file.read_bytes())["chart"]["result"][0]
    assert raw["meta"]["symbol"]==symbol
    dates = [datetime.fromtimestamp(t,timezone.utc).date().isoformat() for t in raw["timestamp"]]
    p = pd.Series(raw["indicators"]["quote"][0]["close"],index=dates)
    assert p.index.is_unique and p.index.is_monotonic_increasing
    return p


def slides(root,fetch):
    output = []
    for r in archive("curve-data.js")["examples"]:
        symbol = r["symbol"]
        raw = stock(root,symbol,fetch).loc[:r["day"]]
        assert raw.index[-1]==r["day"]
        p = raw.to_numpy()
        assert np.isfinite(p[-756:]).all()
        levels = np.array(r["level"])
        offset = np.arange(len(levels))+(1 if r["forward"] else -148)
        def compare(series,lags):
            idx = len(series)-1+offset[None,:]-lags[:,None]
            lines = np.stack([wave(series,idx,v,0) for v in range(2)],axis=1)
            return np.stack([corrs(lines,levels),corrs(np.diff(lines),np.diff(levels))],axis=-1)
        grid = compare(p,LAGS)
        limit = len(r["prior"])-1+int(offset[0])-63
        old = compare(np.array(r["prior"]),LAGS[LAGS<=limit])
        prior = p[-(262-int(offset[0])):]
        item = dict(symbol=symbol,date=r["day"],prior=pack(prior/prior[0]*100),grid=pack(grid),
                    best=int(LAGS[grid[:,:,1].max(axis=1).argmax()]),
                    originalBest=int(LAGS[old[:,:,1].max(axis=1).argmax()]),
                    oldLimit=limit,original132=pack(old[66]),original66=pack(old[0]))
        if r["forward"]:
            path,parts = stable(p,len(levels))
            item.update(parts=parts,paths=dict(phase=pack(path)),
                        fit=pack([corrs(path[1:],levels),corrs(np.diff(path[1:]),np.diff(levels))]))
        output.append(item)
    for r in output:
        others = sorted({x["symbol"] for x in output}-{r["symbol"]})
        scores = [np.mean([np.array(x["grid"])[:,:,1].max(axis=1) for x in output
                           if x["symbol"]==symbol],axis=0) for symbol in others]
        r["omit"] = int(LAGS[np.mean(scores,axis=0).argmax()])
    return output


def analog(p):
    # Earlier paths start at the corresponding month/day and run for h local sessions.
    idx = p.index
    reference = idx[-1]
    return [idx.searchsorted(reference-pd.DateOffset(years=n),side="right")-1 for n in range(1,21)]


def forecast(p,h):
    x = p.to_numpy()
    t = len(x)-1
    # For the longer interview replay, shorter lags cannot cover the whole path.
    train = t-np.arange(8,0,-1)[:,None]*63+np.arange(64)
    pred = wave(x,train[:,None,:]-LAGS[None,:,None],1,0)
    scores = corrs(pred,np.log(x[train])[:,None,:]).mean(axis=0)
    scores[LAGS<h] = -2
    lag = int(LAGS[scores.argmax()])
    assert train.max()==t and lag>=h
    j = t+np.arange(h+1)
    paths = dict(fixed=norm(wave(x,j,1)),lag=norm(wave(x,j,1,lag)))
    paths["phase"],parts = stable(x,h)
    years = {n:100*(x[i:i+h+1]/x[i]-1) for n,i in enumerate(analog(p),1) if i>=0 and i+h<=t}
    pieces = [np.mean([v for n,v in years.items() if n%step==0],axis=0) for step in (1,4,5,10)]
    paths["calendar"] = norm(np.mean(pieces,axis=0))
    paths["blend"] = norm(paths["calendar"]+paths["phase"])
    return dict(paths={k:pack(v) for k,v in paths.items()},parts=parts,lag=lag,scores=pack(scores),
                turns={k:extrema(v) for k,v in paths.items()},years=list(years))


def observe(p,grid):
    history = p.loc[:grid[0]]
    assert history.index[-1]==grid[0]
    r = forecast(history,len(grid)-1)
    real = p.reindex(grid).dropna()
    assert real.index.equals(grid[:len(real)])
    path = 100*np.log(real.to_numpy()/real.iloc[0])
    return dict(**r,dates=[day(d) for d in grid],actual=pack(path),truth=extrema(path,100*np.log1p(.03)))


def summary(rows,offset):
    actual = np.array([r["actual"][-1]>0 for r in rows])
    hits,timing = {},{}
    for k in METHODS:
        hits[k] = sum((r["paths"][k][-1]>0)==bool(y) for r,y in zip(rows,actual))
        counts = [sum(a is not None and b is not None and abs(a-b)<=5
                      for i,r in enumerate(rows)
                      for a,b in zip(r["turns"][k],rows[(i+j)%len(rows)]["truth"])) for j in range(len(rows))]
        timing[k] = [counts[0],round(float(np.mean(counts[1:])),6)]
    return dict(offset=offset,n=len(rows),up=int(actual.sum()),hits=hits,timing=timing)


def schedules(x,start,stop):
    counts = np.zeros((63,4),dtype=int)
    for t in range(start,stop-63):
        history = x[:t+1]
        fixed = wave(history,t+np.array([0,63]),1)
        phase = stable(history,63)[0][-1]>0
        up = x[t+63]>x[t]
        counts[(t-start)%63] += [1,up,up==(fixed[-1]>fixed[0]),up==phase]
    return counts.tolist()


def study(p,name,calendar,check):
    assert p.index[-1]==calendar[0]==pd.Timestamp("2026-12-11")
    start = p.index.searchsorted("2014-01-01")
    stop = p.index.searchsorted("2026-10-30",side="right")
    tests = []
    for offset in (0,1,5,21,42):
        rows = [observe(p,p.index[i:i+64]) for i in range(start+offset,stop-63,63)]
        tests.append(summary(rows,offset))
        if offset==0:
            main = rows
    complete = p.index.append(calendar[1:])
    views = []
    for date in ("2026-12-11","2026-10-30"):
        i = complete.get_loc(date)
        end = max(i+63,complete.searchsorted("2027-02-15"))
        views.append(observe(p,complete[i:end+1]))
    if check:
        for row in main+views:
            grid = pd.DatetimeIndex(row["dates"])
            changed = p.copy()
            changed.loc[changed.index>grid[0]] *= 7
            assert observe(changed,grid)["paths"]==row["paths"]
    return dict(name=name,history=main,views=views,tests=tests,offsets=schedules(p.to_numpy(),start,stop))


def events(root):
    selected = [x for x in archive("continuation-data.js")["cases"] if x["bounce"]]
    out = []
    for code,_,raw in sources(root):
        p = raw.loc[raw.volume>0,"close"]
        for c in selected:
            if not c["id"].startswith(code):
                continue
            known = p.loc[:c["date"]].to_numpy()
            fixed = wave(known,len(known)-1+np.array([0,63]),1)
            assert bool(fixed[1]>fixed[0])==c["flags"][0]
            out.append(dict(id=c["id"],date=c["date"],fixed=c["flags"][0],n=len(known),ret=c["ret"],
                            phase=bool(stable(known,63)[0][-1]>0) if len(known)>=756 else None))
    assert len(out)==404
    return out


def build(root,fetch,check):
    public = slides(root,fetch)
    data = archive("audit-data.js")["markets"]
    assets = []
    for code,name in [("KOSPI","코스피"),("005930","삼성전자"),("000660","SK하이닉스"),("SOX","미국 SOX")]:
        if code=="SOX":
            series = pd.Series(dict(sox_prices(root,fetch)))
            series.index = pd.DatetimeIndex(series.index)
        else:
            series = prices(root,code)
        calendar = pd.DatetimeIndex(data[0 if code=="SOX" else 3]["dates"])
        assets.append(study(series,name,calendar,check))
        print(name,assets[-1]["tests"][0],flush=True)
    return dict(slides=public,assets=assets,events=events(root))


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("--fetch",action="store_true")
    cli.add_argument("--check",action="store_true")
    args = cli.parse_args()
    js = "const phaseData="+json.dumps(build(args.root,args.fetch,args.check),ensure_ascii=False,
                                       separators=(",",":"),allow_nan=False)+";\n"
    target = ROOT/"phase-data.js"
    if args.check:
        assert target.read_text(encoding="utf8")==js
    else:
        target.write_text(js,encoding="utf8")
