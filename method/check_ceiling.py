"""Synthetic identities, negative controls and price cut-off tests."""
import numpy as np
from ceiling import project, paths, free_basis
from lags import history
from ranked import day
from ripple import filter_moves

t=np.arange(91)
s=np.sin(t*.2)
u=np.cos(t*.43)
assert abs(project(np.array([s,u]),3*s+u+2,True)["bound"]-1)<1e-10
assert abs(project(np.array([s,u]),3*s-u,False)["bound"]-1)<1e-10
assert project(np.array([s,u]),3*s-u,True)["bound"]<.99
assert project(np.array([s]),-s,True)["bound"] is None
for n,missing in [(251,1),(250,0),(258,0)]:
    rng=np.random.default_rng(21)
    def path(k):
        return np.r_[0,filter_moves(rng.normal(size=n),k).cumsum()][missing:]
    X=free_basis(n,missing)
    assert abs(project(X,path(36),False)["bound"]-1)<1e-10
    assert project(X,path(76),False)["bound"]<.99
d,p=history()
for year in [2023,2024,2026]:
    use=d<=day(f"{year-1}-12-11")
    changed=p.copy()
    changed[~use]+=1234567
    first=paths(d,p,year)
    for check in [paths(d[use],p[use],year),paths(d,changed,year)]:
        for key in first:
            np.testing.assert_array_equal(first[key],check[key])
print("Signed, cone, zero projection, endpoint, frequency and price isolation tests passed")
