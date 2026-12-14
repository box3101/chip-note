"""Exploratory extension. Give each year's log and price changes separate weights and allow drift."""
import argparse
import json
import numpy as np
from amplitude import ROOT, archive, levels, transforms, KINDS, YEARS, certificate


def build():
    axes = {r["year"]:r for r in archive("axis-data.js")}
    targets = {r["year"]:np.array(r["values"]) for r in archive("trace-data.js")}
    results = {}
    for year in YEARS:
        axis = axes[year]
        stop = axis["uncertain"] or len(targets[year])
        y = targets[year][30:stop]
        v = transforms(levels(axis))
        # Raw changes start with the transition into slot -19.
        history = np.vstack([v[m] for m in KINDS])
        runs = np.pad(history.cumsum(axis=1),((0,0),(1,0)))
        tests = []
        for k in range(2,31):
            changes = runs[:,51:20+stop]-runs[:,51-k:20+stop-k]
            x = np.pad(changes.cumsum(axis=1),((0,0),(1,0)))
            c = certificate([(x,y)],k,"both",drift=True)
            tests.append(dict(k=k,**{s:c[s] for s in ("q","num","den","upper")}))
        print(year,min((c["num"]/c["den"],c["k"],c["upper"]) for c in tests),flush=True)
        results[year] = tests
    return results


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    text = json.dumps(build(),allow_nan=False,separators=(",",":"))+"\n"
    file = ROOT/"method/amplitude-drift.json"
    if args.check:
        assert text==file.read_text(encoding="utf8")
    else:
        file.write_text(text,encoding="utf8")
