"""Download public Naver daily series for the fixed Korean panic comparison."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
import time

import pandas as pd
import requests

from panic import END

NAMES = dict(zip("000660 005930 009150 011070 042700 066570 005380 000270".split(),
                 "SK하이닉스 삼성전자 삼성전기 LG이노텍 한미반도체 LG전자 현대차 기아".split(), strict=True))


def fetch(session, url, **params):
    for delay in (1, 3, 9, None):
        r = None
        time.sleep(.2)
        try:
            r = session.get(url, params=params, timeout=25)
            r.raise_for_status()
            return r.json()
        except requests.RequestException:
            if delay is None or (r is not None and r.status_code in (403, 429)):
                raise
            time.sleep(delay)


def collect(root, code, *, prices_only=False):
    with requests.Session() as session:
        price = root / f"{code}.csv"
        if not price.exists():
            kind = "index" if code == "KOSPI" else "item"
            rows = fetch(session, f"https://api.stock.naver.com/chart/domestic/{kind}/{code}/day",
                         startDateTime="20030101", endDateTime=END.strftime("%Y%m%d"))
            p = pd.DataFrame(rows).rename(columns={"closePrice": "close", "openPrice": "open",
                                                   "accumulatedTradingVolume": "volume"})
            p.index = pd.to_datetime(p.localDate)
            assert p.index.is_unique and p.index.is_monotonic_increasing and p.index[-1] == END
            p[["open", "close", "volume"]].to_csv(price, index_label="date")
        dest = root / f"{code}-flow.csv"
        if prices_only or code == "KOSPI" or dest.exists():
            return
        cursor = (END + pd.Timedelta(days=1)).strftime("%Y%m%d")
        data = []
        while cursor > "20050103":
            batch = fetch(session, f"https://m.stock.naver.com/api/stock/{code}/trend",
                          pageSize=60, bizdate=cursor)
            if not batch:
                break
            for x in batch:
                assert x["itemCode"] == code and x["bizdate"] < cursor
                cursor = x["bizdate"]
                data.append(x)
            if len(data) % 1200 == 0:
                print(code, cursor, flush=True)
        f = pd.DataFrame(data[::-1])
        f.index = pd.to_datetime(f.bizdate)
        for key, field in [("institution", "organ"), ("foreign", "foreigner")]:
            f[key] = pd.to_numeric(f[field+"PureBuyQuant"].str.replace(",", ""), errors="coerce")
        print(code, len(f), f.index[0], f.index[-1], flush=True)
        f[["foreign", "institution"]].to_csv(dest, index_label="date")


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    folder.mkdir(exist_ok=True, parents=True)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda c: collect(folder, c), ["KOSPI", *NAMES]))
