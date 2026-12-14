"""Post-hoc cyclic alignment and color threshold controls for mixture.py."""
import sys
import json
from pathlib import Path
import argparse
import numpy as np
from mixture import minimax, ROOT, RULES, archive, prices, cutoff, design, inputs
from trace import measure


def controls(root):
    p = prices(root,False)
    data = {}
    for row in archive("trace-data.js"):
        y = row["year"]
        ref = np.array(row["values"],dtype=float)
        lib = inputs(p.loc[:cutoff(y)],np.arange(1916,y-1),len(ref))
        X = [design(lib,rule) for rule in RULES]
        def best(target):
            scores = [minimax(x,target)[-1] for x in X]
            return dict(rule=list(RULES[np.argmin(scores)]),upper=round(min(scores),7))
        alt = best(np.array(measure(root,y,50,False)["values"],dtype=float))
        changes = np.diff(ref)
        shifted = []
        for j in range(1,12):
            offset = round(j*len(changes)/12)
            target = np.r_[0,np.roll(changes,-offset).cumsum()]
            assert target[-1]==ref[-1] and not np.array_equal(target,ref)
            shifted.append(dict(offset=offset,**best(target)))
        data[y] = dict(alternative=alt,shifted=shifted)
        print(y,alt,[s["upper"] for s in shifted],flush=True)
    return data


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("--check",action="store_true")
    args = cli.parse_args()
    sys.path.insert(0,str((args.root/"linear").resolve()))
    result = json.dumps(controls(args.root),allow_nan=False,indent=2)+"\n"
    dest = ROOT/"method"/"mixture-controls.json"
    if args.check:
        assert dest.read_text(encoding="utf8")==result
    else:
        dest.write_text(result,encoding="utf8")
