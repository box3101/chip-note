"""Build pre-panic monthly screens; join events only after each ranking is frozen."""
import argparse
from collections import defaultdict
from datetime import timedelta
import json
from pathlib import Path

import pandas as pd

from collect_flow import NAMES
from conviction import PERIOD, evaluate, fetch_inputs
from desks import source
from oil_flow import external
from panic import day, load, rnd
from projection import ROOT

ACCOUNTS = {"ifrs-full_Revenue":"sales", "ifrs_Revenue":"sales", "dart_OperatingIncomeLoss":"op"}


def filings(root, code):
    columns = ("stock_code rcept_no reprt_code bsns_year sj_div fs_div currency account_id "
               "thstrm_amount frmtrm_amount frmtrm_q_amount thstrm_add_amount frmtrm_add_amount").split()
    f = pd.read_parquet(root/"finance"/(code+".parquet"), columns=columns)
    assert set(f.stock_code.dropna())=={code}
    ids = f[["rcept_no","bsns_year","reprt_code"]].dropna().drop_duplicates()
    pairs = defaultdict(dict)
    lines = f[(f.fs_div=="CFS") & f.sj_div.isin(["IS","CIS"]) & f.account_id.isin(ACCOUNTS)]
    for x in lines.drop_duplicates().itertuples():
        name = ACCOUNTS[x.account_id]
        def amount(v):
            try:
                return int(str(v).replace(",",""))
            except ValueError:
                return None
        prev = x.frmtrm_amount if x.reprt_code=="11011" else x.frmtrm_q_amount
        record = (x.currency, amount(x.thstrm_amount), amount(prev),
                  amount(x.thstrm_add_amount), amount(x.frmtrm_add_amount))
        items = pairs[x.rcept_no]
        items[name] = record if items.get(name,record)==record else None
    return sorted((4*int(y)+PERIOD[k]-1,rc,pairs[rc]) for rc,y,k in ids.itertuples(index=False,name=None))


def quarter(history, key):
    if key not in history:
        return None
    rc,items = history[key]
    if not all(items.get(k) for k in ("sales","op")):
        return None
    currency = items["sales"][0]
    result = {}
    for name in ("sales","op"):
        unit,now,old,_,_ = items[name]
        if not unit or currency!=unit or None in (now,old):
            return None
        if key%4==3:
            nine = history.get(key-1,(None,{}))[1].get(name)
            if not nine or nine[0]!=unit or None in nine[3:]:
                return None
            now -= nine[3]
            old -= nine[4]
        result[name] = (now,old)
    sales,prev = result["sales"]
    op,prior = result["op"]
    if min(sales,prev)<=0:
        return None
    return dict(unit=currency, receipt=rc, growth=100*(sales-prev)/prev,
                growing=sales>prev and op>prior and op>0, better=op*prev>prior*sales,
                margin=100*op/sales,prior=100*prior/prev)


def fundamentals(records, stamp, lag):
    cutoff = (stamp-timedelta(days=lag)).strftime("%Y%m%d")
    history = {k:(rc,items) for k,rc,items in records if rc[:8]<=cutoff}
    if not history:
        return None
    key = max(history)
    if history[key][0][:8]<(stamp-timedelta(days=150)).strftime("%Y%m%d"):
        return None
    a,b = quarter(history,key-1),quarter(history,key)
    if not a or not b or a["unit"]!=b["unit"]:
        return None
    return dict(g1=a["growth"],g2=b["growth"],margin=b["margin"],prior=b["prior"],
                receipt=b["receipt"],previous=a["receipt"],period=f"{key//4}Q{key%4+1}",
                growing=a["growing"] and b["growing"],better=b["better"])


