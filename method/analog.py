"""Test a price-only analogue of the annual Natural Cycle. No timing shifts."""
import argparse
import json
from hashlib import sha256
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from annual import series
from projection import ROOT, archive, observations
from trace import SOURCES, artifact, columns, raster

URL = "https://raw.githubusercontent.com/vincentarelbundock/Rdatasets/344c7f17be87da7edb1836c2d13123c65807dca6/csv/stevedata/DJIA.csv"
HASH = "3b9c0eea57ebb6a4443498798e5ec0b2fb49d2f406edd665ed973779ac15c526"
T = np.linspace(0,1,253)
RULES = list(product((26,52),("level","shape","change"),(3,5,10),("log","vote"),(1,7)))


def prices(root,fetch):
    file = root/"djia-long.csv"
    if fetch and not file.exists():
        r = requests.get(URL,timeout=45)
        r.raise_for_status()
        assert sha256(r.content).hexdigest()==HASH
        file.write_bytes(r.content)
    assert sha256(file.read_bytes()).hexdigest()==HASH
    old = pd.read_csv(file,index_col="date",parse_dates=["date"]).value
    recent = series(root,"DJI")
    a,b = old.align(recent,join="inner")
    assert len(a)==9783 and (a-b).abs().max()<.05
    p = pd.concat([old.loc["1914-12":"1984"],recent])
    assert p.index.is_monotonic_increasing and p.index.is_unique and (p>0).all()
    return p


def correlation(a,b):
    a = a-a.mean(axis=-1,keepdims=True)
    b = b-b.mean()
    return (a*b).sum(axis=-1)/np.sqrt((a*a).sum(axis=-1)*(b*b).sum())


def detrend(a):
    t = np.arange(a.shape[-1])-(a.shape[-1]-1)/2
    return a-a.mean(axis=-1,keepdims=True)-(a*t).sum(axis=-1,keepdims=True)*t/(t@t)


def lag(v,k=5):
    return v[...,k:]-v[...,:-k]


def cutoff(year):
    return f"{year-1}-12-11"


def library(p,year):
    """The library has no access to the chart, the target year, or its later closes."""
    assert p.index[-1]<=pd.Timestamp(cutoff(year))
    years = np.arange(1916,year-1)  # year of the completed follow-on path
    def fingerprint(y):
        dates = pd.date_range(end=cutoff(y),periods=53,freq="7D")
        return np.log(observations(p,dates))
    source = np.stack([fingerprint(y) for y in years])
    target = fingerprint(year)
    ranks = {}
    for w in (26,52):
        f,g = source[:,-w-1:],target[-w-1:]
        for key,fn in (("level",lambda x:x),("shape",detrend),("change",np.diff)):
            ranks[w,key] = np.argsort(-correlation(fn(f),fn(g)),kind="stable")
    logs,votes = [],[]
    for y in years:
        dates = p.loc[str(y)].index
        assert len(dates)>=220 and dates[-1].month==12
        i = p.index.get_loc(dates[0])
        v = p.iloc[i-1:i+len(dates)].to_numpy()
        xp = np.linspace(0,1,len(v))
        logs.append(np.interp(T,xp,100*np.log(v/v[0])))
        votes.append(np.interp(T,xp,np.r_[0,np.cumsum(np.sign(np.diff(v)))]))
    return years,ranks,dict(log=np.array(logs),vote=np.array(votes))


