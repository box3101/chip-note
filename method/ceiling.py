"""Separate loss from year choice, input type and spectral truncation."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.optimize import nnls
from analog import ROOT, archive, lag, correlation
from drift import design, minimax
from lags import history, proof_masks
from oak24 import serialize
from oak_test import extract, read_chart
from ranked import day, dates, reference, YEARS
from ripple import library, filter_moves
from trace import measure


def paths(d,p,year):
    use=d<=day(f"{year-1}-12-11")
    ranks,x=library(d[use],p[use],year,dates(year))
    moves=np.diff(x,axis=1)
    collection={"top":np.argsort(-ranks,kind="stable")[:5]}
    for label,a in [("sign",np.sign(moves)),("log",moves/1e6)]:
        for suffix,z in [("36",filter_moves(a,36)),("Raw",a)]:
            lines=np.pad(z.cumsum(axis=1),((0,0),(1,0)))
            collection[label+suffix]=lines[:,int(year==2024):]
    return collection


def free_basis(n,missing):
    # Linear drift and intercept cancel from centered changes. Keep the full period.
    return design(np.arange(missing,n+1)/n,36)[:,2:].T


def unit(x):
    x=x-x.mean(axis=-1,keepdims=True)
    norm=np.linalg.norm(x,axis=-1,keepdims=True)
    assert np.all(norm>1e-11)
    return x/norm


def project(lines,y,positive):
    a=unit(lag(lines)).T
    b=unit(lag(y))
    w=nnls(a,b,maxiter=5000)[0] if positive else np.linalg.lstsq(a,b,rcond=None)[0]
    z=a@w
    r=b-z
    size=float(np.linalg.norm(z))
    assert abs(z@r)<1e-8
    assert ((w.min()>=0 and (a.T@r).max()<1e-8) if positive else
            np.max(abs(a.T@r))<1e-8)
    # A null projection does not identify the best nonzero cone direction.
    return dict(bound=size if size>1e-10 else None,coef=w.tolist())


def pitch(a,threshold):
    x,y,mask=extract(a,threshold)
    y[~mask.any(0)]=np.nan
    flat=np.ptp(np.lib.stride_tricks.sliding_window_view(y,5),axis=1)<=1
    edges=np.diff(np.r_[False,flat,False].astype(int))
    regions=[(i+2,np.median(y[i+2:j+2])) for i,j in
             zip(*[np.flatnonzero(edges==s) for s in (1,-1)],strict=True) if j-i>=2]
    train,later=[np.array([v for i,v in regions if (i<len(x)//2)==first]) for first in [True,False]]
    pitches=np.arange(400,3201)/200
    phases=np.exp(2j*np.pi*train/pitches[:,None]).mean(axis=1)
    best=abs(phases).argmax()
    step=pitches[best]
    offset=np.angle(phases[best])*step/(2*np.pi)
    error=abs(later-offset-step*np.rint((later-offset)/step))
    return dict(step=float(step),offset=float(offset),train=train.tolist(),later=later.tolist(),
                within=int((error<=1).sum()),maxError=float(error.max()))


def evaluate(root,year,bank):
    top=bank["top"]
    y,render=reference(root,year,"ceil")
    n=len(dates(year))-1
    free=project(free_basis(n,int(year==2024)),y,False)
    row=dict(year=year,n=n,top=top.tolist(),cases={},free=free)
    print(year,"free",round(free["bound"],6))
    for tag,lines in bank.items():
        if tag=="top":
            continue
        selected=lines[top].mean(0)
        cone=project(lines,y,True)
        span=project(lines,y,False)
        fixed=float(correlation(lag(selected),lag(y)))
        assert fixed<=cone["bound"]+1e-9<=span["bound"]+2e-9
        if tag.endswith("36"):
            assert span["bound"]<=free["bound"]+1e-9
        # Coefficients act on unit columns. Convert back to original path weights.
        v=lag(lines)
        w=np.array(cone["coef"])/np.linalg.norm(v-v.mean(axis=1,keepdims=True),axis=1)
        fit=(w/w.sum())@lines
        assert abs(correlation(lag(fit),lag(y))-cone["bound"])<1e-8
        row["cases"][tag]=dict(fixed=fixed,cone=cone,span=span,png=render(selected,tag),
                               fittedPng=render(fit,tag+"Fit"))
        print(tag,round(fixed,5),round(cone["bound"],5),round(span["bound"],5))
    if year==2024:
        a=read_chart(root)[0]
        row["spacing"]={str(th):pitch(a,th) for th in [50,100,150]}
        for th,o in row["spacing"].items():
            print("pitch",th,o["step"],o["within"],len(o["later"]),round(o["maxError"],3))
    else:
        x=design(np.arange(n+1)/n,36)
        row["rounding"]={}
        for th in [100,50]:
            target=y if th==100 else np.array(measure(root,year,th,False)["values"],float)
            row["rounding"][str(th)]=dict(values=target.astype(int).tolist(),
                                          height=minimax(x,target,False),change=minimax(x,target,True))
            print(th,*[round(row["rounding"][str(th)][key]["error"],5) for key in ("height","change")])
    return row


def evidence(root,rows):
    screens=[]
    for row in rows:
        cases={}
        for tag,c in row["cases"].items():
            cases[tag]=c
            cases[tag+"Fit"]=dict(png=c["fittedPng"])
        screens.append(dict(year=row["year"],cases=cases))
    return proof_masks(root,screens,"ceil","ceilref")


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("--rea",action="store_true")
    cli.add_argument("--check",action="store_true")
    cli.add_argument("--prices-only",action="store_true")
    args=cli.parse_args()
    banks={year:paths(*history(),year) for year in YEARS}
    if args.prices_only:
        if args.rea or args.check:
            cli.error("Use --prices-only separately")
        for year,bank in banks.items():
            top=bank["top"]
            obj={tag:lines[top].mean(0).tolist() for tag,lines in bank.items() if tag!="top"}
            obj.update(dates=dates(year)[int(year==2024):],years=(year-top-2).tolist())
            (args.root/f"ceiling-{year}.json").write_text(serialize(obj),encoding="utf8")
        raise SystemExit
    result=[evaluate(args.root,y,banks[y]) for y in YEARS]
    files={"ceiling-proof.json":serialize(result)}
    if args.rea:
        files["ceiling-rea.json"]=json.dumps(evidence(args.root,result),indent=2)+"\n"
    for name,body in files.items():
        file=ROOT/"method"/name
        if args.check:
            assert file.read_text(encoding="utf8")==body
        else:
            file.write_text(body,encoding="utf8")
