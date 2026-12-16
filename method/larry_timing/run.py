"""동결된 rules.py 로 래리 사이클 선 7개를 채점한다 (스펙 3절)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for p in (HERE, HERE.parent, HERE.parent / "larry_unseen"):
    sys.path.insert(0, str(p))

import lines as ln  # noqa: E402
import prices  # noqa: E402
import rules as rl  # noqa: E402

KOSPI = "^KS11"


def window(info, px):
    end = min(info["line"].index.max(), px.index.max())
    return info["published"], end


def evaluate(line, info, px, lows):
    start, end = window(info, px)
    o, c = px["open"], px["close"]
    use = c.loc[(c.index > start) & (c.index <= end)]
    mu = float(np.log(use).diff().mean())
    ses = px.index

    def one(curve):
        pv = rl.pivots(curve)
        trs = rl.trades(pv, o, c, start=start, end=end)
        live = [(d, k) for d, k in pv if start < d <= end]
        return pv, trs, rl.score_excess(trs, mu, ses), rl.score(trs), rl.hit_rate(live, lows, ses)

    pv, trs, ex, plain, hit = one(line)
    plac = [one(rl.shifted(line, k)) for k in rl.SHIFTS]
    first = ses[ses > start][0]
    return {
        "window": [str(start.date()), str(end.date())], "mu": mu,
        "pivots": [[str(d.date()), k] for d, k in pv],
        "trades": [{"buy": str(t["buy_date"].date()), "sell": str(t["sell_date"].date()),
                    "buy_px": t["buy"], "sell_px": t["sell"], "ret": t["ret"]} for t in trs],
        "excess": ex, "plain": plain, "hits": list(hit),
        "buy_hold": float(np.log(c.loc[:end].iloc[-1] / o[first])),
        "placebo_excess": [p[2] for p in plac], "placebo_plain": [p[3] for p in plac],
        "placebo_hit": [p[4][0] / p[4][1] if p[4][1] else None for p in plac],
        "rank_p_excess": rl.rank_p(ex, [p[2] for p in plac]),
    }


def summarize(per: dict) -> dict:
    names = list(per)
    S = float(np.mean([per[n]["excess"] for n in names]))
    pl = [float(np.mean([per[n]["placebo_excess"][k] for n in names])) for k in range(51)]
    Sp = float(np.mean([per[n]["plain"] for n in names]))
    plp = [float(np.mean([per[n]["placebo_plain"][k] for n in names])) for k in range(51)]
    h = sum(per[n]["hits"][0] for n in names), sum(per[n]["hits"][1] for n in names)
    return {"S_excess": S, "placebo_excess": pl, "p_excess": rl.rank_p(S, pl),
            "pass": rl.rank_p(S, pl) <= 1 / 52 + 1e-12, "placebo_excess_max": max(pl),
            "S_plain": Sp, "p_plain": rl.rank_p(Sp, plp), "hits": list(h),
            "n_trades": sum(len(per[n]["trades"]) for n in names)}


def main() -> None:
    L = ln.load_all()
    px = {m: prices.load(m) for m in {v["market"] for v in L.values()} | {KOSPI}}
    lows = {m: rl.swing_lows(px[m]["close"]) for m in px}
    main_ = {n: evaluate(v["line"], v, px[v["market"]], lows[v["market"]]) for n, v in L.items()}
    kospi = {n: evaluate(v["line"], v, px[KOSPI], lows[KOSPI])
             for n, v in L.items() if v["market"] != KOSPI}
    out = {"primary": summarize(main_), "kospi_explore": summarize(kospi),
           "lines": main_, "kospi_lines": kospi}
    (HERE / "results.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    for tag in ("primary", "kospi_explore"):
        print(tag, {k: v for k, v in out[tag].items() if k != "placebo_excess"})
    for n, r in main_.items():
        print(n, r["window"], "trades", len(r["trades"]), "excess %.3f plain %.3f bh %.3f p %.3f hits %s"
              % (r["excess"], r["plain"], r["buy_hold"], r["rank_p_excess"], r["hits"]))


if __name__ == "__main__":
    main()
