"""Can actual move sizes recover the published, quantized graphs?"""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.optimize import linprog
from lags import (ROOT, YEARS, WINDOWS, COMMON, levels, design, assess, replay,
                  proof_masks, compare_png, archive)

KINDS = ("log","price")
# Units per percentage point, not the scale of the original chart.
UNIT = 10_000


def transforms(history):
    relative = np.exp((history-history[:,20:21])/1e6)
    # A log difference has storage error <= 1e-6. The additional rounding of
    # the ratio to integer millionths contributes another 0.5 millionth.
    assert relative.max()<2.49
    return {"log":np.diff(history,axis=1),
            "price":np.diff(np.rint(relative*1e6).astype(np.int64),axis=1)}


def certificate(parts,k,kind,drift=False):
    # Rows are k times smoothed, cumulative moves, in integer millionths.
    x = np.hstack([a for a,y in parts])
    target = np.concatenate([y for a,y in parts])
    size,n = x.shape
    groups = np.repeat(np.eye(len(parts)),[len(y) for a,y in parts],axis=0)
    if drift:
        assert len(parts)==1
        groups = np.column_stack((groups,np.arange(n)))
    basis = x/(k*UNIT)
    mat = np.column_stack([basis.T,groups])
    fit = linprog(np.r_[np.zeros(mat.shape[1]),1],
                  A_ub=np.c_[np.vstack([mat,-mat]),-np.ones(2*n)],b_ub=np.r_[target,-target],
                  bounds=[(0,None)]*size+[(None,None)]*groups.shape[1]+[(0,None)],method="highs")
    assert fit.success,fit.message
    upper = float(np.max(np.abs(mat@fit.x[:-1]-target)))
    radius = np.full(size,3,dtype=np.int64)
    if kind!="price":
        radius[:size if kind=="log" else size//2] = 1
    # Each group's multiplier sums to zero, removing the uncertain anchor.
    dual = linprog(np.r_[-target,target],A_ub=np.vstack([np.c_[basis,-basis],np.ones(2*n)]),
                   b_ub=np.r_[-(radius+.1)/UNIT,1.],A_eq=np.c_[groups.T,-groups.T],
                   b_eq=np.zeros(groups.shape[1]),method="highs")
    assert dual.success,dual.message
    q = np.rint((dual.x[:n]-dual.x[n:])*10**11).astype(np.int64)
    for group in groups.T[:len(parts)]:
        ids = np.flatnonzero(group)
        q[ids[-1]] -= q[ids].sum()
    if drift:
        whole,tail = divmod(int(np.arange(n)@q),n-1)
        q[0] += whole+tail
        q[-1] -= whole
        q[1] -= tail
    den = int(abs(q).sum())
    num = int(q@target)
    assert den>0 and np.all(groups.T@q==0)
    for a,r in zip(x,radius,strict=True):
        assert sum(int(v)*int(w) for v,w in zip(a,q,strict=True)) + int(r)*k*den<=0
    assert num/den<=upper+1.e-7
    return dict(num=num,den=den,q=q.tolist(),upper=upper,
                weights=fit.x[:size].tolist(),offsets=fit.x[size:-1].tolist())


def material(year,kind,values,k,shared):
    limit = COMMON if shared else year-1917
    modes = KINDS if kind=="both" else [kind]
    return np.vstack([design(values[year][mode][:limit],k) for mode in modes])


def run(root,check):
    axes = {a["year"]:a for a in archive("axis-data.js")}
    values = {y:transforms(levels(axes[y])) for y in YEARS}
    if check:
        for y in YEARS:
            assert np.array_equal(levels(axes[y]),levels(axes[y],truncate=True))
    # Freeze uncalibrated equal averages before loading the target heights.
    direct = {(y,m):np.round(material(y,m,values,5,False).mean(axis=0)/(5*UNIT),8)
              for y in YEARS for m in KINDS}
    rows = {r["year"]:r for r in archive("trace-data.js")}
    targets = {y:np.array(rows[y]["values"]) for y in YEARS}
    alt = {y:v.copy() for y,v in targets.items()}
    for r in json.loads((ROOT/"method/rounding-proof.json").read_text()):
        for i,v in r["alternate"]:
            alt[r["year"]][i] = v
    proofs = []
    transfer = {}
    for kind in (*KINDS,"both"):
        for k in WINDOWS:
            tests = {}
            for name,years in (("2023",[2023]),("2026",[2026]),("joint",YEARS)):
                parts = [(material(y,kind,values,k,name=="joint"),targets[y]) for y in years]
                cert = certificate(parts,k,kind)
                cert["altNum"] = int(np.concatenate([alt[y] for y in years])@cert["q"])
                tests[name] = cert
            if k==5:
                transfer[kind] = np.array(tests["2023"]["weights"])
            print(kind,k,[(round(t["num"]/t["den"],5),round(t["upper"],5)) for t in tests.values()],flush=True)
            proofs.append(dict(kind=kind,k=k,tests=tests))
    screens = []
    for year in YEARS:
        y = targets[year]
        stop = len(y)//2+1
        cases = {}
        for kind in KINDS:
            x = material(year,kind,values,5,False)/(5*UNIT)
            prior = transfer[kind] if year==2026 else None
            models = replay(x,y,prior)
            if check:
                altered = y.copy()
                altered[stop:] += 999
                other = replay(x,altered,prior)
                assert all(m["path"]==other[key]["path"] and m["weights"]==other[key]["weights"]
                           for key,m in models.items())
            fixed = direct[year,kind]
            models["direct"] = dict(path=fixed.tolist(),offset=0,
                                    weights=[1/len(x)]*len(x),**assess(fixed,y,stop))
            del models["flat"]
            for key,model in models.items():
                label = kind+key
                if key in ("selected","direct"):
                    path = np.floor(np.array(model["path"])+.5)
                    model["png"] = compare_png(root,rows[year],path,True,"amp"+label)
                cases[label] = model
                print(year,label,round(model["mae"],4),round(model["peak"],3),model["hits"],
                      round(model["corr"] or 0,4),flush=True)
        screens.append(dict(year=year,stop=stop,cases=cases))
    return proofs,screens


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("--check",action="store_true")
    cli.add_argument("--rea",action="store_true")
    args = cli.parse_args()
    checks,screens = run(args.root,args.check)
    files = {ROOT/"amplitude-data.js":"const amplitudeData="+json.dumps(screens,separators=(",",":"),allow_nan=False)+";\n",
             ROOT/"method"/"amplitude-proof.json":json.dumps(checks,separators=(",",":"),allow_nan=False)+"\n"}
    if args.rea:
        files[ROOT/"method"/"amplitude-rea.json"] = json.dumps(proof_masks(args.root,screens,"amp"),indent=2)+"\n"
    for dest,body in files.items():
        if args.check:
            assert dest.read_text(encoding="utf8")==body
        else:
            dest.write_text(body,encoding="utf8")
