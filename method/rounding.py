"""Inverse constraints only. Never used by the price-only generator."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.sparse import diags, eye, hstack, vstack, csr_matrix
from scipy.optimize import linprog, milp, Bounds, LinearConstraint

from analog import ROOT, archive, comparison, target, T, compare_png
from trace import measure


def matrices(n,k):
    # n slopes, n+k-1 unknown votes, n+1 heights
    roll = diags(np.ones((k,n)),np.arange(k),shape=(n,n+k-1),format="csr")
    delta = diags([-1,1],[0,1],shape=(n,n+1),format="csr")
    return roll,delta


def bound(y,k,tight=False):
    radius=.5-.5*int(tight)/k
    n = len(y)-1
    roll,delta = matrices(n,k)
    m = roll.shape[1]
    eq = hstack([roll,-k*delta,csr_matrix((n,1))])
    limits = hstack([vstack([eye(m),-eye(m)]),csr_matrix((2*m,n+1)),-np.ones((2*m,1))])
    r = linprog(np.r_[np.zeros(m+n+1),1],limits,np.zeros(2*m),eq,np.zeros(n),
                bounds=[(None,None)]*m+[(v-radius,v+radius) for v in y]+[(0,None)],method="highs")
    assert r.success
    # Integer certificate over slopes. Valid for any nonzero choice of weights.
    a = np.rint(r.eqlin.marginals*10**10).astype(np.int64)
    w = np.diff(np.r_[0,-a,0])
    norm = int(abs(np.convolve(a,np.ones(k,dtype=np.int64))).sum())
    signal = int(w@y)
    error = int(abs(w).sum())
    num = k*(2*signal-error)+int(tight)*error
    den = 2*norm
    assert den>0 and abs(r.fun-num/den)<.0002,(k,r.fun,num,den)
    # The floor tie rule leaves k possible integer residues, width k-1.
    minimum = (num+den-1)//den
    return dict(k=k,num=num,den=den,ceiling=minimum,
                weights=[[int(i),int(a[i])] for i in np.flatnonzero(a)])


def integer_example(y,k,limit):
    # V is the cumulative vote. A rolling sum of k levels plus one offset
    # yields k times the latent height (before rounding).
    n = len(y)
    roll,_ = matrices(n,k)
    m = roll.shape[1]
    diff = diags([-1,1],[0,1],shape=(m-1,m),format="csr")
    weight = hstack([roll,np.ones((n,1))]).tocsr()
    gap = hstack([diff,csr_matrix((m-1,1))]).tocsr()
    result = milp(np.zeros(m+1),integrality=1,
                  bounds=Bounds(np.r_[0,np.full(m,-np.inf)],np.r_[0,np.full(m,np.inf)]),
                  constraints=[LinearConstraint(weight,k*y,k*y+k-1),LinearConstraint(gap,-limit,limit)],
                  options={"time_limit":30,"node_limit":5000})
    if result.x is not None:
        u = np.rint(result.x).astype(int)
        x,q = np.diff(u[:m]),int(u[:k].sum()+u[m])
        z = np.r_[0,np.cumsum(np.convolve(x,np.ones(k,dtype=int),"valid"))]
        assert np.max(abs(x))<=limit and 0<=q<k and np.array_equal((z+q)//k,y)
        return dict(limit=int(limit),q=q,x=x.tolist())
    raise RuntimeError(f"No verified example at k={k}, lower bound {limit}")

def analyse(y,keys):
    tests = []
    for k in keys:
        lo = bound(y,k)
        tight = bound(y,k,True)
        case = dict(k=k,relaxed=lo,integer=tight)
        if k in (5,10,20):
            case["example"] = integer_example(y,k,tight["ceiling"])
        tests.append(case)
    return tests


def inverse(case):
    k = case["k"]
    x = case["example"]
    sums = np.convolve(x["x"],np.ones(k,dtype=int),"valid")
    return (np.r_[0,np.cumsum(sums)]+x["q"])//k


def run(root,row,axis):
    year = row["year"]
    y = np.array(row["values"])
    tests = analyse(y,range(2,31))
    alt = np.array(measure(root,year,50,False)["values"])
    differences = [[int(i),int(alt[i])] for i in np.flatnonzero(alt!=y)]
    sensitivity = analyse(alt,(5,10,20))
    print(year,differences,[(c["k"],c["integer"]["ceiling"]) for c in sensitivity],flush=True)
    assert all(np.array_equal(inverse(c),y) for c in tests if "example" in c)
    exact = inverse(tests[3])
    masks = {"round5":compare_png(root,row,exact,True,"round5")}
    trial = json.loads((root/f"votes-{year}.json").read_text(encoding="utf8"))
    assert trial["date"]==axis["cut"] and trial["year"]==year
    dates = (np.array(axis["dates"],dtype="datetime64[D]")-np.datetime64(trial["start"])).astype(int)
    paths = {}
    for key,data in trial["paths"].items():
        assert max(data["years"])<=year-2
        v = np.array(data["values"])[dates]
        v -= v[0]
        tag = "vote"+key
        masks[tag] = compare_png(root,row,v,True,tag)
        z = comparison(np.interp(T,np.linspace(0,1,len(v)),v),target(row))
        paths[key] = dict(years=data["years"],path=v.tolist(),five=round(z["five"],7),
                          hits=len(z["pairs"]),count=len(z["reference"]),generated=len(z["generated"]),
                          equal=int((v==y).sum()),peak=int(abs(v-y).max()))
        print(year,key,{k:v for k,v in paths[key].items() if k!="path"},masks[tag],flush=True)
    return dict(year=year,tests=tests,alternate=differences,sensitivity=sensitivity,paths=paths,masks=masks)


def verify(root,rows):
    ids = {}
    for row in rows:
        year = row["year"]
        for tag,mask in row["masks"].items():
            name = f"nc-{year}-{tag}"
            check = json.loads((root/(name+"-rea.json")).read_text(encoding="utf-8-sig"))
            hashes = {}
            for side,item in (("before","ref"),("after",tag)):
                digest = json.loads((root/f"nc-{year}-{item}.json").read_text())["sha256"]
                assert digest==check["parameters"][side+"_artifact_sha256"]
                hashes[side] = digest
            assert check["normalized_result"]["changed_pixels"]==mask["changed"]
            ids[name] = dict(id=check["evidence_id"],changed=mask["changed"],**hashes)
    return ids


def controls():
    # Known signals, with free prehistory and opposite rounding choices on ties.
    rng = np.random.default_rng(714)
    for k in range(2,31):
        x = rng.integers(-3,4,100+k-1)
        z = np.r_[0,np.cumsum(np.convolve(x,np.ones(k,dtype=int),"valid"))]
        for q in ((k-1)//2,k//2):
            y = (z+q)//k
            for tight in (False,True):
                assert bound(y,k,tight)["ceiling"]<=3
        exact_ties = ((z+k//2)//k if k%2 else np.rint(z/k).astype(int))
        assert bound(exact_ties,k)["ceiling"]<=3


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("--check",action="store_true")
    cli.add_argument("--rea",action="store_true")
    args = cli.parse_args()
    if args.check:
        controls()
    axes = {a["year"]:a for a in archive("axis-data.js")}
    rows = [run(args.root,r,axes[r["year"]]) for r in archive("trace-data.js")]
    proofs = json.dumps(rows,separators=(",",":"),allow_nan=False)
    public = [dict(year=r["year"],paths=r["paths"],
                   examples={c["k"]:c["example"] for c in r["tests"] if "example" in c}) for r in rows]
    files = {ROOT/"rounding-data.js":"const roundingData="+json.dumps(public,separators=(",",":"))+";\n",
             ROOT/"method"/"rounding-proof.json":proofs+"\n"}
    if args.rea:
        files[ROOT/"method"/"rounding-rea.json"] = json.dumps(verify(args.root,rows),indent=2)+"\n"
    for dest,body in files.items():
        if args.check:
            assert dest.read_text(encoding="utf8")==body
        else:
            dest.write_text(body,encoding="utf8")
