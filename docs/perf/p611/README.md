# P611 C1 `flush-mix` cheap pre-check package (task #559)

Package: code + tools + workflow only. **NO measurement was run and NO
workflow was dispatched by this task**; `production`, all defaults and
base builds are unchanged. Everything here is opt-in under a new Cargo
feature `flush-mix` (diagnostic variant of the P611 C1 candidate, kept
out of `production`).

## What is implemented

- Opt-in Cargo feature `flush-mix` (root `Cargo.toml` + crate feature
  lines in sefer-segment / sefer-alloc-core / sefer-registry), NOT part
  of `production`; base builds are untouched.
- C1 variant of the overflow flush (`flush_class_mix`): the batch is
  partitioned by segment with a slot mask, each distinct segment is
  resolved once (proven root, else memo -> exact-base bank -> hash) and
  flushed as one proven run. Under `bench-internals` it also counts
  partition events and hash double misses (at most `FLUSH_N = 8` per
  event).
- The judge (`examples/g1_wild_judge`, arm `sefer`) emits a root
  `p611_flush_mix` object (`feature_enabled`, `partition_events`,
  `hash_double_miss`, `scope: "per_thread_per_run_window"`) ONLY in
  builds with both `flush-mix` and `bench-internals`.
- Equivalence test `tests/p611_flush_mix_equivalence.rs`.
- Tools `p611_flush_mix_tools.py` (stdlib only; imports the frozen
  strict Callgrind parser `docs/perf/p426/p426_callgrind.py`, never
  re-implements it) and the shell emulator
  `p611_flush_mix_shell_emul.py` (runs the real workflow `run: |`
  blocks under bash against a cargo-free stub toolchain in a temp
  sandbox outside the repo).
- Manual-only workflow `.github/workflows/p611-flush-mix-precheck.yml`
  (`on: workflow_dispatch` ONLY, `permissions: contents: read`). It is
  NOT dispatched by this package; the owner dispatches it by hand.

## Frozen criteria (tool constants, declared before any data)

- Scenarios `("growmix", "wild", "phase")`. The Ir comparison uses the
  shipping builds: `production` (base) and `production flush-mix` (C1).
  A third build, `production internals bench-internals flush-mix`, only
  proves that the C1 path ran and contributes no Ir. Same seed and scale
  everywhere; ops and checksums must be identical across the builds.
- **growmix: whole-path Callgrind total-Ir saving >= 20 Ir per
  overflow-flush event** (`MIN_SAVING_IR_PER_EVENT = 20`; exact
  rational comparison `(base_ir - c1_ir) >= 20 * partition_events`).
  The design §C1 falsification "<5 Ir/event kills" is NOT a second
  threshold here; the frozen precheck threshold is 20 per the task
  wording, <20 => NO-GO.
- **wild/phase no-growth tolerance 5 basis points**
  (`NO_GROWTH_TOLERANCE_BP = 5` = 0.05%; exact rational
  `(c1_ir - base_ir) * 10000 <= base_ir * 5`). Justification: exact
  deterministic Callgrind Ir differs between two binaries built from
  the same sources by ONE Cargo feature (unrelated code-layout drift);
  a production change in P591 observed other scenarios unchanged within
  0.03%; 0.05% is the repo's established noise band `NOISE_BAND_BP = 5`
  in `docs/perf/p613/p613_slot_tools.py`; and 0.05% is tiny vs the
  growmix gap being targeted. Strict zero growth would treat unrelated
  code-layout drift as a regression. Threshold is reachable from both
  sides (the selftest checks the exact 5 bp boundary and 5 bp + 1 Ir).
- **Activation oracle**: the calls to `*flush_class_mix*` in the C1
  profile are the event count. They must agree with `partition_events` of
  the counter build within 1 % (the builds may differ through time-driven
  decay only) and must be positive in growmix; `hash_double_miss <=
  partition_events * 8`. In growmix the base profile's `free_magazine_full
  -> *flush_class_internal*` calls must agree too when they are visible;
  the callee is `#[inline]`, so an absent record is reported, not failed.
- **Build identity**: exact JSON key set, exact feature constants,
  three distinct binary sha256, 40-hex commit/tree, 64-hex shas,
  seed integer >= 0, scale finite in (0, 2].
