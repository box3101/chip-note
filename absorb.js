(() => {
  const panel=document.getElementById('absorb'), el=id=>document.getElementById('ab-'+id);
  const stock=el('stock'), rule=el('rule'), event=el('event'), slider=el('day'), plot=el('chart');
  const pct=x=>x==null?'—':(x<0?'−':x>0?'+':'')+Math.abs(x).toFixed(2)+'%';
  const shares=x=>(x>0?'+':'')+x.toLocaleString('ko-KR')+'주';
  const notes={
    first:'두 조건이 처음 맞은 날을 찾아요.',
    two:'전날도 기관이 순매수한 첫날을 찾아요.',
    turn:'급락 다음 날부터 관찰해 전날 기관 수량이 0 이하였던 첫 전환을 찾아요.',
    cross:'외국인이 같은 날 순매도한 경우예요.',
    speed:'최근 3일 거래량 대비 기관 순매수가 양수이면서 직전 3일보다 커진 경우예요.',
    absorb:'거래량이 직전 20일 평균의 1.5배 이상이고 장중 전일 종가를 밑돌았다가 종가로 회복한 경우예요.'
  };
  const company=el('company');
  let data,rows=[],cases=[],loading=false;
  function listCases(){
    cases=rows.filter(r=>r.code===company.value);
    event.replaceChildren(...cases.map(r=>new Option(r.origin+(company.hidden?' · '+data.names[r.code]:''),r.code+'/'+r.origin)));
    slider.value=11;
    render();
  }
  function render(){
    if(!panel.open||!cases.length||!plot.clientWidth)return;
    const r=cases[event.selectedIndex], d=Number(slider.value), k=d-1, hit=r.hit[rule.value];
    const seen=hit&&hit<=k, w=plot.clientWidth;
    const x=i=>56+(w-68)*i/11;
    const close=r.close.slice(0,d+1), inst=r.inst.slice(0,d), foreign=r.foreign.slice(0,d);
    const line=(x1,y1,x2,y2,color)=>'<path d="M'+x1+' '+y1+'L'+x2+' '+y2+'" stroke="'+color+'"/>';
    const label=(a,b,text,anchor='end')=>'<text x="'+a+'" y="'+b+'" text-anchor="'+anchor+'" fill="#556981" font-size="11">'+text+'</text>';
    let svg='';
    for(let i=0;i<=11;i++){
      svg+=line(x(i),10,x(i),219,i===d?'#97a9cd':'#edf1f7')+label(x(i),238,i||'급락','middle');
    }
    const mark=(a,b,c)=>'<circle cx="'+a+'" cy="'+b+'" r="3" fill="'+c+'"/>';
    function lines(series,top,format){
      const limit=Math.max(1,...series.flatMap(([values])=>values.map(Math.abs)))*1.05;
      const y=v=>top+45-45*v/limit;
      for(const v of [limit,0,-limit]){
        svg+=line(55,y(v),w-10,y(v),v?'#e6ecf5':'#bccadf')+label(49,y(v)+4,v?format(v):'0');
      }
      for(const [values,color] of series){
        svg+='<polyline fill="none" stroke="'+color+'" stroke-width="2.3" stroke-linejoin="round" points="'+
          values.map((v,i)=>x(i)+','+y(v)).join(' ')+'"/>'+mark(x(values.length-1),y(values.at(-1)),color);
      }
      if(seen)svg+=mark(x(hit),y(series[0][0][hit]),'#162f53');
    }
    lines([[close,'#355ec1']],12,v=>v.toFixed(1)+'%');
    lines([[inst,'#008374'],[foreign,'#c3561a']],127,v=>Math.abs(v)>=10000?(v/10000).toFixed(1)+'만':Math.round(v)+'주');
    plot.innerHTML='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '+w+' 244">'+svg+'</svg>';
    const state=seen?hit+'일째 수급으로 '+(hit+1)+'일째 확인':k>=8?'8일 내 신호 없음':'아직 신호 없음';
    el('label').textContent=r.dates[d]+' · '+d+'일째 종가 '+pct(close[d])+' · '+state;
    const text=k?r.dates[k]+'까지 기관 '+shares(inst[k])+', 외국인 '+shares(foreign[k])+' 누적. 당일 거래량은 직전 20일 평균의 '+r.ratio[k].toFixed(2)+'배예요.':'급락 이후 첫날입니다. 아직 전일까지 확인할 수 있는 급락 후 수급은 없어요.';
    let note='';
    if(d===11){
      note=' 10일 합계는 '+(r.buy?'순매수':'0 이하')+'입니다. ';
      if(hit){
        const trade=r.trades[hit+2];
        note+=r.dates[hit+2]+' 조기 진입 '+pct(trade[0])+' · 12일째 무조건 진입 '+pct(r.trades[12][0])+' ('+r.end+' 청산).';
        if(!r.buy&&rule.value==='two'){
          const change=100*((100+r.open[12])/(100+r.open[hit+2])-1);
          note+=' 10일 수급을 재확인하고 '+r.dates[12]+' 시가에 청산했다면 '+pct(change)+'입니다.';
        }
      }else note+=r.buy?'10일을 기다리면 '+r.dates[12]+' 진입 후 '+pct(r.trades[12][0])+'입니다.':'두 방식 모두 진입하지 않았어요.';
    }else note=' 슬라이더를 11일째까지 옮기면 사후 수익률을 볼 수 있어요.';
    el('case').textContent=text+note;
  }
  function update(reset=true){
    const value=stock.value, key=rule.value;
    if(reset){
      rows=data.rows.filter(r=>value==='extra'?!r.core:value==='other'?r.core&&!['000660','005930'].includes(r.code):r.code===value)
        .sort((a,b)=>b.origin.localeCompare(a.origin)||a.code.localeCompare(b.code));
      const codes=[...new Set(rows.map(r=>r.code))].sort((a,b)=>data.names[a].localeCompare(data.names[b],'ko'));
      company.hidden=codes.length===1;
      company.parentElement.style.display=company.hidden?'flex':'';
      company.replaceChildren(...codes.map(c=>new Option(data.names[c],c)));
      listCases();
    }
    const s=absorption.analyze(rows,key);
    el('note').textContent='급락 다음 날부터 8일 동안 기관 당일 순매수와 누적 순매수가 모두 양수인 날을 봅니다. '+notes[key]+' 수급은 다음 거래일에 확인하고 그다음 시가로 진입합니다.';
    const matched=s.matched;
    el('paired').textContent=stock.selectedOptions[0].text+' 전체 '+rows.length.toLocaleString('ko-KR')+'건 중 '+(matched.n?'신호가 나온 '+matched.n+'건에서 '+matched.better+'건은 12일째보다 진입가가 낮았어요. 판단일까지 급락일 종가를 한 번도 넘지 못한 경우는 '+s.before.n+'건입니다.':'조건을 충족한 사례가 없어요.');
    const tab=[['조기 진입',s.early],['돌파 확인',s.confirmed],['10일 대기',s.wait],['조건 없이 진입',s.always]];
    if(key==='two')tab.push(['10일 재확인*',s.recheck]);
    el('table').innerHTML='<table><thead><tr><th>방식</th><th>상승</th><th>중앙값</th><th>전체 평균</th></tr></thead><tbody>'+
      tab.map(([name,a])=>'<tr><th scope="row">'+name+'</th><td>'+(a.n?a.up+'/'+a.n:'—')+'</td><td>'+pct(a.median)+'</td><td>'+pct(a.cash)+'</td></tr>').join('')+'</tbody></table>';
    const msg=s.yes.n?'신호 후 10일 누적은 '+s.yes.buy+'/'+s.yes.n+'건, 별도 11~20일 수급은 '+s.yes.follow+'/'+s.yes.valid+'건이 순매수였어요. 조기 진입 최악의 최대 낙폭은 '+pct(s.early.worst)+'입니다. ':'';
    el('result').textContent=msg+'돌파는 판단일부터 11일째까지 직전 5일 최고 종가를 넘은 뒤 다음 시가로 진입합니다. 10일 대기는 누적 순매수 때만, 조건 없는 진입은 매번 12일째 시가로 삽니다. 만기는 12일째부터 63번째 종가입니다. 전체 평균은 미진입 0%를 포함합니다.'+
      (key==='two'?' *재확인은 10일 합계가 0 이하면 조기 진입분을 12일째 시가에 팔고, 조기 신호가 없어도 합계가 양수면 그때 삽니다. 결과를 보고 추가한 탐색입니다.':'');
    render();
  }
  function load(){
    if(!panel.open||loading)return;
    if(data){render();return}
    el('note').textContent='급락 이후 거래일별 자료를 불러오는 중입니다.';
    loading=true;
    const script=document.createElement('script');
    script.src='absorb-data.js';
    script.onload=()=>{data=absorbData;loading=false;update()};
    script.onerror=()=>{loading=false;el('note').textContent='자료를 가져오지 못했습니다. 닫았다가 다시 열어 주세요.'};
    document.head.append(script);
  }
  function reveal(){
    if(location.hash!=='#absorb')return;
    panel.open=true;
    requestAnimationFrame(()=>panel.scrollIntoView({behavior:'instant'}));
  }
  panel.ontoggle=load;
  stock.onchange=()=>{if(data)update()};
  company.onchange=listCases;
  rule.onchange=()=>{if(data)update(false)};
  event.onchange=()=>{slider.value=11;render()};
  slider.oninput=render;
  plot.onclick=e=>{slider.value=Math.round(11*(e.clientX-plot.getBoundingClientRect().left-56)/(plot.clientWidth-68));render()};
  new ResizeObserver(render).observe(plot);
  reveal();
  load();
  window.addEventListener('hashchange',reveal);
})();
