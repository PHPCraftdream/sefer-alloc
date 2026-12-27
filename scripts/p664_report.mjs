// P664 (task #664): offline judge, JSONL -> CSV on stdout. Prereg:
// docs/perf/p664_prereg.md. Arithmetic only; fails closed.
// usage: node scripts/p664_report.mjs <raw.jsonl...>
import { readFileSync } from 'node:fs';
import { strict as assert } from 'node:assert';

export const CASES = ['exit_trim', 'leaf_reserve', 'sidecar_reserve', 'reuse_trim', 'adaptive_scan'];
export const SLOW_FACTOR = 5;
export const REPS = 5;
const WIN = ['exit_trim', 'reuse_trim', 'adaptive_scan'];
const LIN = ['leaf_reserve', 'sidecar_reserve', 'reuse_trim', 'adaptive_scan'];
const OS_CASES = new Map([['Windows', WIN], ['Linux', LIN]]);
const FIELDS = ['v', 'os', 'case', 'rep', 'seq', 'hits', 'ns', 'window_ns'];

const safePos = (o, k) => {
  assert.ok(Number.isSafeInteger(o[k]) && o[k] > 0, `${k} must be a safe positive integer`);
};

export function parseLine(line) {
  const o = JSON.parse(line);
  assert.deepEqual(Object.keys(o).sort(), FIELDS.sort(), 'unexpected fields');
  assert.equal(o.v, 1, 'v must be 1');
  assert.ok(o.os === 'Windows' || o.os === 'Linux', 'bad os');
  assert.ok(CASES.includes(o.case), 'bad case');
  assert.ok(OS_CASES.get(o.os).includes(o.case),
    `${o.case} is not a ${o.os} case (allowed: ${OS_CASES.get(o.os).join(', ')})`);
  assert.ok(Number.isSafeInteger(o.rep) && o.rep >= 1 && o.rep <= REPS, 'bad rep');
  assert.ok(Number.isSafeInteger(o.seq) && o.seq > 0, 'bad seq');
  assert.ok(Number.isSafeInteger(o.hits) && o.hits >= 0, 'hits must be a safe integer >= 0');
  safePos(o, 'ns');
  safePos(o, 'window_ns');
  assert.ok(o.ns <= o.window_ns, 'ns must not exceed window_ns');
  return o;
}

const median = (v) => [...v].sort((a, b) => a - b)[Math.floor(v.length / 2)];

export function report(text) {
  const seen = new Set();
  const byCell = new Map();
  for (const line of text.split(/\r?\n/)) {
    if (line.trim() === '') continue;
    const o = parseLine(line);
    const arm = o.hits > 0 ? 'hit' : 'ctrl';
    const k = `${o.os}|${o.case}|${o.rep}|${arm}|${o.seq}`;
    assert.ok(!seen.has(k), `duplicate seq ${k}`);
    seen.add(k);
    const cell = `${o.os}|${o.case}`;
    let c = byCell.get(cell);
    if (!c) byCell.set(cell, (c = { os: o.os, case: o.case, reps: new Map() }));
    let r = c.reps.get(o.rep);
    if (!r) c.reps.set(o.rep, (r = { hit: [], ctrl: [], win: [] }));
    (arm === 'hit' ? r.hit : r.ctrl).push(o.ns);
    r.win.push(o.window_ns);
  }
  // Fail closed: full coverage, exactly REPS reps, both arms in each.
  for (const [os, list] of OS_CASES) for (const c of list) {
    const cell = byCell.get(`${os}|${c}`);
    assert.ok(cell && cell.reps.size === REPS, `missing/incomplete cell ${os}|${c}`);
    for (const [rep, r] of cell.reps) {
      assert.ok(r.hit.length > 0, `${os}|${c} rep ${rep}: no hit arm`);
      assert.ok(r.ctrl.length > 0, `${os}|${c} rep ${rep}: no control arm`);
    }
  }
  const head = 'os,case,reps,verdict,probe_med_ns,peak_ns,window_med_ns,ratio';
  const rows = [...byCell.values()].map((c) => {
    const hitMax = [...c.reps.values()].map((r) => Math.max(...r.hit));
    const ctrlMax = [...c.reps.values()].map((r) => Math.max(...r.ctrl));
    const probe = median(hitMax), ctrl = median(ctrlMax);
    return {
      os: c.os, case: c.case, reps: c.reps.size,
      verdict: probe > SLOW_FACTOR * ctrl ? 'SLOW' : 'OK',
      probe_med_ns: probe, peak_ns: Math.max(...hitMax),
      window_med_ns: median([...c.reps.values()].map((r) => median(r.win))),
      ratio: (probe / ctrl).toFixed(2),
    };
  }).sort((a, b) => (a.os + a.case).localeCompare(b.os + b.case));
  return `${[head, ...rows.map((r) => [r.os, r.case, r.reps, r.verdict, r.probe_med_ns,
    r.peak_ns, r.window_med_ns, r.ratio].join(','))].join('\n')}\n`;
}

if (process.argv[1] && process.argv[1].replace(/\\/g, '/').endsWith('p664_report.mjs')) {
  process.stdout.write(report(process.argv.slice(2)
    .map((p) => readFileSync(p, 'utf8')).join('\n')));
}
