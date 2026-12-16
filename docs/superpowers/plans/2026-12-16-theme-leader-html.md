# 테마 대장 전략 설명 HTML Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 사용자가 정리한 "Average - Theme Leader" 전략 설명(1️⃣~9️⃣, 오늘 예시, 핵심 요약)을 칩노트 리포트 톤의 단독 HTML 한 장(`theme-leader.html`)으로 만든다.

**Architecture:** 파일 하나에 HTML, 인라인 CSS, 짧은 인라인 JS(접기와 표 강조 정도)를 모두 담는다. 외부 CSS(`reports.css`)에 의존하지 않아 파일만 따로 보내도 같은 모양으로 열린다. 글꼴은 Pretendard CDN을 쓰되 실패하면 시스템 글꼴로 대체한다. 색감은 `SOXX_20261211.html`(배경 `#f4f5f2`, 글자 `#15293b`)을 따른다.

**Tech Stack:** 순수 HTML/CSS, 바닐라 JS 소량, 검증은 Node 스크립트(내용 누락 검사)와 Playwright 스크린샷.

**원문:** 사용자 대화에 붙여 넣은 설명. 숫자와 문구는 바꾸지 않는다. 성적표의 "같은 데이터로 규칙을 고름"·"표본이 작음"·"T1이 더 나쁨" 같은 한계 표현도 그대로 둔다.

**범위 제외:** `index.html` 내비 연결, 실제 `reports/theme-leader/*.json` 연동, 차트. 필요하면 다음 버전에서 추가한다.

---

## 파일 구조

| 파일 | 책임 |
|---|---|
| `theme-leader.html` (신규, 루트) | 전략 설명 한 장. 다른 단독 리포트(`SOXX_20261211.html`)와 같은 위치 |
| `docs/superpowers/plans/2026-12-16-theme-leader-html.md` | 이 계획 |

검증 스크립트는 저장소에 남기지 않는다(일회성).

## 화면 구성

```
[헤더]  라벨 "콤보 자동매매 / 대장 전용 모드" · 제목 · 한 줄 요약 흐름
        KPI 4칸: 실행 09:24:05 · 익절 +4~8% · 손절 −4% · 청산 15:15
[흐름 띠] 테마 → 대장 → 쉼 검사 → 매수·청산  (4단계 칩, 클릭 시 해당 절로 이동)
01 언제 도나
02 테마 고르기 (T1 순위합)  ① 자격 ② 세 순위 표 ③ 1위 규칙 ④ 2위로 안 내려감 + shadowT0 메모
03 대장 후보 조건 표 (조건·기준·이유) + KIS/네이버 대체, S7 예외(614), 탈락 기록
04 대장 순위 (점수 공식 박스)
05 쉬는 조건 — 순서 1→4를 세로 단계로, "하나라도 걸리면 매수 안 함" 강조
06 매수 계획 표 + 라운드피겨 예시 설명, 공시는 참고용
07 실제 주문 — 평소 / 매수 날 a·b·c / 안 사지는 경우 / 쉬는 날 / 비상 15:16
08 기록 — 파일 경로 3개 (code 표기)
09 성적과 한계 — 표 4행 + 경고 박스(과최적화)
[오늘 12/16 예시] KODEX200 −2.02% → 1번에서 쉼, 항공/LCC 순위합 4, 후보 0
[핵심만 기억] 4행 요약 표
[푸터] 작성 기준일 2026-12-16, "설명 문서이며 투자 권유가 아님"
```

디자인 규칙: 최대 폭 860px, 표는 가로 스크롤 래퍼, 모바일 600px 이하에서 KPI 2열. 이모지 번호(1️⃣ 등)는 "01" 라벨로 바꾼다(기존 리포트 톤). 손실·쉼은 붉은 계열, 익절은 초록 계열로 숫자만 색칠한다. 다크모드는 `prefers-color-scheme`로 배경·글자만 반전한다.

---

### Task 1: HTML 골격과 스타일

**Files:**
- Create: `theme-leader.html`

- [ ] **Step 1:** `<!doctype html><html lang="ko">`, `meta charset/viewport`, `<title>칩노트 · 테마 대장 전략</title>`, `<link rel="icon" href="chip.svg">`, Pretendard CDN 링크(비동기 로드)를 넣는다.
- [ ] **Step 2:** 인라인 `<style>`에 변수와 공통 클래스를 정의한다.

```css
:root{--bg:#f4f5f2;--fg:#15293b;--muted:#5b6b78;--line:#dde3e6;--card:#fff;--up:#c0392b;--down:#1f6feb;--ok:#1a7f4b;--warn:#b54708;--accent:#15293b}
@media (prefers-color-scheme:dark){:root{--bg:#10171d;--fg:#e6edf3;--muted:#9aa7b2;--line:#26323c;--card:#161f27}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.7 "Pretendard Variable",system-ui,"Apple SD Gothic Neo",sans-serif;word-break:keep-all;font-variant-numeric:tabular-nums}
main{max-width:860px;margin:0 auto;padding:32px 20px 64px}
.label{font-size:12px;letter-spacing:.08em;color:var(--muted)}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}
.kpis div{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 12px}
.kpis span{display:block;font-size:12px;color:var(--muted)}
.kpis b{font-size:20px}
.flow{display:flex;gap:6px;flex-wrap:wrap}
.flow a{padding:6px 12px;border-radius:999px;border:1px solid var(--line);background:var(--card);color:inherit;text-decoration:none}
section{margin-top:40px}
.wrap{overflow-x:auto}
table{width:100%;border-collapse:collapse;background:var(--card)}
th,td{border-bottom:1px solid var(--line);padding:8px 10px;text-align:left;vertical-align:top}
th{font-size:13px;color:var(--muted);font-weight:600}
.steps{counter-reset:s;list-style:none;padding:0}
.steps li{counter-increment:s;position:relative;padding:10px 12px 10px 44px;border-left:2px solid var(--line)}
.steps li::before{content:counter(s);position:absolute;left:-13px;top:10px;width:24px;height:24px;border-radius:50%;background:var(--fg);color:var(--bg);text-align:center;font-size:13px;line-height:24px}
.box{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px}
.warn{border-left:4px solid var(--warn);background:var(--card);padding:10px 14px}
.note{font-size:13px;color:var(--muted)}
.neg{color:var(--up)} .pos{color:var(--ok)}
code{font-size:13px;background:var(--line);padding:1px 5px;border-radius:4px}
@media (max-width:600px){.kpis{grid-template-columns:repeat(2,1fr)}}
```

