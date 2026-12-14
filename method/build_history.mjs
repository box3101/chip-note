// Convert archived closing series into day offsets and rounded log-return increments.
import {readFileSync,writeFileSync} from 'node:fs';
import {join} from 'node:path';
import assert from 'node:assert/strict';
import {dowCloses} from './dow_closes.mjs';

const root=process.argv[2],read=f=>readFileSync(join(root,f),'utf8').trim();
const history={};
function store(key,name,rows){
  const days=[],moves=[];
  let last=0,prev=0,first;
  for(const [date,v] of rows){
    if(date>'2026-12-11')continue;
    const day=Date.parse(date)/86400000;
    assert.ok(Number.isInteger(day)&&v>0&&Number.isFinite(v)&&(!days.length||day>last),key+' '+date);
    first??=v;
    const level=Math.round(Math.log(v/first)*1e6);
    days.push(day-last);moves.push(level-prev);
    last=day;prev=level;
  }
  assert.equal(last,Date.parse('2026-12-11')/86400000);
  history[key]={name,days,moves};
  console.log(key,days.length);
}
store('KOSPI','코스피',JSON.parse(read('long.raw')).map(r=>[r.localDate.replace(/^(....)(..)(..)$/,'$1-$2-$3'),+r.closePrice]));
for(const [k,name] of [['005930','삼성전자'],['000660','SK하이닉스']]){
  const rows=read(k+'.csv').split(/\r?\n/);
  assert.equal(rows.shift(),'date,open,close,volume');
  store(k,name,rows.map(s=>s.split(',')).map(([date,,v])=>[date,+v]));
}
for(const [k,name,file,ticker] of [['SOX','미국 SOX','sox','^SOX'],['SOXX','SOXX','soxx','SOXX'],
  ['SOXL','SOXL','soxl','SOXL'],['NDX','나스닥100','ndx','^NDX'],['SPX','S&P 500','year-GSPC','^GSPC']]){
  const s=JSON.parse(read(file+'.json')).chart.result[0];
  assert.equal(s.meta.symbol,ticker);
  store(k,name,s.timestamp.map((t,i)=>[new Date(t*1000).toISOString().slice(0,10),s.indicators.quote[0].close[i]]));
}
store('DJI','다우',dowCloses(root));
const dest=new URL('../path-history.js',import.meta.url);
const body='const pathHistory='+JSON.stringify(history)+';\n';
if(process.argv.includes('--check'))assert.ok(readFileSync(dest,'utf8').replaceAll('\r','')===body);
else writeFileSync(dest,body);
