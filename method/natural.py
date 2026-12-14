"""Measure the 2009 Timing Solution Annual panels. No picture enters build()."""
import argparse
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import numpy as np
import pandas as pd
from PIL import Image
from analog import HASH, ROOT, archive, correlation, lag
from trace import artifact, columns, raster, SOURCES
from lags import proof_masks

DIGESTS = {
    1:"1978554c41f0fee9ade8b10b3c7fbab71667fa3ec91b5336085c26451bb004e9",
    3:"625ea5d4c6cad819561b8473c435725f7476f815e0301dcb1c38b13dcda23178",
    5:"30e549c4aa8234ccebd6bc7e98c4651e440472a113306fbf19cd3fe54f31c29a",
}
CUT = "2009-06-25"
MODES = ["level","log","bridge","logbridge"]+[f"{k}{n}" for k,n in product(
    ["ema","sma","center"],[20,36,50,73,100,126,182,252])]


def load(root):
    path=root/"djia-long.csv"
    assert sha256(path.read_bytes()).hexdigest()==HASH
    p=pd.read_csv(path, index_col="date", parse_dates=["date"]).value.dropna()
    assert p.index.is_monotonic_increasing and p.index.is_unique and (p>0).all()
    assert round(p.loc[CUT],2)==8472.40
    return p


def select(index,year,period,partial):
    eligible = index.year <= year if partial else index.year < year
    if period == "fast":
        return index[eligible & (index.year >= year-10+int(partial))]
    return index[eligible & ((year-index.year)%period==0)]


def phase(index):
    return (index.dayofyear.to_numpy()-1)/(365+index.is_leap_year.astype(int))


def smooth(path,k):
    f=np.fft.rfft(path)
    f[k+1:]=0
    return np.fft.irfft(f,n=len(path))


def transform(p,mode):
    if mode in ("level","log","bridge","logbridge"):
        by_year=p.groupby(p.index.year)
        x=p/by_year.transform("first")
        if mode in ("log","logbridge"):
            x=np.log(x)
        if mode.endswith("bridge"):
            pos=phase(p.index)
            frac=pos/np.maximum(pd.Series(pos,index=p.index).groupby(p.index.year).transform("last"),1e-9)
            g=x.groupby(x.index.year)
            x=x-(g.transform("last")-g.transform("first"))*frac
        return x
    n=int("".join(c for c in mode if c.isdigit()))
    if mode.startswith("ema"):
        ma=p.ewm(span=n,adjust=False).mean()
    else:
        ma=p.rolling(n,center=mode.startswith("center"),min_periods=1).mean()
    return p/ma-1


def aggregate(x,year,period,partial,clock):
    idx=select(x.index,year,period,partial)
    y=x.loc[idx]
    if clock in ("daily","linear"):
        bins=(idx.dayofyear-1)*365//(365+idx.is_leap_year.astype(int))
        if clock=="linear":
            # Fill only between known sessions of the same year. Avoid the 1914 closure.
            times=pd.date_range(idx.min(),idx.max())
            times=select(times,year,period,partial)
            filled=x.reindex(times).groupby(times.year).transform(
                lambda a:a.interpolate(limit=5,limit_area="inside")).dropna()
            return aggregate(filled,year,period,partial,"daily")
    elif clock=="session":
        g=y.groupby(idx.year)
        # Preserve the position of a partial year instead of stretching it.
        lengths=np.where(idx.year==year,252,g.transform("size"))
        bins=np.minimum(364,(365*g.cumcount().to_numpy()/lengths).astype(int))
    else:
        raise ValueError(clock)
    a=y.groupby(bins).mean().reindex(range(365)).interpolate(limit_direction="both")
    return smooth(a.to_numpy(),12)


def build(p,cut,year,period,partial,mode,clock):
    return aggregate(transform(p.loc[:cut],mode),year,period,partial,clock)


def read_curve(root,panel):
    path=root/f"nat-p{panel}.gif"
    assert sha256(path.read_bytes()).hexdigest()==DIGESTS[panel]
    img=np.array(Image.open(path).convert("RGB"))
    r,g,b=img.transpose(2,0,1)
    base=int((img.max(axis=2)<40).sum(1).argmax())
    ticks=np.where((r[base+2]>210)&(g[base+2]<65)&(b[base+2]<65))[0]
    first={1:1,3:4,5:4}[panel]
    left,right=map(int,ticks[[first,first+12]])
    if panel==3:
        mask=(r>240)&(g<25)&(b<25)
        mask[360:420,400:610]=False
        yy,xx=np.indices(mask.shape)
        mask[(xx>505)&(xx<593)&(yy>198+(588-xx)*1.92)]=False
    elif panel==5:
        mask=(g>135)&(r<45)&(b<150)
    else:
        mask=(b>240)&(g<25)&(r<25)
    mask=mask[:base,left:right]
    line=np.array([-np.median(np.flatnonzero(a)) if a.any() else np.nan for a in mask.T])
    good=np.isfinite(line)
    assert good.mean()>.95
    curve=np.interp(np.arange(365)*len(line)/365,np.where(good)[0],line[good])
    return curve,mask


def score(a,b):
    return [float(correlation(a,b)),float(correlation(lag(a),lag(b)))]


def search(p,targets):
    runs=[]
    for mode in MODES:
        v=transform(p.loc[:CUT],mode)
        for clock,partial in product(["daily","session","linear"],[False,True]):
            r=[score(aggregate(v,2009,k,partial,clock),y) for k,y in zip([1,"fast"],targets)]
            runs.append(dict(mode=mode,clock=clock,partial=partial,fit=r,avg=float(np.mean(r))))
    return sorted(runs,key=lambda a:-a["avg"])


