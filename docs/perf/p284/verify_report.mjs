#!/usr/bin/env node
// P284: every table row of the generated reports must appear verbatim, in order, in the report document, so no table of the document is
// hand-typed; and every generated table cited by the document is regenerated from the committed raw data before the comparison.
// Usage (from the repository root): node docs/perf/p284/verify_report.mjs
import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';

const here = path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'));
const doc = fs.readFileSync(path.join(here, '..', 'P284_RP2_OWNER_PHASE_ATTRIBUTION.md'), 'utf8').split('\n');
const tmp = fs.mkdtempSync(path.join(process.env.TMPDIR || process.env.TEMP || '/tmp', 'p284-'));
const run = (script, args) => execFileSync(process.execPath, [path.join(here, script), ...args], { encoding: 'utf8' });
const g = (d) => path.join(tmp, d);
run('callgrind_report.mjs', [path.join(here, 'ir'), g('ir')]);
run('callgrind_report.mjs', [path.join(here, 'cachesim'), g('cachesim')]);
run('callgrind_report.mjs', [path.join(here, 'cachesim_ll32'), g('cachesim_ll32')]);
run('thp_report.mjs', [path.join(here, 'thp', 'raw.jsonl'), g('thp')]);
run('time_per_ir.mjs', [path.join(g('ir'), 'summary.csv'), path.join(here, 'thp', 'raw.jsonl'), g('tpi')]);

// committed copies must equal the regenerated files byte for byte
for (const [d, f] of [['ir', 'report.md'], ['ir', 'summary.csv'], ['cachesim', 'report.md'], ['cachesim', 'summary.csv'], ['cachesim_ll32', 'report.md'], ['cachesim_ll32', 'summary.csv'], ['thp', 'report.md'], ['thp', 'summary.csv'], ['tpi', 'time_per_ir.md'], ['tpi', 'time_per_ir.csv']]) {
  const committed = path.join(here, 'generated', `${d}_${f}`);
  assert.equal(fs.readFileSync(committed, 'utf8'), fs.readFileSync(path.join(g(d), f), 'utf8'), `generated/${d}_${f} differs from a fresh run`);
}
// every table row of the generated markdown files appears in the document, in order, per file
let checked = 0;
for (const [d, f] of [['ir', 'report.md'], ['cachesim', 'report.md'], ['cachesim_ll32', 'report.md'], ['thp', 'report.md'], ['tpi', 'time_per_ir.md']]) {
  const rows = fs.readFileSync(path.join(g(d), f), 'utf8').split('\n').filter((l) => l.startsWith('|'));
  let at = 0;
  for (const r of rows) {
    const k = doc.indexOf(r, at);
    assert(k >= 0, `${d}/${f}: table row missing or out of order in the document: ${r.slice(0, 100)}`);
    at = k + 1; checked++;
  }
}
console.log(`ok: generated files match a fresh run; ${checked} table rows found verbatim in the document`);
