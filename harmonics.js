'use strict';
(()=>{
  const {slides,tests,sensitivity}=harmonicsData;
  const panel=$('harmonics'),date=$('hm-date'),market=$('hm-asset'),plot=$('hm-plot');
  const boxes=[...panel.querySelectorAll('.hm-key input')];
  const colors=['#bf4e22','#08776d','#315fc0'];
  const fmt=v=>v.toFixed(2).replace('-','−');
  slides.forEach((s,i)=>date.add(new Option(s.anchor.replaceAll('-','.')+' 종가 기준',i)));
  date.value='2';

  function chart(){
    const w=plot.clientWidth,h=plot.clientHeight,s=slides[date.value];
    if(!w||!panel.open)return;
    const avg=s.actual.reduce((a,b)=>a+b,0)/s.actual.length;
    const sd=Math.sqrt(s.actual.reduce((a,b)=>a+(b-avg)**2,0)/s.actual.length);
    const series=[s.trace,s.model,s.actual.map(n=>(n-avg)/sd)];
    const span=Math.max(2,...series.flat().map(Math.abs));
    const x=i=>27+(w-35)*i/(s.dates.length-1),y=v=>10+(span-v)*(h-40)/(2*span);
    let g='';
    for(let i=-2;i<=2;i++){
      g+=line(27,y(i),w-8,y(i),i?'#d9e2ec':'#94a3b8',1,i?'3 4':'')+txt(20,y(i)+4,i,'end');
    }
    const ticks=w<470?3:6;
    for(let j=0;j<=ticks;j++){
      const i=Math.round(j*(s.dates.length-1)/ticks);
      g+=txt(x(i),h-5,s.dates[i].slice(5).replace('-','/'),!j?'start':j===ticks?'end':'middle');
    }
    series.forEach((values,j)=>{
      if(!boxes[j].checked)return;
      const d=values.map((v,k)=>(k?'L':'M')+x(k).toFixed(1)+' '+y(v).toFixed(1)).join(' ');
      g+=path(d,colors[j],j===2?1.9:2.5);
    });
    plot.innerHTML=g&&boxes.some(b=>b.checked)?svg(w,h,g):'위에서 비교할 선을 선택하세요.';
    plot.setAttribute('aria-label',s.anchor+' 이후 '+s.dates.length+'거래일. '+
      boxes.filter(b=>b.checked).map(b=>b.parentElement.textContent.trim()).join(', '));
  }

  function compare(){
    const s=slides[date.value],v=tests.VIX.stats.frozen;
    $('hm-note').textContent=(date.value==='2'?'이 차트에서 42개 조합을 비교했어요.':'8월 16일 차트에서 고른 설정을 앞선 차트에 그대로 적용했어요.')+
      ' 추정선은 81·27거래일 주기를 각각 최근 네 주기로 계산해 같은 비중으로 합쳤어요. 윌리엄스의 설정은 미확인이에요.';
    $('hm-scores').innerHTML=[['발표선과 추정선',s.fit],['발표선과 실제',s.observed],['추정선과 실제',s.prediction]]
      .map(([label,value])=>'<div>'+label+'<strong>'+fmt(value)+'</strong></div>').join('');
    $('hm-result').textContent='위 숫자는 선의 모양이 얼마나 비슷한지 보여 주는 상관계수예요. '+
      (date.value==='2'?'발표선은 10월 3일 저점을 가리켰지만 실제 VIX는 전날 구간 최고 종가를 기록했어요. ':'세 차트의 기간이 겹쳐 독립된 사례로 셀 수 없어요. ')+
      '같은 추정식의 2020~2025년 VIX 방향 적중은 '+v.right+'/'+v.n+'회, 매번 상승을 예상하면 '+v.up+'/'+v.n+'회였어요.';
    chart();
  }

  function table(){
    const s=tests[market.value],name=market.selectedOptions[0].textContent;
    const labels={power:'진폭 순',base:'과거 성적 순',single:'최근 4주기',double:'배음 추가',equal:'배음 균등 가중',gate:'최근 성적 필터'};
    $('hm-table').innerHTML='<table><thead><tr><th>방식</th><th>방향</th><th>늘 상승</th><th>변곡점</th></tr></thead><tbody>'+
      Object.entries(labels).map(([key,title])=>{
        const m=s.stats[key];
        return '<tr><th scope="row">'+title+'</th><td>'+m.right+'/'+m.n+'</td><td>'+m.up+'/'+m.n+'</td><td>'+m.hits+'/'+m.turns+'</td></tr>';
      }).join('')+'</tbody></table>';
    $('hm-feb').textContent='10월 30일 기준 '+name+'의 과거 성적 상위 주기는 '+s.periods.join('·')+'거래일이에요. 12월 7일에서 2027년 2월 15일까지 상승을 그린 방식은 필터를 제외한 5개 중 '+
      Object.values(s.feb).filter(Boolean).length+'개예요. 이는 상승 확률로 볼 수 없어요.';
  }

  const hits=sensitivity.map(v=>v.hits).sort((a,b)=>a-b);
  $('hm-robust').textContent='삼성전자에서 배음을 추가했을 때 처음에는 변곡점 '+sensitivity[0].hits+'개를 맞혔어요. 시작일을 한 거래일씩 옮긴 63가지 중 가장 좋은 결과였고, 중앙값은 '+hits[31]+'개였어요. 매매 신호에 반영하지 않았어요.';
  date.onchange=compare;
  market.onchange=table;
  boxes.forEach(b=>b.onchange=chart);
  new ResizeObserver(chart).observe(plot);
  panel.ontoggle=chart;
  function reveal(){
    if(location.hash!=='#harmonics')return;
    panel.open=true;
    requestAnimationFrame(()=>panel.scrollIntoView({behavior:'instant'}));
  }
  window.addEventListener('hashchange',reveal);
  reveal();
  compare();
  table();
})();
