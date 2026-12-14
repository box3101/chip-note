"""Can an Auto-C equal-weight triple be reused across two known drawings?"""
import argparse
from itertools import combinations
import json
from pathlib import Path
import numpy as np
from autoc import ROOT, archive, measures, masks, proof_masks
from analog import lag


def scan(x, target):
    z = lag(x)
    z -= z.mean(axis=1, keepdims=True)
    y = lag(target)
    y = (y-y.mean())/np.linalg.norm(y-y.mean())
    # With a Gram matrix we never have to materialize the 200k paths.
    ids = np.array(list(combinations(range(len(x)), 3)), dtype=np.int32)
    i, j, k = ids.T
    g = z @ z.T
    norm = np.sqrt(g[i,i]+g[j,j]+g[k,k]+2*(g[i,j]+g[i,k]+g[j,k]))
    assert np.all(norm > 0)
    dot = z @ y
    r = (dot[i]+dot[j]+dot[k])/norm
    return dict(ids=ids, r=r, best=tuple(ids[r.argmax()].tolist()), norm=norm, z=z, y=y)


def rotations(a):
    shifts = range(6, len(a["y"])-5)
    dots = np.stack([np.roll(a["y"], s) for s in shifts]) @ a["z"].T
    i, j, k = a["ids"].T
    return [float(((d[i]+d[j]+d[k])/a["norm"]).max()) for d in dots]


def apply_rule(rule, keys):
    return [keys.index(k) for k in rule] if all(k in keys for k in rule) else None


def shared(scans, keys):
    def lookup(a, labels):
        labels = np.array(labels)
        return {tuple(sorted(row)): score for row, score in zip(labels[a["ids"]].tolist(), a["r"])}
    left, right = [lookup(a, key) for a, key in zip(scans, keys)]
    val, rule = max((min(v, right[r]), r) for r, v in left.items() if r in right)
    return list(rule), float(val)


def market(root, axis):
    year = axis["year"]
    raw = json.loads((root/f"autoc-{year}.json").read_text())
    a = raw["runs"]["auto"]["primary"]
    assert a["date"] == axis["cut"] == f"{year-1}-12-11"
    offsets = (np.array(axis["dates"],dtype="datetime64[D]")-np.datetime64(a["date"])).astype(int)
    offsets = offsets[offsets<=365]
    assert offsets.min() >= 0
    pool = a["pool"]
    assert all(row["end"]<=a["date"] and row["lag"]>=365 for row in pool)
    return dict(year=year, last=axis["dates"][len(offsets)-1],
                shift=[row["years"] for row in pool], rank=list(range(1,len(pool)+1)),
                x=100*np.array([row["path"] for row in pool])[:,offsets])


def run(root):
    refs = {a["year"]:a for a in archive("trace-data.js")}
    markets = [market(root, a) for a in sorted(archive("axis-data.js"), key=lambda a:a["year"])]
    targets = [np.array(refs[m["year"]]["values"][:m["x"].shape[1]],float) for m in markets]
    scans = [scan(m["x"], y) for m,y in zip(markets,targets)]
    limits = {key:shared(scans,[m[key] for m in markets]) for key in ("shift","rank")}
    rows = []
    for index,(m,y,a) in enumerate(zip(markets,targets,scans)):
        other = markets[1-index]
        cases = {}
        def add(tag, ids):
            if ids is None:
                cases[tag] = None
                return
            v = m["x"][list(ids)].mean(0)
            v -= v[0]
            obj = measures(v,y)
            obj.update(years=[m["shift"][i] for i in ids], ranks=[i+1 for i in ids],
                       path=v.round(8).tolist(), png=masks(root,refs[m["year"]],v,"transfer"+tag))
            cases[tag] = obj

        add("best",a["best"])
        for key, (rule, limit) in limits.items():
            source = [other[key][i] for i in scans[1-index]["best"]]
            add(key, apply_rule(source,m[key]))
            add("both"+key, apply_rule(rule,m[key]))
            assert cases["both"+key]["corr"] >= limit-1e-10
        peak = cases["best"]["corr"]
        assert abs(peak-a["r"].max())<1e-10
        controls = np.array(rotations(a))
        row = dict(year=m["year"], source=other["year"], last=m["last"], eligible=len(m["shift"]),
                   count=len(a["r"]), above=int((controls>=peak-1e-12).sum()),
                   controls=len(controls), median=float(np.median(controls)), cases=cases)
        print(row["year"],row["count"],row["above"],row["controls"],round(row["median"],4))
        for k,c in cases.items():
            print(k, (c["years"],c["ranks"],round(c["corr"],5),c["hits"],c["count"]) if c else "missing")
        rows.append(row)
    return rows


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("--rea",action="store_true")
    cli.add_argument("--check",action="store_true")
    args = cli.parse_args()
    rows = run(args.root)
    files = {ROOT/"transfer-data.js":"const transferData="+json.dumps(rows,separators=(",",":"),allow_nan=False)+";\n"}
    if args.rea:
        reports = [dict(year=a["year"],cases={k:c for k,c in a["cases"].items() if c}) for a in rows]
        proof = proof_masks(args.root,reports,"autotransfer","autoref")
        files[ROOT/"method"/"transfer-rea.json"] = json.dumps(proof,indent=2)+"\n"
    for dest,body in files.items():
        if args.check:
            assert dest.read_text(encoding="utf8")==body
        else:
            dest.write_text(body,encoding="utf8")
