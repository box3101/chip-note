"""추세 규칙 3개 판정 실행 → results.json."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "macro_lead"))
import data  # noqa: E402  2단계 코스피 캐시 재사용
import rules as R  # noqa: E402

RESULT = HERE / "results.json"


def summary(r: pd.Series, pos: pd.Series) -> dict:
    return {"ann": float(r.mean() * 252), "mdd": R.mdd(r), "sharpe": R.sharpe(r),
            "trades": int(np.abs(np.diff(pos.to_numpy())).sum()),
            "exposure": float(pos.mean()), "n": int(len(r))}


def evaluate(open_, close, win, placebo: bool):
    ret = R.interval_returns(open_)
    nxt = open_.index[1:]  # 각 구간이 끝나는 시가 날짜
    # 시작 시가와 끝 시가가 모두 구간 안인 것만
    m = (ret.index >= pd.Timestamp(win[0])) & (nxt <= pd.Timestamp(win[1]))
    rw = ret[m]
    out = {"BH": summary(rw, pd.Series(np.ones(len(rw)), index=rw.index))}
    for name, fn in R.RULES.items():
        pos_all = R.positions(open_, fn(close))
        pw = pos_all[m]
        sr = R.apply(rw, pw, R.COST)  # 원형 전환 계산 (가짜 규칙과 같은 방식)
        row = summary(sr, pw)
        if placebo:
            f = R.placebo_stats(rw, pw, R.COST, R.shifts(len(rw)))
            row.update({"p": R.rank_p(row["sharpe"], f["sharpe"]),
                        "placebo_median": float(np.median(f["sharpe"])),
                        "placebo_q95": float(np.quantile(f["sharpe"], 0.95)),
                        # 참고: 평균 수익 p, 가짜 중 MDD 가 진짜 이하인 비율
                        "p_mean_ref": R.rank_p(float(sr.mean()), f["mean"]),
                        "mdd_placebo_share_ref": float((f["mdd"] <= row["mdd"]).mean())})
        out[name] = row
    return out


def main():
    k = data.load("KOSPI")
    conf = evaluate(k.open, k.close, R.CONFIRM, placebo=True)
    names = list(R.RULES)
    ok = R.holm([conf[n]["p"] for n in names])
    for n, o in zip(names, ok):
        conf[n]["holm"] = bool(o)
        conf[n]["mdd_better"] = conf[n]["mdd"] < conf["BH"]["mdd"]
        conf[n]["pass"] = bool(o and conf[n]["mdd_better"])
    ref = evaluate(k.open, k.close, R.REFERENCE, placebo=True)
    RESULT.write_text(json.dumps({"confirm": conf, "reference": ref}, indent=1), encoding="utf-8")
    for label, d in (("확인 2015-2026", conf), ("참고 2004-2014", ref)):
        print(label)
        for n, v in d.items():
            print(f"  {n}: 연{v['ann']:+.3f} MDD {v['mdd']:.2f} 샤프 {v['sharpe']:.2f} "
                  f"매매 {v['trades']} 보유 {v['exposure']:.2f}"
                  + (f" p={v['p']:.3f}" if "p" in v else "")
                  + (f" 통과={v['pass']}" if "pass" in v else ""))


if __name__ == "__main__":
    main()
