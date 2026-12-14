"""Out-of-window pixel check of the separate manual, single-lag SPX demonstration."""
from pathlib import Path
import argparse
import hashlib
import json
import cv2
import numpy as np
from autoc import ROOT, scores, correlation, artifact

HASH = "2345dc86249d2d9f0b6e2e47b19d24a82b0e20d0881c00fde773c047e92d7160"


def chart(x,y,model):
    """Plot the sampled test columns only. Frame coordinates increase downwards."""
    def line(values, color, dashed):
        points = " ".join(f"{20+(a-849)*2:.1f},{v-70:.2f}" for a,v in zip(x,values) if np.isfinite(v))
        return f'<polyline fill="none" stroke="{color}" stroke-width="2" stroke-dasharray="{dashed}" points="{points}"/>'
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 520 250" role="img" aria-labelledby="title">
<title id="title">제작사 시연 영상의 60년 이동선과 과거 S&amp;P 500 종가로 그린 선 비교</title>
<rect width="520" height="250" rx="12" fill="#f5f8ff"/>
<g font-family="sans-serif" font-size="17" font-weight="600">
<path stroke="#215bd6" stroke-width="3" d="M20 27h24"/><text fill="#174caa" x="50" y="33">영상 측정값</text>
<path stroke="#d85c00" stroke-width="3" stroke-dasharray="5 3" d="M183 27h30"/><text fill="#9b4300" x="220" y="33">21,915일 전 종가로 재현</text>
<path stroke="#dae3f4" d="M20 65H498M20 130H498M20 195H498"/>
{line(y,'#215bd6','none')}
{line(model,'#d85c00','5 3')}
<text fill="#526379" x="20" y="232">시연 기준선 직후</text>
<text fill="#526379" text-anchor="end" x="498" y="232">영상 오른쪽 끝</text>
</g></svg>
"""


def run(root):
    source = root/"oct8.mp4"
    assert hashlib.sha256(source.read_bytes()).hexdigest()==HASH
    video = cv2.VideoCapture(str(source))
    video.set(cv2.CAP_PROP_POS_MSEC,180000)
    ok, frame = video.read()
    video.release()
    assert ok and frame.shape[:2]==(720,1280)
    b,g,r = cv2.split(frame.astype(float))
    x = np.arange(214,1089)
    mask = ((r-np.maximum(b,g)>95)&(g<150))[130:592,x]
    y = np.array([np.median(np.flatnonzero(c))+130 if c.any() else np.nan for c in mask.T])
    js = json.loads((root/"auto-spx.json").read_text())["chart"]["result"][0]
    days = np.asarray(js["timestamp"])//86400
    price = np.array(js["indicators"]["quote"][0]["close"],float)
    good = np.isfinite(price)
    days,price = days[good],price[good]
    assert days[-1]==int(np.datetime64("2024-10-07").astype(int))
    # January tick locations read from x-axis; fit vertical scale on the left only.
    start = int(np.datetime64("2021-01-01").astype(int))
    scale = (1056-212)/(int(np.datetime64("2026-01-01").astype(int))-start)
    t = start+(x-212)/scale
    left = (x<847)&np.isfinite(y)
    right = (x>848)&np.isfinite(y)
    def project(shift):
        assert max(t)-shift<days[-1]
        raw = np.interp(t-shift,days,price)
        return np.polyval(np.polyfit(raw[left],y[left],1),raw)
    def compare(model, valid_cols=right):
        valid = valid_cols[5:]&valid_cols[:-5]
        return dict(columns=int(valid_cols.sum()), corr=round(float(correlation(y[valid_cols],model[valid_cols])),6),
                    five=round(float(correlation((y[5:]-y[:-5])[valid],
                                                 (model[5:]-model[:-5])[valid])),6),
                    mae=round(float(abs(y[valid_cols]-model[valid_cols]).mean()),4))
    model = project(21915)
    target = x>848
    ref = mask[:,target]
    predicted = np.abs(np.arange(130,592)[:,None]-model[target])<=1
    artifact(root,"manual-ref",ref)
    artifact(root,"manual-close",predicted)
    return chart(x[target],y[target],model[target]), dict(screen=14.7, calculated=round(100*float(scores(days,price,252,[21915])[0]),4),
                lag=21915, result=compare(model), afterBoundary=compare(model,right&(x>851)),
                earlier=compare(project(21915+365)),
                later=compare(project(21915-365)), changed=int((ref^predicted).sum()))


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("--check",action="store_true")
    parser.add_argument("--rea",action="store_true")
    args = parser.parse_args()
    svg,result = run(args.root)
    print(result)
    if args.rea:
        from lags import proof_masks
        record = dict(year="manual", cases={"close":{"png":result}})
        result["rea"] = proof_masks(args.root,[record],"")["nc-manual-close"]
    for name,body in [("autoc-line.json",json.dumps(result,indent=2)+"\n"),("autoc-line.svg",svg)]:
        path = ROOT/"method"/name
        if args.check:
            assert path.read_text(encoding="utf8")==body
        else:
            path.write_text(body,encoding="utf8")
