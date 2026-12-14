"""Fixed four-week rule. Run from the project root with a collect_flow.py directory."""
import json
from pathlib import Path
from statistics import median
import sys

import pandas as pd

from collect_flow import NAMES
from panic import day, END, load, rnd, weekly

OUTPUT = Path(__file__).resolve().parents[1] / "flow-data.js"


def signals(p, f, market, wait=4):
    # All rolling inputs are known by the end of the decision session.
    w = weekly(p.close).rename_axis('friday')
    # A newly listed company needs 26 weeks to check the prior thirteen returns.
    w.iloc[:26, w.columns.get_loc("first")] = False
    w["origin"] = w.date.shift(wait).where(w["first"].shift(wait, fill_value=False))
    w["bounce"] = 100 * (w.price / w.price.shift(wait) - 1)
    past = f.reindex(market.index).shift()
    ten = past.institution.rolling(10).sum()
    inputs = pd.DataFrame(dict(early=ten.shift(10), late=ten,
                               foreign=past.foreign.rolling(20).sum(),
                               through=market.index.to_series().shift()))
    return w.loc["2005":END].join(inputs, on="date")


def path_metrics(path, entry):
    values = pd.concat([pd.Series([entry]), path], ignore_index=True)
    low = values.argmin()
    back = values.iloc[low:].ge(entry)
    return dict(low=rnd(100 * (values.min()/entry - 1)),
                mdd=rnd(100 * (values/values.cummax() - 1).min()),
                recovery=int(back.argmax()) if back.any() else None)


def forecast(rows):
    # Refit every January. Ties predict up, empty subgroups use the pooled vote.
    def up(group):
        return 2 * sum(r["r63"] > 0 for r in group) >= len(group)

    for r in rows:
        past = [q for q in rows if q["end"][:4] < r["date"][:4]]
        if r["date"] >= "2011" and past:
            same = [q for q in past if q["buy"] == r["buy"]]
            r["vote"] = [up(past), up(same or past)]


def evaluate(root, code, wait=4):
    market = load(root, "KOSPI")
    p = load(root, code)
    f = load(root, code+"-flow")
    if code == "005930":
        f.loc[:"2018-05-03"] *= 50
    assert p.index.equals(market.loc[p.index[0]:].index) and (p.close > 0).all()
    p = p.loc[p.volume > 0]
    w = signals(p, f, market, wait)
    # Reference weeks use the same next-open convention and availability checks.
    entry = p.open.shift(-1)
    valid = w.dropna(subset=["date", "early", "late", "foreign"])
    valid = valid.set_index("date")
    valid["ret63"] = 100 * (p.close.shift(-63)/entry.where(entry > 0) - 1)
    valid = valid.dropna(subset=["ret63"])
    def baseline(group):
        return [int((group > 0).sum()), len(group), rnd(group.median())]
    ordinary = valid[valid.origin.isna()]
    sign = ordinary.early + ordinary.late > 0
    rows, excluded = [], []
    for s in w.dropna(subset=["origin"]).itertuples():
        d = s.date
        if pd.isna(d) or pd.isna(s.late) or (wait == 4 and pd.isna(s.early+s.foreign)):
            excluded.append([day(s.origin), "missing"])
            continue
        path = p.loc[d:].close.iloc[1:64]
        if len(path) != 63 or entry[d] <= 0 or market.open[path.index[0]] <= 0:
            excluded.append([day(s.origin), "short" if len(path) < 63 else "halt"])
            continue
        end = path.index[-1]
        def ret(x, base):
            return rnd(100 * (x/base - 1))
        rows.append(dict(origin=day(s.origin), date=day(d), through=day(s.through),
                         start=day(path.index[0]), end=day(end),
                         buy=bool((s.early+s.late if wait == 4 else s.late) > 0),
                         early=None if pd.isna(s.early) else bool(s.early > 0),
                         late=bool(s.late > 0), foreign=None if pd.isna(s.foreign) else bool(s.foreign > 0),
                         turn=bool(s.turn), bounce=rnd(s.bounce),
                         close63=ret(path.iloc[-1], p.close[d]),
                         r21=ret(path.iloc[20], entry[d]), r63=ret(path.iloc[-1], entry[d]),
                         market=ret(market.close[end], market.open[path.index[0]]),
                         **path_metrics(path, entry[d])))
    forecast(rows)
    return dict(code=code, name=NAMES[code], rows=rows, excluded=excluded,
                base=baseline(valid.ret63), ordinary=[baseline(ordinary.ret63[sign]),
                                                     baseline(ordinary.ret63[~sign])])


def build(root):
    result = []
    for code in NAMES:
        main = evaluate(root, code)
        fast = evaluate(root, code, 2)
        p = load(root, code)
        paired = {r["origin"]: r for r in main["rows"]}
        for r in fast["rows"]:
            if r["origin"] in paired:
                later = paired[r["origin"]]
                r["head"] = rnd(100 * (p.open[later["start"]]/p.open[r["start"]] - 1))
        main.update(fast=fast["rows"], fastExcluded=fast["excluded"])
        result.append(main)
    # Same entry and exit dates, no panic filter on the comparison stocks.
    basket = {c: load(root, c) for c in NAMES if c != "000660"}
    for r in result[0]["rows"]:
        returns = []
        for prices in basket.values():
            if r["start"] not in prices.index:
                continue
            a, b = prices.loc[r["start"]], prices.loc[r["end"]]
            if min(a.volume, b.volume, a.open) > 0:
                returns.append(100*(b.close/a.open - 1))
        r["peers"] = rnd(median(returns))
        r["count"] = len(returns)
    return result


if __name__ == "__main__":
    result = build(Path(sys.argv[1]))
    OUTPUT.write_text("window.FLOW_STUDY="+json.dumps(result, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":"))+";\n", encoding="utf-8")
