"""Offline checks for the 30 October replay, optionally re-run the full study."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def check():
    source = ROOT / "projection-data.js"
    assert source.exists(), "No interview replay generated"
    report = json.loads(source.read_text(encoding="utf8").split("=", 1)[1].strip()[:-1])
    assert [report["dates"][i] for i in [0, 26, 71, 90, 96]] == [
        "2026-10-30", "2026-12-07", "2027-02-15", "2027-03-15", "2027-03-23"]
    for code, asset in report["assets"].items():
        assert len(asset["actual"]) == 31 and report["dates"][30] == "2026-12-11"
        assert len(asset["tests"]) == 15
        assert len(asset["models"]) == 8
        for name, model in asset["models"].items():
            p = model["path"]
            assert len(p) == 97 and abs(p[0]) < 1e-8
            assert (p[71] > p[26]) == model["rise"]
            assert all(y < 2026 for y in model["years"])
            if name in ("4","5","10"):
                assert all((2026-y) % int(name) == 0 for y in model["years"])
            if name == "q":
                assert len(model["periods"]) == 3
            tests = [r for r in asset["tests"] if name in r["calls"]]
            assert all(r["start"] < r["end"] < "2026-10-30" for r in tests)
            assert model["hits"] == sum(r["calls"][name][0] == r["up"] for r in tests)
            assert model["bull"] == sum(r["up"] for r in tests)
            assert model["n"] == len(tests)
    assert len(report["dow"]) >= 7
    assert all(len(row)==3 for row in report["dow"].values()), "Need a detrended shape check"
    assert 0 < report["measurement"]["trend"] <= 1
    assert report["measurement"]["missing"] == [591]
    assert report["measurement"]["maxStep"] < 26
    assert report["measurement"]["minY"] > 70
    assert report["measurement"]["sensitivity"] < .01
    assert all(-1 <= c <= 1 for r in report["dow"].values() for c in r)
    if len(sys.argv) > 1:
        from projection import build, prices, replay, dates
        root = Path(sys.argv[1])
        assert report == build(root)
        for code in report["assets"]:
            p = prices(root, code)
            base = replay(p, dates(), 2026)
            p.loc["2026-11-01":] *= 10
            assert base == replay(p, dates(), 2026)
            assert base == replay(p.loc[:"2026-10-30"], dates(), 2026)
    print("OK: October replay, 3 assets, 8 models, 15 winters and DJIA image comparison")


if __name__ == "__main__":
    check()
