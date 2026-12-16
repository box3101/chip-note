# 처음 보는 래리 예측 그림 채점 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 이미 본 그림에서 고른 후보 C1(자연주기 최근 10년)과 C2(20년 계절 평균)를 동결한 뒤, 처음 보는 래리 예측 그림으로 채점한다.

**Architecture:** 후보와 판정 코드를 먼저 만들고 테스트한 뒤 커밋해서 동결한다. 동결 뒤에 웹 아카이브 목록을 받고, 제외 규칙으로 채점 그림을 고정한다. 그다음 이미지를 내려받아 측정하고 판정한다. 원본 그림은 `.research/larry_unseen/`에만 둔다.

**Tech Stack:** Python 3, NumPy, pandas, Pillow, pytest, 기존 `method/natural.py`·`method/analog.py`, Wayback CDX API, `npx rea-agents@7.1.0`

**Spec:** `docs/superpowers/specs/2026-12-16-larry-unseen-forecast-design.md`

**순서 규칙 (위반 시 결과 무효):**
- Task 1~3이 커밋되기 전에는 Wayback 목록을 받지 않는다.
- Task 4가 커밋되기 전에는 어떤 이미지도 내려받지 않는다.
- Task 6 이후 후보·판정 코드를 고치면 안 된다. 버그를 발견하면 멈추고 사용자에게 보고한다.

---

## 파일 구조

| 파일 | 책임 |
|---|---|
| `method/larry_unseen/__init__.py` | 빈 파일 |
| `method/larry_unseen/candidates.py` | 가격 자르기, C1·C2·B1, 위약 이동 (동결) |
| `method/larry_unseen/score.py` | 정규화, 높이·변화 상관, 판정 (동결) |
| `method/larry_unseen/inventory.py` | CDX 목록 파싱, 제외 규칙, `inventory.json` 작성 |
| `method/larry_unseen/fetch.py` | 동결 목록의 이미지 다운로드와 SHA-256 기록 |
| `method/larry_unseen/measure.py` | 그림 → 365칸 측정선 |
| `method/larry_unseen/run.py` | 전체 채점 실행, `results.json` 작성 |
| `method/larry_unseen/measure-config.json` | 그림별 측정 설정 (Task 7에서 작성) |
| `method/larry_unseen/tests/conftest.py` | import 경로 |
| `method/larry_unseen/tests/test_*.py` | 단위 테스트 |
| `method/larry_unseen/report.md` | 결과 보고서 |

테스트 실행: 저장소 루트에서 `python -m pytest method/larry_unseen/tests -q`

---

### Task 1: 후보 생성기 (C1·C2·B1·위약)

**Files:**
- Create: `method/larry_unseen/__init__.py`, `method/larry_unseen/candidates.py`
- Create: `method/larry_unseen/tests/conftest.py`, `method/larry_unseen/tests/test_candidates.py`

- [ ] **Step 1: conftest와 실패하는 테스트 작성**

`method/larry_unseen/tests/conftest.py`:
```python
import sys
from pathlib import Path

# larry_unseen 모듈과 method/natural.py 를 바로 import 하기 위한 경로
HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
```

`method/larry_unseen/tests/test_candidates.py`:
```python
import numpy as np
import pandas as pd
import candidates as cd


def fake_prices(start="1990-01-01", end="2023-06-30", seed=0):
    idx = pd.bdate_range(start, end)
    rng = np.random.default_rng(seed)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.01, len(idx)))), index=idx)


def test_cut_is_prior_december_11():
    p = fake_prices()
    q = cd.cut_prices(p, 2020)
    assert q.index.max() <= pd.Timestamp("2019-12-11")
    assert q.index.max() >= pd.Timestamp("2019-12-05")


def test_candidates_ignore_future_prices():
    p = fake_prices()
    changed = p.copy()
    changed.loc["2019-12-12":] *= 3.0  # 기준일 뒤만 바꾼다
    for fn in (cd.c1, cd.c2):
        a, b = fn(p, 2020), fn(changed, 2020)
        assert a.shape == (365,)
        np.testing.assert_allclose(a, b)


def test_c2_uses_exactly_20_prior_years():
    p = fake_prices()
    # 2000년 이전 가격을 바꿔도 2020년 C2(1999 제외, 2000~2019 사용)는 같아야 한다
    changed = p.copy()
    changed.loc[:"1999-12-31"] *= np.linspace(1, 2, len(changed.loc[:"1999-12-31"]))
    np.testing.assert_allclose(cd.c2(p, 2020), cd.c2(changed, 2020))
    # 2000년 안쪽을 바꾸면 달라져야 한다
    changed2 = p.copy()
    sl = changed2.loc["2000-03-01":"2000-06-30"]
    changed2.loc[sl.index] = sl * np.linspace(1, 1.5, len(sl))
    assert not np.allclose(cd.c2(p, 2020), cd.c2(changed2, 2020))


def test_c2_starts_near_zero():
    p = fake_prices()
    assert abs(cd.c2(p, 2020)[0]) < 0.01


def test_b1_is_straight():
    b = cd.b1()
    assert b.shape == (365,)
    assert np.allclose(np.diff(b), np.diff(b)[0])


def test_shifts_are_51_weekly_rolls():
    y = np.arange(365, dtype=float)
    s = cd.placebo_shifts(y)
    assert s.shape == (51, 365)
    np.testing.assert_array_equal(s[0], np.roll(y, 7))
    np.testing.assert_array_equal(s[50], np.roll(y, 357))
```

