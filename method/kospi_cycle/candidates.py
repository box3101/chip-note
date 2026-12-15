"""고정 후보 시세로 코스피 사이클선 모양을 재현할 수 있는지 채점한다."""
from __future__ import annotations

import argparse
import json
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

import scoring

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / ".research" / "kospi_cycle"
PRICES = WORK / "prices"

# 시험 전에 고정한 후보 (스펙 3.2)
SYMBOLS = {
    "WTI": "CL=F", "브렌트": "BZ=F",
    "다우": "^DJI", "S&P500": "^GSPC", "나스닥": "^IXIC", "반도체": "^SOX",
    "코스피": "^KS11", "삼성전자": "005930.KS", "SK하이닉스": "000660.KS",
    "원달러": "KRW=X", "미10년물": "^TNX",
}
START, END = "2015-01-05", "2027-02-01"
LAST_KNOWN = pd.Timestamp("2026-10-26")  # 11월 2일 기준 시점에 종가가 확정된 마지막 주


def parse_weekly(raw) -> pd.Series:
    r = raw["chart"]["result"][0]
    off = pd.to_timedelta(r["meta"]["gmtoffset"], unit="s")
    # 서머타임 차이(±1시간)로 일요일 밤이 되는 경우를 막기 위해 12시간 더한 뒤 월요일로 내림
    ts = pd.to_datetime(r["timestamp"], unit="s") + off + pd.Timedelta(hours=12)
    days = ts.normalize() - pd.to_timedelta(ts.weekday, unit="D")
    s = pd.Series(r["indicators"]["quote"][0]["close"], index=days, dtype=float).dropna()
    return s[~s.index.duplicated(keep="last")]


def fetch_weekly(symbol: str, start: datetime = datetime(2014, 12, 29, tzinfo=timezone.utc)) -> pd.Series:
    p1 = int(start.timestamp())
    p2 = int(datetime(2026, 12, 16, tzinfo=timezone.utc).timestamp())
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol)}"
           f"?period1={p1}&period2={p2}&interval=1wk")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as res:
        return parse_weekly(json.load(res))


def load_prices(fetch: bool) -> dict[str, pd.Series]:
    PRICES.mkdir(parents=True, exist_ok=True)
    out = {}
    for name, sym in SYMBOLS.items():
        path = PRICES / f"{sym.replace('^', '').replace('=', '_')}.csv"
        if fetch or not path.exists():
            fetch_weekly(sym).rename("close").to_csv(path, index_label="date")
        s = pd.read_csv(path, index_col="date", parse_dates=True)["close"]
        out[name] = s
    return out


def align_panel(series: dict[str, pd.Series], start=START, end=END):
    index = pd.date_range(start, end, freq="W-MON")
    return {k: v.reindex(index).to_numpy(float) for k, v in series.items()}, index


def rank_candidates(panel: dict, target_fit, fit_idx) -> list[dict]:
    rows = []
    for name, series in panel.items():
        for form, lead, v in scoring.variants(series):
            seg = v[fit_idx]
            rows.append(dict(name=name, form=form, lead=lead,
                             r_fit=scoring.pearson(target_fit, seg),
                             timing_fit=scoring.timing_error(target_fit, seg)))
    rows = [r for r in rows if r["r_fit"] == r["r_fit"]]
    return sorted(rows, key=lambda r: -r["r_fit"])


def holdout_values(series, form: str, lead: int, hold_idx, index):
    """예측 구간 값. 출처 주가 LAST_KNOWN 이후면 그 시점엔 몰랐던 값이므로 NaN."""
    base = np.asarray(series, float) if form == "raw" else scoring.detrend(series)
    v = scoring.shift_forward(base, lead)[hold_idx].copy()
    src_week = index[hold_idx] - pd.to_timedelta(7 * lead, unit="D")
    v[np.asarray(src_week > LAST_KNOWN)] = np.nan
    return v, float(np.mean(~np.isnan(v)))


