function mountPricePath(engine,history,tests,site){
  'use strict';
  const panel=document.getElementById('generate');
  panel.innerHTML=`
  <style>
    #generate{font-family:inherit;scroll-margin-top:115px;color:#182940;min-width:0;overflow-wrap:anywhere;margin:12px 0 28px;line-height:1.55}
    #generate *{box-sizing:border-box}
    #generate h2{margin:0;font-size:clamp(19px,3vw,25px);letter-spacing:-.04em}
    #generate p{margin:6px 0 12px;font-size:14px;line-height:1.55;color:#526379}
    #generate .pg-row{display:flex;flex-wrap:wrap;align-items:center;gap:8px}
    #generate .pg-fields{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin:16px 0 10px}
    #generate label{display:block;min-width:0;font-size:13px;font-weight:600;color:#526379}
    #generate :is(button,select,input:not([type=range],[type=checkbox])){font:inherit;min-width:0;min-height:40px;background:white;border:1px solid #c7d3e4;color:#203c67;border-radius:9px;cursor:pointer;padding:7px 10px}
    #generate :is(select,input[type=date]){display:block;width:100%;margin-top:4px;font-size:15px}
    #generate button{font-size:14px;font-weight:600}
    #generate button:hover{background:#f0f5ff}
    #generate #pg-export{background:#164ec5;border-color:#164ec5;color:white}
    #generate button:disabled{opacity:.5;cursor:default}
    #generate .pg-keys{font-size:13px;margin:16px 0 4px;gap:8px 16px}
    #generate .pg-keys span:before{content:'';display:inline-block;width:17px;margin-right:5px;border-top:3px solid #215bd6;vertical-align:middle}
    #generate .pg-keys span:nth-child(2):before{border-top:3px dashed #b75900}
    #generate .pg-keys span:nth-child(3):before{border-color:#344255}
    #generate input{accent-color:#215bd6;vertical-align:middle}
    #generate #pg-time{margin:0;width:100%;height:36px;cursor:pointer}
    #pg-graph{min-width:0;cursor:crosshair;touch-action:pan-y}
    #pg-graph svg{width:100%;height:auto;display:block}
    #pg-graph svg text{fill:#526379;font-size:12px;stroke:none;font-weight:500}
    #pg-graph svg :is(rect,polygon){stroke:none}
    #pg-values{font-size:14px;display:block;padding:11px 12px;border-radius:9px;background:#f2f6fd;font-variant-numeric:tabular-nums;line-height:1.7}
    #autoc{display:block;scroll-margin-top:135px}
    #pg-ranked{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px;margin:10px 0}
    #pg-ranked div{background:#edf4ff;padding:9px 4px;text-align:center;border-radius:8px;color:#214475;font-size:13px;font-variant-numeric:tabular-nums}
    #pg-ranked strong{display:block;color:#164db5;font-size:18px}
    #pg-blend-box{margin:16px 0 10px;display:grid;grid-template-columns:minmax(165px,30%) 1fr;gap:6px 16px;align-items:center}
    #pg-blend-box p{margin:0;font-size:13px}
    @media(max-width:640px){#pg-blend-box{grid-template-columns:1fr}}
    #generate #pg-error{color:#a52626}
    #generate details{margin:14px 0;font-size:14px;border-top:1px solid #dae3f0;padding-top:12px}
    #generate summary{cursor:pointer;font-weight:650}
    #generate #pg-sources{max-height:215px;overflow:auto;margin:6px 0;font-variant-numeric:tabular-nums}
    #generate #pg-sources div{display:flex;gap:6px;justify-content:space-between;border-bottom:1px solid #edf1f7;padding:5px 0}
    #generate #pg-sources span{white-space:nowrap}
    #generate #pg-fit{color:#163d83;background:#eef4ff;padding:10px;border-radius:9px}
    #generate [hidden]{display:none!important}
    @media(max-width:620px){
      #generate .pg-fields{grid-template-columns:minmax(0,1fr) minmax(0,1.25fr);gap:6px}
      #generate :is(button,select,input[type=date]){font-size:13px;padding:6px}
      #generate .pg-keys{gap:5px 10px;font-size:12px}
      #pg-sources{font-size:12px}
    }
  </style>
  <span id="autoc"></span><h2 id="pg-title">종가로 그리는 예상선</h2>
  <p>기준일을 100으로 두고 그날까지의 종가로 계산한 칩노트 실험선입니다. 윌리엄스의 원래 공식은 확인되지 않았습니다.</p>
  <div class="pg-fields">
    <label>시장·종목<select id="pg-code"></select></label>
    <label>계산 기준일<input type="date" id="pg-date"></label>
    <label>생성 방식<select id="pg-method"><option value="standard">전체 · 유사도 가중</option><option value="auto">유사 연도 · 전체</option><option value="shifted">유사 연도 · 1년 이동</option><option value="decade">유사 연도 · 10년</option><option value="speed">5개 해 · 흐름 맞춤</option><option value="turn">5개 해 · 고저점 맞춤</option><option value="peaks">진폭 상위 3개</option><option value="bands">장·중·단기 각 1개</option><option value="balanced">장·중·단기 같은 진폭</option></select></label>
    <label>표시 기간<select id="pg-span"><option value="183">앞으로 6개월</option><option value="365">앞으로 1년</option><option value="full" selected>다다음 해 말까지</option></select></label>
  </div>
  <div class="pg-row">
    <button id="pg-last" type="button">마지막 종가</button>
    <button id="pg-winter" type="button">코스피 · 인터뷰 시점</button>
    <button id="pg-demo" type="button">S&amp;P 500 · Auto-C 시연</button>
    <button id="pg-import" type="button">내 종가 CSV</button>
    <input type="file" id="pg-file" accept=".csv,text/csv" hidden>
  </div>
  <p id="pg-error" role="alert" hidden></p>
  <button id="pg-retry" type="button" hidden>동일 비중으로 다시 계산</button>
  <div id="pg-body">
    <section id="pg-autos" hidden>
      <p id="pg-match"></p>
      <div id="pg-ranked" aria-label="선택한 과거 기준 연도와 RPO 상관"></div>
      <p id="pg-evidence"></p>
      <div id="pg-blend-box">
        <label>세 경로 합성 방식<select id="pg-blend">
          <option value="equal">시작값 100 · 동일 비중</option>
          <option value="mean">252일 평균 기준</option>
          <option value="geometric">기하평균</option>
          <option value="correlation">상관 비례</option>
          <option value="raw">원시 종가 합산</option>
        </select></label>
        <p id="pg-rule"></p>
      </div>
      <section id="blend" hidden aria-label="세 연도를 합친 제작사 시연과 비교"></section>
      <div class="pg-row">
        <a href="https://timingsolution.com/Temp1/oct_8.mp4#t=332" target="_blank" rel="noopener">제작사 시연 5분 32초 ↗</a>
        <a href="#yearpool" id="pg-compare">다우 원본과 비교</a>
      </div>
      <details id="pg-proof" hidden>
        <summary>별도 검증 · 60년 이동선 겹쳐 보기</summary>
        <p>제작사가 2025년 1월 1일과 1965년 1월 1일을 지정한 수동 시연입니다. 기준선 왼쪽에서 높이를 맞춘 후 오른쪽 234개 열을 비교했습니다.</p>
        <img style="width:100%;max-width:540px;display:block" alt="S&amp;P 500 수동 이동선의 화면 측정값과 21,915일 전 종가를 겹친 그래프">
        <p>높이 상관 0.980 · 5픽셀 변화 상관 0.847 · 평균 오차 2.64픽셀. 왼쪽 첫 세 열은 화면 표시가 겹쳐 오차가 큽니다. 단일 경로의 모양을 비교한 결과입니다.</p>
        <a href="https://timingsolution.com/Temp1/oct_8.mp4#t=157" target="_blank" rel="noopener">수동 입력 장면 2분 37초 ↗</a>
      </details>
    </section>
    <div class="pg-keys pg-row"><span id="pg-main">유사도 가중</span><span id="pg-base">동일 비중</span><span>실제 종가</span>
      <label><input type="checkbox" id="pg-band"> 과거 중간 50%</label>
      <label><input type="checkbox" id="pg-show"> 이후 실제값</label>
    </div>
    <div id="pg-graph" role="img" aria-label="기준일 전후 실제 종가와 두 예상 경로"></div>
    <input id="pg-time" type="range" aria-label="경로 날짜 선택" min="0" step="1">
    <output id="pg-values" for="pg-time"></output>
    <p id="pg-turn-note">파란 선에서 앞뒤 21일 기준으로 굴곡이 뚜렷한 날</p>
    <div id="pg-turns" class="pg-row" style="margin:10px 0" aria-label="표시 기간의 파란 선에서 저점과 고점 찾기"></div>
    <p id="pg-window"></p>
    <p id="pg-fit"></p>
    <details><summary>참조 자료와 계산 기준</summary>
      <p id="pg-info"></p>
      <p id="pg-pool" hidden>252거래일의 종가를 50일 지수이동평균으로 나눈 뒤 1을 뺍니다. 이 값의 상관이 가장 높은 과거 세 해를 골라 선택한 방식으로 합치고 시작값을 100으로 맞춥니다. 주황선은 각 시작값을 100으로 맞춘 전체 후보의 산술평균입니다. 아래는 참조 시작일과 종료일, 상관입니다.</p>
      <p id="pg-waves" hidden>직전 5,478일의 로그 종가에서 직선 추세를 뺀 뒤, 세 주기의 위상을 기준일에서 그대로 연장합니다. 아래는 파란 선을 구성한 주기 길이, 로그 진폭 × 100, 기준일 위상입니다. 주황 선과 주기가 모두 같으면 두 선이 겹칩니다.</p>
      <p id="pg-clock" hidden>직전 52주 종가 흐름이 닮은 과거 5개 해를 골라 각각 20%씩 반영합니다. 파란 선은 시작일을 최대 14일 옮기고 속도를 95~105%로 바꿔 주간 로그 종가의 상관이 가장 높거나 고점·저점 시기가 가장 가까운 조합을 씁니다. 주황 선은 같은 해의 원래 경로입니다. 두 선 모두 후행 7일 평균 로그 종가를 씁니다.</p>
      <p id="pg-standard">과거 같은 월일에서 시작하는 경로를 모읍니다. 각 경로의 직전 52주 흐름이 기준일과 비슷하면 비중을 높입니다. 동일 비중은 같은 경로를 똑같이 반영합니다. 두 선 모두 후행 7일 평균 로그 종가를 사용합니다.</p>
      <p>파란 선에서 앞뒤 21일 안의 고점과 저점 중 양쪽 변화 폭이 가장 큰 지점을 표시합니다. 이 날짜는 곡선의 굴곡을 확인하기 위한 것이며 실제 매매 신호로 검증되지 않았습니다.</p>
      <p id="pg-weights">아래는 참조 기간과 가중치 또는 시작일 이동과 속도입니다. 과거 중간 50%는 참조 경로들의 25~75백분위입니다. 경로 간 기간이 겹치며 실제 미래가 이 안에 들 확률을 뜻하지 않습니다.</p>
      <div id="pg-sources"></div>
      <p>과거 날짜를 선택하면 이후 실제값을 별도로 켤 수 있습니다. 기준일 이전의 실제 종가는 기준일 종가를 100으로 맞췄습니다. 휴장일은 직전 종가로 표시합니다.</p>
    </details>
    <div class="pg-row">
      <button type="button" id="pg-export">예상선 CSV 저장</button>
      <button type="button" id="pg-offline">오프라인 도구 저장</button>
    </div>
  </div>
  <p>내 CSV는 date,close 두 열의 일별 종가를 권장합니다. 날짜는 YYYY-MM-DD, 종가는 천 단위 쉼표 없이 입력하세요. 업로드한 자료는 브라우저 안에서만 계산하고 오프라인 도구에는 기본 9개 시장만 담습니다.</p>`;
  const el=k=>panel.querySelector('#pg-'+k);
  const code=el('code'),date=el('date'),span=el('span'),slider=el('time'),graph=el('graph');
  const {day,iso,asof,unpack}=engine;
  const cache=new Map();
  let rows,result,visible,guide,px,name;
  const fmt=x=>x.toFixed(2);
  for(const [k,v] of Object.entries(history))code.add(new Option(v.name,k));
  function move(){
    if(!guide)return;
    const i=+slider.value,p=result.points[i],v=visible[i];
    const x=px(i);
    guide.setAttribute('transform','translate('+x+',0)');
    const label=[p.date,el('main').textContent+' '+fmt(p.value),el('base').textContent+' '+fmt(p.equal)];
    if(el('band').checked)label.push('중간 50% '+fmt(p.low)+'~'+fmt(p.high));
    if(v!=null)label.push('실제 '+fmt(v));
    el('values').textContent=label.join(' · ');
    slider.setAttribute('aria-valuetext',el('values').textContent);
  }
  function turns(points){
    const buttons=[];
    for(const sign of [-1,1]){
      let best=0,idx;
      for(let i=21;i+21<points.length;i++){
        const block=points.slice(i-21,i+22).map(p=>sign*p.value);
        const peak=block[21];
        if(block.indexOf(Math.max(...block))!==21)continue;
        const change=peak-Math.max(Math.min(...block.slice(0,21)),Math.min(...block.slice(22)));
        if(change>best){best=change;idx=i}
      }
      if(idx!==undefined){
        const b=document.createElement('button');
        b.type='button';b.textContent=(sign===1?'국지 고점 ':'국지 저점 ')+points[idx].date;
        b.onclick=()=>{slider.value=idx;move()};
        buttons.push(b);
      }
    }
    el('turn-note').hidden=!buttons.length;
    el('turns').replaceChildren(...buttons);
  }
  function draw(){
    if(!result||!graph.clientWidth)return;
    const cut=day(result.date),max=result.points.length-1;
    const n=span.value==='full'?max:Math.min(+span.value,max),past=Math.min(60,Math.floor(n/5));
    slider.max=n;
    const w=graph.clientWidth,h=w<520?250:325,L=42,R=w-12,B=h-29;
    const p=result.points.slice(0,n+1);
    turns(p);
    const anchor=asof(rows,cut)[1],last=rows.at(-1)[0];
    function real(i){
      const d=cut+i;
      if(d>last||(i>0&&!el('show').checked))return null;
      const r=asof(rows,d);
      return r&&d-r[0]<=14?100*Math.exp(r[1]-anchor):null;
    }
    const actual=Array.from({length:n+past+1},(_,i)=>real(i-past));
    visible=actual.slice(past);
    const band=el('band').checked;
    const all=p.flatMap(x=>band?[x.low,x.high,x.value,x.equal]:[x.value,x.equal]).concat(actual.filter(v=>v!=null));
    const a=Math.min(...all),b=Math.max(...all);
    const step=Math.max(.5,Math.ceil((b-a)/5*2)/2);
    const min=Math.floor((a-.25*step)/step)*step,maxY=Math.ceil((b+.25*step)/step)*step;
    px=i=>L+(R-L)*(i+past)/(n+past);
    const y=v=>B-(B-22)*(v-min)/(maxY-min);
    const pt=(i,v)=>px(i).toFixed(2)+','+y(v).toFixed(2);
    let body='';
    for(let v=min;v<=maxY;v+=step){
      body+='<path stroke="#dde6ef" d="M'+L+' '+y(v)+'H'+R+'"/><text text-anchor="end" x="37" y="'+(y(v)+4)+'">'+v+'</text>';
    }
    if(band)body+='<polygon fill="#dfebfd" opacity=".68" points="'+p.map((v,i)=>pt(i,v.low)).concat(p.map((v,i)=>pt(i,v.high)).reverse()).join(' ')+'"/>';
    body+='<path stroke="#8b9bb0" stroke-dasharray="4 4" d="M'+L+' '+y(100)+'H'+R+'M'+px(0)+' 17V'+B+'"/><text x="'+px(0)+'" y="12" text-anchor="middle">기준일</text>';
    const count=Math.max(2,Math.floor((R-px(0))/83));
    for(let j=0;j<=count;j++){
      const i=Math.round(n*j/count);
      body+='<text x="'+px(i)+'" y="'+(B+20)+'" text-anchor="'+(j===count?'end':'middle')+'">'+p[i].date.slice(0,7)+'</text>';
    }
    for(const [key,color] of [['equal','#b75900'],['value','#215bd6']]){
      body+='<polyline fill="none" stroke="'+color+'" stroke-width="2.25" '+(key==='equal'?'stroke-dasharray="5 3"':'')+' points="'+p.map((v,i)=>pt(i,v[key])).join(' ')+'"/>';
    }
    const observed=actual.map((v,i)=>v==null?'':(actual[i-1]==null?'M':'L')+pt(i-past,v)).join('');
    body+='<path d="'+observed+'" stroke="#344255" stroke-width="2" fill="none"/><g id="pg-guide"><path d="M0 18V'+B+'" stroke="#215bd6" stroke-dasharray="2 3"/></g>';
    graph.innerHTML='<svg viewBox="0 0 '+w+' '+h+'" aria-hidden="true">'+body+'</svg>';
    guide=el('guide');
    el('window').textContent='마지막 입력 '+result.through+' · '+(result.compare==='pool'?result.eligible+'개 후보 중 3개':result.compare?result.inputs.map(a=>a.period.toFixed(1)+'일').join(' + '):result.inputs.length+'개 과거 경로')+' · 표시 종료 '+p[n].date;
    move();
  }
  const blendPanel=panel.querySelector('#blend');
  const renderBlend=site?mountBlend(blendPanel,blendData,el('blend')):null;
  const rules={
    equal:'각 경로를 100에서 시작해 같은 비중으로 평균합니다.',
    mean:'과거 각 경로를 비교 기간 252거래일의 평균 종가로 나눈 뒤 합칩니다.',
    geometric:'100에서 시작하는 세 경로의 곱에 세제곱근을 취합니다.',
    correlation:'양수인 상관에 비례해 비중을 배분합니다. 0 이하는 제외합니다.',
    raw:'세 종가를 그대로 합산하므로 가격 수준이 높은 해의 영향이 커집니다.'
  };
  function showYears(mode){
    const pattern={auto:'모든 해',decade:'10·20·30…년 전',shifted:'1·11·21…년 전'}[mode];
    el('match').textContent=pattern+'에서 고른 세 해 · '+result.from+' ~ '+result.through+'의 RPO와 비교한 상관';
    el('ranked').replaceChildren(...result.inputs.map(a=>{
      const card=document.createElement('div'),r=document.createElement('strong');
      card.textContent=a.start.slice(0,4)+'년';
      r.textContent=(100*a.r).toFixed(1)+'%';
      card.append(r,document.createTextNode(a.years+'년 전'));
      return card;
    }));
    const demo=mode==='auto'&&code.value==='SPX'&&result.date==='2024-10-07';
    el('rule').textContent=rules[result.blend]+' '+(result.blend==='geometric'?'로그 비중 ':'시작 비중 ')+result.inputs.map(a=>(100*a.weight).toFixed(1)+'%').join(' · ');
    blendPanel.hidden=!site||!demo;
    if(!blendPanel.hidden)renderBlend(result.blend);
    el('evidence').textContent=demo?'제작사가 시연한 세 연도와 상관이 표시 자릿수까지 일치합니다. 영상은 1950년, 내장 종가는 1985년부터입니다. 아래 합성선의 계산법은 칩노트의 추정입니다.':'위 수치는 과거 흐름의 유사도입니다. 이후 가격의 상승 확률을 나타내지 않습니다.';
    el('compare').hidden=!site;
    el('proof').hidden=!demo||el('compare').hidden;
    const plot=el('proof').querySelector('img');
    if(!el('proof').hidden&&!plot.hasAttribute('src'))plot.src='method/autoc-line.svg';
  }
  function calculate(){
    result=null;guide=null;el('error').hidden=el('retry').hidden=true;
    try{
      const mode=el('method').value,clock=['turn','speed'].includes(mode);
      const names={peaks:'진폭 상위',bands:'장·중·단기',balanced:'같은 진폭'};
      const wave=Object.hasOwn(names,mode);
      const pool=['auto','decade','shifted'].includes(mode);
      const full=span.querySelector('[value="full"]');
      if(pool&&span.value==='full')span.value='365';
      full.disabled=pool;
      result=pool?engine.autoc(rows,date.value,mode,365,false,el('blend').value):wave?engine.spectrum(rows,date.value,mode):clock?engine.timing(rows,date.value,mode):engine.generate(rows,date.value);
      el('autos').hidden=el('pool').hidden=!pool;
      if(pool)showYears(mode);
      el('waves').hidden=!wave;
      el('weights').hidden=el('band').parentElement.hidden=wave||pool;
      if(wave||pool)el('band').checked=false;
      el('clock').hidden=!clock;
      el('standard').hidden=clock||wave||pool;
      el('main').textContent=pool?el('blend').selectedOptions[0].textContent:wave?names[mode]:clock?(mode==='turn'?'고저점 맞춤':'흐름 맞춤'):'유사도 가중';
      el('base').textContent=pool?'후보 전체':wave?names[result.compare]:clock?'같은 5개 해 미조정':'동일 비중';
      el('title').textContent=name+' 예상선';
      el('body').hidden=false;
      el('show').checked=false;
      el('show').disabled=day(result.date)>=rows.at(-1)[0];
      slider.max=result.points.length-1;
      slider.value=Math.min(66,+slider.max);
      const back=tests[code.value];
      const finished=back?.origins.filter(a=>day(a[0]+'-12-11')+364<=day(result.date))||[];
      const hit=[1,2,3].map(i=>finished.reduce((n,a)=>n+a[i],0));
      el('fit').textContent=pool?'이후 종가를 사용하지 않도록 표시 기간은 최대 365일입니다. 윌리엄스의 연간 합성 공식은 확인되지 않았습니다.':wave?'세 주기를 합친 실험선입니다. 두 공개 그림의 굴곡을 일관되게 재현하지 못했습니다. 실제 가격 예측력은 검증하지 않았습니다.':clock?'시간축 실험선입니다. 공개된 두 그림에서 모두 개선되지는 않았습니다. 실제 가격 방향에 대한 예측력은 검증하지 않았습니다.':finished.length?'과거 28일 방향 비교 · '+finished[0][0]+'~'+finished.at(-1)[0]+'년 12월 기준, '+finished.length*13+'구간 중 유사도 가중 '+hit[0]+'회, 동일 비중 '+hit[1]+'회, 항상 상승 '+hit[2]+'회 일치했습니다. 이 집계는 생성에 쓰지 않습니다.':back?'이 기준일까지 완료된 과거 방향 검증이 없습니다.':'개인 CSV를 사용 중입니다. 이 자료에 대한 과거 방향 검증은 제공하지 않습니다.';
      el('info').textContent=result.date+' 기준으로 '+result.points.at(-1).date+'까지 계산했습니다. CSV에는 전체 기간이 들어갑니다.';
      el('sources').replaceChildren(...result.inputs.map(a=>{
        const row=document.createElement('div'),w=document.createElement('span');
        row.textContent=pool?(100*a.r).toFixed(1)+'%':wave?a.period.toFixed(1)+'일':a.start+' ~ '+a.end;
        w.textContent=pool?(100*a.r).toFixed(1)+'%':wave?'진폭 '+fmt(a.amplitude*100)+' · '+fmt(a.phase*180/Math.PI)+'°':clock?(a.offset>0?'+':'')+a.offset+'일 · '+a.speed+'%':(100*a.weight).toFixed(2)+'%';row.append(w);return row;
      }));
      draw();
    }catch(e){
      el('title').textContent=name+' 예상선';el('body').hidden=true;
      el('error').hidden=false;el('error').textContent=e.message;
      el('retry').hidden=!e.message.includes('양의 상관');
    }
  }
  function select(forceLast=false){
    const key=code.value;
    if(!cache.has(key))cache.set(key,unpack(history[key]));
    rows=cache.get(key);
    name=history[key]?.name||'내 CSV';
    date.min=iso(rows[0][0]);date.max=iso(rows.at(-1)[0]);
    if(forceLast||!date.value||date.value>date.max||date.value<date.min)date.value=date.max;
    calculate();
  }
  function save(text,type,filename){
    const link=document.createElement('a');
    link.href=URL.createObjectURL(new Blob([text],{type}));link.download=filename;
    link.click();setTimeout(()=>URL.revokeObjectURL(link.href),5000);
  }
  el('file').onchange=async e=>{
    const input=e.target,file=input.files[0];
    if(!file)return;
    try{
      if(file.size>8000000)throw Error('8MB 이하의 일별 CSV를 선택하세요.');
      const parsed=engine.csv(await file.text());
      if(!cache.has('local'))code.add(new Option('내 CSV','local'));
      cache.set('local',parsed);code.value='local';select(true);
    }catch(err){el('error').textContent='CSV를 열지 못했습니다. 기존 자료를 유지합니다. '+err.message;el('error').hidden=false}
    finally{input.value=''}
  };
  el('import').onclick=()=>el('file').click();
  el('last').onclick=()=>select(true);
  function demo(){
    el('blend').value='equal';
    code.value='SPX';date.value='2024-10-07';span.value='365';el('method').value='auto';select();
  }
  el('demo').onclick=demo;
  el('retry').onclick=()=>{el('blend').value='equal';calculate()};
  const linked=()=>['#autoc','#blend'].includes(location.hash);
  window.addEventListener('hashchange',()=>{
    if(linked())demo();
    if(location.hash==='#blend'&&site)blendPanel.scrollIntoView({block:'start'});
  });
  panel.addEventListener('replayTiming',e=>{
    el('blend').value='equal';
    el('method').value=e.detail.mode;
    code.value='DJI';span.value='full';date.value=e.detail.cut;select();
  });
  panel.addEventListener('replayDow',e=>{
    el('method').value='standard';
    code.value='DJI';span.value='full';date.value=e.detail;select();
  });
  el('winter').onclick=()=>{
    el('method').value='standard';
    code.value='KOSPI';span.value='183';date.value='2026-10-30';select();
    slider.value=day('2027-02-15')-day(result.date);move();
  };
  el('export').onclick=()=>save(engine.exportCSV(result),'text/csv;charset=utf-8',code.value+'-'+result.date+(result.mode?'-'+result.mode:'')+(result.blend&&result.blend!=='equal'?'-'+result.blend:'')+'.csv');
  el('offline').onclick=()=>{
    const html='<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>칩노트 예상선</title><body style="font-family:system-ui,sans-serif;max-width:980px;margin:24px auto;padding:0 12px"><main id="generate"></main><script>'+
      makePricePath.toString()+'\n'+mountPricePath.toString()+'\nmountPricePath(makePricePath(),'+JSON.stringify(history)+','+JSON.stringify(tests)+');<\/script></body></html>';
    save(html,'text/html;charset=utf-8','chip-note-path.html');
  };
  graph.onpointerdown=e=>{
    const x=e.clientX-graph.getBoundingClientRect().left;
    slider.value=Math.round((x-px(0))/(px(1)-px(0)));move();
  };
  code.onchange=()=>select();date.onchange=el('method').onchange=el('blend').onchange=calculate;
  span.onchange=el('band').onchange=el('show').onchange=draw;
  slider.oninput=move;
  if(linked())demo();else select(true);
  new ResizeObserver(draw).observe(graph);
}
mountPricePath(PricePath,pathHistory,pathTest,true);
