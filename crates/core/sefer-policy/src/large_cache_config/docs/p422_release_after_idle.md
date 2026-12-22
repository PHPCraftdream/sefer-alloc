Opt in to the owner-idle-release Large-cache mode (task #391; design
`docs/perf/P416_LARGE_CACHE_GRADUAL_RELEASE_DESIGN.md` §4, notes
`docs/perf/P422_IDLE_RELEASE_IMPLEMENTATION_NOTES.md` §1–§3, runtime
decisions §9). The
sole opt-in handle for `LargeCacheMode::IdleRelease`.

```text
use sefer_alloc::{CachedPayloadDecommit, LargeCacheConfig};

const CONFIG: LargeCacheConfig =
    LargeCacheConfig::new(CachedPayloadDecommit::Keep).release_after_idle();
```

This method does **only mode selection**: every other knob keeps its
existing default unchanged (`budget_bytes` unset, `headroom_bytes`
256 MiB, `decay_interval_ms` 1000 ms, `decay_rate_percent` 10 %,
`SmallSegmentPoolConfig::DEFAULT`, THP knobs unset). Chain further
setters on the result to override individual knobs. No public config
field is added — the selection is encoded in the existing `mode`
field, exactly like `mode()`; this constructor is infallible, `const`,
and returns `Self` (there is no config `Result` in this crate and
none is introduced).

Compiled only under
`all(feature = "large-cache-idle-release", not(feature =
"large-cache-adaptive"), not(feature = "numa-aware"))`:
the `large-cache-idle-release` feature is off by default and never
part of `production` or any bundle, `large-cache-adaptive` (which
`production` implies) deliberately makes the idle API unselectable —
the adaptive learned-target decay timer reuses the same
`last_decay_tick`/mode-dispatch state this mode reinterprets, and that
interaction is unreviewed (P416 §9, P422 §3/§8) — and `numa-aware`
excludes it as well (distinct reservation path; the THP runtime
release ledger is cfg-excluded there — P416 §6). The API is therefore
unavailable under both excluded combinations:
`large-cache-idle-release` + `large-cache-adaptive` and
`large-cache-idle-release` + `numa-aware`. Idle builds compose freely
WITHOUT adaptive and WITHOUT numa-aware.

## Scope

Per-heap/per-shard owner caches plus one shared fallback exception: the
policy applies to the owning thread's private
`AllocCore` Large cache — each owner heap has an independent
cache. Exception: when a
`SeferAlloc` falls back to the process-shared fallback heap, the
requesting allocator's config is passed to it
(`SeferAlloc::with_fallback_heap` → `fallback::with_heap_config` →
`HeapCore::new_with_config`), so this mode may apply there too;
the first materialized resolved policy wins process-wide (later
requests reuse it; mismatched resolved policies do not replace it and
increment the conflict counter — see
`src/global/sefer_alloc/core.rs` and
`crates/core/sefer-registry/src/fallback.rs`). This is distinct from
the registry owner-cache maintenance pass: registry maintenance never
takes over a live owner's private cache. As elsewhere:
no background thread.

## Owner-event limitation

Release is idle-triggered but **owner-event-driven**: it fires on the
first eligible Large allocator operation after a full quiet interval
(the existing `decay_interval_ms`, default 1000 ms). A live owner that
receives no calls releases nothing — no background thread, worker,
or poll hook is added, and registry maintenance never takes over a
live owner's private cache. For a known phase boundary, the existing
explicit `trim_current_thread()` full trim is simpler.

Shared P422 (idle-release) documentation for the `decay_interval_ms == 0`
clamp at config resolution, included by `decay_interval_ms`,
`release_after_idle`, and `resolved_decay_interval`.

## `decay_interval_ms == 0` resolution-time clamp semantics

An explicitly zero interval is **NOT rejected and does NOT panic** —
configuration is infallible by contract (the builder is `const` and this
crate has no config `Result`; the resolver
`resolved_decay_interval` is an ordinary,
infallible function). Under `LargeCacheMode::IdleRelease` a `0` must
**NOT** inherit Lazy's "tick on every event" meaning and accidentally return
every cached span; instead of a runtime-only conflict treatment it is
clamped FAIL-CLOSED at config resolution:
`resolved_decay_interval` replaces the
explicit `0` with [`DEFAULT_DECAY_INTERVAL_MS`] when the resolved mode is
`IdleRelease` — no panic, no `Result`, and no `config_conflicts_total`
increment.

