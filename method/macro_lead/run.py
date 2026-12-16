"""고르기(2004~2014) → candidates.json 커밋 → 확인(2015~2026-12-11).

사용: python run.py select   /   python run.py confirm
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import data
import stats as st

HERE = Path(__file__).resolve().parent
CAND = HERE / "candidates.json"
RESULT = HERE / "results.json"


def build():
    """조합마다 판정용(H주 신호 합, 1주 수익)과 참고용(신호, H주 수익) 표를 만든다."""
    kospi = data.load("KOSPI")
    weeks = {k: st.weekly(data.load(k).close) for k in st.ASSETS}
    fridays = pd.DatetimeIndex(sorted(set.intersection(*(set(w.index) for w in weeks.values()))))
    y1, ex1 = st.target(kospi.open, fridays, 1, with_exit=True)
    yh = {h: st.target(kospi.open, fridays, h, with_exit=True) for h in st.HORIZONS}
    rows = {}
    for a in st.ASSETS:
        for lb in st.LOOKBACKS:
            x = st.signal(weeks[a], lb, a).reindex(fridays)
            for h in st.HORIZONS:
                rows[f"{a}_L{lb}_H{h}"] = {
                    "judge": (st.hodrick_x(x, h), y1, ex1),
                    "ref": (x, *yh[h])}
    return rows


def window(x, y, ex, lo, hi):
    """구간 안 금요일 중 청산일도 구간 안인 것만."""
    m = ((x.index >= pd.Timestamp(lo)) & (ex <= pd.Timestamp(hi))
         & x.notna() & y.notna()).to_numpy()
    return x[m], y[m]


def stat(row, h, win):
    xs, ys = window(*row["judge"], *win)
    b, t, _, n = st.nw_t(xs, ys, 0)
    xr, yr = window(*row["ref"], *win)
    _, t_nw, r, n_ref = st.nw_t(xr, yr, h)
    return {"b": b, "t": t, "n": n, "r_ref": r, "t_nw_ref": t_nw, "n_ref": n_ref}


def do_select():
    out = {}
    for key, row in build().items():
        h = int(key.split("_H")[1])
        v = stat(row, h, st.SELECT)
        v.update({"pick": bool(abs(v["t"]) >= st.PICK_T), "sign": int(np.sign(v["t"]))})
        out[key] = v
    CAND.write_text(json.dumps(out, indent=1), encoding="utf-8")
    picks = [k for k, v in out.items() if v["pick"]]
    print("후보", len(picks), picks)


def do_confirm():
    sel = json.loads(CAND.read_text(encoding="utf-8"))
    rows = build()
    picks = [k for k, v in sel.items() if v["pick"]]
    allrows = {k: stat(row, int(k.split("_H")[1]), st.CONFIRM) for k, row in rows.items()}
    pvals = [st.one_sided_p(allrows[k]["t"], sel[k]["sign"]) for k in picks]
    ok = st.holm(pvals)
    survive = []
    for k, p, o in zip(picks, pvals, ok):
        same = int(np.sign(allrows[k]["t"])) == sel[k]["sign"]
        allrows[k].update({"p": p, "holm": bool(o), "pass": bool(o and same)})
        if o and same:
            survive.append(k)
    # 참고: 통과 신호의 상·하위 1/3 평균 H주 수익 차이 (경계는 고르기 구간 값)
    for k in survive:
        x, y, ex = rows[k]["ref"]
        xs0, _ = window(x, y, ex, *st.SELECT)
        lo_c, hi_c = xs0.quantile([1 / 3, 2 / 3])
        xs, ys = window(x, y, ex, *st.CONFIRM)
        allrows[k]["tercile_diff"] = float(ys[xs >= hi_c].mean() - ys[xs <= lo_c].mean())
    RESULT.write_text(json.dumps({"picks": picks, "survive": survive, "rows": allrows},
                                 indent=1), encoding="utf-8")
    print("후보", picks, "\n통과", survive)


if __name__ == "__main__":
    {"select": do_select, "confirm": do_confirm}[sys.argv[1]]()
