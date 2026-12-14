'use strict';
(()=>{
  const {events,stats}=earlyData,section=$('early'),group=$('ea-group'),picker=$('ea-event'),plot=$('ea-plot');
  const names=Object.fromEntries(window.FLOW_STUDY.map(a=>[a.code,a.name]));
  const descriptions={
    first:['최초 충족 · 기존 79건','79건 중 37건에서 신호가 나왔어요. 첫 충족일 중앙값은 급락 후 9거래일째예요. 37건 중 10건은 급락 후 기관 순매수를 확인할 수 없었어요.'],
    full:['최초 충족 · 전체 82건','4주 비교에서 빠진 3건도 살폈어요. 이 중 두 건은 조기 진입 후 63일 수익률이 각각 −32.71%, −31.05%였어요.'],
    week:['4주 차 충족','4주 차에 조건이 맞은 날을 기준으로 집계했어요.'],
    paired:['4주 차에도 충족 · 첫날 진입','4주 차에도 세 조건이 맞았던 13건의 최초 충족 성적이에요. 4주 차 진입의 수익률 중앙값은 '+pct(stats.week.median,2)+'예요.'],
    interim:['첫 충족만 · 4주 차 미충족','4주 차에는 조건이 맞지 않았던 사례예요. 첫 신호가 4주 차보다 늦은 경우도 포함해요.'],
    pre:['5% 반등 전 첫 충족','판단일까지 급락일 종가보다 5% 이상 오른 종가가 한 번도 없었어요.'],
    belowPost:['급락일 가격 이하 · 이후 순매수','첫 충족일 종가가 급락일 종가 이하이고, 급락 다음 날부터 판단 전일까지도 기관 순매수였어요.'],
    repeat:['이틀 연속 충족 · 추가 실험','첫 결과를 보고 추가한 실험이에요. 처음 이틀 연속 충족한 날에 판단했어요. 같은 사례에서 최초 충족 다음 날 진입의 수익률 중앙값은 '+pct(stats.repeatBase.median,2)+'예요.']
  };
  for(const [k,[label]] of Object.entries(descriptions))group.add(new Option(label,k));
  const pairs=events.filter(e=>e.primary&&e.first&&e.week.joint);
  const leads=pairs.map(e=>e.lead).sort((a,b)=>a-b);
  $('ea-match').innerHTML='<strong>두 방식이 겹친 '+pairs.length+'건</strong>에서 첫 충족은 4주 차보다 중앙값 '+
    leads[Math.floor(leads.length/2)]+'거래일 빨랐지만 다음 날 시가가 더 저렴한 사례는 '+pairs.filter(e=>e.cheaper).length+'건이었어요.';
  let list=[],current,cursor=1;
  const trade=e=>group.value==='week'?e.week:group.value==='repeat'?e.repeat:e.first;
  function chart(){
    const w=plot.clientWidth;
    if(!section.open||!w||!current)return;
    const {days,first}=current, step=(w-68)/19,x=i=>52+step*(i-1);
    const prices=days.map(d=>100*(d[1]/days[0][1]-1));
    const high=Math.max(...prices,1),low=Math.min(...prices,-1);
    const y=v=>12+(high-v)*128/(high-low);
    let g='';
    for(const v of [high,0,low]){
      g+=line(x(1),y(v),x(20),y(v),'#d2dfea',1,'3 4')+txt(40,y(v)+4,pct(v,0),'end');
    }
    g+=path(prices.slice(1).map((v,j)=>(j?'L':'M')+x(j+1)+' '+y(v)).join(' '),blue,2.3);
    for(const i of [1,5,10,15,20])g+=txt(x(i),163,i+'일');
    ['기관','VIX','코스피'].forEach((label,j)=>{
      const top=176+28*j;
      g+=txt(40,top+14,label,'end');
      days.slice(1).forEach((d,i)=>{
        const v=d[j+4],ok=j===1?v<0:v>0;
        g+=rect(x(i+1)-step*.43,top,step*.86,20,ok?'#08776d':'#e5ebf1',2);
      });
    });
    g+=line(x(cursor),5,x(cursor),256,'#243d57',1.5,'3 3')+point(x(cursor),y(prices[cursor]),5,blue);
    g+=point(x(first.offset),y(prices[first.offset]),5,'#c35b18');
    plot.innerHTML=svg(w,266,g);
    const [d,,us,through,net,vix,width,post]=days[cursor];
    const label=d+' · '+cursor+'일째 · 종가 '+pct(prices[cursor],2);
    const info=through+'까지 기관 20일 '+nf(net)+'주, 급락 이후 '+(post==null?'아직 수급 없음':nf(post)+'주')+
      '. 코스피 5일 상승 수 − 하락 수 '+nf(width)+'건. 미국 '+us+' 기준 VIX 5일 변화 '+nf(vix,2)+'포인트.';
    $('ea-read').innerHTML='<strong>'+label+'</strong><br>'+info;
    plot.setAttribute('aria-label',label+' '+info);
    range('ea-range',cursor,label);
  }
  function choose(){
    current=list[+picker.value];
    const t=trade(current);
    cursor=t.offset;
    $('ea-case').innerHTML='<strong>첫 충족 '+current.first.offset+'일째 · 선택한 방식의 판단일 '+t.date+'</strong><br>'+
      t.start+' 시가 '+nf(t.open)+'원에 진입해 '+t.end+' 종가로 계산하면 '+pct(t.r63,2)+'예요. 진입가 대비 최저 '+pct(t.low,2)+
      ', 최대 낙폭 '+pct(t.mdd,2)+', 최저 종가는 '+t.lowDay+'거래일째였어요.';
    chart();
  }
  function select(){
    const k=group.value,m=stats[k];
    list=events.filter(e=>{
      if(!e.first||(!e.primary&&k!=='full'))return false;
      if(k==='week'||k==='paired')return e.week.joint;
      if(k==='interim')return !e.week.joint;
      if(k==='pre')return e.first.pre;
      if(k==='belowPost')return e.first.below&&e.first.post>0;
      return !!trade(e);
    }).sort((a,b)=>trade(a).r63-trade(b).r63);
    picker.replaceChildren(...list.map((e,i)=>new Option(e.origin+' · '+names[e.code]+' · '+pct(trade(e).r63),i)));
    $('ea-summary').innerHTML=[['저점 근접',m.near+'/'+m.n],['63일 상승',m.up+'/'+m.n],['수익률 중앙값',pct(m.median,2)]]
      .map(([title,value])=>'<div>'+title+'<strong>'+value+'</strong></div>').join('');
    $('ea-note').textContent=descriptions[k][1]+' 진입가 대비 최저 등락률의 중앙값은 '+pct(m.draw,2)+'예요.';
    choose();
  }
  $('ea-range').oninput=e=>{cursor=+e.target.value;chart()};
  touchPlot('ea-plot',(px,w)=>{cursor=Math.max(1,Math.min(20,1+Math.round((px-52)*19/(w-68))));chart()});
  group.onchange=select;
  picker.onchange=choose;
  section.ontoggle=chart;
  new ResizeObserver(chart).observe(plot);
  function reveal(){
    if(location.hash!=='#early')return;
    section.open=true;
    requestAnimationFrame(()=>section.scrollIntoView({behavior:'instant'}));
  }
  select();
  reveal();
  window.addEventListener('hashchange',reveal);
})();
