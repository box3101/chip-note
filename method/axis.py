"""Date calibration of published charts. Only the comparison stage reads screenshots."""
import argparse
import json
from datetime import date, timedelta, datetime, timezone
from pathlib import Path

import numpy as np
from annual import pixels
from analog import SOURCES, ROOT, archive, comparison, target, T
from trace import artifact, columns, raster

# Full-day closures from NYSE Group. Early closes retain a slot.
HOLIDAYS = {
    2023: "0102 0116 0220 0407 0529 0619 0704 0904 1123 1225",
    2026: "0101 0119 0216 0403 0525 0619 0703 0907 1126 1225",
    2024: "0101", 2027: "0101",
}


def timeline(y, mode):
    start = date(y,1,1)
    for i in range(380):
        d = start + timedelta(days=i)
        if mode=="calendar":
            yield d
        elif d.weekday()<5:
            closed = d.strftime("%m%d") in HOLIDAYS[d.year].split()
            if not closed or mode=="weekdays" or (mode=="tail" and d>=date(y,12,1)):
                yield d


def mids(root):
    s = json.loads((root/"year-DJI.json").read_text(encoding="utf8"))["chart"]["result"][0]
    assert s["meta"]["symbol"]=="^DJI"
    quotes = s["indicators"]["quote"][0]
    return {datetime.fromtimestamp(t,timezone.utc).date():(a+b)/2
            for t,a,b in zip(s["timestamp"],quotes["high"],quotes["low"],strict=True) if a and b}


def calibrate(y, bars, quote, mode):
    _,start,end,n,_,_,_,ticks = SOURCES[y]
    pitch = (end-start)/n
    dates = list(timeline(y,mode))
    dx = (ticks[-1]-ticks[0])/365 if mode=="calendar" else pitch
    slots = [next(i for i,d in enumerate(dates) if d>=date(y+(j==12),j%12+1,1)) for j in range(13)]
    errors = np.array(ticks)-ticks[0]-dx*np.array(slots)
    days = [d for d in timeline(y,"sessions") if d in quote and d<=date(y,11,30)]
    assert all(d in quote for d in timeline(y,"sessions") if d<=date(y,11,30))
    # Compare consecutive open days within each half. No missing-bar interpolation.
    def score(first,shift):
        ds = [d for d in days if (d.month<=6)==first]
        actual = np.diff([quote[d] for d in ds])
        observed = []
        for d in ds:
            col = round(ticks[0]+dx*dates.index(d)+pitch*shift)
            dark = np.flatnonzero(bars[:,col])
            observed.append(-float(np.median(dark)) if len(dark)>=3 else np.nan)
        delta = np.diff(observed)
        ok = np.isfinite(delta)
        return [round(float(np.corrcoef(actual[ok],delta[ok])[0,1]),5),int(ok.sum())]
    shifts = list(range(-2,3))
    train = [score(True,k) for k in shifts]
    shift = shifts[np.argmax([v[0] for v in train])]
    return dict(mode=mode,months=np.diff(slots).tolist(),errors=errors.round(4).tolist(),
                rmse=round(float(np.mean(errors[1:12]**2)**.5),5),shift=shift,train=train,
                test=score(False,shift),zero=score(False,0))


def measure(root,y):
    name,_,_,_,top,bottom,_,_ = SOURCES[y]
    r,g,b = pixels(root,name)
    black = (np.maximum(np.maximum(r,g),b)<90)[top:bottom]
    # Suppress isolated dots on the black grid and retain vertical strokes.
    mask = np.zeros_like(black)
    mask[1:-1] = black[1:-1]&black[:-2]&black[2:]
    quote = mids(root)
    return [calibrate(y,mask,quote,k) for k in ("calendar","weekdays","sessions")]

def span(y,mode):
    _,start,end,n,_,_,_,ticks = SOURCES[y]
    dx = (end-start)/n
    first = round((start-ticks[0])/dx)
    assert abs(ticks[0]+first*dx-start)<0.1
    dates = list(timeline(y,mode))[first:first+n+1]
    assert len(dates)==n+1
    return [d.isoformat() for d in dates]


