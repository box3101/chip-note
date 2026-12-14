"""Test fixed nonnegative weights on the recovered calendar. Research only."""
import argparse
import json
from datetime import date, timedelta
from pathlib import Path
import numpy as np
from scipy.optimize import linprog
from analog import ROOT, archive, compare_png
from mixture import minimax

YEARS = (2023,2026)
WINDOWS = (5,10,20)
COMMON = 106
EPOCH = date(1970,1,1)


def history():
    raw = archive("path-history.js")["DJI"]
    days = np.cumsum(raw["days"])
    prices = np.cumsum(raw["moves"])
    # The frozen history switches sources before the second series starts.
    gap = (ROOT/"method"/"dow-1985-01.csv").read_text().splitlines()[1:]
    extra = [(int((date.fromisoformat(d)-EPOCH).days),round(np.log(float(p)/54.62)*1e6))
             for d,p in (row.split(",") for row in gap)]
    assert all(prices[days==d].item()==v for d,v in (extra[0],extra[-1]))
    i = np.searchsorted(days,extra[1][0])
    days = np.insert(days,i,[d for d,v in extra[1:-1]])
    prices = np.insert(prices,i,[v for d,v in extra[1:-1]])
    assert 0<np.diff(days).min() and np.diff(days).max()<=14
    return days,prices


def levels(axis,offset=0,truncate=False):
    return historical_grid(*history(),axis,offset,truncate)


def historical_grid(days,prices,axis,offset=0,truncate=False,limit=None):
    year = axis["year"]
    cut = (date.fromisoformat(axis["cut"])-EPOCH).days
    if truncate:
        prices = prices[:np.searchsorted(days,cut,side="right")]
        days = days[:len(prices)]
    days,prices = days[days<=cut],prices[days<=cut]
    dates = list(map(date.fromisoformat,axis["dates"]))
    # Extend the chart's slot convention backwards for the initial averages.
    d = dates[0]
    for _ in range(20):
        d -= timedelta(days=1)
        while d.weekday()>=5 or year==2026 and d in (date(2025,12,25),date(2026,1,1)):
            d -= timedelta(days=1)
        dates.insert(0,d)
    def prior(d,lag):
        try:
            old = d.replace(year=d.year-lag)
        except ValueError:
            old = date(d.year-lag,2,28)
        return (old-EPOCH).days+offset
    end=year-1916 if limit is None else limit
    grid = np.array([[prior(t,lag) for t in dates] for lag in range(2,end+1)])
    idx = np.searchsorted(days,grid,side="right")-1
    assert grid.max()<=cut and idx.min()>=0 and (grid-days[idx]).max()<=14
    return prices[idx]


def inputs(axis,offset=0,truncate=False):
    return np.sign(np.diff(levels(axis,offset,truncate),axis=1))


def design(votes,k):
    # Integer numerator of k-slot smoothed cumulative votes, with height zero at slot 0.
    run = np.cumsum(np.pad(votes,((0,0),(1,0))),axis=1)
    slopes = run[:,21:]-run[:,21-k:-k]
    return np.pad(np.cumsum(slopes,axis=1),((0,0),(1,0)))


def solve(blocks,k,drift=False):
    # A separate unrestricted intercept for each chart.
    n = sum(len(y) for x,y in blocks)
    x = np.hstack([x for x,y in blocks])
    y = np.concatenate([y for x,y in blocks])
    groups = np.repeat(np.eye(len(blocks)),[len(v) for _,v in blocks],axis=0)
    if drift:
        assert len(blocks)==1
        groups = np.column_stack((groups,np.arange(n)))
    m = len(x)
    a = np.column_stack((x.T/k,groups))
    obj = np.r_[np.zeros(a.shape[1]),1.]
    primal = linprog(obj,A_ub=np.c_[np.vstack((a,-a)),-np.ones(2*n)],b_ub=np.r_[y,-y],
                     bounds=[(0,None)]*m+[(None,None)]*groups.shape[1]+[(0,None)],method="highs")
    assert primal.success,primal.message
    # Ensure strict slack before integer conversion, then verify each dot product.
    dual = linprog(np.r_[-y,y],A_ub=np.vstack([np.c_[x,-x],np.ones(2*n)]),
                   b_ub=np.r_[-np.full(m,1.e-4 if drift else 1.e-5),1.],
                   A_eq=np.c_[groups.T,-groups.T],b_eq=np.zeros(groups.shape[1]),method="highs")
    assert dual.success,dual.message
    q = np.rint((dual.x[:n]-dual.x[n:])*10**11).astype(np.int64)
    for col in groups.T[:len(blocks)]:
        ids = np.flatnonzero(col)
        q[ids[-1]] -= q[ids].sum()
    if drift:
        slope = int(np.arange(n)@q)
        # Redistribute the residual moment across the two ends, then finish one unit at a time.
        whole,residue = divmod(slope,n-1)
        q[0] += whole+residue
        q[-1] -= whole
        q[1] -= residue
    assert np.all(groups.T@q==0) and (x@q).max()<=0
    den = int(abs(q).sum())
    num = int(q@y)
    upper = float(abs(a@primal.x[:-1]-y).max())
    assert num>0 and -.00001<=upper-num/den<.005
    return dict(num=num,den=den,q=q.tolist(),upper=upper,
                weights=primal.x[:m].tolist(),offsets=primal.x[m:-1].tolist())


