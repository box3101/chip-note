(() => {
  const panel=document.getElementById('phase'),el=k=>document.getElementById('ph-'+k);
  const asset=el('asset'),date=el('date'),model=el('model'),cursor=el('cursor'),chart=el('chart');
  const labels={phase:'종목별 합성파',lag:'선택 변위',calendar:'달력 평균',blend:'혼합선'};
  const sign=x=>(x>0?'+':x<0?'−':'')+Math.abs(x).toFixed(2);
  let data,selection,loading=false,series=[],row;
  const sl=k=>document.getElementById('sl-'+k);
  const names={fixed:'고정 B식',lag:'가변 B식',phase:'합성파',calendar:'달력 평균',blend:'혼합선'};
  function selectionReport(){
    if(!row||!selection)return;
    const a=selection[asset.value],idx=date.selectedIndex;
    const r=idx<2?a.views[idx]:a.history[a.history.length+1-idx];
    if(r.date!==row.dates[0]){
      sl('result').textContent='기준일이 맞지 않습니다. 새로 고침해 주세요.';
      sl('context').textContent=sl('test').textContent=sl('table').textContent='';
      return;
    }
    const horizon=sl('horizon');
    horizon.options[0].textContent='2월 중순 기준 · '+a.days+'거래일';
    horizon.disabled=idx===1;
    if(horizon.disabled)horizon.value='full';
    const h=horizon.value,q=r[h+'Pick'],n=h==='full'?63:a.days;
    const [p,v,t]=r.inputs;
    const arrow=a=>a[3]>a[1]?'↑':a[3]<a[1]?'↓':'→';
    sl('context').textContent=r.date+' 기준 · 가격'+arrow(p)+' · VIX'+arrow(v)+' ('+v[2]+') · 미국 금리'+arrow(t)+' ('+t[2]+')'+
      (q?' · 같은 여건 '+q.same+'/16구간':'');
    if(!q){
      sl('result').textContent='이력 부족 · 아직 16개 검증 구간이 완성되지 않았습니다.';
      sl('table').textContent=sl('test').textContent='';
      return;
    }
    const key=q.pick;
    const direction=k=>row.paths[k][n]>0?'상승':row.paths[k][n]<0?'하락':'보합';
    const why=!q.base?'과거 성적을 통과한 선이 없습니다.':q.same<4?'같은 여건의 이력이 4개 미만입니다.':
      '성적을 통과한 선도 같은 여건에서 평균 상관이 0 이하였습니다.';
    const forecast=key?names[key]+' 선택 · '+n+'거래일 방향 '+direction(key):'선택 보류 · '+why;
    const actual=idx<2?'실제 결과 미정':'실제 '+sign(100*Math.expm1(row.actual[n]/100))+'%';
    sl('result').textContent=forecast+' · '+actual+' · 성적만 적용하면 '+(names[q.base]||'보류')+
      (idx===1?' · 10월 기준 63일과 아래의 12월~2월 비교는 기간이 다릅니다.':'');
    const f=x=>x==null?'—':x.toFixed(3).replace('-','−');
    const rows=Object.keys(names).map((k,i)=>{
      const [pos,avg,last,same]=q.stats[i];
      const title=k==='fixed'?'고정 B식':'<button type="button" data-key="'+k+'">'+names[k]+'</button>';
      return '<tr class="'+(k===key?'sl-winner':'')+'"><th scope="row">'+title+'</th><td>'+pos+'/16</td><td>'+
        f(avg)+'</td><td>'+last+'/3</td><td>'+f(same)+'</td><td>'+direction(k)+'</td></tr>';
    });
    sl('table').innerHTML='<table><caption>아래 차트의 주황색은 고정 B식입니다. 밑줄 친 선 이름을 누르면 파란색 비교선이 바뀝니다.</caption>'+
      '<thead><tr><th>예상선</th><th>양의<br>상관</th><th>평균<br>상관</th><th>최근<br>양수</th><th>같은 여건<br>평균 상관</th><th>방향</th></tr></thead><tbody>'+rows.join('')+'</tbody></table>';
    const [total,up,active,hits,matched]=a.offsets[0][h];
    const wins=a.offsets.filter(x=>x[h][3]>x[h][4]).length;
    sl('test').textContent=n+'거래일 방향 검증 · '+total+'구간 중 선을 고른 '+active+'구간에서 '+hits+
      '회 적중했습니다. 같은 구간에 매번 상승을 예상하면 '+matched+'회, 전체에서는 '+up+'/'+total+'회입니다. 시작일을 달리한 63개 일정 중 '+wins+'개에서만 선택 방식이 앞섰습니다.';
  }
  sl('horizon').onchange=selectionReport;
  sl('table').onclick=e=>{
    const k=e.target.closest('button')?.dataset.key;
    if(!k)return;
    model.value=k;
    compare();
    const n=sl('horizon').value==='full'?63:selection[asset.value].days;
    cursor.value=n;
    draw();
    el('caption').scrollIntoView({block:'center'});
  };
  function choose(){
    const a=data.assets[asset.value];
    series=[...a.views,...a.history.slice().reverse()];
    const old=row?.dates[0];
    date.replaceChildren(...series.map((r,i)=>new Option(r.dates[0]+([' · 기준일',' · 인터뷰 재현'][i]||' · 과거'),i)));
    const index=series.findIndex(r=>r.dates[0]===old);
    date.selectedIndex=Math.max(0,index);
    compare();
  }
  function compare(){
    const a=data.assets[asset.value],t=a.tests[0],k=model.value;
    row=series[date.selectedIndex];
    const {dates,paths,turns}=row;
    const feb=dates.findIndex(d=>d>='2027-02-15');
    const end=feb<0?dates.length-1:feb;
    const start=Math.max(0,dates.indexOf('2026-12-07'));
    const dir=key=>paths[key][end]>paths[key][start]?'상승':paths[key][end]<paths[key][start]?'하락':'보합';
    el('name').textContent=labels[k];
    el('real').hidden=row.actual.length===1;
    el('caption').textContent=dates[start]+' → '+dates[end]+' · '+labels[k]+' '+dir(k)+' · 고정 B식 '+dir('fixed')+
      (feb<0?' · 실제 '+sign(100*Math.expm1(row.actual[end]/100))+'%':' · 실제 결과 미정');
    const periods='252거래일씩 세 구간에서 위상이 비슷한 '+row.parts.map(p=>p[0]).join('·')+'거래일 주기를 합성했습니다.';
    const info={phase:periods,lag:'직전 8개 구간에서 실제 흐름과 가장 비슷했던 '+row.lag+'거래일 이동을 적용했습니다.',
      calendar:'과거 '+row.years.length+'년의 연간 평균과 4·5·10년 간격의 평균을 같은 비중으로 합쳤습니다.',
      blend:periods+' 합성파와 달력 평균을 같은 비중으로 반영했습니다.'};
    const turnsText=turns[k].map((i,j)=>(j?'저점 ':'고점 ')+(i==null?'없음':dates[i])).join(' · ');
    el('method').textContent=info[k]+' 전체 표시 구간의 전환점 후보 · '+turnsText;
    const score=(s,n)=>'<div>'+s+'<strong>'+n+'/'+t.n+'</strong></div>';
    el('scores').innerHTML=score(labels[k],t.hits[k])+score('고정 B식',t.hits.fixed)+score('매번 상승',t.up);
    const shifts=k==='phase'?a.offsets.map(v=>v[3]-v[1]):a.tests.map(v=>v.hits[k]-v.up);
    el('verdict').textContent='2014년 첫 거래일부터 63거래일 뒤 방향을 맞힌 횟수입니다. 시작일을 달리한 '+shifts.length+
      '개 일정 중 '+shifts.filter(v=>v>0).length+'개에서 '+labels[k]+'의 적중 수가 매번 상승 예상을 넘었습니다. 일정끼리 관측 기간이 겹칩니다.';
    cursor.max=dates.length-1;
    cursor.value=end;
    selectionReport();
    draw();
  }
  function draw(){
    if(!row||!panel.open||!chart.clientWidth)return;
    const {dates,actual,paths}=row,w=chart.clientWidth,key=model.value;
    const height=Math.sqrt(actual.reduce((s,v)=>s+v*v,0)/actual.length)||1;
    const real=actual.map(v=>v/height),fixed=paths.fixed,line=paths[key];
    const low=Math.min(...real,...line,...fixed),high=Math.max(...real,...line,...fixed);
    const x=i=>23+(w-46)*i/(dates.length-1),y=v=>20+195*(high-v)/(high-low);
    const text=(a,b,s,align='middle')=>'<text x="'+a+'" y="'+b+'" fill="#526884" font-size="11" text-anchor="'+align+'">'+s+'</text>';
    const path=(v,color,dash=false)=>'<polyline points="'+v.map((n,i)=>x(i)+','+y(n)).join(' ')+'" stroke="'+color+'" fill="none" stroke-width="'+(dash?1.7:2.3)+'"'+(dash?' stroke-dasharray="5 3"':'')+'/>';
    let svg='';
    const count=w<460?3:6;
    const feb=dates.findIndex(d=>d>='2027-02-15');
    for(let i=0;i<=count;i++){
      const j=feb>=0&&Math.round(feb*count/(dates.length-1))===i?feb:Math.round((dates.length-1)*i/count);
      svg+='<path d="M'+x(j)+' 14V222" stroke="#e4eaf3"/>'+text(x(j),242,dates[j].slice(5));
    }
    svg+='<path d="M23 '+y(0)+'H'+(w-23)+'" stroke="#a8b5c8"/>'+text(10,y(0)+4,'0');
    if(real.length>1)svg+=path(real,'#19806f');
    svg+=path(fixed,'#bc6112',true)+path(line,'#245ac1');
    const n=Number(cursor.value);
    svg+='<path d="M'+x(n)+' 12V222" stroke="#172f4d"/>';
    for(const [v,col] of [[fixed,'#bc6112'],[line,'#245ac1'],[real,'#19806f']]){
      if(n<v.length)svg+='<circle cx="'+x(n)+'" cy="'+y(v[n])+'" r="4" fill="'+col+'" stroke="white"/>';
    }
    chart.innerHTML='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '+w+' 255">'+svg+'</svg>';
    el('point').textContent=dates[n]+' · '+labels[key]+' '+sign(line[n])+' · 고정 B식 '+sign(fixed[n])+
      ' · 실제 '+(n<actual.length?sign(100*Math.expm1(actual[n]/100))+'%':'미정');
  }
  function load(){
    if(data||loading||!panel.open)return;
    loading=true;
    const script=document.createElement('script');
    script.src='phase-data.js';
    script.onload=()=>{
      data=phaseData;
      asset.replaceChildren(...data.assets.map((a,i)=>new Option(a.name,i)));
      el('public').innerHTML='<table><thead><tr><th>종목 · 기준일</th><th>최적 이동</th><th>추정식</th><th>변화 상관</th></tr></thead><tbody>'+
        data.slides.map(s=>{
          const [a,b]=s.grid[s.best-66].map(pair=>pair[1]);
          return '<tr><th scope="row">'+s.symbol+' '+s.date+'</th><td>'+s.best+'일</td><td>'+(a>b?'A':'B')+'</td><td>'+Math.max(a,b).toFixed(3)+'</td></tr>';
        }).join('')+'</tbody></table>';
      el('loading').hidden=true;
      el('body').hidden=false;
      choose();
      const scores=document.createElement('script');
      scores.src='selection-data.js';
      scores.onload=()=>{selection=selectionData;selectionReport()};
      scores.onerror=()=>{sl('result').textContent='선택 이력을 읽을 수 없습니다. 페이지를 새로 고쳐 주세요.'};
      document.head.append(scores);
    };
    script.onerror=()=>{loading=false;el('loading').textContent='자료를 불러오지 못했습니다. 닫았다가 다시 열어 주세요.'};
    document.head.append(script);
  }
  function reveal(){
    if(!['#phase','#selection'].includes(location.hash))return;
    panel.open=true;
    requestAnimationFrame(()=>panel.scrollIntoView({behavior:'instant'}));
  }
  panel.ontoggle=load;
  asset.onchange=choose;
  date.onchange=model.onchange=compare;
  cursor.oninput=draw;
  chart.onclick=e=>{cursor.value=Math.round(cursor.max*(e.clientX-chart.getBoundingClientRect().left-23)/(chart.clientWidth-46));draw()};
  new ResizeObserver(draw).observe(chart);
  window.addEventListener('hashchange',reveal);
  reveal();
  load();
})();
