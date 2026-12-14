"""Retrospective comparison of panic episodes using prior reports and US closes."""
import argparse
import json
import math
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from statistics import mean

import requests

from early import stats
from projection import ROOT, archive

HERE = Path(__file__).parent
R = json.loads((HERE / "context-rules.json").read_text())
assert (R["lookbacks"], R["near"], R["holding"]) == ([63, 21], 5, 63)


def days(a, b):
    return (date.fromisoformat(a) - date.fromisoformat(b)).days


def sox_prices(folder, fetch):
    f = folder / "sox.json"
    if fetch and not f.exists():
        folder.mkdir(parents=True, exist_ok=True)
        response = requests.get("https://query1.finance.yahoo.com/v8/finance/chart/%5ESOX",
                                params=dict(period1=1041379200, period2=1797206400, interval="1d"),
                                headers={"User-Agent": "Mozilla/5.0"}, timeout=40)
        response.raise_for_status()
        assert response.json()["chart"]["result"]
        f.write_bytes(response.content)
    data = json.loads(f.read_bytes())["chart"]["result"][0]
    assert data["meta"]["symbol"] == R["sector"]
    prices = []
    for t, p in zip(data["timestamp"], data["indicators"]["quote"][0]["close"], strict=True):
        d = datetime.fromtimestamp(t, timezone.utc).date().isoformat()
        if d <= R["cutoff"]:
            assert p and p > 0 and (not prices or 0 < days(d, prices[-1][0]) <= 7), d
            prices.append((d, p))
    return prices


def features(a, reports, prices):
    d = a["date"]
    report = max((x for x in reports if x["release"] < d), key=lambda x: x["release"])
    assert days(d, report["release"]) <= 100
    history = [(t, p) for t, p in prices if t < d]
    assert days(d, history[-1][0]) <= 6
    sox = {}
    for n in [0, *R["lookbacks"]]:
        t, p = history[-1-n]
        sox[n] = dict(date=t, close=p, change=round(100*(history[-1][1]/p-1), 6))
    return dict(code=a["code"], origin=a["origin"], report=report, sox=sox,
                buy=sum(a["institution"]["qty"]) > 0, bounce=a["close"][11] > a["close"][0])


def matching(rows, keys):
    groups = defaultdict(list)
    for r in rows:
        groups[tuple(r[k] for k in keys)].append(r)
    # Conditional on group totals and the number of institutional buys.
    pmf = [1.]
    n = wins = cells = 0
    weight = gap = excess = 0.
    for c in groups.values():
        a = [r for r in c if r["buy"]]
        b = [r for r in c if not r["buy"]]
        if not a or not b:
            continue
        n += len(c)
        cells += 1
        w = len(a)*len(b)/len(c)
        weight += w
        gap += w*(mean(r["up"] for r in a)-mean(r["up"] for r in b))
        excess += w*(mean(r["alpha"] for r in a)-mean(r["alpha"] for r in b))
        wins += sum(r["up"] for r in a)
        k = sum(r["up"] for r in c)
        dist = [math.comb(k, i)*math.comb(len(c)-k, len(a)-i)/math.comb(len(c), len(a))
                for i in range(len(a)+1)]
        out = [0.]*(len(pmf)+len(a))
        for i, x in enumerate(pmf):
            for j, y in enumerate(dist):
                out[i+j] += x*y
        pmf = out
    assert abs(sum(pmf)-1) < 1e-10
    return dict(n=n, cells=cells, gap=round(100*gap/weight, 5) if n else None,
                excess=round(excess/weight, 5) if n else None,
                tail=round(sum(pmf[wins:]), 5) if n else None)


