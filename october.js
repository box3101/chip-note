(function(){
  const el=id=>document.getElementById('ib-'+id);
  const rows=octoberData.rows,fmt=n=>(n>0?'+':'')+n.toFixed(2)+'%';
  for(const r of [...rows].reverse())el('year').add(new Option(r.year+'년',r.year));
  el('year').value='2021';
  let row,trade;
  function draw(){
    const w=el('plot').clientWidth;
    if(!row||!w)return;
    const i=+el('pos').value,values=row.actual.concat(row.prior||[]);
    const hi=Math.ceil(Math.max(...values)/4)*4,lo=Math.floor(Math.min(...values)/4)*4;
    const x=f=>41+f*(w-54),y=v=>16+172*(hi-v)/(hi-lo||1);
    const at=j=>x((j+1)/row.dates.length);
    const curve=(a,style)=>'<polyline fill="none" stroke-width="2.3" '+style+' points="'+a.map((v,j)=>x(j/(a.length-1))+','+y(v)).join(' ')+'"/>';
    let svg='';
    if(trade){
      const a=at(row.dates.indexOf(trade.entry)-1);
      const b=at(row.dates.indexOf(trade.exit)-(trade.invalid?1:0));
      svg+='<rect x="'+a+'" y="16" width="'+(b-a)+'" height="172" fill="#ddf4ea"/>';
    }
    for(let k=0;k<=4;k++){
      const v=lo+k*(hi-lo)/4;
      svg+='<path d="M41 '+y(v)+'H'+(w-13)+'" stroke="'+(v?'#d7e2ed':'#73859b')+'"/><text x="35" y="'+(y(v)+4)+'" text-anchor="end">'+v+'%</text>';
    }
    for(const m of ['10','11','12']){
      const j=row.dates.findIndex(d=>d.slice(5,7)===m);
      svg+='<text x="'+at(j)+'" y="209" text-anchor="middle">'+row.dates[j].slice(5)+'</text>';
    }
    if(row.prior)svg+=curve(row.prior,'stroke="#c65117" stroke-dasharray="5 4"');
    svg+=curve(row.actual,'stroke="#2257c4"');
    svg+='<path d="M'+at(i)+' 12V190" stroke="#53688b" stroke-dasharray="3 3"/><circle cx="'+at(i)+'" cy="'+y(row.actual[i+1])+'" r="4" fill="#2257c4"/>';
    el('plot').innerHTML='<svg viewBox="0 0 '+w+' 220" aria-hidden="true">'+svg+'</svg>';
    el('value').textContent=row.dates[i]+' · IBM '+fmt(row.actual[i+1]);
    const [flow,turn,mf,adx]=row.events[i];
    el('flags').textContent='최근 20거래일 · 자금 흐름 기준 '+(flow?'충족':'미충족')+' · Pinch/Paunch 전환 '+(turn?'있음':'없음')+
      ' ｜ 당일 추정값 '+mf.toFixed(1)+' / '+adx.toFixed(1);
  }
  function update(){
    row=rows.find(r=>r.year===+el('year').value);
    const mode=el('rule').value;
    trade=row.trades[mode];
    el('pos').max=row.dates.length-1;
    el('pos').value=trade?row.dates.indexOf(trade.signal):row.dates.length-1;
    el('prior').hidden=!row.prior;
    el('prior').textContent='이전 '+(row.year-1994)+'년 평균';
    el('stats').textContent=row.year+'년 전체 구간 · IBM '+fmt(row.ret)+' · SPY '+fmt(row.spy)+' · IBM 최대 낙폭 '+fmt(row.dd);
    el('trade').textContent=trade?trade.signal.slice(5)+' 돌파 → '+trade.entry.slice(5)+' 진입 → '+trade.exit.slice(5)+
      (trade.invalid?' 추세 이탈로 종료':' 연말 종료')+' · '+fmt(trade.ret)+' (녹색 구간) · 같은 진입 후 연말까지 보유 '+fmt(trade.hold):
      '미진입 · 선택한 조건과 가격 돌파가 함께 나타나 이듬 거래일에 진입할 기회가 없었습니다.';
    const active=rows.map(r=>r.trades[mode]).filter(Boolean);
    el('sample').textContent='32년 중 '+active.length+'회 진입, '+active.filter(t=>t.ret>0).length+'회 상승 · 미진입을 0%로 포함한 평균 '+
      fmt(active.reduce((s,t)=>s+t.ret,0)/rows.length)+' · 칩노트 추정 규칙';
    draw();
  }
  el('year').onchange=el('rule').onchange=update;
  el('pos').oninput=draw;
  new ResizeObserver(draw).observe(el('plot'));
  update();
})();
