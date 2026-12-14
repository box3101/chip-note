# Timing Solution의 연도 선택과 윌리엄스 연간선

[제작사 시연 다시 계산](https://box3101.github.io/chip-note/#autoc) · [다우 원본 비교](https://box3101.github.io/chip-note/#yearpool) · [연간 비교 계획](autoc-plan.md)

**제작사의 S&P 500 시연에서 자동 선택된 세 연도와 표시 상관을 재현했다.** 연도를 고른 이후 윌리엄스가 어떤 자료와 비중으로 연간선을 완성했는지는 확인되지 않았다. 다우 연간선에 같은 규칙을 적용한 결과는 약했다.

## 누가 무엇을 보여 줬나

- [윌리엄스의 2019년 CMT 발표](https://timingsolution.com/Videos/LW_ON_CMT.mp4/)의 표본 프레임에서는 VIX와 등락주선 예측 사례를 확인했지만 다우 연간선의 설정 화면을 식별하지 못했다. [2018년 보고서의 제3자 게시본](https://www.scribd.com/document/755532285/Larry-WILLIAMS-Forecast-2018-Annual-Market-Analysis) 차트 37~39 전후에는 추세를 유지한 선과 제거한 선, 과거 55년을 쓴 대조가 나온다. 이어서 Timing Solution 단기 주기를 별도로 소개한다. 자료의 시점과 선 종류가 다르다.
- 제작자는 [Annual patterns 공지](https://timingsolution.groups.io/g/main/topic/new_annual_patterns/104183559)에서 윌리엄스에게서 얻은 아이디어로 2024년을 볼 때 2023·2013년처럼 한 해 앞선 끝자리를 쓰는 방법을 소개했다. [비교 글](https://timingsolution.groups.io/g/main/topic/case_study_decennial_pattern/104242574)에서 일반 10년 간격과 구분했다. 이 패턴은 **Intermarket → Auto-C → Pattern**에 1, 11, 21, 31 등을 넣는 방법이다. [Natural Cycles의 끝자리 선택과 Intermarket 자동 선택](https://timingsolution.groups.io/g/main/topic/forecast_based_on_most/109816585)은 별도 기능이다.
- [제작사 조작 영상](https://timingsolution.com/Temp1/oct_8.mp4#t=332)은 게시 글의 다우 예시와 달리 실제 화면 상단이 GSPC다. 5분 32초에 Intermarket의 Auto Composite 창에서 1년 유사도, 3개, 반전 없음, RPO(1,50,50) 비교, 종가 합성 대상이 보인다. 이 장면의 Pattern은 비어 있다. 5분 49초에는 Composite 보기의 세 행에 원래 시계열을 가리키는 Self와 각 날짜 이동량이 표시된다. **제작사의 시연**이다. 윌리엄스가 직접 이 입력으로 다우 차트를 만들었다고 확인할 수 없다.

## 자동 선택을 맞춘 방법

[제작사 RPO 설명](https://www.timingsolution.com/TS/FAQ/rpo/index.htm)과 [공식 산식 설명](https://timingsolution.groups.io/g/main/topic/difference_between_po_and_rpo/28647699)을 바탕으로 여러 후보를 비교했다. 다음은 화면에 맞은 구현이다.

1. 2024년 10월 7일까지 [S&P 500 종가](https://query1.finance.yahoo.com/v8/finance/chart/%5EGSPC?period1=-631152000&period2=1728345600&interval=1d)로 지수이동평균을 계산한다. 첫 종가로 초기화하고 매 거래일 종가와 직전 평균의 차이 중 2/51을 더한다. 비교값은 종가를 이 평균으로 나누고 1을 뺀다. 상관에서는 백분율 배수가 상쇄된다.
2. 영상에 표시된 251구간은 2023년 10월 6일부터 2024년 10월 7일까지 양 끝을 포함한 252거래일이다. 각 거래일을 k×365.25일 반올림만큼 뒤로 옮긴다. 비거래일은 양쪽의 과거 RPO를 달력일 기준으로 선형보간한다. k×365.2422도 이 세 시차를 똑같이 내므로 연도 길이를 하나로 특정할 수 없다.
3. 피어슨 상관을 계산해 내림차순으로 고른다. 1950년 1월 3일부터의 73개 후보와 칩노트 1985년부터의 38개 후보에서 화면의 상위 세 개가 모두 나왔다. [영상 대조값](autoc-video.json)에 수치와 대조 조건을 기록했다.

| 과거 기준일 | 이동 일수 | 화면 상관 | 독립 계산 |
|---|---:|---:|---:|
| 2017-10-07 | 2,557 | 56.1% | 56.0975% |
| 1993-10-07 | 11,323 | 42.5% | 42.5139% |
| 1991-10-08 | 12,053 | 41.7% | 41.6651% |

단순 종가로는 7·37·60년 전이 선택됐다. 251점만 읽으면 순위는 유지되지만 55.8%, 41.5%, 40.9%다. 휴장일에 직전 값만 쓰면 두 번째 상관은 44.6%가 된다. 이 예시의 정답을 본 뒤 이동평균·보간·간격을 탐색했다. 최초에 평균 처리 5종, 달력일·거래일 2종, 날짜 처리 4종을 조합했고 이후 점 수와 연간 이동 일수도 바꿨다. 별도의 미관측 시험을 통과한 것은 아니다.

**실패 사례**도 있다. [제작사 다우 수동 입력 영상 2분 16초](https://timingsolution.com/Temp1/sep_14.mp4#t=136)의 거래일 252구간에 같은 RPO 가정을 적용했다. 34,699·37,256·33,969일 전의 표시값은 34.6%, 24.8%, 26.2%였으나 내장 종가로는 28.5%, 26.9%, 29.7%였다. 원자료와 수동 설정의 차이를 분리하지 못했다.

## 수동 60년 이동선 검증

[영상 2분 37초](https://timingsolution.com/Temp1/oct_8.mp4#t=157)에서 2025년 1월 1일과 1965년 1월 1일을 지정해 21,915일 차이를 구했다. 3분의 빨간 선을 추출했다. 가로축은 2021년과 2026년 1월 눈금으로 잡고 기준선 왼쪽에서만 과거 종가의 세로 배율과 위치를 맞췄다. 오른쪽의 색상 표본이 있는 열을 비교했다. 화면과 계산선의 색은 아래에서 구분을 위해 바꿨다.

![수동 시연의 기준선 오른쪽과 과거 종가 비교](autoc-line.svg)

- 기준선 오른쪽 234열에서 높이 상관 0.980, 5픽셀 변화 상관 0.847, 평균 절대 오차 2.64픽셀이었다. 경계 표시가 겹친 첫 세 열을 제외한 추가 검사에서는 각각 0.996, 0.941, 2.27픽셀이다. 이동 일수를 365일 늘리거나 줄일 때 변화 상관은 각각 0.022, 0.060이었다.
- [3분 54초](https://timingsolution.com/Temp1/oct_8.mp4#t=234) 수동 상관 표시는 14.7%이고 계산은 14.7702%로 한 자리 반올림 시 14.8%가 된다. [독립 검산과 REA 기록](autoc-line.json)은 이 차이를 포함한다. 이 수동선은 단일 과거 경로의 날짜 이동을 확인하는 실험이다. 세 연도 합성이나 실제 미래 주가를 평가하지 않는다.

## 다우 연간 자연주기선에 적용

[다우로 추정한 2023년 캡처와 2026년 다우](trace.md)는 이미 본 그림이다. 전년 12월 11일까지의 종가로 각 후보군 상위 세 경로를 고르고 각 시작 가격을 100으로 두고 산술평균했다. 후보 선택 뒤 이 합성법은 자체 가정이다. 종가를 날짜에 맞춰 선형보간하며 14일 초과 공백을 건너뛰어야 하는 경로는 제외한다. 1985년 1월 시세 공백도 영향을 준다. 1년 전 경로는 365일을 지나면 기준일 이후 종가를 요구하므로 모든 방식에서 다음 12월 11일까지로 비교를 제한했다. 원본 날짜의 첫 생성값을 빼고 지수 1을 한 눈금으로 가정했다.

| 그림 | 패턴 | 선택된 시차, 년 | 5칸 변화 상관 | 방향 일치 | 변곡점 일치 | 임의 세 해 동등 이상 |
|---|---|---|---:|---:|---:|---:|
| 2026 | 전체 | 45·83·5 | 0.037 | 17/46 | 2/9 | 180/1000 |
| 2026 | 10년 | 100·90·20 | −0.084 | 19/46 | 2/9 | 352/1000 |
| 2026 | 1년 이동 | 101·31·1 | 0.025 | 22/46 | 2/9 | 789/1000 |
| 2023 | 전체 | 60·69·50 | −0.167 | 21/48 | 5/11 | 916/1000 |
| 2023 | 10년 | 60·50·20 | −0.082 | 23/48 | 3/11 | 856/1000 |
| 2023 | 1년 이동 | 61·21·101 | −0.034 | 20/48 | 3/11 | 689/1000 |

상관은 한 칸씩 이동한 5칸 차분, 방향은 겹치지 않는 5칸 차분이다. 좌우 10칸 극값에서 같은 종류를 ±5칸 이내 일대일로 대조했다. 임의 비교는 같은 후보군에서 세 해를 중복 없이 뽑아 1,000회 반복했다. 1년 전을 빼고 400일 경로를 확보해 끝까지 비교해도 이동형은 2026년 0.045와 26/50, 2023년 −0.026과 21/51이었다. [모든 수치](../autoc-data.js)와 [REA 마스크 6쌍](autoc-rea.json)을 남겼다.

이동형은 두 해 모두 일반 10년형보다 상관이 높지만 2023년 방향 일치가 감소했다. 두 해 공통 개선 기준을 충족하지 못했다. 다음으로 확인할 대상은 제작사에서 같은 세 행을 고정한 채 개별 경로와 합성선을 모두 보여 주는 시연이다. 이를 확보해야 정규화·가중치·추세 제거 순서를 직접 대조할 수 있다.

## 재실행

Claude Code로 공개 수학 조건과 결과 해석을 검토했다. REA로 7쌍의 마스크 해시와 변경 픽셀을 확인했다. Node 24에서 내장 종가만으로 3개 표시값, 기준일 이후 변조·삭제, 후보군과 저장값을 검사할 수 있다. 1년 이동은 shifted, 10년 간격은 decade, 전체는 auto다. 세 후보가 부족하면 중단한다.

```powershell
node method/check_autoc.mjs
node method/generate_path.mjs SPX 2024-10-07 auto
```

전체 검증은 [기존 그림](trace.md) 두 장과 파이썬 연구 환경을 준비하고 실행한다. 영상과 원시 시세 파일은 저장소에 올리지 않는다.

```powershell
curl.exe -fL "https://timingsolution.com/Temp1/oct_8.mp4" -o .research/oct8.mp4
curl.exe -fL -A "Mozilla/5.0" "https://query1.finance.yahoo.com/v8/finance/chart/%5EGSPC?period1=-631152000&period2=1728345600&interval=1d" -o .research/auto-spx.json
node method/check_autoc.mjs .research
python -B method/autoc.py .research
python -B method/autoc_line.py .research
foreach ($y in 2026,2023) {
  foreach ($tag in 'autoauto','autodecade','autoshifted') {
    npx.cmd -y rea-agents@7.1.0 compare-web-screenshots ".research/nc-$y-autoref.json" ".research/nc-$y-$tag.json" --json | Set-Content -Encoding utf8 ".research/nc-$y-$tag-rea.json"
  }
}
npx.cmd -y rea-agents@7.1.0 compare-web-screenshots .research/nc-manual-ref.json .research/nc-manual-close.json --json | Set-Content -Encoding utf8 .research/nc-manual-close-rea.json
python -B method/autoc.py .research --check --rea
python -B method/autoc_line.py .research --check --rea
node method/check_autoc.mjs
```
