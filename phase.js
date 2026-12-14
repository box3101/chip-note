(() => {
  const panel=document.getElementById('phase'),el=k=>document.getElementById('ph-'+k);
  const asset=el('asset'),date=el('date'),model=el('model'),cursor=el('cursor'),chart=el('chart');
  const labels={phase:'종목별 합성파',lag:'선택 변위',calendar:'달력 평균',blend:'혼합선'};
  const sign=x=>(x>0?'+':x<0?'−':'')+Math.abs(x).toFixed(2);
  let data,loading=false,series=[],row;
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
    };
    script.onerror=()=>{loading=false;el('loading').textContent='자료를 불러오지 못했습니다. 닫았다가 다시 열어 주세요.'};
    document.head.append(script);
  }
  function reveal(){
    if(location.hash!=='#phase')return;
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
