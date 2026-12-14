(()=>{
  const panel=document.getElementById('conviction'), el=k=>document.getElementById('cv-'+k);
  const key=el('key'),period=el('period'),oil=el('oil'),event=el('case');
  const factors={
    accel:['기관 매수 지속·가속','앞뒤 10일 모두 기관 순매수이며 뒤 10일의 거래량 대비 순매수 비율이 더 높습니다.'],
    steady:['기관 매수 지속','앞뒤 10일의 기관 순매매 수량 합계가 각각 양수입니다.'],
    rising:['기관 매수 강도 증가','뒤 10일의 거래량 대비 기관 순매수 비율이 앞 10일보다 높습니다. 순매수로 돌아선 경우도 포함합니다.'],
    pension:['연기금 등 순매수','연기금 등의 20일 순매매 수량 합계가 양수입니다. 국민연금 외의 기관도 포함됩니다.'],
    trust:['투신 순매수','투신의 20일 순매매 수량 합계가 양수입니다.'],
    private:['사모 순매수','사모의 20일 순매매 수량 합계가 양수입니다.'],
    breadth:['두 주체 이상 순매수','연기금 등·투신·사모 중 둘 이상이 각각 20일간 순매수했습니다.'],
    absorb:['거래량 증가와 가격 방어','뒤 10일의 거래량 합이 앞 10일보다 많고 마지막 종가가 앞 10일 마지막 종가 이상입니다.'],
    relative:['업종 ETF 대비 강세','첫 급락 전 120거래일 동안 가장 비슷하게 움직인 업종 ETF보다 급락일부터 판단일까지 수익률이 높습니다. 공식 업종과 다를 수 있습니다.'],
    profit:['영업이익 개선','판단일 전 150일 이내 최근 정기보고서의 연결 영업이익이 전년 동기보다 증가했습니다. 사업보고서는 연간, 나머지는 3개월끼리 비교합니다.'],
    combo:['실적 개선과 매수 가속','전년 동기 대비 연결 영업이익 개선과 기관 매수 지속·가속을 모두 충족합니다.']
  };
  const pct=x=>(x>0?'+':'')+x.toFixed(1).replace('-','−')+'%';
  const rate=(n,t)=>(100*n/t).toFixed(1)+'%';
  const median=a=>{
    const s=a.slice().sort((x,y)=>x-y);
    return (s[Math.floor((s.length-1)/2)]+s[Math.floor(s.length/2)])/2;
  };
  const label=i=>i?'미충족':'충족';
  let cases=[];
  function group(rows,i){
    const n=rows.length;
    if(!n)return '<div>'+label(i)+' · 사례 없음</div>';
    const big=rows.filter(r=>r.big).length,loss=rows.filter(r=>r.r63<=-20).length;
    const bar=(title,v,cls)=>'<div class="cv-row"><span>'+title+'</span><b>'+v+'/'+n+' · '+rate(v,n)+'</b></div>'+
      '<div class="cv-track"><div class="'+cls+'" style="width:'+rate(v,n)+'"></div></div>';
    return '<div><h3>'+label(i)+' · '+n+'건</h3>'+bar('20% 이상 상승',big,'cv-gain')+
      bar('20% 이상 하락',loss,'cv-loss')+'<p>수익률 중앙값 <strong>'+pct(median(rows.map(r=>r.r63)))+'</strong></p></div>';
  }
  function risk(a,i){
    if(!a.length)return '';
    const down=a.filter(r=>r.low<0),back=down.filter(r=>r.recovery!==null);
    return '<p><b>'+label(i)+'</b> · 상승 '+a.filter(r=>r.r63>0).length+'/'+a.length+', 평균 '+pct(a.reduce((s,r)=>s+r.r63,0)/a.length)+
      ', 코스피 초과 '+a.filter(r=>r.r63>r.market).length+'건. 진입가 대비 최악 '+pct(Math.min(...a.map(r=>r.low)))+
      ', 고점 대비 최대 낙폭 '+pct(Math.min(...a.map(r=>r.mdd)))+'. 진입가를 밑돈 '+down.length+'건 중 '+back.length+
      '건이 구간 내 최저점 이후 진입가를 회복했습니다.'+(back.length?' 회복까지 중앙값은 '+median(back.map(r=>r.recovery))+'거래일입니다.':'')+'</p>';
  }
  function detail(){
    const r=cases[event.value];
    if(!r){el('detail').textContent='해당 사례가 없습니다.';return}
    const e=r.receipt?'<a target="_blank" rel="noopener" href="https://dart.fss.or.kr/dsaf001/main.do?rcpNo='+r.receipt+'">'+
      r.period+' 공시 ↗</a> · 영업이익 '+(r.profit?'개선':'미개선')+' (전년 동기 '+(Number(r.prev)/1e8).toFixed(1)+'억 → '+(Number(r.op)/1e8).toFixed(1)+'억 '+(r.currency==='KRW'?'원':'달러')+')':'실적 비교 불가';
    const sector=r.etf?convictionData.etfs[r.etf]+' ETF 대비 '+pct(r.strength)+'p · 과거 상관 '+r.corr.toFixed(2):'ETF 비교 불가';
    el('detail').innerHTML='<b>'+convictionData.names[r.code]+' · '+r.date+' 판단</b><p>첫 급락 '+r.origin+' · 수급 마감 '+r.through+
      '</p><p>기관 순매수 비율 '+pct(100*r.a/r.va)+' → '+pct(100*r.b/r.vb)+' (각 10일)</p><p>'+e+'</p><p>'+sector+
      '</p><p>'+r.start+' ~ '+r.end+' · 수익률 <b>'+pct(r.r63)+'</b> · 추가 하락 '+pct(r.low)+'</p>';
  }
  function render(){
    const k=key.value;
    const rows=convictionData.rows.filter(r=>(period.value==='all'||(period.value==='late')===(r.date>='2022'))&&
      (oil.value==='all'||r.oil===(oil.value==='yes')));
    const groups=[rows.filter(r=>r[k]===true),rows.filter(r=>r[k]===false)];
    el('rule').textContent=factors[k][1]+' 수급·거래량은 판단일 전날까지 사용했습니다.';
    el('table').innerHTML=groups.map(group).join('');
    el('risk').innerHTML=groups.map(risk).join('');
    const missing=rows.length-groups[0].length-groups[1].length;
    el('sample').textContent='선택한 '+rows.length+'건 중 자료 부족으로 '+missing+'건 제외 · 같은 시기의 여러 종목이 포함됩니다.';
    const w=convictionData.walk[k];
    el('walk').textContent='시기와 WTI를 나누기 전, 두 집단이 함께 있던 '+w.pairs+'일의 큰 상승 빈도 차이는 충족 쪽이 평균 '+
      pct(w.gap)+'p입니다. 2020년부터 매년 과거에 청산한 사례로 '+w.n+'건을 예측했습니다. 확률의 평균 제곱오차는 전체 빈도로 예측하면 '+
      w.base.toFixed(5)+', 조건을 나누면 '+w.model.toFixed(5)+'입니다. 낮을수록 좋습니다.';
    cases=groups[0].sort((a,b)=>a.r63-b.r63);
    event.replaceChildren(...cases.map((r,i)=>new Option(r.date+' · '+convictionData.names[r.code]+' '+pct(r.r63),i)));
    event.disabled=!cases.length;
    detail();
  }
  function load(){
    el('load').textContent='기관 수급과 실적을 불러오고 있습니다.';
    const s=document.createElement('script');
    s.src='conviction-data.js';
    s.onload=()=>{
      key.replaceChildren(...convictionData.keys.map(k=>new Option(factors[k][0],k)));
      key.onchange=oil.onchange=period.onchange=render;
      event.onchange=detail;
      render();
      el('body').hidden=false;
      el('load').hidden=true;
    };
    s.onerror=()=>{
      el('load').innerHTML='자료를 불러오지 못했습니다. <button type="button">다시 시도</button>';
      el('load').querySelector('button').onclick=load;
    };
    document.head.append(s);
  }
  const watcher=new IntersectionObserver(entries=>{
    if(entries.some(x=>x.isIntersecting)){watcher.disconnect();load()}
  },{rootMargin:'500px'});
  watcher.observe(panel);
})();
