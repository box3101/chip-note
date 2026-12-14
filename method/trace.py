"""Measure the rendering grid of two public Natural Cycle charts, without price data."""
import argparse
import base64
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

import numpy as np
from PIL import Image

from annual import FILES, URLS, pixels
from projection import ROOT
from steps import plateaus

# Horizontal grid inferred from the printed month ticks and visible endpoints.
SOURCES = {
    2026: ("Natural-2026.png", 306., 1556., 250, 42, 640, 3.,
           [291,391,486,596,701,801,906,1016,1121,1226,1336,1436,1551]),
    2023: ("sp23.png", 101.5, 1179.8, 258, 27, 614, 1.2,
           [89,181,264,361,444,540,632,720,816,904,996,1088,1175]),
}


def columns(root, year, threshold):
    name, start, end, n, top, bottom, radius, months = SOURCES[year]
    r,g,b = pixels(root,name)
    x = np.arange(int(np.ceil(start)),int(end)+1)
    blue = (b-np.maximum(r,g)>threshold)[top:bottom,x]
    mid = np.array([np.median(np.flatnonzero(row))+top if row.any() else np.nan
                    for row in blue.T])
    return x,mid,blue


def discrete(x, mid, nodes, pitch, offset):
    """Least squares over all integer paths within two levels of each local reading."""
    choices = np.rint((np.interp(nodes,x,mid)-offset)/pitch).astype(int)[:,None]+np.arange(-2,3)
    levels = choices*pitch+offset
    idx = np.clip(np.searchsorted(nodes,x,side='right')-1,0,len(nodes)-2)
    f = ((x-nodes[idx])/(nodes[idx+1]-nodes[idx]))[:,None,None]
    residual = levels[idx,:,None]*(1-f)+levels[idx+1,None,:]*f-mid[:,None,None]
    costs = np.zeros((len(nodes)-1,5,5))
    np.add.at(costs,idx,residual**2)
    back = []
    state = np.zeros(5)
    for loss in costs:
        trial = state[:,None]+loss
        back.append(trial.argmin(axis=0))
        state = trial.min(axis=0)
    path = [state.argmin()]
    for prior in reversed(back):
        path.append(prior[path[-1]])
    assert all(0<i<4 for i in path)
    return levels[np.arange(len(nodes)),path[::-1]]


def sparse(x, mid, nodes, stride):
    """Best continuous-height linear spline across all phases of a fixed stride."""
    best = None
    for phase in range(stride):
        ids = np.unique(np.r_[0,np.arange(phase,len(nodes),stride),len(nodes)-1])
        knots = nodes[ids]
        left = np.clip(np.searchsorted(knots,x,side='right')-1,0,len(knots)-2)
        f = (x-knots[left])/(knots[left+1]-knots[left])
        basis = np.zeros((len(x),len(knots)))
        basis[np.arange(len(x)),left] = 1-f
        basis[np.arange(len(x)),left+1] = f
        heights = np.linalg.lstsq(basis,mid,rcond=None)[0]
        loss = np.sum((basis@heights-mid)**2)
        if best is None or loss<best[0]:
            best = loss,phase,np.interp(nodes,knots,heights)
    return best[1:]


def wave(x, mid, nodes, order):
    # Match an annual Fourier series plus a linear trend, sampled at the same knots.
    t = np.linspace(0,1,len(nodes))
    angle = 2*np.pi*t[:,None]*np.arange(1,order+1)
    basis = np.column_stack((np.ones_like(t),t,np.sin(angle),np.cos(angle)))
    rows = np.stack([np.interp(x,nodes,col) for col in basis.T],axis=1)
    return basis@np.linalg.lstsq(rows,mid,rcond=None)[0]


