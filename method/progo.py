"""Separate signed gap hypotheses for the seminar chart and Korean panic events."""
import argparse
from datetime import date
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from PIL import Image

from lags import proof_masks
from projection import ROOT, archive
from trace import artifact, raster


def lines(o, c, n=14):
    def avg(a):
        return np.convolve(a, np.ones(n), 'valid') / n
    return avg(c[1:] - o[1:]), avg(o[1:] - c[:-1])


def signals(o, c, sign):
    # 28 earlier closes, D0, then at most D1..D10. Comparisons before display rounding.
    p, g = lines(o, c)
    above = p > sign*g
    crosses, lows = [], []
    for i in range(29, len(c)):
        if above[i-14] and not above[i-15]:
            crosses.append(i-28)
        j = i-1-np.argmin(c[i-14:i][::-1])
        if c[i] < c[j] and p[i-14] > p[j-14]:
            lows.append(i-28)
    return crosses, lows


def reference(root):
    path = root/'proforum.jpg'
    assert sha256(path.read_bytes()).hexdigest() == '66df65ae71537d5e43e265717a810a6b9cf56d9fd66406b0c132e95773b79ae2'
    im = np.asarray(Image.open(path)).astype(float)
    r,g,_ = im.transpose(2,0,1)
    x = 26.3 + 4.25*np.arange(99)
    ink = 255-im.max(2)
    ink[:23] = ink[210:] = 0
    # Exclude lettering above the bars, including vertical legends.
    ink[:78,275:387] = ink[:58,:159] = ink[:60,380:402] = ink[:71,265:272] = 0
    def tip(t, sign, arm=1.37):
        w = np.maximum(0, 1-abs(np.arange(im.shape[1])-(t+sign*arm)))
        return (ink[:,w>0] @ w[w>0]).argmax()
    o,c = [np.array([tip(t,side) for t in x]) for side in (-1,1)]
    def color(a):
        return np.array([a[220:307,int(t):int(t)+2].mean(1).argmax()+220 for t in x])
    green,red = color(g-r),color(r-g)
    for shift in (-.1,0,.1):
        for arm in (1.27,1.37,1.47):
            bars = [np.array([tip(t+shift,s,arm) for t in x]) for s in (-1,1)]
            _,gap = lines(*bars)
            print('tip sensitivity',shift,arm,round(float(np.corrcoef(red[14:],gap)[0,1]),3))
    def turns(a):
        return (np.flatnonzero(np.diff(a>0))+15).tolist()
    print("cross indices since bar 14",turns(red[14:]-green[14:]))
    def mask(a,b):
        return np.vstack([raster(np.arange(111,444),x[20:],v,202,320,1.) for v in (a,b)])
    original = mask(green[20:],red[20:])
    artifact(root,'pro-ref',original)
    cases = {}
    for n in (10,14,20):
        # Positive y points downward in both panels.
        p,gap = lines(o,c,n)
        pro = 261+p*150/23.7
        public = gap*150/23.7
        if n==14:
            chart = dict(observed=(red[14:]-green[14:]).tolist(),
                         reverse=(261-public-pro).round(3).tolist(),
                         direct=(261+public-pro).round(3).tolist())
            for a,b in ((pro,green[14:]),(261+public,red[14:]),(261-public,red[14:]),
                        (pro-261+public,green[14:]-red[14:])):
                print('corr/MAE/first/second',*[round(float(v),4) for v in
                      (np.corrcoef(a,b)[0,1],np.abs(a-b).mean(),np.abs(a-b)[:43].mean(),np.abs(a-b)[43:].mean())])
            for sign in (1,-1):
                print(sign,turns(261+sign*public-pro))
        for key,sign in [('direct',1),('reverse',-1),('swap',-1)]:
            a,b = pro[20-n:],261+sign*public[20-n:]
            if key=='swap':
                a,b = b,a
            err = (abs(a-green[20:])+abs(b-red[20:]))/2
            print(n,key,'common MAE',round(float(err.mean()),3))
            if n==14 and key!='swap':
                candidate = mask(a,b)
                artifact(root,'pro-'+key,candidate)
                cases[key] = dict(png=dict(changed=int((original^candidate).sum())))
    return [dict(year='pro',cases=cases)],chart


def build(root):
    old = archive('absorb-data.js')
    rows = []
    by_code = {}
    for q in old['rows']:
        by_code.setdefault(q['code'],[]).append(q)
    for block in (root/'seasonflow-audit.ndjson').read_text().splitlines():
        code = block[:6]
        quotes = json.loads(block[7:])
        assert quotes['columns']==['open','close']
        days = [date.fromordinal(719163+t//86400).isoformat() for t in quotes['index']]
        for q in by_code.get(code,[]):
            i = days.index(q['origin'])
            assert i>=28 and days[i:i+13]==q['dates'] and days[i+74]==q['end']
            o,c = np.array(quotes['data'][i-28:i+11]).T
            assert np.isfinite(o+c).all() and min(o)>0 and min(c)>0
            p,g = lines(o,c)
            np.testing.assert_allclose(14*(p+g),c[14:]-c[:-14],atol=1e-7)
            cross,low = signals(o,c,-1)
            direct,_ = signals(o,c,1)
            assert cross==[j for j in range(1,11) if c[27+j]<=c[13+j] and c[28+j]>c[14+j]]
            def scaled(a):
                return (100*a[-11:]/c[28]).round(6).tolist()
            rows.append(dict(code=code,origin=q['origin'],dates=q['dates'][:11],price=scaled(c),
                             pro=scaled(p),gap=scaled(g),cross=cross,direct=direct,low=low,
                             level=bool(p[-1]>g[-1]),positive=bool(c[-1]>c[-15]),
                             net=q['inst'][10],follow=q['follow'],start=q['dates'][12],end=q['end'],
                             trade=q['trades'][12],mom=round(float(c[-1]/c[-15]-1),8)))
    assert len(rows)==len(old['rows'])==1924
    return dict(rows=rows,names=old['names'])


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('root',type=Path)
    cli.add_argument('--check',action='store_true')
    cli.add_argument('--rea',action='store_true')
    args=cli.parse_args()
    screens,chart=reference(args.root)
    obj=build(args.root)
    obj['chart']=chart
    files={ROOT/'progo-data.js':'const proGoData='+json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(',',':'))+';\n'}
    if args.rea:
        files[ROOT/'method'/'progo-rea.json']=json.dumps(proof_masks(args.root,screens,''),indent=2)+'\n'
    for path,body in files.items():
        if args.check:
            assert path.read_text(encoding='utf8')==body
        else:
            path.write_text(body,encoding='utf8')
