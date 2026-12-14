import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
const read=name=>{
  const file=new URL('../'+name+'-data.js',import.meta.url);
  assert.ok(existsSync(file),'missing historical panel '+name);
  const s=readFileSync(file,'utf8').trim();
  return JSON.parse(s.slice(s.indexOf('=')+1,-1));
};
const {rows,calendar}=read('exit'),reports=read('context').rows;
const {cases,winters,walk,names}=read('continuation');
const near=(x,y)=>assert.ok(Number.isFinite(x)&&Number.isFinite(y)&&Math.abs(x-y)<.00015,x+' vs '+y);
const oneDay=86400000;
function verify(row,h){
  const {cycle,us,date,flags}=row;
  assert.equal(row.refs?.length,2,'cycle dates are required');
  assert.ok(row.refs[0]<row.refs[1]&&row.refs[1]<date);
  const level=a=>100*((a[0]/a[1]+a[0]/a[2]+a[0]/a[3])/3-1);
  const expected=cycle?level(cycle[1])-level(cycle[0]):null;
  if(cycle){
    near(expected,row.slope);
    if(h===63)assert.equal(cycle[0][0],cycle[1][3]);
  }else assert.equal(row.slope,null);
  for(const [key,[a,x,b,y]] of Object.entries(us)){
    const age=(Date.parse(date)-Date.parse(b))/oneDay;
    assert.ok(a<b&&age>=(key==='sox'?1:7)&&age<=15&&x!==0&&y!==0);
  }
  const test=[cycle?expected>0:null,us.sox[3]>us.sox[1],
    ['rate','gold','oil'].filter(k=>us[k][3]<us[k][1]).length>=2];
  if(row.flow){
    assert.equal(row.flow.length,2);
    test.push(row.flow.flat().includes(null)?null:row.flow.every(([i,f])=>i+f>0));
  }
  assert.deepEqual(flags,test);
  assert.equal(row.pass,test.includes(null)?null:test.filter(Boolean).length>=(h===63?3:2));
}
assert.equal(cases.length,804);
assert.equal(rows.length,cases.length);
for(const [i,c] of cases.entries()){
  const r=rows[i];
  assert.ok(names[r.code]);
  assert.equal(c.id,r.code+r.origin);
  const date=n=>calendar[r.first+n-1+(r.skip?.[n-1]||0)];
  assert.equal(c.date,date(63));
  assert.equal(c.through,date(62));
  assert.ok(c.refs[0]<r.origin&&c.refs[1]>r.origin&&c.refs[1]<r.start);
  assert.ok(c.control[0]>=0&&c.control[0]<=c.control[1]&&c.control[1]>0);
  verify(c,63);
  assert.equal(c.flow[0][0],r.net[53]);
  assert.equal(c.flow[1][0],r.net[63]);
  const report=reports.find(t=>t.code+t.origin===c.id)?.report;
  if(report)assert.ok(report.release<r.start);
  assert.equal(c.profit,report?.improved??null);
  near(c.ret,r.forward);
  const path=[0,...r.close.slice(83).map(v=>100*((100+v)/(100+r.out.d64.ret)-1))];
  assert.equal(path.length,64);
  let top=0,mdd=0;
  for(const v of path){top=Math.max(top,v);mdd=Math.min(mdd,100*((100+v)/(100+top)-1))}
  near(c.mdd,mdd);
  near(c.low,Math.min(...path));
  const back=path.slice(path.indexOf(Math.min(...path))).findIndex(v=>v>=0);
  assert.equal(c.back,back<0?null:back);
  assert.equal(c.bounce,r.out.d63.ret>0);
  assert.equal(c.core,r.core);
  assert.equal(c.end,r.end);
}
assert.equal(winters.length,21);
for(const [i,w] of winters.entries()){
  verify(w,41);
  assert.deepEqual(w.refs,[132,91].map(n=>calendar[calendar.indexOf(w.date)-n]));
  assert.equal(w.date,calendar.filter(t=>t<=(2006+i)+'-12-11').at(-1));
  if(i===20){assert.equal(w.ret,null);assert.equal(w.end,null)}
  else {
    assert.equal(w.end,calendar.filter(t=>t<=(2007+i)+'-02-15').at(-1));
    near(w.ret,100*(w.last/w.first-1));
  }
}
const group=cases.filter(c=>!c.core&&c.bounce&&c.pass!=null);
const majority=g=>g.filter(c=>c.ret>0).length*2>=g.length;
assert.deepEqual(walk,group.filter(c=>c.date>='2020').map(c=>{
  const past=group.filter(x=>x.end<c.date.slice(0,4)),same=past.filter(x=>x.pass===c.pass);
  return [c.id,majority(past),majority(same.length>=10?same:past),same.length];
}));
console.log('OK',cases.length,'case dates, US cutoffs, cycle, flows, earnings, 64–126 returns, risk,',walk.length,'votes,',winters.length,'winters');

