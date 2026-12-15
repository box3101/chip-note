import numpy as np
import pandas as pd
from october import simulate, season, mean_path
idx=pd.bdate_range("2021-10-01","2021-12-31")
prices=pd.DataFrame({"open":100., "close":100.},index=idx)
prices.iloc[10:13,1]=[101,103,98]
prices.iloc[11,0]=102
prices.iloc[13,0]=97
mask=np.zeros(len(idx),bool)
assert simulate(prices,10,len(idx)-1,mask) is None
mask[10]=True
r=simulate(prices,10,len(idx)-1,mask)
assert r["entry"]==str(idx[11].date()) and r["exit"]==str(idx[13].date())
assert abs(r["ret"]-100*(97/102-1))<1e-5
assert simulate(prices,10,10,mask) is None
assert season(prices,2021)==(10,len(idx)-1)
assert mean_path([]) is None
assert np.allclose(mean_path([[0.,2.],[0.,4.]]),np.linspace(0,3,51))
print("Entry, exit, no-trade, season bounds and past-only averaging OK")
