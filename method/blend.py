"""Audit the 3-way Intermarket Composite visible only while the TS window is lowered."""
import argparse
import hashlib
import json
from pathlib import Path
import cv2
import numpy as np
from autoc import ROOT, scores, correlation, artifact, archive
from autoc_line import HASH
from lags import proof_masks

# Three pans of ONE output. Anchors read from the vertical cut line.
FRAMES = [(356,711),(357,755),(359,803)]


def formulas(prices, anchor, history, r):
    rel = prices/anchor
    scale = np.mean(history,axis=0)
    w = np.maximum(r,0)
    assert w.sum()>0
    return dict(equal=100*rel.mean(1),
                mean=100*(prices/scale).mean(1)/(anchor/scale).mean(),
                geometric=100*np.exp(np.log(rel).mean(1)),
                correlation=100*(rel@w)/w.sum(),
                raw=100*prices.sum(1)/anchor.sum())


def fit(series, y, left):
    # Fit just two display parameters, without ever reading the right target.
    m,b = np.polyfit(series[left],y[left],1)
    assert abs(m)>1.e-12
    return series*m+b


def upper(prices,y):
    # Projection of centered 5-slot differences onto the span of 3 fixed analogs.
    z = prices[5:]-prices[:-5]
    z -= z.mean(0)
    b = np.array(y[5:])-np.array(y[:-5])
    b = b-b.mean()
    predicted = z@np.linalg.lstsq(z,b,rcond=None)[0]
    return float(np.linalg.norm(predicted)/np.linalg.norm(b))


def axis(frame,days,anchor):
    # Recover x from the black observed OHLC bars, independently of the red line.
    height = (frame[145:580].max(axis=2)<100).sum(0)
    x = np.flatnonzero((height>=4)&(height<160))
    x = x[(x>=145)&(x<anchor)]
    d = days-days[-1]
    d = d[(d<0)&(d>(160-anchor)/2.37)]
    origins, scales = np.meshgrid(anchor+np.arange(-20,20)/10, np.arange(4710,4770)/2000)
    approx = origins[...,None]+scales[...,None]*d
    ix = np.searchsorted(x,approx).clip(1,len(x)-1)
    distance = np.minimum(abs(approx-x[ix]),abs(approx-x[ix-1]))
    best = np.unravel_index(np.minimum(distance,1.5).sum(2).argmin(),origins.shape)
    assert np.median(distance[best])<.5
    return float(origins[best]),float(scales[best])


def trace(frame, x, threshold):
    b,g,r = cv2.split(frame[140:586,x].astype(np.int16))
    mask = (r>165)&(r-np.maximum(b,g)>threshold)
    y = np.array([140+np.median(np.flatnonzero(c)) if c.any() else np.nan for c in mask.T])
    return y, mask


def measure(y, model, right):
    valid = right & np.isfinite(y)
    diff = valid[5:]&valid[:-5]
    e = model[valid]-y[valid]
    return dict(n=int(valid.sum()), mae=float(abs(e).mean()), rmse=float(np.sqrt(np.mean(e**2))),
                level=float(correlation(model[valid],y[valid])),
                five=float(correlation((model[5:]-model[:-5])[diff],(y[5:]-y[:-5])[diff])))


