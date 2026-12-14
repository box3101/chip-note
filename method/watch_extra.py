"""Post-analysis sensitivity, separate from the frozen 191-stock rankings."""
import argparse
from datetime import date
import json
from pathlib import Path

import numpy as np
import pandas as pd

from collect_flow import NAMES
from conviction import fetch_inputs
from panic import load
from projection import archive
from watch import filings, fundamentals


def compare(root, study):
    months = study["months"]
    dates = {m["date"][:7]:i for i,m in enumerate(months)}
    rows = []
    for s in archive("flow-data.js"):
        code = s["code"]
        reports = filings(root,code)
        prices = load(root,code)
        for r in s["rows"]:
            if r["origin"]<"2017" or r["end"]>"2026-08-21":
                continue
            i = dates[str(pd.Period(r["origin"],freq="M")-1)]
            m = months[i]
            info = fundamentals(reports,date.fromisoformat(m["date"]),lag=1)
            out = dict(code=code,month=i,pick=None,**{k:r[k] for k in ("origin","date","buy","r63")})
            if info and prices.at[pd.Timestamp(m["date"]),"volume"]>0:
                score = min(info["g1"],info["g2"])
                eligible = info["growing"] and info["better"]
                ranks = [(-min(x["g1"],x["g2"]),x["code"]) for x in m["list"]]
                picked = eligible and sorted(ranks+[(-score,code)]).index((-score,code))<20
                out.update(eligible=eligible,pick=picked,score=score,receipt=info["receipt"])
            rows.append(out)
    return rows


def sensitivity(rows):
    data = [r for r in rows if r["buy"] and r["pick"] is not None]
    years = sorted({r["date"][:4] for r in data})
    blocks = []
    for y in years:
        group = [r for r in data if r["date"][:4]==y]
        blocks.append([v for flag in (True,False) for v in
                       (sum(x["big"] for x in group if x["pick"]==flag),
                        sum(x["pick"]==flag for x in group))])
    blocks = np.array(blocks)
    def gap(t):
        a,n,b,m = t[(t[:,1]>0)&(t[:,3]>0)].T
        return 100*(a/n-b/m)
    draws = np.random.default_rng(191).integers(len(years),size=(10000,len(years)))
    dist = gap(blocks[draws].sum(axis=1))
    lo,hi = np.percentile(dist,[2.5,97.5])
    omit = gap(blocks.sum(axis=0)-blocks)
    return dict(lo=lo,hi=hi,draws=len(dist),omitMin=min(omit),omitMax=max(omit))


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("--fetch",action="store_true")
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    if args.fetch:
        fetch_inputs(args.root,NAMES)
    study = archive("watch-data.js")
    data = dict(rows=compare(args.root,study),band=sensitivity(study["rows"]))
    file = Path(__file__).with_name("watch-extra.json")
    if args.check:
        assert json.loads(file.read_text(encoding="utf8"))==data
    else:
        file.write_text(json.dumps(data,allow_nan=False,indent=2)+"\n",encoding="utf8")
    print(data["band"])
