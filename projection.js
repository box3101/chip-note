'use strict';
const interviewReplay=(()=>{
  const {dates,assets}=projectionData;
  const names={KOSPI:'코스피','005930':'삼성전자','000660':'SK하이닉스'};
  const choices=[['annual','전체 연간 평균'],['fast','최근 3년 평균'],['mid','최근 12년 평균'],
    ['4','4년 간격'],['5','5년 간격'],['10','10년 간격'],['q','주파수 순차 검증'],['B','기존 B식 연장']];
  const select=$('rp-model'), plot=$('rp-plot'), teal='#08776d';
  choices.forEach(([id,name])=>select.add(new Option(name,id)));
  const md=k=>k==null?'없음':dates[k].slice(5).replace('-','.');
  const near=k=>k!=null && Math.abs(k-26)<=3;
  const direction=m=>m.rise?'상승':m.path[71]===m.path[26]?'보합':'하락';
  let code,asset,m,cursor=71,left;
  const isIndex=()=>['q','B'].includes(select.value);
  const format=v=>isIndex()?v.toFixed(2)+'점':pct(v,2);

  function chart(){
    const w=plot.clientWidth,h=plot.clientHeight;
    if(!w||!m)return;
    left=w<490?40:52;
    const right=w-14,top=38,bottom=h-30,x=k=>left+k*(right-left)/96;
    const values=isIndex()?m.path:m.path.concat(asset.actual);
    const lo=Math.min(...values),hi=Math.max(...values);
    const y=v=>bottom-(v-lo)/(hi-lo||1)*(bottom-top);
    const trace=(data,col)=>path(data.map((v,k)=>(k?'L':'M')+x(k).toFixed(1)+' '+y(v).toFixed(1)).join(' '),col,2.4);
    let g=rect(x(30),0,right-x(30),bottom+5,'#f1f8f7',5);
    for(let j=0;j<=4;j++){
      const v=lo+(hi-lo)*j/4;
      g+=line(left,y(v),right,y(v),'#d8e3e6',1,'3 4')+txt(left-6,y(v)+4,v.toFixed(1)+(isIndex()?'':'%'),'end');
    }
    g+=line(left,y(0),right,y(0),'#a9b8c7');
    for(const [k,title] of [[26,'12/7'],[71,'2/15'],[90,'3/15']]){
      g+=line(x(k),25,x(k),bottom,'#829695',1,'4 4')+txt(x(k),16,title,'middle','on');
    }
    for(const k of [0,30,55,80,96])g+=txt(x(k),h-6,md(k),k===96?'end':'middle');
    g+=trace(m.path,teal);
    if(!isIndex())g+=trace(asset.actual,blue)+point(x(30),y(asset.actual[30]),4,blue);
    if(m.low!=null)g+=point(x(m.low),y(m.path[m.low]),5,'#c35b18');
    g+=line(x(cursor),25,x(cursor),bottom,'#415b76')+point(x(cursor),y(m.path[cursor]),5,teal);
    if(!isIndex() && cursor<=30)g+=point(x(cursor),y(asset.actual[cursor]),5,blue);
    plot.innerHTML=svg(w,h,g);
    const info=dates[cursor].replaceAll('-','.')+' · 선 '+format(m.path[cursor])+
      (cursor<=30?' · 실제 '+pct(asset.actual[cursor],2):'');
    $('rp-value').textContent=info;
    range('rp-range',cursor,info);
  }
  function move(i){cursor=i;chart()}
  function show(symbol){
    code=symbol;
    asset=assets[code];
    m=asset.models[select.value];
    const list=Object.values(asset.models), ups=list.filter(r=>r.rise).length;
    const both=list.filter(r=>near(r.low)&&r.rise).length;
    $('rp-title').textContent=names[code]+' · 2026년 10월 30일 기준';
    $('rp-caption').textContent=(code==='KOSPI'?'한국 증시 인터뷰 대조':'개별 종목에 적용한 추가 실험')+' · 칩노트 추정식';
    $('replay').classList.toggle('rp-index',isIndex());
    $('replay').querySelector('.rp-key span').textContent=isIndex()?'주기선 변화 · 기준일 0점, 수익률과 단위가 달라요':'과거 같은 기간 평균 · 기준일 0%';
    const card=(k,label,value)=>'<button data-i="'+k+'">'+label+'<b>'+value+'</b></button>';
    $('rp-summary').innerHTML='<div>'+card(m.low??26,'주요 저점 후보',md(m.low))+
      card(71,'12/7 → 2/15',direction(m))+card(m.march??90,'3월 저점 후보',md(m.march))+'</div>'+
      '<p><strong>2월 중순 상승 '+ups+'/8</strong>　12월 7일 전후 저점과 상승이 함께 나온 방식은 '+both+'개예요.</p>';
    bind('rp-summary',move);
    $('rp-score').textContent='선택한 방식의 과거 겨울 방향 적중은 '+m.hits+'/'+m.n+'건, 매번 상승은 '+m.bull+'/'+m.n+
      '건이에요. '+(isIndex()?'실제 등락률은 날짜를 움직이면 12월 11일까지 확인할 수 있어요.':'주황색 점은 첫 75거래일의 주요 저점 후보예요.');
    $('rp-table').innerHTML='<table><thead><tr><th>방식</th><th>저점</th><th>2월 방향</th><th>적중</th></tr></thead><tbody>'+
      choices.map(([id,label])=>{
        const r=asset.models[id];
        return '<tr><td><button data-id="'+id+'" aria-pressed="'+(r===m)+'">'+label+'</button></td><td>'+md(r.low)+'</td><td>'+direction(r)+'</td><td>'+r.hits+'/'+r.n+'</td></tr>';
      }).join('')+'</tbody></table>';
    $('rp-source').textContent=(m.years.length?'선택한 평균에 사용한 시작 연도 '+m.years.join(', '):
      m.periods.length?'과거 8개 구간에서 고른 주기 '+m.periods.join(' · ')+'거래일':
      '과거 21·42·63일 등락률 평균을 132거래일 옮겼어요. 66번째 거래일 이후는 임의 연장이에요.')+
      ' 저점은 첫 75거래일의 주요 내부 저점으로, 12월 7일 앞뒤 3거래일을 허용했어요. 3월은 2~23일 안에서 따로 비교했어요.';
    const dow=projectionData.dow[select.value];
    $('rp-dow').textContent=dow?'같은 방식으로 다우 공개선을 비교한 상관계수는 전체 '+dow[0].toFixed(3)+
      ', 직선 추세 제거 후 '+dow[2].toFixed(3)+', 인접 지점 변화량 '+dow[1].toFixed(3)+
      '이에요. 단순 우상향 직선도 전체 상관은 '+projectionData.measurement.trend.toFixed(3)+'이에요.':
      'B식은 1년 전체를 기준일 자료로 그릴 수 없어 다우 연간 비교에서 제외했어요.';
    plot.setAttribute('aria-label', $('rp-title').textContent+' '+select.selectedOptions[0].text+' '+$('rp-summary').innerText);
    chart();
  }
  select.onchange=()=>show(code);
  $('rp-table').onclick=e=>{
    const id=e.target.dataset.id;
    if(!id)return;
    select.value=id;
    show(code);
    $('rp-table').querySelector('[aria-pressed=true]').focus({preventScroll:true});
  };
  $('rp-range').oninput=e=>move(+e.target.value);
  touchPlot('rp-plot',(px,w)=>move(Math.min(96,Math.max(0,Math.round((px-left)*96/(w-left-14))))));
  new ResizeObserver(chart).observe(plot);
  return {show};
})();
