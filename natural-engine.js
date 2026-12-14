// Standalone calendar oscillator. Input is [UTC day, log close], no reference curves.
function naturalCycle(rows,year,mode='all',span=182,harmonics=12){
  const jan=y=>Date.UTC(y,0,1)/86400000;
  const date=d=>new Date(d*86400000);
  const period={all:1,ten:1,digit:10,four:4,five:5}[mode];
  if(!Number.isInteger(year)||year<1900||!Number.isInteger(period)||
     ![182,126].includes(span)||![1,4,12,24].includes(harmonics))throw Error('설정을 확인하세요.');
  const cut=jan(year)-21; // December 11, inclusive
  const sum=new Float64Array(365),count=new Uint32Array(365);
  const years=new Set();
  let ma,last,prior;
  for(const [day,log] of rows){
    if(day>cut)break;
    const close=Math.exp(log);
    ma=ma==null?close:ma+(close-ma)*2/(span+1);
    const value=close/ma-1,y=date(day).getUTCFullYear();
    if((year-y)%period===0&&(mode!=='ten'||year-y<=10)){
      years.add(y);
      const first=jan(y),length=jan(y+1)-first;
      function add(d,v){
        const k=Math.floor((d-first)*365/length);
        sum[k]+=v;count[k]++;
      }
      if(span===182&&last>=first){
        for(let i=1;i<=5&&last+i<day;i++)add(last+i,prior+(value-prior)*i/(day-last));
      }
      add(day,value);
    }
    prior=value;last=day;
  }
  if(!years.size)throw Error('이 연도 조건을 만족하는 과거 자료가 없습니다.');
  const daily=new Float64Array(365);
  let left=-1;
  for(let k=0;k<365;k++)if(count[k]){
    daily[k]=sum[k]/count[k];
    for(let j=left+1;j<k;j++)daily[j]=left<0?daily[k]:daily[left]+(daily[k]-daily[left])*(j-left)/(k-left);
    left=k;
  }
  if(count.filter(Boolean).length<90)throw Error('연간선을 그릴 수 있는 날짜가 부족합니다.');
  daily.fill(daily[left],left+1);
  const avg=daily.reduce((a,b)=>a+b)/365;
  const wave=new Float64Array(365).fill(avg);
  for(let h=1;h<=harmonics;h++){
    let c=0,s=0;
    const w=h*Math.PI*2/365;
    for(let j=0;j<365;j++){
      c+=daily[j]*Math.cos(w*j);
      s+=daily[j]*Math.sin(w*j);
    }
    for(let j=0;j<365;j++)wave[j]+=2*(c*Math.cos(w*j)+s*Math.sin(w*j))/365;
  }
  const length=jan(year+1)-jan(year);
  const path=Array.from({length},(_,j)=>{
    const t=365*j/length,i=Math.floor(t);
    return wave[i]+(wave[(i+1)%365]-wave[i])*(t-i);
  });
  const iso=d=>date(d).toISOString().slice(0,10);
  return {path,years:Array.from(years),cut:iso(cut),through:iso(last)};
}
if(typeof module!=='undefined')module.exports=naturalCycle;
