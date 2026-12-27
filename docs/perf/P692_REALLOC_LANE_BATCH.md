# `small-lane-batch` on the growing-`realloc` path, and the fix (tasks #692, #697)

## Observed

Paired P651 series, Linux, `realloc_x1p25` (32-step chain, 64 B to 96,256 B,
one class boundary per step; `examples/g1_wild_judge/scenarios.rs`), base
`production`:

| head | per-job head/base | source |
|---|---|---|
| `production-fast` | 1.14 to 1.20 (pooled 1.18) | `docs/perf/t692/full/digest.md` |
| `production-fast` without `small-lane-batch` | 1.01 to 1.11 | `docs/perf/t692/no_small_lane_batch/digest.md` |
| `production-fast` without `class-run-records` | 1.53 to 2.15 | `docs/perf/t692/no_class_run_records/digest.md` |
| `production` + `small-lane-batch` alone | 1.47 to 2.12 (pooled 1.66) | `docs/perf/t692b/lane/digest.md` (wave-j) |
| `production` + `small-lane-batch` without `peak-retention`/`large-region` | 1.08 to 1.20 | `docs/perf/t692/no_peak_retention/digest.md` |

`production-fast` against mimalloc, `realloc_x2_warm`: head/base pooled 1.13,
head/mi 1.68 (`docs/perf/t671/realloc_linux/digest.md`). All verdicts
UNDECIDED (fewer than 3 anchor-valid jobs per preregistered CPU class).
The `t692/*` round-one digests and `T692_REALLOC_X1P25_RESULTS.md` are on
this branch; the two wave-j digests quoted above live on branch
`wave-j-20261227` (they are not in this tree).

Side readings from the raw digests: the lane head grows peak RSS 3.8 to
5.9 MiB, reports +21 faults per launch and a 2 MiB `anon_huge_peak` the base
never shows; the same head WITH `class-run-records` stays at 4.0 MiB and no
THP.

## Mechanism

What the source proves:

- Every step of a growing chain takes the move leg: alloc the destination
  class, copy, free the old block (`crates/core/sefer-registry/src/registry/
  heap_core/free/realloc.rs`, the move-leg block under "(3) Move leg"). The
  chain never revisits a class, so every destination magazine is EMPTY.
- `small-lane-batch` quadruples the refill a magazine miss parks: 64 blocks
  against 16 for every class up to 1024 B (`tcache.rs`: `TCACHE_CAP`
  128/16, `XFER_CAP` 64/16, `full_depth_for`, `refill_want`,
  `FREE_PARK_CAP`). The move leg's one needed block therefore carves 64,
  and ~48 of them are never issued by this shape of work.
- Each refilled block costs a MAG state-byte write
  (`alloc_core_small_impl.rs`, the state-byte loop of `try_carve_batch`),
  a Release class store into a promoted leaf plus one 256-byte leaf
  promotion per entered 4 KiB page (`route_slots.rs` `issue_leaf_group`,
  `leaf_classes.rs` `issue_local`/`promote`), and a commit-frontier advance
  covering the whole batch (`try_carve_batch`, the B2 grow-on-carve block).
- `class-run-records` replaces that per-block class surface with ONE run
  descriptor per 4 KiB page (`route_slots.rs` `issue_fresh_run` ->
  `class_runs.rs` `issue_run`, `run_word.rs` `with_run`) and skips the leaf
  promotion on fresh runs (`plan_run`). The refill's sidecar leg stops
  scaling with the block count - which is why adding it to the
  `small-lane-batch` head pulls the series back from ~1.66 to ~1.16-1.20.
  `production-fast` (which has it) keeps only the state-byte, commit and
  park legs of the over-carve.

What needs a measurement (not done here): the exact split of the ~1.66x
between commit work, the +21 metadata-page faults, the state-byte/leaf
stores, and the 2 MiB THP promotion the deep carve triggers; and the
per-class refill depth a chain shape actually needs.

## Fix

At the move leg's destination alloc (`HeapCore::alloc_for_move_leg`,
`heap_core/alloc/hot.rs`). Under `small-lane-batch` (inert under `hardened`),
a Small destination whose magazine is empty with nothing parked (depot
`parked`, overflow hint `ovf`) is refilled with one block
(`refill_one_for_move_leg`): the same bounded Large probe, rescue retry and
magazine tail as a refill miss, with a count of 1 instead of the class depth.
The refill carves exactly the count it is given
(`alloc_core_small_refill_impl.rs`, the `filled < want` loop). Everything else
takes `alloc_with_class` as before. The one-block path counts no depot decay
tick.

Trade-off (stated in the feature docs): the grown size's class stays
un-warmed - a later same-class `alloc` pays one magazine miss that the
parked refill would have absorbed. `small-lane-batch` remains opt-in and
out of `production`.

Regression tests (`tests/small_lane_batch.rs`, existing `bench-internals`
counters, not timing):
`realloc_move_leg_into_a_fresh_class_carves_one_block` (one MAG state byte
written where the deep refill writes `refill_n`; nothing parked; moved prefix
intact; a plain miss still refills deep) and
`realloc_move_leg_pops_a_warm_destination_magazine` (the route boundary). The
rescue retry is the one of the shared refill; no test forces it here.

Feature docs updated: root `Cargo.toml` and `crates/core/sefer-registry/
Cargo.toml` leaf comments, the README feature row and the opt-in bullet.

## Still needs measuring

- Re-run the t692b `lane`/`both` arms and `t692/no_class_run_records`
  against a tree WITH the fix (the round-two prereg points at commit
  `3da98addb3756818d5536945b2f7e21636098569`, which predates it).
- Re-run `t671/realloc_linux` (`realloc_x2_cold`/`realloc_x2_warm`): the
  head/base cells should drop to about the base arm's own ratio; head/mi
  keeps the base arm's gap to mimalloc.
- Cycle/fault attribution of the residual (commits vs metadata pages vs
  stores), and whether plain (non-`realloc`) first-touch shapes want the
  same one-block refill - the fix is deliberately scoped to the move leg.
- The THP symptom: whether the 2 MiB `anon_huge_peak` of the deep refill
  disappears with it (the series reports peak RSS anyway).
- Anchor-valid job counts: every verdict above is UNDECIDED until a
  preregistered CPU class reaches 3.
