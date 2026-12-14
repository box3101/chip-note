"""Changing unseen prices must leave selection and every projected line unchanged."""
import numpy as np
from analog import archive
from lags import history
from ranked import build, day, YEARS

d,p=history()
for year in YEARS:
    original=build(d,p,year)
    future=d>day(f"{year-1}-12-11")
    changed=p.copy()
    changed[future]+=197371
    altered=build(d,changed,year)
    trimmed=build(d[~future],p[~future],year)
    for a,b,c in zip(original,altered,trimmed,strict=True):
        np.testing.assert_array_equal(a,b)
        np.testing.assert_array_equal(a,c)
    ranks,paths,raw,random=original
    assert ranks.shape==(4,55) and raw.shape[0]==55 and random.shape[0]==1000
    assert paths.shape==(9,raw.shape[1])
    assert np.allclose(paths[-1],raw.mean(0),atol=1e-11)
    base=(archive("oak-data.js")["rows"][0] if year==2024 else
          next(r for r in archive("ripple-data.js") if r["year"]==year))
    assert (year-2-np.argsort(-ranks[0])[:5]).tolist()==base["years"]
    assert np.allclose(paths[0],base["cases"]["sign36"]["path"],rtol=0,atol=1e-11)
    for k,scores in enumerate(ranks):
        order=np.argsort(-scores)
        for j,subset in enumerate((order[:5],order[-5:])):
            assert np.allclose(paths[2*k+j],raw[subset].mean(0),rtol=0,atol=1e-11)
print("All cutoffs, baseline paths and upper/lower selections verified")
