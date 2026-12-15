"""Replay the interview's IBM season. All signal and exit rules are proxies."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
import pandas as pd
from money_reference import money
from paunch import indicator
from projection import ROOT
from oak24 import serialize

GRID=np.linspace(0,1,51)
FIELDS=["open","high","low","close"]
KEYS=("trend","flow","turn","both")


def load(root,symbol):
    fn=root/f"oct-{symbol}.json"
    q=json.loads(fn.read_text())["chart"]["result"][0]
    assert q["meta"]["symbol"]==symbol
    idx=pd.to_datetime(q["timestamp"],unit="s").normalize()
    raw=pd.DataFrame(q["indicators"]["quote"][0],index=idx)[FIELDS]
    adj=pd.Series(q["indicators"]["adjclose"][0]["adjclose"],index=idx)
    assert idx.is_monotonic_increasing and idx.is_unique and idx[-1]==pd.Timestamp("2026-01-02")
    assert (raw>0).all().all() and (adj>0).all()
    return raw,raw.mul(adj/raw.close,axis=0),sha256(fn.read_bytes()).hexdigest()


def season(p,year):
    return int(p.index.searchsorted(f"{year}-10-15")),int(p.index.searchsorted(f"{year+1}-01-01")-1)


def mean_path(past):
    if not past:
        return None
    return np.mean([np.interp(GRID,np.linspace(0,1,len(x)),x) for x in past],axis=0).round(6).tolist()


def stats(prices):
    values=np.array(prices)
    running=np.maximum.accumulate(values)
    changes=100*(values/values[0]-1)
    bottom=int(changes.argmin())
    recovered=np.flatnonzero(changes[bottom:]>=0)
    return dict(ret=round(float(changes[-1]),6),dd=round(float(100*(values/running-1).min()),6),
                low=round(float(changes[bottom]),6),
                recovery=int(recovered[0]) if len(recovered) else None)


def simulate(p,a,b,ready):
    close=p.close.to_numpy()
    when=next((i for i in range(a,b) if ready[i] and close[i]>max(close[i-5:i])),None)
    if when is None:
        return None
    start=when+1
    broken=next((i for i in range(start,b) if close[i]<min(close[i-5:i])),None)
    finish=broken+1 if broken is not None else b
    fill=p.open.iloc[start]
    values=([fill,*close[start:finish],p.open.iloc[finish]] if broken is not None else
            [fill,*close[start:b+1]])
    date=lambda i:str(p.index[i].date())
    return dict(signal=date(when),entry=date(start),exit=date(finish),
                invalid=None if broken is None else date(broken),
                hold=round(float(100*(close[b]/fill-1)),6),**stats(values))


def conditions(p):
    mf=money(p)
    pp=indicator(p)
    f=(mf>74).rolling(20).max().eq(1)
    t=pp.state.eq("turn").rolling(20).max().eq(1)
    return pd.DataFrame(dict(trend=True,flow=f,turn=t,both=f&t,mf=mf,adx=pp.adx,
                             fired=pp.state.eq("turn")))


def make(root,verify):
    raw,p,h=load(root,"IBM")
    _,spy,s=load(root,"SPY")
    flags=conditions(p)
    past=[]
    rows=[]
    for year in range(1994,2026):
        a,b=season(p,year)
        u,v=season(spy,year)
        assert spy.index[u:v+1].equals(p.index[a:b+1])
        if verify:
            cut=(a+b)//2
            pd.testing.assert_frame_equal(conditions(p.iloc[:cut+1]),flags.iloc[:cut+1])
        def metric(z,i,j):
            return stats([z.open.iloc[i],*z.close.iloc[i:j+1]])
        control=[]
        for m in range(1,10):
            j=p.index.searchsorted(f"{year}-{m:02d}-15")
            control.append(metric(p,j,j+b-a)["ret"])
        dates=p.index[a:b+1].strftime("%Y-%m-%d").tolist()
        path=np.r_[0.,100*(p.close.iloc[a:b+1].to_numpy()/p.open.iloc[a]-1)]
        trades={name:simulate(p,a,b,flags[name].to_numpy()) for name in KEYS}
        view=flags.iloc[a:b+1]
        rows.append(dict(year=year,dates=dates,prior=mean_path(past),actual=path.round(6).tolist(),
                         spy=metric(spy,u,v)["ret"],price=metric(raw,a,b)["ret"],control=control,
                         trades=trades,events=[[int(f),int(t),round(m,3),round(adx,3),int(hit)]
                            for f,t,m,adx,hit in view[["flow","turn","mf","adx","fired"]].itertuples(index=False,name=None)],
                         **metric(p,a,b)))
        past.append(path)
    return dict(sources=dict(IBM=h,SPY=s),rows=rows)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("--check",action="store_true")
    args=cli.parse_args()
    result=make(args.root,args.check)
    output=ROOT/"october-data.js"
    body="const octoberData="+serialize(result).strip()+";\n"
    if args.check:
        assert output.read_text(encoding="utf8")==body
    else:
        output.write_text(body,encoding="utf8")
    for rows in (result["rows"][:16],result["rows"][16:],result["rows"]):
        print(rows[0]["year"],rows[-1]["year"])
        for key in ("ret","spy","price","control","excess",*KEYS):
            if key in KEYS:
                samples=[r["trades"][key] for r in rows if r["trades"][key]]
                a=[t["ret"] for t in samples]
                dd=min([t["dd"] for t in samples],default=0)
                hold=sum(t["hold"] for t in samples)/len(rows)
            else:
                a=[r["ret"]-r["spy"] if key=="excess" else np.mean(r[key]) for r in rows]
                dd=min(r["dd"] for r in rows) if key=="ret" else 0
                hold=0
            print(key,int(sum(x>0 for x in a)),len(a),np.round([sum(a)/len(rows),np.median(a) if a else 0,dd,hold],3))
    for r in sorted(rows,key=lambda r:r["ret"])[:3]:
        print(r["year"],r["ret"],r["spy"],r["dd"])