// Run with --report to reproduce subgroup comparisons from the published data.
function report(){
  const avg=a=>a.reduce((s,x)=>s+x,0)/a.length;
  const med=a=>{const b=a.slice().sort((x,y)=>x-y);return (b[Math.floor(b.length/2)]+b[Math.floor((b.length-1)/2)])/2};
  const num=x=>Number.isFinite(x)?+x.toFixed(3):'-';
  const values=a=>a.map(c=>c.ret);
  const up=a=>a.filter(c=>c.ret>0).length;
  function stats(name,a){
    console.log(name,[up(a),a.length,avg(values(a)),med(values(a)),med(a.map(c=>c.low)),Math.min(...a.map(c=>c.mdd)),
      med(a.map(c=>c.back).filter(x=>x!=null)),a.filter(c=>c.back==null).length,a.filter(c=>c.ret>c.market).length,
      avg(a.map(c=>c.pass?c.ret:0))].map(num).join(' '));
  }
  function split(label,a,f=c=>c.pass){
    stats(label+'+',a.filter(f));
    stats(label+'-',a.filter(c=>!f(c)));
  }
  const all=cases.filter(c=>c.bounce&&c.pass!=null);
  console.log('up n mean median low worstMDD back missing beatKOSPI ruleMean');
  for(const [label,a] of [['all',all],['000660',all.filter(c=>c.id.startsWith('000660'))],
      ['005930',all.filter(c=>c.id.startsWith('005930'))],['extra',group]]){
    stats(label,a);
    split(label,a);
    console.log('cycle up',a.filter(c=>c.flags[0]).length,'vs matched days %',num(100*avg(a.map(c=>c.control[0]/c.control[1]))));
    if(label[0]==='0')split('entry-profit',a,c=>c.profit);
  }
  split('nonbounce',cases.filter(c=>!c.bounce&&c.pass!=null));
  split('before2022',group.filter(c=>c.end<'2022'));
  split('since2022',group.filter(c=>c.date>='2022'));
  const prev={};
  split('disjoint',group.slice().sort((a,b)=>a.id.localeCompare(b.id)).filter(c=>{
    const code=c.id.slice(0,6),start=rows.find(r=>r.code+r.origin===c.id).start;
    if(prev[code]>=start)return false;
    prev[code]=c.end;
    return true;
  }));
  for(const [i,key] of ['B','SOX','macro','both flows'].entries())split(key,group,c=>c.flags[i]);
  for(const [i,key] of ['institutions','foreign'].entries())split(key,group,c=>c.flow.every(v=>v[i]>0));
  const dir=new Map(group.map(c=>[c.id,c.ret>0]));
  console.log('annual',walk.length,'always',walk.filter(([id])=>dir.get(id)).length,'past',walk.filter(([id,p])=>dir.get(id)===p).length,
    'same',walk.filter(([id,,p])=>dir.get(id)===p).length,'fallback',walk.filter(w=>w[3]<10).length);
  const months=new Map();
  for(const c of group){
    const key=c.date.slice(0,7);
    if(!months.has(key))months.set(key,[[],[]]);
    months.get(key)[Number(c.pass)].push(c.ret);
  }
  const blocks=[...months.values()],paired=blocks.filter(([a,b])=>a.length&&b.length);
  let seed=9231;
  function draw(){
    seed=(Math.imul(1664525,seed)+1013904223)>>>0;
    return blocks[Math.floor(seed/4294967296*blocks.length)];
  }
  const diffs=[];
  for(let i=0;i<5000;i++){
    const sample=blocks.map(draw),a=sample.flatMap(b=>b[0]),b=sample.flatMap(b=>b[1]);
    if(a.length&&b.length)diffs.push(med(b)-med(a));
  }
  diffs.sort((x,y)=>x-y);
  console.log('months',blocks.length,'draws',diffs.length,'band',...[.025,.975].map(p=>num(diffs[Math.floor(p*diffs.length)])),
    'paired months',paired.length,'mean median gap',num(avg(paired.map(([a,b])=>med(b)-med(a)))));
  const done=winters.filter(w=>w.ret!=null);
  console.log('winters',done.length,'up',up(done),'correct',done.filter(w=>w.pass===(w.ret>0)).length,'median',num(med(values(done))));
  for(const flag of [true,false]){
    const a=done.filter(w=>w.pass===flag);
    console.log(flag,up(a),a.length,num(med(values(a))));
  }
}
if(process.argv.includes('--report'))report();
