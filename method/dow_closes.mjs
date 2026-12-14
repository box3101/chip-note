import {readFileSync} from 'node:fs';
import {join} from 'node:path';
const read=p=>readFileSync(p,'utf8').trim();
export function dowCloses(root){

  const prices=new Map();
  const csv=read(join(root,'djia-long.csv')).split(/\r?\n/).slice(1);
  for(const row of csv){
    const [,date,x]=row.split(',');
    if(date>='1914-12'&&date<'1985')prices.set(date,Number(x));
  }
  for(const row of read(join(root,'dow.raw')).split(/\r?\n/).slice(1)){
    if(!row.trim())continue;
    const [date,x]=row.split(',');
    if(date<'1999')prices.set(date,Number(x));
  }
  const chart=JSON.parse(read(join(root,'year-DJI.json'))).chart.result[0];
  chart.timestamp.forEach((t,i)=>prices.set(new Date(t*1000).toISOString().slice(0,10),chart.indicators.quote[0].close[i]));
  return prices;
}
