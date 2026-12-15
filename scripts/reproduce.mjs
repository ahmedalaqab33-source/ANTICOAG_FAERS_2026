import {readFileSync, writeFileSync, mkdirSync} from 'node:fs';
import {resolve, dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
import {parseCsv, reconcile} from '../src/aggregate.mjs';
const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
if (process.argv.includes('--full')) {
  console.error('Full raw reconstruction is unavailable in this release. See docs/REPRODUCIBILITY.md.');
  process.exit(2);
}
const read = f => parseCsv(readFileSync(resolve(root,'data/aggregated',f),'utf8'));
const result = reconcile(read('TABLE03_INDICATION_MISSINGNESS.csv'),
  read('TABLE02_TEMPORAL_REPORTING.csv'), read('FIG03_PERIOD_MISSINGNESS.csv'),
  read('TABLE01_DATA_FLOW.csv'));
const out = resolve(root,'results/reproduced');
mkdirSync(out,{recursive:true});
writeFileSync(resolve(out,'aggregate_validation.json'), JSON.stringify(result,null,2) + '\n');
const failures = result.checks.filter(c => c.status !== 'PASS');
console.log(JSON.stringify({checks:result.checks.length, failures:failures.length, pooled:result.pooled}));
if (failures.length) process.exitCode = 1;

