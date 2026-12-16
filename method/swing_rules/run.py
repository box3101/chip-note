"""스윙 규칙 3개 판정 실행 → results.json."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

import data
import swing as S

HERE = Path(__file__).resolve().parent
RESULT = HERE / "results.json"


def mdd(r) -> float:
    eq = np.exp(np.cumsum(np.r_[0.0, r]))
    return float(1 - (eq / np.maximum.accumulate(eq)).min())


def runs(p):
    """보유 구간 (시작, 끝+1) 목록. 보고용이라 원형으로 잇지 않는다."""
    d = np.diff(np.r_[0, p, 0])
    return list(zip(np.where(d == 1)[0], np.where(d == -1)[0]))


def report_stats(ret, pos) -> dict:
    rr = runs(pos)
    tr = np.array([ret[a:b].sum() - S.COST for a, b in rr])
    daily = pos * ret
    for a, _ in rr:
        daily[a] -= S.COST  # 비용은 진입 구간에 한 번
    return {"trades_list": len(rr), "win": float((tr > 0).mean()) if len(tr) else None,
            "avg_trade": float(tr.mean()) if len(tr) else None,
            "avg_hold": float(np.mean([b - a for a, b in rr])) if rr else None,
            "exposure": float(pos.mean()), "ann": float(daily.mean() * 252), "mdd": mdd(daily)}


def evaluate(df: pd.DataFrame, win) -> dict:
    o = df.open
    ret = np.log(o.shift(-1) / o).iloc[:-1]
    nxt = o.index[1:]
    # 시작 시가와 끝 시가가 모두 구간 안인 것만
    m = (ret.index >= pd.Timestamp(win[0])) & (nxt <= pd.Timestamp(win[1]))
    rw = ret[m].to_numpy()
    out = {"BH": {"ann": float(rw.mean() * 252), "mdd": mdd(rw), "n": int(len(rw))}}
    ks = S.shifts(len(rw))
    for name in S.RULES:
        pw = S.positions(df, name)[m]
        real = S.stat(rw, pw)
        fake = S.placebo(rw, pw, ks)
        row = {"stat": real, "excess_per_trade": S.excess_per_trade(rw, pw),
               "trades": S.trades(pw), "p": S.rank_p(real, fake),
               "placebo_median": float(np.median(fake)),
               "placebo_q95": float(np.quantile(fake, 0.95))}
        row.update(report_stats(rw, pw.copy()))
        out[name] = row
    return out


def main():
    df = data.load()
    conf = evaluate(df, S.CONFIRM)
    ok = S.holm([conf[n]["p"] for n in S.RULES])
    for n, o in zip(S.RULES, ok):
        enough = conf[n]["trades"] >= S.MIN_TRADES
        conf[n].update({"holm": bool(o), "enough": enough, "pass": bool(o and enough)})
    ref = evaluate(df, S.REFERENCE)
    RESULT.write_text(json.dumps({"confirm": conf, "reference": ref}, indent=1), encoding="utf-8")
    for label, d in (("확인 2015-2026", conf), ("참고 2004-2014", ref)):
        print(label, "BH", {k: round(v, 3) for k, v in d["BH"].items()})
        for n in S.RULES:
            v = d[n]
            print(f"  {n}: 지표 {v['stat']:+.2f} 매매당초과 {v['excess_per_trade']:+.4f} p={v['p']:.3f} 매매 {v['trades']} "
                  f"승률 {v['win']} 평균 {v['avg_trade']} 보유일 {v['avg_hold']} "
                  f"보유비율 {v['exposure']:.2f} 연 {v['ann']:+.3f} MDD {v['mdd']:.2f}"
                  + (f" 통과={v['pass']}" if "pass" in v else ""))


if __name__ == "__main__":
    main()
