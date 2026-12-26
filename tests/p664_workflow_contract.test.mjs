import assert from 'node:assert/strict';
import { test } from 'node:test';
// Static #664 workflow-contract check: reads the ACTUAL dispatch-only
// .github/workflows/p669_churn.yml and asserts the appended p664
// producer-to-judge smoke really executes the producer binary and the
// strict judge, without touching the existing p669 output. No cargo,
// no run — text assertions only, matched against the real file.
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const wf = readFileSync(
  fileURLToPath(new URL('../.github/workflows/p669_churn.yml', import.meta.url)),
  'utf8',
);

test('workflow stays dispatch-only (no new trigger, p669 jobs intact)', () => {
  assert.match(wf, /^on:\n  workflow_dispatch:\n/m, 'dispatch-only trigger');
  assert.ok(!/^\s*(push|pull_request|schedule|workflow_call):/m.test(wf), 'no extra triggers');
  // The existing p669 pipeline is untouched: original job names, contract
  // step and derive step all still present verbatim.
  assert.match(wf, /^  build:\n/m);
  assert.match(wf, /^  run:\n/m);
  assert.match(wf, /^  aggregate:\n/m);
  assert.ok(wf.includes('python tests/p669_churn_contract.py'));
  assert.ok(wf.includes('python docs/perf/p669_churn/derive.py'));
  assert.ok(wf.includes("name: 'p669-bin-${{ matrix.os }}'"));
});

test('p664-smoke builds the dedicated example in the measurement configuration', () => {
  assert.match(wf, /^  p664-smoke:\n/m);
  assert.match(wf, /matrix:\n\s+os: \[ubuntu-latest, windows-latest\]/);
  assert.ok(wf.includes('RUSTFLAGS="--cfg p664_measurement"'), 'measurement cfg RUSTFLAGS');
  assert.ok(
    wf.includes('--features "production-fast internals bench-internals"'),
    'production-fast internals bench-internals features',
  );
  assert.ok(wf.includes('--example p669_churn'), 'dedicated p669_churn example');
});

test('p664-smoke REALLY executes the producer: fresh process per rep 1..5', () => {
  assert.match(wf, /for rep in 1 2 3 4 5; do/);
  assert.match(wf, /"\$BIN" p664 "\$rep" >> "\$OUT"/, 'runs the built producer binary');
  assert.match(wf, /OUT="p664-\$RUNNER_OS\.jsonl"/, 'one JSONL per OS');
  assert.ok(
    !/target-p664\/release\/examples\/p669_churn( \.exe)? p664/.test(wf),
    'no direct cargo target invocation; only the copied binary runs',
  );
  assert.match(wf, /name: 'p664-raw-\$\{\{ matrix\.os \}\}'/, 'JSONL artifact uploaded');
  assert.match(wf, /if-no-files-found: error/);
});

test('p664-aggregate judges BOTH OS feeds with the strict fails-closed judge', () => {
  assert.match(wf, /^  p664-aggregate:\n/m);
  assert.match(wf, /needs: p664-smoke/);
  assert.match(
    wf,
    /node scripts\/p664_report\.mjs raw\/p664-Windows\.jsonl raw\/p664-Linux\.jsonl > p664-summary\.csv/,
    'both OS JSONLs through scripts/p664_report.mjs',
  );
  assert.match(wf, /pattern: 'p664-raw-\*'/, 'merges both OS raw feeds');
  assert.match(wf, /name: p664-summary/, 'summary artifact uploaded');
});

test('p664-smoke runs the Linux-only sidecar geometry regression', () => {
  assert.ok(wf.includes("if: runner.os == 'Linux'"), 'Linux-only gate');
  assert.match(
    wf,
    /cargo test --locked --test p664_sidecar_geometry \\\n\s+--features 'production-fast internals bench-internals'/,
    'exact locked regression command with the producer feature set',
  );
  // The step sits inside p664-smoke (between its run step and the upload).
  const smoke = wf.slice(wf.indexOf('  p664-smoke:'), wf.indexOf('  p664-aggregate:'));
  assert.ok(smoke.includes("--test p664_sidecar_geometry"), 'step is inside p664-smoke');
});

test('the p664 node contract tests run once, in the always-on docs job', () => {
  // verify-ci-node-tests.mjs: each node test file is selected by exactly one command.
  const docs = readFileSync(
    new URL('../.github/actions/ci-docs-consistency/action.yml', import.meta.url),
    'utf8',
  );
  assert.match(docs, /ls -1 \*\.test\.mjs/);
  assert.doesNotMatch(wf, /node --test tests\/p664_/);
});
