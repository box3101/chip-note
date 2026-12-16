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
FORECAST_YEAR = re.compile(r"^forecast(19|20)\d\d", re.IGNORECASE)


def market_of(name: str) -> str | None:
    """파일명으로 시장 추정. forecastYYYY 는 그림 제목에서 Task 7 때 확인한다 (2026-12-16 규칙 수정)."""
    if name.lower().startswith("natural"):
        return "DJIA"
    if FORECAST_YEAR.match(name):
        return "확인 필요"
    return None


def classify(items: list[dict], seen_hashes: set[str]) -> list[dict]:
    finals = {(d["name"].lower().split("final")[0]) for d in items
              if FORECAST_YEAR.match(d["name"]) and "final" in d["name"].lower()}
    for d in items:
        name = d["name"]
        years = YEAR.findall(name)
        # 이름에 연도가 여럿이면 가장 늦은 해(예측 대상 연도)를 쓴다
        d["year"] = max(int(y) for y in years) if years else None
        d["market"] = market_of(name)
        stem = name.lower().rsplit(".", 1)[0]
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
        elif "final" not in stem and stem in finals:
            reason = "같은 해 final 판 있음"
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
