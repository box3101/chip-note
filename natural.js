(function(){
  const el=id=>document.getElementById('nc-'+id);
  const tabs=[...el('tabs').querySelectorAll('button')];
  const names={p5:'2009 다우 · 끝자리 9',p1:'2009 다우 · 전체',p3:'2009 다우 · 최근 10년',
    2026:'2026 다우',2023:'2023 다우 추정'};
  const demo={main:'182일 EMA · 고정',second:'126일 EMA · 대조',bridge:'로그 추세 제거',
    price:'연초 대비 종가',past:'182일 EMA · 2009년 제외'};
  const periods={all:'전체 기간',ten:'최근 10년',digit:'끝자리 일치'};
  function options(id,values){
    el(id).replaceChildren(...Object.entries(values).map(([k,v])=>new Option(v,k)));
  }
  options('market',Object.fromEntries(Object.entries(pathHistory).map(([k,v])=>[k,v.name])));
  el('market').value='KOSPI';
  options('period',{...periods,four:'4년 간격',five:'5년 간격'});
  for(let y=2027;y>=2000;y--)el('year').add(new Option(y+'년',y));
  let view,series,download;
  function normalize(a){
    const min=Math.min(...a),range=Math.max(...a)-min;
    if(!range)throw Error('변동이 없어 그릴 수 없습니다.');
    return a.map(x=>100*(x-min)/range);
  }
  function dates(year,n){
    const jan=PricePath.day(year+'-01-01');
    return Array.from({length:n},(_,i)=>PricePath.iso(jan+i));
  }
  function generate(){
    const year=+el('year').value,code=el('market').value,mode=el('period').value;
    const span=+el('span').value,h=+el('terms').value;
    const out=naturalCycle(PricePath.unpack(pathHistory[code]),year,mode,span,h);
    const labels=dates(year,out.path.length),line=normalize(out.path);
    el('summary').textContent=pathHistory[code].name+' · '+year+'년 · 마지막 종가 '+out.through+' · '+out.years.length+'개 연도';
    el('note').textContent=(out.years.length<3?'표본이 3개 연도 미만입니다. ':'')+
      '전년도 12월 11일까지의 종가만 사용합니다. 일부 연도는 데이터가 불완전합니다. 윌리엄스의 공식은 확인되지 않았습니다.';
    download={name:[code,year,mode,span,h].join('-')+'.csv',
      text:'date,oscillator,relative_height\n'+labels.map((d,i)=>[d,out.path[i].toFixed(10),line[i].toFixed(5)].join(',')).join('\n')+'\n'};
    return {labels,line};
  }
  function compare(){
    const key=el('panel').value,row=naturalData.find(r=>String(r.year)===key);
    const c=row.cases[el('rule').value],maker=view==='demo';
    el('summary').textContent='높이 상관 '+c.score[0].toFixed(3)+' · '+(maker?'5일':'5칸')+' 변화 상관 '+c.score[1].toFixed(3);
    el('source').href=maker?'https://www.timingsolution.com/TS/Articles/patterned_cycles/'+key+'.gif':
      key==='2026'?'https://ireallytrade.com/resources/images/forecastimages/Natural-2026.png':'https://note.com/731_to/n/nc40a1ffc0f61';
    el('note').textContent=maker?(key==='p5'?'계산법을 정한 뒤 처음 대조한 제작사 그림입니다.':'계산법을 고를 때 참고한 제작사 그림입니다.')+
      ' 2009년 6월 25일까지의 다우 종가와 12차 배음을 사용했습니다.':
      '이미 검토한 그림입니다. 전년도 12월 11일까지의 다우 종가와 182일 EMA, 12차 배음을 사용했습니다. 제작사 예시와 달리 두 해에 공통으로 잘 맞지 않았습니다.';
    return {labels:row.dates||dates(2009,365),line:normalize(c.path),ref:normalize(row.ref)};
  }
  function draw(){
    const w=el('chart').clientWidth;
    if(!series||!w)return;
    const {line,labels,ref}=series,n=line.length,h=w<480?224:275;
    const x=i=>30+(w-42)*i/(n-1),y=v=>12+(100-v)*(h-45)/100;
    let svg='';
    for(const v of [0,25,50,75,100]){
      svg+='<path d="M30 '+y(v)+'H'+(w-12)+'" stroke="#dae3f2"/><text x="24" y="'+(y(v)+4)+'" text-anchor="end">'+v+'</text>';
    }
    for(let m=1;m<=12;m+=w<520?2:1){
      const i=labels.findIndex(d=>Number(d.slice(5,7))===m);
      if(i>=0)svg+='<text x="'+x(i)+'" y="'+(h-10)+'" text-anchor="middle">'+m+'월</text>';
    }
    function plot(a,color,dash){
      const points=a.map((v,i)=>x(i).toFixed(1)+','+y(v).toFixed(1)).join(' ');
      svg+='<polyline fill="none" stroke="'+color+'" stroke-width="2.4" stroke-linejoin="round" stroke-dasharray="'+dash+'" points="'+points+'"/>';
    }
    if(ref)plot(ref,'#2257c4','none');
    plot(line,'#d65312',ref?'6 3':'none');
    const i=+el('pos').value;
    svg+='<path d="M'+x(i)+' 6V'+(h-30)+'" stroke="#475974" stroke-dasharray="3 3"/>';
    svg+='<circle cx="'+x(i)+'" cy="'+y(line[i])+'" r="4" fill="#d65312" stroke="white"/>';
    el('chart').innerHTML='<svg viewBox="0 0 '+w+' '+h+'" aria-hidden="true">'+svg+'</svg>';
    el('val').textContent=labels[i]+(ref?' · 측정 '+ref[i].toFixed(1):'')+' · 계산 '+line[i].toFixed(1);
  }
  function update(){
    series=download=null;
    try{
      series=view==='make'?generate():compare();
      const pos=el('pos');
      pos.max=series.line.length-1;
      pos.value=Math.min(+pos.value,+pos.max);
      draw();
    }catch(e){
      el('chart').replaceChildren();
      el('summary').textContent=e.message;
      el('note').textContent='연도 범위를 넓히거나 다른 시장을 선택하세요.';
    }
    el('track').hidden=el('key').hidden=!series;
    el('origin').hidden=view==='make';
    el('save').disabled=!download;
  }
  function setView(next){
    view=next;
    for(const b of tabs)b.setAttribute('aria-pressed',String(b.dataset.nc===next));
    el('input').hidden=next!=='make';
    el('compare').hidden=el('source').hidden=next==='make';
    if(next!=='make'){
      const choices=next==='demo'?['p5','p1','p3']:['2026','2023'];
      el('panel').replaceChildren(...choices.map(k=>new Option(names[k],k)));
      options('rule',next==='demo'?demo:periods);
    }
    el('pos').value=0;
    update();
  }
  el('save').onclick=()=>{
    if(!download)return;
    const a=document.createElement('a');
    a.href=URL.createObjectURL(new Blob([download.text],{type:'text/csv;charset=utf-8'}));
    a.download=download.name;a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),2000);
  };
  for(const b of tabs)b.onclick=()=>setView(b.dataset.nc);
  for(const s of document.querySelectorAll('#natural select'))s.onchange=update;
  el('pos').oninput=draw;
  new ResizeObserver(draw).observe(el('chart'));
  setView('demo');
})();