- Configuration itself stays infallible: the builder is `const` and accepts
  `0`; the resolution-time clamp never mutates the shared
  `config_conflicts_total` counter (whose contract is re-claim/fallback
  policy mismatch only).
- The clamp happens inside the resolver — an ordinary, infallible
  `Duration`-returning function — so a normal config never reaches the
  runtime defensive interval-zero guard/counter, which is kept only for
  internal/test override (e.g. the `dbg_set_decay_config` debug seam),
  unreachable from a normal resolved config.
- Zero clamping is accurate for `LargeCacheMode::IdleRelease` only:
  `LargeCacheMode::Lazy` keeps its existing zero semantics unchanged
  (a resolved `Duration::ZERO` means "one step per eligible event").

## Whole-span policy

Code-verified dispatch shape: under this mode `maybe_decay_large_cache`
takes an early return into the idle policy BEFORE the sole `run_decay_step`,
so `headroom_bytes` and `decay_rate_percent` do NOT govern the timed
release. Each qualifying event releases **at most one** FIFO-oldest cached
span as a whole reservation — never a partial unmap/decommit — even
when cached bytes are at or below the `headroom_bytes`/budget floor
(the deliberate floor override; idle alone reclaims 0 KiB under
`Lazy`, R29-13). FIFO eviction under budget pressure is a separate
mechanism, not this timed release. Both fields remain saved and
participate in config comparison on reclaim/fallback
(`live_config_matches`); they are inert only for this mode's timed
release. The activity timestamp refreshes whether a victim
existed or not, so another release needs a fresh full quiet interval
plus a later owner event; the policy never loops or drains, and
admission-pressure FIFO eviction and `Lazy` decay keep their separate
behaviour.

## Measured cost and benefit (P422; opt-in, no default conclusion)

Releasing a span returns committed memory to the OS after quiet intervals.
P422 measured this trade with an instrumented judge (the G1 idle judge
WITHOUT `#[global_allocator]`, not a production measurement): the first
post-pause 8 MiB operation cost 0.63–0.98 ms/op across the three treatments
vs 0.13–0.14 ms/op for their same-profile `Lazy` controls, while the
confirmed benefit was 4–8 MiB of usable cache bytes returned per confirmed
idle release and a lower net RSS change of the whole paired operation
(−3.80/−7.56/−7.56 MiB = −1.63/−1.71/−1.71%; that delta is the RSS change
of the whole operation, not a released-byte count). The 12 MiB gauge
decrease remaining after subtracting the idle-released usable bytes from
each treatment's ck2→ck3 decline (treatment: default 228→212 MiB, a
16 MiB drop with 4 MiB idle release; cache1g/cache2g 432→412, a 20 MiB
drop with 8 MiB idle release; controls: 228→216 and 432→420, 12 MiB
drops with zero idle release; `total_slots` unchanged) is consistent
with, and strongly supports, a cache hit in both treatment
and control; the whole-run `run_seg_reserved_delta` totals are identical
between paired arms and the treatments' `run_seg_released_delta` is
exactly one greater, matching the pairs without an extra reservation —
but those are whole-run totals, not operation-window counters, so a
fresh reserve during the post-pause operation is not isolated and is
not definitively excluded; the latency difference is compatible with
the synchronous whole-span release happening inside the same instrumented
allocate+touch operation (the Linux release path reaches `munmap`); no
syscall share or causal
time decomposition is asserted, and `p381_large_cache_hits_delta = 0` for
idle-arm records is NOT hit evidence
(`examples/g1_wild_judge/diag.rs:396-402` maps the idle arms via
`_ => 0`). (P416 §9 — the principal trade). Whole-span
granularity can release more or less than any byte target; draining a large
retained cache takes many qualifying events/intervals. A favorable `Lazy`
timing ratio does not prove this mode is beneficial. Full paired evidence:
`docs/perf/P422_IDLE_RELEASE_RESULTS.md` (no default conclusion; the mode
stays strictly opt-in).

## Exclusions and stage-2 status

Also cfg-excluded (API unselectable, not merely unsupported) under
`numa-aware` (distinct reservation path; the THP
runtime release ledger is cfg-excluded there — P416 §6). **Stage 2
(task #391) is implemented**: under the enabled feature a config
resolved to `IdleRelease` is dispatched at the decay decision point
to `maybe_idle_release_large_cache` (P422 §9); with the feature off
the branch does not compile. THP budget semantics are unchanged: a
mapping's `ThpRuntime` charge returns only after a confirmed whole
native release.
