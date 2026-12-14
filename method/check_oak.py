"""Synthetic alignment and isolation checks before scoring the new drawing."""
import numpy as np
from oak_test import positions, grid_error, extract, compare
from oak24 import dates_for


def check():
    times=dates_for("sessions")
    assert len(times)==252 and len(dates_for("weekdays"))==262
    t=np.arange(13)*100+45
    x=positions(times,t)
    assert x[0]==45 and x[-1]<1245 and np.all(np.diff(x)>0)
    assert x[times.index('2024-02-01')]==145
    assert grid_error(t,[20]*12)<1e-10
    assert grid_error(t,[21]+[20]*11)>0
    rgb=np.full((720,1450,3),255,dtype=int)
    rgb[201:204,95:1373]=[0,0,255]
    rgb[201:204,608:610]=255
    xs,mid,_=extract(rgb,100)
    assert xs[0]==95 and xs[-1]==1372 and np.all(mid==202)
    y=np.sin(np.arange(250)*.25)
    matrix=np.stack([y,-y,y])
    out=compare(matrix,y)
    assert abs(out["five"]-1)<1e-10 and out["random"]==1 and out["hits"]==out["total"]
    print("Tick mapping, 2024 calendars, masked gap, positive and negative controls OK")


if __name__=="__main__":
    check()
