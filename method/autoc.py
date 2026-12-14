"""Reproduce the support demo's year ranking, then audit the two annual drawings."""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from analog import ROOT, archive, comparison, correlation, lag
from trace import SOURCES, columns, raster, artifact
from lags import proof_masks


def scores(days, price, n, lags, how="ema"):
    x = pd.Series(price)
    z = (x/x.ewm(span=50, adjust=False).mean()-1).to_numpy()
    if how=="sma":
        z = (x/x.rolling(50).mean()-1).to_numpy()
    if how=="close":
        z = price
    shifted = days[-n:]-np.asarray(lags)[:, None]
    assert shifted.min()>=days[0] and shifted.max()<=days[-1]
    old = (z[np.searchsorted(days, shifted, side="right")-1] if how=="carry" else
           np.interp(shifted, days, z))
    return correlation(old, z[-n:])


def video(root, dow):
    js = json.loads((root/"auto-spx.json").read_text())["chart"]["result"][0]
    p = pd.Series(js["indicators"]["quote"][0]["close"], index=pd.to_datetime(js["timestamp"], unit="s")).dropna()
    days = p.index.to_numpy().astype("datetime64[D]").astype(int)
    assert str(p.index[0].date())=="1950-01-03" and str(p.index[-1].date())=="2024-10-07"
    lags = np.floor(np.arange(1,74)*365.25+.5).astype(int)
    runs = {}
    for how, n in [("ema",252),("ema",251),("carry",252),("sma",252),("close",252)]:
        a = scores(days, p.to_numpy(), n, lags, how)
        top = np.argsort(-a)[:3]
        runs[how+str(n)] = dict(years=(top+1).tolist(), lags=lags[top].tolist(),
                                displayed=(100*a[top]).round(1).tolist(),
                                fixed=(100*a[[6,30,32]]).round(4).tolist())
    assert runs["ema252"]["lags"]==[2557,11323,12053]
    assert runs["ema252"]["displayed"]==[56.1,42.5,41.7]
    sample = dow[dow[:,0]<=int(np.datetime64("2024-09-13").astype(int))]
    assert len(sample[sample[:,0]>=int(np.datetime64("2023-09-13").astype(int))])==253
    manual = [34699,37256,33969]
    runs["dowManual"] = dict(lags=manual, screen=[34.6,24.8,26.2],
                             calculated=(100*scores(sample[:,0],np.exp(sample[:,1]),253,manual)).round(3).tolist())
    print(runs, flush=True)
    return runs


def measures(v, y):
    info = comparison(v, y)
    signs = np.sign(np.diff(v[::5]).round(8))==np.sign(np.diff(y[::5]))
    return dict(corr=info["five"], hits=int(signs.sum()), count=len(signs),
                turnHits=len(info["pairs"]), turnCount=len(info["reference"]))


def masks(root, ref, v, name):
    year = ref["year"]
    _,_,_,_,top,bottom,radius,_ = SOURCES[year]
    x,_,mask = columns(root,year,100)
    nodes = np.linspace(ref["start"],ref["end"],len(ref["values"]))[:len(v)]
    keep = x<=nodes[-1]
    mask = mask[:,keep]
    other = raster(x[keep],nodes,ref["zero"]-ref["pitch"]*v,top,bottom,radius)
    artifact(root,f"{year}-autoref",mask)
    artifact(root,f"{year}-auto{name}",other)
    return dict(changed=int((mask^other).sum()))


def evaluate(run, past, axis, ref):
    horizon = len(run["points"])-1
    days, price = past[:,0], np.exp(past[:,1])
    cut = int(np.datetime64(axis["cut"]).astype(int))
    assert days[-1]<=cut
    offsets = np.array(axis["dates"],dtype="datetime64[D]").astype(int)-cut
    offsets = offsets[offsets<=horizon]
    y = np.array(ref["values"][:len(offsets)], float)
    pool = run["pool"]
    shifts = np.array([a["lag"] for a in pool])
    r = scores(days, price, 252, shifts)
    np.testing.assert_allclose(r, [a["r"] for a in pool], atol=1e-10)
    assert np.all(np.diff(r)<=0) and np.all(shifts>=horizon)
    t = cut-shifts[:,None]
    paths = 100*np.interp(t+offsets, days, price)/np.interp(t, days, price)
    v = paths[:3].mean(0)
    np.testing.assert_allclose(v,[run["points"][i]["value"] for i in offsets], atol=1e-8)
    v -= v[0]
    result = measures(v,y)
    rng = np.random.default_rng(ref["year"])
    ids = np.array([rng.choice(len(pool), 3, replace=False) for _ in range(1000)])
    random = correlation(lag(paths[ids].mean(1)), lag(y))
    result.update(years=[a["years"] for a in pool[:3]], scores=r[:3].round(6).tolist(),
                  eligible=len(pool), equal=measures(paths.mean(0),y),
                  random=int((random>=result["corr"]-1e-10).sum()), last=axis["dates"][len(y)-1])
    return result, v


def run(root):
    refs = {r["year"]:r for r in archive("trace-data.js")}
    screens = []
    for axis in archive("axis-data.js"):
        year = axis["year"]
        raw = json.loads((root/f"autoc-{year}.json").read_text())
        past = np.array(raw["past"])
        if year==2026:
            evidence = video(root,past)
        cases = {}
        for mode, pair in raw["runs"].items():
            obj, v = evaluate(pair["primary"],past,axis,refs[year])
            alt, _ = evaluate(pair["complete"],past,axis,refs[year])
            obj.update(path=v.round(9).tolist(), complete=alt, png=masks(root,refs[year],v,mode))
            cases[mode] = obj
            print(year,mode,obj["last"],obj["years"],*(round(obj[k],4) for k in
                  ["corr","hits","count","turnHits","turnCount","random"]),
                  round(obj["equal"]["corr"],3),round(alt["corr"],3),alt["hits"],alt["count"])
        screens.append(dict(year=year,cases=cases))
    return screens, evidence


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root", type=Path)
    cli.add_argument("--check", action="store_true")
    cli.add_argument("--rea", action="store_true")
    args = cli.parse_args()
    screens, evidence = run(args.root)
    files = {ROOT/"autoc-data.js": "const autocData="+json.dumps(screens, separators=(",",":"),allow_nan=False)+";\n",
             ROOT/"method"/"autoc-video.json":json.dumps(evidence,indent=2,allow_nan=False)+"\n"}
    if args.rea:
        files[ROOT/"method"/"autoc-rea.json"] = json.dumps(proof_masks(args.root,screens,"auto","autoref"),indent=2)+"\n"
    for dest, body in files.items():
        if args.check:
            assert dest.read_text(encoding="utf8")==body
        else:
            dest.write_text(body,encoding="utf8")
