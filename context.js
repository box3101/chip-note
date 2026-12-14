'use strict';
(()=>{
  const section=$('fundamentals'),stock=$('cx-stock'),earn=$('cx-earn'),sox=$('cx-sox');
  const plot=$('cx-plot'),picker=$('cx-case');
  const key=r=>r.code+'/'+r.origin;
  const prices=new Map(pressureData.rows.map(r=>[key(r),r]));
  const events=contextData.rows.map(r=>({...prices.get(key(r)),...r}));
  const group=r=>r.buy?'기관 순매수':'기관 0 이하';
  const median=a=>{
    const v=a.map(r=>r.r63).sort((x,y)=>x-y);
    return (v[Math.floor(v.length/2)]+v[Math.floor((v.length-1)/2)])/2;
  };
  let rows=[];
  function summary(buy){
    const a=rows.filter(r=>r.buy===buy);
    const count=fn=>a.length?a.filter(fn).length+'/'+a.length:'—';
    return '<tr><th scope="row">'+group({buy})+'</th><td>'+count(r=>r.r63>0)+'</td><td>'+
      (a.length?pct(median(a),2):'—')+'</td><td>'+count(r=>r.r63>r.market)+'</td></tr>';
  }
  function draw(){
    const w=plot.clientWidth;
    if(!section.open||!w||!rows.length)return;
    const dx=(w-48)/rows.length,x=i=>42+(i+.5)*dx,y=v=>76-v;
    let g='';
    for(const v of [50,0,-50]){
      g+=txt(36,y(v)+3,pct(v,0),'end')+line(42,y(v),w-6,y(v),v?'#e1e8f1':'#91a3b7');
    }
    const width=Math.min(34,dx*.72);
    rows.forEach((r,i)=>{
      if(r.origin===picker.value)g+=rect(x(i)-width*.65,7,width*1.3,130,'#dfe8f6',3);
      g+=rect(x(i)-width/2,y(Math.max(0,r.r63)),width,Math.max(1,Math.abs(r.r63)),r.buy?'#08776d':'#788da9',2);
      if(i===0||i===rows.length-1||i%Math.ceil(45/dx)===0&&x(rows.length-1)-x(i)>43)
        g+=txt(x(i),153,r.origin.slice(2,7).replace('-','.'));
    });
    plot.innerHTML=svg(w,158,g);
  }
  function select(){
    const r=rows[picker.selectedIndex];
    if(!r){
      for(const id of ['cx-report','cx-detail','cx-later','cx-plot'])$(id).replaceChildren();
      return;
    }
    const q=r.report,d=sox.value.endsWith('21')?21:63;
    $('cx-report').innerHTML='<strong>'+r.date+' 판단</strong> · <a href="'+q.source+'">'+q.release+' 발표 ↗</a> · '+
      q.quarter+' '+(q.consolidated?'연결':'본사')+' 영업이익 '+nf(Math.round(q.opBillion*10))+'억 원으로 전분기보다 '+
      (q.improved?'개선':'악화')+(q.dram===null?'':', D램 평균판매가 '+pct(q.dram,0))+
      '. 미국 '+r.sox[0].date+' 종가 기준 SOX '+d+'거래일 '+pct(r.sox[d].change)+'.';
    $('cx-detail').innerHTML='<strong>'+group(r)+' · '+pct(r.r63,2)+'</strong> ('+r.start+' ~ '+r.end+
      '). 판단일 주가는 급락일 대비 '+pct(delta(r.close[11],r.close[0]))+
      ', 진입 후 최저 '+pct(r.low)+', 최대 낙폭 '+pct(r.mdd)+', 같은 기간 코스피 '+pct(r.market)+'.';
    const next=r.code==='000660'&&contextData.followup[q.quarter];
    $('cx-later').innerHTML=next?'<strong>사후 확인</strong> · <a href="'+next.source+'">'+next.release+
      ' 발표 ↗</a>에서 다음 분기 D램 평균판매가는 '+(next.dram===0?'보합':pct(next.dram,0))+
      '이었어요. 이 값은 판단에 쓰지 않았어요.':'';
    draw();
  }
  function update(){
    const sk=stock.value==='000660',{base:v,walk:w}=contextData.results[stock.value];
    $('cx-walk').innerHTML='<strong>종목 전체 · 2011년 이후 매년 과거 자료로 방향 예측</strong> · '+w.n+
      '건 중 항상 상승은 '+w.always+'건, 기관만 쓰면 '+w.flow[0]+'건, 기관·실적·SOX를 합치면 '+w.combined[0]+
      '건 맞혔어요. 세 조건이 같은 과거 사례가 3건 미만인 '+w.combined[1]+'건은 종목 전체 과거 상승 비율을 썼어요. 이미 살펴본 자료로 다시 검증한 결과예요.';
    earn.querySelector('[value="dram"]').disabled=!sk;
    if(!sk&&earn.value==='dram')earn.value='all';
    $('cx-result').innerHTML='<strong>전체 표본에서 상승 비율 차이 '+pct(v.gap)+'p</strong> · 영업이익 방향과 미국 반도체지수(SOX) 63일 방향이 같은 사례 중 양쪽을 비교할 수 있는 '+v.n+
      '건을 가중 평균했어요. '+(sk?'순매수 10건 중 9건은 판단일에 이미 급락일 종가를 회복했어요.':'기관 순매수의 뚜렷한 우위는 확인되지 않았어요.');
    const e=earn.value,s=sox.value;
    rows=events.filter(r=>r.code===stock.value&&
      (e==='all'||(e==='dram'?r.report.dram<0:r.report.improved===(e==='up')))&&
      (s==='all'||(r.sox[s.slice(-2)].change>0)===s.startsWith('up')));
    $('cx-table').innerHTML='<table><thead><tr><th>기관 합계</th><th>상승</th><th>중앙값</th><th>코스피 초과</th></tr></thead><tbody>'+
      summary(true)+summary(false)+'</tbody></table>';
    $('cx-note').textContent=rows.length?
      (e==='dram'&&s==='all'?'다음 분기 D램 가격이 오른 사례는 순매수 0/3건, 그 외 4/7건이었어요. ':'')+
      '급락일 순 63일 수익률 · 초록은 순매수, 회청색은 그 외예요. 막대를 눌러 사례를 확인하세요.':'해당 조건의 사례가 없어요.';
    picker.replaceChildren(...rows.map(r=>new Option(r.origin+' · '+group(r)+' · '+pct(r.r63),r.origin)));
    picker.disabled=plot.hidden=!rows.length;
    if(rows.length)picker.value=rows.reduce((a,b)=>a.r63<b.r63?a:b).origin;
    select();
  }
  plot.onclick=e=>{
    const i=Math.floor((e.clientX-plot.getBoundingClientRect().left-42)*rows.length/(plot.clientWidth-48));
    if(rows[i]){picker.selectedIndex=i;select()}
  };
  for(const el of [stock,earn,sox])el.onchange=update;
  picker.onchange=select;
  section.ontoggle=draw;
  new ResizeObserver(draw).observe(plot);
  function reveal(){
    if(location.hash!=='#fundamentals')return;
    section.open=true;
    requestAnimationFrame(()=>section.scrollIntoView({behavior:'instant'}));
  }
  update();
  reveal();
  window.addEventListener('hashchange',reveal);
})();
