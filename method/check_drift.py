"""Synthetic recovery and clock-independent turn bounds."""
from itertools import product
import numpy as np
from drift import design, minimax, reversals, generate
import pandas as pd


def check():
    t=np.linspace(0,1,251)
    a=design(t,12)
    wave=7+41*t+10*np.sin(2*np.pi*4*t)+3*np.cos(2*np.pi*11*t)
    level=np.round(wave)
    step=np.r_[0,np.cumsum(np.round(np.diff(wave)))]
    for y,which in [(level,False),(step,True)]:
        result=minimax(a,y,which)
        assert result["error"]<=.5000001
        assert minimax(a,y,not which)["error"]>.5001
        assert reversals(y,0)<=24
    assert reversals([0,1,1,0,-2,0,0,1],0)==2
    for vals in product(range(4),repeat=4):
        minimum=min(reversals(np.add(vals,e),0) for e in product([-1,0,1],repeat=4))
        assert reversals(vals,1)==minimum
    dates=pd.date_range("1960-01-01","2027-01-10",freq="B")
    p=pd.Series(np.exp(np.arange(len(dates))*.0002+np.sin(np.arange(len(dates))*.01)),index=dates)
    a=generate(p,2026)
    p.loc["2025-12-12":]*=99
    p.loc[:"1970-12-10"]*=7
    b=generate(p,2026)
    np.testing.assert_array_equal(a[0],b[0])
    assert a[1:]==b[1:]
    print("Recovery, cross-mechanism rejection, 256 uncertainty checks and date isolation OK")


if __name__=="__main__":
    check()
