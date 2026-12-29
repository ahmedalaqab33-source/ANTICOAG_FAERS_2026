import test from 'node:test';
import assert from 'node:assert/strict';
import {reconcile} from '../src/aggregate.mjs';
import {restricted} from '../scripts/snapshot.mjs';

const row = {agent:'APIXABAN',total_PS_units:'4',missing_C4:'1',non_C4:'3',missing_C4_percent:'25'};
const year = {agent:row.agent,fda_year:'2020',n_ps:'4',n_suspect:'5',n_any_role:'6'};
const stage = {stage:'Example',count:'4'};
test('duplicate flow keys cannot overwrite counts', () =>
  assert.throws(() => reconcile([],[],[],[stage,stage]), /flow stage/));
test('missing stage fails schema validation', () =>
  assert.throws(() => reconcile([],[],[],[{count:'1'}]), /flow stage/));
test('missing percentages cannot stand for zero', () =>
  assert.throws(() => reconcile([{...row,missing_C4_percent:''}],[],[],[]), /percentage/));
test('missing count column fails', () =>
  assert.throws(() => reconcile([{...row,non_C4:undefined}],[],[],[]), /count/));
test('duplicate years fail', () =>
  assert.throws(() => reconcile([row],[year,year],[],[]), /annual key/));
test('common private file patterns are denied', () => {
  for (const path of ['private/a.csv','a.DUCKDB.wal','draft.docx','data/.env.local','a.zip','a.pfx','data/raw/items.csv','manuscripts/draft.md','a.tar.gz'])
    assert.ok(restricted(path));
  assert.ok(!restricted('data/aggregated/example.csv'));
});
