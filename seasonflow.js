(function(){
  const panel=document.getElementById('seasonflow');
  const el=id=>document.getElementById('sf-'+id);
  const examples={miss:['000660','2020-09-04'],loss:['000660','2024-09-06'],
    hit:['000660','2025-04-11'],fail:['096770','2019-11-29']};
  const buttons=[...panel.querySelectorAll('[data-sf]')];
  const pct=v=>(v>0?'+':'')+v.toFixed(2)+'%';
  let row,loading=false;
  function draw(){
    const w=el('plot').clientWidth;
    if(!row||!w)return;
    const values=row.actual.concat(row.line||[]);
    const max=Math.max(...values),min=Math.min(...values);
    const step=Math.max(1,Math.ceil((max-min)/4));
    const hi=Math.ceil(max/step)*step,lo=Math.floor(min/step)*step;
    const x=i=>47+(w-62)*i/63,y=v=>14+172*(hi-v)/(hi-lo||1);
    let svg='';
    for(let v=lo;v<=hi;v+=step){
      svg+='<path d="M47 '+y(v)+'H'+(w-15)+'" stroke="'+(v?'#d8e2ef':'#7e91ad')+'"/><text x="40" y="'+(y(v)+4)+'" text-anchor="end">'+v+'%</text>';
    }
    for(const j of [0,21,42,63]){
      svg+='<text x="'+x(j)+'" y="205" text-anchor="middle">'+row.dates[j].slice(5)+'</text>';
    }
    const plot=(a,color,dash)=>'<polyline points="'+a.map((v,j)=>x(j)+','+y(v)).join(' ')+
      '" fill="none" stroke="'+color+'" stroke-width="2.3" stroke-dasharray="'+dash+'"/>';
    svg+=plot(row.actual,'#2257c4','none');
    if(row.line)svg+=plot(row.line,'#c65117','5 4');
    if(row.signal!==null)svg+='<path d="M'+x(row.signal-11)+' 8V188" stroke="#596779" stroke-dasharray="4 3"/>';
    const i=+el('pos').value;
    for(const [a,c] of [[row.actual,'#2257c4'],[row.line,'#c65117']]){
      if(a)svg+='<circle cx="'+x(i)+'" cy="'+y(a[i])+'" r="4" fill="'+c+'" stroke="white"/>';
    }
    el('plot').innerHTML='<svg viewBox="0 0 '+w+' 218" aria-hidden="true">'+svg+'</svg>';
    el('value').textContent=row.dates[i]+' · 실제 '+pct(row.actual[i])+(row.line?' · 예상 '+pct(row.line[i]):'');
  }
  function show(){
    const code=el('stock').value;
    row=seasonFlowData.rows.find(r=>r.code===code&&r.origin===el('origin').value);
    for(const b of buttons){
      const [c,d]=examples[b.dataset.sf];
      b.setAttribute('aria-pressed',String(c===code&&d===row.origin));
    }
    el('flow').textContent=(row.core?'기존 8종목':'추가 종목')+' · '+row.through+'까지 10거래일 기관 순매수 '+
      row.net.toLocaleString('ko-KR')+'주 · Pinch/Paunch 추정 전환 '+(row.turn||'없음');
    const i=row.signal===null?0:row.signal-11;
    el('pos').value=i;
    el('prior').hidden=!row.line;
    el('condition').textContent=row.cut+' 기준 · '+(row.line?'과거 '+row.anchors.length+'개 경로':
      '자료 부족 ('+row.anchors.length+'개 경로)')+(row.signal===null?' · 돌파 없음':' · '+row.dates[i]+' 돌파')+
      (row.up===null?'':' · 남은 구간 계절선 '+(row.up?'상승':'보합·하락'));
    const t=row.trade;
    el('outcome').textContent=t?(row.up===false?'계절선 조건으로 제외한 사례입니다. ':row.up===null?'계절선 판단을 보류한 사례입니다. ':'')+
      row.dates[i+1]+' 시가부터 '+row.dates[63]+' 종가까지 '+pct(t.ret)+' · 코스피 '+pct(t.market)+' · 최대 낙폭 '+pct(t.mdd):
      '관찰 기간에 가격 돌파가 없어 진입하지 않았습니다.';
    el('anchors').textContent='참조 시작일 · '+(row.anchors.join(' · ')||'없음');
    draw();
  }
  function choose(date){
    const history=seasonFlowData.rows.filter(r=>r.code===el('stock').value).reverse();
    el('origin').replaceChildren(...history.map(r=>new Option(r.origin,r.origin)));
    if(date)el('origin').value=date;
    show();
  }
  function preset(key){
    const [code,origin]=examples[key];
    el('stock').value=code;
    choose(origin);
  }
  function init(){
    const {rows,names}=seasonFlowData;
    const codes=[...new Set(rows.map(r=>r.code))].sort((a,b)=>names[a].localeCompare(names[b],'ko'));
    el('stock').replaceChildren(...codes.map(c=>new Option(names[c],c)));
    el('status').hidden=true;
    el('content').hidden=false;
    el('stock').onchange=()=>choose();
    el('origin').onchange=show;
    el('pos').oninput=draw;
    for(const b of buttons)b.onclick=()=>preset(b.dataset.sf);
    new ResizeObserver(draw).observe(el('plot'));
    preset('miss');
  }
  panel.addEventListener('toggle',()=>{
    if(!panel.open||loading)return;
    loading=true;
    el('status').textContent='사례를 불러오는 중입니다.';
    const script=document.createElement('script');
    script.src='seasonflow-data.js';
    script.onload=init;
    script.onerror=()=>{loading=false;el('status').textContent='자료를 불러오지 못했습니다. 닫았다 다시 열어 주세요.'};
    document.head.appendChild(script);
  });
  function openLink(){
    if(location.hash==='#seasonflow'){
      panel.open=true;
      requestAnimationFrame(()=>panel.scrollIntoView({block:'start'}));
    }
  }
  window.addEventListener('hashchange',openLink);
  openLink();
})();
