"""Check event timing, forecasts and published comparisons, optionally against daily CSV."""
import json
from datetime import date
from pathlib import Path
from statistics import median
import sys

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8").split("=", 1)[1].strip().rstrip(";"))


data = read("flow-data.js")
archive = read("panic-data.js")["assets"]
assert len({a["code"] for a in data}) == len(data) == 8
assert [sum(len(a[k]) for a in data) for k in ("rows", "fast")] == [181, 183]
for a in data:
    code = a["code"]
    for key, lag in [("rows", 4), ("fast", 2)]:
        rows = a[key]
        for i, r in enumerate(rows):
            assert r["origin"] < r["through"] < r["date"] < r["start"] < r["end"] <= "2026-12-11"
            assert abs((date.fromisoformat(r["date"])-date.fromisoformat(r["origin"])).days - 7*lag) < 6
            assert not i or rows[i-1]["end"] < r["start"]
            assert r["mdd"] <= r["low"] <= min(0, r["r21"], r["r63"])
            assert r["recovery"] is not None or r["r63"] < 0
            if key == "fast":
                assert r["buy"] == r["late"]
            train = [x for x in rows[:i] if x["end"] < r["date"][:4]+"-01-01"]
            if train and r["date"] >= "2011":
                sub = [x for x in train if x["buy"] == r["buy"]]
                assert r["vote"] == [median(int(x["r63"] > 0) for x in g) >= .5
                                     for g in (train, sub or train)]
            else:
                assert "vote" not in r
    if code in archive:
        other = archive[code]
        legacy = {x["date"]: x for x in other["older"]+other["later"] if x["flow"] and x["r63"] is not None}
        assert set(legacy) == {r["date"] for r in a["rows"]}
        for r in a["rows"]:
            old = legacy[r["date"]]
            assert r["close63"] == old["r63"] and r["origin"] == old["origin"]
            assert r["buy"] == (old["flow"]["stocks"][code]["institution20"] > 0)
    test = [r for r in a["rows"] if "vote" in r]
    print(code, len(test), sum(r["r63"] > 0 for r in test),
          *[sum(r["vote"][j] == (r["r63"] > 0) for r in test) for j in (0, 1)])

h = data[0]
assert all(r["r63"] > max(r["peers"], r["market"]) for r in h["rows"] if r["buy"])
assert [sum(r["vote"][i] == (r["r63"] > 0) for r in h["rows"] if "vote" in r)
        for i in (0, 1)] == [8, 14]
for a, b in zip(h["rows"], h["fast"], strict=True):
    assert a["origin"] == b["origin"] and a["buy"] == b["buy"] == a["early"]
for key, wins, med in [("rows", 9, 22.42), ("fast", 8, 20.56)]:
    yes = [x for x in h[key] if x["buy"]]
    assert len(yes) == 10 and sum(x["r63"] > 0 for x in yes) == wins
    assert round(median(x["r63"] for x in yes), 2) == med
assert sum(x["head"] > 0 for x in yes) == 6

if len(sys.argv) == 2:
    import pandas as pd
    from flow_study import build, load, signals
    root = Path(sys.argv[1])
    assert build(root) == data
    market = load(root, "KOSPI")
    for asset in data:
        code = asset["code"]
        prices = load(root, code)
        prices = prices[prices.volume > 0]
        flows = load(root, code+"-flow").reindex(market.index)
        if code == "005930":
            flows.loc[:"2018-05-03"] *= 50
        for key, days in [("rows", 20), ("fast", 10)]:
            for r in asset[key]:
                d = pd.Timestamp(r["date"])
                f = flows.loc[:d].iloc[-days-1:-1]
                assert len(f) == days and f.institution.notna().all()
                assert f.index[-1] == pd.Timestamp(r["through"])
                assert (sum(f.institution) > 0) == r["buy"]
                future = prices.loc[d:].iloc[1:64]
                assert future.index[0] == pd.Timestamp(r["start"]) and future.index[-1] == pd.Timestamp(r["end"])
                track = [future.open.iloc[0], *future.close]
                assert round(100*(track[-1]/track[0]-1), 4) == r["r63"]
                assert round(100*min(v/max(track[:j+1])-1 for j,v in enumerate(track)), 4) == r["mdd"]
                bottom = track.index(min(track))
                assert next((i for i,v in enumerate(track[bottom:]) if v >= track[0]), None) == r["recovery"]
    p, f = load(root, "000660"), load(root, "000660-flow")
    for wait in (2, 4):
        before = signals(p, f, market, wait)
        t = before.dropna(subset=["origin"]).index[-1]
        d = before.at[t, "date"]
        changed = f.copy()
        changed.loc[d:, "institution"] = 10**10
        after = signals(p.loc[:d], changed, market.loc[:d], wait)
        pd.testing.assert_series_equal(before.loc[t], after.loc[t])
print("OK: eight stocks, four-week and exploratory two-week comparisons")
