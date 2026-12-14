"""Fixed five price analogues, with an isolated first-half chart fit as a diagnostic."""
import argparse
import json
from pathlib import Path
import numpy as np
from analog import ROOT, archive, comparison, compare_png
from lags import assess, proof_masks


def fit(matrix, prefix):
    # Enumerate 15**5 additive paths via the squared distances of two blocks.
    n = len(prefix)
    d = (matrix[:, :, 5:n] - matrix[:, :, :n-5])/5
    target = prefix[5:] - prefix[:-5]
    left = (d[0, :, None] + d[1, None, :] - target).reshape(225, -1)
    right = (d[2, :, None, None] + d[3, None, :, None] + d[4, None, None, :]).reshape(3375, -1)
    error = (left**2).sum(1)[:, None] + (right**2).sum(1) + 2*(left@right.T)
    picks = np.unravel_index(error.argmin(), (15,)*5)
    assert np.isclose(error.min(), ((d[np.arange(5), picks].sum(0)-target)**2).sum())
    return list(map(int, picks))


def check_fit():
    rng = np.random.default_rng(57)
    matrix = rng.normal(size=(5, 15, 51))
    picks = [0, 14, 4, 11, 8]
    y = matrix[np.arange(5), picks].mean(0)
    assert fit(matrix, y[:26]) == picks


def run(root):
    check_fit()
    screens = []
    refs = {r["year"]: r for r in archive("trace-data.js")}
    for axis in archive("axis-data.js"):
        year = axis["year"]
        data = json.loads((root/f"timing-{year}.json").read_text())
        assert data["date"] == axis["cut"]
        lib = data["library"]
        ids = (np.array(axis["dates"], dtype="datetime64[D]")-np.datetime64(data["date"])).astype(int)
        assert min(ids) >= 0 and max(ids) < len(data["points"])
        y = np.array(refs[year]["values"], float)
        stop = len(y)//2+1

        def path(row, k, days=ids):
            v = np.array(row["variants"][k]["path"])[days]
            return 100*(v-v[0])

        matrix = np.array([[path(row, k) for k in range(15)] for row in lib[:5]])
        oracle = fit(matrix, y[:stop])
        changed = y.copy()
        changed[stop:] += np.arange(len(y)-stop)*999
        assert oracle == fit(matrix, changed[:stop])
        rng = np.random.default_rng(year)
        draws = np.array([rng.choice(len(lib)-5, 5, replace=False) for _ in range(1000)])
        cases = {}
        for mode in ("plain", "speed", "turn", "oracle"):
            choices = oracle if mode=="oracle" else [a["picks"][mode] for a in lib[:5]]
            terms = matrix[np.arange(5), choices]
            v = terms.mean(0)
            info = comparison(v, y)
            settings = []
            for row, k in zip(lib, choices):
                a = row["variants"][k]
                settings.append([row["origin"], a["offset"], a["speed"]])
            err = v[:stop]-y[:stop]
            obj = dict(path=v.round(8).tolist(), settings=settings, **assess(v, y, stop),
                       headRMSE=float(np.sqrt(np.mean((err[5:]-err[:-5])**2))),
                       turnHits=len(info["pairs"]), turnCount=len(info["reference"]),
                       turnGenerated=len(info["generated"]),
                       png=compare_png(root, refs[year], v, True, "time"+mode))
            if axis["uncertain"] is not None:
                dates = axis["dates"][:axis["uncertain"]] + axis["alternative"]
                alt = (np.array(dates, dtype="datetime64[D]")-np.datetime64(data["date"])).astype(int)
                assert np.array_equal(alt[:stop], ids[:stop]) and len(alt)==len(ids)
                alt_path = np.mean([path(a, k, alt) for a, k in zip(lib, choices)], axis=0)
                obj["alternative"] = assess(alt_path, y, stop)
            if mode != "oracle":
                other = np.array([path(a, a["picks"][mode]) for a in lib[5:]])
                null = np.array([assess(a, y, stop)["corr"] for a in other[draws].mean(1)])
                obj.update(leave=[assess((v*5-t)/4, y, stop)["corr"] for t in terms],
                           better=int((null >= obj["corr"]).sum()), nullMedian=float(np.median(null)))
            cases[mode] = obj
            print(year, mode, *(round(obj[k], 4) for k in ("headRMSE","corr","hits","count","turnHits","turnCount","turnGenerated")),
                  obj.get("better"), [round(n, 3) for n in obj.get("leave", [])], obj["png"]["changed"])
        # Exploratory decomposition after the primary comparison. Keep all five years fixed.
        controls = {}
        for name, key, value in [("shiftOnly", "speed", 100), ("speedOnly", "offset", 0)]:
            def best(row):
                variants = row["variants"]
                return max((i for i, a in enumerate(variants) if a[key]==value), key=lambda i: variants[i]["r"])
            v = np.mean([path(a, best(a)) for a in lib[:5]], axis=0)
            controls[name] = assess(v, y, stop)
        screens.append(dict(year=year, stop=stop, eligible=len(lib), cases=cases, controls=controls))
    return screens


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root", type=Path)
    cli.add_argument("--check", action="store_true")
    cli.add_argument("--rea", action="store_true")
    args = cli.parse_args()
    screens = run(args.root)
    files = {ROOT/"clockfit-data.js": "const clockfitData="+json.dumps(screens, separators=(",",":"), allow_nan=False)+";\n"}
    if args.rea:
        files[ROOT/"method"/"clockfit-rea.json"] = json.dumps(proof_masks(args.root, screens, "time"), indent=2)+"\n"
    for dest, body in files.items():
        if args.check:
            assert dest.read_text(encoding="utf8")==body
        else:
            dest.write_text(body, encoding="utf8")
