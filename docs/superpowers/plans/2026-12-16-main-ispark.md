# 새 메인 ispark-ui 재구성 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `index.html`(테마 대장 전략)을 ispark-ui 컴포넌트로 다시 짜서 B안(한 장 스크롤 + 옆 목차, 밝은 화면만)으로 만든다.

**Architecture:** `index.html` 한 파일을 통째로 다시 쓴다. 모양은 `ispark-ui.css` 링크와 페이지 전용 `<style>` 최소분으로 만든다. 동작은 인라인 스크립트 두 개가 맡는다. 하나는 `<head>`의 옛 주소 넘김, 다른 하나는 본문 끝의 현재 구역 강조다. 다른 파일은 건드리지 않는다.

**Tech Stack:** 정적 HTML/CSS, ispark-ui.css(정적 클래스), 바닐라 JS, 검증은 Node 한 줄 스크립트와 Playwright.

**스펙:** `docs/superpowers/specs/2026-12-16-main-ispark-design.md`

---

## 파일 구조

| 파일 | 변경 | 책임 |
|---|---|---|
| `index.html` | 전체 다시 쓰기 | 새 메인 화면 |
| `ispark-ui.css` | 변경 없음(링크만) | Button, Badge, PageHeader, Alert, Table, Tab, Accordion |

ispark-ui 사용 시 주의:
- `ui-alert`는 info 색 하나뿐이다. warning·danger는 페이지 CSS에서 `--alert-bg`, `--alert-border`를 덮어쓴다(`tone-warning`, `tone-danger`).
- `ui-table`은 `table-layout:fixed`라서 열 폭이 같아진다. 페이지 CSS에서 `table-layout:auto`로 바꾼다. 마지막 `th`에는 `is-last`를 붙인다.
- Accordion은 `chip.html`과 같이 `<details class="ui-accordion-item"><summary class="ui-accordion-trigger">` 형태로 쓴다.

---

### Task 1: 검사 스크립트를 먼저 실패시키기

**Files:** 없음(일회성 명령, 저장소에 남기지 않음)

- [ ] **Step 1: 검사 명령 실행 (실패 확인)**

원문 숫자 36개, 새 구역 id 10개, 핵심 ispark 클래스, 넘김 스크립트가 있는지 본다.

```bash
cd /c/projects/chip-note && node -e "
const h=require('fs').readFileSync('index.html','utf8');
const need=['09:24:05','Average - Theme Leader','+3%','50%','100억','7배','29.5%','+10%','614','250거래일','−0.5%','+25%','240일선','2호가','−4%','15:15','494310','+0.3%','40초','OCO','15:16','reports/theme-leader/','themes/','combo-live/','38건','76%','+2.17%','+0.5~1.3%','+2.52%','+0.54%','+0.36%','+2.30%','−2.02%','항공/LCC','shadowT0','라온시큐어'];
const ids=['tl-when','tl-theme','tl-leader','tl-rest','tl-buy','tl-order','tl-record','tl-result','tl-today','tl-recap'].map(i=>'id=\"'+i+'\"');
const ui=['ispark-ui.css','ui-page-header','ui-alert','ui-table','ui-badge','ui-tab','ui-accordion-trigger','ui-button',\"startsWith('#tl-')\"];
const miss=[...need,...ids,...ui].filter(s=>!h.includes(s));
console.log(miss.length?'MISSING '+miss.join(', '):'OK all '+(need.length+ids.length+ui.length));process.exit(miss.length?1:0)"
```

Expected: `MISSING id="tl-buy", id="tl-result", ispark-ui.css, ui-page-header, ...` (현재 파일에는 새 id와 ispark 클래스가 없음)

### Task 2: `index.html` 다시 쓰기

**Files:**
- Modify: `index.html` (전체 교체)

- [ ] **Step 1: 아래 내용으로 `index.html` 전체를 교체한다**

