'use strict';
(()=>{
  const {groups,panel,tests,delayed,replay}=confirmationData;
  const section=$('confirmation'), group=$('cf-group'), event=$('cf-event');
  const asset=$('cf-asset'),model=$('cf-model'),plot=$('cf-plot');
  const labels={all:'급락 전체',institution:'기관 순매수',vix:'VIX 하락',breadth:'상승 종목 우세',
    market:'VIX 하락 + 상승 종목 우세',joint:'기관 + VIX + 상승 종목',cycle:'주기선 저점 근접',jointCycle:'세 조건 + 주기선 저점'};
  const modes={peaks:'뚜렷한 주기',confirmed:'배수 확인',weighted:'강도 가중',short:'최근 3주기',long:'최근 5주기'};
  const name=Object.fromEntries(window.FLOW_STUDY.map(a=>[a.code,a.name]));
  for(const [k,label] of Object.entries(labels))group.add(new Option(label,k));
  for(const [k,label] of Object.entries(modes))model.add(new Option(label,k));
  group.value='joint';
  model.value='weighted';
  let visible=[];
  function showCase(){
    const r=visible[+event.value];
    if(!r){$('cf-case').textContent='해당 사례가 없어요.';return}
    const tag=r.institution?'순매수':'순매도 또는 중립';
    const expected=r.prediction==null?'보류':r.prediction+'거래일째';
    $('cf-case').innerHTML='<p><strong>'+name[r.code]+' · '+r.date+' 판단</strong></p>'+
      '<p>'+r.through+'까지 기관 20일 '+tag+', 코스피 5일 상승 수 − 하락 수 '+nf(r.net)+
      '건. 미국 '+r.us+' 기준 VIX 5일 변화는 '+nf(r.delta,2)+'포인트예요.</p>'+
      '<p>최저 종가는 '+r.low+'거래일째, 강도 가중 주기선의 예상 저점은 '+expected+'예요.</p>'+
      '<p><strong>63일 수익률 '+pct(r.r63,2)+'</strong> · 시가 진입 후 최저 '+pct(r.draw,2)+
      ' · 구간 최대 낙폭 '+pct(r.mdd,2)+'</p>';
  }
  function choose(){
    const k=group.value,m=groups[k],base=groups.all;
    visible=panel.filter(r=>k==='all'||r[k]).sort((a,b)=>a.r63-b.r63);
    event.replaceChildren(...visible.map((r,i)=>new Option(r.date+' · '+name[r.code]+' · '+pct(r.r63),i)));
    $('cf-summary').innerHTML=[['저점 근접',m.near+'/'+m.n],['63일 상승',m.up+'/'+m.n],['수익률 중앙값',m.n?pct(m.median,2):'—']]
      .map(([label,value])=>'<div>'+label+'<strong>'+value+'</strong></div>').join('');
    $('cf-risk').textContent='급락 전체 '+base.n+'건 중 저점 근접은 '+base.near+'건, 상승은 '+base.up+'건이에요. '+
      (m.n?'선택한 조건의 평균 수익률은 '+pct(m.mean,2)+', 가장 큰 고점 대비 낙폭은 '+pct(m.worst,2)+'였어요.':'');
    showCase();
  }
  $('cf-delay').textContent='기관 20일 순매수, VIX 5일 하락, 코스피 5일 상승 종목 우세를 함께 확인했어요. 세 자료를 하루 더 늦추면 저점 근접은 '+
    groups.joint.near+'/'+groups.joint.n+'에서 '+delayed.near+'/'+delayed.n+'로, 수익률 중앙값은 '+
    pct(groups.joint.median,2)+'에서 '+pct(delayed.median,2)+'로 바뀌어요. 표본이 작아 매수 신호로 쓰지 않아요.';
  function chart(){
    if(!section.open||!plot.clientWidth)return;
    const a=asset.value,k=model.value,v=replay[a][k],m=tests[a][0][k];
    if(!v){
      plot.textContent='확인된 주기가 없어 예측을 보류했어요.';
      $('cf-picks').textContent=$('cf-test').textContent='';
      return;
    }
    const w=plot.clientWidth,h=plot.clientHeight,other=replay[a].legacy.path;
    const x=i=>12+(w-24)*i/96,top=32,bottom=h-28;
    const lo=Math.min(...other,...v.path),hi=Math.max(...other,...v.path);
    const y=n=>bottom-(n-lo)*(bottom-top)/(hi-lo||1);
    let g=rect(x(26),top,x(71)-x(26),bottom-top,'#edf8f6',4)+line(x(0),y(0),x(96),y(0),'#94a4b6',1,'3 4');
    for(const [i,d] of [[0,'10/30'],[26,'12/7'],[71,'2/15'],[96,'3/23']]){
      g+=txt(x(i),h-7,d,!i?'start':i===96?'end':'middle');
      if(i===26||i===71)g+=line(x(i),top,x(i),bottom,'#91aaa7',1,'4 4')+point(x(i),y(v.path[i]),4,'#08776d');
    }
    const trace=(data,c)=>path(data.map((n,i)=>(i?'L':'M')+x(i).toFixed(1)+' '+y(n).toFixed(1)).join(' '),c,2.3);
    plot.innerHTML=svg(w,h,g+trace(other,blue)+trace(v.path,'#08776d'));
    const dir=v.path[71]>v.path[26]?'상승':v.path[71]<v.path[26]?'하락':'보합';
    $('cf-picks').innerHTML='<strong>12월 7일 → 2027년 2월 15일 '+dir+'</strong> · 선택한 주기는 '+
      v.picks.map(([p,q])=>q?p+'일('+q+'일로 확인)':p+'일').join(', ')+'이에요. 시작을 0으로 맞추고 각 선의 표준편차로 나눴어요. 높이는 수익률과 달라요.';
    plot.setAttribute('aria-label',asset.selectedOptions[0].text+' '+$('cf-picks').textContent);
    $('cf-test').textContent='2011년부터 2026년 12월 11일까지 63거래일 방향 적중은 '+m.right+'/'+m.n+'회, 매번 상승은 '+m.up+'/'+m.n+
      '회예요. 주요 저점 ±5일 적중은 '+m.hits+'/'+m.lows+'회, 같은 구간의 기존 방식은 '+m.baseHits+'/'+m.lows+
      '회예요. 예측 보류는 '+m.abstain+'회예요.';
  }
  group.onchange=choose;
  event.onchange=showCase;
  asset.onchange=model.onchange=section.ontoggle=chart;
  new ResizeObserver(chart).observe(plot);
  function reveal(){
    if(location.hash!=='#confirmation')return;
    section.open=true;
    requestAnimationFrame(()=>section.scrollIntoView({behavior:'instant'}));
  }
  choose();
  reveal();
  window.addEventListener('hashchange',reveal);
})();
