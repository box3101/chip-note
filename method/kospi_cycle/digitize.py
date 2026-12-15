"""코스피 사이클 전망 그림에서 파란 예측선을 주 단위로 측정한다."""
from __future__ import annotations

import argparse
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
IMAGE = ROOT / ".research" / "kospi-cycle-ep12-2026-11-02.png"
OUT = ROOT / ".research" / "kospi_cycle"

# 그림에서 측정한 월 라벨 중심 x (각 달 1일)
MONTH_LABEL_X = [290.0, 345.5, 402.0, 452.0, 508.0, 563.0, 619.0,
                 673.5, 729.0, 785.0, 840.0, 896.0, 950.5, 1006.5]
MONTH_STARTS = [date(2025, 12, 1)] + [date(2026, m, 1) for m in range(1, 13)] + [date(2027, 1, 1)]
NOW = date(2026, 11, 2)
NOW_X = 897
GRID_Y = {9000: 224.0, 4000: 461.5}
PLOT = dict(x0=260, x1=1060, y0=190, y1=492)


def fit_x_axis(label_x=MONTH_LABEL_X, starts=MONTH_STARTS):
    days = np.array([(d - starts[0]).days for d in starts], float)
    slope, intercept = np.polyfit(days, np.asarray(label_x, float), 1)
    return float(intercept), float(slope)


def date_to_x(d: date, axis) -> float:
    return axis[0] + axis[1] * (d - MONTH_STARTS[0]).days


def y_to_value(y: float) -> float:
    pitch = (GRID_Y[4000] - GRID_Y[9000]) / 5000
    return 4000 + (GRID_Y[4000] - y) / pitch


def blue_mask(rgb):
    r, g, b = (rgb[..., i].astype(int) for i in range(3))
    m = (b > 150) & (r < 80) & (g < 110)
    out = np.zeros_like(m)
    sl = (slice(PLOT["y0"], PLOT["y1"]), slice(PLOT["x0"], PLOT["x1"]))
    out[sl] = m[sl]
    return out


def column_trace(mask):
    """열마다 파란 픽셀 y 중앙값. 빈 열은 버린다."""
    xs, ys = [], []
    for x in range(mask.shape[1]):
        hit = np.nonzero(mask[:, x])[0]
        if hit.size:
            xs.append(x); ys.append(float(np.median(hit)))
    return np.asarray(xs, float), np.asarray(ys, float)


def weekly_target(xs, ys, axis, now: date = NOW) -> pd.DataFrame:
    first = MONTH_STARTS[0] + timedelta(days=int(np.ceil((xs.min() - axis[0]) / axis[1])))
    first += timedelta(days=(7 - first.weekday()) % 7)  # 다음 월요일
    rows, d = [], first
    while date_to_x(d, axis) <= xs.max():
        x = date_to_x(d, axis)
        y = float(np.interp(x, xs, ys))
        rows.append(dict(date=d.isoformat(), x=round(x, 2), y=round(y, 2),
                         value=round(y_to_value(y), 1),
                         segment="fit" if d <= now else "holdout"))
        d += timedelta(days=7)
    df = pd.DataFrame(rows)
    df["z"] = ((df.value - df.value.mean()) / df.value.std(ddof=0)).round(4)
    return df


def overlay(image_path: Path, df: pd.DataFrame, dest: Path):
    im = Image.open(image_path).convert("RGB")
    draw = ImageDraw.Draw(im)
    for x, y, seg in zip(df.x, df.y, df.segment):
        c = (230, 0, 0) if seg == "fit" else (255, 140, 0)
        draw.ellipse([x - 3, y - 3, x + 3, y + 3], outline=c, width=2)
    im.save(dest)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--image", type=Path, default=IMAGE)
    cli.add_argument("--out", type=Path, default=OUT)
    args = cli.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    axis = fit_x_axis()
    assert abs(date_to_x(NOW, axis) - NOW_X) <= 3, "x 눈금 보정 실패"
    rgb = np.array(Image.open(args.image).convert("RGB"))
    xs, ys = column_trace(blue_mask(rgb))
    df = weekly_target(xs, ys, axis)
    df.to_csv(args.out / "target.csv", index=False)
    overlay(args.image, df, args.out / "overlay.png")
    print(f"주 {len(df)}개 (맞추기 {sum(df.segment == 'fit')}, 채점 {sum(df.segment == 'holdout')})"
          f" {df.date.iloc[0]} ~ {df.date.iloc[-1]}, 열 {len(xs)}개")


if __name__ == "__main__":
    main()
