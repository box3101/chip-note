"""Known-source positive control, independent small exhaustive fits and split invariance."""
import argparse
from pathlib import Path
from math import comb
from itertools import combinations
import numpy as np

from triples import (archive, prices, cutoff, inputs, design, enumerate_triples,
                     best, solve, RULES, rms)

def direct(x,y,mode):
    hits = []
    for idx in combinations(range(len(x)),3):
        a = x[list(idx)].T
        if mode=="free":
            z = np.column_stack((np.ones(len(y)),a))
            pred = z@np.linalg.lstsq(z,y,rcond=None)[0]
        else:
            z = np.column_stack((np.ones(len(y)),a.mean(axis=1)))
            w = np.linalg.lstsq(z,y,rcond=None)[0]
            pred = z@w if w[1]>0 else np.full(len(y),y.mean())
        hits.append((rms(y-pred),idx))
    return min(hits)


def check(root):
    p = prices(root,False)
    for row in archive("trace-data.js"):
        y = row["year"]
        ref = np.array(row["values"],dtype=float)
        years = np.arange(1916,y-1)
        lib = inputs(p.loc[:cutoff(y)],years,len(ref))
        # Regression by raw least squares on a smaller set of years.
        subset = np.arange(0,len(years),13)
        small = enumerate_triples(len(subset))
        assert len(small[0])==comb(len(subset),3)
        for rule in RULES:
            x = design(lib,rule)[subset]
            for mode,(ij,err) in best(x,ref,small).items():
                e,idx = direct(x,ref,mode)
                assert abs(err-e)<1e-7 and tuple(ij)==idx
        # Synthetic chart with known years, unequal weights and a one-tick output grid.
        ids = enumerate_triples(len(years))
        rule = ("vote","progress","center7")
        injected = [1928,1965,2008]
        x = design(lib,rule)[np.searchsorted(years,injected)]
        synthetic = np.rint(np.array([1.5,1.,.75])@x+4.2)
        result = solve(lib,years,synthetic,ids,len(ref))["free"]
        assert result["years"]==injected and result["rule"]==list(rule)
        assert result["rmse"]<=.5
        print(y,"control",result["years"],result["rmse"])
        # Replacing all held-out heights cannot change the chosen model.
        cut = len(ref)//2+1
        saved = next(c for c in archive("triples-data.js") if c["year"]==y)
        changed = ref.copy()
        changed[cut:] = np.arange(len(ref)-cut)*19
        prefix = solve(lib,years,changed,ids,cut)
        for key in ("free","equal"):
            for k in ("years","rule","weights","offset","path","rmse"):
                assert saved["prefix"][key][k]==prefix[key][k]
        assert saved["prefix"]["table"]==prefix["table"]
        print(y,"direct and hidden-tail checks passed")


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    check(parser.parse_args().root)
