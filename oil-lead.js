(()=>{
  const el=k=>document.getElementById('ol-'+k);
  const panel=document.getElementById('oil-lead'),plot=el('chart');
  const market=el('market'),side=el('side'),period=el('period'),event=el('event'),delay=el('delay');
  const percent=v=>(v>0?'+':'')+v.toFixed(1).replace('-','−')+'%';
  const ratio=(a,b)=>(100*a/b).toFixed(1)+'%';
  const week=7*86400000;
  let data,loading=false,view;
  function date(i){
    return new Date(Date.parse(data.dates[0])+i*week).toISOString().slice(0,10);
  }
  function calendarOffset(t,months){
    const d=new Date(date(t)),m=d.getUTCMonth()+months,y=d.getUTCFullYear();
    const end=Math.min(Date.UTC(y,m,d.getUTCDate()),Date.UTC(y,m+1,0));
    return (end-d)/week;
  }
  const box=(label,value,extra='')=>'<div>'+label+'<b>'+value+'</b>'+(extra?'<small>'+extra+'</small>':'')+'</div>';
  function refresh(){
    const asset=data.markets[market.value],w=asset.windows[period.value==='0'?0:1];
    const calendar=period.value==='cal',result=(calendar?w.calendar:w)[side.value];
    const title=side.selectedOptions[0].text,all=result.all,late=result.late;
    view={asset,w,result,calendar,title};
    el('count').innerHTML=box('유가 후보 뒤',ratio(all.hits,all.calls),all.hits+'/'+all.calls)+
      box('평소 발생률',ratio(all.base,all.n),all.base+'/'+all.n)+
      box('포착한 '+title,all.caught+'/'+all.total,'중복 제외');
    el('comparison').textContent='WTI '+title+' 후보 뒤에 '+asset.name+' '+title+'이 있었던 비율과 모든 주에서 같은 기간을 본 비율입니다. 2011년 이후에는 각각 '+
      ratio(late.hits,late.calls)+'와 '+ratio(late.base,late.n)+'였습니다.';
    event.replaceChildren(...result.events.map(([t,found],i)=>new Option(date(t)+' 주 · '+(found===null?'미확정':found.length?'포착':'미포착'),i)).reverse());
    event.selectedIndex=0;
    const d=w.direction,main=d.phases[0];
    el('model-intro').textContent=(calendar?'방향 검증은 13~26주 근사 구간을 씁니다. ':'')+
      '유가 후보와 별개로 2011년부터 '+(w.hi-w.lo+1)+'주마다 WTI의 직전 4주 변화를 보고 '+(w.lo-1)+'주 뒤 종가부터 '+w.hi+'주 뒤까지의 방향을 예측했습니다. 매년 직전 연말까지 결과가 나온 자료만 학습했습니다.';
    el('model').innerHTML=box('유가만',main.oil+'/'+main.n)+box('유가·금리·금',main.combo+'/'+main.n)+box('매번 상승',main.up+'/'+main.n);
    el('model-check').textContent='시작 주를 바꾼 '+d.phases.length+'개 일정 중 세 변수를 더한 방식이 매번 상승보다 많이 맞힌 일정은 '+d.phases.filter(a=>a.combo>a.up).length+'개입니다. 방향 적중과 변곡점 포착을 따로 평가했습니다.';
    draw();
  }
  function draw(){
    if(!view||!plot.clientWidth)return;
    const {asset,w,result,calendar,title}=view,[t,found]=result.events[event.value];
    const lo=t+(calendar?Math.ceil(calendarOffset(t,3)):w.lo);
    const hi=t+(calendar?Math.floor(calendarOffset(t,6)):w.hi);
    const decision=t+(delay.checked?4:3),end=hi+8;
    el('dates').textContent='WTI '+title+' 후보 '+date(t)+' 주 · 판단 가능 '+date(decision)+' 주 · 이후 '+(lo-decision)+'~'+(hi-decision)+'주를 확인합니다.';
    const width=plot.clientWidth,first=t-6,last=end;
    const x=i=>13+(width-26)*(i-first)/(last-first);
    const text=(u,v,s,c='#506785',anchor='start')=>'<text x="'+u+'" y="'+v+'" fill="'+c+'" font-size="12" text-anchor="'+anchor+'">'+s+'</text>';
    const half=(x(1)-x(0))/2;
    const start=x(lo)-half,stop=x(hi)+half;
    let svg='<rect x="'+start+'" y="24" width="'+(stop-start)+'" height="201" rx="3" fill="#e7f0ff"/>';
    if(last>=data.dates.length){
      const future=x(data.dates.length-1);
      svg+='<path d="M'+future+' 24V225" stroke="#8695aa" stroke-dasharray="3 3"/>';
    }
    svg+=text((start+stop)/2,15,'검증 구간','#244f9d','middle');
    svg+='<path d="M'+x(decision)+' 24V225" stroke="#596984" stroke-dasharray="4 3"/>';
    function series(values,y0,label,color,markers){
      const points=values.slice(first,last+1),mn=Math.min(...points),mx=Math.max(...points);
      const y=v=>y0+85-60*(v-mn)/(mx-mn||1);
      let part=text(10,y0+13,label,color);
      part+='<polyline points="'+points.map((v,j)=>x(first+j)+','+y(v)).join(' ')+'" stroke="'+color+'" stroke-width="2.2" fill="none"/>';
      for(const j of markers)part+='<circle cx="'+x(j)+'" cy="'+y(values[j])+'" r="4.6" stroke="white" stroke-width="1.5" fill="'+color+'"/>';
      return part;
    }
    svg+=series(data.us.oil.v,27,'WTI · 후보 주 '+data.us.oil.v[t].toFixed(2)+'달러','#117768',[t]);
    svg+='<path d="M10 121H'+(width-10)+'" stroke="#d5dfec"/>';
    svg+=series(asset.close,128,asset.name+' · 주간 종가','#255bc4',found||[]);
    svg+=text(x(decision),244,'판단','#425771','middle')+text(width-8,244,'채점 '+date(end).slice(2),'#425771','end');
    plot.innerHTML='<svg viewBox="0 0 '+width+' 256">'+svg+'</svg>';
    const status=found===null?'미확정 · '+date(end)+' 주까지 관측해야 채점합니다.':
      found.length?title+' 포착 · '+found.map(j=>date(j)+' 주').join(', '):'이 구간에 '+asset.name+' '+title+'이 없었습니다.';
    el('status').textContent=date(lo)+' ~ '+date(hi)+' 주 · '+status;
    const risk=result.risk[Number(delay.checked)];
    el('before').textContent='2024년 말까지 비교 기간이 끝난 '+risk.before.n+'건은 평균 '+percent(risk.before.mean)+', 중앙값 '+percent(risk.before.median)+'입니다. 같은 기준으로 전체 주의 평균은 '+percent(risk.beforeBase.mean)+', 중앙값은 '+percent(risk.beforeBase.median)+'입니다.';
    el('risk').textContent='채점이 끝난 '+result.all.calls+'건에서 판단 주부터 구간 끝까지 '+risk.positive+'건 상승했습니다. 수익률 평균 '+percent(risk.mean)+', 중앙값 '+percent(risk.median)+'입니다.';
    el('risk-base').textContent='같은 기간을 모든 주에서 측정한 평균은 '+percent(risk.base.mean)+', 중앙값은 '+percent(risk.base.median)+'입니다. 겹치는 후보를 제외하면 '+risk.separate.n+'건이 남고 평균은 '+percent(risk.separate.mean)+', 중앙값은 '+percent(risk.separate.median)+'입니다.';
    el('drawdown').textContent='판단 종가보다 가장 많이 하락한 사례는 '+percent(risk.worst)+', 고점 대비 최대 낙폭은 '+percent(risk.drawdown)+'입니다. 판단 종가 아래로 내려간 '+risk.under+'건 중 '+risk.recovered+'건이 구간 안에 판단 종가를 회복했습니다. 회복한 사례의 최저 종가부터 회복까지 중앙값은 '+risk.weeks+'주입니다.';
  }
  function load(){
    if(data||loading)return;
    loading=true;
    const script=document.createElement('script');
    script.src='oil-lead-data.js';
    script.onload=()=>{
      data=oilLeadData;
      market.replaceChildren(...data.markets.map((a,i)=>new Option(a.name,i)));
      el('body').hidden=false;
      el('loading').hidden=true;
      market.onchange=period.onchange=side.onchange=refresh;
      event.onchange=delay.onchange=draw;
      refresh();
      new ResizeObserver(draw).observe(plot);
    };
    script.onerror=()=>{
      loading=false;
      el('loading').innerHTML='자료를 불러오지 못했습니다. <button type="button">다시 시도</button>';
      el('loading').querySelector('button').onclick=load;
    };
    document.head.append(script);
  }
  const observer=new IntersectionObserver(entries=>{
    if(entries.some(e=>e.isIntersecting)){observer.disconnect();load()}
  },{rootMargin:'600px'});
  observer.observe(panel);
  if(['#oil','#oil-lead'].includes(location.hash))load();
})();
