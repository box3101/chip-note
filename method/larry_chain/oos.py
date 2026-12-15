"""2000~2011년 처음 보는 기간 검증. 계절 조건 없이 ADX 꺾임 + 11일 돌파 순서만 사용."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

import backtest as bt
import exits as ex
import rules
import willstop as ws
from robustness import cluster_ci, clusters

HERE = Path(__file__).resolve().parent
OOS_START, OOS_END = pd.Timestamp("2000-01-01"), pd.Timestamp("2011-12-31")
KEYS = ["E0X1", "E0X2", "E0X3", "E0XW", "E2X1", "E2X3"]
PAIRS = {"H1": ("E0X3", "E0X1"), "H2": ("E0X2", "E2X1"), "H3": ("E2X3", "E2X1"), "H4": ("E0XW", "E0X1")}


def chain_entry(df, e: int, feats) -> int | None:
    """계절 없이 ADX 꺾임 + 11일 돌파가 맞은 첫날의 다음 날 인덱스."""
    r = bt.run_chain(df, e, feats, season=False, paunch=True, breakout=True)
    return r["entry_i"] if r["entered"] else None


def collect(prices: dict) -> list[dict]:
    rows = []
    for sym, df in prices.items():
        feats = bt.features(df)
        inside, tlow = ws.inside_bars(df), ws.true_lows(df)
        pos = {d: i for i, d in enumerate(df.index)}
        for d in rules.weekly_drop_events(df):
            e = pos[d]
            if not (OOS_START <= d <= OOS_END) or e + bt.WATCH >= len(df):
                continue
            row = dict(symbol=sym, market=rules.SYMBOLS[sym], date=d)
            i0, i2 = e + 1, chain_entry(df, e, feats)
            for x in ("X1", "X2", "X3"):
                row["E0" + x] = ex.exit_with(df, i0, feats["bd"], x)
            row["E0XW"] = ws.willstop_exit(df, i0, inside, tlow)
            for x in ("X1", "X3"):
                row["E2" + x] = ex.NO_ENTRY if i2 is None else ex.exit_with(df, i2, feats["bd"], x)
            rows.append(row)
    return rows


def _pct(x) -> float:
    return round(float(x) * 100, 2)


def group_report(rows) -> dict:
    cid = clusters(pd.Series([r["date"] for r in rows]))
    out = dict(n=len(rows), clusters=int(len(set(cid))), stats={}, tests={})
    for k in KEYS:
        rs = [r[k] for r in rows]; ent = [x for x in rs if x["entered"]]
        out["stats"][k] = dict(mean=_pct(np.mean([x["ret"] for x in rs])), entry=round(len(ent) / len(rs), 2),
                               win=round(float(np.mean([x["ret"] > 0 for x in ent])), 2) if ent else None,
                               mdd=_pct(np.mean([x["mdd"] for x in ent])) if ent else None,
                               hold=round(float(np.mean([x["hold"] for x in ent])), 1) if ent else None)
    for h, (a, b) in PAIRS.items():
        d = np.array([r[a]["ret"] - r[b]["ret"] for r in rows])
        lo, hi = cluster_ci(d, cid)
        out["tests"][h] = [_pct(d.mean()), _pct(lo), _pct(hi)]
    return out


def run():
    rows = collect(rules.load_prices(False))
    groups = {"전체": rows, "미국": [r for r in rows if r["market"] == "미국"],
              "한국": [r for r in rows if r["market"] == "한국"],
              "2000-2006": [r for r in rows if r["date"] < pd.Timestamp("2007-01-01")],
              "2007-2011": [r for r in rows if r["date"] >= pd.Timestamp("2007-01-01")]}
    res = {k: group_report(v) for k, v in groups.items()}
    t = res["전체"]["tests"]
    res["verdict"] = dict(H1=bool(t["H1"][1] > 0), H2_direction=bool(t["H2"][0] > 0),
                          H3_direction=bool(t["H3"][0] > 0), H4_no_diff=bool(t["H4"][1] <= 0 <= t["H4"][2]))
    res["events"] = [dict(symbol=r["symbol"], date=r["date"].date().isoformat(),
                          **{k: round(r[k]["ret"] * 100, 2) for k in KEYS}) for r in rows]
    (HERE / "oos.json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for g in groups:
        print(g, res[g]["n"], res[g]["clusters"], {k: v["mean"] for k, v in res[g]["stats"].items()}, res[g]["tests"])
    print("판정", res["verdict"])


if __name__ == "__main__":
    run()
