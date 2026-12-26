import assert from 'node:assert/strict';
import { test } from 'node:test';
// Task #664: source-contract test for Linux slab-pool bench hooks and the
// p669 sibling probe. Static reads only; execution does not build or run cargo.
// Red counterfactuals are explicit: raw-pointer API, missing Linux cfg, unsafe
// guard recycle, non-reserve counter bumps, unknown emitted cases, or emission
// before all guards are dropped must fail these assertions.
import { readFileSync } from 'node:fs';

const read = (p) => readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');
const hooks = read('crates/core/sefer-segment/src/support/facade/pool_hooks.rs');
const supportMod = read('crates/core/sefer-segment/src/support/mod.rs');
const coreMod = read('crates/core/sefer-alloc-core/src/alloc_core/mod.rs');
const rootMod = read('src/alloc_core/mod.rs');
const routeMod = read('crates/core/sefer-segment/src/segment/segment_route/mod.rs');
const backing = read(
  'crates/core/sefer-segment/src/segment/segment_route/route_state/small_sidecar_backing.rs',
);
const pools = read('examples/p669_churn/pools.rs');
const leafClasses = read(
  'crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap/leaf_classes.rs',
);
const remoteBitmapMod = read('crates/core/sefer-segment/src/segment/remote_bitmap/mod.rs');
const sidecarBitmap = read('crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap.rs');
const geometryTest = read('tests/p664_sidecar_geometry.rs');

// The full `pool_hooks` gate: every hook declaration/reexport must carry it.
// Order-insensitive: real gates order `alloc-global/internals/bench-internals`
// inconsistently across modules (e.g. leaf_classes vs. pool_hooks); the
// contract is the SET of features plus the linux target, not their order.
const HOOK_GATE = /^(?=[\s\S]*feature = "alloc-global")(?=[\s\S]*feature = "bench-internals")(?=[\s\S]*feature = "internals")(?=[\s\S]*target_os = "linux")/;
// The small_sidecar_backing pool already sits inside the alloc-global-gated
// backing type; its own hook counter gate carries only internals +
// bench-internals + linux, so check those separately.
const SEG_HOOK_GATE = /^(?=[\s\S]*feature = "internals")(?=[\s\S]*feature = "bench-internals")(?=[\s\S]*target_os = "linux")/;

test('hooks: no raw-pointer parameters or memory exposure in public API', () => {
  for (const line of hooks.split('\n')) {
    if (/^\s*(pub\s+)?(unsafe\s+)?fn\s+/.test(line)) {
      assert.ok(!/\*\s*(mut|const)\s+u8/.test(line),
        `raw pointer in public signature: ${line.trim()}`);
    }
  }
  assert.doesNotMatch(hooks, /pub fn as_bytes/, 'guards expose no pool memory');
});

