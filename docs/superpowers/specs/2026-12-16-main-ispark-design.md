# 새 메인(테마 대장 전략) ispark-ui 재구성 설계

**날짜:** 2026-12-16
**대상:** `index.html` (공개 사이트 첫 화면, 테마 대장 전략 설명)
**목적:** 지금의 자체 스타일 한 장짜리 페이지를 ispark-ui 컴포넌트로 다시 짜서, 칩노트 연구 화면(`chip.html`)과 같은 디자인 언어로 보이게 한다.

## 확정한 결정

| 항목 | 결정 | 이유 |
|---|---|---|
| 전체 구조 | B안: 한 장 스크롤 + 옆 목차 | 위에서 아래로 이어 읽는 문서형 내용이라서 |
| 다크모드 | 제거 (밝은 화면만) | ispark-ui는 밝은 색이 고정이고, `chip.html`도 밝은 화면만 씀 |
| 내용 | 지금 `index.html`의 문구·숫자를 그대로 유지 | 원문 충실성. 핵심 숫자 36개 검사를 계속 통과해야 함 |
| 스타일 출처 | `ispark-ui.css`를 링크하고, 페이지 전용 CSS는 `<style>` 안에 최소로만 둠 | ispark-ui 컴포넌트 우선 사용 규칙. 새 CSS 파일은 만들지 않음 |

## 화면 구성 (위 → 아래)

1. **상단 바**: 왼쪽은 `chip.svg` 로고와 "칩노트"(`./` 링크), 오른쪽은 `ui-button variant-outline size-md shape-rounded` "칩노트 연구 화면 →"(`chip.html`).
2. **머리말**: `ui-page-header`
   - 제목: "Average - Theme Leader"
   - 설명: "가장 뜨거운 테마의 대장 하나만 산다 · 콤보 자동매매 대장 전용 모드"
   - 오른쪽 actions 자리에 `ui-badge`를 둔다. `variant-primary shape-pill` + dot "운영 중 · 기록 쌓는 단계", `variant-default` "2026.12.16 기준".
3. **한 줄 요약**: `ui-alert`(기본 info 색). 문구는 원문의 한 줄 요약 그대로.
4. **KPI 4칸**: 페이지 전용 카드(흰 배경, `--color-border` 계열 테두리). 실행 09:24:05, 익절 +4~8%(success 색), 손절 −4%(danger 색), 청산 15:15. 모바일(≤600px)에서는 2열.
5. **본문 2단**: 왼쪽 목차 150px, 오른쪽 구역 카드.
   - 데스크톱(>860px): 목차가 `position:sticky`로 따라다니고, 현재 읽는 구역이 강조된다(왼쪽 3px primary 선, primary 글자색).
   - 모바일(≤860px): 목차가 위쪽에 붙는 `ui-tab size-md` 가로 스크롤로 바뀐다. 현재 구역은 `is-active`.
   - 목차 항목: 01 언제 · 02 테마 · 03 대장 · 05 쉬는 조건 · 06 매수 · 07 주문 · 08 기록 · 09 성적 · 오늘 예시 · 요약. 04 대장 순위는 03 카드 안에 소제목으로 둔다(지금 구조와 같음).
6. **구역 카드**: 흰 카드(둥근 12px, 옅은 그림자). 머리에 번호 배지(`ui-badge variant-primary` "03")와 제목, 필요하면 상태 배지를 붙인다.

## 구역별 컴포넌트

| 구역 | 표현 |
|---|---|
| 01 언제 | 문단 2줄 |
| 02 테마 | ① 자격 조건 2개를 `ui-badge variant-primary`로(+3% 3개↑, 상승 50%↑) 보여주고 사례 메모를 붙인다. ② 세 순위는 `ui-table`(3행). ③ 1위 규칙은 문단. ④ "2위로 안 내려감"은 `ui-alert` warning. shadowT0는 작은 메모 |
| 03 대장 (+04 순위) | 조건 표는 `ui-table`(5행)이고 기준 칸 숫자는 `ui-badge`. KIS/네이버 대체와 탈락 기록은 목록. S7 예외는 `ui-alert` info. 04 점수식은 강조 박스, 급등 탄력과 동점 규칙은 목록 |
| 05 쉬는 조건 | 머리에 `ui-badge variant-danger` "하나라도 걸리면 매수 안 함". 순서 카드 4개를 가로로 두고, 각 카드에 danger 배지 번호·조건·쉬는 이유를 넣는다. 모바일은 2×2 |
| 06 매수 | `ui-table` 4행(진입·익절·손절·청산), 익절·손절 숫자는 success·danger 색. 공시 참고는 작은 메모 |
| 07 주문 | 평소와 쉬는 날은 2열 작은 카드, 매수 날 09:24 a·b·c와 15:15는 카드. "안 사지는 경우"와 "비상 15:16"은 `ui-accordion`으로 접는다(`details/summary`에 ispark 클래스, JS 없음) |
| 08 기록 | `ui-accordion` 한 항목 "기록 파일 3개"를 펼치면 `ui-table`(파일·내용)이 나온다 |
| 09 성적 | 머리에 `ui-badge variant-warning` "표본 작음". `ui-table` 4행, `ui-alert` warning 2개(검증 부족, 과최적화) |
| 오늘 예시 | `ui-alert` danger 계열 카드: KODEX200 −2.02% → 1번에서 쉼, 항공/LCC 순위합 4, 후보 0 |
| 요약 | `ui-table` 4행 |
| 푸터 | 기준일, 투자 권유 아님, 연구 화면 링크 |

## 유지할 동작

- `<head>`의 옛 주소 넘김 스크립트를 그대로 둔다(`#tl-`로 시작하지 않는 `#이름`은 `chip.html#이름`으로).
- 구역 id는 계속 `tl-` 접두사를 쓴다: `tl-when`, `tl-theme`, `tl-leader`, `tl-rest`, `tl-buy`, `tl-order`, `tl-record`, `tl-result`, `tl-today`, `tl-recap`.
  - 바뀌는 점: 지금은 06·07이 `tl-order` 하나, 08·09가 `tl-record` 하나에 묶여 있다. 이를 `tl-buy`·`tl-order`·`tl-record`·`tl-result`로 나눈다. 이전 `#tl-…` 주소는 이번 배포 직후라 외부 링크가 거의 없으므로 따로 넘기지 않는다.
- 현재 구역 강조는 기존 IntersectionObserver 방식을 유지한다. 옆 목차와 모바일 탭 둘 다에 적용한다.
- Pretendard CDN, `chip.svg` 파비콘 유지.

## 제외

- 다크모드, 차트, 실제 `reports/theme-leader/*.json` 연동, `chip.html` 수정.

## 검증

1. 핵심 숫자 36개 검사(기존 계획 문서 Task 4의 Node 한 줄)가 `OK all 36`.
2. 로컬 서버에서 1280px·390px 전체 스크린샷: 목차 고정, 모바일 탭 전환, 표 넘침이 없는지 확인한다.
3. 넘김 확인: `/#panic` → `chip.html#panic`, `/#tl-rest` → 새 메인에 머무름.
4. 콘솔 에러 0건.
5. 커밋은 `larry-timing`에. 공개 사이트 반영(main, gh-pages 푸시)은 따로 확인을 받는다.
