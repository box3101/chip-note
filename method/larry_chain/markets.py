"""새 시장 6개에서 약세 국면 × 돌파 대기 진입 효과 검증."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

import backtest as bt
import exits as ex
import oos
import rules
from robustness import cluster_ci, clusters

HERE = Path(__file__).resolve().parent
NEW = {"^N225": "일본", "^GDAXI": "독일", "^FTSE": "영국", "^HSI": "홍콩", "^TWII": "대만", "^FCHI": "프랑스"}
PRICES_NEW = rules.ROOT / ".research" / "larry_chain" / "prices_new"
EV_START, EV_END = pd.Timestamp("2001-01-01"), pd.Timestamp("2026-08-21")
MA_WEEKS = 40
N_BOOT, SEED = 10000, 20261216


# ===== 시세 =====
def load_new(fetch: bool) -> dict[str, pd.DataFrame]:
    PRICES_NEW.mkdir(parents=True, exist_ok=True)
    out = {}
    for sym in NEW:
        path = PRICES_NEW / f"{sym.replace('^', '')}.csv"
        if fetch or not path.exists():
            rules.fetch_daily(sym).to_csv(path, index_label="date")
        df = pd.read_csv(path, index_col="date", parse_dates=True)
        out[sym] = df[df.index <= rules.END]
    return out


# ===== 국면 =====
def bear_flags(df) -> pd.Series:
    """주간 종가 < 사건 주 포함 직전 40주 평균이면 True. 인덱스는 그 주 마지막 거래일."""
    wk = df.close.resample("W-FRI").last().dropna()
    last_day = df.index.to_series().resample("W-FRI").last().reindex(wk.index)
    ma = wk.rolling(MA_WEEKS).mean()
    flag = (wk < ma).where(ma.notna())
    return pd.Series(flag.to_numpy(), index=pd.DatetimeIndex(last_day.to_numpy()))


# ===== 사건 =====
def collect(prices: dict, market_of: dict) -> list[dict]:
    rows = []
    for sym, df in prices.items():
        feats = bt.features(df)
        bear = bear_flags(df)
        pos = {d: i for i, d in enumerate(df.index)}
        for d in rules.weekly_drop_events(df):
            e = pos[d]
            if not (EV_START <= d <= EV_END) or e + bt.WATCH >= len(df) or pd.isna(bear.get(d)):
                continue
            i2 = oos.chain_entry(df, e, feats)
            row = dict(symbol=sym, market=market_of[sym], date=d, bear=bool(bear[d]))
            for x in ("X1", "X3"):
                row["E0" + x] = ex.exit_with(df, e + 1, feats["bd"], x)
                row["E2" + x] = ex.NO_ENTRY if i2 is None else ex.exit_with(df, i2, feats["bd"], x)
            rows.append(row)
    return rows


# ===== 판정 =====
def interaction_ci(d: np.ndarray, bear: np.ndarray, cid: np.ndarray, n: int = N_BOOT, seed: int = SEED):
    """군집 재표본에서 mean(d|약세) − mean(d|비약세) 분포의 2.5·97.5 백분위."""
    rng = np.random.default_rng(seed)
    ids = np.unique(cid)
    sb = np.array([d[(cid == c) & bear].sum() for c in ids]); nb = np.array([((cid == c) & bear).sum() for c in ids])
    sn = np.array([d[(cid == c) & ~bear].sum() for c in ids]); nn = np.array([((cid == c) & ~bear).sum() for c in ids])
    pick = rng.integers(0, len(ids), size=(n, len(ids)))
    with np.errstate(invalid="ignore", divide="ignore"):
        stat = sb[pick].sum(1) / nb[pick].sum(1) - sn[pick].sum(1) / nn[pick].sum(1)
    stat = stat[np.isfinite(stat)]
    return float(np.percentile(stat, 2.5)), float(np.percentile(stat, 97.5))


def _pct(x) -> float:
    return round(float(x) * 100, 2)


def analyze(rows) -> dict:
    cid = clusters(pd.Series([r["date"] for r in rows]))
    bear = np.array([r["bear"] for r in rows])
    out = dict(n=len(rows), clusters=int(len(set(cid))), bear_n=int(bear.sum()))
    for tag, a, b in [("D3", "E2X3", "E0X3"), ("D1", "E2X1", "E0X1")]:
        d = np.array([r[a]["ret"] - r[b]["ret"] for r in rows])
        lo, hi = interaction_ci(d, bear, cid)
        res = dict(interaction=[_pct(d[bear].mean() - d[~bear].mean()) if bear.any() and (~bear).any() else None,
                                _pct(lo), _pct(hi)])
        for name, m in [("bear", bear), ("nonbear", ~bear), ("all", np.ones_like(bear))]:
            if m.sum() >= 2:
                l2, h2 = cluster_ci(d[m], cid[m])
                res[name] = [_pct(d[m].mean()), _pct(l2), _pct(h2), int(m.sum())]
        out[tag] = res
    for k in ("E0X1", "E0X3", "E2X1", "E2X3"):
        rs = [r[k] for r in rows]; ent = [x for x in rs if x["entered"]]
        out[k] = dict(mean=_pct(np.mean([x["ret"] for x in rs])), entry=round(len(ent) / len(rs), 2),
                      per_day=round(float(np.mean([x["ret"] / x["hold"] for x in ent])) * 100, 3) if ent else None,
                      bear_mean=_pct(np.mean([r[k]["ret"] for r in rows if r["bear"]])) if bear.any() else None)
    return out


def run(fetch: bool):
    rows = collect(load_new(fetch), NEW)
    res = {"새 시장": analyze(rows)}
    res["새 시장"]["by_market"] = {
        m: dict(n=len(g), bear=int(sum(r["bear"] for r in g)),
                D3=_pct(np.mean([r["E2X3"]["ret"] - r["E0X3"]["ret"] for r in g])))
        for m in NEW.values() if (g := [r for r in rows if r["market"] == m])}
    t = res["새 시장"]
    res["verdict"] = dict(primary=bool(t["D3"]["interaction"][1] > 0),
                          bear_D3=bool("bear" in t["D3"] and t["D3"]["bear"][1] > 0),
                          primary_D1=bool(t["D1"]["interaction"][1] > 0),
                          bear_D1=bool("bear" in t["D1"] and t["D1"]["bear"][1] > 0))
    # 참고: 이미 본 기존 7개 대상(판정에 쓰지 않음)
    old = collect(rules.load_prices(False), rules.SYMBOLS)
    res["기존 7개(참고)"] = analyze(old)
    res["events"] = [dict(symbol=r["symbol"], date=r["date"].date().isoformat(), bear=r["bear"],
                          **{k: round(r[k]["ret"] * 100, 2) for k in ("E0X1", "E0X3", "E2X1", "E2X3")}) for r in rows]
    (HERE / "markets.json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for g in ("새 시장", "기존 7개(참고)"):
        x = res[g]
        print(g, x["n"], x["clusters"], "약세", x["bear_n"], "D3", x["D3"], "D1", x["D1"])
    print(res["새 시장"]["by_market"])
    print("판정", res["verdict"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--fetch", action="store_true")
    run(cli.parse_args().fetch)
