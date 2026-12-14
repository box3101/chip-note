import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
const study=new URL('watch-extra.json',import.meta.url);
assert.ok(existsSync(study),'Missing out-of-universe comparisons');
const {rows,band}=JSON.parse(readFileSync(study,'utf8'));
const read=file=>JSON.parse(readFileSync(new URL('../'+file+'-data.js',import.meta.url),'utf8').split('=',2)[1].trim().slice(0,-1));
const core=read('flow').flatMap(s=>s.rows.filter(r=>r.origin>='2017'&&r.end<='2026-08-21').map(r=>({...r,code:s.code})));
const watch=read('watch');
assert.equal(rows.length,core.length);
for(const [j,r] of rows.entries()){
  const c=core[j];
  for(const k of ['code','date','buy','r63','origin'])assert.equal(r[k],c[k]);
  if(r.pick===null)continue;
  const m=watch.months[r.month];
  assert.ok(r.receipt.slice(0,8)<m.date.replaceAll('-','')&&m.date<c.origin);
  const above=m.list.filter(x=>Math.min(x.g1,x.g2)>r.score||Math.min(x.g1,x.g2)===r.score&&x.code<r.code);
  assert.equal(r.pick,r.eligible&&above.length<20);
}
assert.ok(band.lo<band.hi&&band.draws>9900);
console.log('OK separate 8 stocks, dates, rank against fixed monthly list and year blocks');
