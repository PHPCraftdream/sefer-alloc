// Task #196B: coverage proof for the multi-arch matrix job. Strict bounded text
// extraction of the exact observed ci.yml layout via an anchored global block
// regex; every non-comment line between the exact header and the exact steps
// prefix must be a flat include row, and steps must be exact fixed shapes.
// Anything else fails closed with a named diagnostic. Zero external deps.
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { test } from 'node:test';
import { effectiveWorkflow } from '../scripts/ci/effective-workflow.mjs';

const ROOT = fileURLToPath(new URL('..', import.meta.url));
const JOB_RE = /^  multi-arch:\n([\s\S]*?)(?=^  [\w-]+:|(?![\s\S]))/gm;
const PREFIX = 'aarch64-unknown-linux-gnu';
const CROSS_RUN = 'cross test --target ${{ matrix.target }} --features "${{ matrix.features }}"';
const LABEL_FOR = { experimental: '(experimental)', 'alloc-global alloc-xthread internals': '(cross-thread)',
  'alloc-global alloc-xthread alloc-decommit internals': '(cross-thread-decommit)', 'production internals': '(production)' };
const CROSS_FEATURES = Object.keys(LABEL_FOR);

const HEADER = [
  '  multi-arch:',
  "    needs: changes",
  "    if: needs.changes.outputs.os == 'true'",
  '    name: test (${{ matrix.label }})',
  '    runs-on: ubuntu-latest',
  '    strategy:',
  '      fail-fast: false',
  '      matrix:',
  '        include:',
];
const STEPS_PREFIX = [
  '    steps:',
  '      - uses: actions/checkout@fbc6f3992d24b796d5a048ff273f7fcc4a7b6c09 # v5',
  '      - uses: dtolnay/rust-toolchain@e3de266d830a87de7ef0d2a8fd0427848d6e58f1 # stable',
  '        with:',
  '          targets: ${{ matrix.target }}',
  '      - name: Install cross',
  '        uses: taiki-e/install-action@4fead11d320dd82fe0017341561c0da863a5896b # v2',
  '        with:',
  '          tool: cross',
];
const EXPECTED = CROSS_FEATURES.map((f) => `${PREFIX} / ${f}`);
const fail = (msg) => { throw new Error(msg); };
const atLine = (ls, l) => { const at = ls.findLastIndex((x) => x === l); assert.ok(at !== -1, 'mutant line exists: ' + l); return at; };

/** Extract the exact header and steps prefixes; strict-parse the include rows. */
function parseBlock(block) {
  const ls = block.split('\n').filter((l) => l.trim() !== '' && !l.trimStart().startsWith('#'));
  if (ls.length < HEADER.length + STEPS_PREFIX.length) fail('multi-arch block is shorter than the fixed shape');
  for (let i = 0; i < HEADER.length; i++) if (ls[i] !== HEADER[i]) fail(`header line ${i} must be ${JSON.stringify(HEADER[i])}, got ${JSON.stringify(ls[i])}`);
  const stepsAt = ls.indexOf(STEPS_PREFIX[0]);
  if (stepsAt === -1 || stepsAt + STEPS_PREFIX.length > ls.length) fail('exact steps: block header not found');
  for (let j = 0; j < STEPS_PREFIX.length; j++) if (ls[stepsAt + j] !== STEPS_PREFIX[j]) fail(`steps prefix line ${j} must be ${JSON.stringify(STEPS_PREFIX[j])}, got ${JSON.stringify(ls[stepsAt + j])}`);
  const rows = [];
  for (const l of ls.slice(HEADER.length, stepsAt)) {
    let m = l.match(/^          - target: ([\w-]+)$/);
    if (m) { rows.push({ target: m[1] }); continue; }
    m = l.match(/^            ([\w-]+): (.+)$/);
    if (!m) fail(`include lines must be "10sp - target: V" or 12sp key: value, got ${JSON.stringify(l)}`);
    if (!['label', 'features', 'target'].includes(m[1])) fail(`unknown include key: ${m[1]}`);
    const row = rows.at(-1);
    if (!row) fail('continuation before any include row');
    if (Object.hasOwn(row, m[1])) fail(`duplicate include key: ${m[1]}`);
    row[m[1]] = m[2];
  }
  const steps = [];
  for (let i = stepsAt + STEPS_PREFIX.length; i < ls.length; i += 2) {
    const pair = ls.slice(i, i + 2);
    if (pair.length !== 2) fail('each remaining test step must be exactly 2 lines');
    const name = pair[0].match(/^      - name: (.+)$/), run = pair[1].match(/^        run: (.+)$/);
    if (!name || !run) fail(`step must be (- name, run), got ${JSON.stringify(pair)}`);
    steps.push({ name: name[1], run: run[1] });
  }
  return { rows, steps };
}

