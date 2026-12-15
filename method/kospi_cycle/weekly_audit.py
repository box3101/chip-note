"""One weekly timeline. No target coordinates or post-cutoff closes in forecast()."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from PIL import Image

import digitize
import extrapolate as ext
import scoring

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "method"))
from trace import artifact, raster
from lags import proof_masks

YEARS = list(range(2006, 2026))
OFFSETS = np.arange(-49,13)
SHA = "b6a54e22615e4d76762fd225d3080f340a93a538179ea64a80798970f8c564c7"


def groups():
    return {**{f"B{n}": YEARS[-n:] for n in (5,10,15,20)},
            **{f"C{n}": [y for y in YEARS if (2026-y)%n == 0] for n in (4,5,10)}}


def windows(price, shift=0):
    p = price.loc[:ext.LAST_KNOWN]
    dates = [ext.anchor(y,11,1) for y in YEARS]
    grid = (np.array(dates,dtype="datetime64[D]")[:,None] + 7*(OFFSETS+shift))
    assert grid.max() <= np.datetime64(ext.LAST_KNOWN)
    v = p.reindex(pd.to_datetime(grid.ravel()),method="ffill").to_numpy().reshape(grid.shape)
    assert np.isfinite(v).all() and v.min()>0
    return np.log(v) - np.log(v[:,49:50])


def averages(paths):
    return {key: paths[np.array(ys)-YEARS[0]].mean(axis=0) for key,ys in groups().items()}


def forecast(price):
    hist = price.loc[:ext.LAST_KNOWN]
    paths = averages(windows(hist))
    train = scoring.detrend(hist.to_numpy())[-104:]
    _, periods = ext.sine_extrapolate(train,13)
    t = np.arange(len(train),dtype=float)
    coef = np.linalg.lstsq(ext._design(t,periods),train,rcond=None)[0]
    paths["sine"] = ext._design(len(train)+OFFSETS,periods) @ coef
    return paths


def normalize(v):
    v = np.asarray(v,float)
    sd = v[:50].std()
    if not sd>0:
        raise ValueError("constant history")
    return (v-v[49])/sd


def score(path, target):
    a,b = normalize(path),normalize(target)
    hits = np.sign(np.diff(a[49:])) == np.sign(np.diff(b[49:]))
    return dict(direction=int(hits.sum()), internal=int(hits[1:].sum()),
                past=round(scoring.pearson(a[:50],b[:50]),5),
                future=round(scoring.pearson(a[50:],b[50:]),5),
                peak=50+int(a[50:].argmax()),gap=ext.peak_gap(a[50:],b[50:]),
                rmse=round(float(np.sqrt(np.mean((a[50:]-b[50:])**2))),5))


def measured(root):
    image = root/"kospi-cycle-ep12-2026-11-02.png"
    assert hashlib.sha256(image.read_bytes()).hexdigest() == SHA
    xs,ys = digitize.column_trace(digitize.blue_mask(np.array(Image.open(image).convert("RGB"))))
    df = digitize.weekly_target(xs,ys,digitize.fit_x_axis())
    assert len(df)==62 and df.date.iloc[49]=="2026-11-02"
    return df.date.tolist(),df.value.to_numpy()


def masks(root, target, paths):
    # Same scale and origin. Clip nothing. The forecast part is 12 weekly segments.
    selected = {"ref":target, "mean":paths["B20"], "sine":paths["sine"]}
    values = {key:normalize(arr)[49:] for key,arr in selected.items()}
    top = int(np.floor(min(a.min() for a in values.values())*48))-3
    bottom = int(np.ceil(max(a.max() for a in values.values())*48))+4
    nodes = 2+np.arange(13)*28
    cases = {}
    for key,a in values.items():
        mask = raster(np.arange(nodes[-1]+3),nodes,48*a,top,bottom,1.5)[::-1]
        artifact(root,"wk-"+key,mask)
        if key=="ref":
            ref=mask
        else:
            cases[key]=dict(png=dict(changed=int((ref^mask).sum())))
    return [dict(year="wk",cases=cases)]


def audit(root):
    dates,target = measured(root)
    p = pd.read_csv(root/"kospi_cycle/prices/KS11-long.csv",parse_dates=["date"],index_col="date").close
    assert p.index.is_monotonic_increasing and p.index.is_unique
    assert ext.LAST_KNOWN in p.index
    paths = forecast(p)
    old = json.loads(Path(__file__).with_name("extrapolate-results.json").read_text())["methods"]
    for key in ("B5","B10","B15","B20","sine"):
        np.testing.assert_allclose(paths[key][50:],old["A-K" if key=="sine" else key]["P"],atol=1e-7)
    def entry(a):
        return dict(line=normalize(a).round(7).tolist(),**score(a,target))
    models = {k:entry(a) for k,a in paths.items()}
    result = dict(dates=dates,observed=normalize(target).round(7).tolist(),models=models,
                  flat=round(float(np.mean(normalize(target)[50:]**2)**.5),5))
    shifts = {}
    for j in range(-26,26):
        fits = {k:score(a,target) for k,a in averages(windows(p,j)).items()}
        shifts[j] = dict(best=min(r["rmse"] for r in fits.values()),
                         mean=fits["B20"]["rmse"],hits=fits["B20"]["direction"])
    result["shift"] = shifts
    w = windows(p)
    result["omit"] = {y:score(np.delete(w,i,axis=0).mean(axis=0),target) for i,y in enumerate(YEARS)}
    print("flat",result["flat"])
    for k,v in models.items():
        print(k,{q:n for q,n in v.items() if q!="line"})
    print("shift",*[shifts[k] for k in (-1,0,1)])
    print("other shifts as good",sum(v["best"]<=shifts[0]["best"] for k,v in shifts.items() if k))
    for key in ("direction","rmse","gap"):
        a = [v[key] for v in result["omit"].values()]
        print("omit", key, min(a),max(a),sum(n>=10 for n in a))
    return result,masks(root,target,paths)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("--check",action="store_true")
    cli.add_argument("--rea",action="store_true")
    args=cli.parse_args()
    obj,screens=audit(args.root)
    files={ROOT/"weekly-audit-data.js":"const weeklyAudit="+json.dumps(obj,allow_nan=False,separators=(",",":"))+";\n"}
    if args.rea:
        files[Path(__file__).with_name("weekly-rea.json")]=json.dumps(proof_masks(args.root,screens,""),indent=2)+"\n"
    for path,body in files.items():
        if args.check:
            assert path.read_text(encoding="utf8")==body
        else:
            path.write_text(body,encoding="utf8")
