(function(){
  const panel=document.getElementById('progo');
  const el=id=>document.getElementById('pg-'+id);
  const modes=[...panel.querySelectorAll('[data-gap]')];
  const cases=[...panel.querySelectorAll('[data-case]')];
  const pct=v=>(v>0?'+':'')+v.toFixed(2)+'%';
  let loading=false,mode='reverse',row;
  function plot(node,a,b,labels,unit,hits=[]){
    const w=node.clientWidth;
    if(!w)return;
    const scale=Math.max(.01,...a.concat(b).map(Math.abs))*1.08;
    const x=i=>58+(w-88)*i/(a.length-1), y=v=>90-76*v/scale;
    let svg='';
    for(const v of [-scale,0,scale]){
      svg+='<path d="M58 '+y(v)+'H'+(w-30)+'" stroke="'+(v?'#d8e2ef':'#7e91ad')+'"/>'+
        '<text x="52" y="'+(y(v)+4)+'" text-anchor="end">'+(v?v.toFixed(unit==='px'?1:2):0)+unit+'</text>';
    }
    for(const [i,label] of labels){
      svg+='<text x="'+x(i)+'" y="189" text-anchor="middle">'+label+'</text>';
    }
    for(const i of hits)svg+='<path d="M'+x(i)+' 8V170" stroke="#627490" stroke-dasharray="3 3"/>';
    for(const [line,c,d] of [[a,'#2257c4','none'],[b,'#c65117','5 3']]){
      svg+='<polyline points="'+line.map((v,i)=>x(i)+','+y(v)).join(' ')+
        '" fill="none" stroke="'+c+'" stroke-width="2.2" stroke-dasharray="'+d+'"/>';
    }
    node.innerHTML='<svg viewBox="0 0 '+w+' 200" aria-hidden="true">'+svg+'</svg>';
  }
  function draw(){
    if(!row)return;
    const {chart}=proGoData;
    plot(el('source'),chart.observed,chart[mode],[[0,'15봉'],[42,'57봉'],[84,'99봉']],'px');
    plot(el('lines'),row.pro,row.gap.map(v=>-v),[0,5,10].map(i=>[i,row.dates[i].slice(5)]),'%',row.cross);
  }
  function show(){
    const code=el('stock').value;
    row=proGoData.rows.find(r=>r.code===code&&r.origin===el('origin').value);
    for(const b of cases)b.setAttribute('aria-pressed',String(code==='000660'&&row.origin===b.dataset.case));
    el('hits').textContent='상향 교차 '+(row.cross.map(i=>row.dates[i]).join(' · ')||'없음')+
      '｜10일째 종가는 급락일 대비 '+pct(row.price[10]-100);
    const later=row.follow===null?'자료 부족':row.follow?'순매수':'순매수 아님';
    el('flow').textContent=row.dates[10]+'까지 10일간 기관 '+
      (row.net>0?'순매수 ':row.net<0?'순매도 ':'순매매 ')+Math.abs(row.net).toLocaleString('ko-KR')+'주 · 이후 10일 '+later;
    el('outcome').textContent=row.start+' 시가부터 '+row.end+' 종가까지 '+pct(row.trade[0])+
      ' · 코스피 '+pct(row.trade[4])+' · 최대 낙폭 '+pct(row.trade[2]);
    draw();
  }
  function choose(date){
    const events=proGoData.rows.filter(r=>r.code===el('stock').value).reverse();
    el('origin').replaceChildren(...events.map(r=>new Option(r.origin,r.origin)));
    if(date)el('origin').value=date;
    show();
  }
  function select(key){
    mode=key;
    for(const b of modes)b.setAttribute('aria-pressed',String(b.dataset.gap===key));
    el('fit').textContent=key==='reverse'?
      '교차 4회 중 3회가 같은 봉, 1회가 한 봉 차이입니다. 이 방식의 상향 교차는 종가가 14거래일 전 종가를 넘어서는 순간과 같습니다.':
      '그림에서 관측한 교차는 4회, 이 계산으로는 6회입니다. 빨간 선의 평균 절대오차가 2.56px에서 8.91px로 커집니다.';
    draw();
  }
  function init(){
    const {names}=proGoData;
    const codes=Object.keys(names).sort((a,b)=>names[a].localeCompare(names[b],'ko'));
    el('stock').replaceChildren(...codes.map(c=>new Option(names[c],c)));
    el('stock').onchange=()=>choose();
    el('origin').onchange=show;
    for(const b of cases)b.onclick=()=>{el('stock').value='000660';choose(b.dataset.case);};
    for(const b of modes)b.onclick=()=>select(b.dataset.gap);
    el('status').hidden=true;
    el('content').hidden=false;
    select(mode);
    cases[0].click();
    new ResizeObserver(draw).observe(el('source'));
  }
  panel.addEventListener('toggle',()=>{
    if(!panel.open||loading)return;
    loading=true;
    const script=document.createElement('script');
    script.src='progo-data.js';
    script.onload=init;
    script.onerror=()=>{loading=false;el('status').textContent='자료를 불러오지 못했습니다. 닫고 다시 열어 주세요.';};
    document.head.appendChild(script);
  });
  function openLink(){
    if(location.hash==='#progo'){
      panel.open=true;
      requestAnimationFrame(()=>panel.scrollIntoView({block:'start'}));
    }
  }
  window.addEventListener('hashchange',openLink);
  openLink();
})();
