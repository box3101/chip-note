'use strict';
(() => {
  const codes = ['SOX','005930','000660','KOSPI'];
  const forecastInputs={...forecastData,SOX:{
    spot:chipThree[0].spot,
    relative:curveMath.soxInput(cycleData.daily.tests,auditData.markets[0].prior)
  }};
  const plot=$('fc-plot'), mid=66, end=132;
  const md=d=>d.slice(5).replace('-','/');
  const full=d=>d.replaceAll('-','.');
  const money=n=>nf(n,index===0||index===3?2:0)+(index===0||index===3?' pt':'원');
  const signal=n=>n.toFixed(1);
  const amber='#b95218', navy='#285ed4';
  let index=2, cursor=mid, prices, dates, model, wave, pad;
  let replay=location.hash==='#replay';
  function draw() {
    const w=plot.clientWidth,h=plot.clientHeight;
    if (!w || !dates) return;
    const small=w<540, top=42, bottom=h-36;
    pad=small?8:16;
    const x=i=>pad+(w-2*pad)*i/end;
    const scale=values=>{
      const lo=Math.min(...values),hi=Math.max(...values);
      return v=>bottom-(v-lo)/(hi-lo||1)*(bottom-top);
    };
    const overlay=$('fc-overlay').checked;
    const py=scale(prices), cy=scale(overlay?wave:model.now);
    const y=i=>i<mid?py(prices[i]):cy(model.now[i-mid]);
    const points=(values,fn,shift)=>values.map((v,i)=>(i?'L':'M')+x(i+shift).toFixed(1)+' '+fn(v).toFixed(1)).join(' ');
    const actual=points(prices,py,0);
    const history=overlay?'<path d="'+points(wave.slice(0,mid+1),cy,0)+'" stroke="'+amber+'" stroke-width="1.9" stroke-dasharray="5 4" fill="none" opacity=".76"/>':'';
    let g=rect(x(mid),0,w-x(mid),bottom+7,'#fff7ed',6);
    for(let i=0;i<5;i++){
      const a=top+(bottom-top)*i/4;
      g+=line(x(0),a,x(mid),a,'#e6ecf6',1,'3 4')+line(x(mid),a,x(end),a,'#ebdac9',1,'3 4');
    }
    g+=txt(x(0),20,small?'실제 종가':'실제 종가  ·  과거 66거래일','start','past')+
       txt(x(end),20,small?'예상 주기선':'예상 주기선  ·  향후 66거래일','end','future')+
       txt(x(mid),20,'기준일','middle','on')+
       path(actual+' L'+x(mid)+' '+bottom+' L'+x(0)+' '+bottom+' Z','none',0,'#e6efff')+
       history+path(actual,navy,2.4)+path(points(model.now,cy,mid),amber,2.4)+
       line(x(mid),27,x(mid),bottom+6,'#7f8da2',1,'4 3')+
       point(x(mid),py(prices[mid]),4.5,navy)+point(x(mid),cy(model.now[0]),4.5,amber);
    for(const [j,k] of model.turns.entries()){
      const cx=x(mid+k),v=cy(model.now[k]);
      g+=point(cx,v,5,amber);
      if(!small)g+=txt(cx,v+(j?22:-12),(j?'저점 ':'고점 ')+md(dates[mid+k]),'middle','future');
    }
    const ticks=small?[0,33,66,99,132]:[0,22,44,66,88,110,132];
    for(const k of ticks) g+=txt(x(k),h-8,md(dates[k]),k===0?'start':k===end?'end':'middle',k===mid?'on':'');
    if(cursor!==mid)g+=line(x(cursor),30,x(cursor),bottom+5,'#65758d',1,'3 3')+
      point(x(cursor),y(cursor),5.5,cursor<mid?navy:amber);
    if(cursor<mid && overlay)g+=point(x(cursor),cy(wave[cursor]),4,amber);
    plot.innerHTML=svg(w,h,g);
    const value=full(dates[cursor])+(cursor<=mid?' · '+money(prices[cursor]):'')+
      (cursor>=mid||overlay?' · 주기선 '+signal(wave[cursor]):'');
    $('fc-value').textContent=value;
    range('fc-range',cursor,value);
  }
  function render(i, sync=false) {
    index=i;
    if(i===0) replay=false;
    $('show-replay').setAttribute('aria-pressed',String(replay));
    $('show-now').setAttribute('aria-pressed',String(!replay));
    $('forecast').hidden=replay;
    $('replay').hidden=!replay;
    if(replay) interviewReplay.show(codes[i]);
    const m=auditData.markets[i],code=codes[i];
    const version=+$('fc-model').value;
    model=m.variants[version];
    const input=forecastInputs[code];
    prices=input.relative.slice(-67).map(v=>v*input.spot/100);
    wave=curveMath.series(input.relative,195,mid,version).concat(model.now);
    dates=(i===0?cycleData.daily.dates.slice(0,67):forecastData.dates).concat(m.dates.slice(1));
    mark('fc-assets',i);
    $('fc-title').textContent=m.name+'　'+money(input.spot);
    $('fc-scope').textContent='파란색은 종가, 주황색은 주기선이에요. 두 선의 세로축은 달라요.';
    const turns=model.turns.map((k,j)=>({k,label:j?'저점 후보':'고점 후보'})).sort((a,b)=>a.k-b.k);
    $('fc-turns').innerHTML=turns.map(({k,label})=>'<button data-i="'+(k+mid)+'">'+label+' <b>'+full(dates[k+mid])+'</b></button>').join('')+
      '<button data-i="132">66일 뒤 주기선 <b>'+(model.now.at(-1)>model.now[0]?'상승':'하락')+'</b></button>';
    const move=k=>{cursor=k;draw()};
    bind('fc-turns',move);
    const [n,hits,bull]=model.all;
    $('fc-check').textContent='과거 '+n+'구간 방향 적중　주기선 '+hits+'건 · 매번 상승 '+bull+'건. '+(hits>bull?'과거 비교 결과예요.':'단순 상승 예측을 넘지 못했어요.');
    plot.setAttribute('aria-label',m.name+' 실제 종가와 예상 주기선. '+turns.map(t=>t.label+' '+dates[mid+t.k]).join(', '));
    const state=$('fc-state');
    state.textContent=i===0?'SOX 수급은 제공하지 않아요. 아래 패닉 분석은 별도 시장 기준이에요.':'';
    if(sync && i!==0) document.dispatchEvent(new CustomEvent('forecast-selected',{detail:code}));
    cursor=mid;
    draw();
  }
  bind('fc-assets',i=>{
    history.replaceState(null,'',replay && i!==0?'#replay':'#outlook');
    render(i,true);
  });
  function switchView(enabled){
    replay=enabled;
    history.replaceState(null,'',enabled?'#replay':'#outlook');
    // The interview's December–February statement concerns the Korean market.
    render(enabled?3:index,true);
  }
  $('show-replay').onclick=()=>switchView(true);
  $('show-now').onclick=()=>switchView(false);
  window.addEventListener('hashchange',()=>{
    if(location.hash==='#replay' && !replay) switchView(true);
  });
  $('fc-model').onchange=()=>render(index);
  $('fc-overlay').onchange=draw;
  $('fc-range').oninput=e=>{cursor=+e.target.value;draw()};
  touchPlot('fc-plot',(px,w)=>{cursor=Math.min(end,Math.max(0,Math.round(end*(px-pad)/(w-2*pad))));draw()});
  new ResizeObserver(draw).observe(plot);
  document.addEventListener('panic-selected',e=>{
    const i=codes.indexOf(e.detail);
    if(i>=0 && i!==index) render(i);
  });
  const research=$('cycles');
  function openResearch(){
    const target=$(location.hash.slice(1));
    if(!target || !research.contains(target))return;
    research.open=true;
    requestAnimationFrame(()=>target.scrollIntoView({behavior:'instant'}));
  }
  research.addEventListener('toggle',()=>{if(research.open)window.dispatchEvent(new Event('resize'))});
  window.addEventListener('hashchange',openResearch);
  document.querySelector('.mainnav a[href="#cycles"]').addEventListener('click',()=>{research.open=true});
  const initial=codes.indexOf(location.hash.slice(1));
  render(replay?3:initial<0?2:initial,replay);
  openResearch();
})();