def mask_png(values, path: Path, width=800, height=300):
    """REA 대조용 이진 마스크: 값의 최소~최대를 높이에 맞춰 흰 바탕 검은 선."""
    from PIL import Image, ImageDraw
    v = np.asarray(values, float); ok = ~np.isnan(v)
    lo, hi = v[ok].min(), v[ok].max()
    xs = np.linspace(10, width - 10, len(v))
    ys = height - 10 - (v - lo) / (hi - lo) * (height - 20)
    im = Image.new("RGB", (width, height), "white"); d = ImageDraw.Draw(im)
    pts = [(float(x), float(y)) for x, y, k in zip(xs, ys, ok) if k]
    d.line(pts, fill="black", width=3)
    im.save(path)


def run(fetch: bool, sets: int):
    target = pd.read_csv(WORK / "target.csv", parse_dates=["date"])
    panel, index = align_panel(load_prices(fetch))
    pos = {d: i for i, d in enumerate(index)}
    fit = target[target.segment == "fit"]; hold = target[target.segment == "holdout"]
    fit_idx = np.array([pos[d] for d in fit.date]); hold_idx = np.array([pos[d] for d in hold.date])
    rows = rank_candidates(panel, fit.value.to_numpy(), fit_idx)
    threshold, _ = scoring.null_threshold(fit.value.to_numpy(), fit_idx, len(panel), len(index),
                                          sets=sets, seed=20261215)

    def score_hold(row):
        v, cov = holdout_values(panel[row["name"]], row["form"], row["lead"], hold_idx, index)
        return dict(row, coverage=cov, r_hold=scoring.pearson(hold.value.to_numpy(), v),
                    timing_hold=scoring.timing_error(hold.value.to_numpy(), v, gap=2))

    best = score_hold(rows[0])
    full = [r for r in rows if holdout_values(panel[r["name"]], r["form"], r["lead"], hold_idx, index)[1] == 1.0]
    best_full = score_hold(full[0]) if full else None

    # 실제 코스피: 종가가 확정된 주(2026-11-02 ~ 2026-12-07)
    k = pd.Series(panel["코스피"], index=index)
    weeks = [d for d in hold.date if d <= pd.Timestamp("2026-12-07")]
    real = target[target.date.isin([pd.Timestamp("2026-11-02")] + weeks)][["date", "value"]].copy()
    real["kospi"] = [k[d] for d in real.date]
    same = (np.sign(real.value.diff()) == np.sign(real.kospi.diff())).tolist()
    real["same_direction"] = [None] + [bool(x) for x in same[1:]]  # 첫 주는 비교 대상 없음

    WORK.mkdir(parents=True, exist_ok=True)
    mask_png(target.value.to_numpy(), WORK / "mask-target.png")
    b = rows[0]
    base = panel[b["name"]] if b["form"] == "raw" else scoring.detrend(panel[b["name"]])
    all_idx = np.array([pos[d] for d in target.date])
    mask_png(scoring.shift_forward(base, b["lead"])[all_idx], WORK / "mask-best.png")

    clean = lambda x: None if isinstance(x, float) and x != x else x
    result = dict(
        target_weeks=len(target), fit_weeks=len(fit), holdout_weeks=len(hold),
        tests=len(rows), null_sets=sets, null_q95=threshold,
        passes_null=rows[0]["r_fit"] > threshold,
        top15=[{k2: clean(v2) for k2, v2 in r.items()} for r in rows[:15]],
        best_holdout={k2: clean(v2) for k2, v2 in best.items()},
        best_full_coverage=None if best_full is None else {k2: clean(v2) for k2, v2 in best_full.items()},
        actual_kospi=[dict(date=d.date().isoformat(), line=float(v), kospi=float(kk),
                           same_direction=None if s is None else bool(s))
                      for d, v, kk, s in zip(real.date, real.value, real.kospi, real.same_direction)],
    )
    dest = ROOT / "method" / "kospi_cycle" / "results.json"
    dest.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"시험 {len(rows)}개, 1등 {rows[0]['name']} {rows[0]['form']} {rows[0]['lead']}주 "
          f"r={rows[0]['r_fit']:.3f}, 무작위 95%={threshold:.3f}, 통과={result['passes_null']}")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--sets", type=int, default=1000)
    a = cli.parse_args()
    run(a.fetch, a.sets)
