import sys
from pathlib import Path

# 테스트에서 digitize, scoring, candidates 를 바로 import 하기 위한 경로 추가
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
