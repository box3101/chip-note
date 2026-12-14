"""Chip Note reconstruction of published cycle workflows. No vendor code or settings."""
import json
from functools import lru_cache
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from PIL import Image
import requests

from timing import extrema

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {
    "long.raw": "https://api.stock.naver.com/chart/domestic/index/KOSPI/day?startDateTime=19800101&endDateTime=20261211",
    "Natural-2026.png": "https://ireallytrade.com/resources/images/forecastimages/Natural-2026.png",
    "dow.raw": "https://raw.githubusercontent.com/jansepke/historic-stock-market-crashes/4061221dac3cb01ebfbc12ecb46e2e46f30e1595/data-sources/yahoo-dji.csv",
    "dow2.raw": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DJIA&cosd=2016-12-31&coed=2025-12-31",
}


def archive(file):
    return json.loads((ROOT / file).read_text(encoding="utf8").split("=", 1)[1].strip()[:-1])


def dates():
    past = archive("forecast-data.js")["dates"][-31:-1]
    return pd.DatetimeIndex(past + archive("audit-data.js")["markets"][3]["dates"])


def prices(root, code):
    if code == "KOSPI":
        raw = json.loads((root / "long.raw").read_bytes())
        p = pd.Series([x["closePrice"] for x in raw], index=pd.to_datetime([x["localDate"] for x in raw]))
    else:
        p = pd.read_csv(root / (code + ".csv"), index_col="date", parse_dates=True).close
    assert p.index.is_unique and p.index.is_monotonic_increasing and (p > 0).all()
    return p.loc[:"2026-12-11"]


def observations(p, grid):
    loc = p.index.searchsorted(grid, side="right") - 1
    assert loc.min() >= 0
    return p.to_numpy()[loc]


def add_model(models, name, values, years=(), periods=()):
    path = np.round(values-values[0], 6)
    models[name] = dict(path=path.tolist(), years=list(years), periods=list(periods))


def natural(p, grid):
    # Every analog is a complete earlier path; do not splice two calendar years.
    history = {}
    for lag in range(1, grid[0].year-p.index[0].year+1):
        prior = grid - pd.DateOffset(years=lag)
        if prior[0] < p.index[0] or prior[-1] > p.index[-1]:
            continue
        y = observations(p, prior)
        history[lag] = 100*(y/y[0]-1)
    models = {}
    for key, limit, step in [("annual", 999, 1), ("fast", 3, 1), ("mid", 12, 1),
                              ("4", 999, 4), ("5", 999, 5), ("10", 999, 10)]:
        lags = [k for k in history if k <= limit and k % step == 0]
        if lags:
            add_model(models, key, np.mean([history[k] for k in lags], axis=0),
                      [grid[0].year-k for k in lags])
    return models


@lru_cache(maxsize=4)
def spectrum_basis(horizon):
    periods = np.arange(21, 253, 3)
    t = np.arange(-503, horizon+1)
    phase = 2*np.pi*t[None, :]/periods[:, None]
    basis = np.stack((np.cos(phase), np.sin(phase)), axis=-1)
    fit = np.linalg.pinv(basis[:, :504])
    return periods, t, basis, fit


def spectrum_scores(prices, horizon, *, by_power=False):
    # Cache only price-independent trigonometry, never coefficients or forecasts.
    periods, t, basis, fit = spectrum_basis(horizon)
    x = np.log(prices[-1008:])
    assert len(x) == 1008

    def coefficients(stop):
        y = x[stop-504:stop]
        residual = y-np.polyval(np.polyfit(t[:504], y, 1), t[:504])
        return fit @ residual

    def project(stop):
        return np.einsum("kti,ki->kt", basis[:, 503:], coefficients(stop))

    def score(stop):
        wave = project(stop)[:, 1:64]
        truth = x[stop:stop+63]
        wave = wave-wave.mean(axis=1, keepdims=True)
        truth = truth-truth.mean()
        return (wave @ truth)/np.maximum(1e-12, np.linalg.norm(wave, axis=1)*np.linalg.norm(truth))
    if by_power:
        strength = np.linalg.norm(coefficients(1008), axis=1)
    else:
        strength = np.mean([score(stop) for stop in range(504, 1008, 63)], axis=0)
    return periods, strength, project(1008)


def spectrum(prices, horizon, *, by_power=False):
    periods, strength, waves = spectrum_scores(prices, horizon, by_power=by_power)
    rank = np.argsort(-strength, kind="stable")
    selected = []
    for i in rank:
        if all(abs(1/periods[i]-1/periods[j]) >= 1/504 for j in selected):
            selected.append(i)
        if len(selected) == 3:
            break
    return 100*waves[selected].sum(axis=0), periods[selected].tolist()


def replay(p, calendar, year):
    grid = calendar - pd.DateOffset(years=2026-year)
    prior = p.loc[:grid[0]]
    models = natural(prior, grid)
    v = prior.to_numpy()
    q, periods = spectrum(v, len(grid)-1)
    add_model(models, "q", q, periods=periods)
    ix = len(v)-1+np.arange(len(grid))-132
    assert ix[-1] < len(v) and ix[0] >= 63
    add_model(models, "B", 100*np.mean([v[ix]/v[ix-k]-1 for k in (21, 42, 63)], axis=0))
    for m in models.values():
        a = np.array(m["path"])
        # Keep the original 75-session December test unchanged.
        m["low"] = extrema(a[:76])[1]
        m["rise"] = bool(a[71] > a[26])
        march = extrema(a[81:])[1]
        m["march"] = None if march is None else 81+march
    return models


