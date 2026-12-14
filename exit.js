(() => {
  const panel=document.getElementById('exits'), el=id=>document.getElementById('ex-'+id);
  const stock=el('stock'),rule=el('rule'),company=el('company'),event=el('event');
  const plot=el('chart'),day=el('day');
  const names={both:'동반 약세',flow:'수급 약세',price:'가격 이탈',either:'한쪽 약세',extend:'조건부 연장',
    d63:'63일 고정',d70:'70일 고정',d126:'126일 고정'};
  const weak='전일까지 10일간 기관 순매매 합계가 0 이하';
  const low='종가가 직전 20일 최저 종가를 밑돌';
  const hints={both:weak+'이고 '+low+' 때',flow:weak+'일 때',price:low+' 때',either:weak+'이거나 '+low+' 때',
    extend:'63일째부터 '+weak+'이거나 종가가 당일 포함 20일 이동평균 이하일 때'};
  const median=list=>{
    const a=list.slice().sort((a,b)=>a-b);
    return (a[Math.floor(a.length/2)]+a[Math.floor((a.length-1)/2)])/2;
  };
  const fmt=(v,unit='%')=>(v<0?'−':v>0?'+':'')+Math.abs(v).toFixed(2)+unit;
  let data,loading=false,group=[],cases=[];
  const date=(r,n)=>data.calendar[r.first+n-1+(r.skip?.[n-1]||0)];
  function selectGroup(){
    const k=stock.value;
    const include=r=>k==='extra'?!r.core:k==='others'?r.core&&!['000660','005930'].includes(r.code):r.code===k;
    group=data.rows.filter(include);
    const codes=[...new Set(group.map(r=>r.code))].sort((a,b)=>data.names[a].localeCompare(data.names[b],'ko'));
    company.replaceChildren(...codes.map(c=>new Option(data.names[c],c)));
    company.hidden=codes.length===1;
    company.parentElement.style.display=company.hidden?'flex':'';
    el('table').dataset.skip=data.short.filter(include).length;
    selectCases();
  }
  function selectCases(){
    cases=group.filter(r=>r.code===company.value).sort((a,b)=>b.start.localeCompare(a.start));
    event.replaceChildren(...cases.map(r=>new Option(r.origin+' 급락',r.origin)));
    if(company.value==='000660')event.value='2020-09-04';
    compare();
  }
  function compare(){
    const key=rule.value;
    el('note').textContent=hints[key]+' 다음 거래일 시가에 매도합니다. 신호가 없으면 126일째 종가에 팔아요.';
    const keys=[key,'d63','d70','d126'];
    const rows=keys.map(k=>{
      const a=group.map(r=>r.out[k]);
      return '<tr><th scope="row">'+names[k]+'</th><td>'+a.filter(o=>o.ret>0).length+'/'+a.length+
        '</td><td>'+fmt(median(a.map(o=>o.ret)))+'</td><td>'+median(a.map(o=>o.n))+'일</td><td>'+
        fmt(Math.min(...a.map(o=>o.mdd)))+'</td></tr>';
    });
    el('table').innerHTML='<table><caption>'+stock.selectedOptions[0].text+' · 126일 관측 '+group.length+
      '건 · 기간 부족 '+el('table').dataset.skip+'건 제외</caption><thead><tr><th>매도</th><th>상승</th><th>수익률<br>중앙값</th><th>청산일<br>중앙값</th><th>최악의<br>낙폭</th></tr></thead><tbody>'+rows.join('')+'</tbody></table>';
    const diff=group.map(r=>r.out[key].ret-r.out.d63.ret);
    el('result').textContent='선택한 조건이 63일 보유보다 유리했던 경우는 '+diff.filter(d=>d>0).length+'/'+group.length+
      '건이고, 사건별 수익률 차이의 중앙값은 '+fmt(median(diff),'%p')+'입니다.';
    const sold=group.filter(r=>r.out[key].open);
    const further=sold.map(r=>100*((100+r.out.d126.ret)/(100+r.out[key].ret)-1));
    if(key==='extend'){
      const extended=group.filter(r=>r.out.extend.n>64);
      const better=extended.filter(r=>r.out.extend.ret>r.out.d64.ret);
      el('after').textContent='64일째 시가에 팔지 않고 연장한 '+extended.length+'건 중 '+better.length+'건에서 연장이 유리했어요.';
    }else{
      el('after').textContent=sold.length?'조건에 따라 매도한 '+sold.length+'건 중 '+further.filter(v=>v>0).length+
        '건은 126일째 종가가 매도가보다 높았어요. 매도 후 등락률 중앙값은 '+fmt(median(further))+'입니다.':'126일 만기 전에 매도 신호가 없었어요.';
    }
    el('line').textContent=key==='extend'?'20일 평균':'직전 20일 최저';
    el('line').hidden=key==='flow';
    selectEvent();
  }
  function selectEvent(){
    const r=cases[event.selectedIndex];
    if(!r)return;
    const o=r.out[rule.value];
    day.value=o.n;
    const signal=o.open?date(r,o.n-1)+' 종가에 판단 → ':'';
    el('detail').textContent=r.start+' 진입 → '+signal+date(r,o.n)+(o.open?' 시가 매도':' 만기 종가 매도')+
      ' · '+fmt(o.ret)+'. 같은 진입에서 63일 '+fmt(r.out.d63.ret)+', 70일 '+fmt(r.out.d70.ret)+
      ', 126일 '+fmt(r.out.d126.ret)+'입니다. 선택한 방식의 최대 낙폭은 '+fmt(o.mdd)+'였어요.';
    draw();
  }
  function draw(){
    const r=cases[event.selectedIndex];
    if(!r||!panel.open||!plot.clientWidth)return;
    const key=rule.value,o=r.out[key],d=Number(day.value),w=plot.clientWidth;
    const close=r.close.slice(20);
    const trend=close.map((c,i)=>key==='extend'?r.close.slice(i+1,i+21).reduce((s,v)=>s+v,0)/20:Math.min(...r.close.slice(i,i+20)));
    const lower=Math.min(0,...close,o.ret,...(key==='flow'?[]:trend));
    const upper=Math.max(0,...close,o.ret,...(key==='flow'?[]:trend));
    const x=n=>41+(w-56)*(n-1)/125, y=v=>22+153*(upper-v)/Math.max(.01,upper-lower);
    const label=(a,b,t,anchor='end',color='#536782')=>'<text x="'+a+'" y="'+b+'" text-anchor="'+anchor+'" font-size="11" fill="'+color+'">'+t+'</text>';
    const line=(a,b,c,e,color)=>'<path d="M'+a+' '+b+'L'+c+' '+e+'" stroke="'+color+'"/>';
    const path=(points,color,width)=>'<polyline points="'+points.map(([n,v])=>x(n)+','+y(v)).join(' ')+'" fill="none" stroke="'+color+'" stroke-width="'+width+'"/>';
    const dot=(n,v,color,size)=>'<circle cx="'+x(n)+'" cy="'+y(v)+'" r="'+size+'" fill="'+color+'" stroke="white" stroke-width="1.2"/>';
    let svg='';
    for(const v of [upper,(upper+lower)/2,lower]){
      svg+=line(41,y(v),w-15,y(v),'#e2e9f3')+label(36,y(v)+4,Math.round(v)+'%');
    }
    svg+=line(41,y(0),w-15,y(0),'#a3b2c9');
    for(const n of [1,21,42,63,84,105,126]){
      svg+=line(x(n),17,x(n),232,n===63?'#a3b2c9':'#edf1f7')+label(x(n),249,n,'middle');
    }
    if(key!=='flow')svg+=path(trend.map((v,i)=>[i+1,v]),'#be6d23',1.4);
    const dots=close.map((v,i)=>[i+1,v]);
    const kept=dots.slice(0,o.n-Number(o.open));
    if(o.open)kept.push([o.n,o.ret]);
    svg+=path([kept.at(-1),...dots.slice(kept.length-Number(o.open))],'#8c98ab',1.8)+path(kept,'#355ec1',2.2);
    const nWidth=(w-56)/125;
    for(let i=1;i<=125;i++){
      const val=r.net[i];
      svg+='<rect x="'+(x(i)-nWidth/2)+'" y="212" width="'+(nWidth+.15)+'" height="15" fill="'+(val==null?'#ccd3df':val>0?'#138474':'#e3a16a')+'"/>';
    }
    svg+=label(41,204,'전일 기준 기관 10일 합계','start')+
      label(41,271,'초록  순매수   ·   주황  0 이하   ·   회색  미확인','start');
    svg+=line(x(d),16,x(d),234,'#152f55')+dot(d,close[d-1],'#355ec1',3.6)+dot(o.n,o.ret,'#162e53',5);
    svg+=label(x(o.n),11,o.n+'일 매도',o.n<21?'start':o.n>105?'end':'middle','#152f55');
    plot.innerHTML='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '+w+' 280">'+svg+'</svg>';
    const f=r.net[d];
    const net=d===126?'만기':f==null?'수급 미확인':'기관 '+(f>0?'+':'')+f.toLocaleString('ko-KR')+'주';
    el('label').textContent=date(r,d)+' · '+d+'일째 종가 '+fmt(close[d-1])+' · '+net+
      (o.open&&d===o.n-1?' · 매도 판단일':'');
  }
  function load(){
    if(loading||!panel.open)return;
    if(data){draw();return}
    loading=true;
    el('note').textContent='보유 기간별 가격과 수급을 불러오고 있습니다.';
    const script=document.createElement('script');
    script.src='exit-data.js';
    script.onload=()=>{data=exitData;loading=false;selectGroup()};
    script.onerror=()=>{loading=false;el('note').textContent='자료를 불러오지 못했습니다. 닫았다가 다시 열어 주세요.'};
    document.head.append(script);
  }
  function reveal(){
    if(location.hash!=='#exits')return;
    panel.open=true;
    requestAnimationFrame(()=>panel.scrollIntoView({behavior:'instant'}));
  }
  stock.onchange=()=>{if(data)selectGroup()};
  rule.onchange=()=>{if(data)compare()};
  company.onchange=selectCases;
  event.onchange=selectEvent;
  panel.ontoggle=load;
  day.oninput=draw;
  plot.onclick=e=>{day.value=1+Math.round(125*(e.clientX-plot.getBoundingClientRect().left-41)/(plot.clientWidth-56));draw()};
  new ResizeObserver(draw).observe(plot);
  reveal();
  load();
  window.addEventListener('hashchange',reveal);
})();
