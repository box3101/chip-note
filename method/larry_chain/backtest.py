"""급락 사건별 S0~S4 전략 시뮬레이션과 부트스트랩 판정."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

import rules

COST, WATCH, HOLD = 0.001, 63, 126
START = pd.Timestamp("2012-01-02")
SEEN_END = pd.Timestamp("2026-08-21")
STRATS = {"S1": dict(season=True, paunch=True, breakout=True),
          "S2": dict(season=False, paunch=True, breakout=True),
          "S3": dict(season=True, paunch=False, breakout=True),
          "S4": dict(season=True, paunch=True, breakout=False)}


# ===== 거래 =====
def trade_ret(entry_px: float, exit_px: float) -> float:
    return exit_px * (1 - COST) / (entry_px * (1 + COST)) - 1


def features(df) -> dict:
    return dict(bo=rules.breakout(df).to_numpy(), bd=rules.breakdown(df).to_numpy(),
                turn=rules.paunch_turn(rules.adx(df)).to_numpy(), season={})


def season_ok(df, feats, t: int) -> bool:
    cache = feats["season"]
    if t not in cache:
        cache[t] = rules.seasonal_mean(df.close, df.index[t])
    return bool(cache[t] > 0)  # NaN 이면 False


def _hold(df, i: int, bd) -> dict:
    o = df.open.iat[i]; n = len(df)
    for u in range(i, n):
        if bd[u] and u + 1 < n:
            j, px = u + 1, df.open.iat[u + 1]; break
        if u - i + 1 >= HOLD:
            j, px = u, df.close.iat[u]; break
    else:
        j, px = n - 1, df.close.iat[n - 1]
    return dict(entered=True, entry_i=i, exit_i=j, ret=trade_ret(o, px), hold=j - i + 1,
                mdd=float(df.low.iloc[i:j + 1].min() / o - 1), open_end=(j == n - 1))


def run_s0(df, e: int) -> dict:
    i, j = e + 1, e + WATCH
    o = df.open.iat[i]
    return dict(entered=True, entry_i=i, exit_i=j, ret=trade_ret(o, df.close.iat[j]), hold=WATCH,
                mdd=float(df.low.iloc[i:j + 1].min() / o - 1), open_end=False)


def run_chain(df, e: int, feats, season: bool, paunch: bool, breakout: bool) -> dict:
    seen_turn = False
    for t in range(e + 1, min(e + 1 + WATCH, len(df) - 1)):
        seen_turn |= bool(feats["turn"][t])
        if paunch and not seen_turn:
            continue
        if breakout and not feats["bo"][t]:
            continue
        if season and not season_ok(df, feats, t):
            continue
        return _hold(df, t + 1, feats["bd"])
    return dict(entered=False, entry_i=None, exit_i=None, ret=0.0, hold=0, mdd=0.0, open_end=False)


# ===== 집계 =====
def bootstrap(x, n: int = 10000, seed: int = 20261216):
    x = np.asarray(x, float)
    rng = np.random.default_rng(seed)
    means = x[rng.integers(0, len(x), (n, len(x)))].mean(axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def summarize(events: list[dict]) -> dict:
    out = dict(n=len(events))
    for s in ["S0", *STRATS]:
        rs = [e[s] for e in events]; ent = [r for r in rs if r["entered"]]
        out[s] = dict(mean=float(np.mean([r["ret"] for r in rs])) if rs else None,
                      entry_rate=len(ent) / len(rs) if rs else None,
                      win_rate=float(np.mean([r["ret"] > 0 for r in ent])) if ent else None,
                      mdd=float(np.mean([r["mdd"] for r in ent])) if ent else None,
                      hold=float(np.mean([r["hold"] for r in ent])) if ent else None)
    return out


def diffs(events: list[dict]) -> dict:
    out = {}
    for a, b in [("S1", "S0"), ("S1", "S2"), ("S1", "S3"), ("S1", "S4")]:
        d = [e[a]["ret"] - e[b]["ret"] for e in events]
        if len(d) < 2:
            out[f"{a}-{b}"] = None; continue
        lo, hi = bootstrap(d)
        out[f"{a}-{b}"] = dict(mean=float(np.mean(d)), lo=lo, hi=hi)
    return out


def collect(prices: dict) -> list[dict]:
    events = []
    for sym, df in prices.items():
        feats = features(df)
        pos = {d: i for i, d in enumerate(df.index)}
        for d in rules.weekly_drop_events(df):
            e = pos[d]
            if d < START or e + WATCH >= len(df):
                continue
            ev = dict(symbol=sym, market=rules.SYMBOLS[sym], date=d.date().isoformat(),
                      seen=bool(d <= SEEN_END), S0=run_s0(df, e))
            for s, kw in STRATS.items():
                ev[s] = run_chain(df, e, feats, **kw)
            events.append(ev)
    return events


def run(fetch: bool):
    events = collect(rules.load_prices(fetch))
    sel = lambda f: [e for e in events if f(e)]
    groups = {"전체": events, "미국": sel(lambda e: e["market"] == "미국"),
              "한국": sel(lambda e: e["market"] == "한국"),
              "2012-2018": sel(lambda e: e["date"] < "2019-01-01"),
              "2019-2026": sel(lambda e: e["date"] >= "2019-01-01"),
              "처음 보는 구간": sel(lambda e: not e["seen"])}
    groups.update({s: sel(lambda e, s=s: e["symbol"] == s) for s in rules.SYMBOLS})
    result = dict(groups={k: dict(summary=summarize(v), diffs=diffs(v)) for k, v in groups.items()},
                  events=[{k: (v if not isinstance(v, dict) else
                               {k2: v2 for k2, v2 in v.items() if k2 in ("entered", "ret", "hold", "mdd", "open_end")})
                           for k, v in e.items()} for e in events])
    d = result["groups"]["전체"]["diffs"]["S1-S0"]
    result["success"] = bool(d is not None and d["lo"] > 0)
    dest = Path(__file__).resolve().parent / "results.json"
    dest.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for k in ("전체", "미국", "한국"):
        g = result["groups"][k]
        print(k, g["summary"]["n"], {s: round(g["summary"][s]["mean"] * 100, 2) for s in ["S0", *STRATS]},
              {p: None if v is None else [round(v[x] * 100, 2) for x in ("mean", "lo", "hi")]
               for p, v in g["diffs"].items()})
    print("성공", result["success"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--fetch", action="store_true")
    run(cli.parse_args().fetch)
