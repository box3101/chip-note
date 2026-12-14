"""Minimax fit and a separately checkable lower bound for nonnegative yearly composites."""
import sys
from pathlib import Path
import argparse
import json

import numpy as np
from triples import ROOT, RULES, archive, inputs, design, cutoff, prices, compare_png


def minimax(x,y):
    from scipy.optimize import linprog
    n = len(y)
    v = np.column_stack((x.T,np.ones(n)))
    a = np.column_stack((np.vstack((v,-v)),-np.ones(2*n)))
    fit = linprog(np.r_[np.zeros(v.shape[1]),1.],A_ub=a,b_ub=np.r_[y,-y],
                  bounds=[(0,None)]*len(x)+[(None,None),(0,None)],method="highs")
    assert fit.success,fit.message
    w = np.maximum(fit.x[:-2],0)
    offset = float(fit.x[-2])
    line = w@x+offset
    upper = float(np.max(np.abs(line-y)))
    return w,offset,line,upper


def solve(x,y):
    from scipy.optimize import linprog
    n = len(y)
    w,offset,line,upper = minimax(x,y)
    # Maximize q.y with zero sum, L1 norm <= 1, and strictly negative q.X
    # so that conversion to integers does not rely on a solver tolerance.
    dual = linprog(np.r_[-y,y],A_ub=np.vstack((np.hstack((x,-x)),np.ones(2*n))),
                   b_ub=np.r_[-np.full(len(x),1e-5),1.],
                   A_eq=np.r_[np.ones(n),-np.ones(n)][None,:],b_eq=[0.],
                   method="highs")
    assert dual.success,dual.message
    q = np.rint((dual.x[:n]-dual.x[n:])*10**11).astype(np.int64)
    q[-1] -= q.sum()
    # Exact integer dot products. Leave 1e-8 per source entry for implementation differences.
    assert q.sum()==0 and np.abs(q).sum()>0
    scaled = np.rint(x*10**9).astype(np.int64)
    margin = max(sum(int(a)*int(b) for a,b in zip(row,q)) for row in scaled)
    assert margin < -10*int(np.abs(q).sum())
    lower = float(q@y/np.abs(q).sum())
    assert 0<=upper-lower<.002,(lower,upper)
    return dict(upper=upper,lower=lower,weights=w.tolist(),offset=offset,
                path=line.round(8).tolist(),q=q.tolist())


def prefix(base,target):
    stop = len(target)//2+1
    best = None
    for rule in RULES:
        x = design(base,rule)
        w,b,_,error = minimax(x[:,:stop],target[:stop])
        if best is None or error<best["upper"]:
            path = w@x+b
            best = dict(rule=list(rule),weights=w.tolist(),offset=b,upper=error,
                        path=path.round(8).tolist(),used=int((w>1e-8).sum()),
                        tail=float(np.max(np.abs(path[stop:]-target[stop:]))))
    return best


def build(root,save):
    p = prices(root,False)
    results = []
    for row in archive("trace-data.js"):
        y = row["year"]
        years = np.arange(1916,y-1)
        target = np.array(row["values"],dtype=float)
        base = inputs(p.loc[:cutoff(y)],years,len(target))
        table = []
        winner = None
        for rule in RULES:
            a = solve(design(base,rule),target)
            table.append(dict(rule=list(rule),lower=a["lower"],upper=a["upper"],q=a.pop("q")))
            if winner is None or winner["upper"]>a["upper"]:
                winner = dict(rule=list(rule),**a)
        png = compare_png(root,row,np.asarray(winner["path"]),save,"mix")
        lower = min(t["lower"] for t in table)
        used = sum(x>1e-8 for x in winner["weights"])
        print(y,winner["rule"],lower,winner["upper"],used,png)
        part = prefix(base,target)
        print("prefix",part["rule"],part["upper"],part["tail"],part["used"])
        results.append(dict(year=y,used=used,lower=lower,fit=winner,prefix=part,png=png,table=table))
    return results


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("--rea",action="store_true")
    cli.add_argument("--check",action="store_true")
    args = cli.parse_args()
    sys.path.insert(0,str((args.root/"linear").resolve()))
    result = build(args.root,args.rea)
    checks = {r["year"]:r.pop("table") for r in result}
    for file,text in [(ROOT/"method"/"mixture-checks.json",json.dumps(checks,allow_nan=False,separators=(",",":"))+"\n"),
                      (ROOT/"mixture-data.js","const mixData="+json.dumps(result,allow_nan=False,separators=(",",":"))+";\n")]:
        if args.check:
            assert file.read_text(encoding="utf8")==text
        else:
            file.write_text(text,encoding="utf8")
