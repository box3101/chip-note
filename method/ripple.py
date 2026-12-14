"""Hold the historical paths fixed while varying the smoothing of their increments."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np
from analog import ROOT, archive, correlation, comparison, lag, turns
from autoc import scores
from axis import span
from lags import history, historical_grid, proof_masks
from trace import SOURCES, columns, measure, artifact, raster


def calendar(year):
    return span(year,{2023:"weekdays",2026:"sessions"}[year])


def library(days,prices,year,dates=None):
    axis=dict(year=year,cut=f"{year-1}-12-11",dates=calendar(year) if dates is None else dates)
    cut=int(np.datetime64(axis["cut"]).astype(int))
    paths=historical_grid(days,prices,axis,limit=56)[:,20:]
    eligible=days<=cut
    shifts=np.floor(np.arange(2,57)*365.25+.5).astype(int)
    rank=scores(days[eligible],np.exp(prices[eligible]/1e6),252,shifts)
    return rank,paths


def filter_moves(x,k):
    if k==0:
        return sum(np.roll(x,i,axis=-1) for i in range(-2,3))/5
    f=np.fft.rfft(x,axis=-1)
    f[...,k+1:]=0
    return np.fft.irfft(f,n=x.shape[-1],axis=-1)


def profile(x):
    z=x-x.mean(-1,keepdims=True)
    den=(z*z).sum(-1)
    assert np.all(den>0)
    return np.stack([(z[...,k:]*z[...,:-k]).sum(-1)/den for k in range(1,13)],axis=-1)


def simulate(moves,target,rounded):
    if rounded:
        # Only this diagnostic uses target scale, never the generated paths.
        scale=target.std()/moves.std(-1,keepdims=True)
        y=np.cumsum(moves*scale,axis=1)
        moves=np.diff(np.floor(y+.5),axis=1,prepend=0)
    profiles=profile(moves)
    typical=np.median(profiles[:500],axis=0)
    def distance(a):
        return np.sqrt(np.mean((a-typical)**2,axis=-1))
    other=distance(profiles[500:])
    actual=distance(profile(target))
    return dict(distance=float(actual),closer=int((other<actual).sum()),
                median=typical.round(7).tolist(),q95=float(np.quantile(other,.95)))


def generate(year,ids=None):
    rank,x=library(*history(),year)
    return compose(year,rank,x,ids)


def compose(year,rank,x,ids=None):
    top=np.argsort(-rank,kind="stable")[:5]
    choices=top[None,:] if ids is None else np.vstack([top,ids])
    moves=np.diff(x,axis=1)
    paths={}
    for name,data in [("sign",np.sign(moves)),("log",moves/1e6)]:
        raw=data[choices].mean(axis=1)
        for k,tag in [(12,"12"),(36,"36"),(0,"Box")]:
            filtered=filter_moves(raw,k)
            paths[name+tag]=np.pad(np.cumsum(filtered,axis=1),((0,0),(1,0)))
    return paths,(year-top-2).tolist(),rank[top].tolist()


def masks(root,ref,path,tag,prefix="ripl"):
    year=ref["year"]
    x,_,mask=columns(root,year,100)
    _,_,_,_,top,bottom,radius,_=SOURCES[year]
    v=np.array(ref["values"])
    nodes=np.linspace(ref["start"],ref["end"],len(v))
    scaled=v.min()+np.ptp(v)*(path-path.min())/np.ptp(path)
    other=raster(x,nodes,ref["zero"]-ref["pitch"]*scaled,top,bottom,radius)
    artifact(root,f"{year}-{prefix}{tag}",other)
    artifact(root,f"{year}-{prefix}ref",mask)
    return dict(changed=int((mask^other).sum()))


def run(root,year):
    rng=np.random.default_rng(3101+year)
    ids=np.array([rng.choice(55,5,replace=False) for _ in range(1000)])
    paths,years,ranks=generate(year,ids)
    ref=next(a for a in archive("trace-data.js") if a["year"]==year)
    y=np.array(ref["values"],float)
    alt=np.array(measure(root,year,50,False)["values"],float)
    print(year,years,np.round(ranks,3))
    cases={}
    for name,matrix in paths.items():
        # Remove machine noise before resolving ties on flat sections.
        line=matrix[0].round(12)
        # Five-slot changes cancel the arbitrary initial level.
        m=comparison(line,y)
        # Extra control: more peaks alone can raise the number of matched dates.
        random_matches=np.array([len(comparison(a,y)["pairs"]) for a in matrix[1:].round(12)])
        random=correlation(lag(matrix[1:]),lag(y))
        count=int(np.sum(random>=m["five"]-1e-10))
        control=np.diff(matrix[1:],axis=-1)
        trial=simulate(control,np.diff(y),True)
        raw=simulate(control,np.diff(y),False)
        alternate=simulate(control,np.diff(alt),True)
        cases[name]=dict(path=line.round(12).tolist(),five=m["five"],level=m["level"],
                         random=count,hits=len(m["pairs"]),total=len(m["reference"]),
                         generated=len(m["generated"]),randomHits=int((random_matches>=len(m["pairs"])).sum()),
                         pairs=m["pairs"],typical=trial,raw=raw["closer"],alt=alternate["closer"],
                         sensitivity=float(correlation(lag(line),lag(alt))),
                         png=masks(root,ref,line,name))
        print(name,round(m["five"],4),len(m["pairs"]),len(m["reference"]),count,
              round(trial["distance"],3),round(trial["q95"],3),trial["closer"],raw["closer"],alternate["closer"])
    return dict(year=year,years=years,ranks=ranks,turns=turns(y),
                profile=profile(np.diff(y)).round(7).tolist(),cases=cases)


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
        for year in [2023,2026]:
            paths,_,_=generate(year)
            with (args.root/f"ripple-{year}.csv").open("w",newline="") as fp:
                writer=csv.writer(fp)
                writer.writerow(["date",*paths])
                writer.writerows(zip(calendar(year),*(a[0] for a in paths.values()),strict=True))
        raise SystemExit
    rows=[run(args.root,year) for year in (2026,2023)]
    files={ROOT/"ripple-data.js":"const rippleData="+json.dumps(rows,separators=(",",":"),allow_nan=False)+";\n"}
    if args.rea:
        files[ROOT/"method"/"ripple-rea.json"]=json.dumps(proof_masks(args.root,rows,"ripl","riplref"),indent=2)+"\n"
    for path,body in files.items():
        if args.check:
            assert path.read_text(encoding="utf8")==body
        else:
            path.write_text(body,encoding="utf8")
