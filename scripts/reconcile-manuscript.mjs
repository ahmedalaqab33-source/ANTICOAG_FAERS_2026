import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {resolve,dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
import {parseCsv,count,percent} from '../src/aggregate.mjs';
const root=resolve(dirname(fileURLToPath(import.meta.url)),'..');
const read=f=>parseCsv(readFileSync(resolve(root,'data/aggregated',f),'utf8'));
const flow=Object.fromEntries(read('TABLE01_DATA_FLOW.csv').map(r=>[r.stage,count(r.count,r.stage)]));
const missing=read('TABLE03_INDICATION_MISSINGNESS.csv');
const annual=read('TABLE02_TEMPORAL_REPORTING.csv');
const periods=read('FIG03_PERIOD_MISSINGNESS.csv');
const rows=[];
function compare(indicator,expected,actual) {
  rows.push({indicator,expected,actual,status:expected===actual?'PASS':'HOLD'});
}
for (const [k,v] of Object.entries({
  'DEMO rows':23992742,'Operational case identifiers':20006982,'FDA-deleted cases':98681,
  'Retained source reports':19908301,'Distinct anticoagulant report keys':770803,
  'Report-agent units':786570,'Primary-suspect units':385931,'Effective indication missingness C4':161451
})) compare(k,v,flow[k]);
for (const [agent,n,m,peakYear,peak,latest] of [
  ['APIXABAN',144765,83664,2021,20708,8677],['WARFARIN',43237,19559,2016,3701,384],
  ['DABIGATRAN',67165,21644,2011,11140,472],['EDOXABAN',7105,2113,2019,978,492],
  ['RIVAROXABAN',123659,34471,2015,19650,2280]
]) {
  const r=missing.find(x=>x.agent===agent);
  compare(agent+' PS',n,Number(r?.total_PS_units));
  compare(agent+' C4',m,Number(r?.missing_C4));
  const a=annual.filter(x=>x.agent===agent).sort((x,y)=>Number(y.n_ps)-Number(x.n_ps));
  compare(agent+' peak year',peakYear,Number(a[0]?.fda_year));
  compare(agent+' peak PS',peak,Number(a[0]?.n_ps));
  compare(agent+' 2025 PS',latest,Number(a.find(x=>x.fda_year==='2025')?.n_ps));
  const p=periods.filter(x=>x.agent===agent && x.role_scope==='PS' && x.dimension==='period');
  compare(agent+' period PS sum',n,p.reduce((s,x)=>s+count(x.n_units,'period n'),0));
  compare(agent+' period C4 sum',m,p.reduce((s,x)=>s+count(x.h_effectively_missing_C4,'period C4'),0));
}
compare('observed annual records',95,annual.length);
compare('pooled percentage rounded to 2 decimals',41.83,Number(percent(flow['Effective indication missingness C4'],flow['Primary-suspect units']).toFixed(2)));
const escape=v=>'"'+String(v).replaceAll('"','""')+'"';
const csv=['indicator,expected,actual,status',...rows.map(r=>Object.values(r).map(escape).join(','))].join('\n')+'\n';
const out=resolve(root,'results/reproduced'); mkdirSync(out,{recursive:true});
writeFileSync(resolve(out,'MANUSCRIPT_RESULT_RECONCILIATION.csv'),csv);
console.log(JSON.stringify({checks:rows.length,failures:rows.filter(r=>r.status!=='PASS').length}));
if(rows.some(r=>r.status!=='PASS')) process.exitCode=1;

