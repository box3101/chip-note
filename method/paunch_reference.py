"""Digitise a public StockCharts SPY chart and rank ADX candidates on pre-2020 bars."""
import hashlib
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import numpy as np
import pandas as pd
from PIL import Image
import requests

from panic import day, rnd

R = json.loads(Path(__file__).with_name("paunch-rules.json").read_text())
GUIDE = "https://help.stockcharts.com/charts-and-tools/stockchartsacp/stockchartsacp-plug-ins/larry-williams-stock-trading-starter-pack-plug-in"


def fetch(folder):
    if not (folder/"pa12.png").exists():
        from bs4 import BeautifulSoup
        page = requests.get(GUIDE,timeout=30)
        page.raise_for_status()
        src = next(x["src"] for x in BeautifulSoup(page.content,"html.parser").select("img[src]")
                   if "lwpinchpaunch.png" in x["src"])
        image = requests.get(parse_qs(urlsplit(src).query)["url"][0],timeout=30)
        image.raise_for_status()
        (folder/"pa12.png").write_bytes(image.content)
    for symbol, start, end in [("SPY",1325376000,1606003200),("TLT",1420070400,1701388800)]:
        target = folder/("pp-"+symbol.lower()+".json")
        if not target.exists():
            r = requests.get("https://query1.finance.yahoo.com/v8/finance/chart/"+symbol,
                             params=dict(period1=start,period2=end,interval="1d"),
                             headers={"User-Agent":"Mozilla/5.0"},timeout=30)
            r.raise_for_status()
            target.write_bytes(r.content)


def pixels(folder):
    file = folder/"pa12.png"
    assert hashlib.sha256(file.read_bytes()).hexdigest()==R["image"]
    image = np.asarray(Image.open(file).convert("RGB"))
    out = []
    for i in range(R["samples"]):
        x = round(R["x0"]+i*R["dx"])
        y = np.arange(972,1340)
        r,g,b = image[y,x].T
        line = ((r<104)&(b<104)&(g<135)) | ((g>145)&(r<120)&(b<120))
        line &= (y>1004) | (x>320)  # avoid the legend
        away = line & (abs(y-1133)>3)
        out.append(float(np.median(y[away if away.any() else line])))
    return np.array(out)


def price(folder,symbol,adjusted):
    item = json.loads((folder/("pp-"+symbol+".json")).read_bytes())["chart"]["result"][0]
    x = pd.DataFrame(item["indicators"]["quote"][0],
                     index=pd.to_datetime(item["timestamp"],unit="s").normalize())
    if adjusted:
        f = pd.Series(item["indicators"]["adjclose"][0]["adjclose"],index=x.index)/x.close
        x = x.mul(f/f.iloc[-1],axis=0)
    return x


def weekly_bars(frame):
    return frame.resample("W-FRI").agg({"high":"max","low":"min","close":"last"}).dropna()


def moves(p):
    u,v = p.high.diff(),-p.low.diff()
    return u.where((u>0)&(u>v),0.),v.where((v>0)&(v>u),0.)


def smooth(x,n):
    return x.ewm(alpha=1/n,adjust=False).mean()


def direction(p,n):
    up,down = [smooth(x,n) for x in moves(p)]
    return 100*(up-down)/(up+down)


def reference(folder):
    y = pixels(folder)
    actual = 40+(R["y40"]-y)/R["scale"]
    candidates = []
    paths = {}
    for adjusted in (False,True):
        bars = weekly_bars(price(folder,"spy",adjusted)).loc[:R["referenceEnd"]]
        paths[adjusted] = bars
        dates = bars.index[-len(y):]
        train = dates<=R["trainEnd"]
        for n in range(2,31):
            dx = direction(bars,n).abs()
            for k in range(2,31):
                values = smooth(dx,k).loc[dates].to_numpy()
                err = np.abs(actual-values)
                candidates.append((err[train].mean(),adjusted,n,k,values))
    candidates.sort(key=lambda x:x[0])
    def fit(c):
        error,adj,n,k,v = c
        return dict(model=[adj,n,k],train=rnd(error),test=rnd(abs(actual-v)[~train].mean()),
                    corr=round(float(np.corrcoef(v[~train],actual[~train])[0,1]),6),last=rnd(v[-1]))
    best = fit(candidates[0])
    assert best["model"]==[True,R["period"],R["period"]]
    changes = moves(paths[True])
    tlt = weekly_bars(price(folder,"tlt",True))
    check = smooth(direction(tlt,R["period"]).abs(),R["period"])
    return dict(fit=best,runner=fit(candidates[1]),count=len(candidates),
                controls=[fit(c) for c in candidates if c[2]==c[3] and
                          ((c[1] and c[2] in (7,14)) or (not c[1] and c[2]==8))],
                points=[[day(t),rnd(v),rnd(a)] for t,v,a in zip(dates,candidates[0][-1],actual,strict=True)],
                pixels={day(t):v for t,v in zip(dates,y,strict=True)},
                moves=[[day(t),round(u,9),round(v,9)] for t,u,v in zip(paths[True].index,*changes,strict=True)],
                tlt={day(t):rnd(v) for t,v in check.loc["2023-10-20":"2023-11-03"].items()})
