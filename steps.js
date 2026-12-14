// Both plots share a vertical scale and the same settings.
const showSteps=(()=>{
  const el=id=>document.getElementById('st-'+id);
  const controls=['group','type','h','view'].map(el);
  const mean=a=>a.reduce((s,x)=>s+x,0)/a.length;
  const number=v=>v.toFixed(3).replace('-','−');
  let refs,data,loading=false;
  function transform(a,mode){
    const mid=(a.length-1)/2;
    if(mode===1){
      const slope=a.reduce((s,x,i)=>s+(i-mid)*x,0)/a.reduce((s,x,i)=>s+(i-mid)**2,0);
      a=a.map((x,i)=>x-slope*(i-mid));
    }
    if(mode===2)a=a.slice(1).map((x,i)=>x-a[i]);
    const m=mean(a),sd=Math.sqrt(mean(a.map(x=>(x-m)**2)));
    return a.map(x=>(x-m)/sd);
  }
  function plot(pair,scale,mode){
    const x=i=>19+322*i/51,y=v=>92-79*v/scale;
    const ticks=[0,13,26,39].map((j,i)=>
      '<path stroke="#e2e9f2" d="M'+x(j)+' 8V176"/><text x="'+x(j)+'" y="193" fill="#536a83" text-anchor="middle" font-size="13">'+(1+i*3)+'월</text>').join('');
    const lines=pair.map((v,i)=>'<polyline fill="none" stroke="'+(i?'#255bc4':'#b74c1a')+
      '" stroke-width="2.2" points="'+v.map((p,j)=>x(j+(mode===2?1:0))+','+y(p)).join(' ')+'"/>').join('');
    return '<svg viewBox="0 0 360 200" aria-hidden="true">'+ticks+
      '<path d="M19 92H341" stroke="#b8c5d6"/>'+lines+'</svg>';
  }
  function draw(){
    const [group,type,h,mode]=controls.map(c=>c.value);
    const key=[group,type,h].join('-'),index=Number(mode);
    const values=data.charts.map((c,i)=>[refs[i],c.paths[key]].map(v=>transform(v,index)));
    const scale=Math.max(...values.flat(2).map(Math.abs));
    el('charts').innerHTML=data.charts.map((c,i)=>{
      const years=c.groups[group],desc=years.length>6?years.at(-1)+'~'+years[0]+'년':years.join(' · ');
      return '<figure><figcaption>'+c.year+'년 <b>상관 '+number(c.stats[key][index])+'</b></figcaption>'+
        plot(values[i],scale,index)+'<small>참조 '+desc+'</small></figure>';
    }).join('');
    const rank=1+Object.values(data.charts[0].stats).filter(v=>v[2]>data.charts[0].stats[key][2]).length;
    const method=type==='price'?'첫 주 대비 등락률을 평균합니다.':
      (type==='day'?'하루':'한 주')+'마다 오르면 +1, 내리면 −1, 보합이면 0으로 더한 뒤 평균합니다.';
    const similar=group==='rank'||group.startsWith('near');
    el('info').textContent='2023년 주간 변화량 상관 '+rank+'위 / 108개. '+method+
      (similar?' 각 연도 직전 52주의 추세를 뺀 로그 종가로 유사도를 계산합니다.':'')+
      (group==='rank'?' 표기 순서대로 5·4·3·2·1의 가중치를 줍니다.':'');
    const rows=data.tests.filter(t=>t.year>=2024);
    const count=k=>rows.reduce((s,t)=>s+t.hits[k],0);
    const rises=rows.reduce((s,t)=>s+t.chosen.slice(0,48).filter((v,i)=>i%4===0&&v<t.chosen[i+4]).length,0);
    el('check').textContent='2023년 1위 조합의 가격 검증 · 2024~2026년 4주 구간 '+rows.length*12+
      '개 중 '+rises+'개에서 상승을 예상했습니다. 방향 적중은 '+count('chosen')+'회, 매번 상승을 예상하면 '+count('up')+'회였습니다. 매매 신호로 쓰지 않습니다.';
  }
  function reset(){
    [...data.selected.split('-'),'1'].forEach((v,i)=>controls[i].value=v);
    draw();
  }
  return function(annual){
    if(data||loading)return;
    loading=true;
    refs=[annual.archive.trace,annual.lines[0].trace];
    const script=document.createElement('script');
    script.src='steps-data.js';
    script.onload=()=>{
      data=stepData;
      controls.forEach(c=>c.onchange=draw);
      el('default').onclick=reset;
      el('loading').hidden=true;
      el('body').hidden=false;
      reset();
    };
    script.onerror=()=>{
      loading=false;
      el('loading').textContent='비교 자료를 불러오지 못했습니다. 다른 연도를 선택한 뒤 다시 열어 주세요.';
    };
    document.head.append(script);
  };
})();
