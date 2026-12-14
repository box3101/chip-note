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
  function exportCSV(output){
    return 'date,weighted,equal,p25,p75\n'+output.points.map(p=>[p.date,...[p.value,p.equal,p.low,p.high].map(v=>v.toFixed(6))].join(',')).join('\n')+'\n';
  }
  return {day,iso,shift,asof,unpack,csv,generate,exportCSV};
}
const PricePath=makePricePath();
if(typeof module!=='undefined')module.exports=PricePath;
