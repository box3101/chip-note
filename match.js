const showMatch=(()=>{
  const el=k=>document.getElementById('ma-'+k);
  const asset=el('asset'),year=el('year'),week=el('week'),list=el('list'),plot=el('plot');
  const percent=v=>(v>0?'+':'')+v.toFixed(2).replace('-','−')+'%';
  const states=(s,rev)=>[s.rate[3]>s.rate[1],s.oil[3]>s.oil[1],
    rev?s.ip[4]>s.ip[3]:s.ip[2]>s.ip[1],s.term];
  let data,loading=false,row,actual;
  function table(n){
    const key=list.value,rev=key==='revised',s=data.states[row.year],now=states(s,rev);
    const motion=(a,up,down)=>a[3]===a[1]?'보합':a[3]>a[1]?up:down;
    const prev=rev?s.ip[3]:s.ip[1],latest=rev?s.ip[4]:s.ip[2];
    el('input').textContent='미국 10년물 '+motion(s.rate,'상승','하락')+' · WTI '+motion(s.oil,'상승','하락')+
      ' · 산업생산 '+s.ip[0]+' 전년 대비 '+percent(100*(latest/prev-1))+' · 임기 '+s.term+'년 차';
    el('date').innerHTML=row.dates[n].slice(5).replace('-','/')+'까지<br>등락률';
    const years=row.picks[key];
    const cell=b=>b?'<td class="aligned" aria-label="일치">✓</td>':'<td aria-label="불일치">–</td>';
    el('years').tBodies[0].innerHTML=years.map(y=>{
      const prior=states(data.states[y],rev),item=row.pool[y];
      return '<tr><td>'+y+'</td><td>'+item.r.toFixed(2).replace('-','−')+'</td>'+
        prior.map((v,i)=>cell(v===now[i])).join('')+'<td>'+percent(item.p[n])+'</td></tr>';
    }).join('');
    const value=years.reduce((s,y)=>s+row.pool[y].p[n],0)/5;
    const far=years.reduce((a,b)=>Math.abs(row.pool[a].p[n]-value)>=Math.abs(row.pool[b].p[n]-value)?a:b);
    const rest=(5*value-row.pool[far].p[n])/4;
    const sensitivity=n?' 평균과 차이가 가장 큰 '+far+'년을 빼면 '+percent(rest)+'입니다.':'';
    const detail=rev?'개정치 비교에는 2026년 11월판을 사용합니다. 사후 비교용이며 차트와 적중 수에는 반영하지 않았습니다.':
      '✓는 방향 또는 임기 일치입니다. 가격 상관은 직전 52주의 직선 추세를 제거해 계산합니다.';
    el('note').textContent='표의 평균은 '+percent(value)+'입니다.'+sensitivity+' '+detail+' 등락률은 대상 연도와 같은 월일을 기준으로 합니다.';
  }
  function draw(){
    if(!row||!plot.clientWidth)return;
    const n=Number(week.value),w=plot.clientWidth,dates=row.dates;
    const paths=[[row.paths.full,'#255bc4'],[row.paths.price,'#b74c1a'],[actual,'#147864']].filter(([a])=>a.length);
    const all=paths.flatMap(([a])=>a);
    const lo=Math.floor(Math.min(...all)),hi=Math.ceil(Math.max(...all));
    const x=j=>46+(w-60)*j/(dates.length-1),y=v=>15+172*(hi-v)/(hi-lo);
    let svg='';
    for(const v of [hi,0,lo]){
      if(v!==0&&Math.abs(y(v)-y(0))<14)continue;
      svg+='<path d="M46 '+y(v)+'H'+(w-14)+'" stroke="'+(v?'#e4ebf3':'#9fb4cc')+'"/>'+
        '<text text-anchor="end" x="41" y="'+(y(v)+4)+'" font-size="11" fill="#516685">'+v+'%</text>';
    }
    for(let m=1;m<=12;m+=w<520?3:1){
      const j=dates.findIndex(d=>Number(d.slice(5,7))===m);
      svg+='<text x="'+x(j)+'" y="211" font-size="11" fill="#536a84" text-anchor="middle">'+m+'월</text>';
    }
    svg+='<path d="M'+x(n)+' 10V191" stroke="#203a59"/>';
    for(const [a,color] of paths){
      svg+='<polyline points="'+a.map((v,j)=>x(j)+','+y(v)).join(' ')+'" fill="none" stroke="'+color+
        '" stroke-width="2.2"'+(a===actual?' stroke-dasharray="5 3"':'')+'/>';
      if(n<a.length)svg+='<circle cx="'+x(n)+'" cy="'+y(a[n])+'" r="4" fill="'+color+'" stroke="white"/>';
    }
    plot.innerHTML='<svg viewBox="0 0 '+w+' 225">'+svg+'</svg>';
    el('point').textContent=dates[n]+' 주 · 가격과 조건 '+percent(row.paths.full[n])+' · 가격만 '+
      percent(row.paths.price[n])+' · 실제 '+(n<actual.length?percent(actual[n]):'미관측');
    table(n);
  }
  function refresh(){
    const market=data.markets.find(m=>m.code===asset.value);
    row=market.rows.find(r=>r.year===Number(year.value));
    actual=row.actual.map(v=>100*(v/row.actual[0]-1));
    el('real').hidden=!actual.length;
    el('cut').textContent=row.cut+'까지의 가격 유사도와 조건 일치율을 절반씩 반영해 5개 연도를 골랐습니다. 금리·유가는 최소 7일 전, 산업생산은 '+data.states[row.year].vintage+' 공개본을 썼습니다.';
    const past=market.rows.filter(r=>r.hits);
    const score=(key,title)=>'<div>'+title+'<b>'+past.reduce((s,r)=>s+r.hits[key],0)+'/'+past.length*12+'</b></div>';
    el('score').innerHTML=score('full','가격과 조건')+score('price','가격만')+score('up','매번 상승');
    const feb=k=>past.filter(r=>(k==='up'||r.paths[k][r.feb]>0)===(r.actual[r.feb]>r.actual[0])).length;
    el('outcome').textContent='연초부터 2월 중순까지는 23회 중 가격과 조건 '+feb('full')+'회, 가격만 '+feb('price')+'회, 매번 상승 '+feb('up')+'회 맞았습니다. 두 방식 모두 매번 상승을 넘지 못했습니다.';
    list.value='full';
    week.max=row.dates.length-1;
    week.value=row.feb;
    draw();
  }
  return function(){
    if(data){draw();return}
    if(loading)return;
    loading=true;
    const script=document.createElement('script');
    script.src='match-data.js';
    script.onerror=()=>{loading=false;el('loading').textContent='다른 보기를 선택한 뒤 다시 열어 주세요.'};
    script.onload=()=>{
      data=matchData;
      asset.replaceChildren(...data.markets.map(m=>new Option(m.name,m.code)));
      asset.value='KOSPI';
      year.replaceChildren(...data.markets[0].rows.slice().reverse().map(r=>new Option(r.year+(r.hits?'년 재현':'년 실험'),r.year)));
      asset.onchange=year.onchange=refresh;
      list.onchange=week.oninput=draw;
      el('feb').onclick=()=>{week.value=row.feb;draw()};
      plot.onclick=e=>{week.value=Math.round(week.max*(e.clientX-plot.getBoundingClientRect().left-46)/(plot.clientWidth-60));draw()};
      el('loading').hidden=true;
      el('body').hidden=false;
      refresh();
      new ResizeObserver(draw).observe(plot);
    };
    document.head.append(script);
  };
})();
