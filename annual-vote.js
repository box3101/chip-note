// Annual comparisons use only completed years available on December 11.
const annualVote=(()=>{
  const direction=(v,i)=>Math.sign(v[i+4]-v[i]);
  const agree=(a,b)=>a===b?a:0;
  function pick(market,keys,year){
    const train=market.rows.filter(r=>r.year>=year-6&&r.year<=year-2);
    if(train.length!==5)return null;
    let best=null,score=-Infinity;
    for(const k of keys){
      const value=train.reduce((sum,r)=>sum+r.calls[k][1],0);
      if(value>score){score=value;best=k}
    }
    return best;
  }
  function blocks(row){
    const {annual,fast}=row.paths;
    return Array.from({length:12},(_,j)=>{
      const index=j*4;
      return {index,signal:agree(direction(annual,index),direction(fast,index)),
              actual:row.actual.length?direction(row.actual,index):null};
    });
  }
  function summary(market,keys,start,end,origin=market){
    const s={total:0,up:0,annual:0,mid:0,best:0,transfer:0,bull:0,bullHit:0,bear:0,bearHit:0,sameUp:0,holdUp:0};
    for(const r of market.rows){
      if(r.year<start||r.year>end||!r.actual.length)continue;
      const best=pick(market,keys,r.year),transfer=pick(origin,keys,r.year);
      if(!best||!transfer)throw new Error('Five complete years required');
      for(const {index,signal,actual} of blocks(r)){
        s.total++;
        const rising=actual>0;
        s.up+=rising;
        const correct=k=>(direction(r.paths[k],index)>0)===rising;
        s.annual+=correct('annual');
        s.mid+=correct('mid');
        s.best+=correct(best);
        s.transfer+=correct(transfer);
        if(!signal){s.holdUp+=rising;continue}
        s.sameUp+=rising;
        if(signal>0){s.bull++;s.bullHit+=rising}
        else{s.bear++;s.bearHit+=actual<0}
      }
    }
    return s;
  }
  function february(row){
    const index=row.dates.findIndex(d=>d.slice(5)>='02-12');
    const sign=v=>Math.sign(v[index]-v[0]);
    return {index,signal:agree(sign(row.paths.annual),sign(row.paths.fast)),
            actual:row.actual.length?sign(row.actual):null};
  }
  return {pick,blocks,agree,summary,february};
})();
if(typeof module!=='undefined')module.exports=annualVote;
