import test from 'node:test';
import assert from 'node:assert/strict';
import {parseCsv,count,percent,reconcile} from '../src/aggregate.mjs';
test('CSV handles quoted newlines and escaped quotes', () => {
  assert.deepEqual(parseCsv('a,b\r\n"x\n""y",2\r\n'),[{a:'x\n"y',b:'2'}]);
});
test('CSV rejects malformed records', () => {
  assert.throws(() => parseCsv('a,b\n1\n'));
  assert.throws(() => parseCsv('a\n"unterminated'));
  assert.throws(() => parseCsv('a,a\n1,2'));
});
test('counts and percentages reject invalid values', () => {
  assert.equal(count('0','n'),0); assert.throws(() => count('','n'));
  assert.throws(() => count('-1','n')); assert.equal(percent(0,0),null);
  assert.equal(percent(1,4),25); assert.throws(() => percent(5,4));
});
test('duplicate agent records are rejected', () => {
  assert.throws(() => reconcile([{agent:'APIXABAN',total_PS_units:'1',missing_C4:'0',non_C4:'1',missing_C4_percent:'0'},{agent:'APIXABAN'}],[],[],[]));
});