- [ ] **Step 2: 실패 확인**

Run: `python -m pytest method/larry_unseen/tests/test_candidates.py -q`
Expected: FAIL (`ModuleNotFoundError: No module named 'candidates'`)

- [ ] **Step 3: 구현**

`method/larry_unseen/__init__.py`: 빈 파일

`method/larry_unseen/candidates.py`:
```python
"""처음 보는 그림 채점용 후보. 그림은 이 파일에 들어오지 않는다. (동결 대상)"""
from __future__ import annotations

import numpy as np
import pandas as pd

import natural  # method/natural.py

DAYS = 365


# ===== 입력 =====
def cut_prices(p: pd.Series, year: int) -> pd.Series:
    """대상 연도 전년 12월 11일 종가까지만 남긴다."""
    return p.loc[: pd.Timestamp(year - 1, 12, 11)]


def day_bins(index: pd.DatetimeIndex) -> np.ndarray:
    """natural.aggregate 와 같은 달력 365칸 번호."""
    return ((index.dayofyear - 1) * DAYS // (365 + index.is_leap_year.astype(int))).to_numpy()


# ===== 후보 =====
def c1(p: pd.Series, year: int) -> np.ndarray:
    """자연주기선 최근 10년: 182일 EMA 대비 비율, 달력 평균, 12차 배음."""
    q = cut_prices(p, year)
    return natural.build(q, q.index.max(), year, "fast", False, "ema182", "linear")


def c2(p: pd.Series, year: int) -> np.ndarray:
    """직전 20개 연도의 '첫 거래일 대비 로그 누적 수익률'을 달력 365칸에서 평균."""
    q = cut_prices(p, year)
    rows = []
    for y in range(year - 20, year):
        s = q[q.index.year == y]
        if len(s) < 200:
            continue
        v = np.log(s / s.iloc[0])
        a = pd.Series(v.to_numpy(), index=day_bins(s.index)).groupby(level=0).mean()
        rows.append(a.reindex(range(DAYS)))
    m = pd.concat(rows, axis=1).mean(axis=1)
    return m.interpolate(limit_direction="both").to_numpy()


# ===== 기준선 =====
def b1() -> np.ndarray:
    return np.arange(DAYS, dtype=float)


def placebo_shifts(y: np.ndarray) -> np.ndarray:
    """1~51주(7일 단위) 원형 이동한 51개 선."""
    return np.stack([np.roll(y, 7 * k) for k in range(1, 52)])
```

- [ ] **Step 4: 통과 확인**

Run: `python -m pytest method/larry_unseen/tests/test_candidates.py -q`
Expected: `6 passed`

- [ ] **Step 5: 커밋**

```bash
git add method/larry_unseen/__init__.py method/larry_unseen/candidates.py method/larry_unseen/tests/conftest.py method/larry_unseen/tests/test_candidates.py
git commit -m "처음 보는 그림 채점용 후보 C1·C2·기준선·위약 이동"
```

---

### Task 2: 판정 계산

**Files:**
- Create: `method/larry_unseen/score.py`, `method/larry_unseen/tests/test_score.py`

- [ ] **Step 1: 실패하는 테스트 작성**

`method/larry_unseen/tests/test_score.py`:
```python
import numpy as np
import score as sc


def test_normalize_0_100_ignores_nan():
    y = np.array([np.nan, 2.0, 4.0, 6.0])
    n = sc.normalize(y)
    assert np.isnan(n[0])
    np.testing.assert_allclose(n[1:], [0, 50, 100])


def test_corr_of_constant_is_zero():
    assert sc.corr(np.ones(10), np.arange(10.0)) == 0.0


def test_change_corr_identical_is_one():
    t = np.linspace(0, 6, 365)
    y = np.sin(t) + 0.1 * t
    assert abs(sc.change_corr(y, y) - 1) < 1e-12


def test_change_corr_uses_only_measured_cells():
    t = np.linspace(0, 6, 365)
    truth = np.sin(t)
    measured = truth.copy()
    measured[:100] = np.nan
    cand = truth.copy()
    cand[:100] = -999  # 측정 안 된 칸은 결과에 영향 없어야 함
    assert abs(sc.change_corr(measured, cand) - 1) < 1e-12


def test_covered_cells():
    m = np.full(365, np.nan)
    m[:179] = 1.0
    assert sc.covered(m) == 179


def test_verdict_pass_and_fail():
    rng = np.random.default_rng(0)
    t = np.linspace(0, 12, 365)
    targets = [np.sin(t + k) for k in range(4)]
    good = [np.sin(t + k) for k in range(4)]
    v = sc.verdict(targets, good)
    assert v["m"] > 0.99 and v["pass"] is True
    noise = [rng.normal(size=365) for _ in range(4)]
    v2 = sc.verdict(targets, noise)
    assert v2["pass"] is False
    assert len(v2["placebo"]) == 51
```

