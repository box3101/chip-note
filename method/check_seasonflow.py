"""Past-only calendar paths, delayed breakouts and false alignment checks."""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from absorb import sources
from seasonflow import forecast, breakout, screen, random_filter

dates=pd.bdate_range("2012-01-01","2021-06-30")
p=pd.Series(np.linspace(1,20,len(dates)),index=dates)
cut=pd.Timestamp("2020-02-29")
y,anchors=forecast(p,cut)
assert len(y)==64 and y[0]==0 and y[-1]>0
assert len(anchors)==8 and anchors[-1]=="2019-02-28"
p.loc[p.index>cut]=.01
np.testing.assert_array_equal(forecast(p,cut)[0],y)
assert forecast(p,"2014-03-01")[0] is None
gap=p.drop(p.loc["2018-02-14":"2018-02-28"].index)
assert len(forecast(gap,cut)[1])==7
assert breakout([10]*20+[11]+[10]*54)==20
assert breakout([10]*21+[11]+[10]*53) is None
assert breakout([10]*11+[10,11]+[10]*62)==12
assert not screen(np.r_[0,20,np.ones(62)],12)
assert screen(np.r_[0,20,np.ones(62)],11)
assert random_filter(p,cut,anchors,12,42).all()
print("Leap day, missing anchor, future truncation, cutoff and remaining horizon OK")

# Optional local-only input to the independent JavaScript replay.
if len(sys.argv)>1:
    root=Path(sys.argv[1])
    with (root/"seasonflow-audit.ndjson").open("w",encoding="utf8") as out:
        for code,_,raw in sources(root):
            p=raw.loc[raw.volume>0,["open","close"]]
            obs=p.to_json(orient="split",date_unit="s",double_precision=14)
            out.write(code+" "+obs+"\n")
