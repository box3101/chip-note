import {strict as assert} from 'node:assert';
import {readFileSync} from 'node:fs';
import {digestCanonicalValue} from './rea/canonicalDigest.mjs';
const read=f=>readFileSync(new URL(f,import.meta.url),'utf8');
const rule=JSON.parse(read('early-rules.json'));
assert.equal(digestCanonicalValue(rule),'2582f2e7521234f382332270f19ab65584f2944feb141b020bfd0559ec68cac6');
const published=k=>JSON.parse(read('../'+k+'-data.js').split('=')[1].trim().slice(0,-1));
const z=published('early'), flow=published('flow'), control=published('confirmation').panel;
const rows=z.events.filter(e=>e.primary);
assert.equal(z.events.length,82);
assert.equal(z.stats.full.n,z.events.filter(e=>e.first).length);
assert.equal(rows.length,79);
assert.equal(new Set(rows.map(e=>e.code+e.origin)).size,rows.length);
function first(e,lag){
  for(let i=1;i<=rule.lastDay;i++){
    const s=e.days[i-lag];
    if(!s||s[4]==null||s[5]==null||s[6]==null)return null;
    if(s[4]>0&&s[5]<0&&s[6]>0)return i;
  }
  return null;
}
for(const e of rows){
  const stock=flow.find(a=>a.code===e.code), ref=stock.rows.find(a=>a.origin===e.origin);
  const c=control.find(r=>r.code===e.code&&r.date===ref.date);
  assert.equal(e.week.date,ref.date);
  assert.equal(e.week.r63,ref.r63);
  assert.equal(e.week.joint,c.joint);
  assert.equal(e.week.lowDay,c.low);
  assert.equal(e.days[0][0],e.origin);
  const meets=([,,,,buy,delta,width])=>buy>0&&delta<0&&width>0;
  const streak=e.days.findIndex((d,i)=>i>=2&&meets(d)&&meets(e.days[i-1]));
  assert.equal(e.repeat?.offset??-1,streak);
  for(const [i,[date,close,us,through,buy,delta,width,post]] of e.days.entries()){
    assert(!i||date>e.days[i-1][0]);
    assert(us<date&&through<date&&close>0);
    if(i)assert.equal(through,e.days[i-1][0]);
    if(i<2)assert.equal(post,null);
    if(date===e.week.date){
      assert.equal(buy>0,c.institution);
      assert.equal(delta,c.delta);
      assert.equal(width,c.net);
    }
  }
  for(const [lag,a] of [[0,e.first],[1,e.delayed]]){
    const i=first(e,lag);
    assert.equal(a?.offset??null,i);
    if(!a)continue;
    assert.equal(a.date,e.days[i][0]);
    assert(a.start>a.date&&a.end>a.start&&a.end<=rule.cutoff);
    assert(a.mdd<=a.low&&a.low<=Math.min(0,a.r63));
    assert(a.lowDay>=1&&a.lowDay<=63);
    assert.equal(a.pre,e.days.slice(1,i+1).every(d=>100*d[1]<(100+rule.reboundPct)*e.days[0][1]));
    assert.equal(a.below,e.days[i][1]<=e.days[0][1]);
    assert.equal(a.post,e.days[i-lag][7]);
    assert(Math.abs(100*(a.exit/a.open-1)-a.r63)<.00006);
    if(!lag){
      assert.equal(e.lead,e.week.offset-i);
      assert.equal(e.lead>0,a.start<ref.start);
      assert(Math.abs(100*(e.week.exit/a.open-1)-e.common)<.00006);
      assert.equal(a.open<e.week.open,e.cheaper);
    }
  }
}
for(const k of ['first','delayed','repeat','week']){
  const a=rows.map(e=>e[k]).filter(t=>t&&(k!=='week'||t.joint));
  const m=z.stats[k];
  assert.equal(m.n,a.length);
  assert.equal(m.up,a.filter(t=>t.r63>0).length);
  assert.equal(m.near,a.filter(t=>t.lowDay<=5).length);
}
console.log('OK: 79 matched events, first qualifying day, lags, prices, rebounds, exit counts');
