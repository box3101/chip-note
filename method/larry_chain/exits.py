"""청산 규칙 비교: 진입 E0(즉시)/E1(S1) × 청산 X1(11일 저가 이탈)/X2(63일)/X3(126일)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

import backtest as bt
import rules
from robustness import cluster_ci, clusters

HERE = Path(__file__).resolve().parent
KEYS = [f"{e}{x}" for e in ("E0", "E1") for x in ("X1", "X2", "X3")]
PAIRS = [("E1X3", "E1X1"), ("E1X2", "E1X1"), ("E0X3", "E0X1"), ("E0X2", "E0X1"), ("E1X3", "E0X3")]


# ===== 청산 =====
def hold_fixed(df, i: int, h: int) -> dict:
    """i번째 날 시가 진입, h거래일째 종가 청산. 자료 끝이면 마지막 종가."""
    n = len(df)
    j = min(i + h - 1, n - 1)
    o = df.open.iat[i]
    return dict(entered=True, ret=bt.trade_ret(o, df.close.iat[j]), hold=j - i + 1,
                mdd=float(df.low.iloc[i:j + 1].min() / o - 1), open_end=(i + h - 1 > n - 1))


def exit_with(df, i: int, bd, rule: str) -> dict:
    if rule == "X1":
        r = bt._hold(df, i, bd)
        return {k: r[k] for k in ("entered", "ret", "hold", "mdd", "open_end")}
    return hold_fixed(df, i, 63 if rule == "X2" else 126)


def s1_entry(df, e: int, feats) -> int | None:
    """S1 조건이 맞은 첫날의 다음 날 인덱스."""
    r = bt.run_chain(df, e, feats, season=True, paunch=True, breakout=True)
    return r["entry_i"] if r["entered"] else None


NO_ENTRY = dict(entered=False, ret=0.0, hold=0, mdd=0.0, open_end=False)


# ===== 실행 =====
def collect(prices: dict) -> list[dict]:
    rows = []
    for sym, df in prices.items():
        feats = bt.features(df)
        pos = {d: i for i, d in enumerate(df.index)}
        for d in rules.weekly_drop_events(df):
            e = pos[d]
            if d < bt.START or e + bt.WATCH >= len(df):
                continue
            row = dict(symbol=sym, market=rules.SYMBOLS[sym], date=d)
            entries = {"E0": e + 1, "E1": s1_entry(df, e, feats)}
            for k in KEYS:
                i = entries[k[:2]]
                row[k] = NO_ENTRY if i is None else exit_with(df, i, feats["bd"], k[2:])
            rows.append(row)
    return rows


def _pct(x) -> float:
    return round(float(x) * 100, 2)


def group_report(rows) -> dict:
    cid = clusters(pd.Series([r["date"] for r in rows]))
    out = dict(n=len(rows), clusters=int(len(set(cid))), stats={}, diffs={})
    for k in KEYS:
        rs = [r[k] for r in rows]; ent = [x for x in rs if x["entered"]]
        out["stats"][k] = dict(mean=_pct(np.mean([x["ret"] for x in rs])), entry=round(len(ent) / len(rs), 2),
                               win=round(float(np.mean([x["ret"] > 0 for x in ent])), 2) if ent else None,
                               mdd=_pct(np.mean([x["mdd"] for x in ent])) if ent else None,
                               hold=round(float(np.mean([x["hold"] for x in ent])), 1) if ent else None,
                               open_end=int(sum(x["open_end"] for x in rs)))
    for a, b in PAIRS:
        d = np.array([r[a]["ret"] - r[b]["ret"] for r in rows])
        lo, hi = cluster_ci(d, cid)
        out["diffs"][f"{a}-{b}"] = [_pct(d.mean()), _pct(lo), _pct(hi)]
    return out


def run():
    rows = collect(rules.load_prices(False))
    groups = {"전체": rows, "미국": [r for r in rows if r["market"] == "미국"],
              "한국": [r for r in rows if r["market"] == "한국"],
              "2012-2018": [r for r in rows if r["date"] < pd.Timestamp("2019-01-01")],
              "2019-2026": [r for r in rows if r["date"] >= pd.Timestamp("2019-01-01")]}
    res = {k: group_report(v) for k, v in groups.items()}
    res["success"] = bool(res["전체"]["diffs"]["E1X3-E1X1"][1] > 0)
    (HERE / "exits.json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for g in groups:
        print(g, res[g]["n"], res[g]["clusters"], {k: v["mean"] for k, v in res[g]["stats"].items()}, res[g]["diffs"])
    print("성공", res["success"])


if __name__ == "__main__":
    run()
