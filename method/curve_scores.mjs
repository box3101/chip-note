import assert from 'node:assert/strict';
const mean=a=>a.reduce((s,v)=>s+v,0)/a.length;
const diff=(a,k)=>a.slice(k).map((v,i)=>v-a[i]);
const center=a=>{const m=mean(a);return a.map(v=>v-m)};
const dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0);
const near=(x,y,tol=1e-8)=>assert.ok(Math.abs(x-y)<tol,[x,y]);
function corr(x,y){
  const a=center(x),b=center(y);
  return dot(a,b)/Math.sqrt(dot(a,a)*dot(b,b));
}
function filter(x,h){
  const n=x.length;
  if(!h)return x.map((_,i)=>mean([-2,-1,0,1,2].map(k=>x[(i+k+n)%n])));
  // The Dirichlet kernel is an independent time-domain implementation of the FFT cutoff.
  const weights=x.map((_,i)=>i?Math.sin((2*h+1)*Math.PI*i/n)/Math.sin(Math.PI*i/n)/n:(2*h+1)/n);
  return x.map((_,i)=>x.reduce((s,v,j)=>s+v*weights[(i-j+n)%n],0));
}
function turns(a){
  const out=[];
  for(let i=10;i<a.length-10;i++){
    const window=a.slice(i-10,i+11);
    if(window.indexOf(Math.max(...window))===10)out.push([i,1]);
    else if(window.indexOf(Math.min(...window))===10)out.push([i,-1]);
  }
  return out;
}
function pairs(a,b){
  const options=[];
  for(const [i,kind] of turns(a))for(const [j,k] of turns(b)){
    if(k===kind&&Math.abs(i-j)<=5)options.push([i,j]);
  }
  const selected=[];
  for(const [i,j] of options.sort(([i,j],[u,v])=>Math.abs(i-j)-Math.abs(u-v))){
    if(selected.every(([x,y])=>x!==i&&y!==j))selected.push([i,j]);
  }
  return selected.sort((a,b)=>a[0]-b[0]);
}
export {mean,diff,center,dot,near,corr,filter,turns,pairs};
