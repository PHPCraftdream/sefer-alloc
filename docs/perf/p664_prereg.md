# P664 prereg — task #664, measurement only, thresholds BEFORE any run.

Five cases, one instrumented branch each. `hits` counts entries into the
ACTUAL branch (branch evidence, never timing); `hits = 0` lines are the
paired control at the same site. Latency is separate from activation.

| case | probe site | control |
|---|---|---|
| `exit_trim` | `lease.core().trim_for_recycle()`, `src/global/tls_heap.rs:297` (Windows only) | thread that never allocated |
| `leaf_reserve` | slab OS reserve, `crates/core/sefer-segment/src/support/facade/leaf_slab.rs:97-100` (under pool lock) | pool-hit path |
| `sidecar_reserve` | sidecar slab-span OS reserve, `crates/core/sefer-segment/src/segment/segment_route/route_state/small_sidecar_backing.rs:255` (under pool lock) | pool-hit path |
| `reuse_trim` | re-claim `trim_for_recycle()`, `crates/core/sefer-registry/src/registry/heap_registry/claim.rs:480` | first-claim branch |
| `adaptive_scan` | table loop, `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/adaptive.rs:25-40` | early-return path |

Thresholds: `SLOW` iff `median(hit max ns) > 5 × median(control max ns)`
over the 5 reps of a cell; otherwise `OK`. `peak` and `window` are reported,
never gated. Fail closed: any coverage/dedup/schema error aborts with no CSV.

Schema (JSONL, exact fields): `{"v":1,"os":"Windows|Linux","case":<five>,
"rep":1..5,"seq":N,"hits":N,"ns":N,"window_ns":N}` — safe positive integers,
`hits >= 0`, `seq` unique per `(os, case, rep, arm)` where arm is
`hits > 0` (hit) vs `hits = 0` (control); every rep needs BOTH arms; Windows
carries `exit_trim` plus the shared pair, Linux the two Linux-only pool
reserves plus the same shared pair — `reuse_trim` / `adaptive_scan` run on
BOTH operating systems (Linux-only pools, Windows-only exit).

## Policy

The producer runs on a dedicated policy singleton: under
`cfg(all(p664_measurement, feature = "production", not(rp2_mimalloc)))` the
example's `GLOBAL` is `SeferAlloc::with_config(P664_CONFIG)` with
`P664_CONFIG = LargeCacheConfig::new(CachedPayloadDecommit::Keep)
.peak_retention_bytes(0)`; the ordinary #669 arms keep the default
constructor. Every claim goes through
`HeapRegistry::dbg_claim_lease_with_config(super::P664_CONFIG)` — a reused
slot keeps the config planted at its first materialisation, so the re-claim
must request the identical policy. Peak-retention OFF resolves to zero
steps, so `peak_retention_on()` is false, `adaptive_pool_limit` is the bare
base ceiling, and the peak-retention early guard in
`update_adaptive_small_pool_target` is dead — the `adaptive_scan` contract
below holds in `production-fast` too.

Per-case measurement contract:

- `exit_trim` (Windows): `ns` is closure-end through post-join on BOTH
  arms; `window_ns` is spawn through join. `hits` is the post-join
  `dbg_sidecar_ingress_stats().0` delta MINUS the counter snapshot the
  worker closure returns — never a pre-spawn baseline (the loaded claim
  itself trim-drains before the exit site) — asserted `0`/`1` per arm
  before emit.
- `leaf_reserve` / `sidecar_reserve` (Linux-only pools): measured per
  take, with the counter snapshotted before the take and the scope held
  through the drops; record the actual under-lock reserve count and its
  max, plus the control sibling on the pool-hit path.
- `reuse_trim`: measured per claim, over the enclosing claim/drop
  window; hit arm vs first-claim control. Claims use
  `dbg_claim_lease_with_config(P664_CONFIG)` — the shared policy const of
  the GLOBAL singleton — so a recycled slot's planted config matches.
- `adaptive_scan`: ONE free window, reset once; all four probe
  observations (`loop_hits`, `early_hits`, max-loop ns, max-early ns) are
  read from that window, `loop_hits > 0` AND `early_hits > 0` asserted
  BEFORE the two emits (seq 1 = loop arm, `hits` the loop count, `ns` the
  loop-branch max; seq 2 = early-return control, `hits = 0`, `ns` the
  early-branch max), both sharing the window's `window_ns`. Peak-retention
  OFF makes the operative limit the bare base ceiling, so the first empty
  edge of the free burst runs the table loop and saturates the target, and
  every later empty edge early-returns through the base-ceiling branch.
- Every control line sets `hits = 0` with its own `ns`.

Launch (compile-only contract here, do NOT run): `RUSTFLAGS='--cfg
p664_measurement'`, features `production internals bench-internals`;
producer `p669_churn p664 <rep>` in one fresh process PER rep `1..=5`;
the hit arm runs the `short` workload, the control allocates nothing.
Judge: `node scripts/p664_report.mjs <raw.jsonl>` → CSV on stdout;
selftest `tests/p664_report.test.mjs`.
