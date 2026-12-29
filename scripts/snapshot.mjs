import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {lstatSync, readFileSync, writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

export function restricted(path) {
  return /(^|\/)(\.env(?:\..*)?|private|restricted|submission|node_modules|raw|manuscripts?|reviewers?|\.venv)(\/|$)|\.(7z|tar|gz|rar|zip|p12|pfx|docx?|xlsx?|duckdb.*|parquet|sqlite.*|pem|key|rds|sav|db|log)$/i.test(path);
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  process.chdir(fileURLToPath(new URL('../', import.meta.url)));
  const target = 'manifests/public-snapshot.json';
  const files = execFileSync('git', ['ls-files','-z'], {encoding:'utf8'}).split('\0').filter(Boolean).sort();
  if (files.includes(target) && !lstatSync(target).isFile())
    throw Error('The snapshot must be a regular file');
  const entries = Object.create(null);
  for (const path of files) {
    if (path === target) continue;
    if (restricted(path)) throw Error('Restricted file type or directory');
    if (!lstatSync(path).isFile()) throw Error('Only regular files are allowed');
    const bytes = readFileSync(path);
    if (/github_pat_[A-Za-z0-9_]{40,}|gh[pousr]_[a-zA-Z0-9]{30,}|AKIA[A-Z0-9]{16}|-----BEGIN (?:RSA |EC )?PRIVATE KEY-----/.test(bytes.toString()))
      throw Error('Possible secret in tracked files');
    entries[path] = createHash('sha256').update(bytes).digest('hex');
  }
  const snapshot = JSON.stringify(entries, null, 2) + '\n';
  if (process.argv.includes('--write')) writeFileSync(target, snapshot);
  else if (snapshot !== readFileSync(target,'utf8')) throw Error('Snapshot mismatch');
  console.log(Object.keys(entries).length, 'tracked files checked');
}
