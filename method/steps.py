"""Two public Dow traces. The 2023 search is retrospective, never a trading rule."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from annual import download, pixels, series, stats
from projection import ROOT, archive, observations


def plateaus(root, year, threshold):
    if year == 2023:
        name, x0, x1, top, bottom = "sp23.png", 101, 1180, 27, 614
    else:
        name, x0, x1, top, bottom = "Natural-2026.png", 306, 1556, 42, 640
    r, g, b = pixels(root, name)
    mask = (b - np.maximum(r, g) > threshold)[top:bottom, x0:x1+1]
    line = np.array([np.median(np.flatnonzero(col)) + top if col.any() else np.nan
                     for col in mask.T])
    flat = np.ptp(np.lib.stride_tricks.sliding_window_view(line, 5), axis=1) <= 1
    edges = np.diff(np.r_[False, flat, False].astype(int))
    regions = [(i+2, np.median(line[i+2:j+2]))
               for i, j in zip(*[np.flatnonzero(edges == s) for s in (1, -1)], strict=True)
               if j-i >= 2]
    train = np.asarray([v for i, v in regions if i < len(line)//2])
    later = np.asarray([v for i, v in regions if i >= len(line)//2])
    # Find periodic spacing in heights, independent of vertical translation.
    pitches = np.arange(1000, 3001) / 200
    phases = np.exp(2j*np.pi*train/pitches[:, None]).mean(axis=1)
    best = np.argmax(abs(phases))
    pitch = pitches[best]
    offset = np.angle(phases[best])*pitch/(2*np.pi)
    errors = abs(later-offset-pitch*np.rint((later-offset)/pitch))
    return dict(threshold=threshold, pitch=pitch, offset=round(offset, 8),
                train=train.tolist(), later=later.tolist(),
                within=int((errors <= 1).sum()), maxError=round(errors.max(), 6))


def history(p, year):
    cut = f"{year-1}-12-11"
    past = p.loc[:cut]
    votes = np.sign(past.diff().fillna(0)).cumsum()
    grid = pd.date_range(f"{year}-01-01", f"{year}-12-31", freq="W-FRI")

    def prior(y):
        dates = pd.date_range(end=f"{y-1}-12-11", periods=52, freq="W-FRI")
        if dates[0] >= past.index[0]:
            return np.log(observations(past, dates))

    target = prior(year)
    inputs = {}
    for y in range(year-1, past.index[0].year-1, -1):
        dates = grid - pd.DateOffset(years=year-y)
        if dates[0] < past.index[0]:
            continue
        price = observations(past, dates)
        daily = observations(votes, dates)
        prev = prior(y)
        inputs[y] = dict(price=np.round(100*(price/price[0]-1), 10).tolist(),
                         day=(daily-daily[0]).astype(int).tolist(),
                         similarity=None if prev is None else stats(prev, target)[1])
    years = list(inputs)
    ranked = sorted([y for y in years if inputs[y]["similarity"] is not None],
                    key=lambda y: -inputs[y]["similarity"])
    groups = dict(all=years, fast=years[:3], mid=years[:12],
                  near3=ranked[:3], near5=ranked[:5], rank=ranked[:5])
    for step in (4, 5, 10):
        groups[str(step)] = [y for y in years if (year-y) % step == 0]
    assert len(ranked) >= 5 and all(groups.values())
    return dict(year=year, cut=cut, inputs=inputs, groups=groups)


def path(info, key):
    group, measure, harmonics = key.split("-")
    years = info["groups"][group]
    vectors = [info["inputs"][y] for y in years]
    if measure == "week":
        values = [np.r_[0, np.sign(np.diff(v["price"])).cumsum()] for v in vectors]
    else:
        values = [v[measure] for v in vectors]
    weights = [5, 4, 3, 2, 1] if group == "rank" else None
    x = np.average(values, axis=0, weights=weights)
    if int(harmonics):
        line = np.linspace(x[0], x[-1], len(x))
        spec = np.fft.rfft(x-line)
        spec[int(harmonics)+1:] = 0
        x = line + np.fft.irfft(spec, n=len(x))
    return x.round(9).tolist()


def compare(root, info, trace):
    paths = {f"{g}-{m}-{h}": path(info, f"{g}-{m}-{h}")
             for g in info["groups"] for m in ("price", "day", "week") for h in (0, 1, 4, 24)}
    return dict(**info, grid=[plateaus(root, info["year"], t) for t in (50, 100)],
                paths=paths, stats={k: stats(v, trace) for k, v in paths.items()})


def evaluate(p, info, selected):
    year = info["year"]
    grid = pd.date_range(f"{year}-01-01", f"{year}-12-31", freq="W-FRI")
    actual = observations(p, grid[grid <= p.index[-1]])
    result = dict(chosen=path(info, selected), all=path(info, "all-price-0"),
                  mid=path(info, "mid-price-0"))
    def rising(v):
        return np.diff(np.asarray(v)[:49:4]) > 0
    up = rising(actual)
    assert len(up) == 12
    hits = {k: int((rising(v) == up).sum()) for k, v in result.items()}
    return dict(year=year, actual=actual.tolist(), **result, hits=dict(**hits, up=int(up.sum())))


def build(root, check):
    annual = archive("annual-data.js")
    p = series(root, "DJI")
    data = {}
    for year in range(2004, 2027):
        info = history(p, year)
        if check:
            assert info == history(p.loc[:info["cut"]], year)
        data[year] = info
    first = compare(root, data[2023], annual["archive"]["trace"])
    # Only 2023 image scores may determine the candidate.
    selected = max(first["stats"], key=lambda k: first["stats"][k][2])
    second = compare(root, data[2026], annual["lines"][0]["trace"])
    return dict(charts=[first, second], selected=selected,
                tests=[evaluate(p, info, selected) for info in data.values()])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.fetch:
        download(args.root)
    body = "const stepData=" + json.dumps(build(args.root, args.check), allow_nan=False,
                                         separators=(",", ":")) + ";\n"
    dest = ROOT / "steps-data.js"
    if args.check:
        assert dest.read_text(encoding="utf8") == body
    else:
        dest.write_text(body, encoding="utf8")
