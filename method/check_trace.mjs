// Run with .research after REA, or without it to verify the checked-in records.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {join} from 'node:path';
import assert from 'node:assert/strict';

const read=path=>readFileSync(path,'utf8').replace(/^\uFEFF/,'').trim();
const data=JSON.parse(read(new URL('../trace-data.js',import.meta.url)).slice('const traceData='.length,-1));
const refs=JSON.parse(read(new URL('trace-rea.json',import.meta.url)));
const root=process.argv[2];
const hash=bytes=>createHash('sha256').update(bytes).digest('hex');
const diff=a=>a.slice(1).map((x,i)=>x-a[i]);

// If slopes are b + a rolling sum of k inputs, successive differences
// telescope along each residue class. The range includes the origin.
function bound(v,k){
  const delta=diff(diff(v));
  let minSpan=0;
  for(let j=0;j<k;j++){
    let x=0,lo=0,hi=0;
    for(let i=j;i<delta.length;i+=k){
      x+=delta[i];lo=Math.min(lo,x);hi=Math.max(hi,x);
    }
    minSpan=Math.max(minSpan,hi-lo);
  }
  return minSpan;
}
const toy=[1,-1,1,0,0,-1,1,1,-1,0,-1,0,1];
for(const k of [2,3,4,5]){
  const y=[0];
  for(let i=k;i<=toy.length;i++)y.push(y.at(-1)+3+toy.slice(i-k,i).reduce((a,b)=>a+b));
  assert.equal(bound(y,k),2);
}

assert.deepEqual(data.map(d=>d.year),[2026,2023]);
for(const d of data){
  const v=d.values,n=v.length-1;
  assert.equal(n,d.year===2026?250:258);
  assert.ok(v.every(Number.isInteger)&&v[0]===0);
  assert.equal(d.centers.length,Math.floor(d.end)-d.left+1);
  assert.equal(d.sensitivity.same,n-2);
  const spans=Array.from({length:29},(_,i)=>bound(v,i+2));
  console.log(d.year,'minimum input spans for k=2..30',spans.join(','));
  assert.equal(Math.min(...spans),5);
  for(const key of ['step','week','h4']){
    const levels=key==='step'?v.map(x=>d.zero-d.pitch*x):d[key];
    const fit=d.fits[key],errors=[];
    for(const [i,y] of d.centers.entries()){
      if(y===null)continue;
      const t=(d.left+i-d.start)*n/(d.end-d.start);
      const j=Math.min(n-1,Math.floor(t));
      const pred=levels[j]+(t-j)*(levels[j+1]-levels[j]);
      errors.push(Math.abs(pred-y));
    }
    assert.equal(fit.all.n,errors.length);
    assert.ok(Math.abs(fit.all.rmse-Math.sqrt(errors.reduce((a,x)=>a+x*x,0)/errors.length))<.00001);
    assert.equal(fit.all.within,errors.filter(x=>x<=1).length);
    assert.equal(fit.union-fit.overlap,fit.changed);
    const rec=refs[d.year][key];
    assert.equal(rec.changed,fit.changed);
    assert.match(rec.id,/^ev_[a-f0-9]{64}$/);
    if(root){
      const artifact=k=>JSON.parse(read(join(root,'nc-'+d.year+'-'+k+'.json')));
      const result=artifact(key+'-rea');
      assert.equal(result.operation,'compare_web_screenshots');
      assert.equal(result.parameters.channel_threshold,0);
      for(const [slot,k] of [['before','ref'],['after',key]]){
        const png=artifact(k);
        const bytes=Buffer.from(png.data_base64,'base64');
        assert.equal(bytes.length,png.bytes);
        assert.equal(hash(bytes),result.parameters[slot+'_artifact_sha256']);
        assert.equal(hash(bytes),rec[slot]);
      }
      assert.equal(result.normalized_result.changed_pixels,fit.changed);
    }
  }
}
console.log('OK measured coordinates, interpolation, rolling-sum bound, six REA comparisons',root?'with local PNGs':'from records');
