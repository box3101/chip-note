"""Annual price-only projections vs. a chart-only exhaustive three-frequency fit."""
import argparse
import json
import math
from pathlib import Path
import numpy as np
from analog import ROOT, archive, comparison, compare_png, correlation, detrend, lag
from lags import assess, proof_masks

N = 5478
BINS = np.arange(3, 196)


def design(t, bins):
    angle = 2*np.pi*np.outer(bins, t)/N
    return np.vstack([np.stack([np.cos(angle), np.sin(angle)], axis=1).reshape(-1, len(t)), np.arange(len(t))])


def search(t, y, bins=BINS):
    # The slot trend gives a constant in the 5-slot differences. Project it out.
    x = lag(design(t, bins)[:-1])
    x -= x.mean(1, keepdims=True)
    x /= np.linalg.norm(x, axis=1, keepdims=True)
    z = lag(y)
    z = (z-z.mean())/np.linalg.norm(z-z.mean())
    gram, rhs = x@x.T, x@z
    best, count = -1, 0
    for i in range(len(bins)-2):
        j, k = np.triu_indices(len(bins)-i-1, 1)
        triples = np.column_stack((np.full_like(j, i), j+i+1, k+i+1))
        idx = (2*triples[:, :, None]+[0, 1]).reshape(-1, 6)
        count += len(idx)
        g = gram[idx[:, :, None], idx[:, None, :]]
        b = rhs[idx]
        coef = np.linalg.solve(g, b[..., None])[..., 0]
        scores = np.sum(coef*b, 1)
        # Refit numerically sensitive blocks on the observations themselves.
        sensitive = np.flatnonzero(np.max(np.abs(coef), 1)>30)
        for q in sensitive:
            a = x[idx[q]].T
            u = np.linalg.lstsq(a, z, rcond=None)[0]
            scores[q] = np.linalg.norm(a@u)**2
        assert np.isfinite(scores).all() and scores.max()<=1+1e-7
        q = int(scores.argmax())
        if scores[q]>best:
            best, choice = float(scores[q]), bins[triples[q]].tolist()
    assert count==math.comb(len(bins), 3)
    raw = design(t, choice)
    coeff = np.linalg.lstsq(lag(raw).T, lag(y), rcond=None)[0]
    curve = coeff@raw
    assert abs(float(correlation(lag(curve), lag(y)))**2-best)<1e-8
    return choice, curve-curve[0], count


def shapes(x, t):
    # Independent FFT with t=0 at the last observation.
    n = len(x)
    c = 2*np.fft.rfft(detrend(x))[BINS]/n
    amp = abs(c)
    phase = np.angle(c)-2*np.pi*BINS/n
    rank = np.argsort(-amp, kind="stable")
    peaks = []
    for i in rank:
        if all(abs(i-j)>1 for j in peaks):
            peaks.append(i)
        if len(peaks)==3:
            break
    bands = [next(i for i in rank if l<=BINS[i]<=h) for l, h in [(3,14),(15,59),(60,195)]]
    for mode, ids in [("peaks",peaks), ("bands",bands), ("balanced",bands)]:
        a = amp[ids].copy()
        if mode=="balanced":
            a[:] = np.sqrt(np.mean(a**2))
        angle = 2*np.pi*np.outer(BINS[ids], t)/n
        path = 100*a@np.cos(angle+phase[ids, None])
        yield mode, BINS[ids].tolist(), path-path[0], a, angle


def stats(v, y):
    info = comparison(v, y)
    sign = np.sign(np.diff(v[::5]).round(8))==np.sign(np.diff(y[::5]))
    return dict(path=v.round(9).tolist(), corr=info["five"], hits=int(sign.sum()), count=len(sign),
                turnHits=len(info["pairs"]), turnCount=len(info["reference"]), generated=len(info["generated"]))


def run(root):
    screens = []
    samples = {}
    refs = {r["year"]:r for r in archive("trace-data.js")}
    for axis in archive("axis-data.js"):
        year = axis["year"]
        data = json.loads((root/f"spectrum-{year}.json").read_text())
        assert data["date"]==axis["cut"]
        past = np.array(data["past"])
        cut = int(np.datetime64(data["date"], "D").astype(int))
        assert past[-1, 0]<=cut and np.all(np.diff(past[:, 0])>0)
        days = np.arange(cut-6026+1, cut+1)
        j = np.searchsorted(past[:, 0], days, side="right")-1
        assert j.min()>=0 and (days-past[j, 0]).max()<=14
        x = past[j, 1]
        t = np.array(axis["dates"], dtype="datetime64[D]").astype(int)-cut
        y = np.array(refs[year]["values"], float)
        samples[year] = x[-N:], t, y
        stop = len(y)//2+1
        cases = {}
        phases = np.random.default_rng(year).uniform(-np.pi, np.pi, (1000, 3, 1))
        for mode, bins, v, amp, angle in shapes(x[-N:], t):
            engine = data["runs"][mode]
            assert bins==[a["k"] for a in engine["inputs"]]
            p = np.array([engine["points"][i]["value"] for i in t])
            np.testing.assert_allclose(v, 100*np.log(p/p[0]), atol=1.e-8)
            null = amp@np.cos(angle+phases)
            obj = stats(v, y)
            obj.update(bins=bins, tail=assess(v, y, stop), windows=[],
                       random=int((correlation(lag(null), lag(y))>=obj["corr"]).sum()))
            cases[mode] = obj
        for n in [4930,6026]:
            for mode, bins, v, _, _ in shapes(x[-n:], t):
                cases[mode]["windows"].append(dict(n=n, bins=bins, corr=float(correlation(lag(v), lag(y)))))
        bins, v, count = search(t, y)
        cases["oracle"] = dict(bins=bins, combinations=count, **stats(v, y))
        for mode, obj in cases.items():
            obj["png"] = compare_png(root, refs[year], np.array(obj["path"]), True, "spec"+mode)
            print(year, mode, obj["bins"], round(obj["corr"],4), obj["hits"], obj["count"],
                  obj["turnHits"], obj["turnCount"], obj.get("random"),
                  round(obj.get("tail",{}).get("corr",0),4), obj.get("tail",{}).get("hits"),
                  [round(w["corr"],3) for w in obj.get("windows",[])], flush=True)
        screens.append(dict(year=year, cases=cases))
    # Exploratory cross-year diagnostic. Each source drawing was already seen.
    for row, other in zip(screens, reversed(screens)):
        x, t, y = samples[row["year"]]
        bins = np.array(other["cases"]["oracle"]["bins"])
        coeff = np.fft.rfft(detrend(x))[bins]
        price = (coeff@np.exp(2j*np.pi*np.outer(bins, t-1)/N)).real
        _, fitted, _ = search(t, y, bins)
        row["transfer"] = dict(source=other["year"], bins=bins.tolist(),
                               price=float(correlation(lag(price), lag(y))),
                               refit=float(correlation(lag(fitted), lag(y))))
        print(row["year"], row["transfer"])
    return screens


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root", type=Path)
    cli.add_argument("--check", action="store_true")
    cli.add_argument("--rea", action="store_true")
    args = cli.parse_args()
    screens = run(args.root)
    files = {ROOT/"spectrum-data.js": "const spectrumData="+json.dumps(screens, separators=(",",":"), allow_nan=False)+";\n"}
    if args.rea:
        files[ROOT/"method"/"spectrum-rea.json"] = json.dumps(proof_masks(args.root, screens, "spec"), indent=2)+"\n"
    for dest, body in files.items():
        if args.check:
            assert dest.read_text(encoding="utf8")==body
        else:
            dest.write_text(body, encoding="utf8")