def screen(root, names, dates, check):
    pools = {lag:[{} for _ in dates] for lag in (1,7)}
    for code,_,p in source(root,False):
        if code not in names:
            continue
        files = filings(root,code)
        prices = p.loc[p.volume>0,"close"]
        annual = 100*(prices/prices.shift(252)-1)
        for i,d in enumerate(dates):
            if d not in prices.index:
                continue
            for lag in pools:
                info = fundamentals(files,d,lag)
                if check and lag==1:
                    before = [f for f in files if f[1][:8]<d.strftime("%Y%m%d")]
                    assert fundamentals(before,d,lag)==info
                if info:
                    pools[lag][i][code] = dict(code=code,**info,price=rnd(annual.at[d]),rank=None)
    months = []
    for lag,batches in pools.items():
        for d,pool in zip(dates,batches):
            eligible = [x for x in pool.values() if x["growing"] and x["better"]]
            eligible.sort(key=lambda x:(-min(x["g1"],x["g2"]),x["code"]))
            for rank,x in enumerate(eligible,1):
                x["rank"] = rank
            if lag==1:
                months.append(dict(date=day(d),known=len(pool),qualified=len(eligible),list=eligible[:20]))
    return months,pools


def price_tests(p,r,check):
    prices = p.loc[p.volume>0]
    past = prices.loc[:r["origin"],"close"]
    dip = rnd(100*(past.iloc[-1]/past.iloc[-252:].max()-1)) if len(past)>=252 else None
    trend = bool(past.iloc[-200:].sum()>past.iloc[-220:-20].sum()) if len(past)>=220 else None
    path = prices.loc[r["start"]:r["end"]]
    entry = int(path.open.iloc[0])
    assert len(path)==63 and entry>0
    first = next((i for i,x in enumerate(path.close.iloc[:-1]) if int(x)*10<=entry*9),None)
    result = dict(dip=dip,deep=None if dip is None else dip<=-20,trend=trend,stop=first is not None,cash=r["r63"])
    if first is not None:
        price = path.open.iloc[first+1]
        assert price>0
        result.update(trigger=day(path.index[first]),exit=day(path.index[first+1]),exitDay=first+2,
                      cash=rnd(100*(price/entry-1)))
    if check:
        if trend is not None:
            ma = past.rolling(200).mean()
            assert trend==(ma.iloc[-1]>ma.iloc[-21])
        hit = path.close*10<=entry*9
        assert result["stop"]==hit.iloc[:-1].any()
        if first is not None:
            assert hit.idxmax()==path.index[first]
            assert result["cash"]==rnd(100*(path.open.shift(-1).at[hit.idxmax()]/entry-1))
    return result


def build(root, fetch, check):
    market = load(root,"KOSPI").loc["2016-12":"2026-07"]
    dates = list(market.groupby(market.index.to_period("M")).tail(1).index)
    names = {code:name for code,name,_ in source(root,fetch)}
    names = {k:v for k,v in names.items() if k not in NAMES}
    assert len(names)==191
    if fetch:
        fetch_inputs(root,names)
    months,pools = screen(root,names,dates,check)
    events, universe,_ = external(root,False)
    assert names==universe
    groups = defaultdict(list)
    for r in events:
        groups[r["code"]].append(r)
    index = {d.to_period("M"):i for i,d in enumerate(dates)}
    rows = []
    for code,_,p in source(root,False):
        for r in groups[code]:
            i = index[pd.Timestamp(r["origin"]).to_period("M")-1]
            flags = []
            for lag in (1,7):
                item = pools[lag][i].get(code)
                flags.append(None if item is None else item["rank"] is not None and item["rank"]<=20)
            info = pools[1][i].get(code,{}).copy()
            if info:
                info["cool"] = None if info["price"] is None else info["price"]<=info["g2"]
            rows.append({**r,**info,**price_tests(p,r,check),"month":i,"pick":flags[0],
                         "lag7":flags[1],"big":r["r63"]>=20})
    walk = [evaluate(g,"pick") for g in (rows,[r for r in rows if r["buy"]])]
    return dict(names=names,months=months,rows=rows,walk=walk)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("--fetch",action="store_true")
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    data = build(args.root,args.fetch,args.check)
    js = "const watchData="+json.dumps(data,allow_nan=False,ensure_ascii=False,separators=(",",":"))+";\n"
    dest = ROOT/"watch-data.js"
    if args.check:
        assert dest.read_text(encoding="utf8")==js
    else:
        dest.write_text(js,encoding="utf8")