(한국 시장 관례에 맞춰 상승은 붉은색이 아니라 "결과"로 색칠한다: 이익 `.pos` 초록, 손실·쉼 `.neg` 붉은색. 사용자 원문이 손익 중심이라 이 방식을 쓴다.)

- [ ] **Step 3:** `<header>`(라벨·제목·한 줄 요약·KPI 4칸)와 `.flow` 칩 4개(`#theme`, `#leader`, `#rest`, `#order` 앵커)를 넣는다.
- [ ] **Step 4:** 브라우저에서 열어 헤더가 깨지지 않는지 확인한다.

Run: `start theme-leader.html` (PowerShell) 또는 Playwright로 `file:///C:/projects/chip-note/theme-leader.html` 스크린샷
Expected: 헤더, KPI 4칸, 흐름 칩 4개 표시

### Task 2: 본문 01~09 채우기

**Files:**
- Modify: `theme-leader.html` (`<main>` 안 `<header>` 다음)

- [ ] **Step 1:** 01~04 절을 위 "화면 구성"대로 작성한다. 표는 원문 표의 행·열을 그대로 옮긴다(02 세 순위 3행, 03 조건 5행). S7 예외는 `.box`로 따로 뺀다. 04의 점수식은 `<div class="box"><b>대장 점수</b> = 오늘 등락률 순위 + 급등 탄력 순위 (작을수록 위)</div>`.
- [ ] **Step 2:** 05 쉬는 조건을 `<ol class="steps">` 4개 항목(조건 굵게 + 쉬는 이유)으로 쓰고, 위에 `.warn`으로 "순서대로 확인, 하나라도 걸리면 매수 안 함"을 둔다.
- [ ] **Step 3:** 06 매수 계획 표(진입·익절·손절·청산 4행)와 공시 참고 메모, 07 실제 주문(소제목 "평소 / 매수 날 09:24 / 안 사지는 경우 / 쉬는 날 / 비상"), 08 기록(경로 3개 `<code>`)을 작성한다.
- [ ] **Step 4:** 09 성적표 4행과 `.warn` 두 줄(라운드피겨·T1 검증 부족, 7배·3일·25% 과최적화 위험)을 작성한다. 수치는 원문 그대로: 38건·76%·+2.17%, +0.5~1.3%, T1 7건 +2.52% / T0 11건 +0.54%, T1 10건 +0.36% / T0 12건 +2.30%.
- [ ] **Step 5:** 오늘(12/16) 예시 `.box`, 핵심만 기억 표 4행, 푸터를 작성한다.

### Task 3: 작은 상호작용

**Files:**
- Modify: `theme-leader.html` (`</body>` 직전 `<script>`)

- [ ] **Step 1:** 흐름 칩 클릭 시 부드러운 스크롤(`html{scroll-behavior:smooth}` CSS로 충분하면 JS 생략), 스크롤 위치에 따라 현재 단계 칩에 `aria-current="step"` 표시.

```js
const chips=[...document.querySelectorAll('.flow a')];
const io=new IntersectionObserver(es=>es.forEach(e=>{if(e.isIntersecting){chips.forEach(c=>c.toggleAttribute('aria-current',c.hash==='#'+e.target.id))}}),{rootMargin:'-40% 0px -55% 0px'});
chips.forEach(c=>{const t=document.querySelector(c.hash);if(t)io.observe(t)});
```

CSS: `.flow a[aria-current]{background:var(--fg);color:var(--bg)}`

### Task 4: 검증

- [ ] **Step 1: 원문 누락 검사** — 핵심 숫자·용어가 모두 들어갔는지 Node로 확인한다.

```bash
node -e "const h=require('fs').readFileSync('theme-leader.html','utf8');const need=['09:24:05','Average - Theme Leader','+3%','50%','100억','7배','29.5%','+10%','614','250거래일','−0.5%','+25%','240일선','2호가','−4%','15:15','494310','+0.3%','40초','OCO','15:16','reports/theme-leader/','themes/','combo-live/','38건','76%','+2.17%','+0.5~1.3%','+2.52%','+0.54%','+0.36%','+2.30%','−2.02%','항공/LCC','shadowT0','라온시큐어'];const miss=need.filter(s=>!h.includes(s));console.log(miss.length?'MISSING '+miss.join(', '):'OK all '+need.length)"
```
Expected: `OK all 36`

- [ ] **Step 2: 화면 확인** — Playwright로 데스크톱(1280) · 모바일(390) 스크린샷을 찍어 표가 넘치지 않는지, 다크모드 대비가 읽히는지 본다. 콘솔 에러 0건.
- [ ] **Step 3: 커밋**

```bash
git add theme-leader.html docs/superpowers/plans/2026-12-16-theme-leader-html.md
git commit -m "테마 대장 전략 설명을 단독 HTML로 정리"
```
