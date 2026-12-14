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
  function reconstruct(example,k){
    let sum=example.q;
    const path=[0],latent=[(sum+.5)/k-.5];
    for(let j=k;j<=example.x.length;j++){
      sum+=example.x.slice(j-k,j).reduce((a,b)=>a+b,0);
      path.push(Math.floor(sum/k));
      latent.push((sum+.5)/k-.5);
    }
    return {...example,k,path,latent};
  }
  function showVotes(vote,inverse,i,axis,d){
    el('switch').textContent=vote?'그림에서 역산한 선 보기':'종가만으로 만든 선 보기';
    if(vote){
      el('error').textContent=axis.cut+' 기준으로 직전 52주가 닮은 해를 골라 그 이듬해 '+vote.years.length+'개 경로의 등락을 합쳤습니다. 5일 후행평균을 누적해 반올림했습니다.';
      el('result').textContent='변곡점 '+vote.hits+'/'+vote.count+' 일치 · 5칸 변화 상관 '+fixed(vote.five)+' · 최대 차이 '+vote.peak+'눈금';
      el('input').textContent='사용한 해는 '+vote.years.join(', ')+'년입니다. 복원 높이와 같은 지점은 '+d.values.length+'개 중 '+vote.equal+'개입니다.';
      return;
    }
    const {k,x,limit,latent,path}=inverse;
    el('error').textContent='그림 전체를 보고 입력을 역산한 예시입니다. 미리 예측한 결과가 아닙니다.';
    el('result').textContent=k+'칸 평균 · 복원 높이 '+d.values.length+'개 모두 일치 · 필요한 최소 입력 범위 ±'+limit+'표';
    const recent=i?x.slice(i-1,i+k-1):[];
    const change=i?'최근 '+k+'칸의 입력 ['+recent.join(', ')+']의 평균 '+fixed(recent.reduce((a,b)=>a+b)/k)+'을 직전 값에 더했습니다. ':'초기 높이를 조정했습니다. ';
    el('input').textContent=change+'반올림 전 '+fixed(latent[i])+' → 표시 '+path[i]+'눈금. 한 표가 한 눈금이고 매 칸마다 정수 입력을 자유롭게 고른다는 가정입니다.';
  }
  let kind='sign';
  const kindButtons=el('kind').querySelectorAll('[data-kind]');
  const labels={sign:'등락 방향',price:'가격 변동 폭',log:'로그 수익률'};
  function showLags(row,model,axis,all){
    const {stop}=row;
    const cases=all[kind],direct=fit.value==='lagdirect';
    const name=direct?'원본 높이를 쓰지 않고 과거 경로를 평균했습니다. 배율은 1, 처음 높이는 0입니다.':
      fit.value==='lagtransfer'?'2023년 전체에서 고른 시차별 비중을 옮겨 앞 절반에서 높이만 맞췄습니다.':
      fit.value==='lagequal'?'모든 해를 똑같이 반영하고 앞 절반에서 배율과 높이를 맞췄습니다.':'앞 절반에서 연도와 비중을 골랐습니다.';
    for(const b of kindButtons){
      b.setAttribute('aria-pressed',String(b.dataset.kind===kind));
      b.disabled=direct&&b.dataset.kind==='sign';
    }
    el('kind-note').textContent={sign:'상승은 +1, 하락은 −1, 보합은 0으로 셉니다.',
      price:'각 해의 첫 가격을 100으로 맞춘 뒤 이웃한 두 칸의 가격 차이를 씁니다.',
      log:'이웃한 두 칸의 종가 비율에 자연로그를 취하고 100을 곱합니다.'}[kind];
    el('error').textContent=name+' '+axis.dates[stop]+'부터의 음영은 평가 구간입니다.';
    el('lag-score').textContent='뒤 절반의 평균 절대 오차 '+fixed(model.mae)+'눈금 · 최대 '+fixed(model.peak)+'눈금';
    const key=fit.value.slice(3);
    const results=Object.entries(all).filter(([,m])=>m[key]).map(([input,m])=>{
      const a=m[key];
      return labels[input]+' '+fixed(a.mae)+'눈금, '+a.hits+'/'+a.count+' 일치';
    });
    el('lag-base').textContent='평균 절대 오차와 5칸 방향 비교 · '+results.join(' / ');
    el('lag-compare').textContent='현재 입력에서 연도를 고르면 평균 오차는 '+fixed(cases.selected.mae)+
      '눈금, 동일 비중으로 배율과 높이만 조절하면 '+fixed(cases.equal.mae)+'눈금입니다. 5칸 변화 상관은 '+
      (model.corr===null?'계산할 수 없습니다.':fixed(model.corr)+'입니다.');
    const total=model.weights.reduce((s,x)=>s+x,0);
    const used=model.weights.map((w,i)=>({w,y:row.year-2-i})).filter(a=>a.w>1e-8).sort((a,b)=>b.w-a.w);
    el('lag-years').textContent=total<1e-8?'앞 절반에서 구한 배율이 0이어서 수평선이 됐습니다.':
      used.length+'개 연도 · 계수 합 '+fixed(total)+' · '+used.map(a=>a.y+'년 '+fixed(100*a.w/total)+'%').join(' / ');
    el('lag-swap').textContent=fit.value==='lagequal'?'연도 선택 결과 보기':'동일 비중과 비교';
  }
  const clocks=[...el('timing').querySelectorAll('[data-clock]')];
  let clock='speed';
  const descriptions={
    plain:'같은 월일에 시작한 5개 해의 경로를 동일 비중으로 합쳤습니다.',
    speed:'과거 52주간 주간 로그 종가의 상관이 가장 높은 시작일과 속도를 해마다 골랐습니다.',
    turn:'과거 52주간 고점과 저점의 시기가 가장 가까운 시작일과 속도를 해마다 골랐습니다.',
    oracle:'원본 앞 절반에 맞춰 759,375개 조합 중 하나를 골랐습니다. 이 방식은 원본이 있어야 합니다.'
  };
  function comparisonRows(type,buttons,selected,row,table=type){
    el(table+'-rows').replaceChildren(...buttons.map(button=>{
      const key=button.dataset[type],m=row.cases[key],active=key===selected;
      button.setAttribute('aria-pressed',String(active));
      const tr=document.createElement('tr'),title=document.createElement('th');
      tr.classList.toggle('is-active',active);
      title.scope='row';title.textContent=button.textContent;tr.append(title);
      if(!m){
        const unavailable=tr.insertCell();
        unavailable.colSpan=2;
        unavailable.textContent='계산 불가';
        return tr;
      }
      tr.insertCell().textContent=m.corr.toFixed(3);
      tr.insertCell().textContent=m.hits+'/'+m.count;
      return tr;
    }));
  }
  const transfers=[...el('pool').querySelectorAll('[data-transfer]')];
  let rule='shift';
  for(const button of transfers)button.onclick=()=>{rule=button.dataset.transfer;draw()};
  function showTransfer(row,m){
    for(const button of transfers)button.disabled=!row.cases[button.dataset.transfer];
    comparisonRows('transfer',transfers,rule,row,'pool');
    const note=rule==='best'?row.year+'년 그림을 보고 '+row.count.toLocaleString('ko-KR')+'개 조합 중 변화 상관이 가장 높은 세 해를 골랐습니다.':
      rule.startsWith('both')?'두 그림을 모두 보고 두 상관 중 낮은 값이 가장 커지는 '+(rule==='bothrank'?'순위':'시차')+'를 골랐습니다.':
      row.source+'년 그림에 가장 잘 맞는 '+(rule==='rank'?'RPO 상관 순위':'시차')+'를 '+row.year+'년에 적용했습니다.'+(row.source>row.year?' 시간 순서를 거슬러 본 대조입니다.':'');
    el('pool-note').textContent=note+' 두 그림 모두 이미 본 자료입니다.';
    el('selected').textContent=m.years.map((k,i)=>k+'년 전 ('+m.ranks[i]+'위)').join(' · ');
    el('legend').textContent='세 해 평균 · 사후 비교';
    el('error').textContent=row.last+'까지 5칸 변화 상관 '+m.corr.toFixed(3)+' · 방향 일치 '+m.hits+'/'+m.count+'회. 원본 산식은 확인되지 않았습니다.';
    el('pool-test').textContent=(row.cases.shift?'':'108년 전 경로가 없어 시차 유지는 계산할 수 없습니다. ')+
      '원본 변화를 다른 날짜로 옮겨 매번 다시 고르면 '+row.controls+'회 중 '+row.above+'회가 실제 위치의 한 해 최적값 이상이었습니다.';
  }
  const pools=[...el('pool').querySelectorAll('[data-pool]')];
  let pool='shifted';
  function showPool(row,m,axis){
    comparisonRows('pool',pools,pool,row);
    const label={auto:'모든 해',decade:'10·20·30…년 전',shifted:'1·11·21…년 전'}[pool];
    el('pool-note').textContent=axis.cut+' 기준으로 '+label+'에 해당하는 '+m.eligible+'개 후보에서 RPO 상관 상위 세 해를 골랐습니다. 아래는 그림 연도에서 거슬러 간 기간과 상관입니다.';
    el('selected').textContent=m.years.map((n,i)=>n+'년 전 '+(100*m.scores[i]).toFixed(1)+'%').join('  /  ');
    el('legend').textContent='유사 연도 3개 평균';
    el('error').textContent='세 방식 모두 '+m.last+'까지 비교했습니다. 원본 변곡점 '+m.turnCount+'개 중 '+m.turnHits+'개가 앞뒤 5칸 안에서 일치했습니다.';
    el('pool-test').textContent='같은 후보에서 세 해를 무작위로 고른 1,000회 중 '+m.random+'회가 이 선 이상의 변화 상관을 보였습니다. 1년 전 경로를 제외하고 그림 끝까지 다시 계산하면 상관은 '+m.complete.corr.toFixed(3)+'입니다.';
  }
  for(const button of pools)button.onclick=()=>{pool=button.dataset.pool;draw()};
  el('pool-run').onclick=()=>replayMode(pool);
  const waves=[...el('waves').querySelectorAll('[data-wave]')];
  let wave='bands';
  function showWaves(row,m,axis){
    const fitted=wave==='oracle';
    comparisonRows('wave',waves,wave,row);
    el('legend').textContent=fitted?'원본 전체에 맞춘 선':'종가만으로 생성한 선';
    el('wave-note').textContent=fitted?
      '원본 전체에서 1,179,616개 조합을 비교하고 진폭·위상과 직선 추세까지 맞췄습니다. 사전 생성에는 쓸 수 없습니다.':
      axis.cut+'까지 약 15년간의 종가에서 추세를 빼고 '+({
        peaks:'진폭이 큰 주기 세 개를 연장했습니다.',
        bands:'긴 주기와 중간, 짧은 주기에서 하나씩 연장했습니다.',
        balanced:'장·중·단기 주기 하나씩을 같은 진폭으로 합쳤습니다.'
      })[wave];
    el('periods').textContent=m.bins.map(k=>(5478/k).toFixed(1)+'일').join('  +  ');
    el('error').textContent='원본 변곡점 '+m.turnCount+'개 중 '+m.turnHits+'개가 5칸 이내에서 일치했습니다. 비교선의 변곡점은 '+m.generated+'개입니다.';
    el('wave-test').textContent=fitted?
      row.transfer.source+'년 그림에서 고른 주기 길이를 이 해로 옮기면 종가로 위상과 진폭을 정할 때 변화 상관은 '+row.transfer.price.toFixed(3)+', 원본을 보고 다시 맞추면 '+row.transfer.refit.toFixed(3)+'입니다.':
      '주기와 진폭을 유지하고 위상만 무작위로 바꾼 1,000회 중 '+m.random+'회의 변화 상관이 이 선 이상이었습니다. 방향은 겹치지 않는 5칸씩 비교합니다.';
    el('wave-run').hidden=fitted;
  }
  for(const button of waves)button.onclick=()=>{wave=button.dataset.wave;draw()};
  el('wave-run').onclick=()=>replayMode(wave);
  function showTiming(row,model,axis){
    const fitted=clock==='oracle';
    el('clock-note').textContent=descriptions[clock];
    el('legend').textContent=fitted?'원본 앞쪽에 맞춘 선':'종가만으로 생성한 선';
    comparisonRows('clock',clocks,clock,row);
    el('error').textContent='음영은 '+axis.dates[row.stop]+'부터입니다. 연간 원본 변곡점 '+model.turnCount+'개 중 '+model.turnHits+'개가 5칸 이내에서 일치했습니다.';
    el('clock-test').textContent='방향은 5칸씩 겹치지 않게 비교합니다. '+(fitted?
      '앞 절반의 5칸 변화 오차는 평균제곱근 기준 '+fixed(model.headRMSE)+'눈금입니다. 뒤 절반은 조합 선택에 쓰지 않았습니다.':
      '다른 5개 해를 무작위로 뽑은 1,000회 중 '+model.better+'회가 이 선 이상의 변화 상관을 보였습니다. 두 그림에서 공통으로 개선된 조정법은 없었습니다.');
    el('clock-inputs').textContent=axis.cut+'까지 '+row.eligible+'개 후보 중 5개를 골랐습니다. '+
      model.settings.map(([date,offset,speed])=>date.slice(0,4)+'년 '+(offset>0?'+':'')+offset+'일 · '+speed+'%').join(' / ');
    el('clock-run').hidden=fitted;
    el('clock-run').textContent=clock==='plain'?'생성기에서 미조정선과 비교':'원본 없이 다시 계산';
  }
  for(const button of clocks)button.onclick=()=>{clock=button.dataset.clock;draw()};
  el('clock-run').onclick=()=>replayMode(clock==='plain'?'speed':clock);
  function replayMode(mode){
    if(mode==='oracle')return;
    const cut=axisData.find(r=>r.year===traceData[year.value].year).cut;
    document.getElementById('generate').dispatchEvent(new CustomEvent('replayTiming',{detail:{cut,mode}}));
    location.hash='generate';
  };
  const stageButtons=[...el('stages').querySelectorAll('[data-stage]')];
  const stageNote={
    last:'여러 해의 가격 변동 폭을 합성하고 5칸 평균을 누적한 뒤 표시할 때만 반올림합니다.',
    change:'각 해의 가격 변화량을 먼저 반올림합니다. 합성한 뒤 5칸 평균을 누적하고 표시 높이를 반올림합니다.',
    height:'각 해의 5칸 평균을 누적한 높이를 먼저 반올림합니다. 여러 해를 합성하고 표시 높이를 반올림합니다.',
    step:'여러 해를 합성한 5칸 평균 변화량을 매 칸 반올림한 뒤 정수로 누적합니다.'
  };
  let stage='last',worst=0;
  function showStages(row,model,d,axis){
    const policy=el('policy').value;
    el('stage-note').textContent='각 해의 첫 가격을 100으로 맞춥니다. '+stageNote[stage];
    el('stage-rows').replaceChildren(...stageButtons.map(button=>{
      const key=button.dataset.stage,m=row.cases[key+policy],active=key===stage;
      button.setAttribute('aria-pressed',String(active));
      const tr=document.createElement('tr');
      tr.classList.toggle('is-active',active);
      const title=document.createElement('th');
      title.scope='row';title.textContent=button.textContent;tr.append(title);
      tr.insertCell().textContent=fixed(m.mae)+'눈금';
      tr.insertCell().textContent=m.hits+'/'+m.count;
      return tr;
    }));
    worst=row.stop;
    for(let j=row.stop;j<model.path.length;j++){
      if(Math.abs(model.path[j]-d.values[j])===model.peak){worst=j;break}
    }
    const note=policy==='fixed'?'원본 높이를 쓰지 않고 평균한 선입니다.':
      policy==='locked'?'마지막에만 반올림할 때 앞 절반에서 구한 비중을 유지했습니다.':
      '각 방식에 맞게 앞 절반에서 비중을 다시 골랐습니다.';
    el('error').textContent=note+' '+axis.dates[row.stop]+'부터 음영 구간의 최대 오차는 '+model.peak+'눈금입니다.';
    el('legend').textContent=policy==='fixed'?'과거 종가 평균선':'앞 절반에 맞춘 선';
  }
  function draw(){
    const d=traceData[year.value],n=d.values.length-1,i=+at.value;
    const poolRow=fit.value==='autoc'?autocData.find(r=>r.year===d.year):null;
    const study=fit.value==='transfer'?transferData.find(r=>r.year===d.year):null;
    if(study&&!study.cases[rule])rule='rank';
    const pooled=study?.cases[rule]??poolRow?.cases[pool];
    const waveRow=fit.value==='spectrum'?spectrumData.find(r=>r.year===d.year):null;
    const spectral=waveRow?.cases[wave];
    const clockRow=fit.value==='timing'?clockfitData.find(r=>r.year===d.year):null;
    const timed=clockRow?.cases[clock];
    const stageRow=fit.value==='stages'?stagesData.find(r=>r.year===d.year):null;
    const staged=stageRow?.cases[stage+el('policy').value];
    const lags=lagsData.find(r=>r.year===d.year);
    const moves=amplitudeData.find(r=>r.year===d.year).cases;
    const all={sign:lags.cases,price:{},log:{}};
    for(const key of ['selected','equal','transfer','direct']){
      all.price[key]=moves['price'+key];all.log[key]=moves['log'+key];
    }
    if(fit.value==='lagdirect'&&kind==='sign')kind='price';
    const lag=fit.value.startsWith('lag')?all[kind][fit.value.slice(3)]:null;
    const axis=axisData.find(r=>r.year===d.year);
    const aligned=({axisW:axis.cases.value,axisE:axis.cases.equal})[fit.value];
    const record=roundingData.find(r=>r.year===d.year);
    const vote=record.paths[fit.value],k=Number(fit.value.slice(5));
    const inverse=fit.value.startsWith('round')?reconstruct(record.examples[k],k):null;
    const test=analogData.cases.find(c=>c.year===d.year);
    const price=['main','every','decade'].includes(fit.value)?test[fit.value]:null;
    const generated=pooled||(spectral&&wave!=='oracle')||(timed&&clock!=='oracle')||vote||aligned||price||fit.value==='lagdirect'||(staged&&el('policy').value==='fixed');
    const t=tripleData.find(c=>c.year===d.year),m=mixData.find(c=>c.year===d.year);
    const trial=fit.value==='mix'?m.fit:fit.value==='partial'?m.prefix:t[fit.value]?.free;
    el('source').textContent=(d.year===2026?'윌리엄스가 공개한 다우 비교 그림':'방송 캡처에서 다우로 추정한 그림')+
      (trial?' · '+(['prefix','partial'].includes(fit.value)?'앞 절반만 보고 맞춘 선입니다. 음영은 가렸던 구간입니다.':'그림 전체를 보고 맞춘 선입니다. 사전 예측에 쓸 수 없습니다.'):
      '에서 '+d.values.length+'개 지점의 높이를 복원했습니다. 원래 계산식은 아직 확인되지 않았습니다.');
    const dx=(d.end-d.start)/n;
    const size=[n,40,12][zoom.value],lo=Math.max(0,Math.min(n-size,i-size/2)),hi=lo+size;
    const height=v=>(d.zero-v)/d.pitch;
    const line=pooled?.path??spectral?.path??timed?.path??staged?.path??lag?.path.map(x=>Math.floor(x+.5))??inverse?.path??vote?.path??aligned?.after.path??trial?.path??price?.path??(fit.value==='step'?d.values:d[fit.value].map(height));
    // A one-year lag runs out before the final ticks. Preserve the original axis.
    const end=pooled?line.length-1:n;
    const pos=j=>j*end/(line.length-1);
    const valueAt=j=>interpolate(line,j*(line.length-1)/end);
    const pts=lo<=end?[[lo,valueAt(lo)]]:[];
    line.forEach((v,j)=>{if(pos(j)>lo&&pos(j)<hi)pts.push([pos(j),v])});
    if(hi<=end)pts.push([hi,valueAt(hi)]);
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
    const boundary=clockRow?.stop??stageRow?.stop??(lag?lags.stop:t.limit);
    if((timed||staged||lag||['prefix','partial'].includes(fit.value))&&hi>=boundary){
      const start=x(Math.max(lo,boundary-.5));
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
      (i<=end?'<circle cx="'+x(i)+'" cy="'+y(valueAt(i))+'" r="4" fill="#d75408" stroke="white"/>':'');
    chart.innerHTML='<svg viewBox="0 0 '+w+' '+h+'" aria-hidden="true">'+svg+'</svg>';
    const col=Math.max(0,Math.min(d.centers.length-1,Math.round(d.start+i*dx)-d.left));
    const raw=d.centers[col];
    const alt=axis.uncertain!=null&&i>=axis.uncertain?' 또는 '+axis.alternative[i-axis.uncertain]:'';
    const time='추정 '+axis.dates[i]+alt;
    el('value').textContent=i+'칸 · '+time+' · 인접 열 측정값 '+(raw===null?'가려짐':fixed(height(raw)))+' · '+(i>end?'계산 범위 밖':(study?'비교값 ':generated?'생성값 ':'복원값 ')+fixed(valueAt(i))+' 눈금');
    at.setAttribute('aria-valuetext',el('value').textContent);
    el('legend').textContent=fit.value==='lagdirect'?'높이 조정 없는 평균선':lag?'앞 절반에 맞춘 선':inverse?'역산 후 반올림':trial?'원본에 맞춘 가격선':generated?'가격으로 생성한 선':'선택한 복원선';
    el('toggle').hidden=!!(inverse||vote||lag||staged||timed||spectral||pooled);
    el('pool').hidden=el('pool-results').hidden=!pooled;
    el('pool-options').hidden=el('pool-links').hidden=!!study;
    el('transfer-options').hidden=el('transfer-report').hidden=!study;
    el('waves').hidden=el('wave-results').hidden=!spectral;
    el('timing').hidden=el('clock-results').hidden=!timed;
    el('stages').hidden=el('stage-results').hidden=!staged;
    el('lags').hidden=!lag;
    el('kind').hidden=!lag;
    el('toggle').textContent=generated?'그림에서 복원':'과거 가격에서 생성';
    el('round').hidden=!(inverse||vote);
    el('axis').hidden=!aligned;
    el('analog').hidden=!price;
    el('limits').hidden=!trial;
    el('half').hidden=!trial;
    if(pooled){
      if(study)showTransfer(study,pooled);
      else showPool(poolRow,pooled,axis);
    }else if(spectral){
      showWaves(waveRow,spectral,axis);
    }else if(timed){
      showTiming(clockRow,timed,axis);
    }else if(staged){
      showStages(stageRow,staged,d,axis);
    }else if(lag){
      showLags(lags,lag,axis,all);
    }else if(inverse||vote){
      showVotes(vote,inverse,i,axis,d);
    }else if(aligned){
      const {before,after,tail}=aligned;
      const grid=axis.grid.find(g=>g.mode===axis.mode);
      el('error').textContent=axis.cut+'까지의 다우 종가로 만든 선입니다. 가격 계산에는 공개 그림을 쓰지 않았습니다.';
      el('spacing').textContent=(axis.mode==='sessions'?'뉴욕증시 거래일':'휴장일을 포함한 월~금')+' 간격 · 2~12월 눈금 오차 '+fixed(grid.rmse)+'픽셀';
      el('compare').textContent='연초와 연말에 맞췄을 때와 날짜별로 맞췄을 때의 5칸 변화 상관은 '+fixed(before.five)+' → '+fixed(after.five)+', 변곡점 일치는 '+before.hits+'/'+before.count+' → '+after.hits+'/'+after.count+'입니다. 두 선을 252칸으로 나눈 뒤 같은 종류의 고점·저점을 앞뒤 5칸까지 짝지었습니다.';
      el('range').textContent=tail?'12월 말부터는 한 칸 차이가 남습니다. 그래프는 거래일로 연장했습니다. 12월부터 평일로 연장하면 상관은 '+fixed(tail.five)+', 변곡점 일치는 '+tail.hits+'/'+tail.count+'입니다.':'방송 캡처에 종목명은 없습니다. 검은 가격 막대와 대조해 다우로 추정했습니다.';
    }else if(trial){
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
    fit.querySelector('[value="lagtransfer"]').disabled=d.year!==2026;
    if(d.year!==2026&&fit.value==='lagtransfer')fit.value='lagselected';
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
  el('policy').onchange=draw;
  for(const button of stageButtons)button.onclick=()=>{stage=button.dataset.stage;draw()};
  el('stage-worst').onclick=()=>{at.value=worst;zoom.value='1';draw();chart.scrollIntoView({block:'center'})};
  fit.onchange=zoom.onchange=at.oninput=draw;
  el('prev').onclick=()=>{at.stepDown();draw()};
  el('next').onclick=()=>{at.stepUp();draw()};
  el('toggle').onclick=()=>{fit.value=el('analog').hidden&&el('axis').hidden?'axisE':'step';draw()};
  el('switch').onclick=()=>{fit.value=fit.value.startsWith('round')?'five':'round5';draw()};
  el('lag-swap').onclick=()=>{fit.value=fit.value==='lagequal'?'lagselected':'lagequal';draw()};
  for(const b of kindButtons)b.onclick=()=>{kind=b.dataset.kind;draw()};
  el('lag-jump').onclick=()=>{
    at.value=lagsData.find(r=>r.year===traceData[year.value].year).stop;
    zoom.value='1';draw();
  };
  el('replay').onclick=()=>{
    const cut=(traceData[year.value].year-1)+'-12-11';
    document.getElementById('generate').dispatchEvent(new CustomEvent('replayDow',{detail:cut}));
    location.hash='generate';
  };
  el('half').onclick=()=>{
    fit.value=({mix:'partial',partial:'mix',whole:'prefix',prefix:'whole'})[fit.value];
    zoom.value='0';
    draw();
  };
  function followLink(){
    if(location.hash==='#transfer'){fit.value='transfer';year.value='0';rule='shift'}
    else if(location.hash==='#yearpool')fit.value='autoc';
    else if(location.hash==='#spectrum')fit.value='spectrum';
    else if(location.hash==='#timing')fit.value='timing';
    else if(location.hash==='#stages')fit.value='stages';
    else if(location.hash==='#amplitude'||location.hash==='#lags'){
      kind=location.hash==='#amplitude'?'price':'sign';
      fit.value='lagselected';
    }
    else if(location.hash==='#rounding')fit.value='round5';
    else if(location.hash==='#axis')fit.value='axisE';
    else if(location.hash==='#mixture')fit.value='mix';
    else if(location.hash==='#analog')fit.value='main';
    else if(location.hash==='#trace')fit.value='step';
    else return;
    zoom.value='0';
    select();
  }
  window.addEventListener('hashchange',followLink);
  if(['#transfer','#yearpool','#spectrum','#timing','#stages','#amplitude','#lags','#rounding','#axis','#mixture','#analog','#trace'].includes(location.hash))followLink();
  else select();
  new ResizeObserver(draw).observe(chart);
})();