- [ ] **Step 2: 실패 확인**

Run: `python -m pytest method/larry_unseen/tests/test_score.py -q`
Expected: FAIL (`No module named 'score'`)

- [ ] **Step 3: 구현**

`method/larry_unseen/score.py`:
```python
"""판정 계산. 스펙 5절 그대로. (동결 대상)"""
from __future__ import annotations

import numpy as np

from candidates import placebo_shifts

LAG = 5
ALPHA = 0.05 / 2  # 후보 2개 본페로니
MIN_CELLS = 180


def normalize(y: np.ndarray) -> np.ndarray:
    y = np.asarray(y, float)
    lo, hi = np.nanmin(y), np.nanmax(y)
    return (y - lo) / (hi - lo) * 100 if hi > lo else np.zeros_like(y)


def corr(a: np.ndarray, b: np.ndarray) -> float:
    """피어슨 r. 어느 한쪽 분산이 0이면 0으로 정의한다."""
    a = a - a.mean()
    b = b - b.mean()
    den = np.sqrt((a * a).sum() * (b * b).sum())
    return 0.0 if den == 0 else float((a * b).sum() / den)


def covered(measured: np.ndarray) -> int:
    return int(np.isfinite(measured).sum())


def level_corr(measured: np.ndarray, cand: np.ndarray) -> float:
    ok = np.isfinite(measured)
    return corr(normalize(measured)[ok], normalize(cand)[ok])


def change_corr(measured: np.ndarray, cand: np.ndarray) -> float:
    m = normalize(measured)
    c = normalize(cand)
    dm = m[LAG:] - m[:-LAG]
    dc = c[LAG:] - c[:-LAG]
    ok = np.isfinite(dm)
    return corr(dm[ok], dc[ok])


def verdict(targets: list[np.ndarray], cands: list[np.ndarray]) -> dict:
    """targets[i] 와 cands[i] 는 같은 그림. 평균 변화 상관 m 과 위약 분포로 판정."""
    m = float(np.mean([change_corr(t, c) for t, c in zip(targets, cands)]))
    shifted = [placebo_shifts(c) for c in cands]
    placebo = [float(np.mean([change_corr(t, s[k]) for t, s in zip(targets, shifted)]))
               for k in range(51)]
    q = float(np.quantile(placebo, 1 - ALPHA))
    return {"m": m, "q975": q, "placebo": placebo,
            "pass": bool(m > q and m > 0.0)}
```

- [ ] **Step 4: 통과 확인**

Run: `python -m pytest method/larry_unseen/tests -q`
Expected: `12 passed`

- [ ] **Step 5: 커밋**

```bash
git add method/larry_unseen/score.py method/larry_unseen/tests/test_score.py
git commit -m "처음 보는 그림 채점 판정 계산"
```

---

### Task 3: 동결 전 독립 검토와 동결 커밋

**Files:**
- Modify: `docs/superpowers/specs/2026-12-16-larry-unseen-forecast-design.md` (동결 해시 기록 절 추가)

- [ ] **Step 1: Claude Code 독립 검토 (비식별)**

Agent 도구로 새 에이전트를 띄운다. 전달 내용은 아래 텍스트와 `candidates.py`·`score.py` 코드뿐이다. 사람 이름, 시장명, 출처는 넣지 않는다.

```
한 해 365칸 곡선을 과거 일별 가격만으로 만드는 두 방법(C1: 182일 EMA 비율의 최근 10년 달력 평균+12차 배음, C2: 직전 20년 연초 대비 로그 누적 수익률의 달력 평균)을, 아직 보지 않은 그림 N장(N≥3)에서 측정한 곡선과 비교하려 한다.
주 지표는 0~100 정규화 후 5칸 차분의 피어슨 r, N장 평균 m.
판정: m이 '후보선을 7일 단위로 1~51주 원형 이동한 51개 위약'의 N장 평균 분포의 97.5% 분위수보다 크고 m>0.
질문: (1) 미래 자료 누설 경로 (2) 원형 이동 위약이 이 질문에 적절한지, 계절성이 강한 곡선에서 생길 편향 (3) N=3~10에서 판정력 (4) 코드 버그.
```

- [ ] **Step 2: 검토 결과 처리**

