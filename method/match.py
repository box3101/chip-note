"""Annual analogs chosen with dated US conditions. Later revisions are diagnostic only."""
import argparse
from collections import Counter
import json
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from annual import URLS, series, stats
from projection import ROOT, archive, observations, prices
from steps import history


SOURCES = {k: URLS[k] for k in ("long.raw", "dow.raw", "year-DJI.json", "year-GSPC.json")}
SOURCES.update({
    "TNX.json": "https://query1.finance.yahoo.com/v8/finance/chart/%5ETNX?period1=504921600&period2=1797206400&interval=1d",
    "WTI.xls": "https://www.eia.gov/dnav/pet/hist_xls/RWTCd.xls",
    "iptMvMd.xlsx": ("https://www.philadelphiafed.org/-/media/FRBP/Assets/Surveys-And-Data/"
                     "real-time-data/data-files/xlsx/iptMvMd.xlsx?hash=71A0CD9AD2C8828F0B041196CBFB7E5E&sc_lang=en")
})
FACTORS = ("rate", "oil", "ip", "term")
MODES = ("price", "full", *FACTORS, "revised")


def fetch(root, names=None):
    root.mkdir(parents=True, exist_ok=True)
    for name, url in SOURCES.items():
        if names is not None and name not in names:
            continue
        dest = root / name
        if dest.exists():
            continue
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=55)
        r.raise_for_status()
        if name.endswith(".xlsx"):
            assert r.content.startswith(b"PK")
        elif name.endswith(".xls"):
            assert r.content.startswith(bytes.fromhex("d0cf11e0"))
        dest.write_bytes(r.content)


def wti_spot(root):
    oil = pd.read_excel(root/"WTI.xls", sheet_name=1, header=2, index_col=0)
    assert "WTI" in oil.columns[0]
    return oil.iloc[:, 0].dropna()


def inputs(root):
    q = json.loads((root/"TNX.json").read_bytes())["chart"]["result"][0]
    assert q["meta"]["symbol"] == "^TNX"
    rate = pd.Series(q["indicators"]["quote"][0]["close"],
                     index=pd.to_datetime(q["timestamp"], unit="s").normalize()).dropna()
    oil = wti_spot(root)
    for p in (oil, rate):
        assert p.index.is_unique and p.index.is_monotonic_increasing
    ip = pd.read_excel(root/"iptMvMd.xlsx", sheet_name="ipt", index_col=0,
                       usecols=lambda k: k == "DATE" or k.endswith("M11"))
    return rate, oil, ip


def dated(series, end):
    result = []
    for at in (end-pd.Timedelta(weeks=13), end):
        i = series.index.searchsorted(at, side="right")-1
        assert i >= 0 and 0 <= (at-series.index[i]).days <= 7
        result.extend([str(series.index[i].date()), round(float(series.iloc[i]), 4)])
    return result


def state(year, rate, oil, ip):
    y = year-1
    end = pd.Timestamp(y, 12, 4)
    vintage = ip[f"IPT{y%100:02d}M11"].dropna()
    latest = vintage.index[-1]
    assert f"{y}:08" <= latest <= f"{y}:10"
    previous = str(y-1)+latest[4:]
    return dict(rate=dated(rate, end), oil=dated(oil, end), term=(year-1)%4+1,
                vintage=f"{y}-11", ip=[latest.replace(":", "-"), float(vintage[previous]), float(vintage[latest])])


def features(s, revised):
    a, b = s["ip"][3:5] if revised else s["ip"][1:3]
    return [s[k][3] > s[k][1] for k in ("rate", "oil")] + [b > a, s["term"]]


def select(info, states, mode):
    year = info["year"]
    now = features(states[year], mode == "revised")
    scores = {}
    for y, record in info["inputs"].items():
        if record["similarity"] is None or y not in states:
            continue
        assert y < year
        prior = features(states[y], mode == "revised")
        agree = [now[j] == prior[j] for j, name in enumerate(FACTORS) if name != mode]
        score = (1+record["similarity"])/2
        scores[y] = score if mode == "price" else (score+sum(agree)/len(agree))/2
    return sorted(scores, key=lambda y: (-scores[y], -y))[:5]


