"""Can a trend plus annual harmonics generate the observed integer grid?"""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import linprog
from analog import ROOT, archive, correlation, lag
from natural import build, phase
from trace import SOURCES, measure, columns, raster, artifact
from lags import proof_masks


def generate(price,year):
    end=pd.Timestamp(year-1,12,11)
    start=end-pd.DateOffset(years=55)
    p=price.loc[start:end]
    if len(p)<2 or (p.index[0]-start).days>7 or (end-p.index[-1]).days>7:
        raise ValueError("Incomplete 55-year span")
    cycle=build(p,end,year,1,False,"ema182","linear")
    slope=float(np.log(p.iloc[-1]/p.iloc[0])/55)
    return cycle,slope,str(p.index[0].date()),str(p.index[-1].date())


def design(t,k):
    angle=2*np.pi*t[:,None]*np.arange(1,k+1)
    return np.column_stack([np.ones(len(t)),t,np.sin(angle),np.cos(angle)])


def minimax(a,y,increments):
    # min eps subject to |Xb - observation| <= eps, all coefficients unrestricted.
    x=np.diff(a,axis=0)[:,1:] if increments else a
    b=np.diff(y) if increments else y
    c=np.r_[np.zeros(x.shape[1]),1.]
    lp=linprog(c,A_ub=np.c_[np.vstack([x,-x]),-np.ones(2*len(b))],
               b_ub=np.r_[b,-b],bounds=(None,None),method="highs",
               options={"dual_feasibility_tolerance":1e-9,"primal_feasibility_tolerance":1e-9})
    if not lp.success:
        raise RuntimeError(lp.message)
    weights=np.subtract(*np.split(lp.ineqlin.marginals,2))
    fit=x@lp.x[:-1]
    error=float(np.max(np.abs(fit-b)))
    assert abs(weights@b-error)<1e-6 and np.linalg.norm(weights,1)<=1+1e-7
    assert np.max(np.abs(x.T@weights))<1e-7
    return dict(error=error,coef=lp.x[:-1].tolist(),
                witness=[[int(i),float(weights[i])] for i in np.flatnonzero(weights)])


def reversals(y,tolerance):
    # An opposite move must exceed the entire uncertainty band to force a reversal.
    low=high=y[0]
    direction=changes=0
    for value in y[1:]:
        if direction<=0 and value-low>2*tolerance:
            changes+=int(direction<0)
            direction=1
            high=value
        elif direction>=0 and high-value>2*tolerance:
            changes+=int(direction>0)
            direction=-1
            low=value
        low=min(low,value)
        high=max(high,value)
    return changes


def clocks(dates):
    return dict(slot=np.linspace(0,1,len(dates)),
                calendar=np.asarray((dates-dates[0]).days)/365.)


def bounds(y,dates):
    out={}
    for name,t in clocks(dates).items():
        for k in (4,12,24):
            x=design(t,k)
            for delta in (False,True):
                out[f"{name}-{k}-"+("step" if delta else "height")]=minimax(x,y,delta)
    end=y[dates.year==dates.year[0]]
    return dict(tests=out,turns=[reversals(end,e) for e in (0,1)])


def record(path,y):
    change=lag(path)
    # Five weekdays always span seven calendar days on the 2023 axis.
    five=None if np.ptp(change)<1e-12 else float(correlation(change,lag(y)))
    return dict(path=path.round(9).tolist(),level=float(correlation(path,y)),
                five=five)


def run(root):
    rows=[]
    for axis in archive("axis-data.js"):
        year=axis["year"]
        dates=pd.DatetimeIndex(axis["dates"])
        d,p=np.array(json.loads((root/f"autoc-{year}.json").read_text())["past"]).T
        series=pd.Series(np.exp(p),index=pd.to_datetime(d,unit="D"))
        cycle,slope,start,end=generate(series,year)
        v=np.interp(365*phase(dates),np.arange(366),np.r_[cycle,cycle[0]])
        t=clocks(dates)["calendar"]
        ref=next(a for a in archive("trace-data.js") if a["year"]==year)
        y=np.array(ref["values"],float)
        alt=np.array(measure(root,year,50,False)["values"],float)
        a=bounds(y,dates)
        b=bounds(alt,dates)
        choices={"base":v,"trend":v+t*slope,"line":t*slope}
        fit=np.column_stack([np.ones(len(t)),t,v])
        coeff=np.linalg.lstsq(fit,y,rcond=None)[0]
        choices["fitted"]=fit@coeff
        matrix=design(t,12)
        choices["height"]=np.floor(matrix@a["tests"]["calendar-12-height"]["coef"]+.5)
        step=np.diff(matrix,axis=0)[:,1:]@a["tests"]["calendar-12-step"]["coef"]
        choices["step"]=y[0]+np.r_[0,np.cumsum(np.floor(step+.5))]
        x,mid,mask=columns(root,year,100)
        artifact(root,f"{year}-driftref",mask)
        _,_,_,_,top,bottom,radius,_=SOURCES[year]
        nodes=np.linspace(ref["start"],ref["end"],len(y))
        # Additional check after the primary run: directly on observed column medians.
        within=(x<=nodes[np.where(dates.year==year)[0][-1]]) & np.isfinite(mid)
        raw=[reversals(-mid[within],e) for e in (1,2,3,4)]
        cases={}
        for name,path in choices.items():
            c=record(path,y)
            if name in ("trend","base","line"):
                # Display only. No target enters the unscaled oscillator or its slope.
                path=y.min()+np.ptp(y)*(path-path.min())/np.ptp(path)
            levels=ref["zero"]-ref["pitch"]*path
            other=raster(x,nodes,levels,top,bottom,radius)
            artifact(root,f"{year}-drift{name}",other)
            c.update(png=dict(changed=int((mask^other).sum())))
            cases[name]=c
        print(year,start,end,slope,"ols",coeff,"turns",a["turns"],b["turns"],raw)
        for key,m in a["tests"].items():
            print(key,round(m["error"],5),round(b["tests"][key]["error"],5))
        for k,c in cases.items():
            print(k,round(c["level"],5),None if c["five"] is None else round(c["five"],5))
        rows.append(dict(year=year,start=start,end=end,slope=slope,coef=coeff.tolist(),
                         cases=cases,main=a,alternate=b,raw=raw,alt=alt.astype(int).tolist()))
    return rows


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("--rea",action="store_true")
    cli.add_argument("--check",action="store_true")
    args=cli.parse_args()
    result=run(args.root)
    files={}
    if args.rea:
        proof=proof_masks(args.root,result,"drift","driftref")
        files[ROOT/"method"/"drift-rea.json"]=json.dumps(proof,indent=2)+"\n"
    certificates=[]
    for row in result:
        obj=dict(year=row["year"],alt=row.pop("alt"))
        for key in ("main","alternate"):
            tests=row[key]["tests"]
            obj[key]=tests
            row[key]["tests"]={name:m["error"] for name,m in tests.items()}
        certificates.append(obj)
    files[ROOT/"method"/"drift-proof.json"]=json.dumps(certificates,separators=(",",":"),allow_nan=False)+"\n"
    files[ROOT/"drift-data.js"]="const driftData="+json.dumps(result,separators=(",",":"),allow_nan=False)+";\n"
    for dest,body in files.items():
        if args.check:
            assert dest.read_text(encoding="utf8")==body
        else:
            dest.write_text(body,encoding="utf8")
