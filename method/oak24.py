"""2024 price-only candidate lock. No target coordinates enter this stage."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
import pandas as pd
from lags import history
from ripple import library, compose
from analog import ROOT

IMAGE="https://oakharvestfunds.com/wp-content/uploads/2024/05/Screenshot-2024-05-03-154815.png"
SPX="33d2b0919b696b8de2fe9a6dee2b4db8a9ee6f963122c14af615d459b83141d7"
SPX_INPUT="f7a6fb1159983fc0c93701ef24ebedc8618d39d651ef7a1cccca46472bb7f7c1"
CLOSED="0101 0115 0219 0329 0527 0619 0704 0902 1128 1225".split()


def series(root,code):
    if code=="DJI":
        return history()
    path=root/"auto-spx.json"
    q=json.loads(path.read_text())["chart"]["result"][0]
    assert q["meta"]["symbol"]=="^GSPC"
    d=np.array(q["timestamp"])//86400
    p=np.array(q["indicators"]["quote"][0]["close"],float)
    ok=np.isfinite(p)
    days,values=d[ok],np.rint(np.log(p[ok])*1e6).astype(int)
    # Yahoo metadata can change. The pre-cutoff numerical input must not.
    end=int(np.datetime64("2023-12-11").astype(int))
    body="|".join(f"{i},{v}" for i,v in zip(days,values) if i<=end)
    assert sha256(body.encode()).hexdigest()==SPX_INPUT
    if sha256(path.read_bytes()).hexdigest()!=SPX:
        print("SPX response differs, frozen dates and input prices verified")
    return days,values


def dates_for(mode):
    return [d.date().isoformat() for d in pd.bdate_range("2024-01-01","2024-12-31")
            if mode=="weekdays" or d.strftime("%m%d") not in CLOSED]


def candidates(root,code,mode,controls=False):
    dates=dates_for(mode)
    d,p=series(root,code)
    use=d<=int(np.datetime64("2023-12-11").astype(int))
    rank,x=library(d[use],p[use],2024,dates)
    rng=np.random.default_rng(3101+2024)
    ids=np.array([rng.choice(55,5,replace=False) for _ in range(1000)]) if controls else None
    m,years,r=compose(2024,rank,x,ids)
    obj=dict(dates=dates,years=years,ranks=np.round(r,9).tolist(),
             paths={k:v[0].round(12).tolist() for k,v in m.items()})
    return obj,m


def serialize(obj):
    return json.dumps(obj,separators=(",",":"),allow_nan=False)+"\n"


def lock(root,check):
    out={}
    for code in ["DJI","SPX"]:
        for mode in ["sessions","weekdays"]:
            obj,_=candidates(root,code,mode)
            key=code+"-"+mode
            body=serialize(obj)
            (root/f"oak-{key}.json").write_text(body,encoding="utf8")
            out[key]=sha256(body.encode()).hexdigest()
            print(key,obj["years"],len(obj["dates"]),out[key][:10])
    name=ROOT/"method"/"oak-lock.json"
    if check:
        assert json.loads(name.read_text())==out
    else:
        name.write_text(json.dumps(out,indent=2)+"\n",encoding="utf8")


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("--check",action="store_true")
    args=cli.parse_args()
    lock(args.root,args.check)
