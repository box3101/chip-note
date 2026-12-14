// Standalone daily signal. No trace, time-axis metadata, or fitted heights.
import {writeFileSync} from 'node:fs';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
import engine from '../path-engine.js';
import {load} from './generate_path.mjs';

const {day,iso,asof,shift}=engine;
export function votes(rows,year){
  if(!Number.isInteger(year)||year<1900||year>9998)throw Error('invalid year');
  const date=(year-1)+'-12-11',cut=day(date),start=day(year+'-01-01');
  const prices=rows.filter(([d])=>d<=cut);
  const read=d=>{
    if(d>cut)throw Error('future price');
    const row=asof(prices,d);
    return row&&d-row[0]<=14?row[1]:NaN;
  };
  function weekly(d){
    const f=Array.from({length:53},(_,i)=>read(d-i*7));
    const mean=f.reduce((a,b)=>a+b)/f.length;
    const norm=Math.hypot(...f.map(v=>v-mean));
    return f.map(v=>(v-mean)/norm);
  }
  const pattern=weekly(cut);
  if(!pattern.every(Number.isFinite))throw Error('52 weekly intervals required at cutoff');
  const library=[];
  const count=day((year+1)+'-01-10')-start+1;
  for(let lag=1;shift(cut,-lag)-364>=prices[0][0];lag++){
    const anchor=shift(start,-lag);
    if(anchor+count-1>cut)continue;
    const r=weekly(shift(cut,-lag)).reduce((sum,x,i)=>sum+x*pattern[i],0);
    const quotes=Array.from({length:count+4},(_,i)=>read(anchor+i-4));
    if(!Number.isFinite(r)||!quotes.every(Number.isFinite))continue;
    const signs=quotes.slice(1).map((v,i)=>Math.sign(v-quotes[i]));
    library.push({year:year-lag,r,signs});
  }
  library.sort((a,b)=>b.r-a.r||a.year-b.year);
  if(library.length<10)throw Error('insufficient years');
  function path(n){
    const chosen=library.slice(0,n);
    const values=[0];
    let acc=0;
    for(let i=1;i<count;i++){
      for(const a of chosen)for(let j=0;j<5;j++)acc+=a.signs[i-1+j];
      values.push(Math.floor((acc+2)/5));
    }
    return {years:chosen.map(a=>a.year),values};
  }
  return {year,date,start:iso(start),paths:{five:path(5),ten:path(10)}};
}
if(import.meta.url===pathToFileURL(process.argv[1]).href){
  const root=process.argv[2],rows=load('DJI');
  if(root==='--year'){
    const r=votes(rows,Number(process.argv[3]));
    const lines=r.paths.five.values.map((v,i)=>[iso(day(r.start)+i),v,r.paths.ten.values[i]].join(','));
    process.stdout.write(['date,five,ten',...lines].join('\n')+'\n');
  }else for(const y of [2023,2026]){
    const result=votes(rows,y);
    writeFileSync(join(root,'votes-'+y+'.json'),JSON.stringify(result));
    console.log(y,result.date,result.paths.ten.years);
  }
}
