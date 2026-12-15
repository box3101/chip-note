(()=>{
  const panel=document.getElementById('will');
  const el=id=>document.getElementById('wt-'+id);
  const buttons=panel.querySelectorAll('[data-will]');
  const pct=v=>(v>0?'+':'')+v.toFixed(2)+'%';
  const cases={
    '2020-03-03':'3월 3일 상승 전환 후 4일 시가에 샀지만 6일 다시 하락으로 바뀌었습니다. 9일 시가에 팔면 −11.33%입니다.',
    '2020-03-26':'3월 26일 다시 상승으로 바뀌었습니다. 27일 시가에 진입해 7월 31일 하락 전환을 확인하고 8월 3일 시가에 팔면 +32.24%입니다.',
    '2020-06-26':'종가는 재현선 아래로 내려갔지만 중간값은 선 위에 남았습니다. 종가 기준이라면 6월 29일에 매도해 +20.65%로 마치고 30일 재진입합니다. 중간값 기준은 보유를 이어갑니다.',
    '2020-07-31':'중간값이 직전 선 아래로 내려갔습니다. 3월 27일에 시작한 모의 거래는 8월 3일 시가에 끝났습니다.'
  };
  let loading=false,cc=false,series,trades;
  function draw(){
    const plot=el('plot'),w=plot.clientWidth;
    if(!w||!series)return;
    const d=series,i=+el('pos').value,n=d.close.length;
    const curves=[['close','#78869d',1.4],['observed','#2257c4',3.4],['line','#c65117',2]];
    if(cc)curves.push(['stop','#008062',2]);
    const all=curves.flatMap(([key])=>d[key]);
    const lo=Math.floor(Math.min(...all)),hi=Math.ceil(Math.max(...all));
    const h=w<500?230:292;
    const x=j=>43+j*(w-55)/(n-1),y=v=>14+(hi-v)*(h-45)/(hi-lo);
    const label=j=>cc?(j+1)+'봉':d.dates[j].slice(5).replace('-','/');
    let svg='<svg viewBox="0 0 '+w+' '+h+'" aria-hidden="true">';
    for(let j=0;j<=4;j++){
      const v=Math.round(lo+j*(hi-lo)/4);
      svg+='<path stroke="#dce4ef" d="M40 '+y(v)+'H'+w+'"/><text x="36" text-anchor="end" y="'+(y(v)+4)+'">'+v+'</text>';
    }
    const ticks=w<470?3:6;
    for(let k=0;k<=ticks;k++){
      const j=Math.round(k*(n-1)/ticks);
      svg+='<text x="'+x(j)+'" y="'+(h-7)+'" text-anchor="'+(k===ticks?'end':k?'middle':'start')+'">'+label(j)+'</text>';
    }
    for(const [key,color,width] of curves){
      const pts=d[key].map((v,j)=>x(j).toFixed(2)+','+y(v).toFixed(2)).join(' ');
      svg+='<polyline fill="none" stroke="'+color+'" stroke-width="'+width+'" stroke-linejoin="round" '+(key==='line'?'stroke-dasharray="6 4"':'')+' points="'+pts+'"/>';
    }
    svg+='<path stroke="#344c69" stroke-dasharray="3 3" d="M'+x(i)+' 5V'+(h-24)+'"/>';
    for(const [key,color] of curves)svg+='<circle cx="'+x(i)+'" cy="'+y(d[key][i])+'" r="3.5" stroke="white" fill="'+color+'"/>';
    plot.innerHTML=svg+'</svg>';
    const name=cc?label(i):d.dates[i];
    el('pos').style.setProperty('--p',100*i/(n-1)+'%');
    el('pos').setAttribute('aria-valuetext',name);
    el('read').textContent=name+' · 종가 '+d.close[i].toFixed(2)+(cc?'':' · 중간값 '+d.mid[i].toFixed(2))+
      ' · 공개선 약 '+d.observed[i].toFixed(2)+' · 재현선 '+d.line[i].toFixed(2)+(cc?' · WillStop 약 '+d.stop[i].toFixed(2):'');
    if(cc){
      const between=(d.close[i]-d.observed[i])*(d.close[i]-d.stop[i])<0;
      el('case').textContent=(between?'종가가 두 선 사이에 있습니다. ':'')+'46개 봉 중 6개에서 종가가 두 선 사이에 있었습니다. 같은 재현선의 평균 오차는 WillTrend에서 5.38픽셀, WillStop에서 65.74픽셀입니다.';
    }else{
      const change=i>0&&d.side[i]!==d.side[i-1];
      el('case').textContent=cases[name]||('추정선은 '+(d.side[i]?'상승':'하락')+(change?'으로 전환했습니다.':' 상태입니다.')+' 종가는 재현선 '+(d.close[i]>d.line[i]?'위':'아래')+'에 있습니다.');
    }
    for(const b of buttons)b.setAttribute('aria-pressed',String(b.dataset.will===(cc?'cc':name)));
  }
  function preset(key){
    cc=key==='cc';
    series=cc?willStudy.cocoa:willStudy.google;
    el('stop').hidden=!cc;
    el('title').textContent=cc?'2013년 코코아 선물 · 마지막 종가 기준 높이(픽셀)':'2020년 알파벳 A주 · 분할 전 달러';
    el('note').textContent=cc?'세미나 86쪽의 후반 46개 봉입니다. 그림에서 읽은 가격으로 계산한 선을 한 봉 뒤에 표시했습니다.':'같은 그림에서 7월 이후 44일 중 42일이 오차 3픽셀 이내였습니다. 가상 거래는 다음 시가 기준이며 비용을 제외했습니다. 윌리엄스의 실제 체결 기록은 공개 자료에서 확인되지 않았습니다.';
    el('pos').max=series.close.length-1;
    el('pos').value=cc?el('pos').max:series.dates.indexOf(key);
    draw();
  }
  function outcome(){
    const t=trades[+el('trade').value];
    const recovery=t.recovery===null?'청산까지 진입가 미회복':t.recovery?'저점에서 '+t.recovery+'거래일 후 진입가 회복':'진입가 아래로 내려가지 않음';
    el('outcome').textContent=t.entry+' 진입 → '+t.exit+(t.forced?' 구간 말 청산 ':' 청산 ')+pct(t.ret)+' · 진입가 대비 최저 '+pct(t.low)+' · '+recovery;
  }
  function compare(){
    const block=willStudy.korea[el('stock').value][el('era').value];
    const s=block[el('rule').value];
    const metric=(key,label)=>'<div>'+label+'<strong>'+pct(s[key])+'</strong>계속 보유 '+pct(block.hold[key])+'</div>';
    el('stats').innerHTML=metric('annual','연환산 수익률')+metric('mdd','최대 낙폭');
    el('summary').textContent=s.n+'건 중 '+s.wins+'건 수익 · 거래당 평균 '+pct(s.avg)+' · 중앙값 '+pct(s.median)+' · 보유 비중 '+s.exposure.toFixed(1)+'%';
    trades=[...s.trades].sort((a,b)=>a.ret-b.ret);
    el('trade').replaceChildren(...trades.map((t,i)=>new Option(t.entry+'  '+pct(t.ret),i)));
    outcome();
  }
  panel.addEventListener('toggle',()=>{
    if(!panel.open||loading)return;
    loading=true;
    el('status').textContent='차트 자료를 불러오는 중입니다.';
    const script=document.createElement('script');
    script.src='will-data.js';
    script.onerror=()=>{loading=false;el('status').textContent='불러오지 못했습니다. 닫았다 다시 열어 주세요.'};
    script.onload=()=>{
      el('status').hidden=true;
      el('content').hidden=false;
      for(const b of buttons)b.onclick=()=>preset(b.dataset.will);
      el('pos').oninput=draw;
      for(const id of ['stock','era','rule'])el(id).onchange=compare;
      el('trade').onchange=outcome;
      preset('2020-03-26');
      compare();
      new ResizeObserver(draw).observe(el('plot'));
    };
    document.head.appendChild(script);
  });
  function openLink(){
    if(location.hash==='#will'){
      panel.open=true;
      requestAnimationFrame(()=>panel.scrollIntoView({block:'start'}));
    }
  }
  window.addEventListener('hashchange',openLink);
  openLink();
})();