- 코드 버그 지적: 고치고 테스트를 추가한 뒤 Step 3으로 간다.
- 설계 변경 제안: 스펙을 바꾸지 말고 사용자에게 보고하고 결정을 받는다.
- 검토 요약을 `method/larry_unseen/review-before.md`에 저장한다.

- [ ] **Step 3: 동결 커밋과 해시 기록**

Run:
```bash
python -m pytest method/larry_unseen/tests -q
git add method/larry_unseen/review-before.md
git commit -m "처음 보는 그림 채점 후보·판정 동결 전 독립 검토"
git rev-parse HEAD
```
Expected: 테스트 `12 passed` 이상. 출력된 해시를 스펙 끝에 아래 형식으로 추가하고 커밋한다.

```markdown
## 10. 동결 기록

- 후보·판정 동결 커밋: `<위 해시>`
- 이후 `candidates.py`·`score.py` 변경 금지
```

```bash
git add docs/superpowers/specs/2026-12-16-larry-unseen-forecast-design.md
git commit -m "처음 보는 그림 채점 후보·판정 동결 해시 기록"
```

---

### Task 4: 아카이브 목록과 채점 그림 동결

**Files:**
- Create: `method/larry_unseen/inventory.py`, `method/larry_unseen/tests/test_inventory.py`
- Create (실행 결과): `method/larry_unseen/inventory.json`

- [ ] **Step 1: 실패하는 테스트 작성**

`method/larry_unseen/tests/test_inventory.py`:
```python
import inventory as inv

ROWS = [
    ["timestamp", "original", "mimetype", "statuscode", "digest", "length"],
    ["20170105000000", "http://www.ireallytrade.com/resources/images/forecastimages/Natural-2017.png", "image/png", "200", "AAA", "50000"],
    ["20180105000000", "http://www.ireallytrade.com/resources/images/forecastimages/Natural-2017.png", "image/png", "200", "AAA", "50000"],
    ["20240105000000", "http://ireallytrade.com/resources/images/forecastimages/Natural-2024.png", "image/png", "200", "BBB", "50000"],
    ["20200105000000", "http://ireallytrade.com/resources/images/forecastimages/2020cover165x214ps.jpg", "image/jpeg", "200", "CCC", "9000"],
    ["20260105000000", "http://ireallytrade.com/resources/images/forecastimages/Natural-2026.png", "image/png", "200", "DDD", "50000"],
    ["20190105000000", "http://ireallytrade.com/resources/images/forecastimages/Chart-12-2019.png", "image/png", "200", "EEE", "50000"],
    ["20190105000000", "http://ireallytrade.com/resources/images/forecastimages/Natural-2019.png", "text/html", "404", "FFF", "500"],
]


def test_parse_dedupes_by_filename_keeps_earliest():
    items = inv.parse(ROWS)
    names = [i["name"] for i in items]
    assert names.count("Natural-2017.png") == 1
    first = next(i for i in items if i["name"] == "Natural-2017.png")
    assert first["timestamp"] == "20170105000000"


def test_rules():
    items = {i["name"]: i for i in inv.classify(inv.parse(ROWS), seen_hashes=set())}
    assert items["Natural-2017.png"]["use"] is True
    assert items["Natural-2017.png"]["market"] == "DJIA"
    assert items["Natural-2024.png"]["reason"] == "2023년 이후"
    assert items["2020cover165x214ps.jpg"]["reason"] == "표지"
    assert items["Natural-2026.png"]["reason"] == "이미 본 파일"
    assert items["Chart-12-2019.png"]["use"] is False
    assert items["Chart-12-2019.png"]["reason"] == "시장 미상"
    assert "Natural-2019.png" not in items  # 404 는 목록에서 빠진다


def test_wayback_raw_url():
    url = inv.raw_url({"timestamp": "20170105000000",
                       "original": "http://www.ireallytrade.com/x/Natural-2017.png"})
    assert url == "https://web.archive.org/web/20170105000000id_/http://www.ireallytrade.com/x/Natural-2017.png"
```

- [ ] **Step 2: 실패 확인**

Run: `python -m pytest method/larry_unseen/tests/test_inventory.py -q`
Expected: FAIL (`No module named 'inventory'`)

- [ ] **Step 3: 구현**

