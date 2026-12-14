"""Incremental large-return tests on the frozen 191-stock panic cohort."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import json
from pathlib import Path
from statistics import mean

import pandas as pd
import requests

from collect_flow import collect
from desks import source
from oil_flow import conditions, external, summarize
from panic import load
from projection import ROOT, archive

REV = "98bde7f36a54725a0397c53c4141af94789735e3"
ETFS = dict(zip("139220 139230 139240 139250 139260 139270 139290 227540 227550 227560".split(),
                "건설 중공업 철강소재 에너지화학 IT 금융 경기소비재 헬스케어 산업재 생활소비재".split(),strict=True))
KEYS = "accel steady rising pension trust private breadth absorb relative profit combo".split()
PERIOD = {"11013":1, "11012":2, "11014":3, "11011":4}


def fetch_inputs(root, names):
    folder = root/"finance"
    folder.mkdir(exist_ok=True)
    def get(code):
        file = folder/(code+".parquet")
        if file.exists():
            return
        r = requests.get(f"https://huggingface.co/datasets/DaffyDevESP/trading-data/resolve/{REV}/dart/finance/{file.name}",timeout=60)
        r.raise_for_status()
        assert r.content[:4]==r.content[-4:]==b"PAR1"
        file.write_bytes(r.content)
    with ThreadPoolExecutor(4) as executor:
        list(executor.map(get,names))
    for code in ETFS:
        collect(root,code,prices_only=True)


def reports(root, code):
    cols = "stock_code rcept_no reprt_code bsns_year sj_div fs_div currency account_id thstrm_amount frmtrm_amount frmtrm_q_amount".split()
    f = pd.read_parquet(root/"finance"/(code+".parquet"),columns=cols)
    assert set(f.stock_code.dropna())=={code}
    ids = f[["rcept_no","bsns_year","reprt_code"]].dropna().drop_duplicates()
    op = f[(f.fs_div=="CFS") & f.sj_div.isin(["IS","CIS"]) & (f.account_id=="dart_OperatingIncomeLoss")]
    values = {}
    for receipt,g in op.groupby("rcept_no"):
        previous = "frmtrm_amount" if g.reprt_code.iloc[0]=="11011" else "frmtrm_q_amount"
        pairs = g[["thstrm_amount",previous]].drop_duplicates()
        if len(pairs)==1 and pairs.notna().all().all() and g.currency.nunique()==1:
            try:
                values[receipt] = (*[int(str(x).replace(",","")) for x in pairs.iloc[0]], g.currency.iloc[0])
            except ValueError:
                continue
    return sorted((int(y),PERIOD[k],rc,values.get(rc)) for rc,y,k in ids.itertuples(index=False,name=None))


def profit_at(records, d, lag=1):
    first = (d-timedelta(days=150)).strftime("%Y%m%d")
    last = (d-timedelta(days=lag)).strftime("%Y%m%d")
    report = next((r for r in reversed(records) if first<=r[2][:8]<=last), None)
    if not report or not report[3]:
        return dict(profit=None,receipt=None)
    year,q,rc,(op,prev,currency) = report
    return dict(profit=op>prev,receipt=rc,period=str(year)+("FY" if q==4 else "Q"+str(q)),
                op=str(op),prev=str(prev),currency=currency)


def features(p, d):
    past = p.loc[p.index<d].tail(20)
    assert len(past)==20 and past.volume.min()>0
    def totals(x):
        return int(x.institution_net.sum()), int(x.volume.sum())
    a,va = totals(past.iloc[:10])
    b,vb = totals(past.iloc[10:])
    assert a+b>0
    steady, rising = a>0 and b>0, b*va>a*vb
    buyers = [bool(past[k+"_net"].sum()>0) for k in ("pension","trust","privateequity")]
    firm = bool(past.close.iloc[-1]>=past.close.iloc[9])
    return dict(a=a,b=b,va=va,vb=vb,steady=steady,rising=rising,accel=steady and rising,
                pension=buyers[0],trust=buyers[1],private=buyers[2],breadth=sum(buyers)>=2,
                firm=firm,absorb=vb>va and firm)


def relative(p, etfs, changes, r):
    start,end = r["origin"],r["date"]
    returns = p.close.where(p.volume>0).pct_change(fill_method=None)
    hist = changes.loc[changes.index<start].tail(120)
    matched = hist.join(returns.rename("stock"))
    scores = matched.corr(min_periods=100).stock.drop("stock").dropna()
    if scores.empty:
        return dict(relative=None,etf=None)
    code = scores.idxmax()
    delta = 100*(p.at[pd.Timestamp(end),"close"]/p.at[pd.Timestamp(start),"close"]-
                 etfs.at[pd.Timestamp(end),code]/etfs.at[pd.Timestamp(start),code])
    return dict(relative=bool(delta>0),etf=code,strength=float(delta),corr=round(scores[code],5))


def evaluate(rows, key):
    rows = [r for r in rows if r[key] is not None]
    by_day = defaultdict(lambda: ([],[]))
    for r in rows:
        by_day[r["date"]][int(r[key])].append(r["big"])
    gaps = [mean(b)-mean(a) for a,b in by_day.values() if a and b]
    def likelihood(g):
        return (sum(r["big"] for r in g)+1)/(len(g)+2)
    base,model = [],[]
    for year in range(2020,2027):
        train = [r for r in rows if int(r["end"][:4])<year]
        prob = likelihood(train)
        for flag in (True,False):
            sample = [r for r in train if r[key]==flag]
            conditional = likelihood(sample) if len(sample)>=10 else prob
            for r in rows:
                if int(r["date"][:4])==year and r[key]==flag:
                    base.append((prob-r["big"])**2)
                    model.append((conditional-r["big"])**2)
    return dict(n=len(base),base=mean(base) if base else None,model=mean(model) if model else None,
                pairs=len(gaps),gap=100*mean(gaps) if gaps else None)


def build(root, fetch, check):
    events,names,_ = external(root,fetch)
    if fetch:
        fetch_inputs(root,names)
    oil = archive("oil-lead-data.js")
    etfs = pd.DataFrame({c:load(root,c).close for c in ETFS}).loc["2016":"2026-08-21"]
    assert etfs.index.equals(load(root,"KOSPI").loc["2016":"2026-08-21"].index)
    assert (etfs>0).all().all()
    changes = etfs.pct_change(fill_method=None)
    grouped = defaultdict(list)
    for r in events:
        if r["buy"]:
            grouped[r["code"]].append(r)
    rows = []
    for code,_,p in source(root,False):
        if code not in grouped:
            continue
        records = reports(root,code)
        for r in grouped[code]:
            d = date.fromisoformat(r["date"])
            info = features(p,pd.Timestamp(d))
            profit = profit_at(records,d)
            sector = relative(p,etfs,changes,r)
            if check:
                j = p.index.get_loc(pd.Timestamp(d))
                assert info==features(p.iloc[:j],pd.Timestamp(d))
                assert sector==relative(p.iloc[:j+1],etfs.iloc[:etfs.index.get_loc(pd.Timestamp(d))+1],
                                       changes.loc[:r["origin"]].iloc[:-1],r)
                assert profit==profit_at([x for x in records if x[2][:8]<d.strftime("%Y%m%d")],d)
                assert all(info[k]==(sum(p[v].iloc[j-20:j])>0) for k,v in
                           (("pension","pension_net"),("trust","trust_net"),("private","privateequity_net")))
                assert r["through"]==str(p.index[j-1].date())
            rows.append(dict(r,**info,**profit,**sector,big=r["r63"]>=20,
                             oil=bool(conditions(oil,r["date"],7)["bottom"]),
                             profit7=profit_at(records,d,7)["profit"],
                             combo=None if profit["profit"] is None else info["accel"] and profit["profit"]))
    assert len(rows)==666 and len(events)==1712
    return dict(keys=KEYS,names=names,etfs=ETFS,rows=rows,walk={k:evaluate(rows,k) for k in KEYS},
                all=summarize(events),allBig=sum(x["r63"]>=20 for x in events))


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("--fetch",action="store_true")
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    data = build(args.root,args.fetch,args.check)
    js = "const convictionData="+json.dumps(data,allow_nan=False,ensure_ascii=False,separators=(",",":"))+";\n"
    dest = ROOT/"conviction-data.js"
    if args.check:
        assert dest.read_text(encoding="utf8")==js
    else:
        dest.write_text(js,encoding="utf8")
