"""Synthetic checks for an annual path obtained without a reference bitmap."""
import numpy as np
import pandas as pd
from natural import smooth, build, select, phase


def check():
    t = np.arange(365)/365
    low = np.sin(2*np.pi*t)+.4*np.cos(24*np.pi*t)
    excess = np.sin(26*np.pi*t)
    np.testing.assert_allclose(smooth(low+excess,12),low,atol=1e-12)
    dates = pd.date_range('1988-01-01','2012-01-01',freq='B')
    p = pd.Series(np.exp(np.random.default_rng(21).normal(size=len(dates)).cumsum()*.01),index=dates)
    assert select(p.index,2009,10,False).year.unique().tolist()==[1989,1999]
    assert select(p.index,2009,10,True).year.unique().tolist()==[1989,1999,2009]
    assert phase(pd.DatetimeIndex(['2008-01-01','2008-07-02'])).tolist()==[0.,.5]
    for mode in ('level','log','bridge','ema73','center73','sma73'):
        for clock in ('daily','linear'):
            a = build(p,'2009-06-25',2009,10,True,mode,clock)
            b = build(p.loc[:'2009-06-25'],'2009-06-25',2009,10,True,mode,clock)
            assert a.shape==(365,) and np.isfinite(a).all()
            np.testing.assert_array_equal(a,b)
    print('Annual isolation, leap years, decennial selection and frequency cutoff OK')


if __name__=='__main__':
    check()