def smooth(path,k):
    if k==1:
        return path
    x = np.arange(path.shape[-1])
    out = np.stack([path[...,max(0,i-k//2):i+k//2+1].mean(axis=-1) for i in x],axis=-1)
    return out-out[...,:1]


def combine(lib,rule,indices=None):
    years,ranks,paths = lib
    w,key,n,mode,k = rule
    if indices is None:
        indices = ranks[w,key][:n]
    return smooth(paths[mode][indices].mean(axis=-2),k),years[indices]


def target(row):
    return np.interp(T,np.linspace(0,1,len(row["values"])),row["values"])


def turns(v):
    points = []
    for j in range(10,len(v)-10):
        part = v[j-10:j+11]
        if part.argmax()==10:
            points.append((j,1))
        elif part.argmin()==10:
            points.append((j,-1))
    return points


def comparison(a,b):
    u,v = turns(a),turns(b)
    edges = sorted((abs(i-j),i,j) for i,k in u for j,l in v if k==l and abs(i-j)<=5)
    pairs = []
    for _,i,j in edges:
        if all(i!=s and j!=t for s,t in pairs):
            pairs.append([i,j])
    def signs(x):
        return np.sign(np.diff(x[::21])).astype(int)
    return dict(level=float(correlation(a,b)),shape=float(correlation(detrend(a),detrend(b))),
                one=float(correlation(lag(a,1),lag(b,1))),five=float(correlation(lag(a),lag(b))),
                equal=int((signs(a)==signs(b)).sum()),generated=u,reference=v,pairs=sorted(pairs))


def choose(lib,b):
    scores = []
    for rule in RULES:
        a,_ = combine(lib,rule)
        scores.append(float(correlation(lag(a),lag(b))))
    rule = RULES[np.argmax(scores)]
    a,_ = combine(lib,rule)
    scale = float(lag(a)@lag(b)/(lag(a)@lag(a)))
    assert scale>0
    return rule,scale,scores


def compare_png(root,row,path,save,tag="price"):
    y = row["year"]
    _,_,_,_,top,bottom,radius,_ = SOURCES[y]
    x,_,mask = columns(root,y,100)
    nodes = np.linspace(row["start"],row["end"],len(path))
    candidate = raster(x,nodes,row["zero"]-row["pitch"]*path,top,bottom,radius)
    if save:
        artifact(root,f"{y}-ref",mask)
        artifact(root,f"{y}-{tag}",candidate)
    return dict(changed=int((mask^candidate).sum()),union=int((mask|candidate).sum()),
                overlap=int((mask&candidate).sum()))


def evaluate(root,row,lib,rule,scale,save):
    y = row["year"]
    years = lib[0]
    b = target(row)
    def report(indices):
        a,dates = combine(lib,rule,indices)
        path = np.round(a*scale,9)
        return dict(path=path.tolist(),years=dates.tolist(),**comparison(path,b))
    main = report(None)
    every = report(np.arange(len(years)))
    decade = report(np.flatnonzero(years%10==y%10))
    rng = np.random.default_rng(y)
    samples = np.array([rng.choice(len(years),rule[2],replace=False) for _ in range(1000)])
    random,_ = combine(lib,rule,samples)
    scores = correlation(lag(random),lag(b))
    q95 = float(np.percentile(scores,95))
    eligible = (main["five"]>max(every["five"],q95) and
                2*len(main["pairs"])>=max(len(main["generated"]),len(main["reference"])))
    png = compare_png(root,row,np.array(main["path"]),save)
    return dict(year=y,cut=cutoff(y),main=main,every=every,decade=decade,eligible=eligible,
                png=png,q95=q95,randomAbove=int((scores>=main["five"]).sum()),
                randomScores=scores.round(9).tolist())


def build(root,p,save,check):
    rows = {r["year"]:r for r in archive("trace-data.js")}
    train = library(p.loc[:cutoff(2023)],2023)
    rule,scale,scores = choose(train,target(rows[2023]))
    cases = []
    for y in (2023,2026):
        lib = train if y==2023 else library(p.loc[:cutoff(y)],y)
        result = evaluate(root,rows[y],lib,rule,scale,save)
        if check:
            altered = p.copy()
            altered.loc[altered.index>pd.Timestamp(cutoff(y))] *= 7
            rerun = library(altered.loc[:cutoff(y)],y)
            assert result==evaluate(root,rows[y],rerun,rule,scale,False)
            for key in ("main","every","decade"):
                assert max(result[key]["years"])<=y-2
        cases.append(result)
        print(y,rule,scale,result["main"]["years"],result["png"],result["q95"],result["randomAbove"])
        for k in ("main","every","decade"):
            z = result[k]
            print(k,*[round(z[s],4) for s in ("level","shape","one","five","equal")],
                  len(z["pairs"]),len(z["generated"]),len(z["reference"]))
    return dict(rule=rule,scale=scale,search=list(zip(RULES,scores)),cases=cases)


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    for flag in ("check","rea","fetch"):
        cli.add_argument("--"+flag,action="store_true")
    args = cli.parse_args()
    data = build(args.root,prices(args.root,args.fetch),args.rea,args.check)
    body = "const analogData="+json.dumps(data,allow_nan=False,separators=(",",":"))+";\n"
    file = ROOT/"analog-data.js"
    if args.check:
        assert file.read_text(encoding="utf8")==body
    else:
        file.write_text(body,encoding="utf8")
