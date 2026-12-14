(()=>{
  const panel=document.getElementById('entry'),el=k=>document.getElementById('en-'+k);
  const rule=el('rule'),era=el('era'),hold=el('hold'),event=el('case');
  const labels={fearBuy:'공포 + 기관',three:'공포 + 기관 + 돌파',four:'공포 + 기관 + 돌파 + 주기선',
    buy:'기관 순매수',fear:'극단적 공포',turn:'2주 종가 돌파',cycle:'주기선 상승',confirm:'기관 + 돌파'};
  const pct=x=>(x>0?'+':'')+x.toFixed(2).replace('-','−')+'%';
  const avg=a=>a.reduce((s,v)=>s+v,0)/a.length;
  const med=a=>{const b=[...a].sort((x,y)=>x-y);return (b[Math.floor((b.length-1)/2)]+b[Math.floor(b.length/2)])/2};
  const when=j=>j?j+'주 뒤':'급락 직후';
  const week=Array.from({length:9},(_,i)=>i);
  let data,cases;
  function drawBars(means){
    const top=Math.max(0,...means),bottom=Math.min(0,...means);
    const scale=98/(top-bottom||1);
    el('bars').replaceChildren(...means.map((v,i)=>{
      const b=document.createElement('button');
      b.type='button';
      b.setAttribute('aria-label',when(i)+' 진입 평균 '+pct(v));
      b.setAttribute('aria-pressed',String(rule.value===String(i)));
      b.innerHTML='<span>'+v.toFixed(1).replace('-','−')+'</span><span class="en-track"><i style="height:'+
        Math.abs(v)*scale+'px;bottom:'+((Math.min(v,0)-bottom)*scale)+'px"></i></span><b>'+(i?i+'주':'즉시')+'</b>';
      b.onclick=()=>{rule.value=String(i);render();el('bars').children[i].focus({preventScroll:true})};
      return b;
    }));
  }
  function exits(trades){
    const line=(title,k)=>{
      const returns=trades.map(t=>t[k]?.ret??t.r63);
      const count=k?trades.filter(t=>t[k]).length:0;
      return '<tr><th scope="row">'+title+'</th><td>'+count+'</td><td>'+pct(avg(returns))+'</td><td>'+pct(med(returns))+
        '</td><td>'+returns.filter(x=>x<=-20).length+'</td></tr>';
    };
    el('exit-table').innerHTML='<p>각각 진입가보다 10% 이상 하락하거나 직전 20거래일 최저 종가를 밑돈 첫 종가를 확인한 뒤 다음 시가에 팝니다. 매도 뒤에는 현금으로 둡니다.</p>'+
      '<table><thead><tr><th>방식</th><th>조기<br>청산</th><th>평균</th><th>중앙값</th><th>20% 이상<br>손실</th></tr></thead><tbody>'+
      line('63일 보유','')+line('10% 하락','stop')+line('20일 저점 이탈','trend')+'</tbody></table>';
    const down=trades.filter(t=>t.low<0),back=down.filter(t=>t.recovery!==null);
    el('risk').textContent='63일 보유 시 진입가 대비 최악 '+pct(Math.min(...trades.map(t=>t.low)))+
      ', 고점 대비 최대 낙폭 '+pct(Math.min(...trades.map(t=>t.mdd)))+'입니다. 진입가를 밑돈 '+down.length+'건 중 '+back.length+
      '건이 최저점 이후 진입가를 회복했습니다.'+(back.length?' 회복까지 중앙값은 '+med(back.map(t=>t.recovery))+'거래일입니다.':'');
  }
  function detail(){
    const item=cases[event.value];
    el('history').hidden=!item;
    if(!item){el('detail').textContent='해당 사례가 없습니다.';return}
    const {r,t,j}=item,end=hold.value==='common'?r.trades[0].end:t.end;
    const status=v=>v===null?'미확인':v?'충족':'미충족';
    el('days').innerHTML=r.trades.map((a,i)=>{
      const signs=[a.fear,a.buy,a.turn,a.cycle].map(v=>v===null?'?':v?'○':'×').join(' ');
      return '<tr'+(i===j?' class="en-selected"':'')+'><th scope="row">'+a.date.slice(2)+'</th><td>'+signs+
        '</td><td>'+a.open.toLocaleString('ko-KR')+'</td><td>'+pct(a[hold.value])+'</td></tr>';
    }).join('');
    el('detail').innerHTML='<b>'+data.names[r.code]+' · '+r.origin+' 첫 급락</b><p>'+when(j)+' '+t.date+' 판단 · 첫 공포 '+
      (t.fearDay||status(t.fear))+'</p><p>기관 '+status(t.buy)+' · 돌파 '+status(t.turn)+' · 주기선 '+status(t.cycle)+
      '</p><p>'+t.start+' 시가 → '+end+' 종가 · <b>'+pct(t[hold.value])+'</b></p><p>즉시 진입 대비 매입가 '+
      pct(100*(t.open/r.trades[0].open-1))+' · 이 사례의 즉시 진입 수익률 '+pct(r.trades[0].r63)+'</p>';
  }
  function render(){
    const key=rule.value,metric=hold.value;
    const rows=data.rows.filter(r=>({all:true,early:r.origin<'2022',late:r.origin>='2022',omit:!r.origin.startsWith('2020')})[era.value]);
    const means=week.map(i=>avg(rows.map(r=>r.trades[i][metric])));
    el('hint').textContent='조건 없이 진입한 '+rows.length+'건의 평균(%)입니다. 막대를 누르면 해당 주의 성과를 봅니다. '+
      (metric==='common'?'즉시 진입한 날부터 63번째 거래일에 함께 팝니다.':'각각 진입한 날부터 63번째 거래일에 팝니다.');
    drawBars(means);
    const dynamic=Object.hasOwn(labels,key);
    cases=rows.map(r=>{const j=dynamic?r.signals[key]:Number(key);return {r,j,t:r.trades[j]}})
      .filter(x=>x.t).sort((a,b)=>a.t[metric]-b.t[metric]);
    const n=cases.length;
    const trades=cases.map(x=>x.t),values=trades.map(t=>t[metric]);
    el('title').textContent=dynamic?labels[key]+' · 0~8주 중 첫 충족':when(Number(key))+' 진입';
    const card=(t,x)=>'<div>'+t+'<b>'+x+'</b></div>';
    el('result').innerHTML=n?card('상승',values.filter(v=>v>0).length+'/'+n)+card('평균',pct(avg(values)))+card('중앙값',pct(med(values))):'사례 없음';
    el('exits').hidden=metric!=='r63'||!n;
    el('cash').textContent=dynamic?'진입 '+n+'건 · 신호 없는 '+(rows.length-n)+'건을 현금 0%로 포함하면 전체 평균은 '+
      pct(values.reduce((s,x)=>s+x,0)/rows.length)+'입니다.':'즉시 진입보다 저렴한 시가 '+cases.filter(x=>x.t.open<x.r.trades[0].open).length+
      '건, 더 높은 시가 '+cases.filter(x=>x.t.open>x.r.trades[0].open).length+'건입니다.';
    el('compare').textContent=n?'20% 이상 상승 '+values.filter(v=>v>=20).length+'건 · 20% 이상 하락 '+values.filter(v=>v<=-20).length+
      '건. '+(dynamic?'진입까지 중앙값 '+med(cases.map(x=>x.j))+'주입니다. 같은 주차 비중으로 전체 종목에 진입한 평균은 '+
      pct(avg(cases.map(x=>means[x.j])))+'입니다.':'즉시 진입 평균은 '+pct(means[0])+'입니다.'):'';
    if(!el('exits').hidden)exits(trades);
    event.replaceChildren(...cases.map(({r,t},i)=>new Option(r.origin+' · '+data.names[r.code]+' '+pct(t[metric]),i)));
    event.disabled=!n;
    detail();
  }
  function load(){
    el('load').textContent='진입 시점별 결과를 불러오고 있습니다.';
    const script=document.createElement('script');
    script.src='entry-data.js';
    script.onload=()=>{
      data=entryData;
      rule.replaceChildren(...Object.entries(labels).map(([k,v])=>new Option(v,k)),...week.map(j=>new Option(when(j),j)));
      rule.onchange=era.onchange=hold.onchange=render;
      event.onchange=detail;
      render();
      el('body').hidden=false;
      el('load').hidden=true;
    };
    script.onerror=()=>{
      el('load').innerHTML='자료를 불러오지 못했습니다. <button type="button">다시 시도</button>';
      el('load').querySelector('button').onclick=load;
    };
    document.head.append(script);
  }
  const observer=new IntersectionObserver(entries=>{
    if(entries.some(e=>e.isIntersecting)){observer.disconnect();load()}
  },{rootMargin:'500px'});
  observer.observe(panel);
})();
