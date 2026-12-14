"""Lower bound for unrounded linear composites of three historical Dow years."""
import argparse
import json
from itertools import combinations, product
from math import comb
from pathlib import Path

import numpy as np
import pandas as pd

from analog import ROOT, archive, compare_png, cutoff, prices, smooth

RULES = list(product(("vote","log"),("progress","ordinal","calendar"),("raw","center7","past7","center21")))


def inputs(p,years,n):
    base = {(kind,align):[] for kind,align,_ in RULES}
    for y in years:
        block = p.loc[str(y)]
        j = p.index.get_loc(block.index[0])
        close = np.r_[p.iloc[j-1],block.to_numpy()]
        assert block.index[-1].month==12 and len(block)>=220
        # Calendar t=0 is the previous Dec 31. Use strictly as-of closes.
        days = (block.index-pd.Timestamp(y-1,12,31)).days.to_numpy()
        dates = np.linspace(0,pd.Timestamp(y,12,31).dayofyear,n)
        for kind,series in (("vote",np.r_[0,np.sign(np.diff(close)).cumsum()]),
                            ("log",100*np.log(close/close[0]))):
            base[kind,"progress"].append(np.interp(np.linspace(0,1,n),np.linspace(0,1,len(close)),series))
            base[kind,"ordinal"].append(series[np.minimum(np.arange(n),len(close)-1)])
            base[kind,"calendar"].append(series[np.searchsorted(days,dates,side="right")])
    return {key:np.array(rows) for key,rows in base.items()}


def design(base,rule):
    kind,align,k = rule
    x = base[kind,align]
    if k=="past7":
        sums = np.pad(x.cumsum(axis=1),((0,0),(1,0)))
        stop = np.arange(1,x.shape[1]+1)
        start = np.maximum(stop-7,0)
        return (sums[:,stop]-sums[:,start])/(stop-start)
    return smooth(x,{"raw":1,"center7":7,"center21":21}[k])


def enumerate_triples(n):
    return np.array(list(combinations(range(n),3)),dtype=int).T.copy()


def best(x,y,ids):
    """Vectorized centered regression via the 3-by-3 Gram matrix for each triple."""
    a,b,c = ids
    x = x-x.mean(axis=1,keepdims=True)
    y = y-y.mean()
    g = x@x.T
    h = (x*y).sum(axis=1)
    diag = np.diag(g)
    aa,bb,cc = diag[a],diag[b],diag[c]
    ab,ac,bc = g[a,b],g[a,c],g[b,c]
    u,v,w = h[a],h[b],h[c]
    # Positive common multiplier, including the limiting case zero.
    total = aa+bb+cc+2*(ab+ac+bc)
    assert np.min(total)>0
    equal = np.maximum(u+v+w,0)**2/total
    # Project b and c off a, then project the remainder of c off b.
    vb,vc = v-ab*u/aa,w-ac*u/aa
    db,dc = bb-ab**2/aa,cc-ac**2/aa
    cross = bc-ab*ac/aa
    denom = dc-cross**2/db
    assert np.min(db/bb)>1e-8 and np.min(denom/cc)>1e-8
    free = u**2/aa+vb**2/db+(vc-vb*cross/db)**2/denom
    assert np.all(free+1e-6>=equal)
    return {key:(ids[:,z.argmax()],float(np.sqrt(max(0.,y@y-z.max())/len(y))))
            for key,z in (("equal",equal),("free",free))}


def regress(x,y,mode,limit):
    a = x[:,:limit].T
    b = y[:limit]
    if mode=="equal":
        z = a.mean(axis=1)
        z -= z.mean()
        weights = np.full(3,max(0.,z@b/(z@z))/3)
    else:
        weights = np.linalg.lstsq(a-a.mean(axis=0),b-b.mean(),rcond=None)[0]
    offset = (b-a@weights).mean()
    return weights,offset,weights@x+offset


def rms(v):
    return float(np.sqrt(np.mean(v**2)))


def solve(base,years,y,ids,limit):
    best_by_mode = {}
    table = []
    for rule in RULES:
        x = design(base,rule)
        scores = best(x[:,:limit],y[:limit],ids)
        table.append([list(rule),*[round(scores[m][1],8) for m in ("equal","free")]])
        for key,(ij,err) in scores.items():
            if key in best_by_mode and best_by_mode[key]["rmse"]<=err:
                continue
            w,b,path = regress(x[ij],y,key,limit)
            e = path-y
            assert abs(rms(e[:limit])-err)<1e-6
            best_by_mode[key] = dict(rule=list(rule),years=years[ij].tolist(),
                weights=w.tolist(),offset=float(b),rmse=err,peak=float(np.max(np.abs(e))),
                tail=rms(e[limit:]) if limit<len(y) else None,path=path.round(8).tolist(),
                source=x[ij].round(10).tolist())
    return dict(**best_by_mode,table=table)


def build(root,save):
    p = prices(root,False)
    out = []
    for row in archive("trace-data.js"):
        y = row["year"]
        target = np.array(row["values"],dtype=float)
        limit = len(target)//2+1
        years = np.arange(1916,y-1)
        ids = enumerate_triples(len(years))
        assert ids.shape[1]==comb(len(years),3)
        base = inputs(p.loc[:cutoff(y)],years,len(target))
        prefix = solve(base,years,target,ids,limit)
        whole = solve(base,years,target,ids,len(target))
        png = compare_png(root,row,np.array(whole["free"]["path"]),save,"triple")
        out.append(dict(year=y,limit=limit,combos=ids.shape[1],whole=whole,prefix=prefix,png=png))
        print(y,ids.shape[1],png)
        for run in (prefix,whole):
            for key in ("equal","free"):
                s = run[key]
                print(key,s["rule"],s["years"],round(s["rmse"],5),s["tail"],round(s["peak"],3))
    return out


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("--rea",action="store_true")
    cli.add_argument("--check",action="store_true")
    args = cli.parse_args()
    result = build(args.root,args.rea)
    text = "const tripleData="+json.dumps(result,allow_nan=False,separators=(",",":"))+";\n"
    dest = ROOT/"triples-data.js"
    if args.check:
        assert dest.read_text(encoding="utf8")==text
    else:
        dest.write_text(text,encoding="utf8")
