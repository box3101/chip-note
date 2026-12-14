(()=>{
  const el=id=>document.getElementById('of-'+id);
  const panel=document.getElementById('oil-flow');
  const stock=el('stock'),buy=el('buy'),filter=el('filter'),lag=el('lag');
  const pct=x=>(x>0?'+':'')+x.toFixed(1).replace('-','−')+'%';
  const rate=(x,n)=>(100*x/n).toFixed(1)+'%';
  const rules={
    oil:'최근 13주 안에 WTI 저점을 확인했습니다. 앞 8주보다 낮고 뒤 2주 동안 깨지지 않은 가격을 저점 후보로 봅니다.',
    macro:'WTI 현물·미국 10년물 금리·금 선물 중 둘 이상이 4주 전보다 낮습니다.',
    turn:'판단 주 종가가 직전 두 주 종가를 모두 넘어섰습니다.',
    combo:'최근 13주 내 WTI 저점 확인, 거시 변수 둘 이상 하락, 직전 두 주 종가 돌파를 모두 충족합니다.'
  };
  const title=i=>i?'추가 조건 미충족':'추가 조건 충족';
  function card(s,i){
    const top='<h3>'+title(i)+'</h3>';
    if(!s.n)return '<div>'+top+'<b>사례 없음</b></div>';
    return '<div>'+top+'<b>'+s.up+'/'+s.n+' 상승</b><p>'+rate(s.up,s.n)+'</p>'+
      '<div class="of-bar"><span style="width:'+rate(s.up,s.n)+'"></span></div>'+
      '<p>평균 '+pct(s.mean)+' · 중앙값 '+pct(s.median)+'</p><p>코스피 초과 '+s.beat+'/'+s.n+
      ' ('+rate(s.beat,s.n)+')</p></div>';
  }
  function risk(s,i){
    if(!s.n)return '';
    return '<p><strong>'+title(i)+'</strong> · 진입가 대비 최악 '+pct(s.worst)+', 고점 대비 최대 낙폭 '+pct(s.mdd)+
      '. 진입가를 밑돈 '+s.below+'건 중 '+s.recovered+'건이 최저점 이후 진입가를 회복했습니다.'+
      (s.recovered?' 회복까지 중앙값은 '+s.days+'거래일입니다.':'')+'</p>';
  }
  function refresh(){
    const group=oilFlowData.delays[lag.value][stock.value],key=filter.value;
    const {parts,walk}=group.results[key],pair=parts[buy.value];
    const outside=!group.cases;
    el('rule').textContent=(outside?'2017년~2026년 8월 · ':'2005년~2026년 12월 · ')+rules[key];
    el('rows').innerHTML=pair.map(card).join('');
    el('risk').innerHTML=pair.map(risk).join('');
    el('cases').hidden=outside;
    el('events').replaceChildren();
    if(outside){
      const late=group.late[key][buy.value];
      const ratio=s=>s.n?s.up+'/'+s.n:'사례 없음';
      let note='2022년 이후 상승은 충족 '+ratio(late[0])+', 미충족 '+ratio(late[1])+'입니다.';
      if(key==='oil' && buy.value==='0' && lag.value==='0'){
        const [a,b]=oilFlowData.matched;
        note+=' 충족 시 같은 기간 코스피 평균은 '+pct(a.index)+'입니다. 같은 판단일의 기관 순매수 종목과 나머지 종목 간 평균 수익률 차이는 WTI 저점 확인 시 +'+a.r63.toFixed(2)+'%p, 미확인 시 '+b.r63.toFixed(2)+'%p입니다.';
      }
      el('note').textContent=note;
    }else{
      el('note').textContent='진입 이후의 상승과 같은 기간 코스피 수익률 초과를 따로 셌습니다.';
      const rows=window.FLOW_STUDY.find(a=>a.code===group.code).rows;
      el('events').innerHTML=group.cases.map((c,i)=>{
        const r=rows[i];
        if(r.buy!==(buy.value==='0'))return '';
        const match=key==='turn'?r.turn:c[key];
        return '<tr><th scope="row">'+c.date+'<br><small>'+(c.bottom||'미확인')+'</small></th><td>'+
          c.down.map(v=>v?'↓':'–').join(' ')+'<br><small>'+(r.turn?'돌파':'미돌파')+'</small></td>'+
          '<td>'+pct(r.r63)+'<br><small>'+pct(r.low)+'</small></td><td>'+(match?'충족':'미충족')+'</td></tr>';
      }).join('');
    }
    el('walk').textContent=(outside?'2020년':'2011년')+'부터 기관 순매수와 미충족을 합친 '+walk.n+'건에서 매번 상승은 '+walk.up+
      '건, 기관만 보면 '+walk.base+'건, 추가 조건을 함께 보면 '+walk.hit+'건 맞혔습니다. 예측이 바뀐 사례는 '+walk.changed+
      '건입니다. 매년 이전 연말까지 끝난 같은 조합에서 절반 이상 올랐으면 상승으로 봤습니다. 5건 미만이라 기관 판단을 유지한 경우는 '+walk.fallback+'건입니다.';
  }
  function load(){
    el('load').textContent='시장 조건과 수급을 대조하고 있습니다.';
    const s=document.createElement('script');
    s.src='oil-flow-data.js';
    s.onload=()=>{
      stock.replaceChildren(...oilFlowData.delays[0].map((g,i)=>new Option(g.name,i)));
      stock.onchange=buy.onchange=filter.onchange=lag.onchange=refresh;
      refresh();
      el('body').hidden=false;
      el('load').hidden=true;
    };
    s.onerror=()=>{
      el('load').innerHTML='자료를 불러오지 못했습니다. <button type="button">다시 시도</button>';
      el('load').querySelector('button').onclick=load;
    };
    document.head.append(s);
  }
  const observer=new IntersectionObserver(entries=>{
    if(entries.some(x=>x.isIntersecting)){observer.disconnect();load()}
  },{rootMargin:'500px'});
  observer.observe(panel);
})();