def study(p, year, states, trace, check):
    info = history(p, year)
    picks = {mode: select(info, states, mode) for mode in MODES}
    if check:
        # Drop future prices, future conditions and revised IP values together.
        truncated = history(p.loc[:info["cut"]], year)
        before = {k: dict(v, ip=v["ip"][:3]) for k, v in states.items() if k <= year}
        assert info == truncated
        for mode in MODES[:-1]:
            assert picks[mode] == select(truncated, before, mode)
    included = set().union(*picks.values())
    pool = {}
    for y, values in info["inputs"].items():
        if values["similarity"] is not None and y in states:
            pool[y] = dict(r=values["similarity"])
            if y in included:
                pool[y]["p"] = values["price"]
    grid = pd.date_range(f"{year}-01-01", f"{year}-12-31", freq="W-FRI")
    actual = observations(p, grid[grid <= p.index[-1]]) if year <= 2026 else np.array([])
    paths = {k: np.mean([pool[y]["p"] for y in ys], axis=0) for k, ys in picks.items()}
    def up(path):
        return np.diff(path[:49:4]) > 0
    hits = None
    if len(actual):
        truth = up(actual)
        assert len(truth) == 12
        hits = {k: int((up(v) == truth).sum()) for k, v in paths.items()}
        hits["up"] = int(truth.sum())
    shown = {k: paths[k].round(10).tolist() for k in ("price", "full")}
    curves = {k: stats(v, trace)[1] for k, v in shown.items()} if trace is not None else None
    feb = int(np.argmin(abs(grid-pd.Timestamp(year, 2, 15))))
    return dict(year=year, cut=info["cut"], dates=grid.strftime("%Y-%m-%d").tolist(), feb=feb,
                actual=actual.tolist(), picks=picks, paths=shown, pool=pool, hits=hits, trace=curves)


def paired(rows):
    counts = Counter({0: 1})
    diffs = [r["hits"]["full"]-r["hits"]["price"] for r in rows]
    for diff in diffs:
        nxt = Counter()
        for total, count in counts.items():
            nxt[total+diff] += count
            nxt[total-diff] += count
        counts = nxt
    return sum(n for v, n in counts.items() if abs(v) >= abs(sum(diffs))) / 2**len(diffs)


def build(root, check):
    rate, oil, ip = inputs(root)
    states = {}
    for y in range(1987, 2028):
        s = state(y, rate, oil, ip)
        if check:
            end = f"{y-1}-12-04"
            vintage = f"IPT{(y-1)%100:02d}M11"
            assert s == state(y, rate.loc[:end], oil.loc[:end], ip[[vintage]])
        # Same observation months under the 2026-11 revision, for diagnostics only.
        month = s["ip"][0].replace("-", ":")
        s["ip"].extend(float(ip["IPT26M11"][m]) for m in (str(y-2)+month[4:], month))
        states[y] = s
    annual = archive("annual-data.js")
    traces = {2023: annual["archive"]["trace"], 2026: annual["lines"][0]["trace"]}
    markets = []
    for code, name in [("DJI", "다우"), ("GSPC", "S&P 500"), ("KOSPI", "코스피")]:
        p = prices(root, code) if code == "KOSPI" else series(root, code)
        rows = [study(p, y, states, traces.get(y) if code == "DJI" else None, check)
                for y in range(2004, 2028)]
        markets.append(dict(code=code, name=name, rows=rows, p=paired(rows[:-1])))
    return dict(states=states, markets=markets)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root", type=Path)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    if args.fetch:
        fetch(args.root)
    body = "const matchData=" + json.dumps(build(args.root, args.check), allow_nan=False,
                                          separators=(",", ":")) + ";\n"
    dest = ROOT/"match-data.js"
    if args.check:
        assert dest.read_text(encoding="utf8") == body
    else:
        dest.write_text(body, encoding="utf8")
