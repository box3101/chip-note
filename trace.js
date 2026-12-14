(()=>{
  const el=k=>document.getElementById('tr-'+k);
  const at=el('at'),year=el('year'),fit=el('fit'),zoom=el('zoom'),chart=el('chart');
  const fixed=x=>x.toFixed(2).replace('-','−');
  const terms={vote:'등락 부호 누계',log:'로그수익률 누계',progress:'거래일 진행률',ordinal:'거래일 순서',
    calendar:'달력 일수',raw:'평활 없음',center7:'중심 7칸 평균',past7:'후행 7칸 평균',center21:'중심 21칸 평균'};
  function showLimit(t,m,a){
    const prefix=['prefix','partial'].includes(fit.value),mix=['mix','partial'].includes(fit.value);
    el('half').textContent=prefix?'원본 전체로 다시 맞춤':'앞 절반만 보고 다시 맞춤';
    el('limit-title').textContent=mix?'비중을 0 이상으로 두고 모든 해를 비교했습니다.':
      t.combos.toLocaleString('ko-KR')+'가지 세 해 조합을 각각 24가지 방식으로 비교했습니다.';
    el('limit-rule').textContent=a.rule.map(k=>terms[k]).join(' · ')+'. '+
      (mix?a.weights.length+'개 연도 중 '+(prefix?a.used:m.used)+'개에 비중을 두었습니다.':a.years.map((v,i)=>v+'년 × '+fixed(a.weights[i])).join(', ')+'. 음수 계수도 허용했습니다.');
    if(mix&&prefix){
      el('error').textContent='최대 차이 · 앞부분 '+a.upper.toFixed(3)+'눈금 → 뒷부분 '+a.tail.toFixed(3)+'눈금';
      el('limit-test').textContent='음영 구간을 가리고 선택한 변환과 연도별 가중치를 그대로 뒤쪽에 적용했습니다.';
      return;
    }
    el('error').textContent=mix?'원본과의 최대 차이 '+a.upper.toFixed(3)+'눈금 · 연도 수 제한 없음':
      prefix?'앞부분 오차 '+fixed(a.rmse)+'눈금 → 뒷부분 오차 '+fixed(a.tail)+'눈금':
      '전체 오차 '+fixed(a.rmse)+'눈금 · 최대 차이 '+fixed(a.peak)+'눈금';
    el('limit-test').textContent=mix?'계산한 최대 차이의 하한은 약 '+m.lower.toFixed(4)+'눈금입니다. 원본을 보고 비중을 최적화했습니다.':
      prefix?'음영 부분은 가리고 연도와 계수를 골랐습니다. 그 뒤 같은 계수로 나머지를 그렸습니다. 오차는 평균제곱근오차입니다.':
      '같은 비중으로 맞춘 최소 평균제곱근오차는 '+fixed(t.whole.equal.rmse)+'눈금입니다. 두 방식 모두 전체 그림을 사용했습니다.';
  }
  const interpolate=(v,t)=>{
    const j=Math.min(Math.floor(t),v.length-2);
    return v[j]+(v[j+1]-v[j])*(t-j);
  };
  function draw(){
    const d=traceData[year.value],n=d.values.length-1,i=+at.value;
    const test=analogData.cases.find(c=>c.year===d.year);
    const price=['main','every','decade'].includes(fit.value)?test[fit.value]:null;
    const t=tripleData.find(c=>c.year===d.year),m=mixData.find(c=>c.year===d.year);
    const trial=fit.value==='mix'?m.fit:fit.value==='partial'?m.prefix:t[fit.value]?.free;
    el('source').textContent=(d.year===2026?'윌리엄스가 공개한 다우 비교 그림':'방송 캡처에서 다우로 추정한 그림')+
      (trial?' · '+(['prefix','partial'].includes(fit.value)?'앞 절반만 보고 맞춘 선입니다. 음영은 가렸던 구간입니다.':'그림 전체를 보고 맞춘 선입니다. 사전 예측에 쓸 수 없습니다.'):
      '에서 '+d.values.length+'개 지점의 높이를 복원했습니다. 원래 계산식은 아직 확인되지 않았습니다.');
    const dx=(d.end-d.start)/n;
    const size=[n,40,12][zoom.value],lo=Math.max(0,Math.min(n-size,i-size/2)),hi=lo+size;
    const height=v=>(d.zero-v)/d.pitch;
    const line=trial?.path??price?.path??(fit.value==='step'?d.values:d[fit.value].map(height));
    const pos=j=>j*n/(line.length-1);
    const valueAt=j=>interpolate(line,j*(line.length-1)/n);
    const pts=[[lo,valueAt(lo)]];
    line.forEach((v,j)=>{if(pos(j)>lo&&pos(j)<hi)pts.push([pos(j),v])});
    pts.push([hi,valueAt(hi)]);
    const samples=[];
    d.centers.forEach((v,j)=>{
      const a=(j+d.left-d.start)/dx;
      if(v!==null&&a>=lo&&a<=hi)samples.push([a,height(v),j]);
    });
    const levels=pts.map(p=>p[1]).concat(samples.map(s=>s[1]));
    const min=Math.floor(Math.min(...levels))-1,max=Math.ceil(Math.max(...levels))+1;
    const w=chart.clientWidth,h=w<500?232:305,L=32,R=w-9,B=h-28;
    if(!w)return;
    const x=a=>L+(R-L)*(a-lo)/size,y=a=>B-(B-12)*(a-min)/(max-min);
    const point=(a,b)=>x(a).toFixed(2)+','+y(b).toFixed(2);
    let svg='';
    if(['prefix','partial'].includes(fit.value)&&hi>=t.limit){
      const start=x(Math.max(lo,t.limit-.5));
      svg+='<rect x="'+start+'" y="5" width="'+(R-start)+'" height="'+(B-5)+'" fill="#fff3df"/>';
    }
    const step=Math.max(1,Math.ceil((max-min)/5));
    for(let j=Math.ceil(min/step)*step;j<=max;j+=step){
      svg+='<path stroke="#d8e2ee" d="M'+L+' '+y(j)+'H'+R+'"/><text x="26" y="'+(y(j)+4)+'" text-anchor="end">'+j+'</text>';
    }
    let last=-99;
    for(let j=lo;j<=hi;j++){
      const month=d.months.findIndex(v=>Math.round((v-d.start)/dx)===j);
      const label=size===n?(month>=0&&month<12?month+1+'월':''):j+'칸';
      if(label&&x(j)>last+46&&x(j)<w-18){
        svg+='<text x="'+x(j)+'" y="'+(B+19)+'" text-anchor="middle">'+label+'</text>';
        last=x(j);
      }
    }
    let prev=-10,ref='';
    for(const [a,b,j] of samples){
      ref+=(prev+1===j?'L':'M')+point(a,b);
      prev=j;
    }
    const points=pts.map(([a,b])=>point(a,b)).join(' ');
    svg+='<path d="'+ref+'" stroke="#2355c9" stroke-width="3.4" fill="none" stroke-linejoin="round"/>'+
      '<polyline points="'+points+'" stroke="#e26113" stroke-width="2.2" stroke-dasharray="6 3" stroke-linejoin="round" fill="none"/>'+
      '<path d="M'+x(i)+' 6V'+B+'" stroke="#58657b" stroke-dasharray="3 3"/>'+
      '<circle cx="'+x(i)+'" cy="'+y(valueAt(i))+'" r="4" fill="#d75408" stroke="white"/>';
    chart.innerHTML='<svg viewBox="0 0 '+w+' '+h+'" aria-hidden="true">'+svg+'</svg>';
    const col=Math.max(0,Math.min(d.centers.length-1,Math.round(d.start+i*dx)-d.left));
    const raw=d.centers[col];
    el('value').textContent=i+'칸 · 인접 열 측정값 '+(raw===null?'가려짐':fixed(height(raw)))+' · '+(price?'생성값 ':'복원값 ')+fixed(valueAt(i))+' 눈금';
    at.setAttribute('aria-valuetext',el('value').textContent);
    el('legend').textContent=trial?'원본에 맞춘 가격선':price?'가격으로 생성한 선':'선택한 복원선';
    el('toggle').textContent=price?'그림에서 복원':'과거 가격에서 생성';
    el('analog').hidden=!price;
    el('limits').hidden=!trial;
    el('half').hidden=!trial;
    if(trial){
      showLimit(t,m,trial);
    }else if(price){
      const years=price.years;
      el('error').textContent='높이 상관 '+fixed(price.level)+' · 5칸 변화 상관 '+fixed(price.five)+' · 원본 변곡점 '+price.reference.length+'개 중 '+price.pairs.length+'개 일치';
      el('years').textContent=(d.year===2023?'규칙을 고른 해':'같은 규칙으로 비교한 해')+' · '+test.cut+'까지의 자료를 썼습니다. '+
        (fit.value==='main'?years.map(y=>(y-1)+' → '+y+'년').join(' / ')+' 순으로 비슷한 해를 골라 이듬해 경로를 평균했습니다.':years[0]+'~'+years.at(-1)+'년 중 '+years.length+'개 연도의 평균입니다.');
      el('check').textContent=fit.value==='main'?'무작위로 세 해를 고른 1,000번 중 '+test.randomAbove+'번이 이 방식 이상의 5칸 변화 상관을 보였습니다.':'전체 평균과 끝자리 평균은 유사한 해를 고른 효과를 확인하기 위한 비교선입니다.';
    }else{
      const s=d.fits[fit.value].odd;
      el('error').textContent='검사용 '+s.n+'개 열의 평균제곱근오차는 '+fixed(s.rmse)+'픽셀입니다. '+s.within+'개 열에서 오차가 1픽셀 이내였습니다.';
    }
    el('prev').disabled=i===0;
    el('next').disabled=i===n;
  }
  function select(){
    const d=traceData[year.value];
    el('original').href=d.url;
    at.max=d.values.length-1;
    for(const [id,name,value] of [['low','최저',Math.min(...d.values)],['high','최고',Math.max(...d.values)]]){
      const a=d.values.indexOf(value);
      let b=a;
      while(d.values[b+1]===value)b++;
      const button=el(id);
      button.textContent=name+' '+a+(b===a?'':'~'+b)+'칸 확대';
      button.onclick=()=>{
        zoom.value='2';at.value=a;draw();
      };
      if(id==='low')at.value=a;
    }
    draw();
  }
  year.onchange=select;
  fit.onchange=zoom.onchange=at.oninput=draw;
  el('prev').onclick=()=>{at.stepDown();draw()};
  el('next').onclick=()=>{at.stepUp();draw()};
  el('toggle').onclick=()=>{fit.value=el('analog').hidden?'main':'step';draw()};
  el('half').onclick=()=>{
    fit.value=({mix:'partial',partial:'mix',whole:'prefix',prefix:'whole'})[fit.value];
    zoom.value='0';
    draw();
  };
  function followLink(){
    if(location.hash==='#mixture')fit.value='mix';
    else if(location.hash==='#analog')fit.value='main';
    else if(location.hash==='#trace')fit.value='step';
    else return;
    zoom.value='0';
    select();
  }
  window.addEventListener('hashchange',followLink);
  if(location.hash==='#mixture')fit.value='mix';
  else if(location.hash==='#analog')fit.value='main';
  select();
  new ResizeObserver(draw).observe(chart);
})();
