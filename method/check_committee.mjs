import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vote from '../annual-vote.js';
const text=readFileSync(new URL('../annual-data.js',import.meta.url),'utf8').trim();
const {keys,outlook}=JSON.parse(text.slice(text.indexOf('=')+1,-1));
const dow=outlook.find(m=>m.code==='DJI');
const years=(m,start,end)=>m.rows.filter(r=>r.year>=start&&r.year<=end);
const count=(a,f)=>a.filter(f).length;
const dir=(v,j)=>v[j+4]>v[j]?1:v[j+4]<v[j]?-1:0;
assert.equal(vote.agree(0,0),0);
assert.equal(vote.agree(1,-1),0);
for(const m of outlook){
  const first=m.rows[0].year+6;
  for(const r of m.rows){
    const feb=vote.february(r);
    assert.ok(r.dates[feb.index].slice(5)>='02-12'&&r.dates[feb.index].slice(5)<='02-18');
    const sign=v=>Math.sign(v[feb.index]-v[0]);
    assert.equal(feb.actual,r.year===2027?null:sign(r.actual));
    assert.equal(feb.signal,sign(r.paths.annual)===sign(r.paths.fast)?sign(r.paths.fast):0);
    const history=years(m,r.year-6,r.year-2);
    const scores=keys.map(k=>history.reduce((s,a)=>s+a.calls[k][1],0));
    const best=history.length===5?keys[scores.indexOf(Math.max(...scores))]:null;
    assert.equal(vote.pick(m,keys,r.year),best);
    assert.equal(vote.pick({rows:history},keys,r.year),best);
    const blocks=vote.blocks(r);
    assert.equal(blocks.length,12);
    blocks.forEach(({index,signal,actual},i)=>{
      const start=i*4,a=dir(r.paths.annual,start),b=dir(r.paths.fast,start);
      assert.equal(index,start);
      assert.equal(signal,a===b?a:0);
      assert.equal(actual,r.year===2027?null:dir(r.actual,start));
    });
  }
  for(const [start,end] of [[first,2025],...(first===2004?[[2022,2025],[2004,2014],[2015,2025]]:[])]){
    const rows=years(m,start,end),s=vote.summary(m,keys,start,end,dow);
    const all=rows.flatMap(r=>vote.blocks(r).map(b=>({...b,r})));
    assert.equal(all.length,12*(end-start+1));
    const hits=k=>count(all,b=>(dir(b.r.paths[typeof k==='string'?k:k(b.r)],b.index)>0)===(b.actual>0));
    const expected={
      total:all.length,up:count(all,b=>b.actual>0),annual:hits('annual'),mid:hits('mid'),
      best:hits(r=>vote.pick(m,keys,r.year)),transfer:hits(r=>vote.pick(dow,keys,r.year)),
      bull:count(all,b=>b.signal===1),bullHit:count(all,b=>b.signal===1&&b.actual>0),
      bear:count(all,b=>b.signal===-1),bearHit:count(all,b=>b.signal===-1&&b.actual<0),
      sameUp:count(all,b=>b.signal!==0&&b.actual>0),
      holdUp:count(all,b=>b.signal===0&&b.actual>0)
    };
    assert.deepEqual(s,expected);
    console.log(m.name,start,end,JSON.stringify(s));
  }
  console.log('2027',m.name,vote.pick(m,keys,2027),vote.blocks(m.rows.at(-1)).map(b=>b.signal).join(','));
  const f=years(m,2016,2025).map(vote.february).filter(x=>x.signal);
  console.log('Feb',m.name,vote.february(m.rows.at(-1)),f.length,count(f,x=>x.signal===x.actual),count(f,x=>x.actual>0));
}
console.log('OK: historical selection by cutoff, 4-week directions, matched controls and transfer');
