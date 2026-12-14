(function(){
  const el=id=>document.getElementById('nc-'+id);
  const tabs=[...el('tabs').querySelectorAll('button')];
  const names={p5:'2009 다우 · 끝자리 9',p1:'2009 다우 · 전체',p3:'2009 다우 · 최근 10년',
    2026:'2026 다우',2023:'2023 다우 추정'};
  const demo={main:'182일 EMA · 고정',second:'126일 EMA · 대조',bridge:'로그 추세 제거',
    price:'연초 대비 종가',past:'182일 EMA · 2009년 제외'};
  const periods={all:'전체 기간',ten:'최근 10년',digit:'끝자리 일치'};
  const axes={'DJI-sessions':'다우 · 거래일 (주검사)','DJI-weekdays':'다우 · 평일',
    'SPX-sessions':'S&P 500 · 거래일','SPX-weekdays':'S&P 500 · 평일'};
  const rankRules={trailRpo:'252거래일 · 이평선 괴리율',yearRpo:'1월부터 · 이평선 괴리율',
    trailPrice:'252거래일 · 종가',yearPrice:'1월부터 · 종가'};
  const groups=[...el('groups').querySelectorAll('button')];
  let subset='Top';
  const rippleRules={sign36:'등락 부호 · 36차',sign12:'등락 부호 · 12차',signBox:'등락 부호 · 5칸 평균',
    log36:'로그 변화 · 36차',log12:'로그 변화 · 12차',logBox:'로그 변화 · 5칸 평균'};
  const driftRules={trend:'최근 55년 연간선 + 추세',base:'최근 55년 연간선',line:'추세 직선만',
    fitted:'원본 맞춤 · 배율과 추세',height:'원본 맞춤 · 높이 반올림',step:'원본 맞춤 · 변화 반올림'};
  const switches=[...el('switch').querySelectorAll('button')];
  const units=el('units').textContent;
  let difference=false;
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
  function showDrift(row,key){
    const data=driftData.find(a=>a.year===row.year),c=data.cases[key];
    const after=['fitted','height','step'].includes(key);
    el('summary').textContent='높이 상관 '+c.level.toFixed(3)+' · 5칸 변화 상관 '+(c.five===null?'계산 불가':c.five.toFixed(3));
    el('model').textContent=after?'원본에 맞춘 선':'종가 계산선';
    el('note').textContent=after?
      '이미 본 원본 전체에 맞춘 실험입니다. '+(key==='fitted'?'주기선 배율과 기울기를 자유롭게 조정했습니다.'+(data.coef[2]<0?' 이 그림에서는 주기선 방향이 뒤집혔습니다.':''):
        '12차까지의 배음과 추세를 조정해 '+(key==='height'?'높이를 반올림했습니다.':'한 칸 변화를 반올림해 누적했습니다.')):
      data.start+'부터 '+data.end+'까지 종가로 계산했습니다. '+(c.five===null?'5칸마다 직선의 변화가 같아 상관을 정의할 수 없습니다.':
        '추세는 55년간의 로그 종가 변화를 연 단위로 나눈 값입니다. 윌리엄스의 원래 공식은 미확인입니다.');
    el('reversals').textContent=row.year+'년 복원선의 방향 전환은 '+data.main.turns[0]+'회입니다. 직선과 12차 연간파를 합치면 한 주기 안에 최대 24회입니다. 각 높이에 ±1눈금 오차를 허용하면 최소 '+data.main.turns[1]+'회로 줄어듭니다.';
    el('limits').innerHTML=[4,12,24].map(k=>'<tr><th scope="row">'+k+'차</th>'+
      ['height','step'].map(s=>'<td>'+data.main.tests['calendar-'+k+'-'+s].toFixed(3)+'</td>').join('')+'</tr>').join('');
    return overlay(row,c);
  }
  function showRanked(row,year,rule){
    const data=rankedData.find(r=>r.year===year),r=data.rules[rule];
    const name=s=>s==='all'?s:rule+s;
    const sinceJan=rule.startsWith('year');
    el('window').textContent='다우 '+data.starts[+sinceJan]+' ~ '+data.end+' ('+(sinceJan?data.n:252)+'거래일)'+
      (rule.endsWith('Rpo')?' · 50일 지수이동평균 대비 괴리율':' · 종가')+
      ' 기준으로 과거를 비교했습니다. 버튼에 5칸 변화 상관과 변곡점 일치 수를 표시합니다.'+
      (year===2024?' 공개선의 지수는 미확인이고 날짜는 거래일로 환산했습니다.':'');
    for(const b of groups){
      const c=data.cases[name(b.dataset.set)];
      b.setAttribute('aria-pressed',String(b.dataset.set===subset));
      b.querySelector('span').textContent=c.five.toFixed(3)+' · '+c.hits+'/'+c.total;
    }
    const chosen=subset==='all'?r.order:subset==='Top'?r.order.slice(0,5):r.order.slice(-5);
    el('selected').textContent='계산에 쓴 이듬해 · '+(subset==='all'?(year-56)+'~'+(year-2)+'년 전체':
      chosen.map(i=>year-2-i).join(' · ')+'년');
    el('rho').textContent='유사도는 비교 기간의 상관, 재현도는 각 이듬해만으로 그린 선과 공개선의 5칸 변화 상관입니다. 두 순위의 상관은 '+r.rho.toFixed(3)+'입니다.';
    el('body').innerHTML=r.order.map((i,k)=>'<tr class="'+(chosen.includes(i)?'chosen':'')+'"><th scope="row">'+(k+1)+
      '</th><td>'+(year-3-i)+'</td><td>'+r.scores[i].toFixed(3)+'</td><td>'+(year-2-i)+'</td><td>'+data.fit[i].toFixed(3)+'</td></tr>').join('');
    return showRipple(row,name(subset),data);
  }
  function showRipple(row,key,data){
    const fresh=view==='oak',ranked=view==='ranked',c=data.cases[key];
    el('summary').textContent=(fresh?'높이 상관 '+c.level.toFixed(3)+' · ':'')+'5칸 변화 상관 '+c.five.toFixed(3)+' · 변곡점 '+c.hits+'/'+c.total+'개 일치';
    const random='과거 5개 해를 무작위로 고른 1,000회 중 '+c.random+'회가 이 선 이상의 변화 상관을 보였고, '+c.randomHits+'회가 변곡점을 '+c.hits+'개 이상 맞혔습니다. ';
    el('note').textContent=(ranked&&subset==='all'?'':random)+(ranked?'이미 본 세 그림을 다시 비교했습니다. 네 가지 연도 선택법 중 세 그림에서 모두 전체 평균을 앞선 방법은 없습니다.':
      fresh?'두 횟수가 모두 50회 이하여야 한다는 사전 기준을 통과한 조합은 24개 중 없습니다.':'두 그림 모두 이전 연구에서 본 자료입니다.');
    el('years').textContent='계산선의 변곡점 '+c.generated+'개 중 '+(c.generated-c.hits)+'개는 원본과 짝이 없었습니다. '+
      (ranked?'모든 조합에서 등락 부호를 평균하고 36차 배음까지 남겨 누적했습니다.':'여섯 방식 모두 '+data.years.join('·')+'년의 종가를 사용했습니다.');
    const offset=difference?5:0;
    const points=data.turns.map(([j,type])=>{
      const hit=c.pairs.find(p=>p[1]===j),kind=type===1?'고점':'저점';
      const label=row.dates[j].slice(5)+' '+kind;
      const detail=hit?'계산선 '+row.dates[hit[0]].slice(5)+' ('+(hit[0]===j?'같은 칸':Math.abs(hit[0]-j)+'칸 '+(hit[0]<j?'앞':'뒤'))+')':'앞뒤 5칸 안에 일치 없음';
      const btn=document.createElement('button');
      btn.type='button';btn.dataset.hit=String(!!hit);
      btn.textContent=label+(hit?' ✓':'');
      btn.setAttribute('aria-label',label+' · '+detail);
      btn.onclick=()=>{el('pos').value=j-offset;draw()};
      return {btn,at:j-offset,hit:hit?hit[0]-offset:null,label,detail};
    });
    el('points').replaceChildren(...points.map(p=>p.btn));
    if(fresh||ranked)return {...overlay(row,c),points};
    const x=i=>32+27*i,y=v=>12+78*(1-v);
    const poly=a=>a.map((v,i)=>x(i)+','+y(v)).join(' ');
    const grid=[1,.5,0,-.5,-1].map(v=>'<path d="M28 '+y(v)+'H338" stroke="'+(v?'#dce4ed':'#91a2b7')+'"/><text x="24" y="'+(y(v)+4)+'" text-anchor="end">'+v+'</text>').join('');
    el('profile').innerHTML='<svg viewBox="0 0 348 196">'+grid+
      data.profile.map((_,i)=>'<text x="'+x(i)+'" y="188" text-anchor="middle">'+(i+1)+'</text>').join('')+
      '<polyline points="'+poly(data.profile)+'" fill="none" stroke="#2257c4" stroke-width="2"/>'+
      '<polyline points="'+poly(c.typical.median)+'" fill="none" stroke="#d65312" stroke-width="2" stroke-dasharray="5 3"/></svg>';
    el('distance').textContent='원본과 중앙값의 평균제곱근 차이는 '+c.typical.distance.toFixed(3)+'입니다. 별도 500개 중 '+c.typical.closer+'개가 원본보다 중앙값에 가까웠습니다. 차이가 작아도 변곡점 날짜가 일치한다는 뜻은 아닙니다.';
    return {...overlay(row,c),points};
  }
  function overlay(row,c){
    const line=normalize(c.path),ref=normalize(row.ref);
    if(!difference)return {labels:row.dates,line,ref};
    const delta=a=>a.slice(5).map((v,i)=>v-a[i]);
    const u=delta(line),v=delta(ref);
    const limit=2*Math.ceil(Math.max(...u.map(Math.abs),...v.map(Math.abs))/2);
    el('units').textContent='각 선의 최저·최고를 0과 100으로 맞춘 뒤 5칸 전과의 높이 차이를 표시합니다. 0 위는 상승, 아래는 하락입니다.';
    return {labels:row.dates.slice(5),line:u,ref:v,limit};
  }
  function compare(){
    if(view==='oak'){
      el('source').href=oakData.url;
      const row=oakData.rows.find(r=>r.key===el('panel').value);
      return showRipple(row,el('rule').value,row);
    }
    const key=el('panel').value,maker=view==='demo';
    const row=key==='2024'?oakData.rows.find(r=>r.key==='DJI-sessions'):naturalData.find(r=>String(r.year)===key);
    el('source').href=maker?'https://www.timingsolution.com/TS/Articles/patterned_cycles/'+key+'.gif':
      key==='2024'?oakData.url:key==='2026'?'https://ireallytrade.com/resources/images/forecastimages/Natural-2026.png':'https://note.com/731_to/n/nc40a1ffc0f61';
    if(view==='ranked')return showRanked(row,+key,el('rule').value);
    if(view==='drift')return showDrift(row,el('rule').value);
    if(view==='ripple')return showRipple(row,el('rule').value,rippleData.find(a=>a.year===row.year));
    const c=row.cases[el('rule').value];
    el('summary').textContent='높이 상관 '+c.score[0].toFixed(3)+' · '+(maker?'5일':'5칸')+' 변화 상관 '+c.score[1].toFixed(3);
    el('note').textContent=maker?(key==='p5'?'계산법을 정한 뒤 처음 대조한 제작사 그림입니다.':'계산법을 고를 때 참고한 제작사 그림입니다.')+
      ' 2009년 6월 25일까지의 다우 종가와 12차 배음을 사용했습니다.':
      '이미 검토한 그림입니다. 전년도 12월 11일까지의 다우 종가와 182일 EMA, 12차 배음을 사용했습니다. 제작사 예시와 달리 두 해에 공통으로 잘 맞지 않았습니다.';
    return {labels:row.dates||dates(2009,365),line:normalize(c.path),ref:normalize(row.ref)};
  }
  function draw(){
    const w=el('chart').clientWidth;
    if(!series||!w)return;
    const {line,labels,ref}=series,n=line.length,h=w<480?224:275;
    const limit=series.limit,min=limit?-limit:0,max=limit||100;
    const x=i=>30+(w-42)*i/(n-1),y=v=>12+(max-v)*(h-45)/(max-min);
    let svg='';
    for(const v of [min,min+(max-min)/4,(min+max)/2,max-(max-min)/4,max]){
      svg+='<path d="M30 '+y(v)+'H'+(w-12)+'" stroke="'+(limit&&v===0?'#6c82a7':'#dae3f2')+'"/><text x="24" y="'+(y(v)+4)+'" text-anchor="end">'+v+'</text>';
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
    if(series.points){
      let note='원본의 고점·저점을 눌러 확인하세요. ✓는 앞뒤 5칸 안에 일치한 지점입니다.';
      for(const point of series.points){
        const active=point.at===i;
        point.btn.setAttribute('aria-pressed',String(active));
        if(!difference||active)svg+='<circle cx="'+x(point.at)+'" cy="'+y(ref[point.at])+'" r="'+(active?5:3)+'" fill="#2257c4" stroke="white"/>';
        if(active){
          note='원본 '+point.label+' · '+point.detail;
          if(point.hit!==null)svg+='<circle cx="'+x(point.hit)+'" cy="'+y(line[point.hit])+'" r="6" fill="none" stroke="#d65312" stroke-width="2"/>';
        }
      }
      el('match').textContent=note;
    }
    svg+='<path d="M'+x(i)+' 6V'+(h-30)+'" stroke="#475974" stroke-dasharray="3 3"/>';
    svg+='<circle cx="'+x(i)+'" cy="'+y(line[i])+'" r="4" fill="#d65312" stroke="white"/>';
    el('chart').innerHTML='<svg viewBox="0 0 '+w+' '+h+'" aria-hidden="true">'+svg+'</svg>';
    el('val').textContent=labels[i]+(ref?' · 측정 '+ref[i].toFixed(1):'')+' · 계산 '+line[i].toFixed(1);
  }
  function update(){
    series=download=null;
    el('units').textContent=units;
    el('model').textContent='종가 계산선';
    for(const b of switches)b.setAttribute('aria-pressed',String(!!+b.dataset.diff===difference));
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
    difference=false;
    el('bound').hidden=next!=='drift';
    const fresh=next==='oak',ranked=next==='ranked';
    subset='Top';
    el('ranking').hidden=el('order').hidden=!ranked;
    el('rule-title').textContent=ranked?'유사도 기준':'재현 방식';
    el('grid').hidden=!fresh;
    el('panel-title').textContent=fresh?'비교할 지수와 날짜 축':'공개 그림';
    el('spacing').hidden=fresh||ranked;
    el('paper').href='https://github.com/box3101/chip-note/blob/main/method/'+(ranked?'ranked':fresh?'oak':'ripple')+'.md';
    el('paper').textContent=ranked?'연도 선택 기준과 전체 비교 결과 ↗':fresh?'2024년 검증 결과와 월 눈금 분석 ↗':'짧은 파동과 등락 누적 검증 ↗';
    el('ripple').hidden=!fresh&&!ranked&&next!=='ripple';
    el('switch').hidden=el('ripple').hidden&&next!=='drift';
    for(const b of tabs)b.setAttribute('aria-pressed',String(b.dataset.nc===next));
    el('input').hidden=next!=='make';
    el('compare').hidden=el('source').hidden=next==='make';
    if(next!=='make'){
      const choices=next==='demo'?['p5','p1','p3']:['2026','2023'];
      if(fresh)options('panel',axes);
      else if(ranked)el('panel').replaceChildren(...[2026,2024,2023].map(y=>new Option(names[y]||'2024 지수 미확인',y)));
      else el('panel').replaceChildren(...choices.map(k=>new Option(names[k],k)));
      options('rule',{demo,drift:driftRules,ripple:rippleRules,oak:rippleRules,ranked:rankRules,dow:periods}[next]);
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
  function scrollOrder(){
    const box=el('order').querySelector('div');
    box.scrollTop=subset==='Bottom'?box.scrollHeight:0;
  }
  el('order').ontoggle=scrollOrder;
  for(const b of groups)b.onclick=()=>{subset=b.dataset.set;update();scrollOrder()};
  for(const b of switches)b.onclick=()=>{
    const next=!!+b.dataset.diff;
    if(next===difference)return;
    const i=+el('pos').value+(next?-5:5);
    difference=next;update();el('pos').value=Math.max(0,i);draw();
  };
  for(const s of document.querySelectorAll('#natural select'))s.onchange=update;
  el('pos').oninput=draw;
  new ResizeObserver(draw).observe(el('chart'));
  const linkedView=()=>({'#drift':'drift','#ripple':'ripple','#oak':'oak','#ranked':'ranked'})[location.hash];
  window.addEventListener('hashchange',()=>{if(linkedView())setView(linkedView())});
  setView(linkedView()||'demo');
})();
