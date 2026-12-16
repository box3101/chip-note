"""(사후 점검) 11일 저가 이탈로 청산한 뒤 126일째까지의 수익을, 같은 자산·같은 길이의 무조건 평균과 비교."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

import backtest as bt
import exits as ex
import rules
from robustness import cluster_ci, clusters

HERE = Path(__file__).resolve().parent


def run():
    rows = []
    for sym, df in rules.load_prices(False).items():
        feats = bt.features(df)
        pos = {d: i for i, d in enumerate(df.index)}
        lc = np.log(df.close.to_numpy())
        s = int(df.index.searchsorted(bt.START))
        for d in rules.weekly_drop_events(df):
            e = pos[d]
            if d < bt.START or e + bt.WATCH >= len(df):
                continue
            i = ex.s1_entry(df, e, feats)
            if i is None:
                continue
            r = bt._hold(df, i, feats["bd"])
            j, end = r["exit_i"], i + 125
            if r["hold"] >= 126 or end >= len(df):
                continue  # 이탈 청산이 아니거나 126일을 못 채운 경우
            L = end - j
            after = float(np.log(df.close.iat[end] / df.open.iat[j]))
            base = float(np.mean(lc[s + L:] - lc[s:len(lc) - L]))
            rows.append(dict(date=d, L=L, after=after, base=base))
    x = pd.DataFrame(rows)
    lo, hi = cluster_ci((x.after - x.base).to_numpy(), clusters(x.date))
    out = dict(n=len(x), remaining_days=round(float(x.L.mean()), 1),
               after_pct=round(x.after.mean() * 100, 2), base_pct=round(x.base.mean() * 100, 2),
               excess_pct=[round((x.after - x.base).mean() * 100, 2), round(lo * 100, 2), round(hi * 100, 2)])
    (HERE / "after_exit.json").write_text(json.dumps(out, ensure_ascii=False) + "\n", encoding="utf-8")
    print(out)


if __name__ == "__main__":
    run()
