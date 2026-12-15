import {readFileSync, statSync} from 'node:fs';
import {resolve, dirname, sep} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import {parseCsv} from '../src/aggregate.mjs';
const root=resolve(dirname(fileURLToPath(import.meta.url)),'..');
const entries=parseCsv(readFileSync(resolve(root,'SHA256_MANIFEST.csv'),'utf8'));
let failures=0;
for (const entry of entries) {
  const file=resolve(root,entry.relative_path);
  try {
    if (!file.startsWith(root+sep)) throw Error('Invalid path');
    const digest=createHash('sha256').update(readFileSync(file)).digest('hex').toUpperCase();
    if (digest!==entry.sha256 || statSync(file).size!==Number(entry.bytes)) throw Error('Mismatch');
  } catch { console.error('FAIL',entry.relative_path); failures++; }
}
console.log(JSON.stringify({entries:entries.length,failures}));
if (failures) process.exitCode=1;
