'use strict';
(()=>{
  const panel=$('desks'),status=$('dk-status'),plot=$('dk-chart'),picker=$('dk-case');
  const stock=$('dk-stock'),days=$('dk-days'),view=$('dk-view'),seller=$('dk-seller');
  const actor=$('dk-actor'),side=$('dk-side');
  const labels={institution:'기관 전체',pension:'연기금 등',trust:'투신',privateequity:'사모',
    financial:'금융투자',individual:'개인',foreign:'외국인'};
  let data,loading=false,groups=[],cases=[];
  const label=i=>labels[data.actors[i]];
  function draw(){
    const r=cases[picker.selectedIndex],w=plot.clientWidth;
    if(!w||!r||!panel.open)return;
    const center=(w+8)/2,scale=(w-148)/2/Math.max(.01,...r.flow.map(Math.abs));
    let g=txt(1,13,'기간 거래량 대비 순매매 비중','start')+line(center,22,center,208,'#95a7ba');
    r.flow.forEach((v,i)=>{
      const y=36+26*i;
      g+=txt(1,y+4,label(i),'start');
      g+=rect(center+Math.min(0,v*scale),y-6,Math.abs(v)*scale,12,v>0?'#08776d':'#b5522a',2);
      g+=txt(w-1,y+4,pct(v,2),'end');
    });
    plot.innerHTML=svg(w,211,g);
    plot.setAttribute('aria-label',r.flow.map((v,i)=>label(i)+' '+pct(v,2)).join(', '));
  }
  function select(){
    const r=cases[picker.selectedIndex];
    plot.hidden=!r;
    if(!r){
      $('dk-detail').textContent='';
      $('dk-risk').textContent='이 조건에 해당하는 사례가 없어요.';
      plot.replaceChildren();
      plot.removeAttribute('aria-label');
      return;
    }
    $('dk-detail').textContent=data.names[r.code]+' · '+r.through+'까지 집계, '+r.date+' 판단. 급락일 대비 판단일 종가 '+
      pct(r.last)+', 이후 63거래일 수익률 '+pct(r.r63,2)+' (코스피 '+pct(r.market,2)+').';
    $('dk-risk').textContent=r.start+' 시가부터 '+r.end+' 종가까지 진입가 대비 최저 '+pct(r.low,2)+
      ', 최대 낙폭 '+pct(r.mdd,2)+'. '+(r.recovery===null?'기간 내 진입가 미회복.':
      '최저점에서 진입가 회복까지 '+r.recovery+'거래일.')+
      (r.wait?' 같은 만기에 '+r.wait.date+' 시가로 진입하면 '+pct(r.wait.ret,2)+'.':'')+
      (r.match===false?' 일부 날짜에 네이버와 기관 수량 차이가 있어요.':'');
    draw();
  }
  function list(){
    cases=groups[side.value==='yes'?0:1].slice().sort((a,b)=>a.r63-b.r63);
    picker.disabled=!cases.length;
    picker.replaceChildren(...cases.map(r=>new Option(r.origin+' · '+data.names[r.code]+' · '+pct(r.r63),r.origin+r.code)));
    select();
  }
  function groupRow(a,i){
    const count=f=>a.length?a.filter(f).length+'/'+a.length:'—';
    const v=a.map(r=>r.r63).sort((x,y)=>x-y);
    const median=v.length?pct((v[Math.floor(v.length/2)]+v[Math.floor((v.length-1)/2)])/2,2):'—';
    return '<tr><th scope="row">'+(i?'0 이하':'순매수')+'</th><td>'+count(r=>r.r63>0)+
      '</td><td>'+median+'</td><td>'+count(r=>r.r63>r.market)+'</td></tr>';
  }
  function update(){
    const {rows,results}=data.windows[days.value],s=stock.value,v=view.value;
    for(const o of actor.options)o.disabled=o.value===seller.value;
    if(actor.value===seller.value)actor.value='0';
    const a=+actor.value;
    const filtered=rows.filter(r=>(s==='all'||(s==='new'?!data.core.includes(r.code):s==='core'?data.core.includes(r.code):r.code===s))
      &&(v==='all'||(v==='last'?r.last:r.peak)<=0)&&(seller.value==='all'||r.flow[+seller.value]<0));
    groups=[filtered.filter(r=>r.flow[a]>0),filtered.filter(r=>r.flow[a]<=0)];
    $('dk-cohort').textContent='13주간 10% 이상 첫 급락 후 '+(+days.value+1)+'거래일째 판단. '+
      (v==='strict'?'그동안 매일 종가가 급락일 종가 이하였던 ':v==='last'?'판단일 종가가 급락일 종가 이하였던 ':'')+
      filtered.length+'건을 다음 시가부터 63거래일간 비교했어요.';
    $('dk-table').innerHTML='<table><thead><tr><th>'+label(a)+'</th><th>상승</th><th>중앙값</th><th>코스피 초과</th></tr></thead><tbody>'+
      groups.map(groupRow).join('')+'</tbody></table>';
    const check=$('dk-check');
    check.textContent='';
    if(s==='new'&&v==='strict'&&seller.value==='all'){
      const {band,walk,buy,rest}=results[data.actors[a]];
      check.textContent='상승 비율 차이 '+pct(100*(buy.up/buy.n-rest.up/rest.n))+'p. 판단 월별 재추출 95% 범위는 '+
        pct(band[0])+'p ~ '+pct(band[1])+'p예요. 2020년 이후 연도별 방향 적중은 '+walk.hit+'/'+walk.n+
        '건, 매번 상승으로 보면 '+walk.up+'/'+walk.n+'건이에요.';
    }
    list();
  }
  function init(){
    data=desksData;
    data.actors.forEach((k,i)=>actor.add(new Option(labels[k],String(i))));
    const add=code=>stock.add(new Option(data.names[code],code));
    data.core.forEach(add);
    Object.keys(data.names).filter(c=>!data.core.includes(c)).sort((a,b)=>data.names[a].localeCompare(data.names[b],'ko')).forEach(add);
    for(const el of [stock,days,view,seller,actor])el.onchange=update;
    side.onchange=list;
    picker.onchange=select;
    status.hidden=true;
    $('dk-body').hidden=false;
    update();
    new ResizeObserver(draw).observe(plot);
  }
  function load(){
    if(!panel.open||loading)return;
    if(data){draw();return}
    loading=true;
    const script=document.createElement('script');
    script.src='desks-data.js';
    script.onload=()=>{loading=false;init()};
    script.onerror=()=>{
      loading=false;
      status.textContent='자료를 불러올 수 없어요. 닫았다가 다시 열어 주세요.';
    };
    document.head.append(script);
  }
  function reveal(){
    if(location.hash!=='#desks')return;
    panel.open=true;
    requestAnimationFrame(()=>panel.scrollIntoView({behavior:'instant'}));
  }
  panel.ontoggle=load;
  reveal();
  load();
  window.addEventListener('hashchange',reveal);
})();
