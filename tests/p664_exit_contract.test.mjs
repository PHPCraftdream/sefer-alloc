// P664 `exit_trim` producer contract selftest (task #664). Source-level:
// reads examples/p669_churn/exit.rs and the two perf docs, asserts the
// counter boundary, the shared Instant boundaries, the OS coverage split
// and the fresh-process-per-rep producer contract. No runs.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const exitSrc = readFileSync(
  fileURLToPath(new URL('../examples/p669_churn/exit.rs', import.meta.url)),
  'utf8',
);
const prereg = readFileSync(
  fileURLToPath(new URL('../docs/perf/p664_prereg.md', import.meta.url)),
  'utf8',
);
const reportMd = readFileSync(
  fileURLToPath(new URL('../docs/perf/P664_ACTIVATION_LATENCY.md', import.meta.url)),
  'utf8',
);

const closureSnap = (doc) => /closure\s+returns|returned inside the worker\s+closure/.test(doc);

test('exit.rs: hits = post-join counter minus closure-returned snapshot', () => {
  // Independent snapshot AFTER join, not a pre-spawn baseline.
  assert.match(
    exitSrc,
    /\.join\(\)[^;]*;[\s\S]*?let hits = super::GLOBAL\.dbg_sidecar_ingress_stats\(\)\.0 - in_counter;/,
    'hits must be a post-join read minus the closure snapshot',
  );
  assert.ok(!/let before/.test(exitSrc), 'no pre-spawn baseline snapshot');
});

test('exit.rs: loaded arm binds warm block before worker, gives before snapshot', () => {
  const loaded = exitSrc.indexOf('if loaded {');
  const warm = exitSrc.indexOf('let warm = super::take(super::size(0, 0));', loaded);
  const worker = exitSrc.indexOf('super::worker("short", 0)', loaded);
  const give = exitSrc.indexOf('super::give(warm);', loaded);
  const snap = exitSrc.indexOf('dbg_sidecar_ingress_stats().0,', loaded);
  assert.ok(warm > -1, 'loaded arm must bind an explicit SeferAlloc warm block');
  assert.ok(worker > warm, 'warm bind must precede the loaded worker call');
  assert.ok(give > worker, 'warm block must be released after the worker');
  assert.ok(snap > give, 'counter snapshot must follow give(warm)');
});

test('exit.rs: both arms in one loop, assert before emit', () => {
  assert.ok(/\[\(rep \* 2, false\), \(rep \* 2 \+ 1, true\)\]/.test(exitSrc), 'loop arms');
  assert.ok(
    exitSrc.indexOf('assert_eq!(hits') < exitSrc.indexOf('super::p664::emit('),
    'assert_eq! must precede emit',
  );
  assert.ok(/assert_eq!\(hits, u64::from\(loaded\)/.test(exitSrc), 'hits assert');
  assert.ok(/super::worker\("short", 0\)/.test(exitSrc), 'loaded workload');
});

test('exit.rs: shared Instant boundary, ns closure-end through join', () => {
  assert.ok(
    /\(\s*super::GLOBAL\.dbg_sidecar_ingress_stats\(\)\.0,\s*std::time::Instant::now\(\),?\s*\)/.test(exitSrc),
    'closure returns (counter, Instant::now()) last',
  );
  assert.ok(/let ns = tail\.elapsed\(\)\.as_nanos\(\);/.test(exitSrc), 'ns closure-end to post-join');
  assert.ok(/let window_ns = spawn\.elapsed\(\)\.as_nanos\(\);/.test(exitSrc), 'window spawn to post-join');
});

test('docs: Windows-only exit, Linux-only pools, shared pair', () => {
  // prereg and report phrase coverage differently; accept either wording.
  const winOnly = (d) => d.includes('Windows-only exit') || /`exit_trim`\s+is\s+Windows-only/.test(d);
  for (const doc of [prereg, reportMd]) {
    assert.ok(winOnly(doc), `${doc} lacks Windows-only exit`);
    assert.ok(doc.includes('Linux-only pool'), `${doc} lacks Linux-only pools`);
    assert.ok(doc.includes('exit_trim') && doc.includes('leaf_reserve') &&
      doc.includes('sidecar_reserve') && doc.includes('reuse_trim') &&
      doc.includes('adaptive_scan'), `${doc} lacks the five cases`);
  }
  assert.ok(closureSnap(prereg) && closureSnap(reportMd), 'docs lack the counter boundary');
});

test('docs: fresh process per rep, closure-snapshot boundary', () => {
  for (const doc of [prereg, reportMd]) {
    assert.ok(/fresh process( PER rep| per rep)/.test(doc), `${doc} lacks fresh-per-rep`);
    assert.ok(doc.includes('production internals bench-internals'), `${doc} lacks the build`);
    assert.ok(closureSnap(doc), `${doc} lacks the counter boundary`);
    assert.ok(doc.includes('p664_report.mjs'), `${doc} lacks the judge name`);
  }
});
