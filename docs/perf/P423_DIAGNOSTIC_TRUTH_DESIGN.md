# P423 Diagnostic-Truth Design / Decision Note (Task #395, Phase 1)

Status: DESIGN NOTE — written before any code change. At the time this Phase-1
note was written, before code changes, no code was modified, no tests run,
no benches executed, no costs measured.

Scope: two confirmed **diagnostic-only** fixes. No allocator default or policy
change is in scope for this phase.

## Fix 1 — Fresh event gets effective realloc threshold only in bench-internals

Decision:
- The fresh-event readout of the effective realloc threshold is surfaced only
  inside bench-internals (the diagnostic/example harness path, e.g.
  `examples/g1_wild_judge`). It does not alter production computation.
- The production code path that computes the effective realloc threshold is
  preserved exactly as today; no recomputation, no extra work, and no new state
  is added to production.
- Rationale: the diagnostic discrepancy is between what bench tooling assumes
  and what a freshly-created event would report; resolving it belongs to the
  measurement layer, not the allocator.

## Fix 2 — `WJ_THP` applies only to `sefer_pool`; JSON truthfulness

Decisions:
- `WJ_THP` (currently `const THP_N`, `examples/g1_wild_judge/enabled.rs`
  ~line 126, default 1) continues to mean only the huge-page threshold of the
  `sefer_pool` arm. It is not applied to other arms.
- JSON record key order is retained exactly as the current (legacy) order.
  A single new key `thp_req_applies` is **appended at the end of the THP
  fragment** produced by `thp_request_json` (`examples/g1_wild_judge/thp_request.rs`);
  it is NOT necessarily the last key of the whole record: `enabled.rs`
  continues to append later JSON fragments after it, so the key is the last
  key of the THP group only.
- Applicability is build-scoped: `thp_req_applies` is true only for the
  `sefer_pool` arm AND only when the `numa-aware` feature is off. Under
  `numa-aware` the THP runtime is unavailable, so even the `sefer_pool` arm
  emits `thp_req_applies: false` with `null` request/response fields.
- Three states are possible and must be distinguished by consumers:
  1. **not applied** — `thp_req_applies: false`, `thp_req: null`,
     `thp_res: null` (any non-pool arm, or `sefer_pool` under `numa-aware`);
  2. **applied without readback** — `thp_req_applies: true` with a numeric
     `thp_req` and `thp_res: null` (applicable request, build without a
     bench-internals readback);
  3. **applied with readback** — `thp_req_applies: true` with numeric,
     equal `thp_req` and `thp_res` (bench-internals build).
- When `thp_req_applies` is false (state 1), the THP request and THP readback
  fields are emitted as JSON `null` instead of a misleading numeric value.
- Consumers must be updated with strict cross-field validation:
  - `thp_req` is JSON `null` ONLY when `thp_req_applies` is false; when the
    flag is true, `thp_req` must be a non-negative integer;
  - `thp_res` is a readback and MAY be `null` even when
    `thp_req_applies` is true: this timing binary may have no
    bench-internals readback (explicit source code does this for
    `sefer_pool` on cfg paths without readback);
  - when a validator compares threshold evidence and both numbers exist,
    `thp_res` must be a non-negative integer exactly equal to `thp_req`;
  - for diagnostic/smoke evidence the readback is REQUIRED: with the flag
    true, `thp_req` and `thp_res` must both be non-negative integers and
    EQUAL (fail closed on missing/null).
- Legacy data treatment: records produced before this change lack
  `thp_req_applies`. Consumers must treat absence explicitly (legacy/unknown
  applicability), not as an implicit true or false, and must not silently
  reinterpret old numeric `thp_req`/`thp_res` values from non-pool arms.

## Fix 3 — Invariants

- No new static or atomic state anywhere for these fixes.
- No change to allocator defaults or policy (thresholds, hints, behavior).
- Expected cost: zero persistent-memory cost and zero production-path cost for
  the core allocator — this is a **source-level expectation only** (no new
  state is introduced in the production code; the diagnostic adds one JSON
  boolean per record and bench-internals adds one effective-threshold
  calculation per fresh-event readout on the diagnostic path). **No speed
  claims are made and nothing has been measured**: these are design
  expectations, not measured results.
- There is NO executable producer test for this change: the example is not an
  integration test (running it would require cargo builds/benches, which are
  prohibited here). Verification of the producer's applicability semantics
  and JSON shapes is instead done by a cargo-free **static verifier**
  (`scripts/verify-wj-thp-request.mjs`), which checks the source directly and
  fails closed when mandatory source snippets are missing.

## Baseline / evidence caveats

- The p1711 script was not found in HEAD per a preliminary read-only search.
  Baseline-regeneration status is therefore **not established**. No substitute
  script or fabricated baseline is invented; regeneration is left to a later
  phase if/when the script is recovered or re-derived.
- The J13 source pin is affected by this work; it must be updated only in the
  normal (later) phase workflow. The `.github` pin is **not to be edited** by
  this task.
- Hard prohibitions respected: no cargo test/build/bench/run/doc, no binaries
  produced, no `node --test`/npm checks, no Git writes, no edits to `.github`
  or `docs/evidence`. In Phase 1 only this note file was changed and no commit
  was created; later phases added the implementation, test, consumer, and doc
  files listed above.
