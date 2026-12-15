from datetime import date
import numpy as np
import digitize as dg


def test_x_axis_matches_red_line():
    axis = dg.fit_x_axis()
    assert abs(dg.date_to_x(dg.NOW, axis) - dg.NOW_X) <= 3
    assert 1.75 < axis[1] < 1.85  # 하루당 픽셀


def test_y_to_value_grid():
    assert dg.y_to_value(224.0) == 9000
    assert dg.y_to_value(461.5) == 4000


def test_trace_synthetic_line():
    img = np.full((720, 1280, 3), 255, np.uint8)
    for x in range(300, 1000):
        y = int(300 + 50 * np.sin(x / 60))
        img[y - 1:y + 2, x] = (0, 40, 200)
    xs, ys = dg.column_trace(dg.blue_mask(img))
    assert xs.min() == 300 and xs.max() == 999
    expect = 300 + 50 * np.sin(xs / 60)
    assert np.abs(ys - np.floor(expect)).max() <= 1


def test_weekly_target_mondays_and_segments():
    axis = dg.fit_x_axis()
    xs = np.arange(300, 1000, dtype=float)
    ys = np.full_like(xs, 300.0)
    df = dg.weekly_target(xs, ys, axis)
    days = [date.fromisoformat(d) for d in df.date]
    assert all(d.weekday() == 0 for d in days)
    assert set(df.segment) == {"fit", "holdout"}
    assert df.loc[df.date == "2026-11-02", "segment"].item() == "fit"
