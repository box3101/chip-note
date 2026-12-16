"""동결된 목록의 그림만 내려받는다. 이미 본 그림과 SHA-256 이 같으면 표시한다."""
from __future__ import annotations

import json
import time
import urllib.request
from hashlib import sha256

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
                     "bytes": path.stat().st_size, "already_seen": h in seen})
        print(d["name"], h[:12], path.stat().st_size, "이미 봄" if h in seen else "")
    (WORK / "hashes.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
