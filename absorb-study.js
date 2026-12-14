// Each strategy below sees the same events and liquidation dates. Index zero is cash.
const absorption = (() => {
  function median(values){
    if(!values.length)return null;
    const a=values.slice().sort((a,b)=>a-b);
    return (a[Math.floor(a.length/2)]+a[Math.floor((a.length-1)/2)])/2;
  }
  function evaluate(rows,choose){
    const entries=rows.map(r=>{
      const choice=choose(r);
      return Array.isArray(choice)?choice:r.trades[choice];
    }).filter(Boolean);
    const ret=entries.map(t=>t[0]);
    const mean=ret.reduce((s,x)=>s+x,0);
    const recovered=entries.filter(t=>t[3]!=null);
    return {
      n:ret.length,up:ret.filter(x=>x>0).length,median:median(ret),mean:ret.length?mean/ret.length:null,
      cash:rows.length?mean/rows.length:null,beat:entries.filter(t=>t[0]>t[4]).length,
      low:median(entries.map(t=>t[1])),worst:entries.length?Math.min(...entries.map(t=>t[2])):null,
      recovery:median(recovered.map(t=>t[3])),missing:ret.length-recovered.length
    };
  }
  function until12(r,i){
    const prices=[r.open[i],...r.close.slice(i),r.open[12]].map(v=>100+v);
    const floor=Math.min(...prices), low=prices.indexOf(floor);
    const recovery=prices.slice(low).findIndex(v=>v>=prices[0]);
    const mdd=Math.min(...prices.map((v,j)=>100*(v/Math.max(...prices.slice(0,j+1))-1)));
    const index=100*((100+r.trades[i][4])/(100+r.trades[12][4])-1);
    return [100*(prices.at(-1)/prices[0]-1),100*(floor/prices[0]-1),mdd,recovery<0?null:recovery,index];
  }
  function analyze(rows,key){
    const hits=rows.filter(r=>r.hit[key]),rest=rows.filter(r=>!r.hit[key]);
    const early=r=>r.hit[key]?r.hit[key]+2:0;
    const wait=r=>r.buy?12:0;
    function confirmed(r){
      if(!r.hit[key])return 0;
      for(let i=r.hit[key]+1;i<=11;i++)if(r.breakout[i])return i+1;
      return 0;
    }
    function detail(group){
      const diff=group.map(r=>r.trades[early(r)][0]-r.trades[12][0]);
      return {n:group.length,better:diff.filter(x=>x>0).length,delta:median(diff),
              sooner:median(group.map(r=>12-early(r))),a:evaluate(group,early),b:evaluate(group,()=>12)};
    }
    const labels=g=>({n:g.length,buy:g.filter(r=>r.buy).length,tail:g.filter(r=>r.tail).length,
      follow:g.filter(r=>r.follow).length,valid:g.filter(r=>r.follow!=null).length});
    const confirmedHits=hits.filter(confirmed);
    const before=hits.filter(r=>Math.max(...r.close.slice(1,early(r)))<=0);
    return {
      yes:labels(hits),no:labels(rest),matched:detail(hits),before:detail(before),
      overlap:detail(hits.filter(r=>r.buy)),falseHit:evaluate(hits.filter(r=>!r.buy),early),
      missed:evaluate(rest,wait),early:evaluate(rows,early),wait:evaluate(rows,wait),
      hybrid:evaluate(rows,r=>early(r)||wait(r)),always:evaluate(rows,()=>12),
      eight:evaluate(rows,r=>r.inst[8]>0?10:0),
      head:evaluate(hits,r=>until12(r,early(r))),
      recheck:evaluate(rows,r=>early(r)&&!r.buy?until12(r,early(r)):early(r)||wait(r)),
      delayed:evaluate(rows,r=>r.hit[key]?early(r)+1:0),confirmed:evaluate(rows,confirmed),
      confirmBetter:confirmedHits.filter(r=>r.trades[confirmed(r)][0]>r.trades[early(r)][0]).length,
      timing:median(hits.map(r=>r.hit[key]))
    };
  }
  return {analyze,median};
})();
if(typeof module!=='undefined')module.exports=absorption;
