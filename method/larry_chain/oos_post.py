"""(사후 점검) 2000~2011: 같은 청산끼리 진입 효과 비교와 미진입 사건의 즉시 진입 성과."""
import json
from pathlib import Path

import pandas as pd

from robustness import cluster_ci, clusters

HERE = Path(__file__).resolve().parent


def run():
    ev = pd.DataFrame(json.loads((HERE / "oos.json").read_text(encoding="utf-8"))["events"])
    ev["date"] = pd.to_datetime(ev.date)
    cid = clusters(ev.date)
    out = {}
    for a, b in [("E2X1", "E0X1"), ("E2X3", "E0X3")]:
        d = (ev[a] - ev[b]).to_numpy() / 100
        lo, hi = cluster_ci(d, cid)
        out[f"{a}-{b}"] = [round(d.mean() * 100, 2), round(lo * 100, 2), round(hi * 100, 2)]
    skip = ev[(ev.E2X1 == 0) & (ev.E2X3 == 0)]
    out["미진입"] = dict(n=len(skip), E0X3_mean=round(float(skip.E0X3.mean()), 2),
                       events=[dict(symbol=s, date=d.date().isoformat(), E0X3=v)
                               for s, d, v in zip(skip.symbol, skip.date, skip.E0X3)])
    (HERE / "oos_post.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(out)


if __name__ == "__main__":
    run()
