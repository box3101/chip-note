"""Small brute-force gold standard independent of the accelerated sweep."""
from itertools import combinations
import numpy as np
from transfer import scan, apply_rule, shared, rotations


def check():
    rng = np.random.default_rng(133)
    x = rng.normal(size=(8, 100)).cumsum(1)
    y = x[[0, 2, 7]].mean(0)
    a = scan(x, y)
    assert a["best"] == (0, 2, 7)
    diff = lambda v: v[5:] - v[:-5]
    def slow(target):
        return [np.corrcoef(diff(x[list(ids)].mean(0)), target)[0, 1]
                for ids in combinations(range(len(x)), 3)]
    np.testing.assert_allclose(a["r"], slow(diff(y)), atol=1e-12)
    control = rotations(a)
    expected = [max(slow(np.roll(diff(y), i))) for i in range(6, len(y)-10)]
    np.testing.assert_allclose(control, expected, atol=1e-12)
    keys = [12, 7, 5, 2, 11, 10, 6, 1]
    other = keys[::-1]
    rule = [12, 5, 1]
    assert apply_rule(rule, other) == [7, 5, 0]
    assert apply_rule(rule, other[1:]) is None
    b = scan(x[::-1], y)
    ids, score = shared([a, b], [keys, other])
    assert sorted(ids) == sorted(rule) and abs(score-1)<1e-10
    noisy = scan(x, y+rng.normal(0, 0.05, y.size))
    assert noisy["best"] == a["best"]
    changed = scan(x[::-1], -y)
    shared([a, changed], [keys, other])
    assert [keys[i] for i in a["best"]] == rule
    print("Synthetic recovery, brute force, rotations, missing shifts and isolation OK")


if __name__ == "__main__":
    check()
