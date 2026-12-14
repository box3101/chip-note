(()=>{
  const el=k=>document.getElementById('ac-'+k),panel=document.getElementById('capital');
  const plan=el('plan'),base=el('base'),time=el('time'),trade=el('trade');
  const labels={daily:'일간 선제',split:'절반씩 분할',weekly:'주간 확인',immediate:'급락 직후',confirm:'돌파 확인',half:'절반만 매수',
    daily_stop:'선제 + 손절',daily_trail:'선제 + 손절·이익 보호',split_stop:'분할 + 손절',split_trail:'분할 + 손절·이익 보호',
    index:'코스피 전액',mix25:'코스피 25% + 현금',mix20:'코스피 20% + 현금'};
  const explain={daily:'공포가 나타난 뒤 기관 순매수까지 확인되는 첫날에 매수를 결정합니다.',
    weekly:'주간 마지막 거래일에만 공포와 기관 순매수 조건을 확인합니다.',
    split:'공포와 기관 순매수가 겹치면 절반, 기관 순매수와 10일 종가 돌파가 함께 확인되면 나머지 절반을 삽니다.',
    confirm:'공포가 나타난 뒤 기관 순매수와 10일 종가 돌파가 모두 확인된 날에 매수를 결정합니다.',
    immediate:'첫 급락이 확인된 주에 공포와 수급 조건 없이 매수를 결정합니다.',
    half:'공포와 기관 순매수가 겹치면 종목 예산의 절반만 사고 추가로 사지 않습니다.'};
  const pct=x=>(x>0?'+':'')+x.toFixed(2).replace('-','−')+'%';
  const won=x=>Math.round(x).toLocaleString('ko-KR')+'원';
  const man=x=>(x/10000).toLocaleString('ko-KR',{maximumFractionDigits:1})+'만 원';
  const colors=['#076d61','#4a69bf'];
  let data,runs,pair,trades;
  function updateDay(){
    const i=Number(time.value);
    const line=el('chart').querySelector('#ac-marker');
    if(line)line.setAttribute('x1',Number(line.dataset.left)+Number(line.dataset.width)*i/(data.dates.length-1));
    if(line)line.setAttribute('x2',line.getAttribute('x1'));
    el('point').textContent=data.dates[i]+' · '+pair.map(k=>labels[k]+' '+man(runs[k].nav[i])).join(' / ');
    time.setAttribute('aria-valuetext',el('point').textContent);
  }
  function chart(){
    const width=el('chart').clientWidth;
    if(!data||!width)return;
    const left=42,w=width-left-9,bottom=196;
    const series=pair.map(k=>runs[k].nav);
    const step=Math.ceil((Math.max(...series.flat())-Math.min(...series.flat()))/4000000)*1000000;
    const min=Math.floor(Math.min(...series.flat())/step)*step,max=Math.ceil(Math.max(...series.flat())/step)*step;
    const y=v=>bottom-163*(v-min)/(max-min),x=i=>left+w*i/(data.dates.length-1);
    let svg='<text x="2" y="14">만 원</text>';
    for(let v=min;v<=max;v+=step){
      svg+='<path d="M'+left+' '+y(v)+'h'+w+'" stroke="#dfe6ee"/><text x="35" y="'+(y(v)+4)+'" text-anchor="end">'+(v/10000)+'</text>';
    }
    for(const i of [0,Math.floor(data.dates.length/2),data.dates.length-1]){
      svg+='<text x="'+x(i)+'" y="216" text-anchor="'+(i===0?'start':i===data.dates.length-1?'end':'middle')+'">'+data.dates[i].slice(0,7)+'</text>';
    }
    for(const j of [1,0]){
      svg+='<polyline fill="none" stroke="'+colors[j]+'" stroke-width="1.75" points="'+series[j].map((v,i)=>x(i).toFixed(2)+','+y(v).toFixed(2)).join(' ')+'"/>';
    }
    el('chart').innerHTML='<svg viewBox="0 0 '+width+' 224">'+svg+'<line id="ac-marker" data-left="'+left+'" data-width="'+w+'" y1="23" y2="'+bottom+'" stroke="#445475" stroke-dasharray="3 3"/></svg>';
    updateDay();
  }
  function detail(){
    const t=trades[trade.value],e=data.events[t.event];
    const reason={hold:'63일 보유',stop:'10% 손절',trail:'이익 보호'};
    const steps=t.fills.map(f=>f.date+' 시가 '+won(f.price)+' × '+f.qty.toLocaleString('ko-KR')+'주');
    el('detail').innerHTML='<b>'+data.names[t.code]+' · '+e.origin+' 첫 급락</b><p>첫 공포 '+(e.fear?e.fear+' (VIX Fix '+e.fix.toFixed(2)+', 과거 순위 '+e.rank.toFixed(1)+'%)':'미확인')+
      '</p><p>기관 순매수 첫 확인 '+(e.first||'미확인')+(e.flip?' (순매수 전환)':'')+' · 두 조건 첫 일치 '+(e.daily||'미확인')+
      (e.daily?' ('+e.through+'까지 20일간 +'+e.net.toLocaleString('ko-KR')+'주)':'')+
      '</p><p>주간 확인 '+(e.weekly||'미확인')+' · 돌파까지 확인 '+(e.confirm||'미확인')+'</p><p>'+steps.join('<br>')+
      '</p><p>매입 후 최대 추가 하락 '+pct(t.low)+
      '</p><p>'+(t.end?t.end+' '+reason[t.reason]+' · '+won(t.price)+' 매도 · 순수익률 '+pct(t.ret):'마지막 날 보유 중 · '+t.held+'거래일 경과')+'</p>';
  }
  function render(){
    if(base.value===plan.value)base.value='index';
    pair=[plan.value,base.value];
    const a=runs[plan.value],s=a.summary;
    const exit=plan.value.endsWith('_trail')?' 손절과 이익 보호를 함께 적용합니다.':plan.value.endsWith('_stop')?' 종가 기준 10% 손절을 적용합니다.':'';
    el('rule').textContent=explain[plan.value.split('_')[0]]+exit+(base.value.startsWith('mix')?' 비교 계좌는 매월 첫 시가에 코스피와 현금의 비중을 되맞춥니다.':'');
    el('totals').innerHTML=pair.map((k,j)=>{
      const v=runs[k],b=v.summary;
      const weight=b.exposure==null?'목표 투자 '+(v.weight??1)*100+'%':'평균 투자 '+b.exposure.toFixed(1)+'%';
      return '<div style="--ac-color:'+colors[j]+'"><strong>'+labels[k]+'</strong><b>'+man(v.nav.at(-1))+'</b><p>누적 '+pct(b.total)+'</p><p>연환산 '+pct(b.annual)+'</p><p>최대 낙폭 '+pct(b.mdd)+'</p><p>'+weight+'</p></div>';
    }).join('');
    el('summary').textContent='분석 계좌에서 '+s.buys+'건 매수, '+s.skipped+'건 미체결, '+(s.buys-s.closed)+'건 보유 중입니다. '+(a.pending?'마지막 날 주문 대기 '+a.pending+'건은 제외했습니다. ':'')+'청산한 '+s.closed+'건 중 '+s.up+'건이 수익을 냈습니다. 평균 '+pct(s.avg)+', 중앙값 '+pct(s.median)+'입니다.';
    const matched=el('match'),other=runs[base.value];
    matched.hidden=!other.ledger;
    if(other.ledger){
      const closed=new Map(other.ledger.filter(t=>t.end).map(t=>[t.event,t]));
      const overlap=a.ledger.filter(t=>t.end&&closed.has(t.event));
      const different=overlap.filter(t=>t.fills[0].date!==closed.get(t.event).fills[0].date);
      const sample=different.length?different:overlap;
      const gap=sample.map(t=>t.ret-closed.get(t.event).ret).sort((x,y)=>x-y);
      const n=gap.length;
      matched.textContent='두 계좌가 같은 급락에서 매수하고 청산한 '+overlap.length+'건'+(different.length?' 중 첫 매수일이 다른 거래는 '+n+'건입니다.':'의 첫 매수일이 모두 같습니다.');
      if(n){
        const median=(gap[Math.floor((n-1)/2)]+gap[Math.floor(n/2)])/2;
        matched.textContent+=' 그중 '+gap.filter(x=>x>0).length+'건에서 '+labels[plan.value]+'의 수익률이 더 높았습니다. 거래별 차이의 중앙값은 '+pct(median)+'p입니다. 청산일과 매수 비중도 다를 수 있습니다.';
      }
    }
    el('cost').textContent='총비용 '+won(s.cost)+'. 한 번 사고팔 때 비용을 양쪽 각각 0%로 두면 누적 '+pct(a.cases.free)+', 0.30%면 '+pct(a.cases.double)+'입니다. 수급을 하루 더 늦추면 '+pct(a.cases.delayed)+', 삼양식품 신호를 모두 빼면 '+pct(a.cases.omit)+'입니다.';
    let first=-1,lines='';
    data.dates.forEach((d,i)=>{
      if(d.slice(0,4)===data.dates[i+1]?.slice(0,4))return;
      lines+='<tr><th>'+d.slice(0,4)+'</th>'+pair.map(k=>{
        const v=runs[k].nav;
        return '<td>'+pct(100*(v[i]/(v[first]??data.initial)-1))+'</td>';
      }).join('')+'</tr>';
      first=i;
    });
    el('years').innerHTML='<table><thead><tr><th>연도</th>'+pair.map(k=>'<th>'+labels[k]+'</th>').join('')+
      '</tr></thead><tbody>'+lines+'</tbody></table><p>2026년은 8월 21일까지입니다. 분석 계좌는 '+s.peak+' 고점에서 '+s.trough+'까지 '+pct(s.mdd)+' 하락했습니다. '+
      (s.recovery===null?'마지막 날까지 회복하지 못했습니다.':'저점에서 '+s.recovery+'거래일 후 이전 고점을 회복했습니다.')+'</p>';
    trades=[...a.ledger].sort((x,y)=>(x.ret??1e9)-(y.ret??1e9));
    trade.replaceChildren(...trades.map((t,i)=>new Option(t.fills[0].date+' · '+data.names[t.code]+' '+(t.end?pct(t.ret):'보유 중'),i)));
    detail();
    chart();
  }
  function load(){
    el('load').textContent='가상 계좌를 불러오고 있습니다.';
    const script=document.createElement('script');
    script.src='capital-data.js';
    script.onload=()=>{
      data=capitalData;
      runs={...data.runs,index:data.index,mix25:data.blends[0],mix20:data.blends[1]};
      for(const k of Object.keys(labels)){
        if(data.runs[k])plan.add(new Option(labels[k],k));
        base.add(new Option(labels[k],k));
      }
      plan.value='daily';base.value='split';
      time.value=time.max=data.dates.length-1;
      el('body').hidden=false;
      el('load').hidden=true;
      plan.onchange=base.onchange=render;
      time.oninput=updateDay;trade.onchange=detail;
      render();
      new ResizeObserver(chart).observe(el('chart'));
    };
    script.onerror=()=>{
      el('load').innerHTML='계좌를 불러오지 못했습니다. <button type="button">다시 시도</button>';
      el('load').querySelector('button').onclick=load;
    };
    document.head.append(script);
  }
  const observer=new IntersectionObserver(entries=>{
    if(entries.some(e=>e.isIntersecting)){observer.disconnect();load()}
  },{rootMargin:'500px'});
  observer.observe(panel);
})();