`method/larry_unseen/inventory.py`:
```python
"""Wayback CDX 목록에서 채점 그림 후보를 고른다. 이미지와 페이지 본문은 열지 않는다."""
from __future__ import annotations

import json
import re
import sys
import urllib.request
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "inventory.json"
CDX = ("https://web.archive.org/cdx/search/cdx?url=ireallytrade.com/resources/images/"
       "forecastimages/*&output=json&fl=timestamp,original,mimetype,statuscode,digest,length")
SEEN_NAMES = {"Natural-2026.png", "Chart-155-2026.png"}
YEAR = re.compile(r"(?<!\d)(19\d\d|20\d\d)(?!\d)")


# ===== 파싱 =====
def parse(rows: list[list[str]]) -> list[dict]:
    head, body = rows[0], rows[1:]
    out: dict[str, dict] = {}
    for r in body:
        d = dict(zip(head, r))
        if d["statuscode"] != "200" or not d["mimetype"].startswith("image/"):
            continue
        d["name"] = d["original"].rsplit("/", 1)[-1]
        if d["name"] not in out or d["timestamp"] < out[d["name"]]["timestamp"]:
            out[d["name"]] = d
    return sorted(out.values(), key=lambda d: d["name"])


# ===== 제외 규칙 (스펙 3절) =====
def classify(items: list[dict], seen_hashes: set[str]) -> list[dict]:
    for d in items:
        name = d["name"]
        m = YEAR.search(name)
        d["year"] = int(m.group(1)) if m else None
        d["market"] = "DJIA" if name.lower().startswith("natural") else None
        if name in SEEN_NAMES or d["digest"] in seen_hashes:
            reason = "이미 본 파일"
        elif "cover" in name.lower():
            reason = "표지"
        elif d["year"] is None:
            reason = "연도 미상"
        elif d["year"] >= 2023:
            reason = "2023년 이후"
        elif d["market"] is None:
            reason = "시장 미상"
        else:
            reason = ""
        d["use"] = reason == ""
        d["reason"] = reason
    return items


def raw_url(d: dict) -> str:
    return f"https://web.archive.org/web/{d['timestamp']}id_/{d['original']}"


def local_digests(exclude: Path | None = None) -> set[str]:
    """.research 에 이미 있는 그림의 SHA-256. Wayback digest 는 SHA-1 base32 라 다운로드 후 재대조한다.
    exclude 폴더(새로 받은 그림)는 빼야 자기 자신을 '이미 봄'으로 잡지 않는다."""
    res = ROOT / ".research"
    return {sha256(p.read_bytes()).hexdigest()
            for p in res.rglob("*")
            if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".gif")
            and not (exclude and exclude in p.parents)}


def main() -> None:
    req = urllib.request.Request(CDX, headers={"User-Agent": "research-client"})
    rows = json.load(urllib.request.urlopen(req, timeout=60))
    items = classify(parse(rows), seen_hashes=set())
    for d in items:
        d["url"] = raw_url(d)
    use = [d for d in items if d["use"]]
    OUT.write_text(json.dumps({"cdx": CDX, "items": items, "use_count": len(use)},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"전체 {len(items)}개, 채점 대상 {len(use)}개")
    for d in items:
        print(d["name"], d["year"], d["market"], "사용" if d["use"] else d["reason"])
    if len(use) < 3:
        print("판정 불가: 채점 대상 3장 미만", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: 통과 확인**

Run: `python -m pytest method/larry_unseen/tests -q`
Expected: 전부 통과 (`15 passed` 이상)

- [ ] **Step 5: 실제 목록 받기**

Run: `python -B method/larry_unseen/inventory.py`
Expected: 파일명·연도·시장·사용 여부 목록과 `채점 대상 N개`. 이미지는 아직 받지 않는다.

- 종료 코드 2(3장 미만)이면 **여기서 멈춘다.** `report.md`에 "판정 불가"와 목록·제외 사유만 적고 Task 9로 건너뛴다.
- `Natural-*` 외에 연도별 다우 예측으로 보이는 파일명이 있으면 규칙을 바꾸지 말고 사용자에게 보고한다.

- [ ] **Step 6: 채점 그림 동결 커밋**

```bash
git add method/larry_unseen/inventory.py method/larry_unseen/tests/test_inventory.py method/larry_unseen/inventory.json
git commit -m "처음 보는 래리 예측 그림 아카이브 목록과 제외 규칙 동결"
```

---

### Task 5: 이미지 다운로드와 이미 본 그림 재대조

**Files:**
- Create: `method/larry_unseen/fetch.py`
- Create (실행 결과, 저장소 밖): `.research/larry_unseen/*.png`, `.research/larry_unseen/hashes.json`

- [ ] **Step 1: 구현**

`method/larry_unseen/fetch.py`:
```python
"""동결된 목록의 그림만 내려받는다. 이미 본 그림과 SHA-256 이 같으면 제외 표시."""
from __future__ import annotations

import json
import time
import urllib.request
from hashlib import sha256
from pathlib import Path

from inventory import OUT, ROOT, local_digests

WORK = ROOT / ".research" / "larry_unseen"


def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    seen = local_digests(exclude=WORK)
    items = [d for d in json.loads(OUT.read_text(encoding="utf-8"))["items"] if d["use"]]
    rows = []
    for d in items:
        path = WORK / d["name"]
        if not path.exists():
            req = urllib.request.Request(d["url"], headers={"User-Agent": "research-client"})
            path.write_bytes(urllib.request.urlopen(req, timeout=60).read())
            time.sleep(1)
        h = sha256(path.read_bytes()).hexdigest()
        rows.append({"name": d["name"], "year": d["year"], "sha256": h,
                     "already_seen": h in seen})
        print(d["name"], h[:12], "이미 봄" if h in seen else "")
    (WORK / "hashes.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: 실행**

Run: `python -B method/larry_unseen/fetch.py`
Expected: 파일별 해시 12자리. `이미 봄` 표시가 있는 그림은 채점에서 빼고, 남은 수가 3장 미만이면 Task 4 Step 5와 같이 판정 불가로 처리한다.

- [ ] **Step 3: 해시 목록을 저장소에 기록하고 커밋**

```bash
copy .research\larry_unseen\hashes.json method\larry_unseen\hashes.json
git add method/larry_unseen/fetch.py method/larry_unseen/hashes.json
git commit -m "처음 보는 래리 예측 그림 다운로드와 SHA-256 기록"
```

---

### Task 6: 측정기

**Files:**
- Create: `method/larry_unseen/measure.py`, `method/larry_unseen/tests/test_measure.py`

- [ ] **Step 1: 실패하는 테스트 작성 (합성 그림)**

`method/larry_unseen/tests/test_measure.py`:
```python
import numpy as np
from PIL import Image
import measure as ms


def synthetic(tmp_path):
    w, h = 800, 300
    img = np.full((h, w, 3), 255, np.uint8)
    x0, x1 = 50, 780  # 1월 1일, 다음 해 1월 1일 눈금
    xs = np.arange(x0, x1)
    ys = (150 - 80 * np.sin((xs - x0) / (x1 - x0) * 2 * np.pi)).astype(int)
    for x, y in zip(xs, ys):
        img[y - 1:y + 2, x] = (0, 0, 255)  # 파란 선
    img[20:40, 100:300] = (0, 0, 255)       # 범례 상자 (제외 영역)
    p = tmp_path / "s.png"
    Image.fromarray(img).save(p)
    return p, x0, x1


def test_measure_recovers_sine(tmp_path):
    p, x0, x1 = synthetic(tmp_path)
    cfg = {"color": [0, 0, 255], "tol": 60, "x_jan1": x0, "x_next_jan1": x1,
           "exclude": [[100, 20, 300, 40]]}
    y = ms.measure(p, cfg)
    assert y.shape == (365,)
    t = np.arange(365) / 365
    truth = np.sin(2 * np.pi * t)
    ok = np.isfinite(y)
    assert ok.sum() > 350
    assert np.corrcoef(y[ok], truth[ok])[0, 1] > 0.99


def test_measure_leaves_gaps_nan(tmp_path):
    p, x0, x1 = synthetic(tmp_path)
    cfg = {"color": [0, 0, 255], "tol": 60, "x_jan1": x0, "x_next_jan1": x1,
           "exclude": [[100, 20, 300, 40]], "x_end": 415}  # 반년 지점에서 선이 끝난 것으로
    y = ms.measure(p, cfg)
    assert np.isnan(y[-50:]).all()
```

- [ ] **Step 2: 실패 확인**

Run: `python -m pytest method/larry_unseen/tests/test_measure.py -q`
Expected: FAIL (`No module named 'measure'`)

- [ ] **Step 3: 구현**

`method/larry_unseen/measure.py`:
```python
"""그림 한 장 → 달력 365칸 높이. 위쪽이 큰 값. 선이 없는 칸은 NaN."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image


def measure(path: Path, cfg: dict) -> np.ndarray:
    img = np.asarray(Image.open(path).convert("RGB")).astype(int)
    dist = np.abs(img - np.array(cfg["color"])).sum(axis=2)
    mask = dist <= cfg["tol"]
    for x0, y0, x1, y1 in cfg.get("exclude", []):
        mask[y0:y1, x0:x1] = False
    if "x_end" in cfg:
        mask[:, cfg["x_end"]:] = False
    if "x_start" in cfg:
        mask[:, :cfg["x_start"]] = False
    h = mask.shape[0]
    cols = np.full(mask.shape[1], np.nan)
    for x in range(mask.shape[1]):
        rows = np.flatnonzero(mask[:, x])
        if rows.size:
            cols[x] = h - np.median(rows)  # 세로 뒤집기
    a, b = cfg["x_jan1"], cfg["x_next_jan1"]
    xs = a + (np.arange(365) + 0.5) * (b - a) / 365
    known = np.flatnonzero(np.isfinite(cols))
    y = np.interp(xs, known, cols[known])
    # 선이 없는 구간(좌우 끝, 2픽셀 넘는 빈틈)은 NaN
    nearest = np.abs(xs[:, None] - known[None, :]).min(axis=1)
    y[nearest > 2] = np.nan
    return y
```

- [ ] **Step 4: 통과 확인**

Run: `python -m pytest method/larry_unseen/tests -q`
Expected: 전부 통과

- [ ] **Step 5: 커밋**

```bash
git add method/larry_unseen/measure.py method/larry_unseen/tests/test_measure.py
git commit -m "처음 보는 그림 측정기"
```

---

### Task 7: 그림별 측정 설정 작성

**Files:**
- Create: `method/larry_unseen/measure-config.json`

이 Task에서 처음으로 그림을 연다. 후보·판정은 이미 동결돼 있다.

- [ ] **Step 1: 그림을 하나씩 열어 설정값 읽기**

Read 도구로 `.research/larry_unseen/<name>`을 연다. 그림마다 아래 값을 픽셀 단위로 기록한다.
- `color`: 예측선 RGB. 범례에서 "forecast"로 표시된 선의 색
- `tol`: 색 허용 거리 (기본 60)
- `x_jan1`, `x_next_jan1`: 1월 눈금과 다음 해 1월 눈금의 x. 다음 해 1월 눈금이 없으면 1월·12월 눈금으로 비례 계산하고 `"note"`에 계산식을 적는다.
- `exclude`: 범례, 글자 상자, 화살표 등 같은 색 영역 `[x0, y0, x1, y1]`
- `x_start`/`x_end`: 선이 일부 구간만 있을 때
- `forecast_line`: 어느 선을 썼는지 한 줄 설명. 판단이 안 되면 `"skip": "사유"`
- `market`: 그림 제목에 적힌 시장. DJIA가 아니면 그 시장 이름

형식:
```json
{
  "Natural-2017.png": {"color": [0, 0, 255], "tol": 60, "x_jan1": 0, "x_next_jan1": 0,
                       "exclude": [], "forecast_line": "", "market": "DJIA"}
}
```
위 0 값은 실제 픽셀로 채운다. 빈 값이 남으면 안 된다.

- [ ] **Step 2: 측정 검산 그림 저장**

Run:
```bash
python -B -c "import json,sys;sys.path.insert(0,'method/larry_unseen');sys.path.insert(0,'method');import measure,numpy as np;from pathlib import Path;from PIL import Image;cfg=json.load(open('method/larry_unseen/measure-config.json',encoding='utf-8'));W=Path('.research/larry_unseen');[print(k,int(np.isfinite(measure.measure(W/k,v)).sum())) for k,v in cfg.items() if 'skip' not in v]"
```
Expected: 그림별 측정 칸 수. 180 미만이면 그 그림은 스펙대로 제외한다. 설정을 결과 상관을 보고 고치지 않는다. 측정 칸 수와 겹침 확인만으로 고친다.

- [ ] **Step 3: 커밋**

```bash
git add method/larry_unseen/measure-config.json
git commit -m "처음 보는 래리 예측 그림 측정 설정"
```

---

### Task 8: 채점 실행

**Files:**
- Create: `method/larry_unseen/run.py`
- Create (실행 결과): `method/larry_unseen/results.json`

- [ ] **Step 1: 구현**

`method/larry_unseen/run.py`:
```python
"""동결된 후보로 처음 보는 그림을 채점한다."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import candidates as cd  # noqa: E402
import measure  # noqa: E402
import natural  # noqa: E402
import score as sc  # noqa: E402

ROOT = HERE.parents[1]
WORK = ROOT / ".research" / "larry_unseen"


def prices(market: str) -> pd.Series:
    if market == "DJIA":
        return natural.load(ROOT / ".research")
    raise SystemExit(f"가격 없음: {market} — 스펙 3절에 따라 이 그림은 제외해야 한다")


def main() -> None:
    cfg = json.loads((HERE / "measure-config.json").read_text(encoding="utf-8"))
    seen = {r["name"]: r["already_seen"] for r in json.loads((HERE / "hashes.json").read_text())}
    inv = {d["name"]: d for d in json.loads((HERE / "inventory.json").read_text(encoding="utf-8"))["items"]}
    rows, targets, c1s, c2s = [], [], [], []
    for name, c in cfg.items():
        if "skip" in c or seen.get(name):
            rows.append({"name": name, "excluded": c.get("skip", "이미 본 그림")})
            continue
        y = measure.measure(WORK / name, c)
        if sc.covered(y) < sc.MIN_CELLS:
            rows.append({"name": name, "excluded": f"측정 칸 {sc.covered(y)}"})
            continue
        year = inv[name]["year"]
        p = prices(c["market"])
        a, b = cd.c1(p, year), cd.c2(p, year)
        rows.append({"name": name, "year": year, "cells": sc.covered(y),
                     "C1": {"level": sc.level_corr(y, a), "change": sc.change_corr(y, a)},
                     "C2": {"level": sc.level_corr(y, b), "change": sc.change_corr(y, b)},
                     "B1_level": sc.level_corr(y, cd.b1())})
        targets.append(y); c1s.append(a); c2s.append(b)
    out = {"n": len(targets), "rows": rows}
    if len(targets) >= 3:
        out["C1"] = sc.verdict(targets, c1s, detrend=False)
        out["C2"] = sc.verdict(targets, c2s, detrend=True)
    out["distinct_years"] = len({r["year"] for r in rows if "year" in r})
    else:
        out["verdict"] = "판정 불가: 채점 그림 3장 미만"
    (HERE / "results.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, ensure_ascii=False)[:2000])


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: 실행**

Run: `python -B method/larry_unseen/run.py`
Expected: `n`, `distinct_years`, C1·C2의 `m`·`p`·`placebo_max`·`pass`. 결과를 보고 어떤 파일도 고치지 않는다.

- [ ] **Step 3: REA 대조**

그림마다 측정 마스크와 후보 마스크를 같은 범위에 그려 `.research/larry_unseen/<name>-ref.json`, `-c1.json`, `-c2.json`으로 저장한다. 저장은 `trace.py`의 `raster`·`artifact`를 쓴다(기존 `natural.py`의 `demo` 함수와 같은 방식). 그다음 실행한다.
```powershell
Get-ChildItem .research/larry_unseen/*-ref.json | ForEach-Object {
  $b = $_.FullName -replace '-ref.json$',''
  foreach ($c in 'c1','c2') {
    npx.cmd -y rea-agents@7.1.0 compare-web-screenshots "$b-ref.json" "$b-$c.json" --json | Set-Content -Encoding utf8 "$b-$c-rea.json"
  }
}
```
결과의 해시와 변경 픽셀 수를 `method/larry_unseen/rea.json`에 모은다. REA가 실행되지 않으면 오류 메시지를 `rea.json`에 그대로 적는다.

- [ ] **Step 4: 커밋**

```bash
git add method/larry_unseen/run.py method/larry_unseen/results.json method/larry_unseen/rea.json
git commit -m "처음 보는 래리 예측 그림 채점 결과"
```

---

### Task 9: 결과 후 독립 검토와 보고서

**Files:**
- Create: `method/larry_unseen/report.md`, `method/larry_unseen/review-after.md`

- [ ] **Step 1: Claude Code 독립 검토 (비식별)**

`results.json`의 숫자(m, p, 위약 최댓값·분포 요약, 그림별 상관)와 스펙 5절 판정 문장만 전달한다. 사람 이름, 시장명, 출처는 빼고 아래를 묻는다.
```
사전 고정한 판정에 따라 이 수치를 해석하라. 과대해석 위험, N에 따른 신뢰구간, 위약 분포의 성질, 보고 문구의 범위를 검토하라.
```
요약을 `review-after.md`에 저장한다.

- [ ] **Step 2: 보고서 작성**

`method/larry_unseen/report.md`에 아래 순서로 쓴다. 기존 `method/kospi_cycle/report.md` 문체(짧은 문장, 표)를 따른다.
1. 질문과 동결 커밋 해시
2. 채점 그림 목록: 사용 그림과 제외 그림·사유. 처음 보는 그림과 이미 본 그림을 별도 표로 분리
3. 그림별 표: 연도, 측정 칸, C1·C2 높이·변화 상관, B1 높이 상관
4. 판정: C1·C2 각각 m, p, 위약 최댓값, 통과 여부. N과 서로 다른 연도 수
5. 결론: 스펙 9절 문구를 그대로 쓰거나, 통과 시 "N장, 단일 출처, 사후 해석 금지" 한계를 함께 적는다
6. 교차검토: REA 실행 여부와 범위, 독립 검토 요약
7. 한계: EP.12 코스피 그림과 도구가 다를 수 있음, 측정 오차, 아카이브 그림의 원래 게시 시점 불확실

- [ ] **Step 3: 커밋**

```bash
git add method/larry_unseen/report.md method/larry_unseen/review-after.md
git commit -m "처음 보는 래리 예측 그림 채점 보고서"
```

---

### Task 10 (2027년 1월): Forecast 2027 2차 채점

이 Task는 ireallytrade에 2027 예측 그림이 공개된 뒤에 실행한다. 공개 전에는 하지 않는다.

- [ ] **Step 1:** 공개 그림 URL을 확인하고 `.research/larry_unseen/2027/`에 내려받는다. SHA-256을 `method/larry_unseen/hashes-2027.json`에 기록한다.
- [ ] **Step 2:** `djia-long.csv`는 2023-11에서 끝난다. 2026-12-11까지의 다우 일봉을 야후 `^DJI`에서 받아 `.research/djia-2027.csv`(date,value)로 저장한다. 2023-11-21 이전 구간이 `djia-long.csv`와 0.5% 안에서 맞는지 확인하고, 이어 붙인 결과를 기록한다.
- [ ] **Step 3:** Task 7과 같은 방식으로 측정 설정을 쓰고, 동결된 `cd.c1`·`cd.c2`로 상관 두 값을 계산한다. 1장뿐이므로 `verdict` 대신 그림 한 장의 위약 51개 분포에서 순위를 보고한다.
- [ ] **Step 4:** `report.md`에 "2차(미래 예측) 결과" 절을 따로 추가하고 커밋한다.
