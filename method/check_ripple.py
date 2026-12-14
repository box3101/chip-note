"""Signal and isolation checks for the matched-year experiment."""
import numpy as np
from ripple import filter_moves, library, history, profile, simulate


def check():
    t=np.arange(250)/250
    low=.25+np.sin(2*np.pi*11*t)
    high=.5*np.cos(2*np.pi*29*t)
    z=low+high
    np.testing.assert_allclose(filter_moves(z,12),low,atol=1e-12)
    np.testing.assert_allclose(filter_moves(z,36),z,atol=1e-12)
    for k in (12,36,0):
        a=filter_moves(z,k)
        assert abs(a.sum()-z.sum())<1e-9
        np.testing.assert_allclose(np.roll(a,6),filter_moves(np.roll(z,6),k),atol=1e-12)
    manual=np.array([sum(z[(i+j)%250] for j in range(-2,3))/5 for i in range(250)])
    np.testing.assert_allclose(filter_moves(z,0),manual)
    np.testing.assert_allclose(profile(z),profile(7*z+4),atol=1e-12)
    a=simulate(np.tile(z,(1000,1)),z,False)
    assert a["distance"]<1e-10
    for year in [2023,2026]:
        days,p=history()
        cut=int(np.datetime64(f"{year-1}-12-11").astype(int))
        r,x=library(days,p,year)
        p[days>cut]+=9000000
        s,y=library(days,p,year)
        np.testing.assert_array_equal(r,s)
        np.testing.assert_array_equal(x,y)
        assert x.shape==(55,251 if year==2026 else 259)
    print("Frequency isolation, circular smoothing, ACF, known profile and cutoff checks OK")


if __name__=="__main__":
    check()
