# 칩노트

국내외 반도체 주가와 수요, 실적, 투자자 수급을 비교하는 정적 대시보드입니다. 페이지에 적힌 기준일의 자료를 사용합니다.

[칩노트 열기](https://box3101.github.io/chip-note/) · [수요·이익](https://box3101.github.io/chip-note/#demand) · [패닉과 매집](https://box3101.github.io/chip-note/panic.html#000660)

## 화면과 분석

- [연구 결과와 미해결 과제](method/status.md)에서 기존 가설의 판정과 데이터 차이를 확인합니다.
- [국내 8종목 수급 비교](panic.html#peers)와 [검증 기록](method/flow.md)에서 급락 2주·4주 뒤 기관 수급과 다음 거래일 진입 성과를 비교합니다.

- [시장 전망과 수요](index.html)에서 주기선, 실적 전망, 유가 및 발표 후 주가를 비교합니다.
- [급락 이후 수급](panic.html)에서 첫 급락과 4주 뒤를 나누어 외국인과 기관의 순매매를 확인합니다.
- [주기선 검증](method/README.md)과 [수급 분석 기록](method/panic.md)에 계산 기준, 출처와 한계를 정리했습니다.

## 실행과 검산

저장소 최상위 디렉터리에서 실행한 뒤 브라우저로 [로컬 화면](http://127.0.0.1:8000/)을 엽니다. 배포용 파일을 따로 빌드할 필요가 없습니다.

```sh
python3 -m http.server 8000 --bind 127.0.0.1
```

아래 명령은 저장소에 포함된 결과를 Python 3과 Node.js에서 검산합니다.

```sh
cd method
python3 -B check_model.py
python3 -B check_timing.py
python3 -B check_panic.py
python3 -B check_flow.py
for test in check_*.mjs
do
  node "$test" || exit 1
done
```

## 배포

코드는 `main`에서 관리합니다. GitHub Pages는 `gh-pages` 브랜치의 최상위 디렉터리를 게시합니다. `main`을 수정하면 검산한 뒤 아래 명령으로 두 브랜치에 같은 커밋을 반영합니다.

```sh
git push origin main
git push origin main:gh-pages
```

[배포 기록](https://github.com/box3101/chip-note/actions)에서 작업의 성공 여부를 확인할 수 있습니다. 기존 칩노트 주소와 책갈피는 그대로 사용할 수 있습니다.

[원본의 칩노트 폴더](https://github.com/box3101/box3101.github.io/tree/5dc12b5898434d05d39b1959a0dbf1aad0feec1b/chip-note)에서 12개 변경 이력을 분리했습니다. 폴더를 저장소 루트로 옮기면서 커밋 식별자와 작성 시각이 바뀌었습니다. 각 커밋 메시지에 원본 링크와 원래 작성 시각을 기록했습니다. 공개된 연구 기록은 투자 결과를 보장하지 않습니다.