function validate(t) {
  const { rows, steps } = parseBlock(jobBlock(t ?? text()));
  const seen = new Map();
  for (const r of rows) {
    const keys = Object.keys(r).sort().join(',');
    if (keys !== 'features,label,target') fail(`include row keys must be exactly [features,label,target] for ${r.label ?? r.target}, got [${keys}]`);
    if (r.target !== PREFIX) fail(`cross target must be ${PREFIX}`);
    const tuple = `${r.target} / ${r.features}`;
    seen.set(tuple, (seen.get(tuple) ?? 0) + 1);
  }
  if (steps.length !== 1) fail(`exactly 1 cross step, got ${steps.length}`);
  if (steps[0].run !== CROSS_RUN) fail(`cross step run must be exactly ${CROSS_RUN}`);
  const problems = [];
  for (const t of EXPECTED) {
    if (!seen.has(t)) problems.push(`missing feature tuple: ${t}`);
    else if (seen.get(t) > 1) problems.push(`duplicate feature tuple: ${t}`);
    seen.delete(t);
  }
  for (const t of seen.keys()) problems.push(`unexpected feature tuple: ${t}`);
  if (problems.length) fail(problems.join('; '));
  const labels = rows.map((r) => r.label);
  if (new Set(labels).size !== labels.length) fail('duplicate aarch64 job labels');
  for (const r of rows) if (r.label !== `${PREFIX} ${LABEL_FOR[r.features]}`) fail(`label\u2194features mapping mismatch for features ${JSON.stringify(r.features)}: ${JSON.stringify(r.label)}`);
}
// Validate a full workflow text; returns the captured block (header kept).
function jobBlock(text) {
  const m = [...text.matchAll(JOB_RE)];
  if (m.length !== 1) fail(`exactly one multi-arch block expected, found ${m.length}`);
  return m[0][0];
}

const text = () => effectiveWorkflow(ROOT).text.replace(/\r\n/g, '\n');
const mutant = (edit) => { const ls = text().split('\n'); edit(ls); return ls.join('\n'); };
const labelLine = (s) => `            label: aarch64-unknown-linux-gnu ${s}`;
const rowStart = (ls, s) => atLine(ls, labelLine(s)) - 1;

test('real CI workflow multi-arch matrix has exactly the expected aarch64 rows', () => { validate(); });

// Table-driven RED counterfactuals: each mutates the REAL workflow text and
// must be rejected with its named diagnostic.
const tup = (f) => `${PREFIX} / ${f}`;
const MUTANTS = [
  ['dropped include row', (ls) => ls.splice(rowStart(ls, '(production)'), 3), new RegExp(`missing feature tuple: ${tup('production internals')}`)],
  ['duplicated suite', (ls) => { const at = rowStart(ls, '(experimental)'); ls.splice(at + 3, 0, ...ls.slice(at, at + 3)); }, new RegExp(`duplicate feature tuple: ${tup('experimental')}`)],
  ['changed cross command', (ls) => { const at = atLine(ls, '        run: ' + CROSS_RUN); ls[at] += ' --lib'; }, /cross step run must be exactly/],
  ['dropped cross step', (ls) => ls.splice(atLine(ls, '        run: ' + CROSS_RUN) - 1, 2), /exactly 1 cross step/],
  ['removed aarch64 label', (ls) => ls.splice(atLine(ls, labelLine('(experimental)')), 1), /include row keys must be exactly/],
  ['duplicated aarch64 label', (ls) => { ls[atLine(ls, labelLine('(cross-thread-decommit)'))] = labelLine('(cross-thread)'); }, /duplicate aarch64 job labels/],
  ['malformed include nesting', (ls) => { const at = atLine(ls, '          - target: aarch64-unknown-linux-gnu'); ls[at] = '         ' + ls[at]; }, /include lines must be/],
  ['duplicate include key', (ls) => ls.splice(atLine(ls, '            features: experimental'), 0, '            features: experimental'), /duplicate include key: features/],
  ['unknown include key', (ls) => ls.splice(atLine(ls, labelLine('(production)')) + 1, 0, '            extra: true'), /unknown include key: extra/],
  ['repeated matrix block', (ls) => { const at = atLine(ls, HEADER[6]); ls[at] = HEADER[7]; ls.splice(at + 1, 0, HEADER[8]); }, /header line 6 must be/],
];
for (const [name, edit, re] of MUTANTS) {
  test(`RED counterfactual (${name}) is rejected with its named diagnostic`, () => {
    assert.throws(() => validate(mutant(edit)), (e) => e instanceof Error && re.test(e.message), name);
  });
}
