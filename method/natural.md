# Natural Cycles의 연간선은 어떤 가격을 평균하는가

[비교와 생성](https://box3101.github.io/chip-note/#natural) · [대조 순서](natural-plan.md) · [168개 계산 결과](natural-search.json) · [측정 좌표와 후보선](../natural-data.js) · [REA 21쌍](natural-rea.json)

**2009년 제작사 예시는 종가가 이동평균에서 벗어난 비율을 달력별로 평균하고 12차 배음까지 남기면 비슷해졌다.** 같은 설정으로 윌리엄스의 두 연간선을 설명하지 못했다. 칩노트의 기본 예상선은 유지하고 별도 실험으로 공개했다.

## 공개 설명과 실제 화면

- [Timing Solution 매뉴얼](https://www.timingsolution.com/TS/Mini/94/index.htm)은 전체 기간, 최근 구간, 10년·4년 간격 선택과 배음 수 조절을 설명한다. [설정 예시](https://www.timingsolution.com/TS/Mini/94/index.6.gif)에 12가 표시된다. 2009년 그림의 설정을 직접 보여 주는 화면은 아니다.
- [제작사 2009년 글](https://www.timingsolution.com/TS/Articles/patterned_cycles/)의 [전체 기간](https://www.timingsolution.com/TS/Articles/patterned_cycles/p1.gif), [최근 10년 빨간 선](https://www.timingsolution.com/TS/Articles/patterned_cycles/p3.gif), [끝자리 9 초록 선](https://www.timingsolution.com/TS/Articles/patterned_cycles/p5.gif)을 구분했다. 매뉴얼의 Fast 기본 기간과 달리 이 예시에는 10년이라고 명시돼 있다. [제작자 답변](https://timingsolution.groups.io/g/main/topic/natural_cycles_explanation/28641583)에는 진행 중인 2009년도 들어간다.
- 기준일은 화면의 8,472.40과 [고정 다우 종가 CSV](https://raw.githubusercontent.com/vincentarelbundock/Rdatasets/344c7f17be87da7edb1836c2d13123c65807dca6/csv/stevedata/DJIA.csv)를 대조해 2009년 6월 25일로 추정했다. 1885년 2월부터 기준일까지만 읽었다. 당시 소프트웨어의 시세와 완전히 같은지는 확인하지 못했다.
- 1월 눈금부터 다음 1월 눈금 직전까지 원본 열을 읽었다. 각 선의 폭은 685·543·543픽셀이다. 색상 마스크에서 열별 높이의 중앙값을 구하고 세로 방향을 뒤집어 365점으로 보간했다. 빨간 선의 설명 상자와 화살표는 좌표로 제외했다. 상수항을 뺀 주파수별 제곱 크기 합 중 1~12차 비중은 각각 99.67%, 99.99%, 99.98%였다. 그림의 해상도와 선 두께에 따른 오차가 있다.

## 과거 종가만 쓰는 후보식

1. 첫 종가로 EMA를 시작한다. 이후 거래일마다 직전 EMA에 종가와 직전 EMA의 차이 중 2/183을 더한다. 종가를 그날의 EMA로 나누고 1을 뺀다. 전체 시계열에서 먼저 계산한 뒤 연도를 선택한다.
2. 같은 연도 안에서 관측 사이의 비거래일은 첫 5일까지 선형 보간한다. 기준일 뒤 자료로 연장하지 않는다. 윤년을 포함해 1월 1일부터 지난 일수에 365를 곱하고 해당 연도의 일수로 나눈 뒤 내림한다.
3. 같은 칸의 관측값을 산술평균한다. 비어 있는 칸은 이웃 칸으로 보간하고 양쪽 끝은 가까운 값으로 채운다. 365점 실수 푸리에 변환의 상수항과 1~12차를 남기고 역변환한다. 임의 시간 이동과 반전은 없다.
4. 화면은 각 선의 최저와 최고를 0과 100으로 따로 맞춘다. 계산과 CSV의 oscillator 열에는 원본 그림의 높이가 들어가지 않는다. 상대 높이는 지수 수준이나 수익률이 아니다.

**EMA 길이와 휴장일 처리 방식은 자체 추정이다.** 연초 대비 수준, 로그, 각각의 양 끝 직선 추세 제거, EMA·단순·중심 이동평균 대비 비율 8개 기간까지 총 28개 변환을 비교했다. 이를 달력, 거래 순서, 달력 보간의 세 방법과 당해 포함 여부에 각각 조합했다. 거래 순서 방식의 진행 중인 해는 252일로 가정했다. 중심 이동평균 분석도 기준일까지 잘라서 계산했다. 직전 연구의 [세 연도 자동 선택](transfer.md)과 다른 계산이다.

## 2009년 제작사 그림 검증

전체와 최근 10년 그림의 높이 및 5일 변화 상관 네 값 평균으로 후보를 골랐다. 1위는 182일 EMA와 보간으로 0.9504, 2위는 126일 EMA와 비보간으로 0.9500이다. 아래 각 칸은 높이 상관과 5일 변화 상관을 순서대로 나타낸다.

| 계산 | 전체 · 탐색 | 최근 10년 · 탐색 | 끝자리 9 · 별도 대조 |
|---|---:|---:|---:|
| 182일 EMA · 고정 | 0.976 / 0.932 | 0.949 / 0.945 | 0.965 / 0.945 |
| 126일 EMA · 대조 | 0.964 / 0.939 | 0.941 / 0.957 | 0.989 / 0.982 |
| 연내 로그 직선 추세 제거 | 0.950 / 0.934 | 0.946 / 0.958 | 0.548 / 0.811 |
| 연초 대비 종가 | −0.306 / −0.082 | 0.933 / 0.918 | −0.052 / −0.049 |
| 182일 EMA · 2009년 제외 | 0.956 / 0.927 | 0.773 / 0.797 | 0.955 / 0.942 |

끝자리 9 그림은 [대조 순서](natural-plan.md)를 작성한 뒤 처음 열었다. 당시까지 같은 끝자리의 1889~2009년 자료를 사용했다. 최근 10년은 2000년부터 기준일까지로 가정했다. 당해 제외 대조에서는 1999~2008년이다. 세 그림은 같은 글에 있고 입력 기간도 겹친다. 별도 대조에서 126일 방식이 더 잘 맞았다. 이 결과만으로 기간이나 보간 방식을 식별할 수 없어 고정 후보를 교체하지 않았다.

## 윌리엄스 연간선에서 실패한 부분

[이미 본 2026년 다우와 2023년 방송 그림](trace.md)에 같은 182일 방식과 12차 배음을 적용했다. 2023년은 다우로 추정했다. [내장 다우](../path-history.js)의 전년도 12월 11일까지 자료와 [기존 날짜 대응](axis.md)을 사용했다. 제작사 실험과 입력 자료의 시작일이 다르다. 두 칸의 수치는 높이 상관과 5칸 변화 상관이다. 거래일·평일 간격이므로 제작사 그림의 달력 5일과 구분한다.

| 과거 선택 | 2023년 추정 | 2026년 |
|---|---:|---:|
| 전체 기간 | −0.432 / 0.225 | −0.662 / −0.199 |
| 최근 10년 | 0.670 / 0.343 | 0.503 / −0.079 |
| 끝자리 일치 | −0.441 / −0.070 | −0.769 / −0.119 |

최근 10년은 높이만 보면 닮은 부분이 있지만 2026년의 굴곡이 어긋난다. 이 세 설정으로 윌리엄스의 연간선을 복원하지 못했다. 새로운 윌리엄스 연도나 실제 시장 예측력을 확인한 결과는 없다. 다음 대조에서는 126일·182일과 보간 여부를 각각 분리하고, 두 계산의 결과가 크게 갈리는 다른 제작사 사례를 우선 확인한다.

## 재실행

[후속 연구](drift.md)에서는 최근 55년의 가격으로 추세를 더해 보고, 반올림과 배음 개수가 원본 굴곡을 설명하는지 검사했다.

[브라우저 계산기](../natural-engine.js)는 아홉 시장의 종가로 2000~2027년 중 선택한 연도의 선을 만든다. 전년도 12월 11일 기준으로 자르고 일부 연도만 있는 경우도 포함한다. 4년·5년 간격과 1·4·24차 배음은 추가 실험용이다. [Python 계산](natural.py)에서는 아래 첫 명령으로 그림 없이 여섯 선을 내보낸다. 위의 고정 CSV를 .research/djia-long.csv로 준비한다.

```powershell
python -B method/natural.py .research --prices-only
python -B method/check_natural.py
node method/check_natural.mjs
```

전체 재계산에는 NumPy, pandas, SciPy, Pillow와 기존 연구 환경을 사용한다. [다우 그림 준비](trace.md)에 따라 두 파일을 둔다. 제작사 원본은 로컬에서만 읽는다. REA 공식 CLI로 원본과 후보 마스크 21쌍을 대조하고 변경 픽셀 수와 SHA-256을 재검산했다. 픽셀 차이는 선 굵기의 영향도 받는다. Claude Code에는 비식별 수학 설계와 수치만 전달해 검증 범위와 대조 해석을 독립 검토했다.

```powershell
foreach ($n in 1,3,5) {
  Invoke-WebRequest "https://www.timingsolution.com/TS/Articles/patterned_cycles/p$n.gif" -OutFile ".research/nat-p$n.gif"
}
node method/check_autoc.mjs .research
python -B method/natural.py .research --check
foreach ($s in 'p1','p3','p5','2023','2026') {
  $tags = if ($s.StartsWith('p')) { 'main','second','bridge','price','past' } else { 'all','ten','digit' }
  foreach ($tag in $tags) {
    npx.cmd -y rea-agents@7.1.0 compare-web-screenshots ".research/nc-$s-natref.json" ".research/nc-$s-nat$tag.json" --json | Set-Content -Encoding utf8 ".research/nc-$s-nat$tag-rea.json"
  }
}
python -B method/natural.py .research --check --rea
```
