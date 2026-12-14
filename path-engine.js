// No imports, storage, network, or chart input. Dates are integer UTC days.
function makePricePath(){
  const unit=86400000,iso=d=>new Date(d*unit).toISOString().slice(0,10);
  function day(s){
    const t=Date.parse(s+'T00:00:00Z')/unit;
    if(!Number.isInteger(t)||iso(t)!==s)throw Error('날짜는 YYYY-MM-DD 형식이어야 합니다.');
    return t;
  }
  function shift(d,years){
    const a=new Date(d*unit),y=a.getUTCFullYear()+years,m=a.getUTCMonth();
    return Date.UTC(y,m,Math.min(a.getUTCDate(),new Date(Date.UTC(y,m+1,0)).getUTCDate()))/unit;
  }
  function unpack({days,moves}){
    let d=0,s=0;
    return days.map((gap,i)=>[d+=gap,(s+=moves[i])/1e6]);
  }
  function csv(text){
    const lines=text.trim().split(/\r?\n/).filter(s=>s.trim());
    const cells=s=>s.split(',').map(x=>x.trim().replace(/^"(.*)"$/,'$1'));
    if(!lines.length)throw Error('빈 CSV입니다.');
    const header=cells(lines.shift()).map(k=>k.toLowerCase());
    const a=header.findIndex(k=>['date','날짜','일자'].includes(k));
    const b=header.findIndex(k=>['close','종가'].includes(k));
    if(a<0||b<0)throw Error('첫 줄에 date,close 또는 날짜,종가 열이 필요합니다.');
    const rows=lines.map((s,i)=>{
      const f=cells(s),v=Number(f[b]);
      if(f.length!==header.length||!Number.isFinite(v)||v<=0)throw Error((i+2)+'번째 줄의 열 수 또는 종가를 확인하세요.');
      return [day(f[a].replace(/^(\d{4})(\d{2})(\d{2})$/,'$1-$2-$3')),Math.log(v)];
    }).sort((x,y)=>x[0]-y[0]);
    if(!rows.length||rows.some(([d],i)=>i&&d===rows[i-1][0]))throw Error('가격이 없거나 날짜가 중복됩니다.');
    return rows;
  }
  const mean=a=>a.reduce((s,v)=>s+v,0)/a.length;
  function similarity(a,b){
    const m=mean(a),n=mean(b);
    let xy=0,xx=0,yy=0;
    for(let i=0;i<a.length;i++){
      const x=a[i]-m,y=b[i]-n;
      xy+=x*y;xx+=x*x;yy+=y*y;
    }
    return xx*yy?Math.max(-1,Math.min(1,xy/Math.sqrt(xx*yy))):0;
  }
  function asof(rows,d){
    let l=0,r=rows.length;
    while(l<r){
      const m=(l+r)>>>1;
      if(rows[m][0]<=d)l=m+1;else r=m;
    }
    return rows[l-1];
  }
  function history(rows,cut){
    // The caller provides sorted [day, log close] records.
    const series=new Map();
    let last=-Infinity;
    for(const [d,v] of rows){
      if(d>cut)break;
      if(!Number.isInteger(d)||d<=last||!Number.isFinite(v))throw Error('시세 입력 순서를 확인하세요.');
      series.set(d,v);last=d;
    }
    if(!series.size||cut-last>14)throw Error('기준일 직전 14일 안에 종가가 없습니다.');
    const first=series.keys().next().value;
    const read=d=>{
      for(let j=0;j<=14;j++)if(series.has(d-j))return series.get(d-j);
      return NaN;
    };
    return {first,last,read};
  }
  function generate(rows,date){
    const cut=day(date),{first,last,read}=history(rows,cut);
    const end=Date.UTC(Number(date.slice(0,4))+2,11,31)/unit;
    const length=end-cut+1;
    const fingerprint=d=>Array.from({length:53},(_,i)=>read(d-i*7));
    const current=fingerprint(cut);
    if(!current.every(Number.isFinite))throw Error('기준일 이전 52주 종가가 부족합니다.');
    const inputs=[];
    for(let lag=1;shift(cut,-lag)-364>=first;lag++){
      const start=shift(cut,-lag),stop=start+length-1;
      if(stop>cut)continue;
      const f=fingerprint(start);
      if(!f.every(Number.isFinite))continue;
      const a=Array.from({length:length+6},(_,i)=>read(start+i-6));
      if(!a.every(Number.isFinite))continue;
      const value=Array(length);
      let sum=0;
      for(let i=0;i<a.length;i++){
        sum+=a[i];
        if(i>=7)sum-=a[i-7];
        if(i>=6)value[i-6]=sum/7;
      }
      const anchor=value[0],r=similarity(current,f);
      inputs.push({start:iso(start),end:iso(stop),r,weight:Math.exp(2*r),path:value.map(v=>v-anchor)});
    }
    if(inputs.length<5)throw Error('완결된 과거 경로가 5개 미만입니다. 더 늦은 기준일이나 더 긴 시세가 필요합니다.');
    const total=inputs.reduce((x,a)=>x+a.weight,0);
    for(const a of inputs)a.weight/=total;
    const points=[];
    const index=v=>100*Math.exp(v);
    for(let i=0;i<length;i++){
      const sorted=inputs.map(a=>a.path[i]).sort((a,b)=>a-b);
      const quant=q=>{
        const f=(sorted.length-1)*q,j=Math.floor(f);
        return index(sorted[j]+(f-j)*(sorted[j+1]-sorted[j]));
      };
      const main=inputs.reduce((x,a)=>x+a.weight*a.path[i],0);
      points.push({date:iso(cut+i),value:index(main),equal:index(mean(sorted)),low:quant(.25),high:quant(.75)});
    }
    return {date,through:iso(last),points,inputs:inputs.map(({path,...a})=>a).sort((a,b)=>b.weight-a.weight)};
  }
  // Freeze the same five years before trying any changes to their clocks.
  function timing(rows,date,mode='speed',audit=false){
    if(!['plain','speed','turn'].includes(mode))throw Error('시간축 방식을 확인하세요.');
    const cut=day(date),{first,last,read}=history(rows,cut);
    const length=Date.UTC(Number(date.slice(0,4))+2,11,31)/unit-cut+1;
    const weekly=fn=>Array.from({length:53},(_,i)=>fn((i-52)*7));
    const current=weekly(d=>read(cut+d));
    if(!current.every(Number.isFinite))throw Error('기준일 이전 52주 종가가 부족합니다.');
    const extremes=a=>[a.indexOf(Math.max(...a)),a.indexOf(Math.min(...a))];
    const [high,low]=extremes(current);
    const library=[];
    const scale=(d,s)=>Math.floor((d*s+50)/100);
    const from=scale(-364,105)-14,to=scale(length-1,105)+14;
    for(let lag=1;shift(cut,-lag)-364>=first;lag++){
      const base=shift(cut,-lag);
      if(base+to>cut)continue;
      const prices=Array.from({length:to-from+1},(_,i)=>read(base+from+i));
      if(!prices.every(Number.isFinite))continue;
      const variants=[];
      for(const offset of [0,-7,7,-14,14])for(const speed of [100,95,105]){
        const at=d=>prices[offset+scale(d,speed)-from];
        const f=weekly(at),[hi,lo]=extremes(f);
        variants.push({offset,speed,r:similarity(current,f),dist:Math.abs(high-hi)+Math.abs(low-lo),
          start:iso(base+offset),end:iso(base+offset+scale(length-1,speed)),
          build(){
            let sum=0,initial;
            for(let d=-6;d<0;d++)sum+=at(d);
            return Array.from({length},(_,d)=>{
              sum+=at(d);
              if(d===0)initial=sum;
              const v=(sum-initial)/7;
              sum-=at(d-6);
              return v;
            });
          }});
      }
      const order=variants.map((_,i)=>i);
      const best=(i,j)=>variants[j].r-variants[i].r;
      const picks={plain:0,speed:order.sort(best)[0],turn:order.sort((i,j)=>variants[i].dist-variants[j].dist||best(i,j))[0]};
      library.push({origin:iso(base),variants,picks});
    }
    if(library.length<5)throw Error('시간축 비교에 필요한 완결된 과거 경로가 5개 미만입니다.');
    library.sort((a,b)=>b.variants[0].r-a.variants[0].r);
    const chosen=library.slice(0,5);
    for(const [rank,a] of library.entries()){
      if(!audit&&rank>=5)break;
      const ids=audit?(rank<5?a.variants.keys():new Set(Object.values(a.picks))):new Set([0,a.picks[mode]]);
      for(const i of ids)a.variants[i].path=a.variants[i].build();
    }
    const selected=chosen.map(a=>a.variants[a.picks[mode]]);
    const inputs=selected.map(({start,end,r,speed,offset},i)=>({start,end,r,speed,offset,weight:.2,origin:chosen[i].origin}));
    const index=x=>100*Math.exp(x);
    const points=Array.from({length},(_,d)=>{
      const paths=selected.map(v=>v.path[d]).sort((a,b)=>a-b);
      return {date:iso(cut+d),value:index(mean(paths)),equal:index(mean(chosen.map(a=>a.variants[0].path[d]))),
        low:index(paths[1]),high:index(paths[3])};
    });
    return {date,through:iso(last),points,inputs,mode,...(audit?{library}:{})};
  }
  function spectrum(rows,date,mode='peaks'){
    if(!['peaks','bands','balanced'].includes(mode))throw Error('주파수 방식을 확인하세요.');
    const cut=day(date),{last,read}=history(rows,cut),n=5478;
    const x=Array.from({length:n},(_,i)=>read(cut+i+1-n));
    if(!x.every(Number.isFinite))throw Error('직전 5,478일의 연속 시세가 필요합니다. 기준일이나 시세 공백을 확인하세요.');
    const center=(n-1)/2,mu=mean(x);
    const slope=x.reduce((s,v,i)=>s+(i-center)*(v-mu),0)/(n*(n*n-1)/12);
    const residual=x.map((v,i)=>v-mu-slope*(i-center));
    // Integer frequencies share a lookup table. The last sample has phase origin 0.
    const cos=Array.from({length:n},(_,i)=>Math.cos(2*Math.PI*i/n));
    const sin=Array.from({length:n},(_,i)=>Math.sin(2*Math.PI*i/n));
    const ranked=[];
    for(let k=3;k<=195;k++){
      let a=0,b=0;
      for(let i=0;i<n;i++){
        const j=(i+1)*k%n;
        a+=residual[i]*cos[j];b+=residual[i]*sin[j];
      }
      ranked.push({k,period:n/k,amplitude:2*Math.hypot(a,b)/n,phase:Math.atan2(-b,a)});
    }
    ranked.sort((a,b)=>b.amplitude-a.amplitude||a.k-b.k);
    const peaks=[];
    for(const c of ranked){
      if(peaks.every(v=>Math.abs(v.k-c.k)>1))peaks.push(c);
      if(peaks.length===3)break;
    }
    const bands=[[3,14],[15,59],[60,195]].map(([l,h])=>ranked.find(v=>v.k>=l&&v.k<=h));
    const rms=Math.sqrt(mean(bands.map(v=>v.amplitude**2)));
    const balanced=bands.map(v=>({...v,amplitude:rms}));
    const inputs={peaks,bands,balanced}[mode],compare=mode==='peaks'?'bands':'peaks';
    const other=compare==='bands'?bands:peaks;
    if([...inputs,...other].some(v=>v.amplitude<1e-12))throw Error('선별할 주기의 가격 변동이 부족합니다.');
    const level=(list,d)=>100*Math.exp(list.reduce((s,v)=>
      s+v.amplitude*(Math.cos(2*Math.PI*d/v.period+v.phase)-Math.cos(v.phase)),0));
    const end=Date.UTC(Number(date.slice(0,4))+2,11,31)/unit;
    const points=Array.from({length:end-cut+1},(_,i)=>({
      date:iso(cut+i),value:level(inputs,i),equal:level(other,i)
    }));
    return {date,through:iso(last),mode,compare,inputs,points};
  }
  function autoc(rows,date,mode='auto',horizon=365,audit=false,blend='equal'){
    if(!['equal','mean','geometric','correlation','raw'].includes(blend))throw Error('합성 방식을 확인하세요.');
    if(!['auto','decade','shifted'].includes(mode)||![365,400].includes(horizon))throw Error('연도 선택 방식과 기간을 확인하세요.');
    const cut=day(date),{first,last}=history(rows,cut);
    const series=[],prices=new Map(),rpo=new Map();
    let ema,previous;
    for(const [d,v] of rows){
      if(d>cut)break;
      const p=Math.exp(v);
      ema=ema==null?p:ema+(p-ema)*2/51;
      const r=p/ema-1;
      if(previous&&d-previous.d<=15){
        for(let t=previous.d+1;t<d;t++){
          const f=(t-previous.d)/(d-previous.d);
          prices.set(t,previous.p+(p-previous.p)*f);
          rpo.set(t,previous.r+(r-previous.r)*f);
        }
      }
      prices.set(d,p);rpo.set(d,r);
      previous={d,p,r};series.push(previous);
    }
    // A non-session cutoff may follow the last close. Never interpolate beyond it.
    for(let d=last+1;d<=cut;d++)prices.set(d,previous.p);
    const recent=series.slice(-252),current=recent.map(a=>a.r);
    if(recent.length<252||recent.some((a,i)=>i&&a.d-recent[i-1].d>15))throw Error('최근 252거래일 종가가 필요합니다.');
    const pool=[];
    for(let years=1;years*365<=cut-first;years++){
      if(mode==='decade'&&years%10!==0||mode==='shifted'&&years%10!==1)continue;
      const lag=Math.round(years*365.25),start=cut-lag;
      if(lag<horizon||recent[0].d-lag<first)continue;
      const old=recent.map(a=>rpo.get(a.d-lag));
      if(!old.every(Number.isFinite))continue;
      const path=Array.from({length:horizon+1},(_,i)=>prices.get(start+i)/prices.get(start));
      if(!path.every(Number.isFinite))continue;
      pool.push({years,lag,start:iso(start),end:iso(start+horizon),r:similarity(current,old),path});
    }
    if(pool.length<3)throw Error('이 패턴의 완결된 후보가 3개 미만입니다. 전체 연도 방식이나 더 긴 시세를 선택하세요.');
    pool.sort((a,b)=>b.r-a.r||a.years-b.years);
    const top=pool.slice(0,3);
    // Express each linear blend as weights on paths rebased at their own origin.
    const weights=top.map(a=>{
      if(blend==='correlation')return Math.max(0,a.r);
      const anchor=prices.get(cut-a.lag);
      if(blend==='raw')return anchor;
      if(blend==='mean')return anchor/mean(recent.map(p=>prices.get(p.d-a.lag)));
      return 1;
    });
    const total=weights.reduce((s,w)=>s+w,0);
    if(!(total>0))throw Error('양의 상관이 있는 해가 없어 합성할 수 없습니다.');
    const inputs=top.map(({path,...a},j)=>({...a,weight:weights[j]/total}));
    function combine(i){
      if(!i)return 100;
      if(blend==='equal')return 100*mean(top.map(a=>a.path[i]));
      if(blend==='geometric')return 100*Math.exp(mean(top.map(a=>Math.log(a.path[i]))));
      return 100*top.reduce((s,a,j)=>s+inputs[j].weight*a.path[i],0);
    }
    const points=Array.from({length:horizon+1},(_,i)=>({
      date:iso(cut+i),value:combine(i),equal:100*mean(pool.map(a=>a.path[i]))
    }));
    return {date,through:iso(last),from:iso(recent[0].d),mode,blend,compare:'pool',inputs,points,
      eligible:pool.length,...(audit?{pool}:{})};
  }
  function exportCSV(output){
    const suffix=output.blend&&output.blend!=='equal'?'_'+output.blend:'';
    if(output.compare)return 'date,'+output.mode+suffix+','+output.compare+'\n'+output.points.map(p=>
      [p.date,p.value.toFixed(6),p.equal.toFixed(6)].join(',')).join('\n')+'\n';
    const header=output.mode?'date,aligned,unadjusted,p25,p75':'date,weighted,equal,p25,p75';
    return header+'\n'+output.points.map(p=>[p.date,...[p.value,p.equal,p.low,p.high].map(v=>v.toFixed(6))].join(',')).join('\n')+'\n';
  }
  return {day,iso,shift,asof,unpack,csv,generate,timing,spectrum,autoc,exportCSV};
}
const PricePath=makePricePath();
if(typeof module!=='undefined')module.exports=PricePath;
