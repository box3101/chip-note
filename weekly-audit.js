(function(){
  const panel=document.getElementById('weekly');
  const {models,dates,observed,flat}=weeklyAudit;
  const el=id=>document.getElementById('wk-'+id);
  const stamp=i=>dates[i].slice(5).replace('-','/');
  function draw(){
    const w=el('plot').clientWidth;
    if(!panel.open||!w)return;
    const from=+el('range').value,focus=+el('pos').value;
    const m=models[el('method').value];
    const values=observed.slice(from).concat(m.line.slice(from));
    const hi=Math.ceil(Math.max(...values)),lo=Math.floor(Math.min(...values));
    const x=i=>29+(w-56)*(i-from)/(61-from), y=v=>19+180*(hi-v)/(hi-lo);
    const label=(a,b,t)=>'<text x="'+a+'" y="'+b+'" text-anchor="middle">'+t+'</text>';
    let svg='<rect x="'+x(49)+'" y="10" width="'+(x(61)-x(49))+'" height="195" fill="#f0f5ff"/>';
    for(let i=lo;i<=hi;i+=Math.max(1,Math.ceil((hi-lo)/6))){
      svg+='<path d="M29 '+y(i)+'H'+x(61)+'" stroke="'+(i?'#d7e0ef':'#8491aa')+'"/>'+label(12,y(i)+4,i);
    }
    const ticks=from?[49,53,57,61]:w<460?[0,24,49,61]:[0,12,24,36,49,61];
    for(const i of ticks)svg+=label(x(i),222,stamp(i));
    svg+='<path d="M'+x(focus)+' 10V205" stroke="#73849f" stroke-dasharray="3 3"/>';
    for(const [line,c,d] of [[observed,'#2257c4','none'],[m.line,'#c65117','6 3']]){
      const points=line.slice(from).map((v,j)=>x(j+from)+','+y(v)).join(' ');
      svg+='<polyline points="'+points+'" stroke="'+c+'" stroke-width="2.4" stroke-dasharray="'+d+'" fill="none"/>'+
        '<circle cx="'+x(focus)+'" cy="'+y(line[focus])+'" r="4.5" fill="'+c+'" stroke="white"/>';
    }
    el('plot').innerHTML='<svg viewBox="0 0 '+w+' 231" aria-hidden="true">'+svg+'</svg>';
    el('read').textContent=dates[focus]+' 주 · 방송 '+observed[focus].toFixed(2)+' · 재현 '+m.line[focus].toFixed(2);
  }
  function show(){
    const k=el('method').value,m=models[k];
    el('pos').min=el('range').value;
    if(+el('pos').value<+el('pos').min)el('pos').value=el('pos').min;
    el('name').textContent=el('method').selectedOptions[0].textContent;
    el('hits').textContent=m.direction+' / 12';
    el('first').textContent='첫 주 방송 ↑ 재현 '+(m.line[50]>0?'↑':'↓');
    el('peak').textContent=stamp(m.peak)+' 주';
    el('desc').textContent=k==='B20'?'20년 평균은 첫 주부터 거꾸로 움직였습니다. 2020년을 제외하면 방향 일치가 10회에서 6회로 줄어듭니다.':
      k==='sine'?'코스피 주봉에서 선택한 39·52·34주 파동입니다. 방송선이 꺾인 뒤에도 합성선은 계속 오릅니다.':
      k[0]==='C'?'2006~2025년 중 2026년과 '+k.slice(1)+'년 간격인 '+(20/+k.slice(1))+'개 연도의 경로만 평균했습니다.':
      (2026-Number(k.slice(1)))+'~2025년의 11월 첫 월요일을 기준으로 누적 로그 수익률을 평균했습니다.';
    el('diagnostic').textContent='앞 50주 상관계수 '+m.past.toFixed(3)+' · 뒤 12주 상관계수 '+m.future.toFixed(3)+
      ' · 뒤 12주 평균제곱근오차 '+m.rmse.toFixed(3)+' (수평선 '+flat.toFixed(3)+'). 오차는 작을수록 가깝습니다.';
    draw();
  }
  function locate(){
    if(location.hash==='#weekly'){
      panel.open=true;
      requestAnimationFrame(()=>panel.scrollIntoView({block:'start'}));
    }
  }
  el('method').onchange=el('range').onchange=show;
  el('pos').oninput=draw;
  panel.addEventListener('toggle',show);
  window.addEventListener('hashchange',locate);
  new ResizeObserver(draw).observe(el('plot'));
  show();
  locate();
})();
