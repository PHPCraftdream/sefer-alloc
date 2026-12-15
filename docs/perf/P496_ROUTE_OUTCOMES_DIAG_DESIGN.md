# P496 — route-outcome diagnostic: pre-registered design

Status: design / pre-registration ONLY. **No measurement has been run and none
may be run from this task: the slot must not be dispatched** (see
`docs/perf/p496/p496_slot.yml`). This document records the criteria before any
data exists; it cites no measured numbers, because there are none yet.

## Question

For the own-thread small `free` path, which route would the CURRENT own heap
actually take for the address being freed, observed passively *before* the
free:

- the one-entry tier-1 memo (`last_key == key`),
- the exact-base `own_cache` slot (`cached key == key` and cached root address
  `== key`),
- the exact-base own-segment bank slot (`stored == !key` and stored root
  address `== key`).

Only for a memo miss, the four outcomes are `own only`, `bank only`, `both`,
`neither`. These are address-only reads: the numeric address is never
dereferenced, no cache is filled, nothing is warmed, and no diagnostic counter
is bumped by the observer.

## What is measured

- Two scales per targeted scenario: `scale=1` and `scale=0.125`. The reducer
  fails closed unless the exact scenario x scale matrix is present (each
  `(scenario, arm, scale)` exactly once, no missing scale, no duplicates) and
  every record carries one of the two expected scales.
- One pre-registered seed: `seed=1001` in every slot call. The reducer requires
  the root `seed` field on every record to equal `1001` and computes the
  independent expected free count from that fixed constant, never from the
  record-supplied seed; a wrong seed with internally coherent counts/ops still
  fails closed.
- `free_count`: the real number of frees executed inside the targeted free
  window, counted by the judge itself.
- `probes`: observer calls in that same window (must equal `free_count`).
- `memo_hits` / `memo_misses`, and the four memo-miss outcomes above.
- `mi` / `sys` publish `null` (not applicable), never fabricated zeros.
- Every record — `sefer`, `mi` and `sys` alike — carries the explicit ROOT
  marker `"p496_diagnostic_only":true`. The ordinary G1 timing driver
  (`scripts/g1_wild_judge.mjs`) refuses any record that carries this marker
  (in addition to its explicit `p496_route` guard), and the P496 reducer
  requires the marker to be exactly boolean `true` on every arm.

The judge-side counters live in the judge, outside the allocator, and are
plain non-atomic state. The allocator hot path gains no per-free hook in
ordinary mode: the P496 path is a separate diagnostic-only marker entered
only when both the build-time gate (`WJ_PHASE_DIAG` + `bench-internals`) and
the runtime opt-in (`WJ_P496_ROUTE_DIAG`) select it; the existing P428
decisive fields are suppressed for P496 runs so no P428 decision can consume
them.

## Oracle (fail closed)

Before the JSON line is emitted:

- the root record `seed` equals the pre-registered slot seed `1001`, and the
  reducer's independent expected free count is computed from that fixed
  constant rather than the record-supplied seed;
- the observer probes and the judge's real free count are equal and positive;
- `memo_hits + memo_misses == free_count`;
- the four memo-miss outcomes sum to `memo_misses`;
- the observer never reports "no live own heap" inside the window;
- for `grow64`, memo misses must remain rare: the reducer enforces an explicit
  conservative rarity bound (stated in `p496_slot_tools.py`, anchored on the
  observed P494 lane population, not on a fabricated target);
- the exact scenario x scale x arm matrix is present for both `scale=1` and
  `scale=0.125` (no gaps, no duplicates, no third scale);
- every record carries the root marker `"p496_diagnostic_only":true`
  (exactly boolean true; an absent or non-`true` marker fails closed), while
  the ordinary G1 timing judge/reducer fails closed on any record carrying
  that marker at all;
- `mi`/`sys` must be `null`.

Any violation rejects the record.

## What would refute the hypothesis (stop before product work)

The hypothesis is that a bank-first / route-aware ordering could serve enough
own frees to be worth a product change. It is refuted — and the work MUST stop
before any product implementation — if either of these holds:

1. the bank contributes so few useful routes among memo misses that it cannot
   plausibly pay for the extra lookup on the measured workloads, or
2. most pre-existing `own_cache` hits would become *more expensive* under the
   reordered route (e.g. the bank-first order pushes a large share of today's
   exact `own_cache` hits behind a failing bank probe).

Both signals are read only from this diagnostic's own four-outcome table and
from the `own_cache`/bank hit columns. No product change is justified by this
slot alone; it is measurement-only.

## Non-goals

- No allocator source change driven by this document.
- No new atomics or ordering sites.
- No change to the P428 decisive metrics or to their decision rule.
- No workflow wiring: the slot file is manual-only and explicitly forbids
  dispatching this task.
