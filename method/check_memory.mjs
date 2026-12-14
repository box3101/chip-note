import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const file=n=>readFileSync(new URL(n,import.meta.url),'utf8');
const read=n=>JSON.parse(file('../'+n+'-data.js').split('=')[1].trim().slice(0,-1));
const {rows,walk}=read('memory'), base=read('four').rows.filter(x=>['000660','005930'].includes(x.code));
const asp=JSON.parse(file('memory-asp.json'));
const timing=read('memory').timing;
for(const name of ['000660','005930','extra']){
  for(const horizon of [0,1,5,10]){
    const split=timing[name][horizon];
    if(horizon===10){
      for(const k of ['before','same','after','fixed']){
        const m=split.yes.sensitivity[k];
        assert.ok(m.up<=m.n&&m.n<=split.yes.n);
        if(name!=='extra') {
          const values=rows.filter(r=>r.code===name&&r.stages[10].qty>0)
            .map(r=>r.stages[10].sensitivity[k]).filter(x=>x!=null);
          assert.equal(values.length,m.n);
          assert.equal(values.filter(x=>x>0).length,m.up);
        }
      }
    }
    const all=split.yes.n+split.no.n+split.omit;
    assert.equal(all,name==='extra'?1717:name==='000660'?25:21);
    if(name!=='extra'){
      const g=rows.filter(x=>x.code===name&&x.stages[horizon]);
      assert.equal(g.length,all-split.omit);
      assert.equal(g.filter(x=>x.stages[horizon].qty>0).length,split.yes.n);
      assert.equal(g.filter(x=>x.stages[horizon].qty>0&&x.stages[horizon].r63>0).length,split.yes.up);
      for(const x of g){
        const t=x.stages[horizon];
        assert.ok(t.through<t.date&&t.date<t.start&&t.start<x.start&&t.end<x.end);
        if(!horizon){
          assert.equal(t.date,x.origin);
          near(t.r63,x.early.r63);
        }
        near(t.same,100*(x.last/t.open-1));
      }
    }
  }
}
assert.equal(rows.length,46);
const days=(d,t)=>(Date.parse(d)-Date.parse(t))/86400000;
function near(a,b){assert.ok(Math.abs(a-b)<.00006,[a,b].join(' vs '))}
for(const [i,r] of rows.entries()){
  const q=base[i];
  for(const k of ['date','origin','code','buy','start','end','r63','market','post'])assert.equal(r[k],q[k]);
  for(const [d,s] of [[q.origin,r.us],[q.date,r.late]]){
    assert.ok(s[2].date<d&&days(d,s[2].date)<=6);
    for(const [k,n] of [[0,63],[1,21]]){
      assert.ok(s[k].date<s[2].date&&days(s[2].date,s[k].date)>=n);
      near(s[k].muRet,100*(s[2].mu/s[k].mu-1));
      near(s[k].soxRet,100*(s[2].sox/s[k].sox-1));
    }
  }
  assert.equal(r.strong,r.us[0].muRet>r.us[0].soxRet);
  assert.ok(r.origin<r.early.start&&r.early.start<r.start&&r.early.end<r.end);
  near(r.same,100*(r.last/r.open-1));
  near(r.r63,100*(r.last/r.wait-1));
  if(r.asp){
    assert.equal(q.code,'000660');
    assert.deepEqual(r.asp,asp.filter(x=>x.release<q.origin).slice(-2));
    assert.ok(days(q.origin,r.asp[1].release)<110);
  }
  if(r.inv){
    const [a,b]=r.inv;
    for(const x of [a,b]){
      assert.ok(days(q.origin,x.filed)>=2&&x.end<x.filed&&x.sales>0&&x.stock>0);
      if(x.parts){
        assert.equal(x.sales,x.parts[0]-x.parts[1]);
        assert.ok(x.parts[3]<x.filed);
      }
      assert.ok(/^0000723125-\d\d-\d{6}$/.test(x.id));
    }
    assert.ok(days(b.end,a.end)>=84&&days(b.end,a.end)<=100);
    assert.equal(r.lighter,b.stock*a.sales<a.stock*b.sales);
  }
}
for(const code of ['000660','005930']){
  const g=rows.filter(x=>x.code===code);
  for(const field of ['buy','postBuy','up']){
    const counts=[0,0,0,0];
    for(const r of g.filter(x=>x.origin>='2011')){
      const past=g.filter(x=>x.end.slice(0,4)<r.origin.slice(0,4));
      const same=past.filter(x=>x.strong===r.strong);
      const vote=list=>2*list.filter(x=>x[field]).length>=list.length;
      counts[0]++;counts[1]+=r[field];counts[2]+=r[field]===vote(past);
      counts[3]+=r[field]===vote(same.length>=3?same:past);
    }
    assert.deepEqual(walk[code][field],counts);
  }
}
console.log('OK: 46 early signals, US price ratios, inventory cutoffs, ASP releases, timing and annual votes');
