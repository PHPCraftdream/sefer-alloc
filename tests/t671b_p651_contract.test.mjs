// Task #671b static contract test for the two new opt-in P651 loads: the
// 8/16-thread exchange cells (p321_mt_judge) and the `frag_mix`
// fragmentation scenario (g1_wild_judge), whose report must keep end and
// peak resident memory for both allocators. Text assertions over the real
// sources only — no cargo, no run. Each assertion fails (RED) when the
// scenario stops being opt-in, loses its registration, loses its routing,
// drops a thread count, or when the record/pipeline loses a memory field.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const read = (rel) =>
  readFileSync(fileURLToPath(new URL('../' + rel, import.meta.url)), 'utf8');

const tools = read('docs/perf/p651/p651_tools.py');
const judge = read('examples/g1_wild_judge/enabled.rs');
const workloads = read('examples/g1_wild_judge/workloads.rs');
const recordTail = read('examples/g1_wild_judge/record_tail.rs');
const mtJudge = read('examples/p321_mt_judge/enabled.rs');
const canonical = read('docs/perf/p626/p626_slot_tools.py');

/**
 * Quoted strings and bare integer literals of the first `NAME = (...)`
 * tuple in `text`, in order (integers become decimal strings, so the
 * exchange cells' unquoted thread counts compare like the rest).
 */
const tupleStrings = (text, name) => {
  const start = text.indexOf(`${name} = `);
  assert.notEqual(start, -1, `${name} tuple missing`);
  const depthStart = text.indexOf('(', start);
  let depth = 0;
  let end = depthStart;
  for (; end < text.length; end++) {
    if (text[end] === '(') depth++;
    else if (text[end] === ')') {
      depth--;
      if (depth === 0) break;
    }
  }
  // Strip Python comments first, so trailing `# task #NNN` markers never
  // leak numbers into the token list.
  const body = text
    .slice(depthStart + 1, end)
    .split('\n')
    .map((line) => line.split('#')[0])
    .join('\n');
  return [...body.matchAll(/'([^']+)'|(\d+)/g)].map((m) => m[1] ?? m[2]);
};

const DEFAULT_SEVEN = ['grow64', 'grow1k', 'growmix', 'regrow', 'large', 'wild', 'phase'];
const NEW_G1 = ['frag_mix'];
const NEW_EXCHANGE = [
  'exchange_fixed64_t8',
  'exchange_fixed64_t16',
  'exchange_mixed_t8',
  'exchange_mixed_t16',
];

test('the default scenario list is unchanged (canonical seven, untouched tuple)', () => {
  assert.deepEqual(tupleStrings(canonical, 'SCENARIOS'), DEFAULT_SEVEN);
  // p651 still takes its defaults from that canonical tuple, both for the
  // allowed-set base and for an empty dispatch.
  assert.ok(tools.includes('SCENARIOS = tuple(T.SCENARIOS)'), 'default set base');
  assert.ok(tools.includes('or list(SCENARIOS)'), 'empty dispatch defaults to the seven');
  for (const name of [...NEW_G1, ...NEW_EXCHANGE]) {
    assert.ok(!DEFAULT_SEVEN.includes(name), `${name} must not be a default scenario`);
  }
});

test('frag_mix and the t8/t16 cells are registered opt-in, in ALLOWED order', () => {
  // The tuple holds only the extensions (the canonical seven enter through
  // `SCENARIOS +`, asserted in the previous test). Frozen extension list:
  // the previous registration plus exactly the new names, exchange cells in
  // shape-major, ascending-thread order.
  const allowed = tupleStrings(tools, 'ALLOWED_SCENARIOS');
  assert.deepEqual(allowed, [
    'large_dense',
    'vecgrow',
    'realloc_x2_cold',
    'realloc_x2_warm',
    'realloc_x1p25',
    'large_handoff',
    'aligned_128',
    'aligned_64k',
    'small_handoff',
    'frag_mix',
    'exchange_fixed64_t2',
    'exchange_fixed64_t4',
    'exchange_fixed64_t8',
    'exchange_fixed64_t16',
    'exchange_mixed_t2',
    'exchange_mixed_t4',
    'exchange_mixed_t8',
    'exchange_mixed_t16',
  ]);
  for (const name of [...NEW_G1, ...NEW_EXCHANGE]) {
    assert.ok(allowed.includes(name), `${name} missing from ALLOWED_SCENARIOS`);
  }
});

test('the eight exchange cells map to their exact shape and thread count', () => {
  const cells = tupleStrings(tools, 'EXCHANGE_CELLS');
  assert.deepEqual(cells, [
    'exchange_fixed64_t2', 'fixed64', '2',
    'exchange_fixed64_t4', 'fixed64', '4',
    'exchange_fixed64_t8', 'fixed64', '8',
    'exchange_fixed64_t16', 'fixed64', '16',
    'exchange_mixed_t2', 'mixed', '2',
    'exchange_mixed_t4', 'mixed', '4',
    'exchange_mixed_t8', 'mixed', '8',
    'exchange_mixed_t16', 'mixed', '16',
  ]);
});

test('p321_mt_judge accepts 8 and 16 threads (and rejects others) via its exact gate', () => {
  assert.ok(
    mtJudge.includes('matches!(threads, 1 | 2 | 4 | 8 | 16)'),
    'thread gate must accept 1, 2, 4, 8 and 16',
  );
  assert.ok(mtJudge.includes('--threads must be 1|2|4|8|16'), 'refusal text');
  assert.ok(mtJudge.includes('--threads 1|2|4|8|16'), 'CLI doc line');
});

test('frag_mix is routed in the G1 judge', () => {
  assert.ok(judge.includes('mod frag_mix;'), 'module declared in enabled.rs');
  assert.ok(
    workloads.includes('"frag_mix" => frag_mix::frag_mix::<A>(run, &mut r, scale),'),
    'scenario routed in workloads.rs',
  );
});

test('the fragmentation report keeps end and peak resident memory for both allocators', () => {
  // The G1 judge record of EVERY arm (each arm is its own process) carries
  // both fields in this exact template (the template is a Rust string, so
  // the quotes are escaped in the source).
  assert.ok(recordTail.includes('\\"peak_rss\\":{},'), 'record peak_rss field');
  assert.ok(recordTail.includes('\\"end_rss\\":{},'), 'record end_rss field');
  // p651 keeps both fields from every G1 record and medians them per arm.
  const keep = tupleStrings(tools, 'KEEP');
  assert.ok(keep.includes('peak_rss'), 'KEEP peak_rss');
  assert.ok(keep.includes('end_rss'), 'KEEP end_rss');
  const medians = tupleStrings(tools, 'MEDIANS');
  assert.ok(medians.includes('peak_rss'), 'MEDIANS peak_rss');
  assert.ok(medians.includes('end_rss'), 'MEDIANS end_rss');
  // load_rows fail-closed bounds: peak_rss > 0 and end_rss > -1.
  assert.ok(tools.includes("('end_rss', -1)"), 'load_rows end_rss bound');
  assert.ok(tools.includes("(('ns_per_op', 0), ('peak_rss', 0), ('ops', 0))"), 'load_rows peak_rss bound');
  // The digest renders the paired per-arm peak median (head/base).
  assert.ok(tools.includes("peak['head'] / peak['base']"), 'paired peak median rendered');
  // The exchange path fail-closed-requires a peak sample too.
  assert.ok(tools.includes("raise Invalid('peak_rss"), 'exchange peak_rss requirement');
});
