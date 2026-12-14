"""Test intermediate rounding, including uncertainty at each rounding boundary."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.optimize import linprog
from scipy.sparse import bmat, csr_matrix, eye
from amplitude import UNIT, transforms
from lags import ROOT, YEARS, WINDOWS, archive, levels, design, minimax, assess, compare_png, proof_masks

STAGES = ("last","change","height","step")
RESOLUTIONS = (1,10,100)  # units per normalized point


def rounded(raw,width):
    # Exact floor(x+1/2), including for negative ties.
    return (raw+width//2)//width


def pipeline(moves,k,stage,factor):
    # Return integer column numerators, denominator, and the uncertain branches.
    curve = design(moves,k)
    if stage=="last":
        return curve,k*UNIT,[]
    if stage=="step":
        return np.diff(curve,axis=1),k*UNIT,[]
    prior = stage=="change"
    raw = moves if prior else curve
    width = (UNIT//factor)*(1 if prior else k)
    eps = 6*(1 if prior else k)
    centers = rounded(raw,width)
    x = design(centers,k) if prior else centers
    # Each branch is the alternative minus the nominal, in numerator units.
    # For earlier rounding, one changed input enters several overlapping averages.
    delta = raw%width-width//2
    branches = []
    times = np.arange(x.shape[1])
    for j,t in zip(*np.where(abs(delta)<=eps),strict=True):
        if prior:
            # An input at t enters slopes at slots t-19 through t-19+k-1.
            lo,hi = max(1,t-19),t-19+k-1
            if hi<lo:
                continue
            effect = np.maximum(0,np.minimum(times,hi)-lo+1)
        else:
            effect = (times==t).astype(np.int64)
        branches.append((int(j),effect if delta[j,t]<0 else -effect))
    return x,(k if prior else 1)*factor,branches


def certify(spec,y,stage,intercept=True):
    x,denom,branches = spec
    if stage=="step":
        y = np.diff(y)
    n,m = len(y),len(x)
    assert x.shape==(m,n)
    # q = q+ - q-. The slack h_i pays for the worst choice at threshold i.
    # For step rounding the rolling sum telescopes to two level endpoints.
    epsilon = 6 if stage=="step" else 0
    margin = (epsilon/denom)+1e-5
    b = len(branches)
    links = csr_matrix((np.ones(b),([j for j,_ in branches],np.arange(b))),shape=(m,b))
    effect = csr_matrix(np.array([d for _,d in branches],dtype=float).reshape(b,n)/denom)
    mat = csr_matrix(x/denom)
    one = csr_matrix(np.ones((1,n)))
    ub = bmat([[mat,-mat,links],[effect,-effect,-eye(b)],[one,one,None]],format="csr")
    eq = np.r_[np.ones(n),-np.ones(n),np.zeros(b)][None,:] if intercept else None
    dual = linprog(np.r_[-y,y,np.zeros(b)],A_ub=ub,b_ub=np.r_[-np.full(m,margin),np.zeros(b),1.],
                   A_eq=eq,b_eq=[0.] if intercept else None,method="highs")
    assert dual.success,dual.message
    q = np.rint((dual.x[:n]-dual.x[n:2*n])*10**11).astype(np.int64)
    if intercept:
        q[-1] -= q.sum()
    norm = int(abs(q).sum())
    budget = [sum(int(a)*int(v) for a,v in zip(row,q,strict=True))+epsilon*norm for row in x]
    for j,d in branches:
        budget[j] += max(0,int(d@q))
    assert norm>0 and max(budget)<=0,(stage,max(budget))
    return dict(num=int(y@q),den=norm,q=q.tolist(),branches=b)


def render(spec,stage,w,offset):
    x,denom,_ = spec
    # Use the same decimal precision as the previous displayed controls.
    if stage!="step":
        latent = np.round(w@(x/denom)+offset,8)
        return np.floor(latent+.5).astype(np.int64)
    # Round the initial level once. The offset is not a daily drift.
    latent = np.round(w@(x/denom),8)
    return np.r_[int(np.floor(offset+.5)),np.floor(latent+.5).astype(np.int64)].cumsum()


def refit(spec,y,stage):
    x,denom,_ = spec
    if stage!="step":
        w,a,_,_ = minimax(x/denom,y)
        return w,a
    target = np.diff(y)
    mat = x.T/denom
    lp = linprog(np.r_[np.zeros(len(x)),1.],
                 A_ub=np.c_[np.vstack((mat,-mat)),-np.ones(2*len(target))],
                 b_ub=np.r_[target,-target],method="highs")
    assert lp.success,lp.message
    return lp.x[:-1],float(y[0])


def controls():
    # Boundary cases and positive controls with known, exactly feasible weights.
    assert rounded(np.array([-15000,-5000,5000,15000]),10000).tolist()==[-1,0,1,2]
    rng = np.random.default_rng(503)
    center = rng.integers(-16000,16000,(6,100))
    center[:,25:28] = [4999,-5000,5001]
    perturb = rng.integers(-3,4,(6,101))
    for stage in STAGES[1:]:
        spec = pipeline(center,5,stage,1)
        shifted = pipeline(center+np.diff(perturb,axis=1),5,stage,1)
        path = render(shifted,stage,np.array([.25,.5,1.,.75,0.,1.5]),0.)
        c = certify(spec,path,stage,stage!="step")
        assert 2*c["num"]<=c["den"]


def run(root,check):
    axes = {a["year"]:a for a in archive("axis-data.js")}
    inputs = {y:transforms(levels(axes[y]))["price"] for y in YEARS}
    if check:
        controls()
        for y in YEARS:
            assert np.array_equal(inputs[y],transforms(levels(axes[y],truncate=True))["price"])
    # Only dates and historical prices are needed to generate these averages.
    fixed = {}
    for year,x in inputs.items():
        fixed[year] = {s:render(pipeline(x,5,s,1),s,np.ones(len(x))/len(x),0) for s in STAGES}
    refs = {r["year"]:r for r in archive("trace-data.js")}
    previous = {r["year"]:r for r in archive("amplitude-data.js")}
    alt = {r["year"]:r["alternate"] for r in json.loads((ROOT/"method/rounding-proof.json").read_text())}
    proofs,screens = [],[]
    for year,x in inputs.items():
        target = np.array(refs[year]["values"])
        stop = len(target)//2+1
        other = target.copy()
        for i,h in alt[year]:
            other[i] = h
        for k in WINDOWS:
            for s in STAGES[1:]:
                for f in (RESOLUTIONS if s!="step" else [1]):
                    spec = pipeline(x,k,s,f)
                    for bias in ([False,True] if s=="step" else [True]):
                        cert = certify(spec,target,s,bias)
                        v = np.diff(other) if s=="step" else other
                        cert["altNum"] = int(v@cert["q"])
                        proofs.append(dict(year=year,k=k,stage=s,factor=f,bias=bias,**cert))
                        print(year,k,s,f,bias,cert["branches"],round(cert["num"]/cert["den"],5),flush=True)
        old = previous[year]["cases"]["priceselected"]
        control = refit((design(x,5)[:,:stop],5*UNIT,[]),target[:stop],"last")
        assert np.allclose(control[0],old["weights"]) and abs(control[1]-old["offset"])<1e-6
        cases = {}
        for s in STAGES:
            spec = pipeline(x,5,s,1)
            head = (spec[0][:,:stop-int(s=="step")],spec[1],[])
            w,a = refit(head,target[:stop],s)
            paths = dict(locked=render(spec,s,np.array(old["weights"]),old["offset"]),
                         fixed=fixed[year][s],refit=render(spec,s,w,a))
            if s=="last":
                assert np.array_equal(paths["locked"],np.floor(np.array(old["path"])+.5))
                assert np.array_equal(paths["locked"],paths["refit"])
            if check:
                changed = target.copy()
                changed[stop:] += 999
                w2,a2 = refit(head,changed[:stop],s)
                assert np.array_equal(render(spec,s,w2,a2),paths["refit"])
            for mode,path in paths.items():
                obj = dict(path=path.tolist(),**assess(path,target,stop))
                obj["equal"] = int(np.sum(path[stop:]==target[stop:]))
                if mode=="refit":
                    obj.update(weights=w.tolist(),offset=a)
                if mode=="locked":
                    obj["png"] = compare_png(root,refs[year],path,True,"stage"+s+mode)
                cases[s+mode] = obj
                print(year,s,mode,round(obj["mae"],3),obj["hits"],obj["equal"],flush=True)
        screens.append(dict(year=year,stop=stop,cases=cases))
    return proofs,screens


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("--check",action="store_true")
    cli.add_argument("--rea",action="store_true")
    args = cli.parse_args()
    checks,screens = run(args.root,args.check)
    files = {ROOT/"stages-data.js":"const stagesData="+json.dumps(screens,separators=(",",":"),allow_nan=False)+";\n",
             ROOT/"method"/"stages-proof.json":json.dumps(checks,separators=(",",":"),allow_nan=False)+"\n"}
    if args.rea:
        files[ROOT/"method"/"stages-rea.json"] = json.dumps(proof_masks(args.root,screens,"stage"),indent=2)+"\n"
    for dest,body in files.items():
        if args.check:
            assert dest.read_text(encoding="utf8")==body
        else:
            dest.write_text(body,encoding="utf8")
