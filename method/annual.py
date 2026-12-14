"""Measure public 2026 annual projections and test independent weekly hypotheses."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from urllib.parse import quote

import numpy as np
import pandas as pd
from PIL import Image
import requests

from curve import wave
from collect_flow import collect
from panic import day
from projection import ROOT, SOURCES, observations, prices
from context import sox_prices

KEYS = ["annual","fast","mid","4","5","10","q","B"]
FILES = {"Natural-2026.png":"bc87102ff220aa3370c47f2497cde22a6b8b6101ba7544ea25c161a34a0e6358",
         "Chart-155-2026.png":"548d9f3bc0d0de398fffe38511ce37df4150bfaf529a952a83761150f27cfe7c"}
URLS = {name:"https://ireallytrade.com/resources/images/forecastimages/"+name for name in FILES}
FILES["sp23.png"]="a639f46b942890efd9465848c0a5ad91a2f2bc6a00c2612461c0fe2762f54ec1"
URLS["sp23.png"]="https://assets.st-note.com/img/1706408405992-eEdatUPV5K.png?width=1200"
for name in ("long.raw","dow.raw"):
    URLS[name] = SOURCES[name]
for ticker in ("^DJI","NVDA","^GSPC"):
    start = 475804800 if ticker=="^GSPC" else 915148800
    URLS["year-"+ticker.strip("^")+".json"] = ("https://query1.finance.yahoo.com/v8/finance/chart/"+
        quote(ticker,safe="")+f"?period1={start}&period2=1797206400&interval=1d")


def download(root):
    root.mkdir(parents=True,exist_ok=True)
    for code in ("005930","000660"):
        collect(root,code,prices_only=True)
    sox_prices(root,True)
    for name,url in URLS.items():
        if not (root/name).exists():
            r = requests.get(url,headers={"User-Agent":"Mozilla/5.0"},timeout=45)
            r.raise_for_status()
            (root/name).write_bytes(r.content)


def pixels(root,name):
    assert hashlib.sha256((root/name).read_bytes()).hexdigest()==FILES[name]
    return np.array(Image.open(root/name).convert("RGB"),dtype=np.int16).transpose(2,0,1)


def capture(root,grid,threshold=50,shift=0):
    r,g,b = pixels(root,"Natural-2026.png")
    ticks = [291,391,486,596,701,801,906,1016,1121,1226,1336,1436,1551]
    months = pd.date_range("2026-01-01",periods=13,freq="MS")
    xs = np.interp(grid.dayofyear-1,(months-months[0]).days,ticks)
    def sample(mask,x,top,bottom):
        col = int(round(x))+shift
        ys = np.flatnonzero(mask[top:bottom,col])+top
        if len(ys):
            return -float(np.median(ys))
        # At a crossing the wider blue line can cover the red trace.
        pts = []
        for direction in (-1,1):
            for dist in range(1,9):
                j = col+direction*dist
                visible = np.flatnonzero(mask[top:bottom,j])+top
                if len(visible):
                    pts.append((j,float(np.median(visible))))
                    break
        assert len(pts)==2, (col,top,bottom)
        return -float(np.interp(col,*zip(*pts)))
    blue = b-np.maximum(r,g)>threshold
    dj = np.array([sample(blue,np.clip(x,307,1549),42,640) for x in xs])
    r,g,b = pixels(root,"Chart-155-2026.png")
    red = r-np.maximum(g,b)>threshold
    blue = b-np.maximum(r,g)>threshold
    gray = (r==g)&(r==b)&(r>=160)&(r<=220)
    mid = np.array([sample(red,x,3,839) for x in np.linspace(134.5,1167,52)])
    long = []
    for i,x in enumerate(np.linspace(129,1161,52)):
        if i<33:
            # Omit the copyright legend near the bottom right.
            long.append(sample(gray,x,400,780 if i>=29 else 839))
        else:
            # +80% is an annotation in the same blue. Limit columns crossing it.
            top = 361 if i==42 else 190
            bottom = 346 if 39<=i<=41 else 600
            long.append(sample(blue,x,top,bottom))
    assert mid[27]<-770 and mid[37]>-70 and mid[49]<-680
    assert dj.min()<-590 and dj.max()>-100
    return [dj,mid,np.array(long)]


def series(root,code):
    raw = json.loads((root/f"year-{code}.json").read_bytes())["chart"]["result"][0]
    assert raw["meta"]["symbol"]==(code if code=="NVDA" else "^"+code)
    idx = pd.DatetimeIndex([datetime.fromtimestamp(t,timezone.utc).date() for t in raw["timestamp"]])
    bars = pd.DataFrame(raw["indicators"]["quote"][0],index=idx).loc[:"2026-12-11"]
    p = bars.close
    if code=="DJI":
        old = pd.read_csv(root/"dow.raw",parse_dates=[0],index_col=0).iloc[:,0]
        p = pd.concat([old.loc[:"1998"],p])
    elif code=="GSPC":
        p = p.loc["1985-01-29":]
        assert day(p.index[0])=="1985-01-29" and round(p.iloc[-1],2)==7066.17
    else:
        last = bars.loc["2025-12-22":"2025-12-24"]
        marks = [last.open.iloc[0],last.high.max(),last.low.min(),last.close.iloc[-1]]
        assert np.allclose(marks,[183.92,189.33,182.35,188.61],atol=.005)
    assert p.index.is_monotonic_increasing and p.index.is_unique and (p>0).all()
    assert day(p.index[-1])=="2026-12-11"
    return p


def residual(v):
    t = np.arange(len(v))
    return v-np.polyval(np.polyfit(t,v,1),t)


def stats(x,y):
    assert len(x)==len(y)
    return [round(float(np.corrcoef(a,b)[0,1]),7) for a,b in
            [(x,y),(residual(x),residual(y)),(np.diff(x),np.diff(y))]]


def spectrum(weekly,h):
    periods = np.arange(8,105)
    t = np.arange(-207,h+1)
    angle = 2*np.pi*t[None,:]/periods[:,None]
    matrix = np.stack([np.cos(angle),np.sin(angle)],axis=-1)
    fit = np.linalg.pinv(matrix[:,:208])
    x = np.log(weekly[-624:])
    assert len(x)==624
    def project(stop):
        coefs = fit@residual(x[stop-208:stop])
        return np.einsum("kti,ki->kt",matrix[:,208:],coefs)
    scores = []
    for stop in range(208,624,52):
        pred = project(stop)[:,:52]
        pred -= pred.mean(axis=1,keepdims=True)
        actual = x[stop:stop+52]-x[stop:stop+52].mean()
        scores.append((pred@actual)/np.maximum(1e-12,np.linalg.norm(pred,axis=1)*np.linalg.norm(actual)))
    chosen = []
    for i in np.argsort(-np.mean(scores,axis=0),kind="stable"):
        if all(abs(1/periods[i]-1/periods[j])>=1/208 for j in chosen):
            chosen.append(i)
        if len(chosen)==3:
            break
    return 100*project(624)[chosen].sum(axis=0),periods[chosen].tolist()


def annual(p,year,end="12-24"):
    grid = pd.date_range(f"{year}-01-01",f"{year}-12-31",freq="W-FRI")
    cut = f"{year-1}-{end}"
    past = p.loc[:cut]
    wk = past.resample("W-FRI").last().loc[:cut].ffill()
    assert wk.notna().all()
    analogs = {}
    for n in range(1,year-past.index[0].year+1):
        dates = grid-pd.DateOffset(years=n)
        if dates[0]<past.index[0]:
            continue
        # The tail of the preceding year is capped at the last known close.
        a = observations(past,dates)
        analogs[n] = 100*(a/a[0]-1)
    paths = {}
    for k,count,step in [("annual",999,1),("fast",3,1),("mid",12,1),("4",999,4),("5",999,5),("10",999,10)]:
        paths[k] = np.mean([v for n,v in analogs.items() if n<=count and n%step==0],axis=0)
    # Account for the gap between the last completed Friday and the new year.
    delta = (grid[0]-wk.index[-1]).days//7
    q,periods = spectrum(wk.to_numpy(),len(grid)+delta-1)
    paths["q"] = q[delta-1:]
    paths["B"] = wave(wk.to_numpy(),len(wk)-1+delta+np.arange(len(grid)),1)
    return dict(cut=cut,lastWeek=day(wk.index[-1]),periods=periods,years=[year-k for k in analogs],
                paths={k:np.round(v,9).tolist() for k,v in paths.items()})


def replay(p,start,goal,end,check):
    for year in [*range(start,2026),goal]:
        grid = pd.date_range(f"{year}-01-01",f"{year}-12-31",freq="W-FRI")
        result = annual(p,year,end)
        if check:
            assert annual(p.loc[:result["cut"]],year,end)==result
        seen = grid[grid<=p.index[-1]]
        actual = observations(p,seen) if len(seen) else np.array([])
        result.update(year=year,actual=actual.tolist(),dates=[day(t) for t in grid])
        if year==goal:
            yield result
            return
        calls = {}
        for k,v in result["paths"].items():
            calls[k] = [v[-1]>v[0],stats(v,actual)[1],int(((np.diff(v)>0)==(np.diff(actual)>0)).sum())]
        yield dict(**result,calls=calls)


def design(asset):
    columns = [np.array(asset["paths"][key]) for key in KEYS]
    return np.column_stack([v/residual(v[:26]).std() for v in columns])


def fit(x,y):
    # Enumerate supports for exact nonnegative ridge with eight columns.
    train = np.column_stack([residual(v) for v in x[:26].T])
    target = residual(y[:26])
    target /= target.std()
    gram = train.T@train/26+.25*np.eye(len(KEYS))
    rhs = train.T@target/26
    for mask in range(1<<len(KEYS)):
        active = np.flatnonzero([(mask>>i)&1 for i in range(len(KEYS))])
        w = np.zeros(len(KEYS))
        w[active] = np.linalg.solve(gram[np.ix_(active,active)],rhs[active])
        if w.min()>=0 and (gram@w-rhs).min()>=-1e-9:
            return w
    raise AssertionError("no nonnegative solution")


def archive23(root,outlook,weights):
    r,g,b = pixels(root,"sp23.png")
    dark = np.maximum.reduce([r,g,b])<100
    def columns(days):
        return np.rint(89+1086*days/260).astype(int)
    def normalize(v):
        return np.round((v-np.mean(v))/np.std(v),9).tolist()
    def bars(shift):
        xs = columns(4+shift+5*np.arange(49))
        y = [-np.median(np.where(dark[22:610,x-2:x+3])[0]) if dark[22:610,x-2:x+3].any()
             else np.nan for x in xs]
        valid = np.isfinite(y)
        assert valid.sum()>=46
        return normalize(np.interp(xs,xs[valid],np.array(y)[valid]))
    black = [bars(j) for j in (-1,0,1)]
    def trace(threshold):
        mask = b-np.maximum(r,g)>threshold
        return normalize([-np.median(np.flatnonzero(mask[25:605,x])) for x in columns(4+5*np.arange(52))])
    y,alt = trace(50),trace(100)
    compare = {}
    for market in outlook:
        if market["code"] not in ("DJI","GSPC"):
            continue
        row = next(t for t in market["rows"] if t["year"]==2023)
        compare[market["code"]] = dict(black=[stats(v,row["actual"][:49]) for v in black],
            actual=stats(y,row["actual"]),models={k:stats(y,v) for k,v in row["paths"].items()},
            transfer=stats(y,design(row)@weights))
    return dict(black=black,trace=y,alternate=alt,noise=stats(y,alt),compare=compare)


def build(root,check):
    grid = pd.date_range("2026-01-01","2026-12-31",freq="W-FRI")
    traces = capture(root,grid)
    variants = [capture(root,grid,cut,shift) for cut,shift in [(140,0),(50,-1),(50,1)]]
    markets = {s:series(root,s) for s in ("DJI","NVDA")}
    assets = []
    for code,p in markets.items():
        rows = list(replay(p,2013,2026,"12-24",check))
        assets.append(dict(**rows[-1],code=code,test=rows[:-1]))
    markets.update({code:prices(root,code) for code in ("KOSPI","005930","000660")})
    sox = pd.Series(dict(sox_prices(root,False)))
    sox.index = pd.to_datetime(sox.index)
    markets["SOX"] = sox
    markets["GSPC"] = series(root,"GSPC")
    outlook = []
    for code,name in [("KOSPI","코스피"),("005930","삼성전자"),("000660","SK하이닉스"),
                      ("SOX","미국 SOX"),("DJI","다우"),("NVDA","엔비디아"),("GSPC","S&P 500")]:
        first = 1998 if code in ("DJI","GSPC") else 2016
        outlook.append(dict(name=name,code=code,rows=list(replay(markets[code],first,2027,"12-11",check))))
    mapped = [0,1,1]
    inputs = [design(assets[i]) for i in mapped]
    lines = []
    for i,y in enumerate(traces):
        a = assets[mapped[i]]
        x = inputs[i]
        weights = fit(x,y)
        pred = x@weights
        actual = a["actual"]
        shifted = [stats(y[j:j+49],actual[1:])[1] for j in (0,1,2)]
        lines.append(dict(asset=mapped[i],trace=np.round((y-y.mean())/y.std(),9).tolist(),
                          weights=weights.tolist(),actual=stats(y[:len(actual)],actual),shift=shifted,
                          noise=[stats(y,v[i])[1] for v in variants],
                          stats={k:stats(y,v) for k,v in a["paths"].items()},
                          hold={k:stats(y[26:],v[26:]) for k,v in a["paths"].items()},
                          fit=stats(y[:26],pred[:26]),valid=stats(y[26:],pred[26:]),
                          transfer=[stats(z[26:],(m@weights)[26:]) for z,m in zip(traces,inputs)]))
    return dict(keys=KEYS,dates=[day(t) for t in grid],assets=assets,lines=lines,outlook=outlook,
                archive=archive23(root,outlook,lines[0]["weights"]))


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("--fetch",action="store_true")
    cli.add_argument("--check",action="store_true")
    args = cli.parse_args()
    if args.fetch:
        download(args.root)
    data = build(args.root,args.check)
    body = "const annualData="+json.dumps(data,allow_nan=False,separators=(",",":"))+";\n"
    target = ROOT/"annual-data.js"
    if args.check:
        assert target.read_text(encoding="utf-8")==body
    else:
        target.write_text(body,encoding="utf-8")
