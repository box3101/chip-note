(() => {
  const el=id=>document.getElementById('mem-'+id);
  const panel=document.getElementById('memory');
  const stock=el('stock'), filter=el('filter'), event=el('event');
  const pct=x=>(x<0?'−':x>0?'+':'')+Math.abs(x).toFixed(2)+'%';
  const median=a=>{
    const b=a.slice().sort((x,y)=>x-y);
    return (b[Math.floor(b.length/2)]+b[Math.floor((b.length-1)/2)])/2;
  };
  const cell=s=>s.n?s.up+'/'+s.n+' <span>'+pct(s.median)+'</span>':'—';
  const table=(head,body)=>'<table><thead><tr>'+head.map(h=>'<th scope="col">'+h+'</th>').join('')+
    '</tr></thead><tbody>'+body.map(([label,...values])=>'<tr><th scope="row">'+label+'</th>'+
      values.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</tbody></table>';
  const flags={
    strong:r=>r.strong,stock:r=>r.inv&&r.inv[1].stock<r.inv[0].stock,lighter:r=>r.lighter,
    dram:r=>r.asp&&r.asp[1].dram<0&&r.asp[1].dram>r.asp[0].dram,
    nand:r=>r.asp&&r.asp[1].nand>0
  };
  let cases=[];
  function inspect(){
    const r=cases[event.selectedIndex];
    const out=el('path');
    out.replaceChildren();
    const line=t=>{const p=document.createElement('p');p.textContent=t;out.append(p)};
    const [start,,end]=r.us;
    const t=r.stages[10];
    line('급락 전 미국 63거래일 · '+start.date+' ~ '+end.date);
    line('마이크론 '+pct(start.muRet)+' · SOX '+pct(start.soxRet));
    if(r.inv){
      const [a,b]=r.inv;
      line('마이크론 재고 '+a.stock.toLocaleString('ko-KR')+' → '+b.stock.toLocaleString('ko-KR')+'백만 달러 · 최근 미국 제출일 '+b.filed);
    }else line('비교할 마이크론 재고 공시가 부족합니다.');
    if(r.asp){
      const [a,b]=r.asp;
      line('하이닉스 판매가 변화율 '+a.quarter+' → '+b.quarter+' · 발표 '+b.release);
      line('D램 '+pct(a.dram)+' → '+pct(b.dram)+' · 낸드 '+pct(a.nand)+' → '+pct(b.nand));
    }else if(r.code==='000660')line('두 분기 연속 확인된 판매가 수치가 없습니다.');
    line('첫 10일 기관 '+t.qty.toLocaleString('ko-KR')+'주 · '+t.through+'까지 집계 → '+t.start+' 진입');
    line('63일 수익률 '+pct(t.r63)+' · 70일 수익률 '+(t.sensitivity.fixed==null?'미완료':pct(t.sensitivity.fixed)));
    line('청산일을 '+r.end+'로 맞추면 12일째 진입 '+pct(t.same)+' ('+t.length+'거래일), 4주 뒤 진입 '+pct(r.r63)+' (63거래일)입니다.');
    line('12일째 진입해 같은 날 청산하는 동안 진입가 대비 최저 '+pct(t.sameRisk.low)+' · 최대 낙폭 '+pct(t.sameRisk.mdd));
  }
  function compare(){
    const pass=flags[filter.value], known=cases.filter(x=>pass(x)!=null);
    const summary=(title,g)=>[title,g.length?g.filter(x=>x.buy).length+'/'+g.length:'—',
      cell({up:g.filter(x=>x.up).length,n:g.length,median:median(g.map(x=>x.r63))})];
    el('summary').innerHTML=table(['업황 조건','4주 뒤 순매수','이후 63일 상승'],[
      summary('충족',known.filter(pass)),summary('미충족',known.filter(x=>!pass(x)))]);
    el('note').textContent='급락일보다 앞선 미국 종가와 당시 공개된 분기 자료를 사용했습니다. 미국 주가는 63거래일, 재고와 판매가는 전분기 대비입니다. 자료가 없는 '+(cases.length-known.length)+'건은 제외했어요.';
    event.replaceChildren(...cases.map(r=>new Option(r.origin+' · '+(pass(r)==null?'미확인':pass(r)?'충족':'미충족'),r.origin)));
    event.value=known.filter(pass).at(-1)?.origin||cases.at(-1).origin;
    inspect();
  }
  function update(){
    const t=memoryData.timing[stock.value];
    el('table').innerHTML=table(['수급 구간','순매수','0 이하'],[0,1,5,10].map(n=>
      [n?'첫 '+n+'일':'급락 전 20일',cell(t[n].yes),cell(t[n].no)]));
    const g=t[10].yes;
    el('risk').textContent='급락 전 20일은 급락일 다음 시가로 진입했고 자료 부족 등으로 '+t[0].omit+'건을 제외했어요. 첫 10일 순매수 후 63일 보유 시 최악의 최대 낙폭은 '+pct(g.worst)+'였어요.';
    el('exit').innerHTML=[['63일 고정',g],['70일 고정',g.sensitivity.fixed],['기준 5일 전',g.sensitivity.before],
      ['기준일',g.sensitivity.same],['기준 5일 후',g.sensitivity.after]].map(([name,m])=>
      '<div><span>'+name+'</span><i><b style="width:'+100*m.up/m.n+'%"></b></i><strong>'+m.up+'/'+m.n+'</strong><strong>'+pct(m.median)+'</strong></div>').join('');
    el('caution').textContent='막대는 상승 비율, 오른쪽은 수익률 중앙값입니다. 기준일은 급락 4주 뒤 진입한 경우의 63번째 거래일이에요. 70일과 앞뒤 5일은 결과를 본 뒤 추가로 비교했어요. 매수 신호로 채택하지 않았습니다.';
    cases=memoryData.rows.filter(r=>r.code===stock.value);
    el('sector').hidden=!cases.length;
    if(!cases.length)return;
    for(const key of ['dram','nand'])filter.querySelector('[value="'+key+'"]').disabled=stock.value!=='000660';
    if(filter.selectedOptions[0].disabled)filter.value='strong';
    compare();
  }
  function reveal(){
    if(location.hash!=='#memory')return;
    panel.open=true;
    requestAnimationFrame(()=>panel.scrollIntoView({behavior:'instant'}));
  }
  event.onchange=inspect;
  filter.onchange=compare;
  stock.onchange=update;
  update();
  reveal();
  window.addEventListener('hashchange',reveal);
})();
