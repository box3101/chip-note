(() => {
  const panel=document.getElementById('annual'),el=id=>document.getElementById('yr-'+id);
  const year=el('year'),market=el('market'),model=el('model'),plot=el('plot'),slider=el('week');
  const names={annual:'전체 연간 평균',fast:'최근 3년 평균',mid:'최근 12년 평균',4:'4년 간격',5:'5년 간격',
    10:'10년 간격',q:'주기 합성파',B:'132주 이동 B식',fit:'전반 26주로 맞춘 조합'};
  const refs=['다우 자연주기선','엔비디아 중기선','엔비디아 장기선'];
  const avg=a=>a.reduce((s,x)=>s+x,0)/a.length;
  const sd=a=>Math.sqrt(avg(a.map(x=>(x-avg(a))**2)));
  const z=a=>{const m=avg(a),s=sd(a)||1;return a.map(x=>(x-m)/s)};
  const num=(v,n=3)=>v.toFixed(n).replace('-','−');
  let data,loading=false,view;
  function mixture(row,weights){
    const columns=data.keys.map(k=>{
      const v=row.paths[k],a=v.slice(0,26),m=avg(a);
      const b=a.reduce((s,x,i)=>s+(i-12.5)*x,0)/a.reduce((s,_,i)=>s+(i-12.5)**2,0);
      const scale=sd(a.map((x,i)=>x-m-b*(i-12.5)));
      return v.map(x=>x/scale);
    });
    return row.dates.map((_,i)=>weights.reduce((s,w,j)=>s+w*columns[j][i],0));
  }
  const reference=()=>year.value==='2026';
  function setYear(){
    const ref=reference(),old=model.value,previous=market.value;
    const options=ref?refs:data.outlook.map(a=>a.name);
    market.replaceChildren(...options.map((s,i)=>new Option(s,i)));
    if(ref)market.value='1';
    else if(view&&!view.ref)market.value=previous;
    model.replaceChildren(...(ref?['fit',...data.keys]:data.keys).map(k=>new Option(names[k],k)));
    model.value=ref?'fit':(old&&old!=='fit'?old:'mid');
    refresh();
  }
  function refresh(){
    const ref=reference(),k=model.value,i=Number(market.value),y=Number(year.value);
    const trace=ref?data.lines[i]:null;
    const asset=ref?data.assets[trace.asset]:data.outlook[i];
    const row=ref?asset:asset.rows.find(r=>r.year===y);
    const series=k==='fit'?mixture(row,trace.weights):row.paths[k];
    const historical=asset.test||asset.rows.slice(0,10);
    view={ref,row,calc:z(series),source:trace?.trace,actual:row.actual.length?z(row.actual):[]};
    el('title').textContent=ref?refs[i]+' · 2026년':asset.name+' · '+y+'년';
    el('intro').textContent=ref?'주별로 읽은 공개선과 칩노트 계산을 겹쳤습니다. 계산 입력은 '+row.cut+'까지, 실제 종가는 2026-12-11까지입니다.':
      row.cut+'까지의 자료로 계산한 칩노트 '+(y===2027?'실험선입니다. 윌리엄스의 발표와 구분하세요.':'과거 재현입니다. 실제 흐름과 비교할 수 있습니다.');
    el('reference').hidden=el('source').hidden=!ref;
    el('actual').hidden=!row.actual.length;
    el('calc').textContent=names[k];
    const score=(title,value)=>'<div>'+title+'<b>'+value+'</b></div>';
    const rising=r=>r.actual.at(-1)>r.actual[0];
    if(ref){
      const fit=k==='fit';
      const v=fit?trace.fit:trace.stats[k];
      el('scores').innerHTML=score(fit?'전반 굴곡 상관':'연간 굴곡 상관',num(v[1]))+
        score('후반 굴곡 상관',num((fit?trace.valid:trace.hold[k])[1]))+score('공개선·실제 굴곡',num(trace.actual[1]));
      el('result').textContent=(fit?'앞 26주에서 정한 가중치를 뒤 26주에 적용했습니다. 세 선 모두 후반 굴곡 상관이 음수여서 이 조합은 2027년에 쓰지 않았습니다.':
        '공개선과 계산선의 수준 상관은 '+num(v[0])+', 주간 변화량 상관은 '+num(v[2])+'입니다.')+' 굴곡 상관은 각 비교 구간의 직선 추세를 뺀 값입니다.';
      el('source').href='https://ireallytrade.com/resources/images/forecastimages/'+(i===0?'Natural-2026.png':'Chart-155-2026.png');
      el('method').textContent=['다우는 실제 가격이 함께 표시된 사후 공개본입니다. 파란 선만 측정했습니다.',
        '하반기 중기선 고점은 9월 18일 주로 읽힙니다. 12월 11일까지 실제 하반기 주간 종가 고점은 10월 2일이었습니다.',
        '회색에서 청색으로 이어지는 선을 장기선으로 추정했습니다. 그림 속 +80% 표기는 계산에서 제외했습니다.'][i];
    }else{
      const hits=historical.filter(r=>r.calls[k][0]===rising(r)).length;
      const n=historical.reduce((s,r)=>s+r.actual.length-1,0);
      const weekly=historical.reduce((s,r)=>s+r.calls[k][2],0);
      const always=historical.reduce((s,r)=>s+r.actual.slice(1).filter((x,j)=>x>r.actual[j]).length,0);
      el('scores').innerHTML=score('연간 방향 적중',hits+'/10')+score('매번 상승 예상',historical.filter(rising).length+'/10')+score('주간 방향 적중',weekly+'/'+n);
      el('result').textContent='2016~2025년 동일 규칙의 사후 검증입니다. 주간 방향을 매번 상승으로 예상하면 '+always+'/'+n+'회 맞았습니다.';
      const years=row.years.filter(t=>k==='annual'||k==='fast'&&y-t<=3||k==='mid'&&y-t<=12||(y-t)%Number(k)===0);
      el('method').textContent=k==='q'?'과거 8개 구간의 성적으로 고른 '+row.periods.join('·')+'주 파동을 합쳤습니다.':
        k==='B'?'단기 B식의 거래일을 주 단위로 바꾼 칩노트 가설입니다.':
        '참조한 '+years.length+'개 연도 · '+(years.length>6?years.at(-1)+'~'+years[0]:years.join(', '));
    }
    slider.max=row.dates.length-1;
    slider.value=ref?(i===1?37:26):Math.floor(row.dates.length/2);
    draw();
  }
  function draw(){
    if(!view||!panel.open||!plot.clientWidth)return;
    const {ref,row,calc,source,actual}=view,dates=row.dates,w=plot.clientWidth,n=Number(slider.value);
    const curves=[[calc,'#255bc4'],[actual,'#137e71'],[source,'#bb531c']].filter(([v])=>v?.length);
    const all=curves.flatMap(([v])=>v),lo=Math.min(...all),hi=Math.max(...all);
    const x=i=>23+(w-46)*i/(dates.length-1),y=v=>25+192*(hi-v)/(hi-lo);
    const text=(a,b,s)=>'<text x="'+a+'" y="'+b+'" text-anchor="middle" font-size="11" fill="#526884">'+s+'</text>';
    const mid=x(25.5);
    let svg=ref?'<rect x="'+mid+'" y="19" width="'+(w-23-mid)+'" height="205" fill="#f2f6fc"/>'+text((mid+w-23)/2,13,'후반 26주'):'';
    let month=0;
    dates.forEach((d,j)=>{
      const m=Number(d.slice(5,7));
      if(m!==month&&(m-1)%(w<520?3:1)===0){
        svg+='<path d="M'+x(j)+' 20V226" stroke="#e4eaf3"/>'+text(x(j),247,m+'월');
        month=m;
      }
    });
    svg+='<path d="M23 '+y(0)+'H'+(w-23)+'" stroke="#b8c5d6"/>'+text(10,y(0)+3,'0');
    for(const [v,color] of curves){
      svg+='<polyline points="'+v.map((t,i)=>x(i)+','+y(t)).join(' ')+'" stroke="'+color+'" fill="none" stroke-width="2.1"'+(v===actual?' stroke-dasharray="5 3"':'')+'/>';
    }
    svg+='<path d="M'+x(n)+' 19V225" stroke="#193452"/>';
    for(const [v,color] of curves)if(n<v.length)svg+='<circle cx="'+x(n)+'" cy="'+y(v[n])+'" r="4" fill="'+color+'" stroke="white"/>';
    plot.innerHTML='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '+w+' 265">'+svg+'</svg>';
    el('point').textContent=dates[n]+' 주 · '+(ref?'공개선 '+num(source[n],2)+' · ':'')+'계산선 '+num(calc[n],2)+' · 실제 '+(n<actual.length?num(actual[n],2):'미관측');
  }
  function load(){
    if(data||loading||!panel.open)return;
    loading=true;
    const script=document.createElement('script');
    script.src='annual-data.js';
    script.onload=()=>{
      data=annualData;
      year.replaceChildren(new Option('2026년 공개선','2026'),new Option('2027년 실험','2027'),
        ...data.outlook[0].rows.slice(0,10).reverse().map(r=>new Option(r.year+'년 재현',r.year)));
      el('body').hidden=false;
      el('loading').hidden=true;
      setYear();
    };
    script.onerror=()=>{loading=false;el('loading').textContent='자료를 불러오지 못했습니다. 닫았다가 다시 열어 주세요.'};
    document.head.append(script);
  }
  function reveal(){
    if(location.hash!=='#annual')return;
    panel.open=true;
    requestAnimationFrame(()=>panel.scrollIntoView({behavior:'instant'}));
  }
  year.onchange=setYear;
  market.onchange=model.onchange=refresh;
  slider.oninput=draw;
  plot.onclick=e=>{slider.value=Math.round(slider.max*(e.clientX-plot.getBoundingClientRect().left-23)/(plot.clientWidth-46));draw()};
  new ResizeObserver(draw).observe(plot);
  panel.ontoggle=load;
  window.addEventListener('hashchange',reveal);
  reveal();
  load();
})();
