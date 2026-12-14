(()=>{
  const el=k=>document.getElementById('wl-'+k),panel=document.getElementById('watch');
  const field=el('field'),flow=el('flow'),period=el('period'),event=el('case'),month=el('month');
  const fields={
    pick:'직전 달 명단에 든 종목과 실적을 비교할 수 있었지만 들지 못한 종목을 비교합니다.',
    deep:'명단 편입 중 첫 급락일 종가가 최근 252거래일 최고 종가보다 20% 이상 낮은 경우입니다.',
    trend:'명단 편입 중 첫 급락일의 200일 이동평균이 20거래일 전보다 높은 경우입니다.',
    cool:'명단 편입 중 월말 주가의 252거래일 등락률이 최신 분기 매출의 전년 동기 성장률 이하인 경우입니다.',
    turn:'명단 편입 중 급락 4주 뒤 주간 종가가 앞선 두 주 종가를 모두 넘어선 경우입니다.'
  };
  const pct=x=>(x>0?'+':'')+x.toFixed(1).replace('-','−')+'%';
  const rate=(n,t)=>(100*n/t).toFixed(1)+'%';
  const avg=a=>a.reduce((s,x)=>s+x,0)/a.length;
  const median=a=>{
    const s=[...a].sort((x,y)=>x-y);
    return (s[Math.floor((s.length-1)/2)]+s[Math.floor(s.length/2)])/2;
  };
  const label=i=>field.value==='pick'?(i?'비편입':'명단 편입'):(i?'미충족':'충족');
  let data,cases;
  function table(){
    const m=data.months[month.value];
    el('count').textContent='비교 가능 '+m.known+'곳 · 실적 요건 충족 '+m.qualified+'곳 · 편입 '+m.list.length+'곳';
    const rows=m.list.map(r=>'<tr><td><a href="https://dart.fss.or.kr/dsaf001/main.do?rcpNo='+r.receipt+'" target="_blank" rel="noopener">'+
      r.rank+'. '+data.names[r.code]+'</a><span>'+r.period+'</span></td><td>'+pct(r.g1)+'</td><td>'+pct(r.g2)+'</td><td>'+r.margin.toFixed(1)+'%</td></tr>');
    el('list').innerHTML='<table><thead><tr><th>종목<br>최신 분기</th><th>이전 분기<br>매출 성장</th><th>최신 분기<br>매출 성장</th><th>최신<br>영업이익률</th></tr></thead><tbody>'+rows.join('')+'</tbody></table>';
    el('list').scrollTop=0;
  }
  function card(a,i){
    const title='<h3>'+label(i)+'</h3>';
    if(!a.length)return '<div>'+title+'사례 없음</div>';
    const big=a.filter(x=>x.big).length,n=a.length,share=rate(big,n);
    const values=a.map(x=>x.r63);
    return '<div>'+title+'<div class="cv-row"><span>20% 이상 상승</span><b>'+big+'/'+n+'</b></div><strong>'+share+'</strong>'+
      '<div class="cv-track"><div class="cv-gain" style="width:'+share+'"></div></div>'+
      '<p>평균 '+pct(avg(values))+'</p><p>중앙값 '+pct(median(values))+'</p><p>20% 이상 하락 '+a.filter(x=>x.r63<=-20).length+'/'+n+'</p></div>';
  }
  function exits(a,i){
    if(!a.length)return '';
    const out=a.filter(x=>x.stop);
    return '<p><b>'+label(i)+'</b> · '+out.length+'/'+a.length+'건을 일찍 팔았습니다. 전체 평균은 '+pct(avg(a.map(x=>x.cash)))+
      ', 중앙값은 '+pct(median(a.map(x=>x.cash)))+'입니다. 20% 이상 하락한 건수는 '+a.filter(x=>x.cash<=-20).length+'건입니다. 끝까지 보유하면 20% 이상 올랐을 '+out.filter(x=>x.big).length+'건도 일찍 팔았습니다.</p>';
  }
  function risk(a,i){
    if(!a.length)return '';
    const down=a.filter(x=>x.low<0),back=down.filter(x=>x.recovery!==null);
    return '<p><b>'+label(i)+'</b> · 상승 '+a.filter(x=>x.r63>0).length+'/'+a.length+', 코스피 초과 '+a.filter(x=>x.r63>x.market).length+
      '건. 진입가 대비 최악 '+pct(Math.min(...a.map(x=>x.low)))+', 고점 대비 최대 낙폭 '+pct(Math.min(...a.map(x=>x.mdd)))+
      '. 진입가를 밑돈 '+down.length+'건 중 '+back.length+'건이 최저점 이후 회복했습니다.'+
      (back.length?' 회복까지 중앙값은 '+median(back.map(x=>x.recovery))+'거래일입니다.':'')+'</p>';
  }
  function detail(){
    const r=cases[event.value];
    if(!r){el('detail').textContent='선택한 조건에서 사례가 없습니다.';return}
    const m=data.months[r.month];
    el('detail').innerHTML='<b>'+data.names[r.code]+' · '+m.date+' 명단 '+r.rank+'위</b><p>첫 급락 '+r.origin+' · 판단 '+r.date+
      '</p><p>'+r.start+' ~ '+r.end+' · 63일 수익률 '+pct(r.r63)+' · 최저 '+pct(r.low)+'</p><p>'+
      (r.stop?r.trigger+' 하락 확인 → '+r.exit+' 시가 청산 '+pct(r.cash):'조기 청산 조건 미발생')+
      '</p><button type="button">이때의 전체 명단 보기 ↓</button>';
    el('detail').querySelector('button').onclick=()=>{
      month.value=r.month;
      table();
      month.focus({preventScroll:true});
      month.scrollIntoView({block:'center'});
    };
  }
  function render(){
    const k=field.value;
    el('rule').textContent=fields[k]+' 4주 뒤 판단일의 다음 거래일 시가부터 63번째 거래일 종가까지 측정했습니다.';
    const rows=data.rows.filter(r=>(flow.value==='all'||r.buy===(flow.value==='buy'))&&
      (period.value==='all'||(period.value==='late')===(r.date>='2022'))&&(k==='pick'||r.pick));
    const groups=[true,false].map(flag=>rows.filter(r=>r[k]===flag));
    el('results').innerHTML=groups.map(card).join('');
    const unknown=rows.filter(r=>r[k]==null);
    el('base').textContent='대상 '+rows.length+'건 중 비교 불가 '+unknown.length+'건은 제외했습니다.'+
      (unknown.length?' 제외한 사례 중 '+unknown.filter(x=>x.big).length+'건이 20% 이상 올랐습니다.':'');
    el('risk').innerHTML=groups.map(risk).join('');
    el('stop').innerHTML='<p>진입가보다 10% 이상 낮은 첫 종가를 확인한 뒤 다음 거래일 시가에 팔고 남은 기간은 현금으로 봤습니다. 실제 손실은 10%를 넘을 수 있습니다.</p>'+groups.map(exits).join('');
    cases=groups[0].sort((a,b)=>a.r63-b.r63);
    event.replaceChildren(...cases.map((r,i)=>new Option(r.date+' · '+data.names[r.code]+' '+pct(r.r63),i)));
    event.disabled=!cases.length;
    detail();
  }
  function load(){
    el('load').textContent='월별 명단과 급락 사례를 불러오고 있습니다.';
    const script=document.createElement('script');
    script.src='watch-data.js';
    script.onload=()=>{
      data=watchData;
      month.replaceChildren(...data.months.map((m,i)=>new Option(m.date+' · '+m.list.length+'종목',i)).reverse());
      field.onchange=flow.onchange=period.onchange=render;
      event.onchange=detail;
      month.onchange=table;
      render();
      table();
      el('body').hidden=false;
      el('load').hidden=true;
    };
    script.onerror=()=>{
      el('load').innerHTML='명단을 불러오지 못했습니다. <button type="button">다시 시도</button>';
      el('load').querySelector('button').onclick=load;
    };
    document.head.append(script);
  }
  const observer=new IntersectionObserver(entries=>{
    if(entries.some(e=>e.isIntersecting)){observer.disconnect();load()}
  },{rootMargin:'400px'});
  observer.observe(panel);
})();
