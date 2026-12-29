import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {readFileSync, writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

export function restricted(path) {
  return /(^|\/)(\.env(?:\..*)?|private|restricted|submission|node_modules)(\/|$)|\.(zip|docx?|xlsx?|duckdb.*|parquet|sqlite.*|pem|key|rds|sav|db|log)$/i.test(path);
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  process.chdir(fileURLToPath(new URL('../', import.meta.url)));
  const target = 'manifests/public-snapshot.json';
  const files = execFileSync('git', ['ls-files','-z'], {encoding:'utf8'}).split('\0').filter(Boolean).sort();
  const entries = {};
  for (const path of files) {
    if (path === target) continue;
    if (restricted(path)) throw Error('Restricted file type or directory');
    const bytes = readFileSync(path);
    if (/gh[pousr]_[a-zA-Z0-9]{30,}|AKIA[A-Z0-9]{16}|-----BEGIN (?:RSA |EC )?PRIVATE KEY-----/.test(bytes.toString()))
      throw Error('Possible secret in tracked files');
    entries[path] = createHash('sha256').update(bytes).digest('hex');
  }
  const snapshot = JSON.stringify(entries, null, 2) + '\n';
  if (process.argv.includes('--write')) writeFileSync(target, snapshot);
  else if (snapshot !== readFileSync(target,'utf8')) throw Error('Snapshot mismatch');
  console.log(Object.keys(entries).length, 'tracked files checked');
}