def analyze(root, frame, sec, anchor, days, price, lags, r):
    origin,scale = axis(frame,days,anchor)
    x = np.arange(145,1076)
    cut = days[-1]
    def prices(d):
        dates = np.asarray(d)[:,None]-lags
        assert dates.min()>=days[0] and dates.max()<=cut
        return np.interp(dates,days,price)
    base = prices([cut])[0]
    old = prices(days[-252:])
    y,mask = trace(frame,x,90)
    left = np.isfinite(y)&(x<anchor-2)
    right = x>anchor+2
    t = cut+(x-origin)/scale
    a = prices(t)
    assert len(a)==len(y)
    cases = {}
    artifact(root,f"{sec}-mixref",mask[:,right])
    for name,u in formulas(a,base,old,r).items():
        model = fit(u,y,left)
        assert model[0]>model[-1]
        obj = measure(y,model,right)
        other = np.abs(np.arange(140,586)[:,None]-model[right])<=1
        artifact(root,f"{sec}-mix{name}",other)
        obj["png"] = dict(changed=int((mask[:,right]^other).sum()))
        obj["line"] = model[right].round(3).tolist()
        obj["sensitivity"] = []
        for threshold in [70,120]:
            alt,_ = trace(frame,x,threshold)
            alt_model = fit(u,alt,np.isfinite(alt)&(x<anchor-2))
            obj["sensitivity"].append(round(measure(alt,alt_model,right)["rmse"],4))
        cases[name] = obj
    # Display-only diagnostics, never passed to the generator.
    z = a[left]/base
    coeff = np.linalg.lstsq(np.c_[z,np.ones(len(z))], y[left],rcond=None)[0][:3]
    weights = coeff/coeff.sum()
    cond = np.linalg.cond((z-z.mean(0))/z.std(0))
    rng = np.random.default_rng(sec)
    draws = []
    for _ in range(500):
        indices = (rng.integers(0,len(z),size=(len(z)//24+1,1))+np.arange(24))%len(z)
        ids = indices.ravel()[:len(z)]
        w = np.linalg.lstsq(np.c_[z[ids], np.ones(len(ids))],y[left][ids],rcond=None)[0][:3]
        draws.append(w/w.sum())
    return dict(year=sec, origin=origin, scale=scale, first=int(x[right][0]), train=int(left.sum()),
                measured=[float(v) if np.isfinite(v) else None for v in y[right]],
                free=weights.round(5).tolist(), condition=round(float(cond),4),
                range=np.percentile(draws,[2.5,97.5],axis=0).round(5).tolist(),cases=cases)


def annual(root):
    refs = {a["year"]:a["values"] for a in archive("trace-data.js")}
    out = []
    for a in archive("axis-data.js"):
        year = a["year"]
        raw = json.loads((root/f"autoc-{year}.json").read_text())
        days, log = np.array(raw["past"]).T
        cut = int(np.datetime64(a["cut"]).astype(int))
        t = np.array(a["dates"],dtype="datetime64[D]").astype(int)
        t = t[t<=cut+365]
        y = np.array(refs[year][:len(t)],float)
        for name, pair in raw["runs"].items():
            inputs = pair["primary"]["inputs"]
            lags = np.array([v["lag"] for v in inputs])
            r = np.array([v["r"] for v in inputs])
            def prices(ds):
                targets = np.asarray(ds)[:,None]-lags
                assert days[-1]<=cut and targets.max()<=cut
                return np.interp(targets,days,np.exp(log))
            mat = prices(t)
            choices = formulas(mat,prices([cut])[0],prices(days[-252:]),r)
            corr = {k:float(correlation(v[5:]-v[:-5],y[5:]-y[:-5])) for k,v in choices.items()}
            out.append(dict(year=year,mode=name,corr=corr,bound=upper(mat,y)))
    return out


def run(root):
    filename = root/"oct8.mp4"
    assert hashlib.sha256(filename.read_bytes()).hexdigest()==HASH
    video = cv2.VideoCapture(str(filename))
    assert video.get(cv2.CAP_PROP_FPS)==30
    js = json.loads((root/"auto-spx.json").read_text())["chart"]["result"][0]
    days = np.asarray(js["timestamp"])//86400
    price = np.array(js["indicators"]["quote"][0]["close"],float)
    good = np.isfinite(price)&(days<=int(np.datetime64("2024-10-07").astype(int)))
    days,price = days[good],price[good]
    assert days[-1]==int(np.datetime64("2024-10-07").astype(int))
    lags = np.floor(np.arange(1,74)*365.25+.5).astype(int)
    r = scores(days,price,252,lags)
    top = np.argsort(-r)[:3]
    assert list(lags[top])==[2557,11323,12053]
    screens = []
    for sec,anchor in FRAMES:
        video.set(cv2.CAP_PROP_POS_FRAMES,sec*30)
        ok, frame = video.read()
        assert ok and frame.shape[:2]==(720,1280)
        row = analyze(root,frame,sec,anchor,days,price,lags[top],r[top])
        screens.append(row)
        print(sec,row["origin"],row["scale"],row["free"],row["range"],row["condition"])
        for name,c in row["cases"].items():
            print(name,c["n"],*(round(c[k],4) for k in ["rmse","mae","level","five"]),c["sensitivity"])
    video.release()
    dow = annual(root)
    for a in dow:
        print(a["year"], a["mode"],*[round(v,4) for v in a["corr"].values()],round(a["bound"],4))
    return dict(screens=screens,dow=dow)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("--check",action="store_true")
    parser.add_argument("--rea",action="store_true")
    args = parser.parse_args()
    data = run(args.root)
    files = {ROOT/"blend-data.js":"const blendData="+json.dumps(data,separators=(",",":"),allow_nan=False)+";\n"}
    if args.rea:
        evidence = proof_masks(args.root,data["screens"],"mix","mixref")
        files[ROOT/"method"/"blend-rea.json"] = json.dumps(evidence,indent=2)+"\n"
    for path,body in files.items():
        if args.check:
            assert body==path.read_text(encoding="utf8")
        else:
            path.write_text(body,encoding="utf8")