```html
<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>칩노트 · 테마 대장 전략</title>
<script>
// 옛 메인 주소(#panic, #will 등)는 연구 화면(chip.html)으로 넘긴다. 이 페이지의 구역은 모두 #tl- 로 시작한다.
if(location.hash&&!location.hash.startsWith('#tl-'))location.replace('chip.html'+location.hash)
</script>
<link rel="icon" href="chip.svg">
<link rel="stylesheet" href="ispark-ui.css">
<link rel="stylesheet" crossorigin media="print" onload="this.media='all'" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.css">
<style>
:root{--tl-bg:#f4f7f9;--tl-line:#ecf0f3;--tl-head:#1e2124;--tl-sub:#64748b}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:var(--tl-bg);color:#4d5462;font:15px/1.7 "Pretendard Variable",Pretendard,system-ui,"Apple SD Gothic Neo","Noto Sans CJK KR",sans-serif;word-break:keep-all;font-variant-numeric:tabular-nums}
.page{max-width:1080px;margin:0 auto;padding:20px 20px 64px}
.topbar{display:flex;justify-content:space-between;align-items:center;gap:12px;background:#fff;border:1px solid #dce4e9;border-radius:12px;padding:8px 14px;margin-bottom:24px}
.brand{display:inline-flex;align-items:center;gap:8px;font-weight:800;font-size:17px;color:var(--color-primary-dark);text-decoration:none}
a.ui-button{text-decoration:none}
.ui-page-header .ui-page-header-description{font-size:14px}
.ui-page-header-actions{gap:6px}
.lead{margin:16px 0 12px}
.lead b{color:#1e3a8a}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin:0 0 28px}
.kpis div{background:#fff;border:1px solid var(--tl-line);border-radius:12px;padding:12px 16px;box-shadow:0 1px 2px #1018280d}
.kpis span{display:block;font-size:12px;color:var(--tl-sub)}
.kpis b{font-size:22px;color:var(--tl-head)}
.kpis b.up,.up{color:var(--color-success-hover)}
.kpis b.down,.down{color:var(--color-danger)}
.layout{display:grid;grid-template-columns:170px minmax(0,1fr);gap:24px;align-items:start}
.toc{position:sticky;top:16px;display:flex;flex-direction:column}
.toc a{padding:7px 12px;border-left:2px solid #dce4e9;color:#6f7a93;text-decoration:none;font-size:14px}
.toc a:hover{color:var(--tl-head)}
.toc a.is-active{border-left:3px solid var(--color-primary);padding-left:11px;color:var(--color-primary);font-weight:700;background:#fff}
.mtab{display:none}
.mtab a{text-decoration:none}
main{min-width:0}
.card{background:#fff;border:1px solid var(--tl-line);border-radius:12px;padding:20px 22px;margin-bottom:16px;box-shadow:0 1px 2px #1018280d;scroll-margin-top:16px}
.card-head{display:flex;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:12px}
.card-head h2{margin:0;font-size:19px;color:var(--tl-head);letter-spacing:-.02em}
h3{font-size:15px;color:var(--tl-head);margin:20px 0 8px}
p{margin:8px 0}
ul,ol{padding-left:20px;margin:6px 0}
li{margin:3px 0}
b{color:var(--tl-head)}
.note{font-size:13px;color:var(--tl-sub)}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}
.table-wrap{overflow-x:auto;margin:10px 0;border:1px solid var(--tl-line);border-radius:10px}
.ui-table{table-layout:auto}
.ui-table:has(th:nth-child(3)){min-width:480px}
.ui-table tbody tr:last-child td{border-bottom:0}
.ui-table td:first-child{font-weight:600;color:var(--tl-head)}
.ui-alert{margin:10px 0}
.ui-alert.tone-warning{--alert-bg:#fff8eb;--alert-border:#fde3b0;color:#7c2d12}
.ui-alert.tone-danger{--alert-bg:#fdecec;--alert-border:#f8c9c9;color:#7f1d1d}
.ui-alert b{color:inherit}
.formula{background:#f3f7ff;border:1px solid #d5e1fa;border-radius:10px;padding:12px 16px;margin:10px 0;color:var(--tl-head)}
.gates{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-top:4px}
.gates div{border:1px solid #f8c9c9;background:#fffafa;border-radius:10px;padding:12px}
.gates b{display:block;margin:8px 0 2px;font-size:14.5px}
.gates span.why{font-size:13px;color:var(--tl-sub)}
.mini{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:10px 0}
.box{border:1px solid var(--tl-line);border-radius:10px;padding:12px 14px;background:#fbfcfd;margin:10px 0}
.mini .box{margin:0}
.box>b:first-child{display:block;margin-bottom:4px}
.ui-accordion{margin-top:14px}
.ui-accordion-trigger{font-weight:600;color:var(--tl-head);list-style:none}
.ui-accordion-trigger::-webkit-details-marker{display:none}
.ui-accordion-trigger::after{content:"";width:8px;height:8px;border-right:2px solid #94a3b8;border-bottom:2px solid #94a3b8;transform:rotate(45deg);transition:transform .15s;flex-shrink:0}
details[open]>.ui-accordion-trigger::after{transform:rotate(-135deg)}
.acc-body{padding:2px 16px 14px}
code{font-size:12.5px;background:#f4f7f9;border:1px solid var(--tl-line);border-radius:4px;padding:1px 5px;word-break:break-all}
footer{margin-top:32px;font-size:13px;color:var(--tl-sub);border-top:1px solid #dce4e9;padding-top:14px}
footer a{color:var(--color-primary)}
@media (max-width:860px){
.layout{grid-template-columns:minmax(0,1fr);gap:0}
.toc{display:none}
.mtab{display:block;position:sticky;top:0;z-index:5;background:var(--tl-bg);margin:0 -20px 14px;padding:0 8px}
.card{scroll-margin-top:60px}
}
@media (max-width:600px){
.page{padding:12px 14px 48px}
.mtab{margin:0 -14px 12px}
.kpis{grid-template-columns:repeat(2,1fr)}
.gates{grid-template-columns:repeat(2,minmax(0,1fr))}
.mini{grid-template-columns:1fr}
.card{padding:16px}
}
</style>
</head><body><div class="page">

<div class="topbar">
<a class="brand" href="./"><img src="chip.svg" width="28" height="28" alt="">칩노트</a>
<a class="ui-button variant-outline size-md shape-rounded" href="chip.html">칩노트 연구 화면 →</a>
</div>

<div class="ui-page-header">
<div class="ui-page-header-main">
<div class="ui-page-header-title-row"><h1 class="ui-page-header-title">Average - Theme Leader</h1></div>
<div class="ui-page-header-details"><p class="ui-page-header-description">가장 뜨거운 테마의 대장 하나만 산다 · 콤보 자동매매 대장 전용 모드</p></div>
</div>
<div class="ui-page-header-actions">
<span class="ui-badge variant-primary shape-pill size-md"><span class="ui-badge-dot"></span><span class="ui-badge-text">운영 중 · 기록 쌓는 단계</span></span>
<span class="ui-badge variant-default shape-pill size-md">2026.12.16 기준</span>
</div>
</div>

<div class="ui-alert lead"><b>09:24에 가장 뜨거운 테마 1개 → 그 안에서 대장 1종목 → 쉬는 조건을 하나라도 걸리면 매수 안 함 → 통과하면 익절·손절을 걸고 15:15에 청산</b></div>

<div class="kpis">
<div><span>실행</span><b>09:24:05</b></div>
<div><span>익절</span><b class="up">+4~8%</b></div>
<div><span>손절</span><b class="down">−4%</b></div>
<div><span>청산</span><b>15:15</b></div>
</div>

<div class="layout">
<nav class="toc" aria-label="목차">
<a href="#tl-when">01 언제</a><a href="#tl-theme">02 테마</a><a href="#tl-leader">03 대장</a><a href="#tl-rest">05 쉬는 조건</a><a href="#tl-buy">06 매수</a><a href="#tl-order">07 주문</a><a href="#tl-record">08 기록</a><a href="#tl-result">09 성적</a><a href="#tl-today">오늘 예시</a><a href="#tl-recap">요약</a>
</nav>

<main>
<div class="ui-tab size-md mtab"><nav class="ui-tab-inner" aria-label="목차">
<a class="ui-tab-item" href="#tl-when"><span class="ui-tab-item-label">언제</span></a><a class="ui-tab-item" href="#tl-theme"><span class="ui-tab-item-label">테마</span></a><a class="ui-tab-item" href="#tl-leader"><span class="ui-tab-item-label">대장</span></a><a class="ui-tab-item" href="#tl-rest"><span class="ui-tab-item-label">쉬는 조건</span></a><a class="ui-tab-item" href="#tl-buy"><span class="ui-tab-item-label">매수</span></a><a class="ui-tab-item" href="#tl-order"><span class="ui-tab-item-label">주문</span></a><a class="ui-tab-item" href="#tl-record"><span class="ui-tab-item-label">기록</span></a><a class="ui-tab-item" href="#tl-result"><span class="ui-tab-item-label">성적</span></a><a class="ui-tab-item" href="#tl-today"><span class="ui-tab-item-label">오늘</span></a><a class="ui-tab-item" href="#tl-recap"><span class="ui-tab-item-label">요약</span></a>
</nav></div>

<section class="card" id="tl-when">
<div class="card-head"><span class="ui-badge variant-primary size-md">01</span><h2>언제 도나</h2></div>
<ul>
<li>거래일마다 09:24:05에 예약 작업 <b>"Average - Theme Leader"</b>가 실행합니다. 09:23 분봉이 닫힌 직후입니다.</li>
<li>대장 전용 모드인 <b>콤보 자동매매</b>가 이 결과를 읽고 실제 주문을 냅니다.</li>
</ul>
</section>

<section class="card" id="tl-theme">
<div class="card-head"><span class="ui-badge variant-primary size-md">02</span><h2>테마 고르기</h2><span class="ui-badge variant-default size-md">T1 순위합 · 12/14부터</span></div>
<h3>① 자격 테마 거르기</h3>
<p>네이버 테마 전체 중 아래 두 조건을 <b>모두</b> 통과한 테마만 남깁니다.</p>
<div class="chips"><span class="ui-badge variant-primary size-lg">+3% 이상 오른 종목 3개 이상</span><span class="ui-badge variant-primary size-lg">오른 종목 50% 이상</span></div>
<p class="note">한 종목만 튀어서 테마가 떠 보이는 걸 막기 위해서입니다. 10/07 라온시큐어 1종목이 테마 10개를 띄운 사례가 있었습니다.</p>
<h3>② 세 가지 순위 매기기</h3>
<div class="table-wrap"><table class="ui-table">
<thead><tr><th>항목</th><th class="is-last">뜻</th></tr></thead>
<tbody>
<tr><td>열기</td><td>그 테마에서 +3% 넘게 오른 종목들의 누적 거래대금 합</td></tr>
<tr><td>평균 등락률</td><td>테마 전체 종목의 평균 등락률</td></tr>
<tr><td>상승 비율</td><td>오른 종목 수 ÷ 전체 종목 수</td></tr>
</tbody></table></div>
<h3>③ 1위 정하기</h3>
<p>세 순위의 합이 가장 작은 테마를 1위로 고릅니다. 동점이면 <b>열기가 큰 쪽</b>입니다.</p>
<h3>④ 2위로 내려가지 않음</h3>
<div class="ui-alert tone-warning">1위 테마에 대장이 없어도 2위로 내려가지 않습니다. <b>"대장 없음"으로 쉽니다.</b> 10/07에 2위로 내려갔다가 곁가지 종목을 잡아 손실 난 사례가 있어서 이렇게 정했습니다.</div>
<p class="note">참고로 예전 방식(T0, 열기 1위 테마)도 <code>shadowT0</code>로 같이 기록만 하고, 주문에는 쓰지 않습니다.</p>
</section>

<section class="card" id="tl-leader">
<div class="card-head"><span class="ui-badge variant-primary size-md">03</span><h2>대장 후보 조건</h2><span class="ui-badge variant-default size-md">1위 테마 안에서 · 모두 통과</span></div>
<div class="table-wrap"><table class="ui-table">
<thead><tr><th>조건</th><th>기준</th><th class="is-last">이유</th></tr></thead>
<tbody>
<tr><td>누적 거래대금</td><td><span class="ui-badge variant-primary size-md">100억 이상</span></td><td>돈이 실제로 들어온 종목만</td></tr>
<tr><td>10분 거래대금 가속</td><td><span class="ui-badge variant-primary size-md">7배 이상</span> 09:14~09:23 거래대금이 과거 5거래일 같은 10분 평균의 7배 이상</td><td>오늘 갑자기 돈이 몰리는지 확인</td></tr>
<tr><td>상승 중</td><td>오늘 등락률 0% 초과</td><td>—</td></tr>
<tr><td>상한가 아님</td><td>+29.5% 미만</td><td>이미 살 수 없음</td></tr>
<tr><td>끼</td><td><span class="ui-badge variant-primary size-md">3일 이상</span> 최근 1년 안에 +10% 넘게 오른 날이 3일 이상</td><td>튀는 성향이 있는 종목만</td></tr>
</tbody></table></div>
<ul>
<li>10분 거래대금은 KIS 분봉으로 계산합니다. KIS가 실패하면 네이버 값으로 대체합니다.</li>
<li>떨어진 종목도 탈락 사유(거래대금 배수, 급등 이력, 데이터 부족)와 함께 기록합니다.</li>
</ul>
<div class="ui-alert"><b>S7 예외 (테마 번호 614)</b> 이 테마가 1위일 때만 100억 조건과 7배 조건을 면제합니다. 나머지 조건은 그대로입니다.</div>
<h3>04 대장 순위</h3>
<div class="formula"><b>대장 점수</b> = 오늘 등락률 순위 + 급등 탄력 순위 <span class="note">(작을수록 위)</span></div>
<ul>
<li><b>급등 탄력</b>은 최근 250거래일 중 가장 많이 오른 10일의 평균 상승률입니다. "한 번 오를 때 얼마나 크게 오르나"를 봅니다.</li>
<li>동점이면 거래대금이 큰 쪽이고, <b>1등 한 종목만</b> 대장입니다.</li>
</ul>
</section>

<section class="card" id="tl-rest">
<div class="card-head"><span class="ui-badge variant-primary size-md">05</span><h2>쉬는 조건</h2><span class="ui-badge variant-danger size-md">하나라도 걸리면 매수 안 함</span></div>
<p class="note">순서대로 확인합니다.</p>
<div class="gates">
<div><span class="ui-badge variant-danger size-md">1</span><b>KODEX200 −0.5% 이하</b><span class="why">시장이 약한 날 (12/15·12/16이 이 경우)</span></div>
<div><span class="ui-badge variant-danger size-md">2</span><b>대장 없음</b><span class="why">1위 테마에 조건을 통과한 종목이 없음</span></div>
<div><span class="ui-badge variant-danger size-md">3</span><b>대장이 +25% 이상</b><span class="why">과거 재현에서 4건 모두 손실</span></div>
<div><span class="ui-badge variant-danger size-md">4</span><b>대장이 240일선 아래</b><span class="why">전날 종가 기준 · 장기 하락 추세 종목</span></div>
</div>
</section>

<section class="card" id="tl-buy">
<div class="card-head"><span class="ui-badge variant-primary size-md">06</span><h2>매수 계획</h2><span class="ui-badge variant-success size-md">모두 통과했을 때</span></div>
<div class="table-wrap"><table class="ui-table">
<thead><tr><th>항목</th><th class="is-last">내용</th></tr></thead>
<tbody>
<tr><td>진입</td><td>09:24 현재가</td></tr>
<tr><td>익절</td><td><b>라운드피겨 방식.</b> 진입가 위 첫 큰 숫자(예: 5,000원 / 10만 원)에서 <b>2호가 아래</b>에 겁니다. 그 가격이 <span class="up">+4~+8%</span> 사이일 때만 쓰고, 아니면 <span class="up">+4%</span>입니다.</td></tr>
<tr><td>손절</td><td><span class="down">−4%</span></td></tr>
<tr><td>청산</td><td>둘 다 안 닿으면 15:15</td></tr>
</tbody></table></div>
<p class="note">대장에 최근 공시(실적, 자사주, 수주 등)가 있으면 참고용으로 기록에 붙입니다. 매매 판단에는 쓰지 않습니다.</p>
</section>

<section class="card" id="tl-order">
<div class="card-head"><span class="ui-badge variant-primary size-md">07</span><h2>실제 주문</h2><span class="ui-badge variant-default size-md">콤보 · 대장 전용 모드</span></div>
<div class="mini">
<div class="box"><b>평소</b>494310을 전액 들고 있습니다. 09:15 아침 매도는 하지 않습니다.</div>
<div class="box"><b>쉬는 날</b>주문이 하나도 없습니다.</div>
</div>
<div class="box"><b>매수 날 09:24</b>
<ol type="a">
<li>494310을 팝니다.</li>
<li>대장을 전액으로 지정가(현재가 <b>+0.3%</b>) 매수하고, <b>40초</b> 기다립니다.</li>
<li>체결되면 익절·손절을 <b>OCO</b>로 겁니다.</li>
</ol>
<p><b>15:15</b> 대장을 정리하고 494310을 다시 삽니다.</p>
</div>
<div class="ui-accordion size-md">
<details class="ui-accordion-item"><summary class="ui-accordion-trigger">안 사지는 경우</summary><div class="acc-body"><ul>
<li>미체결이거나 현금이 없으면 → 즉시 494310으로 되돌립니다.</li>
<li>일부만 체결되면 → 남은 현금으로 494310을 삽니다.</li>
</ul></div></details>
<details class="ui-accordion-item"><summary class="ui-accordion-trigger">비상 · 15:16 백업</summary><div class="acc-body"><p>15:16 백업 작업이 494310 되사기를 다시 확인합니다.</p></div></details>
</div>
</section>

<section class="card" id="tl-record">
<div class="card-head"><span class="ui-badge variant-primary size-md">08</span><h2>기록</h2></div>
<p>매일 세 가지 파일을 남깁니다.</p>
<div class="ui-accordion size-md">
<details class="ui-accordion-item"><summary class="ui-accordion-trigger">기록 파일 3개</summary><div class="acc-body">
<div class="table-wrap"><table class="ui-table">
<thead><tr><th>파일</th><th class="is-last">내용</th></tr></thead>
<tbody>
<tr><td><code>reports/theme-leader/날짜.json</code></td><td>테마 순위, 후보, 탈락 사유, 판정, 계획, T0 비교</td></tr>
<tr><td><code>reports/theme-leader/themes/날짜.json.gz</code></td><td>그날 테마 구성 전체 (나중에 재현용)</td></tr>
<tr><td><code>reports/combo-live/날짜.json</code></td><td>실제 주문, 그리고 쉬었던 날 "샀다면" 결과 (shadow)</td></tr>
</tbody></table></div>
</div></details>
</div>
</section>

<section class="card" id="tl-result">
<div class="card-head"><span class="ui-badge variant-primary size-md">09</span><h2>성적과 한계</h2><span class="ui-badge variant-warning size-md">표본 작음</span></div>
<div class="table-wrap"><table class="ui-table">
<thead><tr><th>구간</th><th class="is-last">결과</th></tr></thead>
<tbody>
<tr><td>재현 (1/21~10/8, 같은 데이터로 규칙을 고름)</td><td>38건, 승률 76%, 1건 평균 <span class="up">+2.17%</span></td></tr>
<tr><td>정직한 기대치 (앞뒤 구간을 나눠 검증)</td><td>1건 <b>+0.5~1.3%</b></td></tr>
<tr><td>10/12~12/14 실제 스캐너 기록</td><td>T1 7건 +2.52%, T0 11건 +0.54% → 표본이 작음</td></tr>
<tr><td>1년 재현 앞부분 (2025-12~2026-01)</td><td>T1 10건 +0.36%, T0 12건 +2.30% → <span class="down">T1이 더 나쁨</span></td></tr>
</tbody></table></div>
<div class="ui-alert tone-warning">라운드피겨 익절과 T1 테마 선정은 아직 충분히 검증되지 않았습니다. 지금은 실제로 돌리면서 기록을 쌓는 단계입니다.</div>
<div class="ui-alert tone-warning">7배, 3일, 25% 같은 숫자는 과거 데이터에 맞춰 정한 값이라 과최적화 위험이 있습니다.</div>
</section>

<section class="card" id="tl-today">
<div class="card-head"><span class="ui-badge variant-danger size-md">오늘 예시</span><h2>12/16: 지수 조건에서 바로 쉼</h2></div>
<div class="ui-alert tone-danger"><ul>
<li>KODEX200이 <b>−2.02%</b> → 1번 조건(지수)에서 바로 쉼</li>
<li>테마는 <b>항공/LCC</b>(순위합 4)였고, 대장 후보는 <b>0개</b>였습니다.</li>
</ul></div>
</section>

<section class="card" id="tl-recap">
<div class="card-head"><span class="ui-badge variant-primary size-md">요약</span><h2>핵심만 기억</h2></div>
<div class="table-wrap"><table class="ui-table">
<thead><tr><th>단계</th><th class="is-last">한 줄</th></tr></thead>
<tbody>
<tr><td>테마</td><td>돈·평균 등락·상승 비율 순위합 1등 (1개만)</td></tr>
<tr><td>대장</td><td>100억 + 10분 7배 + 끼 3일 → 등락률·탄력 순위합 1등</td></tr>
<tr><td>쉼</td><td>지수 −0.5%, 대장 없음, +25%, 240일선 아래</td></tr>
<tr><td>매매</td><td>09:24 진입, 익절 +4~8%, 손절 −4%, 15:15 청산</td></tr>
</tbody></table></div>
</section>

<footer>2026년 12월 16일 기준 규칙 설명입니다. 실시간으로 갱신되지 않으며 투자 권유가 아닙니다.<br>반도체 주기·래리 윌리엄스 연구는 <a href="chip.html">칩노트 연구 화면</a>에 있습니다.</footer>
</main>
</div>
</div>
<script>
// 현재 읽는 구역을 옆 목차와 모바일 탭에 표시
const links=[...document.querySelectorAll('.toc a,.mtab a')];
const tabInner=document.querySelector('.mtab .ui-tab-inner');
const mark=id=>links.forEach(a=>{
  const on=a.hash==='#'+id;
  a.classList.toggle('is-active',on);
  if(on&&a.classList.contains('ui-tab-item')&&tabInner.offsetParent)tabInner.scrollTo({left:a.offsetLeft-(tabInner.clientWidth-a.clientWidth)/2,behavior:'smooth'});
});
const io=new IntersectionObserver(es=>es.forEach(e=>{if(e.isIntersecting)mark(e.target.id)}),{rootMargin:'-35% 0px -60% 0px'});
document.querySelectorAll('main section[id]').forEach(s=>io.observe(s));
</script>
</body></html>
```

