(()=>{
  const el=k=>document.getElementById('tr-'+k);
  const at=el('at'),year=el('year'),fit=el('fit'),zoom=el('zoom'),chart=el('chart');
  const fixed=x=>x.toFixed(2).replace('-','−');
  function draw(){
    const d=traceData[year.value],n=d.values.length-1,i=+at.value;
    const dx=(d.end-d.start)/n;
    const size=[n,40,12][zoom.value],lo=Math.max(0,Math.min(n-size,i-size/2)),hi=lo+size;
    const height=v=>(d.zero-v)/d.pitch;
    const line=fit.value==='step'?d.values:d[fit.value].map(height);
    const samples=[];
    d.centers.forEach((v,j)=>{
      const a=(j+d.left-d.start)/dx;
      if(v!==null&&a>=lo&&a<=hi)samples.push([a,height(v),j]);
    });
    const levels=line.slice(lo,hi+1).concat(samples.map(s=>s[1]));
    const min=Math.floor(Math.min(...levels))-1,max=Math.ceil(Math.max(...levels))+1;
    const w=chart.clientWidth,h=w<500?232:305,L=32,R=w-9,B=h-28;
    if(!w)return;
    const x=a=>L+(R-L)*(a-lo)/size,y=a=>B-(B-12)*(a-min)/(max-min);
    const point=(a,b)=>x(a).toFixed(2)+','+y(b).toFixed(2);
    let svg='';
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
    const points=line.slice(lo,hi+1).map((v,j)=>point(lo+j,v)).join(' ');
    svg+='<path d="'+ref+'" stroke="#2355c9" stroke-width="3.4" fill="none" stroke-linejoin="round"/>'+
      '<polyline points="'+points+'" stroke="#e26113" stroke-width="2.2" stroke-dasharray="6 3" stroke-linejoin="round" fill="none"/>'+
      '<path d="M'+x(i)+' 6V'+B+'" stroke="#58657b" stroke-dasharray="3 3"/>'+
      '<circle cx="'+x(i)+'" cy="'+y(line[i])+'" r="4" fill="#d75408" stroke="white"/>';
    chart.innerHTML='<svg viewBox="0 0 '+w+' '+h+'" aria-hidden="true">'+svg+'</svg>';
    const col=Math.max(0,Math.min(d.centers.length-1,Math.round(d.start+i*dx)-d.left));
    const raw=d.centers[col];
    el('value').textContent=i+'칸 · 인접 열 측정값 '+(raw===null?'가려짐':fixed(height(raw)))+' · 복원값 '+fixed(line[i])+' 눈금';
    at.setAttribute('aria-valuetext',el('value').textContent);
    const s=d.fits[fit.value].odd;
    el('error').textContent='검사용 '+s.n+'개 열의 평균제곱근오차는 '+fixed(s.rmse)+'픽셀입니다. '+s.within+'개 열에서 오차가 1픽셀 이내였습니다.';
    el('prev').disabled=i===0;
    el('next').disabled=i===n;
  }
  function select(){
    const d=traceData[year.value];
    el('source').textContent=(d.year===2026?'윌리엄스가 공개한 다우 비교 그림':'방송 캡처에서 다우로 추정한 그림')+'에서 '+d.values.length+'개 지점의 높이를 복원했습니다. 원래 계산식은 아직 확인되지 않았습니다.';
    el('original').href=d.url;
    at.max=d.values.length-1;
    for(const [id,name,value] of [['low','최저',Math.min(...d.values)],['high','최고',Math.max(...d.values)]]){
      const a=d.values.indexOf(value);
      let b=a;
      while(d.values[b+1]===value)b++;
      const button=el(id);
      button.textContent=name+' '+a+(b===a?'':'~'+b)+'칸 확대';
      button.onclick=()=>{
        fit.value='step';zoom.value='2';at.value=a;draw();
      };
      if(id==='low')at.value=a;
    }
    draw();
  }
  year.onchange=select;
  fit.onchange=zoom.onchange=at.oninput=draw;
  el('prev').onclick=()=>{at.stepDown();draw()};
  el('next').onclick=()=>{at.stepUp();draw()};
  select();
  new ResizeObserver(draw).observe(chart);
})();
