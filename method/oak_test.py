"""Read a third-party 2024 figure only after verifying the locked price-only paths."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
import pandas as pd
from PIL import Image
from analog import ROOT, comparison, correlation, lag, turns
from trace import artifact, raster
from lags import proof_masks
from oak24 import candidates, serialize, dates_for, IMAGE

HASH="f1401e2cc6e2d5b879bf73788a57047b6e385980fcfd726d743125484a19e6c0"
TOP,BOTTOM=40,699


def extract(a,threshold):
    r,g,b=a.astype(int).transpose(2,0,1)
    blue=(b-np.maximum(r,g)>threshold)[TOP:BOTTOM]
    x=np.flatnonzero(blue.any(0))
    full=np.arange(x[0],x[-1]+1)
    y=np.array([TOP+np.median(np.flatnonzero(blue[:,i])) for i in x])
    return full,np.interp(full,x,y),blue[:,full]


def ticks(a):
    gray=(np.ptp(a,axis=2)<12)&(a[:,:,0]<246)&(a[:,:,0]>150)
    density=gray[42:698].sum(0)
    idx=np.where(density>130)[0]
    groups=np.split(idx,np.where(np.diff(idx)>1)[0]+1)
    assert len(groups)==15
    return np.array([np.average(g,weights=density[g]) for g in groups[1:-1]])


def counts(dates):
    return np.bincount(np.array([int(d[5:7]) for d in dates]),minlength=13)[1:]


def positions(dates,marks):
    # Each first eligible day is assigned to the corresponding month tick.
    return np.interp(np.arange(len(dates)),np.r_[0,np.cumsum(counts(dates))],marks)


def grid_error(marks,months):
    expected=marks[0]+np.ptp(marks)*np.cumsum(months)/sum(months)
    return float(np.sqrt(np.mean((marks[1:-1]-expected[:-1])**2)))


def compare(matrix,y):
    path=matrix[0]
    m=comparison(path,y)
    n=len(m["pairs"])
    r=correlation(lag(matrix[1:]),lag(y))
    hits=sum(len(comparison(row,y)["pairs"])>=n for row in matrix[1:])
    return dict(five=m["five"],level=m["level"],hits=n,total=len(m["reference"]),
                generated=len(m["generated"]),pairs=m["pairs"],randomHits=hits,
                random=int((r>=m["five"]-1e-10).sum()))


def read_chart(root):
    fn=root/"oak24.png"
    assert sha256(fn.read_bytes()).hexdigest()==HASH
    a=np.array(Image.open(fn).convert("RGB"),dtype=int)
    assert a.shape==(802,1466,3)
    marks=ticks(a)
    xx,mid,mask=extract(a,100)
    assert (xx[0],xx[-1])==(95,1372)
    assert (xx[~mask.any(0)]==[608,609]).all()
    options={mode:counts(dates_for(mode)).tolist() for mode in ("sessions","weekdays")}
    for year in range(2022,2027):
        dates=pd.bdate_range(f"{year}-01-01",f"{year}-12-31")
        options[str(year)]=np.bincount(dates.month)[1:].tolist()
    errors={k:round(grid_error(marks,v),4) for k,v in options.items()}
    print("Grid",errors)
    return a,marks,xx,mid,mask,dict(ticks=marks.round(5).tolist(),months=options,errors=errors)


def run(root):
    locks=json.loads((ROOT/"method"/"oak-lock.json").read_text())
    ready={}
    for key,digest in locks.items():
        obj,paths=candidates(root,*key.split("-"),controls=True)
        assert sha256(serialize(obj).encode()).hexdigest()==digest
        ready[key]=(obj,paths)
    a,marks,xx,mid,mask,grid=read_chart(root)
    rows=[]
    for key,(obj,paths) in ready.items():
        pos=positions(obj["dates"],marks)
        good=(pos>=xx[0])&(pos<=xx[-1])
        where=pos[good]
        selected=(xx>=where[0])&(xx<=where[-1])
        y=-np.interp(where,xx,mid)
        other=[-np.interp(where+dx,*extract(a,th)[:2]) for dx,th in [(-1,100),(1,100),(0,50),(0,150)]]
        group="oak-"+key
        ref=mask[:,selected]
        artifact(root,f"{group}-ref",ref)
        row=dict(year=group,key=key,years=obj["years"],ranks=obj["ranks"],
                 dates=np.array(obj["dates"])[good].tolist(),ref=y.round(7).tolist(),turns=turns(y),
                 cases={})
        print(key,len(y),row["dates"][0],row["dates"][-1],len(row["turns"]))
        for tag,full in paths.items():
            arr=full[:,good].round(12)
            z=arr[0]
            rec=compare(arr,y)
            v=y.min()+np.ptp(y)*(z-z.min())/np.ptp(z)
            image=raster(xx[selected],where,-v,TOP,BOTTOM,2.4)
            artifact(root,f"{group}-hold{tag}",image)
            rec.update(path=z.tolist(),png=dict(changed=int((ref^image).sum())),
                       sensitivity=[round(float(correlation(lag(z),lag(b))),6) for b in other])
            row["cases"][tag]=rec
            print(tag,round(rec["level"],3),round(rec["five"],4),rec["hits"],rec["generated"],
                  rec["random"],rec["randomHits"])
        rows.append(row)
    return dict(url=IMAGE,sha256=HASH,axis=grid,rows=rows)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("--rea",action="store_true")
    cli.add_argument("--check",action="store_true")
    args=cli.parse_args()
    result=run(args.root)
    files={ROOT/"oak-data.js":"const oakData="+serialize(result).strip()+";\n"}
    if args.rea:
        files[ROOT/"method"/"oak-rea.json"]=json.dumps(proof_masks(args.root,result["rows"],"hold","ref"),indent=2)+"\n"
    for path,body in files.items():
        if args.check:
            assert path.read_text(encoding="utf8")==body
        else:
            path.write_text(body,encoding="utf8")
