"""Post-generation comparisons only. Never imported by the path generator."""
import json
import argparse
from pathlib import Path
import numpy as np
from analog import archive, comparison, target, T, compare_png

def verify(root):
    for row in archive("trace-data.js"):
        year = row["year"]
        path = json.loads((root/f"price-only-{year}.json").read_text(encoding="utf8"))
        assert path["date"]==f"{year-1}-12-11"
        assert all(a["end"]<=path["date"] for a in path["inputs"])
        for key,tag in (("value","pure"),("equal","mean")):
            values = np.array([p[key] for p in path["points"] if p["date"].startswith(str(year))])
            assert len(values)==365
            line = np.interp(T,np.linspace(0,1,len(values)),100*np.log(values/values[0]))
            result = comparison(line,target(row))
            png = compare_png(root,row,line,True,tag)
            print(year,tag,round(result["five"],4),len(result["pairs"]),len(result["reference"]),png)
            prior = root/f"nc-{year}-{tag}-rea.json"
            if prior.exists():
                check = json.loads(prior.read_text(encoding="utf-8-sig"))
                for slot,k in [("before","ref"),("after",tag)]:
                    digest = json.loads((root/f"nc-{year}-{k}.json").read_text())["sha256"]
                    assert digest==check["parameters"][slot+"_artifact_sha256"]
                assert check["normalized_result"]["changed_pixels"]==png["changed"]
                print(check["evidence_id"])

if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    verify(cli.parse_args().root)
