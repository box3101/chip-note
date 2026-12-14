(() => {
  const panel=document.getElementById('continuation'),el=k=>document.getElementById('ct-'+k);
  const year=el('year'),group=el('group'),event=el('case');
  const fmt=v=>(v<0?'−':v>0?'+':'')+Math.abs(v).toFixed(2)+'%';
  const median=a=>{
    const v=a.map(c=>c.ret).sort((x,y)=>x-y);
    return (v[Math.floor(v.length/2)]+v[Math.floor((v.length-1)/2)])/2;
  };
  let study,loading=false,cases=[];
  function cards(c){
    const {sox,rate,gold,oil}=c.us;
    const dir=a=>a[3]>a[1]?'↑':a[3]<a[1]?'↓':'→';
    const labels=[
      ['추정 주기선 B',c.flags[0]?'상승':'하락 또는 보합','참조일 '+c.refs.join(' → ')],
      ['미국 SOX',fmt(100*(sox[3]/sox[1]-1)),sox[2]+'까지 63거래일'],
      ['거시 여건','금리'+dir(rate)+' 금'+dir(gold)+' 유가'+dir(oil),
        [...new Set([rate[2],gold[2],oil[2]])].join(' · ')+' 기준 21거래일간 2개 이상 하락 시 충족']
    ];
    if(c.flow){
      const flows=c.flow.map(a=>a.reduce((x,y)=>x+y).toLocaleString('ko-KR')+'주');
      labels.push(['기관·외국인 합산',c.flags[3]?'두 구간 순매수':'순매수 미지속',c.through+'까지 10일씩 '+flows.join(' → ')]);
    }
    return labels.map(([title,value,info],i)=>'<div class="ct-card"><span>'+title+'</span><b class="'+
      (c.flags[i]?'ct-yes':'')+'">'+value+'</b><span>'+info+'</span></div>').join('');
  }
  function winter(){
    const w=study.winters.find(x=>x.date.startsWith(year.value));
    el('winter').innerHTML=cards(w);
    el('result').textContent=w.date+' 기준 '+w.flags.filter(Boolean).length+'/3개 충족 · '+(w.pass?'상승 분류':'상승 기준 2개 미달')+' · '+
      (w.end?w.end+' 실제 등락률 '+fmt(w.ret):'2027년 2월 15일 결과는 미정입니다.');
  }
  function example(){
    const c=cases[event.selectedIndex];
    if(!c)return;
    el('signs').innerHTML=cards(c);
    el('detail').textContent=c.date+' 판단 · '+c.flags.filter(Boolean).length+'/4개 충족 · 64일째 시가에서 '+
      c.end+' 종가까지 '+fmt(c.ret)+' · 최대 낙폭 '+fmt(c.mdd);
    el('ref').textContent='B식은 132거래일 전을 참조해 급락 58거래일 전부터 급락 5거래일 뒤까지의 흐름을 다시 보여줍니다.'+
      (c.profit==null?'':' 진입 때 확인한 직전 분기 영업이익은 전 분기보다 '+(c.profit?'개선됐습니다.':'개선되지 않았습니다.'));
  }
  function display(){
    const k=group.value;
    cases=study.cases.filter(c=>{
      const code=c.id.slice(0,6);
      return c.bounce&&c.pass!=null&&(k==='all'||k===code||(k==='extra'&&!c.core)||
        (k==='others'&&c.core&&!['000660','005930'].includes(code)));
    }).sort((a,b)=>b.id.slice(6).localeCompare(a.id.slice(6)));
    const bar=(name,a)=>{
      if(!a.length)return '<div>'+name+'<span></span><strong>사례 없음</strong><b>—</b></div>';
      const n=a.filter(c=>c.ret>0).length,pct=100*n/a.length;
      return '<div>'+name+'<span><i style="width:'+pct+'%"></i></span><strong>'+n+'/'+a.length+' ('+pct.toFixed(1)+'%)</strong><b>'+fmt(median(a))+'</b></div>';
    };
    el('bars').innerHTML=bar('전체',cases)+bar('3개 이상',cases.filter(c=>c.pass))+bar('2개 이하',cases.filter(c=>!c.pass));
    const ratio=cases.reduce((n,c)=>n+c.control[0]/c.control[1],0)/cases.length;
    el('bias').textContent='B식이 상승한 경우는 '+cases.filter(c=>c.flags[0]).length+'/'+cases.length+
      '건입니다. 같은 종목과 해의 전체 거래일에서 이 비율은 평균 '+(ratio*100).toFixed(1)+'%였습니다.';
    event.replaceChildren(...cases.map(c=>new Option(c.id.slice(6)+' · '+study.names[c.id.slice(0,6)],c.id)));
    if(k==='all'||k==='000660')event.value='0006602025-04-11';
    example();
  }
  function load(){
    if(!panel.open||study||loading)return;
    loading=true;
    const script=document.createElement('script');
    script.src='continuation-data.js';
    script.onload=()=>{
      study=continuationData;
      const done=study.winters.filter(w=>w.end);
      const count=done.filter(w=>w.pass===(w.ret>0)).length;
      el('check').textContent='지난 '+done.length+'번의 겨울 중 방향을 맞힌 횟수는 '+count+'번, 매번 상승을 예상했을 때는 '+
        done.filter(w=>w.ret>0).length+'번이었습니다. 이 조합의 예측 우위는 확인되지 않았습니다.';
      year.replaceChildren(...study.winters.slice().reverse().map(w=>{
        const y=w.date.slice(0,4);
        return new Option(y+'년 12월 → '+(+y+1)+'년 2월',y);
      }));
      winter();
      display();
      el('loading').hidden=true;
      el('body').hidden=false;
    };
    script.onerror=()=>{loading=false;el('loading').textContent='자료를 불러올 수 없습니다. 닫았다가 다시 열어 주세요.'};
    document.head.append(script);
  }
  function reveal(){
    if(location.hash!=='#continuation')return;
    panel.open=true;
    requestAnimationFrame(()=>panel.scrollIntoView({behavior:'instant'}));
  }
  year.onchange=winter;
  group.onchange=display;
  event.onchange=example;
  panel.ontoggle=load;
  window.addEventListener('hashchange',reveal);
  reveal();
  load();
})();