- [ ] **Step 2: Task 1 검사를 다시 실행 (통과 확인)**

Run: Task 1 Step 1과 같은 명령
Expected: `OK all 55` (숫자 36 + id 10 + 클래스·스크립트 9)

### Task 3: 화면과 넘김 확인

**Files:** 없음

- [ ] **Step 1: 로컬 서버 실행** (백그라운드)

Run: `cd /c/projects/chip-note && python -m http.server 8765 --bind 127.0.0.1`

- [ ] **Step 2: 데스크톱 1280×900에서 `http://127.0.0.1:8765/`를 전체 페이지 스크린샷으로 찍는다**

Expected: 상단 바, PageHeader와 배지 2개, 요약 Alert, KPI 4칸, 왼쪽 목차 + 오른쪽 카드 10개. 05는 가로 카드 4개.

- [ ] **Step 3: 스크롤 중 목차 강조 확인**

Playwright evaluate: `document.getElementById('tl-result').scrollIntoView(); await new Promise(r=>setTimeout(r,600)); return document.querySelector('.toc a.is-active')?.hash`
Expected: `#tl-result`

- [ ] **Step 4: 모바일 390×844 스크린샷과 가로 넘침 확인**

Playwright evaluate: `document.documentElement.scrollWidth <= innerWidth`
Expected: `true`. 위쪽 가로 탭이 보이고 KPI는 2열, 쉬는 조건은 2×2.

- [ ] **Step 5: 넘김과 콘솔 확인**

`/#panic` → URL이 `chip.html#panic`, `/#tl-rest` → `/`에 머무름, 콘솔 에러 0건.

- [ ] **Step 6: 서버 종료**

### Task 4: 커밋

- [ ] **Step 1: 커밋**

```bash
cd /c/projects/chip-note && git add index.html docs/superpowers/plans/2026-12-16-main-ispark.md && git commit -m "새 메인을 ispark-ui로 재구성 (한 장 스크롤 + 옆 목차)"
```

공개 사이트 반영(main, gh-pages 푸시)은 하지 않고 사용자에게 따로 묻는다.
