"""Read public overlays separately from prices. Source files stay local."""
import argparse
from hashlib import sha256
import io
import json
from pathlib import Path
import numpy as np
import pandas as pd
from PIL import Image
import requests

from lags import proof_masks
from paunch_reference import price
from projection import ROOT
from trace import artifact, raster
from willtrend import day, korean, line, simulate, trail

SOURCES = {
    "willtrend.png": "https://2414490151-files.gitbook.io/~/files/v0/b/gitbook-x-prod.appspot.com/o/spaces%2FELJo6JImRKx7nLaFjAPl%2Fuploads%2Foc1XKUD1eQL5PyX9Kj5U%2Flwwilltrend.png?alt=media&token=39557239-5fc9-43ee-a1f8-fd925fee71c5",
    "pp-googl.json": "https://query1.finance.yahoo.com/v8/finance/chart/GOOGL?period1=1262304000&period2=1599091200&interval=1d",
    "will.pdf": "https://trade-futures.com/LWJBWEBINAR/LWJBWEBINAR.pdf",
}


def fetch(root):
    root.mkdir(parents=True,exist_ok=True)
    for name,url in SOURCES.items():
        if not (root/name).exists():
            res=requests.get(url,headers={"User-Agent":"Mozilla/5.0"},timeout=45)
            res.raise_for_status()
            (root/name).write_bytes(res.content)


def measure(y,ref):
    err=np.abs(y-ref)
    return dict(n=len(y),mae=round(float(err.mean()),5),within=int((err<=3).sum()),
                worst=round(float(err.max()),5))


def evidence(root,tag,nodes,top,bottom,ref,choices):
    def draw(name,values):
        mask=raster(np.arange(int(nodes[0])-1,int(nodes[-1])+2),nodes,values,top,bottom,1.)
        artifact(root,tag+"-"+name,mask)
        return mask
    target=draw("ref",ref)
    cases={}
    for k,arr in choices.items():
        diff=target^draw(k,arr)
        cases[k]=dict(png=dict(changed=int(diff.sum())))
    return dict(year=tag,cases=cases)


def medians(mask,x):
    return np.array([np.median(np.where(mask[:,i])[0]) for i in x])


def google(root):
    image=root/"willtrend.png"
    assert sha256(image.read_bytes()).hexdigest()=="d2f63792930e5b4169e0ee67ed4bf2be6a3e4ffcad7227eb2c6094dd3c805592"
    r,g,b=np.asarray(Image.open(image).convert("RGB")).astype(int).transpose(2,0,1)
    mask=(r<130)&(g-r>70)&(b-r>70)
    mask[:100]=False
    # Last bar printed at 2:21 pm. Do not read its eventual close, high or low.
    p=(20*price(root,"googl",False).loc[:"2020-09-01",["open","high","low","close"]]).round(2)
    idx=p.loc["2020-01-13":].index
    assert len(idx)==162
    x=782.9+4.809*np.arange(-len(idx),0)
    yy=medians(mask,np.rint(x).astype(int))
    observed=1000*np.exp((456.5-yy)/734)
    def plot(v):
        return 456.5-734*np.log(v/1000)
    test=idx>="2020-07-01"
    v,side=line(p)
    vals=v.loc[idx].to_numpy()
    scores={}
    curves={}
    for method in ("mid","simple","close","forum","sd","wilder"):
        y=plot(line(p,method)[0].loc[idx].to_numpy())
        scores[method]=[measure(y[~test],yy[~test]),measure(y[test],yy[test]),measure(y,yy)]
        print(method,scores[method])
        if method in ("mid","forum"):
            curves[method]=y
    snapshot=p.copy()
    snapshot.loc[pd.Timestamp("2020-09-02")]=[1668.01,1698.42,1660.19,1694.02]
    last=float(line(snapshot)[0].iloc[-1])
    assert round(last,2)==1600.14
    print("intraday",last)
    runs={}
    for key,signal in (("mid",side),("close",p.close>v)):
        runs[key]=simulate(p,signal,idx[0],idx[-1],fee=0)["trades"]
        print(key,[(z["entry"],z["exit"],z["ret"]) for z in runs[key]])
    result=dict(dates=[day(t) for t in idx],close=p.loc[idx].close.tolist(),
                mid=((p.high+p.low)/2).loc[idx].round(4).tolist(),
                observed=observed.round(4).tolist(),line=vals.round(4).tolist(),
                side=side.loc[idx].tolist(),scores=scores,last=round(last,6),runs=runs)
    return result,evidence(root,"will",x,60,490,yy,curves)


def cocoa(root):
    import pymupdf
    with pymupdf.open(root/"will.pdf") as pdf:
        data=pdf.extract_image(pdf[85].get_images()[0][0])["image"]
    im=np.array(Image.open(io.BytesIO(data)).convert("RGB")).astype(int)
    assert im.shape==(704,1260,3)
    r,g,b=im.transpose(2,0,1)
    ink=im.max(2)<95
    ink[:19]=ink[675:]=False
    ink[ink.sum(1)>200]=False
    def bar(x):
        col=ink[:,x]
        y=np.where(col & (np.roll(col,1)|np.roll(col,-1)))[0]
        right=y[ink[y,x+1]]
        # Negative screen y is proportional to price on this linear chart.
        return -y.min(),-y.max(),-right[-1] if right.size else -np.mean([y.min(),y.max()])
    x=np.arange(12,1133,10)
    h,l,c=np.array([bar(i) for i in x],float).T
    mid=(h+l)/2
    tr=np.maximum(h[1:],c[:-1])-np.minimum(l[1:],c[:-1])
    w=np.r_[np.full(66,np.nan),2.236*np.convolve(tr,np.ones(66)/66,"valid")]
    calc=-trail(mid,w,mid,initial=False)[0]
    # Only compare the common 46 nodes after both variants are available.
    nodes=x[67:]
    same=calc[67:]
    delayed=calc[66:-1]
    red=(r>195)&(g<70)&(b<70)
    blue=(b>195)&(r<70)&(g<70)
    red[:19]=blue[:19]=False
    red[674:]=blue[674:]=False
    ref=medians(red,nodes)
    stop=medians(blue,nodes)
    scores=dict(same=measure(same,ref),delayed=measure(delayed,ref),
                delayedStop=measure(delayed,stop),tail=measure(delayed[-30:],ref[-30:]))
    print("cocoa",scores,"opposite",int(((ref+c[67:])*(stop+c[67:])<0).sum()))
    # Units are pixels above the last visible close. No date assumptions for futures.
    def relative(y):
        return (-c[-1]-y).round(4).tolist()
    result=dict(observed=relative(ref),stop=relative(stop),line=relative(delayed),
                same=relative(same),close=relative(-c[67:]),scores=scores)
    return result,evidence(root,"willcc",nodes,250,680,ref,dict(same=same,delayed=delayed))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("--fetch",action="store_true")
    cli.add_argument("--rea",action="store_true")
    cli.add_argument("--check",action="store_true")
    a=cli.parse_args()
    if a.fetch:
        fetch(a.root)
    g,r1=google(a.root)
    cc,r2=cocoa(a.root)
    obj=dict(google=g,cocoa=cc,korea=korean(a.root))
    files={ROOT/"will-data.js":"const willStudy="+json.dumps(obj,separators=(",",":"),allow_nan=False)+";\n"}
    if a.rea:
        files[ROOT/"method"/"will-rea.json"]=json.dumps(proof_masks(a.root,[r1,r2],""),indent=2)+"\n"
    for path,body in files.items():
        if a.check:
            assert path.read_text(encoding="utf8")==body
        else:
            path.write_text(body,encoding="utf8")