- All Ir numbers are Callgrind instruction counts of the WHOLE measured
  process (`profile.total_ir`, the raw collected total from the profile
  header), never time and never a single symbol's self Ir.

## Discrepancy notes

- **Design-vs-code drift check (P611 written before P621 S0/S0b and
  P623):** the relevant P621/P623 work did not change the magazine
  overflow flush path. Current code: `free_magazine_full` and its
  overflow arm in
  `crates/core/sefer-registry/src/registry/heap_core/free/dealloc_own_base.rs`
  (`free_magazine_full` defined at line 845; the overflow-arm
  description at lines 723-734),
  `flush_class_internal`, `flush_class_mix` and `flush_class_at_root` in
  `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_magazine.rs`.
  These line numbers were checked against the landed code in this
  worktree (grep, 2026-12-22).
- **Why the comparison is not made under `bench-internals`.** The design
  names a `bench-internals` variant. There
  `SegmentTable::canonical_base_of_flush` delegates to the instrumented
  `canonical_base_of`, while C1 uses the memo -> bank -> hash order that
  production already has. Such a comparison would show a saving that
  production cannot get, so the Ir is taken from the shipping builds.
- **P372 candidate 7 prior art:** "Grouping blocks by segment (stable
  reordering within a blocks slice)" was closed negative by a model
  estimate (40-100 Ir/flush, mean run 1.011 blocks/group) with NO
  measured A/B. C1 is an index partition WITHOUT physical slot-array
  reorder, effectively a measured A/B of a similar grouping; recorded
  here as prior art/discrepancy.
- Efficiency/memory neutral. The slot-order change is allowed by design
  (membership/count preserved).

## How to run

```
python -B -I -X utf8 docs/perf/p611/p611_flush_mix_tools.py --selftest
python -B -I -X utf8 docs/perf/p611/p611_flush_mix_shell_emul.py
```

The workflow is manual-only and dispatches nothing.

## Synthetic fixtures are "not data"

Selftest/emulator fixtures carry the reserved Callgrind creator
constant `callgrind-3.22-synthetic-fixture`, a `desc: NOT DATA` line,
and an explicit root `"not_data": true` marker on synthetic judge
records. The real `judge` invocation fails closed (INVALID) if it sees
any of these, unless the explicit `--allow-not-data` flag or the
emulator-only env `P611_FLUSH_MIX_EMUL_ALLOW_NOT_DATA=1` is set. The
workflow never sets either.

## Deletion list if NO-GO

Per the CLAUDE.md hook rule, remove in the SAME task:

- root `Cargo.toml` `flush-mix` feature;
- crate `Cargo.toml` feature lines in sefer-segment / sefer-alloc-core
  / sefer-registry;
- `crates/core/sefer-segment/src/support/facade/flush_mix_diag.rs` +
  the `flush_mix_diag_impl` declaration in `support/mod.rs` + the
  `flush_mix_diag` re-export in `support/facade/counters.rs`;
- `canonical_base_of_mix` / `bank_find_mix` in
  `crates/core/sefer-segment/src/segment/segment_table/impl_group/hash.rs`;
- `flush_class_mix` in
  `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_magazine.rs`;
- the `dbg_flush_mix_*` accessors in
  `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/alloc_core_core_diag/table_diag.rs`;
- `crates/core/sefer-registry/src/registry/heap_core/free/flush_overflow_mix.rs`
  + its `mod` declaration in `free/mod.rs` + the
  `#[cfg(feature = "flush-mix")]` call-site block in
  `dealloc_own_base.rs`;
- `examples/g1_wild_judge/p611_flush_mix_diag.rs` + its `mod` / reset /
  take / JSON-suffix lines in `enabled.rs`;
- `tests/p611_flush_mix_equivalence.rs` and the `test-p611-flush-mix`
  row of `scripts/check-matrix.mjs`;
- `docs/perf/p611/` (this README, the tools, the emulator);
- `.github/workflows/p611-flush-mix-precheck.yml`;
- the CHANGELOG entry and the OPEN_ITEMS card 164 Update line (or
  amend it to record NO-GO).
