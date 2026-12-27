import assert from 'node:assert/strict';
import { test } from 'node:test';
// Static P664 producer-contract check (task #664): reads the ACTUAL
// attachments and asserts the producer/judge contract of
// docs/perf/p664_prereg.md holds at the source level. No cargo, no run —
// text assertions only, matched against the real files, not speculation.
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const src = (p) => readFileSync(fileURLToPath(new URL(`../${p}`, import.meta.url)), 'utf8');
const churn = src('examples/p669_churn.rs');
const p664 = src('examples/p669_churn/p664.rs');
const adaptive = src('crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/adaptive.rs');
const counters = src('crates/core/sefer-alloc-core/src/alloc_core/alloc_core/counters.rs');
const cargo = src('Cargo.toml');

test('p664_measurement drops the global allocator via cfg_attr (System default applies)', () => {
  // Both allocator arms are removed under the measurement cfg; nothing may
  // install SeferAlloc/mimalloc unconditionally or for p664_measurement.
  assert.ok(churn.includes('#[cfg_attr(not(p664_measurement), global_allocator)]'));
  for (const bad of ['#[cfg_attr(p664_measurement, global_allocator)]', '#[global_allocator]']) {
    assert.ok(!churn.includes(bad), `found unconditional/misgated ${bad}`);
  }
  assert.ok(churn.includes('static GLOBAL: sefer_alloc::SeferAlloc'));
  assert.ok(churn.includes('static GLOBAL: mimalloc::MiMalloc'));
});

test('P664 measurement build runs the peak-retention-OFF policy singleton', () => {
  // Shared policy const: default Keep with peak-retention OFF.
  assert.ok(churn.includes('const P664_CONFIG: sefer_alloc::LargeCacheConfig'));
  assert.ok(churn.includes('.peak_retention_bytes(0)'));
  // The dedicated measurement build (production, no mimalloc) installs the
  // singleton; the ordinary arms keep the default constructor.
  const singleton = churn.includes(
    'static GLOBAL: sefer_alloc::SeferAlloc = sefer_alloc::SeferAlloc::with_config(P664_CONFIG);',
  );
  assert.ok(singleton, 'measurement GLOBAL must be the with_config singleton');
  assert.ok(churn.includes('sefer_alloc::SeferAlloc::new(sefer_alloc::CachedPayloadDecommit::Keep)'));
  // The ordinary SeferAlloc arm is absent from the mimalloc and measurement builds.
  assert.match(churn, /#\[cfg\(not\(any\(\s*rp2_mimalloc,\s*p693b_primordial_thp,\s*all\(p664_measurement, feature = "production"\)\s*\)\)\)\]/);
});

test('Cargo.toml check-cfg declares cfg(p664_measurement)', () => {
  assert.ok(cargo.includes("'cfg(p664_measurement)'"));
});

test('CLI dispatches the p664 cell into the measurement modules', () => {
  assert.ok(churn.includes('#[path = "p669_churn/p664.rs"]'));
  assert.ok(/mod p664;/.test(churn));
  assert.ok(/p664::run\(rep\);/.test(churn));
  assert.ok(/p664 requires --cfg p664_measurement/.test(churn));
  assert.ok(/assert!\(\(1\.\.=5\)\.contains\(&rep\)\)/.test(churn), 'rep must be 1..=5');
});

test('p664.rs brackets the claim with the exact drain counter and asserts both arms', () => {
  assert.ok(p664.includes('let before = super::GLOBAL.dbg_sidecar_ingress_stats().0;'));
  assert.ok(p664.includes('sefer_alloc::registry::HeapRegistry::dbg_claim_lease_with_config('));
  assert.ok(p664.includes('let hits = super::GLOBAL.dbg_sidecar_ingress_stats().0 - before;'));
  // Control arm: the FIRST claim must show zero drain passes (no re-claim trim).
  assert.ok(p664.includes('assert_eq!(hits, 0, "first claim of a fresh process must not re-claim")'));
  // Hit arm: a re-claim must show the trim's full drain at least once.
  assert.ok(p664.includes('assert!(hits >= 1, "re-claim must run trim_for_recycle once")'));
  // Emitted per prereg schema: hits is branch evidence (counter delta), ns <= window.
  assert.ok(p664.includes('assert!(ns <= window_ns'));
  assert.ok(/emit\("reuse_trim", rep, 1, 0,/.test(p664));
  assert.ok(/emit\("reuse_trim", rep, seq \+ 2, hits,/.test(p664));
});

test('p664.rs claims with the shared P664_CONFIG policy', () => {
  // A reused slot keeps the config planted at first materialisation; the
  // re-claim must request the identical policy const, not a bare choice.
  assert.ok(p664.includes('dbg_claim_lease_with_config('));
  assert.ok(p664.includes('super::P664_CONFIG'));
  assert.ok(!p664.includes('dbg_claim_lease(\n'));
});

test('p664.rs uses ONE reset adaptive window, reads all four observations, asserts both arms before the emits', () => {
  assert.equal(p664.split('dbg_p664_adaptive_scan_reset()').length - 1, 1, 'exactly one window');
  // All four counts/maxima are read from the single window.
  assert.ok(/let \(loop_hits, early_hits, max_loop, max_early\) = scan_observations\(\);/.test(p664));
  // Both arms are asserted BEFORE the two emits.
  const asserts = p664.indexOf('assert!(loop_hits > 0, "no adaptive table-loop entry observed")');
  const earlyAssert = p664.indexOf('assert!(early_hits > 0, "no adaptive early-return observed")');
  const firstEmit = p664.indexOf('emit(\n        "adaptive_scan"');
  assert.ok(asserts >= 0 && earlyAssert >= 0 && firstEmit > asserts && firstEmit > earlyAssert);
  // Hit line: loop count with the loop-branch max; control line: hits = 0
  // with the early-branch max.
  assert.ok(/emit\(\s*"adaptive_scan",\s*rep,\s*1,\s*loop_hits,/.test(p664));
  assert.ok(/emit\("adaptive_scan", rep, 2, 0, u128::from\(max_early\)/.test(p664));
});

test('adaptive.rs probes the actual entry / early-return / loop-completion branches', () => {
  // Entry: the timer starts at the top of update_adaptive_small_pool_target.
  const entry = 'let p664_start = crate::alloc_core::alloc_core::counters::p664_scan_start();';
  assert.ok(adaptive.includes(entry));
  // Early-return: each `return` before the table loop is observed.
  const earlyCount = adaptive.split('p664_scan_early(p664_start)').length - 1;
  assert.equal(earlyCount, 2, 'both early-return branches probed');
  assert.ok((adaptive.match(/p664_scan_early\(p664_start\);\n            return;/g) || []).length === 2);
  // Loop completion: observed right after the target update, after the loop.
  assert.ok(adaptive.includes('p664_scan_loop_done(p664_start);'));
  assert.ok(adaptive.indexOf('p664_scan_loop_done(p664_start);') >
    adaptive.indexOf('for index in 1..self.table.count()'));
});

test('counters.rs retains per-branch maxima via fetch_max and exposes a resettable read', () => {
  assert.ok(/LOOP_NS\.fetch_max\(ns\(s\), Ordering::Relaxed\)/.test(counters));
  assert.ok(/EARLY_NS\.fetch_max\(ns\(s\), Ordering::Relaxed\)/.test(counters));
  assert.ok(counters.includes('fn dbg_p664_adaptive_scan_reset()'));
  assert.ok(counters.includes('fn dbg_p664_adaptive_scan_observations() -> (u64, u64, u64, u64)'));
});
