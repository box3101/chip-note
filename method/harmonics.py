"""Reconstruct three published VIX traces and test separate, forward-only cycle forecasts."""
import argparse
import itertools
import json
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import requests

from projection import ROOT, dates, prices, spectrum
from timing import extrema

RULES = json.loads(Path(__file__).with_name("harmonics-rules.json").read_text())
KR = RULES["kr"]
URLS = {"lw2019.mp4": "https://timingsolution.com/Videos/LW_ON_CMT.mp4/",
        "vix.csv": "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv"}


def fetch(root):
    root.mkdir(exist_ok=True, parents=True)
    for name, url in URLS.items():
        file = root/name
        if not file.exists():
            r = requests.get(url, timeout=150)
            r.raise_for_status()
            file.write_bytes(r.content)


def corr(a, b):
    return round(float(np.corrcoef(a, b)[0, 1]), 7)


def z(a):
    return (a-np.mean(a))/np.std(a)


def iso(t):
    return str(t.date())


def digitize(video, spec):
    _, _, sec, x0, step, n, _ = spec
    video.set(cv2.CAP_PROP_POS_MSEC, sec*1000)
    ok, frame = video.read()
    assert ok and frame.shape[:2] == (656, 1168)
    b, g, r = cv2.split(frame.astype(float))
    mask = (b-np.maximum(r, g)>35) if sec == 660 else ((r-np.maximum(b, g)>42) & (g<135))
    # Thin, saturated lines only. Exclude legends, axes and translucent arrows.
    y0, y1 = {660:(161, 490), 720:(175, 510), 750:(144, 520)}[sec]
    out = []
    for x in np.rint(x0+step*np.arange(1, n+1)).astype(int):
        yy = np.nonzero(mask[y0:y1, x-1:x+2])[0]
        out.append(-np.median(yy) if len(yy) else np.nan)
    assert np.isnan(out).sum() <= 2 and np.isfinite([out[0], out[-1]]).all(), (sec, out)
    return pd.Series(out).interpolate().to_numpy()


def wave(p, grid, period, memory, harmonics, unit):
    assert p.index[-1] == grid[0]
    if unit == "days":
        t = (p.index-grid[0]).days.to_numpy()
        future = (grid-grid[0]).days.to_numpy()
    else:
        t = np.arange(1-len(p), 1)
        future = np.arange(len(grid))
    assert t[0] <= 1-period*memory
    t = t[t > -period*memory]
    def basis(x):
        phase = 2*np.pi*np.outer(x, np.arange(1, harmonics+1))/period
        return np.column_stack([np.cos(phase), np.sin(phase)])
    design = np.column_stack([np.ones(len(t)), t/period, basis(t)])
    coef = np.linalg.lstsq(design, np.log(p.to_numpy()[-len(t):]), rcond=None)[0]
    return basis(future) @ coef[2:]


def combine(parts, weight):
    return np.mean([z(v) if weight == "equal" else v for v in parts], axis=0)


def vix_wave(p, grid, config):
    unit, memory, terms, weight = config
    return combine([wave(p, grid, period, memory, h, unit)
                    for period, h in zip((81, 27), terms) if h], weight)


def matching(vix, root):
    cap = cv2.VideoCapture(str(root/"lw2019.mp4"))
    traces = [digitize(cap, s) for s in RULES["slides"]]
    cap.release()
    def cut(spec):
        p = vix.loc[:spec[0]]
        assert iso(p.index[-1]) == spec[0] and p.iloc[-1] == spec[1]
        return p, vix.index[len(p)-1:len(p)+spec[5]]
    p, grid = cut(RULES["slides"][-1])
    scores = []
    for cfg in itertools.product(*(RULES[k] for k in ("units", "memory", "terms", "weights"))):
        if not cfg[2][1] and cfg[3] == "equal":
            continue
        approx = vix_wave(p, grid, cfg)[1:]
        scores.append(dict(config=cfg, score=corr(approx, traces[-1])))
    best = max(scores, key=lambda row: row["score"])["config"]
    slides = []
    for spec, trace in zip(RULES["slides"], traces):
        p, grid = cut(spec)
        model = vix_wave(p, grid, best)[1:]
        actual = vix.loc[grid[1:]].to_numpy()
        slides.append(dict(anchor=spec[0], close=spec[1], dates=list(map(iso, grid[1:])),
                           trace=z(trace).round(6).tolist(), model=z(model).round(6).tolist(),
                           actual=actual.tolist(), fit=corr(trace, model), observed=corr(trace, actual),
                           change=corr(np.diff(trace), np.diff(model)), prediction=corr(model, actual),
                           shifts=[corr(trace[1:], model[:-1]), corr(trace[:-1], model[1:])]))
    return dict(grid=scores, selected=best, slides=slides)


