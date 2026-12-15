#!/usr/bin/env node
// G1 wild judge driver (measurement only): runs examples/g1_wild_judge.rs one
// process at a time (the machine is shared; each run is bounded to 4 GiB peak
// RSS by the example itself), sefer and mimalloc in ABBA order per round, and
// derives one table per scenario: min ns/op per arm, median peak RSS per arm.
//
// Usage: node scripts/g1_wild_judge.mjs --out DIR [--rounds 2] [--seed 1]
//          [--scale 1] [--scenarios grow64,grow1k,...] [--bin PATH]
// Writes DIR/raw.jsonl (one line per process), DIR/summary.csv, DIR/table.md.
import { execFileSync, spawnSync } from 'node:child_process';
import { mkdirSync, writeFileSync, appendFileSync, existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { REPO_ROOT } from './lib.mjs';

const SCENARIOS = ['grow64', 'grow1k', 'growmix', 'regrow', 'large', 'wild', 'phase'];
const argv = process.argv.slice(2);

// Strict fail-closed validation of one ordinary sefer/mi timing record. P496
// route-diagnostic rows are not timing evidence: the route observer runs
// INSIDE the timer and such rows publish explicit `p496_route` (object for
// sefer, null for mi/sys), the ROOT marker `p496_diagnostic_only:true` on
// every arm, and null latencies. Reject them BEFORE any record can reach
// raw.jsonl or the timing reducer. The marker is refused on PRESENCE (any
// value, any arm), so a renamed/lost `p496_route` key cannot smuggle a
// diagnostic row into timing evidence. Extracted so the cargo-free
// `--selftest` exercises the exact production predicate.
function timingRecordError(rec, label) {
  if (rec === null || typeof rec !== 'object' || Array.isArray(rec)) {
    return `${label}: judge line is not a JSON object`;
  }
  if (Object.prototype.hasOwnProperty.call(rec, 'p496_diagnostic_only')) {
    return `${label}: P496 diagnostic-only record (explicit p496_diagnostic_only root marker); this timing judge cannot reduce it`;
  }
  if (Object.prototype.hasOwnProperty.call(rec, 'p496_route')) {
    return `${label}: P496 route-diagnostic record (explicit p496_route present); this timing judge cannot reduce it`;
  }
  if (!Number.isFinite(rec.ns_per_op)) {
    return `${label}: published a non-finite ns_per_op (${JSON.stringify(rec.ns_per_op)}); refusing to reduce it`;
  }
  if (Object.prototype.hasOwnProperty.call(rec, 'ns_per_op_raw') && !Number.isFinite(rec.ns_per_op_raw)) {
    return `${label}: published a non-finite ns_per_op_raw (${JSON.stringify(rec.ns_per_op_raw)}); refusing to reduce it`;
  }
  return null;
}
function assertTimingRecord(rec, label) {
  const err = timingRecordError(rec, label);
  if (err) throw new Error(err);
}
function selftest() {
  let checks = 0;
  const ok = (rec, label) => { if (timingRecordError(rec, label) !== null) throw new Error(`selftest: valid ${label} rejected`); checks++; };
  const bad = (rec, label, needle) => {
    const got = timingRecordError(rec, label);
    if (got === null || !got.includes(needle)) throw new Error(`selftest: invalid ${label} not rejected (${got})`);
    checks++;
  };
  ok({ scenario: 'grow64', arm: 'sefer', ns_per_op: 1.25, ns_per_op_raw: 1.5 }, 'ordinary timing row');
  ok({ scenario: 'grow64', arm: 'sefer', ns_per_op: 1.25 }, 'ordinary timing row without ns_per_op_raw');
  // Positive control: an actual legacy record from docs/perf/wg1/win_raw.jsonl
  // (outer `{..., r:{...}}`) must be accepted with no ns_per_op_raw field.
  const legacyLine = readFileSync(join(REPO_ROOT, 'docs', 'perf', 'wg1', 'win_raw.jsonl'), 'utf8').split(/\r?\n/).find((l) => l.trim() !== '');
  const legacyOuter = JSON.parse(legacyLine);
  if (legacyOuter === null || typeof legacyOuter !== 'object' || legacyOuter.r === null || typeof legacyOuter.r !== 'object') {
    throw new Error('selftest: legacy win_raw.jsonl line lacks outer r object');
  }
  if (Object.prototype.hasOwnProperty.call(legacyOuter.r, 'ns_per_op_raw')) {
    throw new Error('selftest: legacy win_raw.jsonl record unexpectedly has ns_per_op_raw');
  }
  ok(legacyOuter.r, 'legacy win_raw.jsonl r record without ns_per_op_raw');
  bad({ scenario: 'grow64', arm: 'sefer', ns_per_op: null, ns_per_op_raw: null, p496_route: { applicable: true } }, 'p496 object', 'p496_route');
  bad({ scenario: 'grow64', arm: 'mi', ns_per_op: null, ns_per_op_raw: null, p496_route: null }, 'p496 null', 'p496_route');
  // Root `p496_diagnostic_only` marker: refused on presence, for every arm and
  // every value (true/false/null), even when latencies look ordinary.
  bad({ scenario: 'grow64', arm: 'sefer', ns_per_op: null, ns_per_op_raw: null, p496_route: { applicable: true }, p496_diagnostic_only: true }, 'p496 route + marker true', 'p496_diagnostic_only');
  bad({ scenario: 'grow64', arm: 'mi', ns_per_op: null, ns_per_op_raw: null, p496_route: null, p496_diagnostic_only: true }, 'p496 route null + marker true', 'p496_diagnostic_only');
  bad({ scenario: 'grow64', arm: 'sys', ns_per_op: 1.25, ns_per_op_raw: 1.5, p496_diagnostic_only: true }, 'marker true on ordinary-looking sys row', 'p496_diagnostic_only');
  bad({ scenario: 'grow64', arm: 'sefer', ns_per_op: 1.25, ns_per_op_raw: 1.5, p496_diagnostic_only: false }, 'marker false', 'p496_diagnostic_only');
  bad({ scenario: 'grow64', arm: 'sefer', ns_per_op: 1.25, ns_per_op_raw: 1.5, p496_diagnostic_only: null }, 'marker null', 'p496_diagnostic_only');
  bad({ scenario: 'grow64', arm: 'sefer', ns_per_op: null, ns_per_op_raw: 1.5 }, 'null ns_per_op', 'ns_per_op');
  bad({ scenario: 'grow64', arm: 'sefer', ns_per_op: 1.5, ns_per_op_raw: null }, 'null ns_per_op_raw', 'ns_per_op_raw');
  bad({ scenario: 'grow64', arm: 'sefer', ns_per_op: 1.5, ns_per_op_raw: '1.5' }, 'string ns_per_op_raw', 'ns_per_op_raw');
  bad({ scenario: 'grow64', arm: 'sefer', ns_per_op: 1.5, ns_per_op_raw: Number.NaN }, 'NaN ns_per_op_raw', 'ns_per_op_raw');
  bad({ scenario: 'grow64', arm: 'sefer', ns_per_op: Number.NaN, ns_per_op_raw: 1.5 }, 'NaN ns_per_op', 'ns_per_op');
  bad({ scenario: 'grow64', arm: 'sefer', ns_per_op: 1.5, ns_per_op_raw: Number.POSITIVE_INFINITY }, 'infinite ns_per_op_raw', 'ns_per_op_raw');
  bad(null, 'non-object', 'JSON object');
  console.log(`g1_wild_judge selftest: ${checks} checks passed`);
}
if (argv.length === 1 && argv[0] === '--selftest') {
  selftest();
  process.exit(0);
}
const opt = (k, d) => { const i = argv.indexOf(k); return i >= 0 ? argv[i + 1] : d; };
const out = opt('--out', null);
if (!out) throw new Error('--out DIR is required');
const p496Env = process.env.WJ_P496_ROUTE_DIAG;
if (p496Env !== undefined && p496Env !== '0') {
  throw new Error('WJ_P496_ROUTE_DIAG selects the P496 route-diagnostic mode; this ordinary timing judge cannot reduce those records (fail closed)');
}
const p448Env = process.env.WJ_P448_NO_FLUSH_DIAG;
if (p448Env !== undefined && p448Env !== '0') {
  throw new Error('WJ_P448_NO_FLUSH_DIAG selects the P448 bounded no-flush diagnostic mode; this ordinary timing judge cannot reduce those records (fail closed)');
}
const rounds = Number(opt('--rounds', '2'));
const seed = opt('--seed', '1');
const scale = opt('--scale', '1');
const scenarios = opt('--scenarios', SCENARIOS.join(',')).split(',');
for (const s of scenarios) if (!SCENARIOS.includes(s)) throw new Error(`unknown scenario ${s}`);

const exe = process.platform === 'win32' ? '.exe' : '';
let bin = opt('--bin', null);
if (!bin) {
  execFileSync('cargo', ['build', '--release', '-q', '--example', 'g1_wild_judge', '--features', 'production'],
    { cwd: REPO_ROOT, stdio: 'inherit' });
  bin = join(REPO_ROOT, 'target', 'release', 'examples', `g1_wild_judge${exe}`);
}
if (!existsSync(bin)) throw new Error(`binary not found: ${bin}`);
mkdirSync(out, { recursive: true });
const raw = join(out, 'raw.jsonl');
writeFileSync(raw, '');

const runs = [];
for (const sc of scenarios) {
  for (let r = 0; r < rounds; r++) {
    for (const arm of ['sefer', 'mi', 'mi', 'sefer']) {
      const p = spawnSync(bin, [sc, arm, seed, scale], { encoding: 'utf8' });
      if (p.status !== 0) {
        throw new Error(`${sc} ${arm} failed (status ${p.status}): ${p.stderr.trim()}`);
      }
      const line = p.stdout.trim().split('\n').pop();
      const parsed = JSON.parse(line);
      if (parsed !== null && typeof parsed === 'object' && !Array.isArray(parsed)
          && (Object.prototype.hasOwnProperty.call(parsed, 'p448_diagnostic_only')
              || Object.prototype.hasOwnProperty.call(parsed, 'p448_no_flush')
              || Object.prototype.hasOwnProperty.call(parsed, 'p448_oracle'))) {
        throw new Error(`${sc} ${arm}: P448 diagnostic-only record (p448_diagnostic_only / p448_no_flush / p448_oracle present); this timing judge cannot reduce it`);
      }
      const rec = { ...parsed, round: r };
      assertTimingRecord(rec, `${sc} ${arm}`);
      appendFileSync(raw, JSON.stringify(rec) + '\n');
      runs.push(rec);
      console.log(`${sc} r${r} ${arm} ${rec.ns_per_op} ns/op peak ${(rec.peak_rss / 2 ** 20).toFixed(0)} MiB`);
    }
  }
}

const median = (a) => { const s = [...a].sort((x, y) => x - y); const m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
const rows = [];
for (const sc of scenarios) {
  const of = (arm) => runs.filter((x) => x.scenario === sc && x.arm === arm);
  const [s, m] = [of('sefer'), of('mi')];
  const sums = new Set([...s, ...m].map((x) => x.checksum));
  if (sums.size !== 1) throw new Error(`${sc}: arms ran different op sequences (checksums ${[...sums]})`);
  const ns = (v) => Math.min(...v.map((x) => x.ns_per_op));
  const rss = (v) => median(v.map((x) => x.peak_rss));
  const row = {
    scenario: sc, ops: s[0].ops, runs: s.length,
    sefer_ns: ns(s), mi_ns: ns(m), sefer_rss: rss(s), mi_rss: rss(m),
  };
  row.ns_ratio = row.sefer_ns / row.mi_ns;
  row.rss_ratio = row.sefer_rss / row.mi_rss;
  rows.push(row);
}

const head = 'scenario,ops,runs_per_arm,sefer_ns_min,mi_ns_min,ns_ratio,sefer_peak_rss_median,mi_peak_rss_median,rss_ratio,seed,scale';
writeFileSync(join(out, 'summary.csv'), [head, ...rows.map((r) =>
  [r.scenario, r.ops, r.runs, r.sefer_ns, r.mi_ns, r.ns_ratio.toFixed(4), r.sefer_rss, r.mi_rss, r.rss_ratio.toFixed(4), seed, scale].join(','))].join('\n') + '\n');
const mib = (b) => (b / 2 ** 20).toFixed(0);
const md = [
  `# g1_wild_judge: seed ${seed}, scale ${scale}, ${rounds} round(s) of ABBA per scenario, one process per run`,
  '',
  'ns = min over runs of ns per op (op = one alloc, free or realloc); RSS = median peak RSS. Ratio = sefer / mimalloc (< 1: sefer better).',
  '',
  '| Scenario | ops | sefer ns/op | mi ns/op | time ratio | sefer peak MiB | mi peak MiB | RSS ratio |',
  '|---|---:|---:|---:|---:|---:|---:|---:|',
  ...rows.map((r) => `| ${r.scenario} | ${r.ops} | ${r.sefer_ns.toFixed(2)} | ${r.mi_ns.toFixed(2)} | ${r.ns_ratio.toFixed(3)} | ${mib(r.sefer_rss)} | ${mib(r.mi_rss)} | ${r.rss_ratio.toFixed(3)} |`),
  '',
].join('\n');
writeFileSync(join(out, 'table.md'), md);
console.log('\n' + md);