test('hooks: private RAII guards give on Drop with local unsafe allowance', () => {
  assert.match(hooks, /pub struct LeafPoolGuard \{/);
  assert.match(hooks, /pub struct SidecarPoolGuard \{/);
  for (const name of ['LeafPoolGuard', 'SidecarPoolGuard']) {
    const body = hooks.split(`struct ${name} {`)[1].split('}')[0];
    assert.doesNotMatch(body, /pub\s+\w+:/, `${name} field is public`);
    assert.match(hooks, new RegExp(`impl Drop for ${name} \\{\\s*#\\[allow\\(unsafe_code\\)\\]`),
      `${name} Drop lacks local unsafe allowance`);
  }
  assert.doesNotMatch(hooks, /unsafe impl Send for (Leaf|Sidecar)PoolGuard/);
});

test('hooks: no-argument fixed-geometry takes', () => {
  assert.match(hooks, /pub fn leaf_pool_take\(\) -> Option<LeafPoolGuard/);
  assert.match(hooks, /pub fn sidecar_pool_take\(\) -> Option<SidecarPoolGuard>/);
});

test('hooks: null chunk never eagerly constructs a guard (lazy then)', () => {
  // RED counterfactual: `then_some(LeafPoolGuard { chunk, .. })` eagerly
  // builds a guard holding the null chunk; the temporary is immediately
  // dropped and its Drop would `give` a null pointer back to the pool.
  assert.match(hooks,
    /\(!chunk\.is_null\(\)\)\.then\(\|\| LeafPoolGuard \{/,
    'leaf take must construct the guard lazily inside then(|| ..)');
  assert.doesNotMatch(hooks, /then_some\(\s*LeafPoolGuard/,
    'eager then_some would drop a guard wrapping a null chunk');
});

test('hooks and both re-exports are Linux-only, not Android', () => {
  const linux = /target_os = "linux"/;
  const android = /target_os = "android"/;
  const segAt = supportMod.indexOf('pub mod pool_hooks;');
  const segCfg = supportMod.lastIndexOf('#[cfg(', segAt);
  const segDecl = supportMod.slice(segCfg, supportMod.indexOf('pub mod pool_hooks;', segAt) + 'pub mod pool_hooks;'.length);
  const coreAt = coreMod.indexOf('pub use sefer_segment::support::pool_hooks;');
  const coreCfg = coreMod.lastIndexOf('#[cfg(', coreAt);
  const coreDecl = coreMod.slice(coreCfg, coreMod.indexOf('pub use sefer_segment::support::pool_hooks;', coreAt) + 'pub use sefer_segment::support::pool_hooks;'.length);
  assert.match(segDecl, linux);
  assert.match(coreDecl, linux);
  assert.doesNotMatch(segDecl, android);
  assert.doesNotMatch(coreDecl, android);
  assert.match(coreDecl, /feature = "bench-internals"/);
  assert.match(coreDecl, /feature = "internals"/);
  for (const [name, decl] of [
    ['segment support module', segDecl],
    ['alloc-core reexport', coreDecl],
  ]) {
    assert.match(decl, /feature = "alloc-global"/,
      `${name} pool_hooks gate lacks alloc-global`);
  }
  // The root re-export routes the hook through the root conduit; its cfg
  // immediately preceding the declaration must carry the full gate.
  const rootAt = rootMod.indexOf('pool_hooks');
  const rootCfg = rootMod.lastIndexOf('#[cfg(', rootAt);
  const rootDecl = rootMod.slice(rootCfg, rootMod.indexOf('pool_hooks;', rootAt) + 'pool_hooks;'.length);
  assert.match(rootDecl, linux, 'root pool_hooks path lacks Linux gate');
  assert.doesNotMatch(rootDecl, android, 'root pool_hooks path must not enable Android');
  assert.match(rootDecl, /feature = "alloc-global"/,
    'root pool_hooks gate lacks alloc-global');
  assert.match(rootDecl, /pub use sefer_alloc_core::alloc_core::pool_hooks;/);
});

test('root restricted surface: pub(crate) fatal reexport restored', () => {
  // Original gating restored: alloc-core + alloc-global, pub(crate), no
  // #[doc(hidden)] widening.
  assert.match(rootMod,
    /#\[cfg\(feature = "alloc-core"\)\]\s*#\[cfg\(feature = "alloc-global"\)\]\s*pub\(crate\) use sefer_alloc_core::alloc_core::fatal;/,
    'the original pub(crate) fatal reexport must stay with its cfg gates');
});

test('hook geometry: real owning-module sizes, no fixed spans', () => {
  // Sidecar geometry: the hook must request the OWNING type's actual size,
  // never a hard-coded span byte count.
  assert.match(hooks, /use crate::segment::segment_route::SmallSidecar;/);
  assert.match(hooks,
    /const SIDECAR_SPAN_BYTES: usize = core::mem::size_of::<SmallSidecar>\(\);/,
    'sidecar span size must be core::mem::size_of::<SmallSidecar>()');
  assert.doesNotMatch(hooks, /32 \* 1024/,
    'the historical fixed 32 KiB span constant must be gone');
  // Leaf geometry: the hook must derive its chunk stride from the owning
  // module's real CHUNK_BYTES (bench-gated hook input).
  assert.match(hooks, /const LEAF_CHUNK_BYTES: usize = CHUNK_BYTES_FOR_POOL_HOOK;/);
  const leafCfgAt = leafClasses.indexOf('CHUNK_BYTES_FOR_POOL_HOOK: usize');
  const leafCfg = leafClasses.lastIndexOf('#[cfg(all(', leafCfgAt);
  // Search from leafCfg, not leafCfgAt: leafCfgAt lands mid-declaration, so
  // searching the full decl text from there misses it and yields an empty slice.
  const leafDecl = leafClasses.slice(
    leafCfg,
    leafClasses.indexOf('CHUNK_BYTES_FOR_POOL_HOOK: usize = CHUNK_BYTES;', leafCfg)
      + 'CHUNK_BYTES_FOR_POOL_HOOK: usize = CHUNK_BYTES;'.length,
  );
  assert.match(leafDecl, HOOK_GATE,
    'leaf hook-input const must carry the full pool_hooks gate');
  // Real geometry pinned: CHUNK_BYTES = 16 chunk leaves x 256 granules = 4096.
  assert.match(leafClasses, /const CHUNK_LEAVES: usize = 16;/);
  assert.match(leafClasses, /const LEAF_GRANULES: usize = 256;/);
  assert.match(leafClasses, /const CHUNK_BYTES: usize = CHUNK_LEAVES \* LEAF_GRANULES;/);
  assert.equal(16 * 256, 4096, 'real leaf chunk geometry must stay 4 KiB');
  // The reexport chain stays narrow and consistently gated.
  for (const src of [sidecarBitmap, remoteBitmapMod]) {
    const at = src.indexOf('pub(crate) use sidecar_bitmap::CHUNK_BYTES_FOR_POOL_HOOK;') !== -1
      ? src.indexOf('pub(crate) use sidecar_bitmap::CHUNK_BYTES_FOR_POOL_HOOK;')
      : src.indexOf('pub(crate) use leaf_classes::CHUNK_BYTES_FOR_POOL_HOOK;');
    const cfg = src.lastIndexOf('#[cfg(all(', at);
    const decl = src.slice(cfg, src.indexOf('CHUNK_BYTES_FOR_POOL_HOOK;', cfg) + 'CHUNK_BYTES_FOR_POOL_HOOK;'.length);
    assert.match(decl, HOOK_GATE, 'reexport of the leaf hook input must carry the full gate');
  }
});

test('hook reserve counter is Linux-only instrumentation', () => {
  for (const snippet of [
    'pub(crate) fn slab_pool_reserve_counts_for_test()',
  ]) {
    const at = backing.indexOf(snippet);
    const cfg = backing.lastIndexOf('#[cfg(all(', at);
    const decl = backing.slice(cfg, backing.indexOf(snippet, at) + snippet.length);
    assert.match(decl, SEG_HOOK_GATE,
      'reserve counter reader must be gated like the hook (Windows builds no dead code)');
  }
  const bumpAt = backing.indexOf('pool.reserves += 1;');
  const bumpCfg = backing.lastIndexOf('#[cfg(all(', bumpAt);
  assert.match(backing.slice(bumpCfg, bumpAt), /target_os = "linux"/,
    'reserve bump must be Linux-gated with the field');
});

test('backing counter increments only on successful fresh reserve path', () => {
  assert.match(backing, /reserves: usize/);
  const freshPath = backing.slice(
    backing.indexOf('pool.left = SLAB_BYTES'), backing.indexOf('let raw = pool.cur'),
  );
  assert.match(freshPath, /pool\.reserves \+= 1;/);
  const freeListTake = backing.slice(
    backing.indexOf('if !pool.free.is_null()'), backing.indexOf('if pool.left < span'),
  );
  assert.doesNotMatch(freeListTake, /reserves \+= 1/);
});

test('backing visibility: small_sidecar_backing is pub(crate)', () => {
  assert.match(routeMod, /pub\(crate\) mod small_sidecar_backing;/);
});

test('pools probe: per-take observations, known cases, emitted after drops', () => {
  assert.match(pools, /let ns = take_start\.elapsed\(\)\.as_nanos\(\)\.max\(1\)/,
    'take timer must exclude vec growth and floor to 1');
  assert.match(pools, /samples\.push\(\(ns, hits\)\)/);
  assert.match(pools, /guards\.push\(guard\)/);
  assert.match(pools, /drop\(guards\)[\s\S]*for \(i, \(ns, hits\)\) in samples\.into_iter\(\)\.enumerate\(\)/,
    'all guards must drop before both arm emission loops');
  assert.match(pools, /super::p664::emit\(case, rep, i \+ 1, hits, ns, window_ns\)/,
    'sequence is i+1 and each observation emits its own hits');
  assert.match(pools, /hits <= 1/);
  assert.match(pools, /filter\(\|\(_, hits\)\| \*hits == 1\)\.count\(\),\s*1/);
  assert.match(pools, /filter\(\|\(_, hits\)\| \*hits == 0\)\.count\(\)/);
  assert.match(pools, /samples\.iter\(\)\.filter\(\|\(_, h\)\| \*h == 0\)\.count\(\) >= ZERO_SAMPLES_AFTER_HIT/,
    'probe must require at least four zero-delta control observations');
  // Tuple adapter: the leaf counter closure takes only the fresh-reserve
  // field; the sidecar counter is already a usize fn.
  assert.match(pools, /\|\| leaf_pool_counts\(\)\.0,/,
    'leaf arm must pass || leaf_pool_counts().0, not the tuple fn');
  assert.match(pools, /probe\(\s*sidecar_pool_reserve_counts,/);
  assert.match(pools, /\.expect\("leaf slab pool take"\)/);
  assert.match(pools, /\.expect\("sidecar slab pool take"\)/);
  const emittedCases = [...pools.matchAll(/probe\([\s\S]*?"(leaf_reserve|sidecar_reserve)"/g)]
    .map((m) => m[1]);
  assert.deepEqual(emittedCases, ['leaf_reserve', 'sidecar_reserve']);
});

test('behavioral geometry regression test exists (real prepopulation, no mocks)', () => {
  // Real registration path (the p223 pattern), Linux-only, no mock pools.
  assert.match(geometryTest, /directory\.register\(root, SEGMENT, root, 9, RouteKind::Small\)/,
    'prepopulation must go through the real registration path');
  assert.match(geometryTest, /slab_backed_sidecars_for_test\(\)/,
    'real slab backing must be asserted before the hook take');
  assert.match(geometryTest, /sidecar_pool_take\(\)/);
  assert.match(geometryTest, /sidecar_pool_reserve_counts\(\)/);
  assert.match(geometryTest, /target_os = "linux"/);
  assert.match(geometryTest, /feature = "production"/,
    'gated on production (which implies alloc-global + alloc-xthread)');
});