def raster(x, nodes, levels, top, bottom, radius):
    mask = np.zeros((bottom-top,len(x)),dtype=bool)
    for a,b,c,d in zip(nodes[:-1],nodes[1:],levels[:-1],levels[1:],strict=True):
        col = np.flatnonzero((x>=a-radius)&(x<=b+radius))
        row = np.arange(max(top,int(min(c,d)-radius)),min(bottom,int(max(c,d)+radius)+1))
        u,v = x[col]-a,row[:,None]-c
        f = np.clip((u*(b-a)+v*(d-c))/((b-a)**2+(d-c)**2),0,1)
        mask[np.ix_(row-top,col)] |= (u-f*(b-a))**2+(v-f*(d-c))**2<=radius**2
    return mask


def artifact(root,name,mask):
    # Binary diagnostic PNG for REA compare-web-screenshots. Never publish source bitmaps.
    buf = BytesIO()
    Image.fromarray(mask.astype('uint8')*255).convert('RGB').save(buf,format='PNG')
    data = buf.getvalue()
    value = dict(sha256=sha256(data).hexdigest(),bytes=len(data),media_type="image/png",
                 data_base64=base64.b64encode(data).decode('ascii'))
    (root/f"nc-{name}.json").write_text(json.dumps(value),encoding="utf8")


def score(x, mid, nodes, levels, test):
    err = np.abs(np.interp(x[test],nodes,levels)-mid[test])
    return dict(n=len(err),rmse=round(float(np.sqrt(np.mean(err**2))),5),
                within=int((err<=1).sum()),max=round(float(err.max()),5))


def measure(root, year, threshold, rea):
    name,start,end,n,top,bottom,radius,months = SOURCES[year]
    x,mid,mask = columns(root,year,threshold)
    nodes = np.linspace(start,end,n+1)
    grid = plateaus(root,year,threshold)
    pitch,offset = grid["pitch"],grid["offset"]
    fits = {}
    seen = np.isfinite(mid)
    # Alternate columns test only the drawing, conditional on the previously measured grid.
    for split in (True,False):
        train = seen&(x%2==0) if split else seen
        test = seen&~train if split else seen
        fit = discrete(x[train],mid[train],nodes,pitch,offset)
        phase,week = sparse(x[train],mid[train],nodes,5)
        paths = dict(step=fit,week=week)
        for order in (4,12,24):
            paths[f"h{order}"] = wave(x[train],mid[train],nodes,order)
        for key,levels in paths.items():
            fits.setdefault(key,{})["odd" if split else "all"] = score(x,mid,nodes,levels,test)
            if split or key in ("h12","h24"):
                continue
            fitmask = raster(x,nodes,levels,top,bottom,radius)
            if rea:
                artifact(root,f"{year}-{key}",fitmask)
            overlap = int((mask&fitmask).sum())
            changed = int((mask^fitmask).sum())
            fits[key].update(changed=changed,overlap=overlap,union=changed+overlap)
    if rea:
        artifact(root,f"{year}-ref",mask)
    values = np.rint((fit[0]-fit)/pitch).astype(int)
    return dict(year=year,url=URLS[name],sha256=FILES[name],start=start,end=end,left=int(x[0]),
                months=months,threshold=threshold,pitch=pitch,zero=round(float(fit[0]),7),
                values=values.tolist(),week=np.round(week,6).tolist(),h4=np.round(paths["h4"],6).tolist(),
                phase=phase,fits=fits,
                centers=[float(z) if np.isfinite(z) else None for z in mid])


def build(root,rea):
    rows = []
    for y in SOURCES:
        row = measure(root,y,100,rea)
        alt = measure(root,y,50,False)
        same = int(np.sum(np.diff(row["values"])==np.diff(alt["values"])))
        row["sensitivity"] = dict(same=same,pitch=alt["pitch"],fits=alt["fits"])
        rows.append(row)
        print(y,row["fits"],same,alt["fits"]["step"]["odd"],alt["fits"]["week"]["odd"])
    return rows


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("--rea",action="store_true")
    cli.add_argument("--check",action="store_true")
    args = cli.parse_args()
    payload = json.dumps(build(args.root,args.rea),separators=(",",":"),allow_nan=False)
    body = "const traceData="+payload+";\n"
    file = ROOT/"trace-data.js"
    if args.check:
        assert file.read_text(encoding="utf8")==body
    else:
        file.write_text(body,encoding="utf8")