def dated_mask(root,row,path,tag):
    year = row["year"]
    _,start,end,_,top,bottom,radius,_ = SOURCES[year]
    x,_,mask = columns(root,year,100)
    nodes = np.linspace(start,end,len(path))
    candidate = raster(x,nodes,row["zero"]-row["pitch"]*path,top,bottom,radius)
    artifact(root,f"{year}-ref",mask)
    artifact(root,f"{year}-{tag}",candidate)
    return dict(changed=int((mask^candidate).sum()),union=int((mask|candidate).sum()))


def evaluate(root,row,points,dates,key,tag):
    v = np.array([points[d][key] for d in dates])
    line = 100*np.log(v/v[0])
    uniform = np.interp(T,np.linspace(0,1,len(line)),line)
    result = comparison(uniform,target(row))
    png = dated_mask(root,row,line,tag) if tag else None
    return dict(five=round(result["five"],6),hits=len(result["pairs"]),count=len(result["reference"]),
                generated=len(result["generated"]),path=line.round(7).tolist() if tag else None,png=png)


def run(root,row):
    year = row["year"]
    price = json.loads((root/f"price-only-{year}.json").read_text(encoding="utf8"))
    assert price["date"]==f"{year-1}-12-11" and all(a["end"]<=price["date"] for a in price["inputs"])
    points = {p["date"]:p for p in price["points"]}
    grid = measure(root,year)
    match = min(grid,key=lambda a:a["rmse"])
    assert match["mode"] in ("weekdays","sessions") and match["shift"]==0
    assert match["rmse"]<1 and match["test"][0]>.9
    dates = span(year,match["mode"])
    alt = span(year,"tail") if abs(match["errors"][-1])>1 else None
    old = [d for d in points if d.startswith(str(year))]
    cases = {}
    for key,tag in [("value","axisW"),("equal","axisE")]:
        cases[key] = dict(before=evaluate(root,row,points,old,key,None),
                          after=evaluate(root,row,points,dates,key,tag))
        if alt:
            cases[key]["tail"] = evaluate(root,row,points,alt,key,None)
        print(year,key,dates[0],dates[-1],[(k,v["five"],v["hits"],v["count"],v["png"]) for k,v in cases[key].items()])
    uncertain = next((i for i,d in enumerate(dates) if alt and alt[i]!=d),None)
    return dict(year=year,cut=price["date"],mode=match["mode"],grid=grid,dates=dates,
                uncertain=uncertain,alternative=alt[uncertain:] if alt else None,cases=cases)


def evidence(root,rows):
    ids = {}
    for row in rows:
        year = row["year"]
        for key,tag in [("value","axisW"),("equal","axisE")]:
            name = f"nc-{year}-{tag}"
            check = json.loads((root/(name+"-rea.json")).read_text(encoding="utf-8-sig"))
            hashes = {}
            for side,item in (("before","ref"),("after",tag)):
                digest = json.loads((root/f"nc-{year}-{item}.json").read_text())["sha256"]
                assert digest==check["parameters"][side+"_artifact_sha256"]
                hashes[side] = digest
            count = check["normalized_result"]["changed_pixels"]
            assert count==row["cases"][key]["after"]["png"]["changed"]
            ids[name] = dict(id=check["evidence_id"],changed=count,**hashes)
    return ids


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("--check",action="store_true")
    cli.add_argument("--rea",action="store_true")
    args = cli.parse_args()
    rows = [run(args.root,r) for r in archive("trace-data.js")]
    files = {ROOT/"axis-data.js":"const axisData="+json.dumps(rows,separators=(",",":"),allow_nan=False)+";\n"}
    if args.rea:
        files[ROOT/"method"/"axis-rea.json"] = json.dumps(evidence(args.root,rows),indent=2)+"\n"
    for dest,body in files.items():
        if args.check:
            assert dest.read_text(encoding="utf8")==body
        else:
            dest.write_text(body,encoding="utf8")
