// The video measurements are only used for the comparison, never for generation.
function mountBlend(panel,data,selector){
  panel.innerHTML=`
    <style>
      #blend{scroll-margin-top:258px;background:#f6f9ff;border:1px solid #dbe5f6;border-radius:14px;margin:12px 0;padding:14px;min-width:0}
      #blend .mix-top{display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap}
      #blend h3{margin:0;font-size:18px;font-weight:700;letter-spacing:-.04em}
      #blend #mix-time{margin:0;width:auto;font-size:14px}
      #blend .mix-key{display:flex;gap:16px;align-items:center;font-size:13px;flex-wrap:wrap;margin:12px 0 3px}
      #blend .mix-key span:before{content:'';display:inline-block;width:18px;border-top:3px solid #1555d2;vertical-align:middle;margin-right:5px}
      #blend .mix-key span+span:before{border-top:3px dashed #ce5200}
      #mix-graph svg{width:100%;display:block;height:auto}
      #mix-graph svg text{fill:#546680;font:12px system-ui;stroke:none}
      #blend p{font-size:13px;line-height:1.55;margin:8px 0}
      #blend #mix-score{font-size:14px;color:#123e8d;font-weight:650;font-variant-numeric:tabular-nums}
      #blend table{font-size:14px;font-variant-numeric:tabular-nums;width:100%;border-collapse:collapse}
      #blend th,#blend td{padding:7px 4px;text-align:right;border-bottom:1px solid #dbe5f6}
      #blend tr>:first-child{text-align:left}
      #blend tr.is-active>*{background:#dfebff;color:#123e8d;font-weight:700}
      #blend th button{display:block;width:100%;text-align:left;border:0;color:inherit;background:transparent;font:inherit;padding:3px 0;min-height:30px;text-decoration:underline;text-underline-offset:3px}
      #blend .mix-grid{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(300px,1fr);gap:18px;align-items:center}
      #blend a{font-size:13px;color:#184eaf}
      @media(max-width:840px){#blend .mix-grid{grid-template-columns:1fr;gap:4px}}
      @media(max-width:500px){#blend{padding:10px}#blend table{font-size:12px}#blend .mix-key{font-size:12px;gap:8px}#blend h3{font-size:16px}}
    </style>
    <div class="mix-top">
      <h3>제작사 합성선과 겹쳐 보기</h3>
      <select id="mix-time" aria-label="영상 시점">
        <option value="356">5분 56초</option><option value="357">5분 57초</option><option value="359">5분 59초</option>
      </select>
    </div>
    <p>같은 S&amp;P 500 합성선을 세 시점에서 측정했습니다. 기준선 왼쪽에서 높이와 배율을 맞추고 오른쪽만 비교했습니다.</p>
    <div class="mix-grid">
      <div>
        <div class="mix-key"><span>영상 측정값</span><span id="mix-key"></span></div>
        <div id="mix-graph" role="img" aria-label="기준선 오른쪽의 영상 측정값과 재현선"></div>
        <p id="mix-score" aria-live="polite"></p>
      </div>
      <table>
        <thead><tr><th scope="col">합성 방식</th><th scope="col">평균 오차</th><th scope="col">변화 상관</th></tr></thead>
        <tbody id="mix-table"></tbody>
      </table>
    </div>
    <p>오차는 영상 픽셀, 상관은 가로 5픽셀씩 이동한 높이 변화로 계산합니다. 동일 비중과 252일 평균 기준은 오차가 가까워 원래 공식을 특정하기 어렵습니다.</p>
    <div class="pg-row">
      <a id="mix-video" target="_blank" rel="noopener">영상에서 확인 ↗</a>
      <a href="https://github.com/box3101/chip-note/blob/main/method/blend.md">다우 연간선 적용 결과 ↗</a>
    </div>`;
  const el=k=>panel.querySelector('#mix-'+k);
  const labels={equal:'동일 비중',mean:'252일 평균 기준',geometric:'기하평균',correlation:'상관 비례',raw:'원시 종가 합산'};
  const graph=el('graph');
  let rule='equal';
  function draw(){
    if(panel.hidden)return;
    const w=graph.clientWidth;
    if(!w)return;
    const row=data.screens.find(r=>r.year===+el('time').value),m=row.cases[rule];
    const h=w<390?214:250;
    const values=row.measured.filter(Number.isFinite).concat(m.line);
    const min=Math.min(...values),span=Math.max(...values)-min;
    const x=i=>10+(w-20)*i/(row.measured.length-1),y=v=>12+(h-48)*(v-min)/span;
    function line(a){
      return a.map((v,i)=>v==null?'':(a[i-1]==null?'M':'L')+x(i).toFixed(1)+' '+y(v).toFixed(1)).join('');
    }
    const grid=[0,.25,.5,.75,1].map(k=>'<path stroke="#d4dfef" d="M10 '+y(min+k*span)+'H'+(w-10)+'"/>').join('');
    const days=Math.round((row.first+row.measured.length-1-row.origin)/row.scale);
    graph.innerHTML='<svg viewBox="0 0 '+w+' '+h+'" aria-hidden="true">'+grid+
      '<path fill="none" stroke="#1555d2" stroke-width="3" d="'+line(row.measured)+'"/>'+
      '<path fill="none" stroke="#ce5200" stroke-width="2.2" stroke-dasharray="5 3" d="'+line(m.line)+'"/>'+
      '<text x="10" y="'+(h-10)+'">기준선 직후</text><text text-anchor="end" x="'+(w-10)+'" y="'+(h-10)+'">약 '+days+'일 뒤</text></svg>';
    el('key').textContent=labels[rule];
    el('score').textContent=m.n+'열 · 평균 오차 '+m.mae.toFixed(2)+'픽셀 · 높이 상관 '+m.level.toFixed(3);
    el('video').href='https://timingsolution.com/Temp1/oct_8.mp4#t='+row.year;
    el('table').replaceChildren(...Object.entries(labels).map(([k,title])=>{
      const tr=document.createElement('tr'),th=document.createElement('th'),a=row.cases[k];
      tr.dataset.id=k;tr.classList.toggle('is-active',rule===k);
      const button=document.createElement('button');
      button.type='button';button.textContent=title;
      button.setAttribute('aria-pressed',String(rule===k));
      button.onclick=()=>{
        selector.value=k;
        selector.dispatchEvent(new Event('change'));
        el('table').querySelector('.is-active button')?.focus({preventScroll:true});
      };
      th.scope='row';th.append(button);tr.append(th);
      tr.insertCell().textContent=a.mae.toFixed(2)+'px';
      tr.insertCell().textContent=a.five.toFixed(3);
      return tr;
    }));
  }
  el('time').onchange=draw;
  new ResizeObserver(draw).observe(graph);
  return k=>{rule=k;draw()};
}
