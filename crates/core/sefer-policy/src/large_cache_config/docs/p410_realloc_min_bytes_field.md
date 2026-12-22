Task #364 (P410 policy/config + allocator call sites): the opt-in
realloc-move minimum, in bytes (`Option<usize>`), carried in the resolved
tuple's `huge_page_realloc_min_bytes` field and consumed by the allocator's
fresh Large reservation path (`advise_fresh_large.rs`, `ReallocMove` origin).
`None` = unset (the default — the tuple field stays `None`, inherits the
global `min_bytes`, and behavior is byte/decision-identical to the pre-#364
five-word default); `Some(0)` is a VALID zero minimum, deliberately distinct
from unset, so there is no validation error for it at build or resolution
time. No clamping or rounding: conversion/truncation follow the existing
tuple codec (`usize` -> `u64` on pack, saturating `to_usize` on unpack;
exact where `usize <= u64`, values above `u64::MAX` cannot round-trip on a
hypothetical wider target). Enable only for a measured large-buffer realloc
chain and measure your own timing and RSS; an origin filter excluding moves
makes it inactive, `Off` suppresses advice, and the advised-byte budget is
not an RSS cap.

**First-wins semantics**: setting this knob (alone or with others) makes
[`has_explicit_thp_knob`](Self::has_explicit_thp_knob) true, so the first
heap materialised with it publishes the whole resolved tuple — including
this value — process-wide; a config with zero THP knobs (this one unset)
publishes nothing; a later differing config never replaces the first
publication and is counted once in the THP-tuple conflict counter
(`ThpRuntime::conflicts()`, `AllocStats::thp_tuple_conflicts`,
`AllocCore::dbg_thp_tuple_conflicts()`), which is separate from
`config_conflicts_total()` (per-heap re-claim/fallback large-cache/pool
policy mismatches only); an identical re-publication adds none. The runtime
setter (`HugePagePolicy::huge_page_realloc_min_bytes`) carries the same
`Option<usize>`, supersedes the first-config tuple wholesale via the
versioned seqlock publication, and later runtime publications update that
policy (versioned updates, not THP-tuple conflicts). New public field
(source-breaking for exhaustive `LargeCacheConfig` struct literals — see
the struct-level note above). This field also joins the public `ThpTuple`
struct, whose field-complete literals and full destructuring patterns (no
`..`) break for it the same way.

**Measured price (P410, `docs/perf/P410_REALLOC_MOVE_THP_MIN_RESULTS.md`)**
(Measured): at a 1 MiB minimum the bench peak RSS is 7.3 MiB versus 5.3 MiB
for the default arm (+2.0 MiB, ratios 1.3740-1.3768) in both `realloc_x2`
timing jobs (cold and warm); neither breaches the dual RSS rule
(ratio above 1.10 AND delta above 64 MiB). Instrumented
`realloc_wall_ns/ops` ratios `sefer_rmmin1/sefer` were 0.5748
[0.5624; 0.5876] cold x2, 0.5550 [0.5385; 0.5721] warm x2, and 0.9608
[0.9347; 0.9876] x1p25 (zero advice attempts). Guard-job timing is near
zero: `sefer_rmmin1/sefer` root `ns_per_op` is 0.9858 [0.9633; 1.0088] on
`large` and 1.0002 [0.9962; 1.0042] on `large_dense`. These are instrumented
direct-harness measurements on one host per job, not production claims.

**Installed `#[global_allocator]` measurement (P609, task #516)**:
`realloc_x2_warm` with `huge_page_block_min_bytes(1 MiB)` only (this knob
unset) gave `sefer_hpbmin1/sefer` 0.5121 [0.5069; 0.5173], `sefer/mi`
2.8516, and `sefer_hpbmin1/mi` 1.4602
(`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:114-118`); the
`huge_page_realloc_min_bytes(1 MiB)` arm `sefer_rmmin1/sefer` was 0.5246
[0.5200; 0.5291] (line 116). One host per job, installed global allocator
layer; the cause of the residual gap is not established; no default change.

```text
// Compile-shaped illustration, NOT a runnable doctest: the knob is exactly
// `huge_page_realloc_min_bytes` (no aliases exist).
//
// First-config tuple route: 1 MiB dedicated minimum for ReallocMove
// destinations; ordinary Alloc destinations keep the global
// `huge_page_block_min_bytes` minimum. Publishing this config fixes the
// whole write-once tuple process-wide, including this value.
const CONFIG: LargeCacheConfig =
    LargeCacheConfig::new(sefer_alloc::CachedPayloadDecommit::Keep).huge_page_realloc_min_bytes(1 << 20);
//
// Stage B runtime setter route (opt-in): the same `Option<usize>` travels
// in the versioned `HugePagePolicy`; publishing this policy supersedes the
// first-config tuple wholesale for NEW fresh Large reservations.
let policy = HugePagePolicy::new().huge_page_realloc_min_bytes(1 << 20);
```
