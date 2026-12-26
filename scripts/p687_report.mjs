// P687: the table of docs/perf/P687_CHURN_FAULTS.md and its CSV from
// docs/perf/_raw_p687_churn_faults.log, against the predictions fixed before
// the run (docs/perf/p687/p687_predictions.json). Rules:
// docs/perf/P687_CHURN_FAULTS_PREREG.md. `--check` compares.
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { strict as assert } from 'node:assert';

const DOC = 'docs/perf/P687_CHURN_FAULTS.md';
const CSV = 'docs/perf/P687_CHURN_FAULTS_summary.csv';
const STREAMS = ['0', '4', '8', '12', '16'];
const REPEATS = ['1', '2', '3'];
const predicted = JSON.parse(readFileSync('docs/perf/p687/p687_predictions.json', 'utf8'));
const log = readFileSync('docs/perf/_raw_p687_churn_faults.log', 'utf8').split('\n').map((l) => l.trimEnd());

// Which allocator ran: void unless each binary and each process says so.
const bin = Object.fromEntries(log.flatMap((l) => {
  const m = /^P687BIN (\w+) ([0-9a-f]{64}) sefer=(\d+) mimalloc=(\d+)$/.exec(l);
  return m ? [[m[1], { hash: m[2], sefer: +m[3], mimalloc: +m[4] }]] : [];
}));
assert.ok(bin.fast?.sefer > 0 && bin.fast.mimalloc === 0, 'void: `fast` is not sefer-alloc alone');
assert.ok(bin.mi?.mimalloc > 0 && bin.mi.hash !== bin.fast.hash, 'void: `mi` has no mimalloc');
const says = (arm) => log.find((l) => l.startsWith(`P687ID ${arm} [`)) ?? '';
assert.equal(says('fast'), 'P687ID fast []', 'void: `fast` answers as mimalloc');
for (const [arm, delay] of [['mi', '1000'], ['nopurge', '-1']]) {
  assert.match(says(arm), /\bv3\.3\.2\b/, `void: ${arm} is not mimalloc 3.3.2`);
  assert.match(says(arm), new RegExp(`'purge_delay': ${delay}\\b`), `void: purge delay of ${arm}`);
}
const field = (name) => log.find((l) => l.startsWith(`${name} `))?.slice(name.length + 1).trim();
const [cpu, src] = [field('P687CPU'), field('P687SRC')];
assert.match(src ?? '', /^[0-9a-f]{40}$/, 'void: no commit');

const runs = new Map();
for (const l of log) {
  const m = /^P687 (\d) (\d+) (\w+) (\{.*\})$/.exec(l);
  if (!m) continue;
  const r = JSON.parse(m[4]);
  // The judge prints `warm` twice, as a count and as a phase; the phase stays.
  assert.deepEqual([r.mode, r.threads, r.heap_mib, r.ops, r.churn.length], ['large_dense', 4, 256, 1250, 4]);
  const key = `${m[3]} ${m[2]} ${m[1]}`;
  assert.ok(!runs.has(key), `twice: ${key}`);
  runs.set(key, r);
}
assert.equal(runs.size, STREAMS.length * REPEATS.length * 2 + REPEATS.length, 'runs missing');

const middle = (v) => [...v].sort((a, b) => a - b)[1];
const csv = ['commit,cpu,arm,stream,repeat,churn_faults,all_faults_mib,peak_mib,wall_us'];
const measure = (arm, stream) => {
  const v = REPEATS.map((n) => runs.get(`${arm} ${stream} ${n}`));
  const faults = v.map((r) => r.churn[3]);
  const mib = v.map((r) => ((r.fill[3] + r.warm[3] + r.churn[3]) * 4096) / 2 ** 20);
  v.forEach((r, i) => csv.push([src, JSON.stringify(cpu), arm, stream, REPEATS[i], faults[i], mib[i].toFixed(0), r.peak_mib, r.wall_us].join()));
  return { faults, median: middle(faults), kept: middle(v.map((r, i) => mib[i] / r.peak_mib)) };
};
const inside = (x, [low, , high], margin) => x >= low * (1 - margin) && x <= high * (1 + margin);
const n = (x) => String(x).replace(/\B(?=(\d{3})+$)/g, ',');
const out = ['| `P678_THREAD` | build | predicted | three runs | median | within the rule |', '|--:|---|--:|--:|--:|---|'];
const failed = { fast: [], mi: [], nopurge: [] };
const ratios = {};
let kept = [];
for (const s of STREAMS) {
  const medians = {};
  for (const arm of s === '0' ? ['fast', 'mi', 'nopurge'] : ['fast', 'mi']) {
    const range = predicted[s][arm === 'fast' ? 'ours' : 'mi'];
    const got = measure(arm, s);
    const ok = inside(got.median, range, arm === 'fast' ? 0.03 : 0.1);
    if (!ok) failed[arm].push(s);
    if (arm !== 'fast') kept.push(got.kept);
    medians[arm] = got.median;
    out.push(`| ${s} | ${{ fast: '`production-fast`', mi: 'mimalloc', nopurge: 'mimalloc, no purge' }[arm]} | ${n(range[0])} to ${n(range[2])} | ${got.faults.map(n).join(' ')} | ${n(got.median)} | ${ok ? 'yes' : '**no**'} |`);
  }
  ratios[s] = medians.fast / medians.mi;
}
const others = STREAMS.slice(1);
const typical = Math.exp(others.reduce((a, s) => a + Math.log(ratios[s]), 0) / others.length);
const verdict = (v) => (v.length ? `**rejected** (streams ${v.join(', ')})` : 'accepted');
out.push('',
  `- Model of our cache: ${verdict(failed.fast)}. Model of mimalloc: ${verdict(failed.mi)}.`,
  `- Without purge: ${failed.nopurge.length ? '**outside the range**' : 'inside the range'}; all faults x 4 KiB are ${Math.min(...kept).toFixed(3)} to ${Math.max(...kept).toFixed(3)} of mimalloc's peak.`,
  `- Ours / mimalloc, medians: ${STREAMS.map((s) => `${s}: ${ratios[s].toFixed(2)}`).join(', ')}; geometric mean without 0: ${typical.toFixed(2)}, so the judge's streams are ${typical >= 1.5 ? 'typical' : typical <= 1.2 ? 'an exception' : 'neither typical nor an exception'}.`,
  `- ${cpu}; commit \`${src}\`.`);

const text = existsSync(DOC) ? readFileSync(DOC, 'utf8') : '# P687 — churn faults of `large_dense` on other random streams\n\n<!-- table -->\n<!-- /table -->\n';
const next = text.replace(/(<!-- table -->\n)[\s\S]*?(<!-- \/table -->)/, (_, a, b) => `${a}${out.join('\n')}\n${b}`);
const table = `${csv.join('\n')}\n`;
if (process.argv[2] === '--check') {
  assert.equal(next, text, 'the report is stale');
  assert.equal(readFileSync(CSV, 'utf8'), table, 'the CSV is stale');
  console.log('p687: up to date');
} else {
  writeFileSync(DOC, next);
  writeFileSync(CSV, table);
  console.log(out.join('\n'));
}
