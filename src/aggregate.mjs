// Aggregate-only validation for the descriptive study.
export function parseCsv(text) {
  text = text.replace(/^\uFEFF/, '');
  const rows = []; let row = [], field = '', quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c === '"' && text[i + 1] === '"') { field += '"'; i++; }
      else if (c === '"') quoted = false;
      else field += c;
    } else if (c === '"' && field === '') quoted = true;
    else if (c === ',') { row.push(field); field = ''; }
    else if (c === '\n' || c === '\r') {
      if (c === '\r' && text[i + 1] === '\n') i++;
      row.push(field); rows.push(row); row = []; field = '';
    } else field += c;
  }
  if (quoted) throw new Error('Unterminated CSV field');
  if (field !== '' || row.length) { row.push(field); rows.push(row); }
  if (!rows.length) return [];
  const header = rows.shift();
  if (new Set(header).size !== header.length) throw new Error('Duplicate CSV header');
  return rows.filter(r => r.some(v => v !== '')).map(r => {
    if (r.length !== header.length) throw new Error('CSV width mismatch');
    return Object.fromEntries(header.map((h, i) => [h, r[i]]));
  });
}
export function count(value, label) {
  if (!/^\d+$/.test(String(value)) || !Number.isSafeInteger(Number(value)))
    throw new Error('Invalid count: ' + label);
  return Number(value);
}
export function percent(n, d) {
  if (n < 0 || d < 0 || n > d) throw new Error('Invalid numerator/denominator');
  return d === 0 ? null : 100 * n / d;
}
export const agents = ['APIXABAN','WARFARIN','DABIGATRAN','EDOXABAN','RIVAROXABAN'];
export function reconcile(missing, annual, periods, flow) {
  const checks = [];
  const check = (name, ok, detail) => {
    checks.push({name, status: ok ? 'PASS' : 'HOLD', detail});
  };
  const byAgent = new Map();
  for (const r of missing) {
    if (!agents.includes(r.agent) || byAgent.has(r.agent)) throw new Error('Invalid agent key');
    const n = count(r.total_PS_units, 'PS'), m = count(r.missing_C4, 'C4');
    const non = count(r.non_C4, 'non-C4');
    if (!/^\d+(?:\.\d+)?$/.test(r.missing_C4_percent) || !n)
      throw new Error('Invalid percentage or denominator');
    byAgent.set(r.agent, {n,m,non,percent:percent(m,n)});
    check('partition ' + r.agent, m + non === n, 'C4 + non-C4 = PS');
    check('percentage ' + r.agent, Math.abs(percent(m,n) - Number(r.missing_C4_percent)) < 0.00001, 'Published percentage tolerance 1e-5');
  }
  check('five agents', byAgent.size === agents.length, String(byAgent.size));
  const sums = new Map(agents.map(a => [a,0])), seen = new Set();
  for (const r of annual) {
    const y = count(r.fda_year,'year'), key = r.agent + ':' + y;
    if (!sums.has(r.agent) || seen.has(key)) throw new Error('Invalid annual key: ' + key);
    seen.add(key);
    const ps = count(r.n_ps,'annual PS'), any = count(r.n_any_role,'any'), sus = count(r.n_suspect,'suspect');
    check('roles ' + key, ps <= sus && sus <= any, 'PS <= PS/SS <= any');
    check('year ' + key, y >= 2004 && y <= 2025, 'Archive year within study period');
    sums.set(r.agent, sums.get(r.agent) + ps);
  }
  for (const a of agents) check('annual PS ' + a, sums.get(a) === byAgent.get(a)?.n, String(sums.get(a)));
  check('observed agent-years', seen.size === 95, String(seen.size));
  const ps = [...byAgent.values()].reduce((s,r) => s+r.n,0);
  const c4 = [...byAgent.values()].reduce((s,r) => s+r.m,0);
  if (new Set(flow.map(r => r.stage)).size !== flow.length ||
      flow.some(r => !r.stage?.trim())) throw new Error('Invalid flow stage');
  const f = new Map(flow.map(r => [r.stage, count(r.count,r.stage)]));
  check('flow deletion', f.get('Operational case identifiers') - f.get('FDA-deleted cases') === f.get('Retained source reports'), 'Case identifiers less deletions');
  check('flow PS', ps === f.get('Primary-suspect units'), String(ps));
  check('flow C4', c4 === f.get('Effective indication missingness C4'), String(c4));
  check('period rows present', periods.length > 0, String(periods.length));
  for (const r of periods) {
    const n = count(r.n_units,'period n'), m = count(r.h_effectively_missing_C4,'period C4');
    check('period bounds ' + r.agent + ' ' + r.stratum_level, agents.includes(r.agent) && m <= n, m + '/' + n);
  }
  return {checks, pooled:{ps,c4,percent:percent(c4,ps)}, agents:Object.fromEntries(byAgent)};
}

