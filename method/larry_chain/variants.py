"""후속 검증: 문턱형 Paunch(P1~P3), 무작위 진입 기준선, 돌파 N 민감도."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

import backtest as bt
import rules
from robustness import cluster_ci, clusters

HERE = Path(__file__).resolve().parent
P1_LEVEL, P2_DROP, P3_WINDOW = 30.0, 3.0, 5
N_RANDOM, SEED = 1000, 20261216
MODES = ["S1", "P1", "P2", "P3"]
NS = list(range(11, 18))


# ===== 지표 =====
def variant_feats(df) -> dict:
    a = rules.adx(df)
    turn = rules.paunch_turn(a)
    return dict(adx=a.to_numpy(), turn=turn.to_numpy(),
                turn_hi=(turn & (a.shift(1) >= P1_LEVEL)).to_numpy(),
                turn_recent=turn.astype(float).rolling(P3_WINDOW, min_periods=1).max().astype(bool).to_numpy(),
                bd=rules.breakdown(df).to_numpy(), bo={n: rules.breakout(df, n).to_numpy() for n in NS},
                season={})


# ===== 진입 =====
def run_variant(df, e: int, f: dict, mode: str = "S1", n: int = 11) -> dict:
    """계절 + Paunch 변형 + N일 돌파가 모두 맞은 첫날의 다음 시가 진입."""
    seen, hi_seen, peak = False, False, -np.inf
    for t in range(e + 1, min(e + 1 + bt.WATCH, len(df) - 1)):
        seen |= bool(f["turn"][t])
        hi_seen |= bool(f["turn_hi"][t])
        peak = max(peak, f["adx"][t])
        ok = {"S1": seen, "P1": hi_seen, "P2": f["adx"][t] <= peak - P2_DROP,
              "P3": bool(f["turn_recent"][t])}[mode]
        if not ok or not f["bo"][n][t] or not bt.season_ok(df, f, t):
            continue
        return bt._hold(df, t + 1, f["bd"])
    return dict(entered=False, entry_i=None, exit_i=None, ret=0.0, hold=0, mdd=0.0, open_end=False)


def random_means(df_list, results, n: int = N_RANDOM, seed: int = SEED) -> np.ndarray:
    """사건별 실제 보유일은 유지하고 진입일만 감시 구간에서 무작위로 고른 평균 수익 분포."""
    rng = np.random.default_rng(seed)
    out = np.zeros(n)
    for (df, e), r in zip(df_list, results):
        if not r["entered"]:
            continue
        h = r["hold"]
        lo, hi = e + 2, min(e + 1 + bt.WATCH, len(df) - h)  # 진입 시가 인덱스 범위
        i = rng.integers(lo, hi + 1, size=n)
        out += bt.trade_ret(df.open.to_numpy()[i], df.close.to_numpy()[i + h - 1])
    return out / len(results)


def random_same_exit(df_list, results, bds, n: int = N_RANDOM, seed: int = SEED) -> np.ndarray:
    """(사후 점검) 진입일만 무작위, 청산은 S1과 같은 규칙(11일 저가 이탈 또는 126일)."""
    rng = np.random.default_rng(seed)
    out = np.zeros(n)
    for (df, e), r, bd in zip(df_list, results, bds):
        if not r["entered"]:
            continue
        i = rng.integers(e + 2, min(e + 1 + bt.WATCH, len(df) - 1) + 1, size=n)
        memo = {}
        for k, idx in enumerate(i):
            if idx not in memo:
                memo[idx] = bt._hold(df, int(idx), bd)["ret"]
            out[k] += memo[idx]
    return out / len(results)


# ===== 실행 =====
def collect(prices: dict) -> list[dict]:
    rows = []
    for sym, df in prices.items():
        f = variant_feats(df)
        pos = {d: i for i, d in enumerate(df.index)}
        for d in rules.weekly_drop_events(df):
            e = pos[d]
            if d < bt.START or e + bt.WATCH >= len(df):
                continue
            row = dict(symbol=sym, market=rules.SYMBOLS[sym], date=d, df=df, e=e, bd=f["bd"],
                       S0=bt.run_s0(df, e))
            for m in MODES:
                row[m] = run_variant(df, e, f, m, 11)
            for n in NS:
                row[f"N{n}"] = row["S1"] if n == 11 else run_variant(df, e, f, "S1", n)
            rows.append(row)
    return rows


def _pct(x) -> float:
    return round(float(x) * 100, 2)


def diff_ci(rows, a: str, b: str) -> list:
    d = np.array([r[a]["ret"] - r[b]["ret"] for r in rows])
    cid = clusters(pd.Series([r["date"] for r in rows]))
    lo, hi = cluster_ci(d, cid)
    return [_pct(d.mean()), _pct(lo), _pct(hi)]


def stats(rows, key: str) -> dict:
    rs = [r[key] for r in rows]
    ent = [x for x in rs if x["entered"]]
    return dict(mean=_pct(np.mean([x["ret"] for x in rs])), entry=round(len(ent) / len(rs), 2),
                hold=round(float(np.mean([x["hold"] for x in ent])), 1) if ent else None)


def group_report(rows) -> dict:
    out = dict(n=len(rows), clusters=int(len(set(clusters(pd.Series([r["date"] for r in rows]))))))
    out["stats"] = {k: stats(rows, k) for k in ["S0", *MODES, *[f"N{n}" for n in NS]]}
    out["paunch_vs_S1"] = {m: diff_ci(rows, m, "S1") for m in MODES[1:]}
    out["vs_S0"] = {k: diff_ci(rows, k, "S0") for k in [*MODES, *[f"N{n}" for n in NS]]}
    out["random"] = {}
    for m in MODES:
        dist = random_means([(r["df"], r["e"]) for r in rows], [r[m] for r in rows])
        actual = np.mean([r[m]["ret"] for r in rows])
        out["random"][m] = dict(actual=_pct(actual), random_mean=_pct(dist.mean()),
                                p95=_pct(np.percentile(dist, 95)), share_ge=round(float((dist >= actual).mean()), 3))
    dist = random_same_exit([(r["df"], r["e"]) for r in rows], [r["S1"] for r in rows], [r["bd"] for r in rows])
    actual = np.mean([r["S1"]["ret"] for r in rows])
    out["random_same_exit_S1"] = dict(actual=_pct(actual), random_mean=_pct(dist.mean()),
                                      p95=_pct(np.percentile(dist, 95)), share_ge=round(float((dist >= actual).mean()), 3))
    out["identical_to_S1"] = {m: int(sum(r[m]["entered"] == r["S1"]["entered"] and r[m]["ret"] == r["S1"]["ret"]
                                         for r in rows)) for m in MODES[1:]}
    return out


def run():
    rows = collect(rules.load_prices(False))
    groups = {"전체": rows, "미국": [r for r in rows if r["market"] == "미국"],
              "한국": [r for r in rows if r["market"] == "한국"],
              "2012-2018": [r for r in rows if r["date"] < pd.Timestamp("2019-01-01")],
              "2019-2026": [r for r in rows if r["date"] >= pd.Timestamp("2019-01-01")]}
    res = {k: group_report(v) for k, v in groups.items()}
    p = res["전체"]["paunch_vs_S1"]
    res["success_paunch"] = bool(any(v[1] > 0 for v in p.values()))
    res["success_timing"] = bool(res["전체"]["random"]["S1"]["share_ge"] < 0.05)
    (HERE / "variants.json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(res["전체"], ensure_ascii=False))
    print("성공(Paunch)", res["success_paunch"], "성공(타이밍)", res["success_timing"])


if __name__ == "__main__":
    run()
