"""래리 사이클 선 7개 → 달력일 index 선 (스펙 2절)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import prices  # noqa: E402

EXTRA = ROOT / ".research" / "larry_unseen" / "extra"
WORK = ROOT / ".research" / "larry_timing"


def _js(path: Path):
    s = path.read_text(encoding="utf-8")
    i = min(j for j in (s.find("["), s.find("{")) if j >= 0)
    return json.loads(s[i:s.rstrip().rstrip(";").rfind(s[i] == "[" and "]" or "}") + 1])


# ===== 그림 측정 (reference_2020.py 방식) =====
def columns(path: Path, pick, y_max: int) -> np.ndarray:
    a = np.asarray(Image.open(path).convert("RGB")).astype(int)
    mask = pick(a)
    mask[y_max:, :] = False
    h = mask.shape[0]
    cols = np.full(mask.shape[1], np.nan)
    for x in range(mask.shape[1]):
        rows = np.flatnonzero(mask[:, x])
        if rows.size:
            cols[x] = h - np.median(rows)
    return cols


def measured(path, pick, y_max, ticks, first_month, sessions) -> pd.Series:
    """월 눈금 x 를 각 달 첫 거래일 순번에 직선으로 맞춰 열 → 날짜."""
    months = pd.period_range(first_month, periods=len(ticks), freq="M")
    firsts = [sessions[sessions.to_period("M") == m][0] for m in months]
    idx = np.array([sessions.get_loc(d) for d in firsts], float)
    b, a = np.polyfit(idx, ticks, 1)
    resid = float(np.abs(np.array(ticks) - (a + b * idx)).max())
    assert resid < 4, resid
    cols = columns(path, pick, y_max)
    xs = np.flatnonzero(np.isfinite(cols))
    pos = (xs - a) / b  # 거래일 순번(소수)
    ok = (pos >= 0) & (pos <= len(sessions) - 1)
    dates = pd.to_datetime(np.interp(pos[ok], np.arange(len(sessions)), sessions.asi8.astype(float)))
    s = pd.Series(cols[xs[ok]], index=dates.normalize())
    return s.groupby(level=0).mean()


def teal(a):
    return (a[:, :, 1] - a[:, :, 0] > 50) & (np.abs(a[:, :, 1] - a[:, :, 2]) < 30)


def orange(a):
    return (a[:, :, 0] > 200) & (a[:, :, 2] < 80) & (a[:, :, 1] > 90) & (a[:, :, 1] < 200)


# ===== 선 7개 =====
def to_daily(s: pd.Series) -> pd.Series:
    s = s.sort_index()
    s = s[~s.index.duplicated()]
    days = pd.date_range(s.index.min(), s.index.max())
    return s.reindex(days.union(s.index)).interpolate(method="time").reindex(days)


def load_all() -> dict[str, dict]:
    import reference_2020 as r20  # method/larry_unseen
    out = {}
    # L20: 2020 다우 Natural Cycle (거래일 보정)
    dji = prices.load("^DJI")
    cols = r20.red_columns(r20.IMG)
    ses = dji.loc["2019-11-01":"2021-02-28"].index
    days = pd.date_range("2020-01-01", "2020-12-31")
    xs, _, _ = r20.x_of_dates(ses, days)
    known = np.flatnonzero(np.isfinite(cols))
    v = np.interp(xs, known, cols[known])
    v[np.abs(xs[:, None] - known[None, :]).min(axis=1) > 2] = np.nan
    out["L20"] = dict(line=pd.Series(v, index=days).dropna(), market="^DJI", published="2020-01-01")
    # L23 / L26: trace-data + axis-data
    trace = {t["year"]: t for t in _js(ROOT / "trace-data.js")}
    axis = {t["year"]: t for t in _js(ROOT / "axis-data.js")}
    for y, name in [(2023, "L23"), (2026, "L26")]:
        s = pd.Series(np.asarray(trace[y]["values"], float), index=pd.to_datetime(axis[y]["dates"]))
        out[name] = dict(line=s, market="^DJI", published=f"{y}-01-01")
    # L24D / L24S: 새 측정
    out["L24D"] = dict(line=measured(EXTRA / "Dow-against-forecast-640pxWidth.png", teal, 445,
                                     [29, 73, 119, 163, 208, 256, 303, 347, 395, 443, 487, 538, 582, 628],
                                     "2023-12", dji.index),
                       market="^DJI", published="2024-01-01")
    spx = prices.load("^GSPC")
    out["L24S"] = dict(line=measured(EXTRA / "Chart-2-Results-640pxWidth.png", orange, 428,
                                     [39, 63, 90, 115, 142, 165, 191, 219, 244, 271, 297, 322, 348, 373,
                                      398, 425, 452, 476, 503, 530, 555, 584, 609, 634],
                                     "2023-02", spx.index),
                       market="^GSPC", published="2024-01-01")
    # N26: annual-data 엔비디아 적색 중기선 (lines[1])
    ad = _js(ROOT / "annual-data.js")
    out["N26"] = dict(line=pd.Series(np.asarray(ad["lines"][1]["trace"], float),
                                     index=pd.to_datetime(ad["dates"])),
                      market="NVDA", published="2026-01-01")
    # K26: EP.12 코스피 주봉 사이클선
    k = pd.read_csv(ROOT / ".research" / "kospi_cycle" / "target.csv", parse_dates=["date"])
    out["K26"] = dict(line=pd.Series(k["value"].to_numpy(float), index=k["date"]),
                      market="^KS11", published="2026-11-05")
    for v in out.values():
        v["line"] = to_daily(v["line"])
        v["published"] = pd.Timestamp(v["published"])
    return out


def overlay(name: str, line: pd.Series, path: Path, pick, y_max, ticks, first_month, sessions):
    """측정선을 원본 위에 초록 점으로 다시 그려 확인용으로 저장."""
    from PIL import ImageDraw
    im = Image.open(path).convert("RGB")
    d = ImageDraw.Draw(im)
    cols = columns(path, pick, y_max)
    for x in np.flatnonzero(np.isfinite(cols)):
        d.point((x, im.height - cols[x] - 5), fill=(0, 200, 0))
    WORK.mkdir(parents=True, exist_ok=True)
    im.resize((im.width * 2, im.height * 2)).save(WORK / f"overlay-{name}.png")


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "method" / "larry_unseen"))
    L = load_all()
    for k, v in L.items():
        s = v["line"]
        print(k, v["market"], s.index.min().date(), s.index.max().date(), len(s), int(s.isna().sum()))
    overlay("L24D", None, EXTRA / "Dow-against-forecast-640pxWidth.png", teal, 445, None, None, None)
    overlay("L24S", None, EXTRA / "Chart-2-Results-640pxWidth.png", orange, 428, None, None, None)