def learn(root):
    p=load(root)
    targets=[read_curve(root,n)[0] for n in (1,3)]
    for y in targets:
        m=abs(np.fft.rfft(y-y.mean()))**2
        print("energy",m[:13].sum()/m.sum(),np.round(np.sqrt(m[1:16])*2/365,1))
    runs=search(p,targets)
    for r in runs[:10]+[next(a for a in runs if a["mode"]==k) for k in MODES[:4]]:
        print(r["mode"],r["clock"],r["partial"],round(r["avg"],4),np.round(r["fit"],3).ravel())
    return runs


def normal(y):
    return (y-y.min())/np.ptp(y)


def record(root,group,name,curve,ref,mask):
    # Match display ranges independently, never estimate phase from the target.
    h,w=mask.shape
    y=(1-normal(curve))*(h-1)
    nodes=np.arange(366)*w/365
    other=raster(np.arange(w),nodes,np.r_[y,y[0]],0,h,1.)
    artifact(root,f"{group}-nat{name}",other)
    return dict(path=curve.round(10).tolist(),score=score(curve,ref),
                png=dict(changed=int((mask^other).sum())))


def demo(root,p,panel,period):
    target,mask=read_curve(root,panel)
    f=abs(np.fft.rfft(target-target.mean()))**2
    group=f"p{panel}"
    artifact(root,group+"-natref",mask)
    cases={}
    for name,(mode,clock,partial) in {
        "main":("ema182","linear",True),"second":("ema126","daily",True),
        "bridge":("logbridge","linear",True),"price":("level","linear",True),
        "past":("ema182","linear",False)}.items():
        y=build(p,CUT,2009,period,partial,mode,clock)
        cases[name]=record(root,group,name,y,target,mask)
    return dict(year=group,ref=target.round(4).tolist(),width=mask.shape[1],
                energy=float(f[:13].sum()/f.sum()),cases=cases)


def dow(root,axis):
    year=axis["year"]
    raw=json.loads((root/f"autoc-{year}.json").read_text())
    d,x=np.array(raw["past"]).T
    p=pd.Series(np.exp(x),index=pd.to_datetime(d,unit="D"))
    assert p.index.max()<=pd.Timestamp(axis["cut"])
    ref=next(a for a in archive("trace-data.js") if a["year"]==year)
    target=np.array(ref["values"],float)
    dates=pd.DatetimeIndex(axis["dates"])
    assert len(dates)==len(target)
    xx,_,mask=columns(root,year,100)
    artifact(root,f"{year}-natref",mask)
    _,_,_,_,top,bottom,radius,_=SOURCES[year]
    nodes=np.linspace(ref["start"],ref["end"],len(target))
    cases={}
    for name,period in [("all",1),("ten","fast"),("digit",10)]:
        cycle=build(p,axis["cut"],year,period,False,"ema182","linear")
        y=np.interp(phase(dates)*365,np.arange(366),np.r_[cycle,cycle[0]])
        scaled=target.min()+np.ptp(target)*normal(y)
        other=raster(xx,nodes,ref["zero"]-ref["pitch"]*scaled,top,bottom,radius)
        artifact(root,f"{year}-nat{name}",other)
        cases[name]=dict(path=y.round(10).tolist(),score=score(y,target),
                         png=dict(changed=int((mask^other).sum())))
    return dict(year=year,ref=target.tolist(),dates=axis["dates"],cases=cases)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("--prices-only",action="store_true",help="Export the three demo curves from the pinned Dow CSV alone")
    cli.add_argument("--rea",action="store_true")
    cli.add_argument("--check",action="store_true")
    args=cli.parse_args()
    root=args.root
    if args.prices_only:
        if args.check or args.rea:
            cli.error("--prices-only does not read pictures or REA files")
        price=load(root)
        out=pd.DataFrame(index=pd.date_range("2009-01-01",periods=365))
        for key,period in [("all",1),("ten","fast"),("digit",10)]:
            for mode,clock in [("ema182","linear"),("ema126","daily")]:
                out[f"{key}_{mode}"]=build(price,CUT,2009,period,True,mode,clock)
        out.to_csv(root/"natural-2009.csv",index_label="date")
        raise SystemExit
    runs=learn(root)
    assert (runs[0]["mode"],runs[0]["clock"],runs[0]["partial"])==("ema182","linear",True)
    p=load(root)
    panels=[demo(root,p,n,k) for n,k in [(5,10),(1,1),(3,"fast")]]
    panels.extend(dow(root,a) for a in archive("axis-data.js"))
    for row in panels:
        print(row["year"],row.get("energy"),[(k,np.round(c["score"],4).tolist()) for k,c in row["cases"].items()])
    files={ROOT/"natural-data.js":"const naturalData="+json.dumps(panels,separators=(",",":"),allow_nan=False)+";\n",
           ROOT/"method"/"natural-search.json":json.dumps(runs,separators=(",",":"),allow_nan=False)+"\n"}
    if args.rea:
        files[ROOT/"method"/"natural-rea.json"]=json.dumps(proof_masks(root,panels,"nat","natref"),indent=2)+"\n"
    for dest,body in files.items():
        if args.check:
            assert dest.read_text(encoding="utf8")==body
        else:
            dest.write_text(body,encoding="utf8")