def fit(x,y):
    w,b,_,_ = minimax(x,y)
    return w,b


def assess(path,y,stop):
    # The midpoint is known. Do not count its error as a held-out observation.
    tail = path[stop-1:]
    target = y[stop-1:]
    dx = tail[5:]-tail[:-5]
    dy = target[5:]-target[:-5]
    err = abs(tail[1:]-target[1:])
    same = np.sign(np.diff(tail[::5]).round(8))==np.sign(np.diff(target[::5]))
    corr = float(np.corrcoef(dx,dy)[0,1]) if np.ptp(dx)>1.e-8 else None
    return dict(peak=float(err.max()),mae=float(err.mean()),corr=corr,hits=int(same.sum()),
                count=len(same),head=float(abs(path[:stop]-y[:stop]).max()))


def frozen(x,prefix,transfer=None):
    front = x[:,:len(prefix)]
    w,b = fit(front,prefix)
    a,c = fit(front.mean(axis=0,keepdims=True),prefix)
    results = dict(selected=(w,b),equal=(np.full(len(x),a[0]/len(x)),c),
                   flat=(np.zeros(len(x)),float(prefix[-1])))
    if transfer is not None:
        wt = np.pad(transfer,(0,len(x)-len(transfer)))
        diff = prefix-wt@front
        results["transfer"] = wt,float((diff.max()+diff.min())/2)
    return results


def replay(x,target,transfer=None):
    stop = len(target)//2+1
    frozen_models = frozen(x,target[:stop],transfer)
    result = {}
    for name,(w,b) in frozen_models.items():
        path = np.round(w@x+b,8)
        result[name] = dict(weights=w.tolist(),offset=b,path=path.tolist(),**assess(path,target,stop))
    return result


