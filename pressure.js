'use strict';
(()=>{
  const {rows}=pressureData,section=$('pressure'),plot=$('ps-plot');
  const actor=$('ps-who'),stock=$('ps-stock'),price=$('ps-price'),picker=$('ps-event');
  const names=Object.fromEntries(window.FLOW_STUDY.map(a=>[a.code,a.name]));
  window.FLOW_STUDY.forEach(a=>stock.add(new Option(a.name,a.code)));
  const phase={persistent:'순매수 지속',switch:'순매수 전환',slowing:'매도세 둔화',selling:'매도 지속',lost:'순매수 중단'};
  const who=()=>actor.selectedOptions[0].textContent;
  const median=values=>{
    const a=values.slice().sort((x,y)=>x-y);
    return (a[Math.floor(a.length/2)]+a[Math.floor((a.length-1)/2)])/2;
  };
  const below=r=>r.close[11]<=r.close[0];
  const positive=r=>r[actor.value].strength[2]>0;
  const type=$('ps-type');
  const labels={all:'전체 사례',positive:'10일 순매수',...phase,absorb:'가격 흡수 후보'};
  let cohort=[],visible=[];
  function filtered(key){
    if(key==='all')return cohort;
    if(key==='positive')return cohort.filter(positive);
    return cohort.filter(r=>key==='absorb'?r[actor.value].absorb:r[actor.value].phase===key);
  }
  function table(title,groups){
    const body=groups.map(([label,a])=>{
      const n=a.length,up=a.filter(r=>r.r63>0).length,low=a.filter(r=>r.lowDay<=5).length;
      return '<tr><th scope="row">'+label+'</th><td>'+(n?up+'/'+n:'—')+'</td><td>'+
        (n?pct(median(a.map(r=>r.r63)),2):'—')+'</td><td>'+(n?low+'/'+n:'—')+'</td></tr>';
    }).join('');
    return '<table><thead><tr><th>'+title+'</th><th>상승</th><th>중앙값</th><th>저점 근접</th></tr></thead><tbody>'+body+'</tbody></table>';
  }
  function draw(){
    const r=visible[+picker.value],w=plot.clientWidth;
    if(!w||!section.open||!r)return;
    const h=252,f=r[actor.value];
    const ratios=f.qty.map((q,i)=>100*q/r.volume[i]);
    const prices=r.close.slice(1,11).map(v=>delta(v,r.close[0]));
    const scale=Math.max(1,...ratios.map(Math.abs));
    const hi=Math.max(1,...prices),lo=Math.min(-1,...prices);
    const dx=(w-52)/10,x=i=>43+(i+.5)*dx;
    const y=v=>26+80*(hi-v)/(hi-lo);
    let g=txt(2,13,'종가 등락률 · 급락일 대비','start');
    for(const v of [hi,lo])g+=txt(37,y(v)+4,pct(v,0),'end');
    g+=line(43,y(0),w-9,y(0),'#adbacb',1,'3 4')+line(x(4.5),20,x(4.5),228,'#adbacb',1,'3 4');
    g+=path(prices.map((v,i)=>(i?'L':'M')+x(i)+' '+y(v)).join(' '),blue,2);
    prices.forEach((v,i)=>{g+=point(x(i),y(v),3,blue,'#fff',1)});
    g+=txt(2,134,who()+' 순매매 · 당일 거래량 대비','start')+
      line(43,186,w-9,186,'#899bb2',1)+txt(37,190,'0','end');
    for(const sign of [-1,1])g+=txt(37,190-sign*40,pct(sign*scale,0),'end');
    ratios.forEach((v,i)=>{
      const height=40*Math.abs(v)/scale;
      g+=rect(x(i)-dx*.32,v>0?186-height:186,dx*.64,height,v>0?'#08776d':'#c05b2c',2);
      g+=txt(x(i),245,i+1+'일');
    });
    plot.innerHTML=svg(w,h,g);
    plot.setAttribute('aria-label',names[r.code]+'의 급락 후 등락률과 일별 '+who()+' 순매매 비중. '+ratios.map(v=>pct(v,1)).join(', '));
  }
  function choose(){
    const r=visible[+picker.value];
    if(!r)return;
    const a=r[actor.value],s=a.strength;
    $('ps-case').innerHTML='<strong>'+names[r.code]+' · '+who()+' '+phase[a.phase]+'</strong>　앞 5일 '+pct(a.before,2)+' → 뒤 5일 '+pct(s[1],2)+
      (a.absorb?' · 가격 흡수 후보':'')+'<br>'+r.date+' 판단일 종가는 급락일 대비 '+pct(delta(r.close[11],r.close[0]),2)+'예요.';
    $('ps-strength').textContent=r.through+'까지 '+who()+' 순매매 비중은 최근 3일 '+pct(s[0],2)+', 5일 '+pct(s[1],2)+', 10일 '+pct(s[2],2)+'예요.';
    const wait=r.trend?r.trend.start+' 진입 '+pct(r.trend.ret,2):'20일 안에 돌파 없음';
    const stop=a.stopMissing?'자료 누락':a.stop?a.stop.date+' 청산 '+pct(a.stop.ret,2):'청산 조건 미충족';
    $('ps-outcome').innerHTML='<strong>'+r.start+' 시가 진입 · 63일 '+pct(r.r63,2)+'</strong> (코스피 '+pct(r.market,2)+')<br>'+
      '최대 낙폭 '+pct(r.mdd,2)+' · 최저 종가 '+r.lowDay+'일째<br>5일 최고 종가 돌파 확인 시 '+wait+'<br>5일 순매수 중단 시 '+stop;
    $('ps-ind').textContent='가격으로 추정한 ProGo 장중 평균은 '+nf(r.pro,1)+'원, 시가 갭 평균은 '+nf(r.gap,1)+'원이에요. Williams A/D의 10일 변화는 '+nf(r.wad,1)+'점이에요. 두 지표만으로 매수 주체를 알 수 없어요.';
    draw();
  }
  function update(){
    const all=rows.filter(r=>stock.value==='all'||stock.value===r.code);
    visible=all.filter(r=>price.value==='all'||below(r)).sort((a,b)=>a.r63-b.r63);
    const plus=all.filter(positive),unrecovered=plus.filter(below);
    $('ps-summary').innerHTML=table(who()+' 10일 합',[['순매수',visible.filter(positive)],['0 이하',visible.filter(r=>!positive(r))]]);
    $('ps-context').textContent='선택한 종목의 급락 '+all.length+'건 중 '+who()+' 순매수는 '+plus.length+'건이었어요. 그중 '+unrecovered.length+'건은 판단일 종가가 급락일 종가를 넘지 못했어요. 저점 근접은 첫 5거래일 안에 63일 최저 종가가 나온 경우예요.';
    $('ps-table').innerHTML=table('5일씩 비교',Object.entries(phase).map(([k,label])=>[label,visible.filter(r=>r[actor.value].phase===k)]));
    cohort=visible;
    type.replaceChildren(...Object.entries(labels).map(([key,label])=>{
      const n=filtered(key).length,opt=new Option(label+' · '+n+'건',key);
      opt.disabled=!n;
      return opt;
    }));
    cases();
  }
  function cases(){
    visible=filtered(type.value);
    picker.replaceChildren(...visible.map((r,i)=>new Option(r.origin+' · '+names[r.code]+' · '+pct(r.r63),i)));
    choose();
  }
  stock.onchange=actor.onchange=price.onchange=update;
  picker.onchange=choose;
  type.onchange=cases;
  section.ontoggle=draw;
  new ResizeObserver(draw).observe(plot);
  function reveal(){
    if(location.hash!=='#pressure')return;
    section.open=true;
    requestAnimationFrame(()=>section.scrollIntoView({behavior:'instant'}));
  }
  update();
  reveal();
  window.addEventListener('hashchange',reveal);
})();
