import sys
from pathlib import Path

# larry_unseen 모듈과 method/natural.py 를 바로 import 하기 위한 경로
HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
