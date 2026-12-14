"""Small independent brute-force control for the annual three-frequency search."""
from itertools import combinations
import numpy as np
from spectrum import search, design, lag, correlation


def check():
    bins = np.array([3, 4, 5, 7, 12, 30, 59, 121, 195])
    t = np.arange(251)*1.44
    selected = [7, 30, 121]
    y = .1*t + np.sin(t[:, None]*2*np.pi*np.array(selected)/5478).sum(1)
    ids, path, _ = search(t, y, bins)
    assert ids == selected and np.allclose(y-y[0], path)
    y = np.random.default_rng(87).normal(size=len(t)).cumsum()
    ids, path, _ = search(t, y, bins)
    values = {}
    for tri in combinations(bins, 3):
        x = design(t, tri)
        change = lag(x)
        beta = np.linalg.lstsq(change.T, lag(y), rcond=None)[0]
        values[tri] = correlation(beta@change, lag(y))
    assert tuple(ids)==max(values, key=values.get)
    assert np.isclose(correlation(lag(path), lag(y)), max(values.values()))
    from spectrum_null import maxima
    y2 = np.arange(len(t))*.1 + np.sin(2*np.pi*30*t/5478)
    scores = maxima(t, np.array([y,y2]), bins)
    np.testing.assert_allclose(scores, [max(values.values()), 1], atol=1e-7)
    print("Exact recovery and 84 direct fits OK")


if __name__=="__main__":
    check()
