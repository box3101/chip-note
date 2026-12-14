"""Exploratory multiplicity control. Re-run the entire grid on block-shuffled drawings."""
import argparse
import json
import math
import numpy as np
from spectrum import ROOT, BINS, archive, design, lag


def normalize(v):
    centered = v-v.mean(axis=1, keepdims=True)
    return centered/np.linalg.norm(centered, axis=1, keepdims=True)


def maxima(t, drawings, bins=BINS):
    x = normalize(lag(design(t, bins)[:-1]))
    z = normalize(lag(drawings))
    gram, rhs = x@x.T, x@z.T
    best = np.zeros(len(z))
    count = 0
    for i in range(len(bins)-2):
        j, k = np.triu_indices(len(bins)-i-1, 1)
        triples = np.column_stack((np.full_like(j, i), j+i+1, k+i+1))
        ids = (2*triples[:, :, None]+[0, 1]).reshape(-1, 6)
        count += len(ids)
        for start in range(0,len(ids),2048):
            idx = ids[start:start+2048]
            g = gram[idx[:, :, None], idx[:, None, :]]
            # Triangular whitening computes all projection norms for this set of targets.
            w = np.linalg.inv(np.linalg.cholesky(g))
            b = rhs[idx]
            v = w@b
            scores = np.einsum("ijk,ijk->ik",v,v)
            for q in np.flatnonzero(np.max(np.abs(w), axis=(1,2))>100):
                basis = np.linalg.qr(x[idx[q]].T, mode="reduced")[0]
                scores[q] = ((z@basis)**2).sum(1)
            best = np.maximum(best, scores.max(0))
    assert count==math.comb(len(bins),3) and np.all(best<=1+1.e-7)
    return np.sqrt(best)


def run():
    results = []
    refs = {r["year"]:r for r in archive("trace-data.js")}
    models = {r["year"]:r for r in archive("spectrum-data.js")}
    for axis in archive("axis-data.js"):
        year = axis["year"]
        y = np.array(refs[year]["values"], float)
        rng = np.random.default_rng(year+10)
        blocks = np.split(np.diff(y), np.arange(10,len(y)-1,10))
        shuffled = [np.r_[0,np.cumsum(np.concatenate([blocks[i] for i in rng.permutation(len(blocks))]))]
                    for _ in range(99)]
        assert all(v[-1]==y[-1]-y[0] for v in shuffled)
        t = (np.array(axis["dates"],dtype="datetime64[D]")-np.datetime64(axis["cut"])).astype(int)
        top = maxima(t, np.array([y,*shuffled]))
        assert abs(top[0]-models[year]["cases"]["oracle"]["corr"])<1e-7
        obj = dict(year=year, original=round(float(top[0]),8), atLeast=int((top[1:]>=top[0]).sum()),
                   median=round(float(np.median(top[1:])),8), shuffled=top[1:].round(8).tolist())
        print(year, obj["original"], obj["atLeast"], obj["median"], flush=True)
        results.append(obj)
    return results


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    dest = ROOT/"method"/"spectrum-null.json"
    body = json.dumps(run(), indent=2)+"\n"
    if parser.parse_args().check:
        assert dest.read_text(encoding="utf8")==body
    else:
        dest.write_text(body,encoding="utf8")
