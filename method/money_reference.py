"""Read price-derived candidates and digitise public chart traces. No domestic outcomes."""
from hashlib import sha256
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import numpy as np
import pandas as pd
from PIL import Image
import requests

from panic import day, rnd
from paunch_reference import GUIDE

R = json.loads(Path(__file__).with_name("money-rules.json").read_text())
FILES = {"IBM":"mf6.png","SOY":"mf7.png","AAPL":"lw-mf.pdf","EXPE":"mfa23.png","WMT":"mfa24.png"}
ARTICLE = "https://articles.stockcharts.com/article/stockcharts-insider-three-larry-williams-tools-to-fine-tune-your-screening-picks/"
PDF = "https://www.sierrachart.com/Download.php?Folder=SupportBoard&download=51261"


def fetch(root):
    from bs4 import BeautifulSoup
    def save(name,url,params=None):
        target = root/name
        if not target.exists():
            r = requests.get(url,params=params,headers={"User-Agent":"Mozilla/5.0"},timeout=35)
            r.raise_for_status()
            target.write_bytes(r.content)
    for symbol in FILES:
        ticker = "ZS=F" if symbol=="SOY" else symbol
        start,end = (1262304000,1599177600) if symbol in ("IBM","SOY") else (1167609600,1793059200)
        save("mf-"+ticker[:3]+".json" if symbol=="SOY" else "mf-"+ticker+".json",
             "https://query1.finance.yahoo.com/v8/finance/chart/"+ticker,
             dict(period1=start,period2=end,interval="1d"))
    save(FILES["AAPL"],PDF)
    for page,items in [(GUIDE,{"IBM":"lwmoneyflow.png","SOY":"lwinsideraccum.png"}),
                       (ARTICLE,{"EXPE":"9cbd1a75-3db7-46bb-bdd4-c4ab366d8bfb",
                                 "WMT":"9924ba13-21ea-452a-baee-f85d3f74a9ef"})]:
        if all((root/FILES[s]).exists() for s in items):
            continue
        doc = BeautifulSoup(requests.get(page,timeout=30).content,"html.parser")
        for s,token in items.items():
            url = next(x["src"] for x in doc.select("img[src]") if token in x["src"])
            save(FILES[s],parse_qs(urlsplit(url).query).get("url",[url])[0])


def weekly(p):
    agg = {"open":"first","high":"max","low":"min","close":"last"}
    if "volume" in p:
        agg["volume"] = "sum"
    return p.resample("W-FRI").agg(agg).dropna()


def price(root,s):
    symbol = "ZS=" if s=="SOY" else s
    raw = json.loads((root/("mf-"+symbol+".json")).read_bytes())["chart"]["result"][0]
    dates = pd.to_datetime(raw["timestamp"],unit="s").normalize()
    p = pd.DataFrame(raw["indicators"]["quote"][0],index=dates).dropna()
    if s=="SOY":
        return p.loc[:"2020-09-02"]
    end = {"AAPL":"2012-11-30","IBM":"2020-09-02"}.get(s,"2026-10-26")
    p = p.loc[:end]
    factor = pd.Series(raw["indicators"]["adjclose"][0]["adjclose"],index=dates).loc[p.index]/p.close
    fields = ["open","high","low","close"]
    p[fields] = p[fields].mul(factor/factor.iloc[-1],axis=0)
    return p if s=="AAPL" else weekly(p)


def money(p,n=R["direction"],size=R["range"]):
    body = (p.open-p.close).rolling(n).sum()
    width = (p.high-p.low).rolling(n).sum()
    ratio = body/width.replace(0,np.nan)
    span = ratio.rolling(size)
    lo,hi = span.min(),span.max()
    return 100*(ratio-lo)/(hi-lo).replace(0,np.nan)


def insider(p,n=R["insider"]):
    return (p.close-p.open).rolling(n).mean()


