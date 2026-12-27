// Task #668 regression test (cargo-free): pins the minimal untimed
// `leaf_promotions` diagnostic onto the G1 wild judge. Run with
// `node --test tests/g1_leaf_promotions_diag.test.mjs`; wired into the
// always-on docs-consistency job by its `*.test.mjs` glob (exactly once).
// Removing the judge change (leaf_promo_diag.rs, its wiring, or its docs)
// makes this test fail.
import { readFileSync, readdirSync } from 'node:fs';
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const read = (p) => readFileSync(join(root, p), 'utf8');

const CFG = 'all(feature = "internals", feature = "bench-internals")';

test('leaf_promo_diag module exists with the exact observation source and gates', () => {
  const src = read('examples/g1_wild_judge/leaf_promo_diag.rs');
  // Genuine source: the logical class-leaf promotion counter, index 3
  // (as observed by tests/leaf_pool_chunks.rs), not a constant.
  assert.match(src, /SmallSidecar::system_totals_for_test\(\)\.3/);
  const code = src
    .split('\n')
    .filter((line) => !line.trimStart().startsWith('//'))
    .join('\n');
  assert.ok(!/\b262144\b/.test(code), 'no exact production count may be assumed');
  // Built only under internals + bench-internals; portable (no platform API).
  assert.ok(src.includes(`#[cfg(${CFG})]`), 'gated on internals + bench-internals');
  assert.ok(!/cfg\(target_os|std::process|Command|libc|windows|nix/.test(src));
  // Baseline before the workload, delta read-back after; observation only.
  assert.match(src, /pub\(super\) fn begin\(/);
  assert.match(src, /pub\(super\) fn finish\(/);
  assert.match(src, /checked_sub/);
  // FINDING 1: the heap-sidecar allocation delta
  // (sidecar_backing_counts_for_test().2) must be snapshot at begin and
  // subtracted from the raw leaf delta with checked arithmetic — without
  // that subtraction the field over-counts by one alloc call per
  // heap-fallback sidecar.
  assert.match(
    src,
    /sidecar_backing_counts_for_test\(\)/,
    'heap-sidecar allocation counter must be read (FINDING 1)',
  );
  assert.match(src, /\.2,?/, 'heap registrations are index 2 of the 4-tuple');
  assert.match(src, /checked_sub\(heap_delta\)/, 'heap delta must be subtracted, checked');
  assert.match(src, /Option<\(usize, usize\)>/, 'baseline carries both counters');
  assert.match(src, /leaf_promotions\\?":\{delta\}/);
  // No exit-2 oracle: the diagnostic reports, it never fails the run.
  assert.ok(!/thp_die|exit\(2\)/.test(src));
});

test('judge wiring: baseline before the timed window, delta appended to the record', () => {
  const enabled = read('examples/g1_wild_judge/enabled.rs');
  assert.match(enabled, /mod leaf_promo_diag;/);
  const beginIdx = enabled.indexOf('leaf_promo_diag::begin(&a[1], arm)');
  assert.notEqual(beginIdx, -1, 'baseline must be taken');
  const timedIdx = enabled.indexOf('(entry.timed)(');
  assert.notEqual(timedIdx, -1);
  assert.ok(beginIdx < timedIdx, 'baseline must precede the timed workload');
  assert.match(enabled, /leaf_promo_diag::finish\(leaf_promo_pre\)/);
  // No extra work on clean builds: the call and append are cfg-gated, and
  // the suffix is pushed in place (no whole-buffer re-format).
  assert.match(
    enabled,
    /#\[cfg\(all\(feature = "internals", feature = "bench-internals"\)\)\]\s+let leaf_promo_pre = leaf_promo_diag::begin/,
  );
  assert.match(enabled, /os\.push_str\(&leaf_promo_json\)/);
  assert.ok(
    !enabled.includes('format!("{os}{leaf_promo_json}")'),
    'must not re-format the whole os buffer',
  );
});

test('diagnostic targets exactly grow64 on the sefer_default arm', () => {
  const src = read('examples/g1_wild_judge/leaf_promo_diag.rs');
  assert.match(src, /scenario == "grow64"/);
  assert.match(src, /Arm::SeferDefault/);
});

test('the field is documented in the judge docs and docs stay consistent', () => {
  const doc = read('examples/g1_wild_judge.rs');
  assert.ok(doc.includes('"leaf_promotions"'), 'field documented in the module docs');
  assert.ok(doc.includes('system_totals_for_test().3'), 'documented source matches code');
  assert.ok(
    doc.includes('sidecar_backing_counts_for_test().2'),
    'documented heap-sidecar subtraction matches code (FINDING 1)',
  );
  assert.ok(doc.includes('no exit-2 oracle'));
});

test('no shipping allocator or manifest change carries the diagnostic', () => {
  // The counter accessor already existed in the shipping tree (task #223);
  // this task must not add references to leaf_promotions outside the judge.
  const stack = ['src', 'benches', 'crates'];
  while (stack.length) {
    const dir = stack.pop();
    for (const name of readdirSync(join(root, dir), { withFileTypes: true })) {
      const rel = `${dir}/${name.name}`;
      if (name.isDirectory()) stack.push(rel);
      else if (name.name.endsWith('.rs') && read(rel).includes('leaf_promotions')) {
        assert.fail(`leaf_promotions leaked outside the judge: ${rel}`);
      }
    }
  }
  const manifest = read('Cargo.toml');
  assert.ok(!manifest.includes('leaf_promo'), 'Cargo.toml must stay untouched');
});
