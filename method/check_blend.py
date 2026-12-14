"""Sanity checks independent of the observed forecast."""
import numpy as np
from blend import formulas, fit, upper

rng = np.random.default_rng(403)
p = np.exp(.02*rng.normal(size=(300,3))).cumprod(axis=0)
s = np.array([.7,.5,.3])
def paths(x):
    return formulas(x, x[129], x[:130], s)

v = paths(p)
rescaled = paths(p*[.1, 13, 41])
for name in v:
    assert abs(v[name][129]-100)<1e-9
    if name!='raw':
        np.testing.assert_allclose(v[name], rescaled[name])
assert not np.allclose(v['raw'],rescaled['raw'])
y = 30-1.1*v['mean']
left = np.arange(len(y))<129
np.testing.assert_allclose(fit(v['mean'], y, left), y)
other = y.copy()
other[~left] += 1234
np.testing.assert_array_equal(fit(v['mean'], y, left),fit(v['mean'], other, left))
assert abs(upper(p, p@np.array([1.,-.2,.4]))-1)<1.e-10
print('Scale, holdout isolation and exact free-coefficient recovery OK')
