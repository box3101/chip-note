import numpy as np
import pandas as pd
from weekly_audit import forecast, windows, normalize, score, groups, masks


def history():
    idx = pd.date_range("2000-01-03", "2027-03-01", freq="W-MON")
    return pd.Series(np.exp(np.random.default_rng(94).normal(0,.02,len(idx)).cumsum()),index=idx)


def test_one_anchor():
    p = history()
    w = windows(p)
    assert w.shape == (20,62)
    assert np.allclose(w[:,49],0)
    assert np.isclose(w[-1,50],np.log(p["2025-11-10"]/p["2025-11-03"]))
    assert np.isclose(w[-1,48],np.log(p["2025-10-27"]/p["2025-11-03"]))
    assert groups()["C5"] == [2006,2011,2016,2021]


def test_boundary_and_scale():
    a = np.arange(62,dtype=float)
    b = a.copy()
    b[50:] *= 50
    assert np.allclose(normalize(a)[:50],normalize(b)[:50])
    assert normalize(a)[49] == 0
    assert score(a,a)["direction"] == 12
    assert score(a,a)["rmse"] == 0
    b[50] = 48
    assert score(b,a)["direction"] == 11


def test_erase_future():
    p = history()
    a = forecast(p)
    b = forecast(p.loc[:"2026-10-26"])
    assert len(a)==8
    for k in a:
        np.testing.assert_array_equal(a[k],b[k])


def test_masks(tmp_path):
    v = np.arange(62,dtype=float)
    m = masks(tmp_path,v,{"B20":v,"sine":-v})[0]["cases"]
    assert m["mean"]["png"]["changed"] == 0
    assert m["sine"]["png"]["changed"] > 0