def korean(p, grid):
    assert p.index[-1] == grid[0]
    base, periods = spectrum(p.to_numpy(), len(grid)-1)
    power, _ = spectrum(p.to_numpy(), len(grid)-1, by_power=True)
    def parts(h):
        return [wave(p, grid, t, KR["memory"], h, "sessions") for t in periods]
    second = parts(2)
    return dict(power=power, base=base, single=combine(parts(1), "fit"), double=combine(second, "fit"),
                equal=combine(second, "equal")), periods


def report(rows, key):
    use = np.array([key != "gate" or b["active"] for b in rows])
    name = "equal" if key == "gate" else key
    up = np.array([b["up"] for b in rows])
    right = np.array([b["calls"][name]["up"] == b["up"] for b in rows])
    # Paired circular block bootstrap on calendar blocks, retaining abstentions.
    n = len(rows)
    starts = np.random.default_rng(81).integers(n, size=(4000, (n+3)//4, 1))
    ix = ((starts+np.arange(4))%n).reshape(4000, -1)[:, :n]
    d = ((right.astype(int)-up)*use)[ix].sum(axis=1)
    counts = use[ix].sum(axis=1)
    interval = np.percentile(100*d[counts>0]/counts[counts>0], [2.5, 97.5]).round(1)
    hits = turns = 0
    dist = np.array([1.])
    length = KR["span"]-1
    rs = []
    for take, b in zip(use, rows):
        if not take:
            continue
        call = b["calls"][name]
        rs.append(call["r"])
        shifted = np.zeros(length, dtype=int)
        for x, y in zip(call["turns"], b["truth"]):
            if y is None:
                continue
            turns += 1
            if x is not None:
                hits += int(abs(x-y)<=KR["tolerance"])
                # Uniform circular shifts of predicted interior dates, including zero.
                shifted += abs((x-1+np.arange(length))%length+1-y)<=KR["tolerance"]
        dist = np.convolve(dist, np.bincount(shifted)/length)
    # Shuffle whole high/low pairs across blocks as a second control for edge effects.
    subset = [b for b, take in zip(rows, use) if take]
    def pairs(seq, missing):
        return np.array([[missing if x is None else x for x in v] for v in seq])
    truth = pairs([b["truth"] for b in subset], -1000)
    pred = pairs([b["calls"][name]["turns"] for b in subset], 1000)
    order = np.random.default_rng(27).random((10000, len(subset))).argsort(axis=1)
    perm = (abs(pred[order]-truth)<=KR["tolerance"]).sum(axis=(1, 2))
    return dict(n=int(use.sum()), up=int(up[use].sum()), right=int(right[use].sum()),
                ci=interval.tolist(), r=round(float(np.mean(rs)), 6), hits=hits, turns=turns,
                random=round(float(dist @ np.arange(len(dist))), 2),
                pShift=min(1., float(dist[hits:].sum())), shuffled=round(float(perm.mean()), 2),
                pPerm=(int((perm>=hits).sum())+1)/10001)

def walk(p, config=None):
    start, end = ("2020-01-01", "2025-12-31") if config else (KR["start"], KR["cutoff"])
    p = p.loc[:end]
    rows = []
    span = KR["span"]
    for i in range(p.index.searchsorted(start), len(p)-span, span):
        prior, grid = p.iloc[:i+1], p.index[i:i+span+1]
        active = len(rows)>=KR["gate"] and not config and bool(
            np.mean([b["calls"]["equal"]["r"] for b in rows[-KR["gate"]:]])>0)
        if config:
            models, periods = dict(frozen=vix_wave(prior, grid, config)), [81, 27]
        else:
            models, periods = korean(prior, grid)
        truth = p.loc[grid].to_numpy()
        turns = extrema(np.log(truth), np.log1p(KR["minMove"]))
        calls = {k:dict(up=bool(a[-1]>a[0]), turns=extrema(a), r=corr(a[1:], truth[1:]))
                 for k, a in models.items()}
        rows.append(dict(start=iso(grid[0]), end=iso(grid[-1]), up=bool(truth[-1]>truth[0]),
                         active=active, periods=periods, truth=turns, calls=calls))
    keys = list(rows[0]["calls"]) + ([] if config else ["gate"])
    result = dict(stats={k:report(rows, k) for k in keys}, blocks=rows)
    if not config:
        grid = dates()
        assert iso(grid[0]) == end and iso(grid[26]) == "2026-12-07" and iso(grid[71]) == "2027-02-15"
        models, periods = korean(p, grid)
        result.update(periods=periods, feb={k:bool(a[71]>a[26]) for k,a in models.items()})
    return result


def sensitivity(p):
    """Post-hoc test of Samsung's double-harmonic result across all block offsets."""
    p = p.loc[:KR["cutoff"]]
    span = KR["span"]
    start = p.index.searchsorted(KR["start"])
    rows = []
    for offset in range(span):
        hits = turns = 0
        for i in range(start+offset, len(p)-span, span):
            grid = p.index[i:i+span+1]
            prior = p.iloc[:i+1]
            _, periods = spectrum(prior.to_numpy(), span)
            parts = [wave(prior, grid, t, KR["memory"], 2, "sessions") for t in periods]
            truth = extrema(np.log(p.iloc[i:i+span+1].to_numpy()), np.log1p(KR["minMove"]))
            for x,y in zip(extrema(combine(parts, "fit")), truth):
                if y is not None:
                    turns += 1
                    hits += int(x is not None and abs(x-y)<=KR["tolerance"])
        rows.append(dict(hits=hits, turns=turns))
    return rows


def build(root, check=False):
    vix = pd.read_csv(root/"vix.csv")
    vix = pd.Series(vix.CLOSE.to_numpy(), index=pd.to_datetime(vix.DATE, format="%m/%d/%Y")).loc[:"2025"]
    assert vix.index.is_unique and vix.index.is_monotonic_increasing
    data = matching(vix, root)
    if check:
        changed = vix.copy()
        changed.loc["2019-08-19":] *= 10
        other = matching(changed, root)
        assert other["grid"] == data["grid"]
        assert [s["model"] for s in data["slides"]] == [s["model"] for s in other["slides"]]
    tests = dict(VIX=walk(vix, data["selected"]))
    for code in ["KOSPI", "005930", "000660"]:
        p = prices(root, code)
        tests[code] = walk(p)
        if check:
            changed = p.copy()
            changed.loc["2018":] *= 10
            alternate = walk(changed)
            for a,b in zip(tests[code]["blocks"], alternate["blocks"]):
                if a["start"] < "2018":
                    assert a["active"] == b["active"] and a["periods"] == b["periods"]
                    for key, call in a["calls"].items():
                        for field in ("up", "turns"):
                            assert call[field] == b["calls"][key][field]
            assert walk(p.loc[:KR["cutoff"]]) == tests[code]
    data["tests"] = tests
    data["sensitivity"] = sensitivity(prices(root, "005930"))
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.fetch:
        fetch(args.root)
    out = build(args.root, args.check)
    target = ROOT/"harmonics-data.js"
    content = "const harmonicsData="+json.dumps(out, separators=(",", ":"), allow_nan=False)+";\n"
    if args.check:
        assert target.read_text(encoding="utf8") == content
    else:
        target.write_text(content, encoding="utf8")
    print(out["selected"])
    for s in out["slides"]:
        print(s["anchor"], s["fit"], s["observed"], s["prediction"], s["change"], s["shifts"])
    for k, study in out["tests"].items():
        print(k, study.get("feb"))
        for key, m in study["stats"].items():
            print(key, *m.values())
