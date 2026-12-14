"""Build normalized chart inputs from the same Korean closes as the panic study."""
from pathlib import Path
import sys
import json

from panic import END, day, load

ROOT = Path(__file__).resolve().parents[1]


def chart(root):
    data = {}
    for code in ("KOSPI", "005930", "000660"):
        p = load(root, code).close.tail(262)
        assert len(p) == 262 and p.index[-1] == END and p.gt(0).all()
        if not data:
            data["dates"] = list(map(day, p.index[-67:]))
        assert list(map(day, p.index[-67:])) == data["dates"]
        data[code] = dict(spot=float(p.iloc[-1]), relative=(100*p/p.iloc[-1]).round(8).tolist())
    return data


if __name__ == "__main__":
    series = chart(Path(sys.argv[1]))
    (ROOT / "forecast-data.js").write_text("const forecastData=" +
        json.dumps(series, separators=(",", ":"), allow_nan=False) + ";\n", encoding="utf-8")
