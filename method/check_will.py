"""State changes and execution must be causal."""
import numpy as np
import pandas as pd
from willtrend import trail, line, simulate

m=np.array([10.,12.,11.,10.,8.,7.,8.,11.])
d=np.array([2.,3.,1.,1.,1.,2.,1.,1.])
v,side=trail(m,d,m)
np.testing.assert_array_equal(v,[8,9,11,11,9,9,8,10])
np.testing.assert_array_equal(side,[1,1,1,0,0,0,0,1])
idx=pd.bdate_range('2010-01-01',periods=500)
p=pd.DataFrame({'close':100+np.sin(np.arange(500)/8)*10},index=idx)
p['high']=p.close+2
p['low']=p.close-1
p['open']=p.close+.1
a,signal=line(p)
assert a.iloc[:66].isna().all() and a.iloc[66:].notna().all()
for n in [67,200,399]:
    b,s=line(p.iloc[:n])
    np.testing.assert_allclose(b,a.iloc[:n])
    np.testing.assert_array_equal(s,signal.iloc[:n])
q=p.iloc[:5].copy()
q['open']=[100.,120.,200.,160.,90.]
q['close']=q.open
state=pd.Series([False,True,True,False,False],index=q.index)
out=simulate(q,state,'2010','2010',fee=0)
assert out['n']==1 and out['avg']==-55 and out['total']==-55
assert out['worst']['entry']==str(q.index[2].date()) and out['worst']['exit']==str(q.index[4].date())
print('Warmup, equality, flips, tail erasure and next open OK')
