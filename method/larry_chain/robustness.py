"""교차검토 지적에 따른 사후 점검: 시간 군집 부트스트랩, 보유일당 수익, S1·S3 일치 건수."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
GAP_DAYS = 91  # 63거래일 ≈ 91일 안에 이어지는 사건은 한 군집


def clusters(dates: pd.Series) -> np.ndarray:
    order = dates.sort_values()
    ids, cid, last = {}, -1, None
    for i, d in order.items():
        if last is None or (d - last).days > GAP_DAYS:
            cid += 1
        ids[i] = cid
        last = d
    return np.array([ids[i] for i in dates.index])


def cluster_ci(x: np.ndarray, cid: np.ndarray, n: int = 10000, seed: int = 20261216):
    rng = np.random.default_rng(seed)
    groups = [x[cid == c] for c in np.unique(cid)]
    sums = np.array([g.sum() for g in groups])
    cnts = np.array([len(g) for g in groups])
    pick = rng.integers(0, len(groups), size=(n, len(groups)))
    means = sums[pick].sum(1) / cnts[pick].sum(1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def run():
    ev = json.loads((HERE / "results.json").read_text(encoding="utf-8"))["events"]
    df = pd.DataFrame({"date": pd.to_datetime([e["date"] for e in ev]),
                       "market": [e["market"] for e in ev]})
    for s in ["S0", "S1", "S2", "S3", "S4"]:
        df[s] = [e[s]["ret"] for e in ev]
        df[s + "_hold"] = [e[s]["hold"] for e in ev]
    df["cid"] = clusters(df["date"])
    out = {"군집 수": int(df.cid.nunique()), "사건 수": len(df)}
    for name, sub in [("전체", df), ("미국", df[df.market == "미국"]), ("한국", df[df.market == "한국"])]:
        row = {}
        for b in ["S0", "S2", "S3", "S4"]:
            d = (sub.S1 - sub[b]).to_numpy()
            lo, hi = cluster_ci(d, sub.cid.to_numpy())
            row[f"S1-{b}"] = [round(d.mean() * 100, 2), round(lo * 100, 2), round(hi * 100, 2)]
        out[name] = row
    # 보유일당 수익(진입 건만): 노출 기간 차이 보정용 참고치
    out["보유일당 %"] = {s: round(float((df[s][df[s + "_hold"] > 0] / df[s + "_hold"][df[s + "_hold"] > 0]).mean() * 100), 3)
                      for s in ["S0", "S1"]}
    out["S1=S3 같은 결과 건수"] = int((np.isclose(df.S1, df.S3) & (df.S1_hold == df.S3_hold)).sum())
    print(json.dumps(out, ensure_ascii=False, indent=1))
    (HERE / "robustness.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    run()