def walk(rows):
    tests = [r for r in rows if int(r["date"][:4]) >= R["walk"]]
    results = dict(n=len(tests), always=sum(r["up"] for r in tests))
    for name, keys in [("flow", ["buy"]), ("sector", ["profit", "long"]),
                       ("combined", ["profit", "long", "buy"])]:
        hit = fallback = 0
        for r in tests:
            prior = [x for x in rows if x["end"][:4] < r["date"][:4]]
            same = [x for x in prior if all(x[k] == r[k] for k in keys)]
            if len(same) < R["minHistory"]:
                fallback += 1
                same = prior
            hit += (mean(x["up"] for x in same) > .5) == r["up"]
        results[name] = [hit, fallback]
    return results


def analyze(rows):
    base = ["profit", "long"]
    result = dict(raw=matching(rows, []), base=matching(rows, base),
                  price=matching(rows, base+["bounce"]), short=matching(rows, ["profit", "short"]),
                  walk=walk(rows))
    for name, keep in [
        ("week", lambda r: days(r["date"], r["report"]["release"]) >= R["reportBuffer"]),
        ("before", lambda r: r["report"]["release"] < r["origin"]),
        ("group", lambda r: r["report"]["consolidated"]),
        ("old", lambda r: r["date"] < R["split"]),
        ("new", lambda r: r["date"] >= R["split"]),
    ]:
        result[name] = matching([r for r in rows if keep(r)], base)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    prices = sox_prices(args.folder, args.fetch)
    reports = json.loads((HERE / "earnings.json").read_text(encoding="utf8"))
    rows, results = [], {}
    for code in R["companies"]:
        sample = []
        for a in archive("pressure-data.js")["rows"]:
            if a["code"] != code:
                continue
            assert a["origin"] < a["through"] < a["date"] < a["start"] < a["end"] <= R["cutoff"]
            f = features(a, reports[code], prices)
            # A report and US price stamped on the Korean decision date must be invisible.
            d = a["date"]
            assert f == features(a, [r for r in reports[code] if r["release"] < d]+[dict(release=d)],
                                 [p for p in prices if p[0] < d]+[(d, 1)])
            rows.append(f)
            sample.append(dict(a | f,
                               profit=f["report"]["improved"], long=f["sox"][63]["change"] > 0,
                               short=f["sox"][21]["change"] > 0, up=a["r63"] > 0,
                               alpha=a["r63"]-a["market"]))
        assert [r["report"] for r in sample] == reports[code]
        results[code] = analyze(sample)
        print(code, results[code])
        for buy in [True, False]:
            s = [r for r in sample if r["buy"] == buy]
            print(buy, stats(s), "beat", sum(r["alpha"] > 0 for r in s))
            print("losses", [(r["origin"], r["r63"], r["low"]) for r in s if not r["up"] and buy])
            for key in ["profit", "long", "bounce", "dram"]:
                for v in [True, False]:
                    sub = [r for r in s if (r[key] == v if key != "dram" else
                           r["report"]["dram"] is not None and (r["report"]["dram"] > 0) == v)]
                    print(key, v, sum(r["up"] for r in sub), len(sub), stats(sub)["median"])
    # Load later announcements only after all forecasts and comparisons are complete.
    followup = json.loads((HERE / "next-dram.json").read_text(encoding="utf8"))
    down = [r for r in rows if r["code"] == "000660" and (r["report"]["dram"] or 0) < 0]
    assert [r["report"]["quarter"] for r in down] == list(followup)
    for buy in [True, False]:
        pairs = [(r["report"]["dram"], followup[r["report"]["quarter"]]["dram"])
                 for r in down if r["buy"] == buy]
        print("Next DRAM", buy, len(pairs), "rose", sum(y > 0 for x,y in pairs),
              "improved", sum(y > x for x,y in pairs))
    body = json.dumps(dict(rows=rows, results=results, followup=followup),
                      ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    js = "const contextData="+body+";\n"
    target = ROOT / "context-data.js"
    if args.check:
        assert target.read_text(encoding="utf8") == js
    else:
        target.write_text(js, encoding="utf8")
    print("OK: prior earnings and SOX", len(rows))


if __name__ == "__main__":
    main()
