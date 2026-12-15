"""공개 추정 정의의 WillStop 청산과 시가 기준 A/D 필터 검증."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

import backtest as bt
import exits as ex
import rules
from robustness import cluster_ci, clusters

HERE = Path(__file__).resolve().parent
AD_N = 20
PAIRS = [("E1XW", "E1X1"), ("E1XW", "E1X3"), ("E0XW", "E0X1"), ("E0XW", "E0X3"),
         ("S1AD", "S1"), ("S1AD", "S0")]


# ===== 지표 =====
def inside_bars(df) -> np.ndarray:
    h, l = df.high.to_numpy(), df.low.to_numpy()
    out = np.zeros(len(df), bool)
    out[1:] = (h[1:] <= h[:-1]) & (l[1:] >= l[:-1])
    return out


def true_lows(df) -> np.ndarray:
    l, c = df.low.to_numpy(), df.close.to_numpy()
    out = l.copy()
    out[1:] = np.minimum(l[1:], c[:-1])
    return out


def ad_line(df) -> pd.Series:
    rng = (df.high - df.low).replace(0, np.nan)
    return ((df.close - df.open) / rng).fillna(0).cumsum()


# ===== WillStop 청산 =====
def willstop_level(close, inside, tlow, i: int, t: int) -> float:
    """진입 i 이후 t까지에서 기준 봉(안쪽 봉 제외 최고 종가)과 그 이전 비안쪽 봉 2개의 참저가 최소."""
    cand = [k for k in range(i, t + 1) if not inside[k]]
    if not cand:
        return -np.inf
    a = max(cand, key=lambda k: (close[k], k))
    picks, k = [a], a - 1
    while len(picks) < 3 and k >= 0:
        if not inside[k]:
            picks.append(k)
        k -= 1
    return float(min(tlow[p] for p in picks))


def willstop_exit(df, i: int, inside=None, tlow=None) -> dict:
    inside = inside_bars(df) if inside is None else inside
    tlow = true_lows(df) if tlow is None else tlow
    close, n, o = df.close.to_numpy(), len(df), df.open.iat[i]
    stop = -np.inf
    for u in range(i, n):
        stop = max(stop, willstop_level(close, inside, tlow, i, u))
        if close[u] < stop and u + 1 < n:
            j, px = u + 1, df.open.iat[u + 1]; break
        if u - i + 1 >= bt.HOLD:
            j, px = u, close[u]; break
    else:
        j, px = n - 1, close[n - 1]
    return dict(entered=True, ret=bt.trade_ret(o, px), hold=j - i + 1,
                mdd=float(df.low.iloc[i:j + 1].min() / o - 1), open_end=(j == n - 1))


# ===== A/D 필터 진입 =====
def run_s1_ad(df, e: int, feats, ad: np.ndarray) -> dict:
    seen = False
    for t in range(e + 1, min(e + 1 + bt.WATCH, len(df) - 1)):
        seen |= bool(feats["turn"][t])
        if not seen or not feats["bo"][t] or t < AD_N or not ad[t] - ad[t - AD_N] > 0:
            continue
        if not bt.season_ok(df, feats, t):
            continue
        r = bt._hold(df, t + 1, feats["bd"])
        return {k: r[k] for k in ("entered", "ret", "hold", "mdd", "open_end")}
    return dict(ex.NO_ENTRY)


# ===== 실행 =====
def collect(prices: dict) -> list[dict]:
    rows = []
    for sym, df in prices.items():
        feats = bt.features(df)
        inside, tlow, ad = inside_bars(df), true_lows(df), ad_line(df).to_numpy()
        pos = {d: i for i, d in enumerate(df.index)}
        for d in rules.weekly_drop_events(df):
            e = pos[d]
            if d < bt.START or e + bt.WATCH >= len(df):
                continue
            row = dict(symbol=sym, market=rules.SYMBOLS[sym], date=d)
            entries = {"E0": e + 1, "E1": ex.s1_entry(df, e, feats)}
            for en, i in entries.items():
                for x in ("X1", "X3"):
                    row[en + x] = ex.NO_ENTRY if i is None else ex.exit_with(df, i, feats["bd"], x)
                row[en + "XW"] = ex.NO_ENTRY if i is None else willstop_exit(df, i, inside, tlow)
            row["S0"] = ex.hold_fixed(df, e + 1, 63)
            row["S1"] = row["E1X1"]
            row["S1AD"] = run_s1_ad(df, e, feats, ad)
            rows.append(row)
    return rows


def _pct(x) -> float:
    return round(float(x) * 100, 2)


def group_report(rows) -> dict:
    cid = clusters(pd.Series([r["date"] for r in rows]))
    out = dict(n=len(rows), clusters=int(len(set(cid))), stats={}, diffs={})
    for k in ["S0", "E0X1", "E0X3", "E0XW", "E1X1", "E1X3", "E1XW", "S1AD"]:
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
    res["success_willstop"] = bool(res["전체"]["diffs"]["E1XW-E1X1"][1] > 0)
    res["success_ad"] = bool(res["전체"]["diffs"]["S1AD-S1"][1] > 0)
    (HERE / "willstop.json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for g in groups:
        print(g, res[g]["n"], {k: v["mean"] for k, v in res[g]["stats"].items()}, res[g]["diffs"])
    print("성공 WillStop", res["success_willstop"], "A/D", res["success_ad"])


if __name__ == "__main__":
    run()