def trace(root,s,p):
    file = root/FILES[s]
    assert sha256(file.read_bytes()).hexdigest()==R["images"][s]
    if s=="AAPL":
        import pymupdf
        with pymupdf.open(file) as doc:
            pic = doc[9].get_pixmap(matrix=pymupdf.Matrix(2,2))
            image = np.frombuffer(pic.samples,dtype=np.uint8).reshape(pic.height,pic.width,3)
        dates = p.loc["2012-01":].index[21:228]
        x = np.rint(105.7+np.arange(21,228)*4.077).astype(int)
        y = np.arange(600,1043)
    else:
        image = np.asarray(Image.open(file).convert("RGB"))
        if s in ("EXPE","WMT"):
            end,step = (877.6014,5.47301) if s=="EXPE" else (871.032,5.43140)
            x = np.rint(end-np.arange(157,-1,-1)*step).astype(int)
            y = np.arange(745,921)
        else:
            x = np.rint(796.164-np.arange(243,-1,-1)*3.2718).astype(int)
            y = np.arange(547 if s=="IBM" else 519,707)
        dates = p.index[-len(x):]
    r,g,b = image[y[:,None],x].astype(int).transpose(2,0,1)
    if s=="AAPL":
        keep = (g>r+30)&(g>b+30)
        units = 1042-y
    elif s=="SOY":
        keep = (g>r+35)&(g>b+35)&((x>220)|(y[:,None]>539))
        units = (610-y)/15.55
    elif s=="IBM":
        keep = (r>g+50)&(r>b+50)&(r<241)&(abs(y[:,None]-660)>1)&((x>232)|(y[:,None]>567))
        units = 50+(625.5-y)/1.4375
    else:
        keep = (r>g+54)&(r>b+54)&(abs(y[:,None]-872)>1)&(abs(y[:,None]-792)>1)&((x>245)|(y[:,None]>755))
        units = 50+(832-y)*.6
    values = [np.median(units[col]) if col.any() else np.nan for col in keep.T]
    if s=="SOY":
        # Month-start grid: 2 fewer bars before March than the feed, 1 after.
        # The missing March session cannot be dated reliably, so omit March.
        dates = p.index[-246:-2].to_numpy(copy=True)
        april = np.where(x==449)[0][0]
        dates[april:] = p.index[-(len(x)-april)-1:-1]
        values[np.where(x==381)[0][0]:april] = [np.nan]*21
    series = pd.Series(values,index=dates)
    # Last market bar is an incomplete snapshot. The AAPL plot has no quote date at its endpoint.
    return series if s=="AAPL" else series.iloc[:-1]


def result(root,s):
    p = price(root,s)
    observed = trace(root,s,p)
    train = observed.index<=R["dates"][s]
    n = {"AAPL":21,"SOY":14}.get(s)
    x = (insider(p,n) if n else money(p)).reindex(observed.index)
    scale,offset = 1.,0.
    if s=="AAPL":
        # PDF lacks a vertical scale: fit the pixel scale and intercept on early dates only.
        scale,offset = np.polyfit(x[train],observed[train],1)
    fit = x*scale+offset
    def score(mask):
        a = observed[mask].dropna()
        b = fit.loc[a.index]
        assert b.notna().all()
        return dict(n=len(a),corr=round(float(a.corr(b)),6),mae=rnd((a-b).abs().mean()),
                    upper=int(((a>74)==(b>74)).sum()) if not n else None,
                    lower=int(((a<26)==(b<26)).sum()) if not n else None)
    window = p.iloc[p.index.get_loc(observed.index[0])-112:p.index.get_loc(observed.index[-1])+1]
    return dict(kind="insider" if n else "money",period=n,scale=scale,offset=offset,
                train=score(train),test=score(~train),
                input=[[day(t),round(o,10),round(w,10)] for t,o,w in
                       zip(window.index,window.close-window.open,window.high-window.low,strict=True)],
                points=[[day(t),rnd(y),rnd(v)] for t,y,v in zip(observed.index,observed,fit,strict=True)])