def run(root,check):
    rows = {d["year"]:d for d in archive("trace-data.js")}
    axes = {a["year"]:a for a in archive("axis-data.js")}
    alt = {r["year"]:r["alternate"] for r in json.loads((ROOT/"method/rounding-proof.json").read_text())}
    votes = {y:inputs(axes[y]) for y in YEARS}
    targets = {y:np.array(rows[y]["values"]) for y in YEARS}
    if check:
        for y in YEARS:
            assert np.array_equal(inputs(axes[y],truncate=True),votes[y])
    records = []
    for k in WINDOWS:
        blocks = [(design(votes[y],k),targets[y]) for y in YEARS]
        group = [(x[:COMMON],y) for x,y in blocks]
        # One certificate can also cover differing color thresholds and year-end layouts.
        tests = {}
        for label,parts in [("2023",blocks[:1]),("2026",blocks[1:]),("joint",group)]:
            cert = solve(parts,k)
            tests[label] = cert
            print(k,label,round(cert["num"]/cert["den"],6),round(cert["upper"],6),flush=True)
        cropped = [group[0],(group[1][0][:,:axes[2026]["uncertain"]],targets[2026][:axes[2026]["uncertain"]])]
        tests["cropped"] = solve(cropped,k)
        for label,cert in tests.items():
            which = YEARS if label in ("joint","cropped") else [int(label)]
            updated = []
            for yr in which:
                v = targets[yr].copy()
                for i,h in alt[yr]:
                    v[i] = h
                updated.extend(v)
            cert["altNum"] = int(np.array(updated[:len(cert["q"])])@cert["q"])
        records.append(dict(k=k,tests=tests))
    # Exploratory stress test after the three planned windows: allow arbitrary
    # linear drift and ignore the first 30 slots and the uncertain 2026 tail.
    extended = {}
    for yr in YEARS:
        stop = axes[yr]["uncertain"] or len(targets[yr])
        y = targets[yr][30:stop]
        tests = []
        for k in range(2,31):
            x = design(votes[yr][:,30:],k) if k<=20 else None
            # Slopes ending at slot 31 use only the k most recent differences.
            sums = np.cumsum(np.pad(votes[yr],((0,0),(1,0))),axis=1)
            raw = sums[:,51:20+stop]-sums[:,51-k:20+stop-k]
            local = np.pad(raw.cumsum(axis=1),((0,0),(1,0)))
            if x is not None:
                assert np.array_equal(x[:,:len(y)],local)
            cert = solve([(local,y)],k,True)
            tests.append(dict(k=k,**{p:cert[p] for p in ("num","den","q","upper")}))
        extended[str(yr)] = tests
        print("drift",yr,min((t["num"]/t["den"],t["k"]) for t in tests),flush=True)
    transfer = np.array(records[0]["tests"]["2023"]["weights"])
    screens = []
    for y in YEARS:
        x = design(votes[y],5)/5
        cases = replay(x,targets[y],transfer if y==2026 else None)
        if check:
            modified = targets[y].copy()
            modified[len(modified)//2+1:] += 999
            again = replay(x,modified,transfer if y==2026 else None)
            for name,item in cases.items():
                assert all(item[key]==again[name][key] for key in ("path","weights","offset"))
        for name,item in cases.items():
            print(y,name,round(item["head"],3),round(item["mae"],3),round(item["peak"],3),
                  round(item["corr"] or 0,3),item["hits"],item["count"],sum(t>1e-8 for t in item["weights"]),flush=True)
            if name!="flat":
                line = np.floor(np.array(item["path"])+.5)
                item["png"] = compare_png(root,rows[y],line,True,"lag"+name)
        controls = []
        if y==2026:
            for offset in (-28,-21,-14,-7,7,14,21,28):
                shifted = design(inputs(axes[y],offset),5)/5
                v = replay(shifted,targets[y])["selected"]
                controls.append(dict(offset=offset,mae=v["mae"],corr=v["corr"],hits=v["hits"]))
            print("controls",[(c["offset"],round(c["mae"],2),round(c["corr"],3),c["hits"]) for c in controls])
        screens.append(dict(year=y,stop=len(targets[y])//2+1,cases=cases,controls=controls))
    return dict(planned=records,extended=extended),screens

def proof_masks(root,screens,prefix="lag",reference="ref"):
    result = {}
    for screen in screens:
        year = screen["year"]
        for key,model in screen["cases"].items():
            if "png" not in model:
                continue
            name = f"nc-{year}-{prefix}{key}"
            record = json.loads((root/f"{name}-rea.json").read_text(encoding="utf-8-sig"))
            hashes = {}
            for slot,tag in [("before",reference),("after",prefix+key)]:
                data = json.loads((root/f"nc-{year}-{tag}.json").read_text())
                assert record["parameters"][slot+"_artifact_sha256"]==data["sha256"]
                hashes[slot] = data["sha256"]
            assert record["normalized_result"]["changed_pixels"]==model["png"]["changed"]
            result[name] = dict(id=record["evidence_id"],changed=model["png"]["changed"],**hashes)
    return result


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("--check",action="store_true")
    cli.add_argument("--rea",action="store_true")
    args = cli.parse_args()
    checks,screens = run(args.root,args.check)
    files = {ROOT/"lags-data.js":"const lagsData="+json.dumps(screens,separators=(",",":"),allow_nan=False)+";\n",
             ROOT/"method"/"lags-proof.json":json.dumps(checks,separators=(",",":"),allow_nan=False)+"\n"}
    if args.rea:
        files[ROOT/"method"/"lags-rea.json"] = json.dumps(proof_masks(args.root,screens),indent=2)+"\n"
    for dest,body in files.items():
        if args.check:
            assert dest.read_text(encoding="utf8")==body
        else:
            dest.write_text(body,encoding="utf8")