def study(p, grid):
    models = replay(p, grid, 2026)
    checks = []
    for year in range(2011, 2026):
        forecast = replay(p, grid, year)
        shape = grid-pd.DateOffset(years=2026-year)
        observed = observations(p, shape)
        up = bool(observed[71] > observed[26])
        low = extrema(np.log(observed[:76]))[1]
        calls = {key:[m["rise"], m["low"]] for key,m in forecast.items()}
        checks.append(dict(start=str(shape[0].date()), end=str(shape[-1].date()),
                           up=up, low=low, calls=calls))
    for key,m in models.items():
        trials = [t for t in checks if key in t["calls"]]
        pairs = [(t["calls"][key][1], t["low"]) for t in trials]
        m.update(n=len(trials), bull=sum(t["up"] for t in trials),
                 hits=sum(t["up"] == t["calls"][key][0] for t in trials),
                 timing=sum(a is not None and b is not None and abs(a-b)<=3 for a,b in pairs))
    actual = observations(p, grid[:31])
    return dict(actual=np.round(100*(actual/actual[0]-1), 6).tolist(), models=models, tests=checks)


def dow_check(root):
    # Measure only the published blue trace. Neither the image nor its coordinates are exported.
    img = np.asarray(Image.open(root/"Natural-2026.png").convert("RGB"), dtype=float)
    red,green,blue = img.transpose(2,0,1)
    xs = np.arange(306, 1557, 5)
    def measure(cut):
        weight = np.maximum(0, blue-np.maximum(red,green)-cut)[:,xs]
        weight[:40] = 0  # exclude colored quote text above the chart
        ok = weight.sum(axis=0)>0
        y = (np.arange(len(img)) @ weight[:,ok])/weight[:,ok].sum(axis=0)
        assert xs[~ok].tolist() == [591] and y.min()>70 and y.max()<625
        return -np.interp(xs,xs[ok],y), xs[~ok].tolist()
    trace, missing = measure(50)
    stats = dict(missing=missing, minY=round(float(-trace.max()),2),
                 maxStep=round(float(np.max(abs(np.diff(trace)))),2))
    ticks = [291,391,486,596,701,801,906,1016,1121,1226,1336,1436,1551,1656]
    months = pd.date_range("2026-01-01", periods=len(ticks), freq="MS")
    # Linear calendar approximation inside each month, independent of the measured heights.
    grid = months[0]+pd.to_timedelta(np.rint(np.interp(xs,ticks,(months-months[0]).days)),unit="D")
    a = pd.read_csv(root/"dow.raw", parse_dates=[0], index_col=0).iloc[:,0]
    b = pd.read_csv(root/"dow2.raw", parse_dates=[0], index_col=0).iloc[:,0].dropna()
    p = pd.concat([a.loc[:"2016"], b.loc["2017":"2025"]])
    assert p.index.is_unique and p.index.is_monotonic_increasing
    # Only use data available by 2025 year-end, even for the last days on the chart.
    keep = grid < "2027-01-01"
    grid, trace = grid[keep], trace[keep]
    models = natural(p, grid)
    q, periods = spectrum(p.to_numpy(), len(grid)-1)
    add_model(models, "q", q, periods=periods)
    t = np.arange(len(trace))
    stats["trend"] = round(float(np.corrcoef(trace,t)[0,1]),5)
    stats["samples"] = len(t)
    def detrend(v):
        return np.asarray(v)-np.polyval(np.polyfit(t, v, 1),t)
    def correlations(m, trace):
        v = m["path"]
        return [round(float(np.corrcoef(x,y)[0,1]), 5) for x,y in
                [(trace,v), (np.diff(trace),np.diff(v)), (detrend(trace),detrend(v))]]
    result = {key:correlations(m, trace) for key,m in models.items()}
    errors = []
    for cut in (140,210):
        other = measure(cut)[0][keep]
        for key,m in models.items():
            errors.extend(abs(np.subtract(correlations(m,other),result[key])))
    stats["sensitivity"] = round(float(max(errors)),5)
    return result, stats


def build(root):
    grid = dates()
    dow, measurement = dow_check(root)
    return dict(dates=grid.strftime("%Y-%m-%d").tolist(), dow=dow, measurement=measurement,
                assets={code:study(prices(root,code),grid) for code in ("KOSPI","005930","000660")})


if __name__ == "__main__":
    root = Path(sys.argv[1])
    if "--fetch" in sys.argv:
        root.mkdir(parents=True,exist_ok=True)
        for name,url in SOURCES.items():
            if not (root/name).exists():
                response = requests.get(url, timeout=45)
                response.raise_for_status()
                (root/name).write_bytes(response.content)
    report = build(root)
    (ROOT/"projection-data.js").write_text("const projectionData="+json.dumps(report,
        allow_nan=False, separators=(",",":"))+";\n", encoding="utf-8")
