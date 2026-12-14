"""Re-run period and alternative formula checks only on the early chart segments."""
from pathlib import Path
import sys

import numpy as np
import pandas as pd

from money_reference import R, FILES, price, trace, insider, money


def alternatives(p):
    c,h,l = p.close,p.high,p.low
    typical = (c+h+l)/3
    flow = typical*p.volume
    plus = flow.where(typical.diff()>0,0.).rolling(14).sum()
    minus = flow.where(typical.diff()<0,0.).rolling(14).sum()
    prev = c.shift()
    wad = pd.Series(np.where(c>prev,c-np.minimum(prev,l),np.where(c<prev,c-np.maximum(prev,h),0)),index=c.index)
    return {"MFI14":100*plus/(plus+minus),"WAD14":wad.rolling(14).sum(),
            "price14":c.diff(14),"body14":insider(p),"body21":insider(p,21)}


def main(root):
    for s in FILES:
        p = price(root,s)
        y = trace(root,s,p).loc[:R["dates"][s]]
        x = p.close-p.open
        scores = {n:y.diff().corr(x.diff(n).reindex(y.index)) for n in range(3,31)}
        n = max(scores,key=lambda k:abs(scores[k]))
        print(s,"change lag",n,round(scores[n],4),
              {k:round(y.corr(x),4) for k,x in alternatives(p).items()})
        if s in ("IBM","EXPE","WMT"):
            errors = {j:(money(p,n,j).reindex(y.index)-y).abs().mean() for j in range(10,210)}
            print("range, MAE",sorted(errors.items(),key=lambda item:item[1])[:3])


if __name__=="__main__":
    main(Path(sys.argv[1]))
