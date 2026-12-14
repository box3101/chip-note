(() => {
  const panel=document.getElementById('four');
  const el=id=>document.getElementById('fw-'+id);
  const stock=el('stock'), era=el('era'), filter=el('filter'), event=el('event');
  const pct=x=>(x<0?'−':x>0?'+':'')+Math.abs(x).toFixed(2)+'%';
  const median=a=>{
    const b=a.slice().sort((x,y)=>x-y);
    return (b[Math.floor(b.length/2)]+b[Math.floor((b.length-1)/2)])/2;
  };
  const checks={
    buy:r=>r.buy, post:r=>r.post>0, persist:r=>r.a>0&&r.b>0,
    both:r=>r.detail?r.detail[0]>0&&r.detail[1]>0:r.actors[0]&&r.actors[1],
    pinch:r=>r.buy&&r.pinch, good:r=>r.buy&&r.good, turn:r=>r.buy&&r.turn, all:r=>r.all
  };
  const notes={
    buy:'20거래일에 급락 당일과 그 이전 수급이 포함될 수 있어요.',
    post:'급락 다음 날부터 판단 전날까지만 합산했어요.',
    persist:'앞 10일과 뒤 10일의 기관 순매매 합계가 각각 양수인 경우예요.',
    both:'사후 비교예요. 세부 수급이 있는 하이닉스 9건과 추가 종목만 비교할 수 있어요.',
    pinch:'급락일부터 판단일까지 8일 ADX 추정선의 하락 전환을 확인했어요.',
    good:'이전 15년 같은 월일을 기준으로 코스피 63거래일 수익률 중앙값이 양수였어요.',
    turn:'판단 주 종가가 직전 두 주 종가를 모두 넘었어요.',
    all:'기관 순매수, 추정선 전환, 계절성, 2주 종가 돌파를 모두 요구해요. 발생 순서는 따지지 않았어요.'
  };
  const periods={
    all:()=>true, shared:r=>r.origin>='2017'&&r.end<='2026-08-21',
    early:r=>r.end<'2022', late:r=>r.date>='2022'
  };
  let data,loading=false,hits=[];
  function describe(){
    const r=hits[event.selectedIndex], out=el('path');
    out.replaceChildren();
    if(!r)return;
    const line=text=>{const p=document.createElement('p');p.textContent=text;out.append(p)};
    line(r.origin+' 급락 → '+r.date+' 판단 → '+r.start+' 진입 → '+r.end+' 청산');
    line('판단 전까지 주가 변화 '+pct(r.bounce)+' · 보유 수익률 '+pct(r.r63)+' · 코스피 '+pct(r.market)+' · 진입 후 최저 '+pct(r.low));
    line('20일 기관 '+(r.a+r.b).toLocaleString('ko-KR')+'주 · 급락 후 '+r.days+'일 기관 '+r.post.toLocaleString('ko-KR')+'주 · 전환 '+(r.pinch||'없음')+' · 계절성 '+pct(median(r.season))+' · 2주 돌파 '+(r.turn?'충족':'미충족'));
    if(r.detail)line(['연기금 등','투신','사모'].map((v,i)=>v+' '+r.detail[i].toLocaleString('ko-KR')+'주').join(' · ')+(r.diff.length?' · 두 출처의 기관 합계가 17,587주 다르지만 모두 순매도예요.':''));
    if(r.exit)line('직전 20일 최저 종가를 이탈하고 다음 시가에 청산했다면 '+r.exit[1]+' 기준 '+pct(r.exit[2])+'예요.');
    const pair=r.code==='000660'&&data.pairs.find(x=>x.date===r.date);
    if(pair){
      const matches=['yes','no'].filter(k=>pair[k]?.close).map(k=>(k==='yes'?'기관 순매수':'기관 0 이하')+' '+pair[k].date+' 판단 '+pct(pair[k].r63));
      if(matches.length)line('주가와 코스피 흐름이 비슷했던 하이닉스의 과거 일반 주에서 얻은 수익률도 비교해 보세요. '+matches.join(' · '));
    }
  }
  function update(){
    const key=filter.value, pass=checks[key];
    const available=r=>key!=='both'||!r.core||r.detail;
    const pool=data.rows.filter(r=>periods[era.value](r)&&available(r));
    const extra=pool.filter(r=>!r.core);
    const rows=pool.filter(r=>stock.value==='extra'?!r.core:stock.value==='other'?r.core&&r.code!=='000660':r.code===stock.value);
    hits=rows.filter(pass).sort((a,b)=>a.r63-b.r63);
    const rest=rows.filter(r=>!pass(r));
    const rises=g=>g.filter(r=>r.r63>0).length;
    const span=era.value==='all'?'기존 8종목은 2005~2026년, 추가 191종목은 2017~2026년 자료예요. ':'';
    el('info').textContent=notes[key]+' '+span+(rows.length?rows.length+'건을 비교했어요.':'이 범위에는 비교 가능한 사례가 없어요.');
    const row=(label,g)=>'<tr><th scope="row">'+label+'</th>'+(g.length?
      '<td>'+rises(g)+'/'+g.length+'</td><td>'+pct(median(g.map(r=>r.r63)))+'</td><td>'+g.filter(r=>r.r63>r.market).length+'/'+g.length+'</td>':'<td colspan="3">자료 없음</td>')+'</tr>';
    el('table').innerHTML='<table><thead><tr><th>조건</th><th>상승</th><th>중앙값</th><th>코스피 초과</th></tr></thead><tbody>'+row('충족',hits)+row('미충족',rest)+row('전체',rows)+'</tbody></table>';
    const bar=(label,g)=>{
      if(!g.length)return '';
      const rate=100*rises(g)/g.length;
      return '<div><span>'+label+'</span><i><b style="width:'+rate+'%"></b></i><strong>'+rate.toFixed(1)+'%</strong></div>';
    };
    el('bars').innerHTML=rows.length?bar('충족 시 상승',hits)+bar('미충족 시 상승',rest)+
      (stock.value==='extra'?bar('하이닉스 충족',pool.filter(r=>r.code==='000660'&&pass(r))):bar('191종목 충족',extra.filter(pass))):'';
    const exits=hits.filter(r=>r.exit);
    el('risk').textContent=hits.length?'충족 사례 중 최악의 최대 낙폭은 '+pct(Math.min(...hits.map(r=>r.mdd)))+'였어요. 직전 20일 최저 종가 이탈 후 다음 시가에 청산할 수 있었던 '+exits.length+'건 중 '+exits.filter(r=>r.exit[2]>r.r63).length+'건은 만기까지 보유하는 것보다 유리했어요.':'';
    event.replaceChildren(...hits.map(r=>new Option(r.date+' · '+data.names[r.code]+' · '+pct(r.r63),r.code+'/'+r.date)));
    event.disabled=!hits.length;
    if(!hits.length)event.add(new Option('해당 사례 없음'));
    describe();
  }
  function load(){
    if(!panel.open||loading||data)return;
    loading=true;
    el('info').textContent='과거 급락 사례를 불러오는 중입니다.';
    const s=document.createElement('script');
    s.src='four-data.js';
    s.onload=()=>{
      data=fourData;
      stock.onchange=era.onchange=filter.onchange=update;
      event.onchange=describe;
      update();
    };
    s.onerror=()=>{loading=false;el('info').textContent='자료를 불러오지 못했어요. 닫았다가 다시 열어 주세요.'};
    document.head.append(s);
  }
  function reveal(){
    if(location.hash!=='#four')return;
    panel.open=true;
    requestAnimationFrame(()=>panel.scrollIntoView({behavior:'instant'}));
  }
  panel.ontoggle=load;
  reveal();
  load();
  window.addEventListener('hashchange',reveal);
})();
