// node method/generate_path.mjs KOSPI 2026-10-30 > output.csv
// node method/generate_path.mjs input.csv 2026-10-30 --json
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import engine from '../path-engine.js';

export function markets(){
  return JSON.parse(readFileSync(new URL('../path-history.js',import.meta.url),'utf8').trim().replace(/^const pathHistory=/,'').slice(0,-1));
}
export function load(code){
  if(code.toLowerCase().endsWith('.csv'))return engine.csv(readFileSync(code,'utf8'));
  const data=markets();
  if(!Object.hasOwn(data,code))throw Error('종목 코드 또는 CSV 경로가 필요합니다. '+Object.keys(data).join(', '));
  return engine.unpack(data[code]);
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
  const [, ,code='KOSPI',asof,mode]=process.argv;
  const rows=load(code);
  const generate=['auto','decade','shifted'].includes(mode)?engine.autoc:
    ['peaks','bands','balanced'].includes(mode)?engine.spectrum:
    ['speed','turn','plain'].includes(mode)?engine.timing:engine.generate;
  const extra=generate===engine.autoc?[365,false,process.argv[5]]:[];
  const path=generate(rows,asof||engine.iso(rows.at(-1)[0]),mode,...extra);
  process.stdout.write(mode==='--json'?JSON.stringify(path)+'\n':engine.exportCSV(path));
}
