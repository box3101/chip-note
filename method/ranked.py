"""Hold the projection fixed while replacing just the ranking of the 55 analogs."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.stats import spearmanr
from analog import ROOT, archive, comparison, correlation, lag, turns
from autoc import scores
from lags import history, proof_masks
from oak24 import dates_for, serialize
from oak_test import read_chart, positions, TOP, BOTTOM
from ripple import library, calendar, filter_moves, masks
from trace import artifact, raster

YEARS=(2023,2024,2026)
RULES=("trailRpo","yearRpo","trailPrice","yearPrice")


def day(s):
    return int(np.datetime64(s).astype(int))


def dates(year):
    return dates_for("sessions") if year==2024 else calendar(year)


def build(d,p,year):
    cut=d<=day(f"{year-1}-12-11")
    d,p=d[cut],p[cut]
    n=int(np.sum(d>=day(f"{year-1}-01-01")))
    base,x=library(d,p,year,dates(year))
    shifts=np.floor(np.arange(2,57)*365.25+.5).astype(int)
    value=np.exp(p/1e6)
    ranks=np.stack([base,scores(d,value,n,shifts),scores(d,value,252,shifts,"close"),
                    scores(d,value,n,shifts,"close")])
    assert np.isfinite(ranks).all()
    moves=np.sign(np.diff(x,axis=1))
    sets=[]
    for order in np.argsort(-ranks,axis=1,kind="stable"):
        sets.extend([order[:5],order[-5:]])
    rng=np.random.default_rng(3101+year)
    ids=np.array([rng.choice(55,5,replace=False) for _ in range(1000)])
    def project(a):
        path=np.cumsum(filter_moves(a,36),axis=1)
        # First NYSE point falls outside the visible 2024 trace.
        if year!=2024:
            path=np.pad(path,((0,0),(1,0)))
        return path.round(12)
    pool=np.vstack([moves[sets].mean(1),moves.mean(0)])
    return ranks,project(pool),project(moves),project(moves[ids].mean(1))


def reference(root,year,prefix="rank"):
    if year!=2024:
        ref=next(row for row in archive("trace-data.js") if row["year"]==year)
        return np.array(ref["values"],float),lambda z,tag:masks(root,ref,z,tag,prefix)
    _,marks,xx,mid,mask,_=read_chart(root)
    pos=positions(dates(year),marks)
    where=pos[(pos>=xx[0])&(pos<=xx[-1])]
    assert np.array_equal(where,pos[1:])
    y=-np.interp(where,xx,mid)
    selected=(xx>=where[0])&(xx<=where[-1])
    ref=mask[:,selected]
    artifact(root,"2024-"+prefix+"ref",ref)
    def render(z,tag):
        v=y.min()+np.ptp(y)*(z-z.min())/np.ptp(z)
        image=raster(xx[selected],where,-v,TOP,BOTTOM,2.4)
        artifact(root,"2024-"+prefix+tag,image)
        return dict(changed=int((ref^image).sum()))
    return y,render


def evaluate(root,year):
    d,p=history()
    ranks,paths,raw,random=build(d,p,year)
    y,render=reference(root,year)
    hits=np.array([len(comparison(row,y)["pairs"]) for row in random])
    null=correlation(lag(random),lag(y))
    fit=correlation(lag(raw),lag(y))
    cases={}
    def add(tag,z):
        c=comparison(z,y)
        count=len(c["pairs"])
        cases[tag]=dict(path=z.tolist(),level=c["level"],five=c["five"],hits=count,
                        total=len(c["reference"]),generated=len(c["generated"]),pairs=c["pairs"],
                        random=int((null>=c["five"]-1e-10).sum()),randomHits=int((hits>=count).sum()),
                        png=render(z,tag))
        return cases[tag]
    all_years=add("all",paths[-1])
    print(year,"all",round(all_years["five"],3),all_years["hits"])
    rules={}
    for i,(name,rank) in enumerate(zip(RULES,ranks,strict=True)):
        order=np.argsort(-rank,kind="stable")
        a=add(name+"Top",paths[2*i])
        b=add(name+"Bottom",paths[2*i+1])
        passed=(a["random"]<=50 and a["randomHits"]<=50 and
                all(a[k]>max(b[k],all_years[k]) for k in ("hits","five")))
        rho=float(spearmanr(rank,fit).statistic)
        rules[name]=dict(scores=rank.round(9).tolist(),order=order.tolist(),rho=rho,passed=bool(passed))
        print(name,(year-2-order[:5]).tolist(),round(a["five"],4),a["hits"],a["generated"],
              a["random"],a["randomHits"],round(b["five"],4),b["hits"],round(rho,4),passed)
    used=d[d<=day(f"{year-1}-12-11")]
    start=used[used>=day(f"{year-1}-01-01")]
    return dict(year=year,rules=rules,cases=cases,turns=turns(y),fit=fit.round(9).tolist(),
                starts=[str(np.datetime64(int(v),"D")) for v in [used[-252],start[0]]],
                n=len(start),end=str(np.datetime64(int(used[-1]),"D")))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("--check",action="store_true")
    cli.add_argument("--rea",action="store_true")
    cli.add_argument("--prices-only",action="store_true")
    args=cli.parse_args()
    if args.prices_only:
        if args.rea or args.check:
            cli.error("Use --prices-only separately")
        for y in YEARS:
            ranks,paths,_,_=build(*history(),y)
            obj=dict(dates=dates(y)[int(y==2024):],rules=RULES,scores=ranks.tolist(),
                     paths=paths.tolist())
            (args.root/f"ranked-{y}.json").write_text(serialize(obj),encoding="utf8")
        raise SystemExit
    rows=[evaluate(args.root,y) for y in YEARS]
    files={ROOT/"ranked-data.js":"const rankedData="+serialize(rows).strip()+";\n"}
    if args.rea:
        proof=proof_masks(args.root,rows,"rank","rankref")
        files[ROOT/"method"/"ranked-rea.json"]=json.dumps(proof,indent=2)+"\n"
    for path,body in files.items():
        if args.check:
            assert path.read_text(encoding="utf8")==body
        else:
            path.write_text(body,encoding="utf8")
