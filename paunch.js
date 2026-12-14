'use strict';
(()=>{
  const {charts,ref,events,summary,standalone}=paunchData;
  const section=$('paunch'),stock=$('pp-stock'),frame=$('pp-frame'),chart=$('pp-chart');
  const slider=$('pp-range'),test=$('pp-test');
  const labels={none:'대기',ready:'40 돌파 후 관찰',turn:'지표 하락 전환'};
  const ink='#285ccc',copper='#b54f1c';
  for(const code in charts)stock.add(new Option(charts[code].name,code));
  let rows=[],spy=true;
  function draw(){
    const w=chart.clientWidth,i=Number(slider.value);
    if(!rows.length||!section.open||w<80)return;
    const [date,value,other,state]=rows[i];
    $('pp-label').textContent=date+' · '+(spy?'공개선 '+nf(other,2)+' · ADX '+nf(value,2)+' · 차이 '+sign(value-other)+fixed(value-other,2):
      '종가 '+nf(value,2)+' · ADX '+nf(other,2)+' · '+labels[state]);
    const x=j=>42+(w-52)*j/(rows.length-1);
    const series=(v,y,color,dash=false)=>'<path d="'+v.map((a,j)=>(j?'L':'M')+x(j)+' '+y(a)).join(' ')+
      '" stroke="'+color+'" stroke-width="2" fill="none" '+(dash?'stroke-dasharray="4 5"':'')+'/>';
    const adx=rows.map(r=>r[spy?1:2]),price=rows.map(r=>r[1]),original=rows.map(r=>r[2]);
    const top=spy?21:137,bottom=spy?162:263,hi=Math.max(60,Math.ceil(Math.max(...adx)/10)*10);
    const y=v=>bottom-(bottom-top)*v/hi;
    let g='';
    if(spy){
      const j=rows.findIndex(r=>r[0]>'2019-12-27');
      g+=rect(x(j),top,w-10-x(j),bottom-top,'#edf3fd')+txt(x(j)+3,13,'2020년 대조','start');
    }else{
      const a=Math.min(...price),b=Math.max(...price),p=v=>101-(v-a)*78/(b-a||1);
      g+=txt(2,13,'종가 · 첫날 대비','start')+series(price,p,'#415674');
      for(const v of [a,b])g+=txt(39,p(v)+4,pct(delta(v,price[0]),0),'end');
      g+=point(x(i),p(value),3,'#415674')+txt(2,125,'8봉 ADX','start');
    }
    for(const v of [0,20,40,hi]){
      g+=txt(36,y(v)+4,v,'end')+line(42,y(v),w-10,y(v),v===40?'#178471':'#dae2ee',1,v===40?'5 3':'');
    }
    g+=series(adx,y,ink);
    if(spy){
      const diff=rows.map(r=>r[1]-r[2]),scale=Math.max(.6,...diff.map(Math.abs));
      const residual=v=>230-v*32/scale;
      g+=series(original,y,copper,true)+txt(2,189,'차이 · ADX에서 공개선 값을 뺀 결과','start');
      g+=line(42,230,w-10,230,'#a2aec2')+txt(36,234,'0','end')+series(diff,residual,ink);
      g+=txt(36,203,'+'+nf(scale,2),'end')+txt(36,264,'−'+nf(scale,2),'end');
      g+=point(x(i),residual(diff[i]),3,ink);
    }else{
      rows.forEach((r,j)=>{if(r[3]==='turn')g+=point(x(j),y(r[2]),4,copper)});
    }
    g+=line(x(i),top,x(i),264,'#869ab5',1,'3 3')+point(x(i),y(adx[i]),4,ink);
    for(const j of [0,Math.floor(rows.length/2),rows.length-1]){
      g+=txt(x(j),283,rows[j][0].slice(2).replaceAll('-','.'),j===0?'start':j===rows.length-1?'end':'middle');
    }
    chart.innerHTML=svg(w,288,g);
    chart.setAttribute('aria-label',stock.selectedOptions[0].textContent+' '+$('pp-label').textContent);
  }
  function update(){
    spy=stock.value==='SPY';
    frame.disabled=spy;
    if(spy)frame.value='week';
    rows=spy?ref.points:charts[stock.value][frame.value];
    slider.max=slider.value=rows.length-1;
    $('pp-legend').innerHTML='<span>8봉 ADX 추정선</span>'+(spy?'<span>공개 그림에서 읽은 값</span>':'<b>● 지표 하락 전환</b>');
    $('pp-note').textContent=spy?'2019년 말까지 76주로 식을 골랐어요. 2020년 47주 대조 결과 상관은 '+
      ref.fit.corr.toFixed(5)+', 평균 절대 오차는 '+nf(ref.fit.test,3)+'입니다. 아래 차이 그래프는 세로축을 확대했어요.':
      '최근 123개 봉 · 하락 방향에서 ADX가 40을 돌파한 뒤 처음 낮아진 곳에 점을 표시했어요. 가격은 여전히 하락할 수 있어요.';
    draw();
  }
  function results(){
    const k=test.value,signal=summary[k],both=summary[k+'Buy'];
    const list=[['지표 충족',signal],['미충족',summary[k+'Rest']],['충족·기관 매수',both],['미충족·기관 매수',summary[k+'NoSignalBuy']]];
    $('pp-table').innerHTML='<table><thead><tr><th>조건</th><th>상승</th><th>중앙값</th><th>최대 낙폭¹</th></tr></thead><tbody>'+
      list.map(([label,v])=>'<tr><th scope="row">'+label+'</th><td>'+(v.n?v.up+'/'+v.n:'—')+
        '</td><td>'+(v.n?pct(v.median,2):'—')+'</td><td>'+(v.n?pct(v.worst,1):'—')+'</td></tr>').join('')+'</tbody></table>';
    const worst=events.filter(r=>r.buy&&r[k]).sort((a,b)=>a.r63-b.r63)[0];
    const q=standalone.new.week.turn;
    $('pp-result').textContent='¹ 각 집단에서 가장 큰 낙폭입니다. '+
      (k==='week'?'6거래일 안에 주봉 신호가 나온 표본이 없어요. 급락과 수급 조건을 풀고 주봉 신호만 보면 '+q.up+'/'+q.n+'건 상승했어요.':
        (k==='fear'?'과거 252일 중 상위 5%를 공포 기준으로 정했어요. 이력이 부족한 16건을 제외했어요. 2020년을 빼면 기관 순매수와 공포가 겹친 33건 중 21건이 올랐어요. ':
        '일봉 전환 조건이 기관 순매수만 볼 때보다 성과를 높이지 못했어요. ')+
        '두 조건이 겹쳐도 '+worst.name+'은 '+worst.origin+' 급락 이후 '+pct(worst.r63,2)+'를 기록했어요.');
  }
  function reveal(){
    if(location.hash!=='#paunch')return;
    section.open=true;
    requestAnimationFrame(()=>section.scrollIntoView({behavior:'instant'}));
  }
  stock.onchange=frame.onchange=update;
  slider.oninput=draw;
  test.onchange=results;
  chart.onclick=e=>{
    const x=e.clientX-chart.getBoundingClientRect().left;
    slider.value=Math.round((x-42)/(chart.clientWidth-52)*(rows.length-1));
    draw();
  };
  section.ontoggle=draw;
  new ResizeObserver(draw).observe(chart);
  update();
  results();
  reveal();
  window.addEventListener('hashchange',reveal);
})();
