# 칩노트

국내외 반도체 주가와 수요, 실적, 투자자 수급을 비교하는 정적 대시보드입니다. 페이지에 적힌 기준일의 자료를 사용합니다.

[예상 차트](https://box3101.github.io/chip-note/chip.html) · [패닉과 매집](https://box3101.github.io/chip-note/#panic) · [수요·이익](https://box3101.github.io/chip-note/#demand)

## 화면과 분석

- [WillTrend와 WillStop](https://box3101.github.io/chip-note/#will)에서 알파벳의 반등 실패와 재진입, 코코아의 두 선을 비교합니다. [검증 보고서](method/will.md)에는 공개선과의 오차, 국내 세 대상의 가상 거래와 계속 보유 결과가 있습니다.

- [코스피 방송선과 재현선](https://box3101.github.io/chip-note/#weekly)에서 11월 2일 기준 방송선과 가격만 쓴 8개 후보를 비교합니다. [주봉 검산 보고서](method/kospi_cycle/weekly.md)에는 20년 계절 평균이 첫 주에 어긋난 이유와 표본을 바꾼 결과를 정리했습니다.

- [Pro-Go와 실제 기관 매수](https://box3101.github.io/chip-note/#progo)에서 미국 국채선물 공개 그림의 두 선을 가격으로 재현하고, 국내 199종목의 상향 교차와 기관 순매매를 비교합니다. [검증 보고서](method/progo.md)에서 갭의 부호에 따라 교차의 의미가 어떻게 달라지는지 확인할 수 있습니다.

- [국내 계절선과 기관 매수](https://box3101.github.io/chip-note/#seasonflow)에서 첫 급락 후 11거래일째 만든 계절선과 실제 주가를 비교합니다. [검증 보고서](method/seasonflow.md)에는 과거 같은 시기와 무작위 날짜의 비교, SK하이닉스에서 놓친 상승과 손실 사례가 있습니다.

- [IBM 계절성과 추세 전환](https://box3101.github.io/chip-note/#ibm)에서 매년 10월 15일 이후 시세와 이전 연도 평균을 비교합니다. [전문가 매수의 대용 지표와 Pinch/Paunch, 추세 이탈 검증](method/october.md)에는 손실과 미진입 사례도 포함했습니다.
- [36차 필터와 연도 비중의 한계](method/ceiling.md)에서 원본 없이 계산한 선과 원본 전체를 보고 얻은 상관 상한을 구분했습니다.

- [닮은 해 찾기](https://box3101.github.io/chip-note/#ranked)에서 2023·2024·2026년 공개선과 과거 연도 상위 5개, 하위 5개, 전체 55개의 합성선을 비교합니다. [선택 기준과 연도별 검증 결과](method/ranked.md)를 확인하세요.

- [2024년 공개선과 비교](https://box3101.github.io/chip-note/#oak)에서 Oak Harvest가 소개한 윌리엄스의 자연주기선과 과거 종가로 만든 다우·S&P 500 후보를 겹쳐 봅니다. [사전 기준과 24개 조합의 결과](method/oak.md)를 확인하세요.

- [단기파와 등락 누적](https://box3101.github.io/chip-note/#ripple)에서 원본 고점·저점을 눌러 어떤 굴곡을 놓쳤는지 비교합니다. [여섯 계산법과 무작위 연도 대조](method/ripple.md)를 함께 확인하세요.
- [추세와 굴곡 비교](https://box3101.github.io/chip-note/#drift)에서 55년 종가로 만든 연간선에 추세를 더하기 전후를 봅니다. [검증 보고서](method/drift.md)에 원본의 작은 방향 전환까지 재현할 수 있는지 정리했습니다.
- [자연주기선 실험](https://box3101.github.io/chip-note/#natural)에서 제작사 예시와 윌리엄스 연간선을 구분해 비교하고, 종가만으로 아홉 시장의 연간선을 만들어 CSV로 저장합니다. [계산과 검증](method/natural.md)을 함께 확인하세요.
- [세 연도 선택 규칙 비교](https://box3101.github.io/chip-note/#transfer)에서 2023년 그림에 맞춘 시차나 순위를 2026년에 적용한 결과와 각 그림에 가장 잘 맞는 조합을 비교합니다. [전수 검사와 날짜 이동 대조](method/transfer.md)를 함께 확인하세요.
- [세 연도 합성선 비교](https://box3101.github.io/chip-note/#blend)에서 제작사 영상에서 읽은 선과 다섯 가지 합성선을 겹쳐 보고 기준일 이후 오차를 비교합니다. [검증 보고서](method/blend.md)에 다우 연간선에 적용한 결과와 한계를 정리했습니다.
- [Timing Solution의 S&P 500 시연 재현](https://box3101.github.io/chip-note/#autoc)에서 제작사가 선택한 세 해와 상관을 종가로 다시 계산합니다. [다우 연간선 비교](https://box3101.github.io/chip-note/#yearpool)에서 1·11·21년 전 방식과 일반 10년 간격을 바꿔 볼 수 있습니다. [조작 순서와 재현 범위](method/autoc.md)를 함께 확인하세요.

- [강한 주기 3개 연장](https://box3101.github.io/chip-note/#spectrum)에서 종가로 만든 세 가지 선과 원본을 보고 맞춘 선을 비교할 수 있습니다. [종가 생성기](https://box3101.github.io/chip-note/#generate)에서 주기 길이·진폭·위상을 확인하고 오프라인으로 저장할 수 있습니다. [연간 주기 검증](method/spectrum.md)에 다른 연도 적용과 무작위 대조를 정리했습니다.

- [자연주기선 시간축 비교](https://box3101.github.io/chip-note/#timing)에서 과거 5개 해의 시작일과 속도를 바꾼 결과를 확인할 수 있습니다. [종가 생성기](https://box3101.github.io/chip-note/#generate)의 흐름 맞춤과 고저점 맞춤은 원본 없이 동작합니다. [두 방식 모두 두 그림에서 일관되게 개선되지 않았습니다.](method/clockfit.md)

- [반올림 순서 비교](https://box3101.github.io/chip-note/#stages)에서 같은 연도별 비중을 유지한 채 반올림 위치를 바꾸거나 가장 크게 어긋난 날로 이동할 수 있습니다. [중간 반올림 검사](method/stages.md)에 앞부분만 보고 맞춘 결과와 전체 자료를 사용한 오차 하한을 정리했습니다.
- [가격 변동 폭과 등락 방향 비교](https://box3101.github.io/chip-note/#amplitude)에서 같은 기간에 입력을 바꿔 보거나 원본 높이를 사용하지 않은 평균선을 확인할 수 있습니다. [변동 폭과 로그 수익률 검사](method/amplitude.md)에 재현이 어려운 구간을 정리했습니다.
- [연도별 비중 검증](https://box3101.github.io/chip-note/#lags)에서 공개선 앞 절반으로 정한 연도와 비중을 뒤쪽에서도 유지해 비교합니다. [70가지 오차 하한과 가림 실험](method/lags.md)에 고정 비중 가설이 실패한 범위를 정리했습니다.
- [계단 높이의 역산과 종가 생성 비교](https://box3101.github.io/chip-note/#rounding)에서 반올림 직전의 계산값을 살펴보고 과거 연도의 실제 등락으로 만든 선으로 전환할 수 있습니다. [정수 입력의 최소 범위](method/rounding.md)를 함께 확인하세요.
- [윌리엄스 공개선과 날짜별 비교](https://box3101.github.io/chip-note/#axis)에서 과거 종가로 생성한 다우 예상선을 두 그림의 월 눈금에 맞춰 대조합니다. [시간축 검증](method/axis.md)에 거래일과 평일을 구분한 근거를 정리했습니다.
- [종가만으로 예상선 만들기](https://box3101.github.io/chip-note/#generate)에서 아홉 시장 또는 개인 CSV로 기준일 이후 경로를 계산하고 오프라인 HTML로 저장할 수 있습니다. [산식과 과거 검증](method/standalone.md)에 윌리엄스 공개선과 달라지는 구간을 정리했습니다.
- [다우 과거 연도 합성과 가림 검사](https://box3101.github.io/chip-note/#mixture)에서 윌리엄스의 공개선 전체를 보고 맞춘 결과와 앞 절반만 사용한 결과를 번갈아 볼 수 있습니다. [세 해 전수 탐색과 오차 하한](method/triples.md)에 연도 수를 풀었을 때의 한계도 정리했습니다.
- [과거 다우 가격에서 자연주기선 생성](https://box3101.github.io/chip-note/#analog)에서 유사 연도와 전체 평균, 끝자리 평균을 공개선에 겹쳐 봅니다. [1915년부터의 종가와 두 그림 대조](method/analog.md)에 참조 연도와 재현에 실패한 구간을 기록했습니다.
- [래리 윌리엄스 자연주기선 복원](https://box3101.github.io/chip-note/#trace)에서 2026년과 2023년 공개선의 굴곡을 확대해 세 가지 복원 방식과 비교합니다. [좌표 추정과 REA 검산](method/trace.md)에 눈금 간격과 원식 추정의 한계를 정리했습니다.
- [1천만 원 가상 계좌](https://box3101.github.io/chip-note/#capital)에서 주간 확인, 일간 선제, 분할과 조기 매도 등 10가지 전략을 코스피와 비교합니다. [거래별 손익과 실패 사례](method/capital.md)에 보유 한도와 특정 종목이 성과에 미친 영향을 정리했습니다.
- [첫 급락 후 진입 시점](https://box3101.github.io/chip-note/#entry)에서 같은 213건을 0~8주 대기와 공포·기관·돌파·주기선 기준으로 비교합니다. [연도별 선택과 실패 사례](method/entry.md)에 공통 청산일과 두 조기 매도 규칙을 함께 기록했습니다.
- [급락 전 월별 관심종목](https://box3101.github.io/chip-note/#watch)에서 116개월의 실적 선별 명단을 확인합니다. [191종목의 급락과 기존 8종목 대조](method/watch.md)에 기관 수급, 200일선, 가격 반전과 10% 하락 후 청산 결과를 정리했습니다.
- [기관 순매수 후 큰 상승](https://box3101.github.io/chip-note/#conviction)에서 666건의 기관 매수 강도·주체·거래량·업종 ETF·영업이익을 비교합니다. [11개 조건별 검증](method/conviction.md)에 63거래일 성과와 연도별 예측 오차를 정리했습니다.
- [급락 뒤 기관 순매수와 WTI 저점](https://box3101.github.io/chip-note/#oil-flow)에서 SK하이닉스 10건의 당시 조건을 확인하고, [추가 191종목에서 시장 반등과 종목 차이를 나눈 결과](method/oil-flow.md)를 비교합니다.
- [유가와 변곡점](https://box3101.github.io/chip-note/#oil-lead)에서 WTI 고점·저점 이후 6~10주, 13~26주, 달력상 3~6개월을 비교합니다. [국내 3개 시장 검증](method/oil-lead.md)에 금리·금을 더한 방향 예측과 하락·회복 사례를 정리했습니다.
- [시장 조건으로 과거 연도 선택](https://box3101.github.io/chip-note/#match)에서 가격만으로 고른 다섯 해와 금리·WTI·산업생산·대통령 임기를 반영한 다섯 해를 비교합니다. [23년 검증과 2월 중순 사례](method/match.md)에 당시 발표 자료와 개정치의 차이를 기록했습니다.
- [다우 자연주기선 두 해 비교](https://box3101.github.io/chip-note/#steps)에서 2023년과 2026년의 공개선에 같은 계산법을 적용합니다. 참조 연도·등락 누계·파동 설정을 바꾸고 [108개 조합의 재현성과 실제 방향 적중](method/steps.md)을 확인할 수 있습니다.
- [연초에서 2월 중순까지](https://box3101.github.io/chip-note/#annual-vote) 두 연간 평균선의 방향을 확인하고, 4주 단위로 비교합니다. [2023년 자연주기선](https://box3101.github.io/chip-note/#natural23)의 지수 판독과 [다우·S&P 500의 22년 검증](method/committee.md)을 함께 볼 수 있습니다.
- [연간 예상 차트](https://box3101.github.io/chip-note/#annual)에서 윌리엄스의 2026년 다우·엔비디아 공개선과 실제 종가를 비교합니다. 7개 시장의 2016~2025년 재현과 2027년 실험에는 [별도로 검증한 8가지 계산법](method/annual.md)을 사용합니다.
- [예상선 선택과 보류](https://box3101.github.io/chip-note/#selection)에서 직전 16구간의 성적과 시장 여건을 확인합니다. [같은 시점에서 비교한 결과](method/selection.md)에 63거래일과 2월 중순에 맞춘 41·43거래일 검증을 나눠 기록했습니다.

- [예상선 비교](https://box3101.github.io/chip-note/#phase)에서 기준일을 바꾸며 고정 B식과 종목별 합성파, 달력 평균을 비교합니다. [공개 그림의 이동 일수와 예측력 검증](method/phase.md)에 133가지 변위와 63개 시작 일정 결과를 기록했습니다.

- [2월 중순 전망과 급락 후 상승 지속](https://box3101.github.io/chip-note/#continuation)에서 과거 겨울과 63일 반등 사례를 선택해 당시 조건을 확인합니다. [주기선이 급락을 반복하는 이유](method/continuation.md)와 404건의 연장 보유 결과를 정리했습니다.

- [언제 팔았어야 할까?](https://box3101.github.io/chip-note/#exits)에서 기관 순매수 뒤 매도한 날과 이후 주가를 확인합니다. [같은 진입 804건의 매도 비교](method/exit.md)에 63·70·126일 보유와 수급 및 가격 조건별 수익률, 낙폭, 실패 사례를 정리했습니다.

- [첫 8거래일 매집 신호](https://box3101.github.io/chip-note/#absorb)에서 급락 직후 종가와 기관·외국인 수급을 날짜별로 재생합니다. [조기 진입과 10일 대기 비교](method/absorb.md)에 1,924건의 신호 판정과 손실·미진입 사례를 정리했습니다.

- [반도체 급락과 첫 10일 수급](https://box3101.github.io/chip-note/#memory)에서 진입·청산 시점을 바꿔 보고, [업황 대조 기록](method/memory.md)에서 당시의 마이크론 상대 강도와 재고, 하이닉스 판매가격과 이익 전망을 확인할 수 있습니다.

- [급락 4주 뒤 기관 수급](https://box3101.github.io/chip-note/#four)에서 SK하이닉스와 추가 191종목을 비교합니다. [검증 결과](method/four.md)에 같은 기간의 연기금 등·투신 동반 매수, 과거 비교 주와 추세 이탈 청산을 정리했습니다.

- [자금 흐름·매집 지표](https://box3101.github.io/chip-note/#money)에서 공개 차트 5건의 판독값과 추정선을 겹쳐 보고, 코스피와 국내 8종목으로 바꿔 볼 수 있습니다. [지표 역설계와 실제 수급 검증](method/money.md)에서 가격으로 기관 순매수를 식별할 수 있는지 확인했습니다.

- [Williams Pinch/Paunch 비교](https://box3101.github.io/chip-note/#paunch)에서 SPY 공개선과 추정한 8봉 ADX의 오차를 확인하고 국내 일봉·주봉을 볼 수 있습니다. [원본 대조와 국내 검증](method/paunch.md)은 공개 차트 재현과 반등 예측력을 따로 평가합니다.

- [연기금·투신·사모 비교](https://box3101.github.io/chip-note/#desks)에서 기존 8종목과 추가 191종목의 급락 후 첫 5일·10일 수급을 비교합니다. [회복 전 수급 검증](method/desks.md)에 하이닉스 세부 주체, 같은 날 발생한 급락 비교와 실패 사례가 있습니다.

- [실적·반도체 업황과 기관 순매수](https://box3101.github.io/chip-note/#fundamentals)에서 하이닉스와 삼성전자 급락 46건의 실적 발표와 SOX 흐름을 비교합니다. [조건을 맞춘 결과와 한계](method/context.md)에 연도별 검증과 다음 분기 D램 가격을 정리했습니다.

- [급락 직후 10일 수급](https://box3101.github.io/chip-note/#pressure)에서 기관·외국인의 순매수 전환과 매도세 둔화를 비교합니다. [검증 기록](method/pressure.md)에 거래량 대비 순매매, ProGo·Williams A/D, 추세 확인과 청산 실험을 정리했습니다.
- [급락 후 첫 20거래일](https://box3101.github.io/chip-note/#early)에서 세 조건의 첫 충족일과 4주 차를 비교합니다. [진입 시점과 반등 전 수급 검증](method/early.md)에서 기존 비교에서 빠진 사건과 실패 사례도 다룹니다.
- [급락 후 저점과 주기 확인](https://box3101.github.io/chip-note/#confirmation)에서 기관 순매수·VIX·코스피 상승 종목 수가 겹친 사례와 주기별 예상선을 비교합니다. [시작일과 자료 시차에 따른 결과](method/confirmation.md)를 함께 확인하세요.
- [윌리엄스 VIX 발표선 비교](https://box3101.github.io/chip-note/#harmonics)에서 2019년 차트 세 장과 실제 VIX를 겹쳐 봅니다. [주기 선택·배음 검증](method/harmonics.md)에 국내 3개 대상의 63거래일 평가와 삼성전자 시작일 민감도를 정리했습니다.
- [인터뷰 당시 차트 재현](https://box3101.github.io/chip-note/#replay)에서 2026년 10월 30일까지의 가격으로 구성한 8개 방식을 비교합니다. [사용 도구와 공식 공개선 대조](method/projection.md)에 재현 과정과 확인되지 않은 설정을 구분했습니다.
- [연구 결과와 미해결 과제](method/status.md)에서 기존 가설의 판정과 데이터 차이를 확인합니다.
- [국내 8종목 수급 비교](chip.html#peers)와 [검증 기록](method/flow.md)에서 급락 2주·4주 뒤 기관 수급과 다음 거래일 진입 성과를 비교합니다.
- [시장 전망과 수요](chip.html)에서 주기선, 실적 전망, 유가 및 발표 후 주가를 비교합니다.
- [급락 이후 수급](chip.html#panic)에서 첫 급락과 4주 뒤를 나누어 외국인과 기관의 순매매를 확인합니다. 기존 panic.html 주소는 같은 페이지로 이동합니다.
- [주기선 검증](method/README.md)과 [수급 분석 기록](method/panic.md)에 계산 기준, 출처와 한계를 정리했습니다.

## 예상 차트

코스피, 삼성전자, SK하이닉스, 미국 SOX의 과거 66거래일과 향후 66거래일을 한 시간축으로 표시합니다. 파란색은 종가, 주황색은 과거 주기선과 미래 연장선입니다. 두 선의 세로 범위는 각각 맞췄습니다. 높이와 교차는 매매 신호로 해석할 수 없습니다. 기본 B식과 비교용 A식은 [공개 차트에서 추정한 계산식](method/README.md)입니다.

국내 차트는 [수급 분석용 원자료](method/flow.md)로 저장소 루트에서 `python -B method/forecast.py .research`를 실행해 입력을 만듭니다. 미국 SOX는 기존 주기 연구의 마지막 네 구간 수익률로 오래된 66개 입력을 근사하고 검산 자료의 196개 가격 비율과 연결합니다. check_audit.mjs에서 네 시장의 두 추정식을 다시 계산해 기존 예상선과 대조합니다. 최근 66거래일의 가격은 미래 주기선 산식에 들어가지 않습니다.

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
python3 -B check_projection.py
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
