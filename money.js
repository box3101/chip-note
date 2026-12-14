'use strict';
(()=>{
  const {charts,reference,events,summary}=moneyData;
  const panel=$('money'),stock=$('mf-stock'),kind=$('mf-kind'),plot=$('mf-chart');
  const slider=$('mf-range'),test=$('mf-test'),ink='#285ccc',rust='#b54f1c';
  const periods={day:'자금 흐름 · 일봉',week:'자금 흐름 · 주봉',insider:'매집 · 일봉'};
  const notes={
    IBM:'일부 원본 값이 100을 넘습니다. 0~100 추정식으로는 그 구간을 재현할 수 없어요.',
    SOY:'선물 월물과 시세 차이가 있어요. 월별 눈금을 맞추고 날짜가 불확실한 3월은 제외했어요.',
    AAPL:'세로축 수치가 없어 앞부분에서 맞춘 상대 눈금입니다. 이 그림에 맞춘 21일과 공개 기본값 14일은 달라요.',
    EXPE:'공개선이 잘 보이지 않는 봉은 오차 계산에서 제외했어요.',
    WMT:'공개선이 잘 보이지 않는 봉은 오차 계산에서 제외했어요.'
  };
  for(const code in charts)$('mf-local').append(new Option(charts[code].name,code));
  let rows=[],ref=null,isFlow=true;
  function draw(){
    const w=plot.clientWidth,i=Number(slider.value);
    if(!panel.open||!rows.length||w<80)return;
    const [date,other,value]=rows[i];
    const first=ref?'공개선 ':'종가 ';
    $('mf-label').textContent=date+' · '+first+(other===null?'판독 제외':nf(other,2))+' · 추정 '+nf(value,2);
    const left=49,x=j=>left+(w-58)*j/(rows.length-1);
    let g='';
    function graph(values,y,color,dashed=false){
      let path='',start=true;
      values.forEach((v,j)=>{
        if(v===null){start=true;return}
        path+=(start?'M':'L')+x(j)+' '+y(v);
        start=false;
      });
      g+='<path d="'+path+'" fill="none" stroke="'+color+'" stroke-width="2" '+
        (dashed?'stroke-dasharray="4 4"':'')+'/>';
      if(values[i]!==null)g+=point(x(i),y(values[i]),3,color);
    }
    const a=rows.map(r=>r[1]),b=rows.map(r=>r[2]),v=ref?[...a.filter(t=>t!==null),...b]:b;
    const lo=isFlow?Math.min(0,...v):Math.min(...v),hi=isFlow?Math.max(100,...v):Math.max(...v);
    const bottom=ref?164:262,height=ref?137:118;
    const scale=t=>bottom-(t-lo)*height/(hi-lo||1);
    const numeric=t=>Math.abs(t)>9999?nf(t/1000,1)+'천':nf(t,1);
    if(ref){
      const mask=ref.points.filter(r=>r[1]!==null).at(-ref.test.n)[0];
      const j=rows.findIndex(r=>r[0]===mask);
      g+=rect(x(j),21,w-x(j)-8,149,'#edf3fd')+txt(w-8,13,'후반 대조 구간','end');
    }else{
      const move=a.map(t=>delta(t,a[0])),max=Math.max(...move),min=Math.min(...move);
      const y=t=>100-(t-min)*76/(max-min||1);
      g+=txt(1,13,'종가 · 첫 봉 대비','start')+txt(left-5,28,pct(max,0),'end')+txt(left-5,103,pct(min,0),'end');
      graph(move,y,'#415674');
      g+=txt(1,129,isFlow?'자금 흐름 추정값':'매집 추정값 · 가격 단위','start');
    }
    const ticks=[lo,hi];
    if(isFlow)ticks.push(26,74);
    else if(lo<0&&hi>0)ticks.push(0);
    for(const t of ticks){
      const color=t===74?'#168573':t===26?'#be5656':'#c6d1de';
      g+=txt(left-5,scale(t)+4,numeric(t),'end')+line(left,scale(t),w-8,scale(t),color,1,'4 4');
    }
    graph(b,scale,ink);
    if(ref){
      graph(a,scale,rust,true);
      const diff=a.map((v,j)=>v===null?null:b[j]-v),limit=Math.max(...diff.map(Math.abs),.1);
      g+=txt(1,192,'차이 · 추정값에서 공개선 값을 뺀 결과','start')+
        line(left,231,w-8,231,'#a2aec2')+txt(left-5,235,'0','end')+
        txt(left-5,207,'+'+nf(limit,1),'end')+txt(left-5,263,'−'+nf(limit,1),'end');
      graph(diff,t=>231-28*t/limit,ink);
    }
    g+=line(x(i),21,x(i),265,'#8393a8',1,'3 3')+point(x(i),scale(value),3,ink);
    for(const j of [0,Math.floor(rows.length/2),rows.length-1])
      g+=txt(x(j),283,rows[j][0].slice(2).replaceAll('-','.'),j===0?'start':j===rows.length-1?'end':'middle');
    plot.innerHTML=svg(w,288,g);
    plot.setAttribute('aria-label',stock.selectedOptions[0].textContent+' '+$('mf-label').textContent);
  }
  function update(){
    const s=stock.value;
    ref=reference[s];
    const prior=kind.value;
    kind.disabled=!!ref;
    if(ref)kind.replaceChildren(new Option(ref.kind==='money'?'자금 흐름':'매집 · '+ref.period+'일','ref'));
    else if(!periods[prior]){
      kind.replaceChildren(...Object.entries(periods).map(([k,v])=>new Option(v,k)));
      kind.value='week';
    }
    isFlow=ref?ref.kind==='money':kind.value!=='insider';
    rows=ref?ref.points:charts[s][kind.value].map(([t,v,c])=>[t,c,v]);
    slider.max=rows.length-1;
    slider.value=slider.max;
    $('mf-desc').textContent=isFlow?'Money Flow 추정선은 13봉 동안의 시가와 종가 차이를 고저 차로 나눠 최근 100봉 범위에서 비교합니다. 기준선은 74와 26이에요.':
      'Insider Accumulation 추정선은 종가에서 시가를 뺀 값의 '+(ref?ref.period:14)+'일 평균입니다. 거래량은 사용하지 않아요.';
    $('mf-legend').innerHTML='<span>칩노트 추정선</span>'+(ref?'<span>공개 그림에서 읽은 값</span>':'');
    $('mf-note').textContent=ref?'후반 '+ref.test.n+'개 봉에서 상관 '+ref.test.corr.toFixed(4)+
      ', 평균 절대 오차 '+nf(ref.test.mae,2)+(s==='AAPL'?'픽셀':'')+'. '+notes[s]:
      '공개 예시를 바탕으로 계산한 가격 지표입니다. 실제 기관 순매수와 차이가 있으므로 단독 매매 신호로 사용하지 않습니다.';
    draw();
  }
  function results(){
    const k=test.value,v=summary[k],yes=v.yes,no=v.no;
    const row=(label,g,count)=>'<tr><th scope="row">'+label+'</th><td>'+count+'/'+g.n+'</td><td>'+
      g.up+'/'+g.n+'</td><td>'+pct(g.median,2)+'</td></tr>';
    $('mf-table').innerHTML='<table><thead><tr><th>조건</th><th>기관 순매수</th><th>상승</th><th>중앙값</th></tr></thead><tbody>'+
      row('충족',yes,v.institution)+row('미충족',no,v.positive-v.institution)+'</tbody></table>';
    const worst=events.filter(r=>r[k]).sort((a,b)=>a.r63-b.r63)[0];
    $('mf-result').textContent=(k==='week'?'주봉 이력이 부족한 85건을 제외했어요. ':'')+
      '기관 순매수 비율은 충족 시 '+nf(100*v.institution/yes.n,1)+'%, 미충족 시 '+nf(100*(v.positive-v.institution)/no.n,1)+
      '%입니다. '+worst.name+'은 '+worst.origin+' 급락 후 조건을 충족했지만 63거래일 수익률은 '+pct(worst.r63,2)+'였어요.';
  }
  function reveal(){
    if(location.hash!=='#money')return;
    panel.open=true;
    requestAnimationFrame(()=>panel.scrollIntoView({behavior:'instant'}));
  }
  stock.onchange=kind.onchange=update;
  test.onchange=results;
  slider.oninput=draw;
  plot.onclick=e=>{
    slider.value=Math.round((e.clientX-plot.getBoundingClientRect().left-49)*(rows.length-1)/(plot.clientWidth-58));
    draw();
  };
  panel.ontoggle=draw;
  new ResizeObserver(draw).observe(plot);
  update();
  results();
  reveal();
  window.addEventListener('hashchange',reveal);
})();
