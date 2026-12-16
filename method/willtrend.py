"""Price-only WillTrend hypothesis and separate hypothetical long/cash rules."""
import numpy as np
import pandas as pd

from panic import day, load, rnd


def trail(mid, width, trigger, initial=True, extreme=True, short_width=None):
    """Update from a completed bar. Retain direction on equality."""
    long = initial
    level = None
    if short_width is None:
        short_width = width
    out, state = [], []
    for m, w, t, s in zip(mid, width, trigger, short_width, strict=True):
        if not np.isfinite([m,w,t,s]).all():
            out.append(np.nan)
            state.append(False)
            continue
        if level is None or (t < level if long else t > level):
            if level is not None:
                long = not long
            peak = m
            level = m-w if long else m+s
        else:
            op = max if long else min
            peak = op(peak,m) if extreme else m
            level = op(level,peak-w if long else peak+s)
        out.append(level)
        state.append(long)
    return np.array(out),np.array(state)


def line(p, method="mid"):
    h,l,c = p.high,p.low,p.close
    m = (h+l)/2
    tr = np.maximum(h,c.shift())-np.minimum(l,c.shift())
    w = 2.236*tr.rolling(66).mean()
    kwargs = {}
    if method=="forum":
        m = (h.rolling(10).max()+l.rolling(10).min())/2
        kwargs["extreme"] = False
    elif method=="sd":
        w = 2.236*(c.shift()-l).rolling(66).std(ddof=0)
        kwargs["short_width"] = 2.236*(h-c.shift()).rolling(66).std(ddof=0)
        m = c
    elif method=="wilder":
        w = 2.236*tr.ewm(alpha=1/66,adjust=False,min_periods=66).mean()
    elif method=="simple":
        kwargs["extreme"] = False
    elif method not in ("mid","close"):
        raise ValueError(method)
    trigger = c if method in ("close","forum","sd") else m
    v,side = trail(m,w,trigger,**kwargs)
    return pd.Series(v,index=c.index),pd.Series(side,index=c.index)


def signals(p):
    v,state=line(p)
    above=p.close>p.high.shift().rolling(11).max()
    below=p.close<p.low.shift().rolling(11).min()
    channel=above.where(above|below).ffill().eq(True)
    return dict(mid=state,close=p.close>v,channel=channel,hold=pd.Series(True,index=p.index))


def simulate(p,signal,start,end,fee=.001):
    """Mark equity at closes. Price each round trip at two independent fills."""
    active = signal.shift(fill_value=False).loc[start:end]
    q=p.loc[active.index]
    records=[]
    equity=[1.]
    cash=1.
    entry=None
    def finish(i,price,forced):
        nonlocal cash,entry
        path=np.r_[1.,closes,price/buy]
        bottom=int(path.argmin())
        back=np.flatnonzero(path[bottom:]>=1.)
        multiplier=price/buy*(1-fee)**2
        cash*=multiplier
        records.append(dict(entry=day(q.index[entry]),exit=day(q.index[i]),forced=forced,
                            ret=rnd(100*(multiplier-1)),low=rnd((path.min()-1)*100),
                            recovery=int(back[0]) if back.size else None))
        entry=None
    for i,(action,o,c) in enumerate(zip(active,q.open,q.close,strict=True)):
        assert o>0 and c>0
        if action and entry is None:
            entry,buy,closes=i,o,[]
        if not action and entry is not None:
            finish(i,o,False)
        if entry is not None:
            closes.append(c/buy)
        equity.append(cash if entry is None else cash*(1-fee)*c/buy)
    if entry is not None:
        finish(len(q)-1,q.close.iloc[-1],True)
        equity[-1]=cash
    years=(q.index[-1]-q.index[0]).days/365.2425
    ret=[r["ret"] for r in records]
    back=[r["recovery"] for r in records if r["recovery"] is not None]
    return dict(n=len(ret),wins=sum(x>0 for x in ret),avg=rnd(np.mean(ret)) if ret else None,
                median=rnd(np.median(ret)) if ret else None,total=rnd((cash-1)*100),
                annual=rnd(100*np.expm1(np.log(cash)/years)) if years else None,
                mdd=rnd(100*(equity/np.maximum.accumulate(equity)-1).min()),
                exposure=rnd(100*active.mean()),low=rnd(np.mean([r["low"] for r in records])) if ret else None,
                recovery=rnd(np.median(back)) if back else None,unrecovered=len(ret)-len(back),
                worst=min(records,key=lambda r:r["ret"],default=None),trades=records)


def korean(root):
    result={}
    for code in ("KOSPI","000660","005930"):
        p=load(root,code+"-bars").rename(columns=lambda s:s.replace("Price",""))
        base=load(root,code)
        assert p.index.equals(base.index) and p.close.eq(base.close).all()
        p=p.loc[base.volume>0]
        valid=p[["open","high","low","close"]].gt(0).all(axis=1)
        missing=p.index[~valid].strftime("%Y-%m-%d").tolist()
        assert missing in ([],["2007-03-02"]) if code=="KOSPI" else not missing
        p=p.loc[valid]
        data=result[code]={}
        for key,signal in signals(p).items():
            for start,end in (("2005","2015"),("2016","2026")):
                out=simulate(p,signal,start,end)
                data.setdefault(start,{})[key]=out
                print(code,start,key,out["wins"],out["n"],out["annual"],out["mdd"])
    return result
