# P366 bench report: realloc observability counters - path activation, move classes, copied bytes, and rm1 advice activation

Status: measurement-only `bench` report for task #366 (draft slot run `48414519130`). **Code and shipped defaults are unchanged** by this work; the counters are passive diagnostics compiled only under the exact conjunction `production internals bench-internals`, and the `sefer_rm1` arm is an existing configuration arm. Nothing here proposes or implements a runtime or default change.

## Allocator layer under test

The measured entry point is the judge's direct allocator calls `a_alloc` / `a_realloc` (`examples/g1_wild_judge/enabled.rs`, entry points in `examples/g1_wild_judge/dispatch.rs`; `a_realloc` is `#[inline(never)]` at `dispatch.rs:123`). There is **no `#[global_allocator]`** in the judge: `Arm::Sefer` dispatches to `SEFER.realloc` (`dispatch.rs:128`), `Arm::SeferRm1` dispatches to `thp::realloc` under the `internals`+`alloc-decommit` conjunction (`dispatch.rs:143`), and `Arm::Mi` dispatches to mimalloc (`dispatch.rs:168`). This answers the realloc-path question directly: every counted realloc flows through the same `SeferAlloc::realloc` -> `HeapCore::realloc` substrate where the task #366 counters sit (`note_realloc_call` at the `HeapCore::realloc` entry `crates/core/sefer-registry/src/registry/heap_core/free/realloc.rs:148`, the `AllocCore` entry `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/mem_impl.rs:886`, and the proto bypass `src/global/sefer_alloc/global_alloc.rs:199`), so the counters observe exactly the path a production `#[global_allocator]` realloc would take, minus the `GlobalAlloc` shim itself. The verdicts apply to this direct-call judge path only.

## Source identity and draft-slot defects (offline reduction)

- Slot commit SHA: `2c76a4ee75079956aa0ff064d0c4d90e781c5876` (all nine `machine.txt` files agree).
- CI run: `48414519130` (manual dispatch); disposable branch `p366-slot-20261209` based on main `c3e97af1a04b7240279d631c704068231e85ab99`.
- Draft-slot defect, disclosed honestly: **all nine reducer (per-cell summary) jobs failed** on mixed stdout: the slot appended the judge's raw stdout to `records.jsonl` without filtering the `RESULT key=value` lines, so the reducer parsed non-JSON lines and the JSON read failed — **this mixed stdout was the cause of the reducer failures**. A separate draft defect — injecting `"scenario"`/`"arm"` fields the judge already prints (duplicate JSON keys) — also existed in the draft, but it was **not** the cause of the invalid-JSON failure; it is a distinct defect corrected in the proposed slot `docs/perf/p366/p366_slot.yml`. The measurements themselves all completed: each of the nine cells ran its smoke launch and **five measured launches successfully** (the smoke JSON and all five records are present in every cell; the `sefer_rm1` x2 fail-closed activation oracle passed inside the judge on every launch, or the process would have exited 2 before any JSON). The failure was in the slot's offline reduction step, not in the measurement; this report is that reduction, performed offline by `docs/perf/p366/p366_results_digest.py` over the raw copies in `docs/perf/p366/results/`.
- The matrix ran each cell on its own GitHub-hosted runner, so **no paired or cross-cell time comparison is possible**; only the deterministic counters are compared across arms. `ns_per_op` / `peak_rss` / `faults` appear in the CSV purely as per-cell descriptive medians, always alongside their own host.

## Hosts

All nine cell hosts are listed in the generated block below and were verified from each cell's `machine.txt`, all at slot commit `2c76a4ee...`. Host identity does not affect any deterministic-counter verdict.

Statistic names below are taken verbatim from the code that computes them: the eight counters from `SeferAlloc::dbg_realloc_counters` (`REALLOC_CALLS`, `REALLOC_INPLACE_OK`, `REALLOC_MOVE_DEST_SMALL`, `REALLOC_MOVE_DEST_LARGE_REALLOC_MOVE`, `REALLOC_MOVE_DEST_LARGE_ALLOC`, `REALLOC_MOVE_BYTES`, `REALLOC_MOVE_ORIGIN_REALLOC_MOVE`, `REALLOC_MOVE_ORIGIN_ALLOC`, `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/counters.rs:778-857`) and the advice attempts from the fresh-advice `realloc_move.attempts` delta (`examples/g1_wild_judge/realloc_diag.rs:19,72`). Every fraction below states its numerator and denominator.

## Move activation per chain (numerator of moved steps / denominator of realloc calls)

- **x2 chains (cold and warm), both Sefer arms (`sefer`, `sefer_rm1`): 13 moves / 16 calls (81.25%), 3 in-place / 16 calls (18.75%).** Deterministic and identical across all 5 reps of every x2 cell: `realloc_calls=16`, `realloc_inplace=3`, `realloc_move_dest_small=11`, `realloc_move_dest_large_realloc_move=2`, `realloc_move_dest_large_alloc=0`, `realloc_move_origin_realloc_move=13`, `realloc_move_origin_alloc=0`, `realloc_move_bytes=2359232`. Origin split of the 13 moves: 13/13 ReallocMove, 0/13 Alloc.
- **x1.25 chain: 32 moves / 32 calls (100%), 0 in-place. All 32 moves are Small destinations** (`realloc_move_dest_small=32`, both Large-dest counters 0), all ReallocMove-origin (32/32), `realloc_move_bytes=384352`. This matches the chain's whole geometry staying below every Large boundary (endpoint 96,256 B).

## Copied bytes and the three in-place steps (x2)

Independent replay of `p337_geometric_sizes` (`examples/g1_wild_judge/scenarios.rs:389`, x2 call at `scenarios.rs:463`, x1.25 at `scenarios.rs:474`): x2 = 16 steps of doubling from 64 B with 8-byte ceil alignment, endpoint 4,194,304 B; x1.25 = 32 steps of 5/4 growth, endpoint 96,256 B (the chain never reaches its 1 MiB target inside the 32-step cap).

- **x2:** sum of `min(old,new)` over all 16 steps = 4,194,240 B; `realloc_move_bytes = 2,359,232 B` = the same sum restricted to the 13 moved steps. The three omitted step indices are **steps 13, 14, 15 (1-based)**, with old sizes 262,144 + 524,288 + 1,048,576 = 1,835,008 B = 4,194,240 - 2,359,232; the decomposition of the residual into exactly three step old-sizes is unique.
- **x1.25:** all 32 steps move; old-size (`min(old,new)`) sum = **384,352 B** (asserted in the digest), matching `realloc_move_bytes` in every x1p25 Sefer cell.
- **Mechanism of the three in-place steps:** step 12 (new size 262,144 B) reaches `MEDIUM_REALLOC_PROMOTION_THRESHOLD = 256 * 1024` (`crates/core/sefer-registry/src/registry/heap_core/free/dealloc.rs:54`) and takes the Small-to-Large promotion (`realloc.rs:330`, destination carved `ReservationOrigin::ReallocMove`, `realloc.rs:841+`) - a move, counted in the Large ReallocMove slot. Steps 13, 14, 15 then grow that same Large mapping **in place** via OPT-G Large grow-in-span (the single shared detection function `realloc_inplace_fast_path_known_base`, `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/realloc_fastpath.rs:250`; OPT-G Large branch at `realloc_fastpath.rs:282`, committed-span growth documented at `realloc_fastpath.rs:167-203`; `note_realloc_inplace_ok` counted only on strict growth). They are therefore **Large/Large grow-in-span, not Small OPT-F** same-class carves (OPT-F branch `realloc_fastpath.rs:293`). Step 16 (2 MiB -> 4 MiB) exhausts the mapping's span and moves again - the second Large ReallocMove move. So the alignment is exact: the 3 in-place steps are all same-class Large grow-in-span; there is no Small OPT-F in-place step in any measured cell.

## sefer_rm1 x2 oracle: why advice attempts are exactly 1 despite two Large ReallocMove moves

The rm1 x2 oracle holds in every record of both x2 rm1 cells: `realloc_move_dest_large_realloc_move = 2 > 0`, `realloc_advice_attempts = 1 > 0`, `realloc_advice_applicable = true` (5/5 records per cell). The attempts count is 1, not 2, and the source establishes why: `advise_fresh_large` applies its minimum-size gate **before** recording the attempt - on Linux, `if cfg!(target_os = "linux") && request_size < tuple.min_bytes` returns `(0, 0)` with no accounting (`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/advise_fresh_large.rs:169-184`), and the positive-advice attempt is recorded only later at `ThpRuntime::note_fresh_advice_attempt(origin, given)` (`advise_fresh_large.rs:240`). The rm1 policy minimum is 1 MiB. The first Large ReallocMove destination (the step-12 promotion, 262,144 B) is below the minimum and returns without an attempt; only the second Large ReallocMove destination (step 16, 4 MiB) passes the gate and attempts. So **for these P366 rm1 x2 records**, the sub-minimum 262,144 B promotion is rejected before attempt accounting, and the qualifying 4 MiB move is the single observed attempt. On x1.25 rm1, `attempts = 0` and `applicable = false` in all 5 reps - the documented NOT-APPLICABLE case (whole chain below 1 MiB), never evidence of activation or its absence (`examples/g1_wild_judge/realloc_diag.rs:90-101`).

## Independent synth self-test

The digest script carries a self-test: a manually computed 4-step example (olds 64/128/256/512, all moves, bytes 960) passes all count invariants, and a counterexample with `realloc_move_dest_small = 3` against `realloc_calls = 4`, `realloc_inplace = 0` violates `realloc_calls == realloc_inplace + dest moves` and is rejected with the violation printed. Both outcomes are asserted by the script; a run prints both lines before any table is emitted.

## Data validation summary (digest script, fail-closed)

Each of the nine cells: exactly 5 JSON records (`{`-first lines only; `RESULT` stdout lines are raw evidence, not digested), `rep` exactly 1..5 unique, record `scenario`/`arm` equal to the folder name, `ops` exactly 18 (x2) / 34 (x1.25), all eight counters nonnegative exact ints (null on `mi`), `realloc_advice_applicable` boolean, advice attempts numeric/null per schema with the rm1-specific oracle values above, all eight realloc counters and both advice fields (`realloc_advice_attempts`, `realloc_advice_applicable`) are identical inside each cell (any divergence is printed before failing), the identity invariant `realloc_calls == realloc_inplace + realloc_move_dest_small + realloc_move_dest_large_realloc_move + realloc_move_dest_large_alloc` and the origin/destination equality (origin counters equal the three destination counters) hold on every record, and `realloc_move_bytes` equals the independently replayed sum of `min(old,new)` over moved steps in every Sefer cell. No invariant was waived; none was violated.

## Implications for #364 (realloc Large: warm x2 and x1.25 vs mimalloc, criterion <= 1.1)

Using **counts and bytes only** (no time claim, no causality): on the x2 chains the moving-realloc workload Sefer must pay per timed chain is 13 moves and 2,359,232 copied bytes, with 3 of the 16 growths served in place and the final 2 MiB -> 4 MiB step forcing the last copy; on x1.25 it is 32 Small moves and 384,352 copied bytes, all moves with zero in-place relief. The `sefer_rm1` THP advice knob touches exactly one of the two Large moves per x2 chain (the >= 1 MiB one) and none of the x1.25 moves. Whether these byte/count profiles put the warm x2 and x1.25 chains at or under 1.1 relative to mimalloc is **not established here**: this slot has no paired same-host design (see slot-defect note above) and no cross-arm elapsed-time comparison is made.

## Not established

- Any **cross-arm elapsed-time comparison**: the nine cells ran on separate runners/hosts; the per-cell medians are descriptive only.
- Any **causality** between the counters (or the single rm1 advice attempt) and elapsed time.
- Anything about **other hosts, other chain sizes, or the uninstrumented path**: times in this slot include `bench-internals` instrumentation overhead (per-record `realloc_instrumentation: bench_internals_on_times_include_overhead`); no uninstrumented performance is claimed.
- Whether a production `#[global_allocator]` binding shows the same counters (only the direct-call judge path was measured).

## Next-time slot design (design only - recorded here, NOT implemented in the slot)

One job per scenario; all three arms (`sefer`, `sefer_rm1`, `mi`) inside each job in a rotating paired schedule (round-robin arm order per repetition); paired intervals taken arm-to-arm within each rotation; at least 10 repetitions; all repetitions on one host. This is a recommendation for a future time-measurement slot only.

## Reproduction

```
python -B -I docs/perf/p366/p366_results_digest.py --results-dir docs/perf/p366/results
node scripts/verify-gate-report.mjs docs/perf/P366_REALLOC_MOVE_COUNTERS_RESULTS.md
node scripts/verify-structure-limits.mjs
node scripts/verify-doc-inventories.mjs
node scripts/ghost_inventory.mjs --check
```

The digest regenerates `docs/perf/P366_REALLOC_MOVE_COUNTERS_RESULTS_summary.csv` and `docs/perf/p366/p366_tables.generated.md` byte-identically.

Check mode (verifies the embedded generated tables in this report byte-for-byte, never modifies the report):

```
python -B -I docs/perf/p366/p366_results_digest.py --results-dir docs/perf/p366/results --check-report docs/perf/P366_REALLOC_MOVE_COUNTERS_RESULTS.md
```

<!-- BEGIN GENERATED P366 TABLES (docs/perf/p366/p366_tables.generated.md, verbatim) -->
<!-- generated by docs/perf/p366/p366_results_digest.py; do not edit -->

# P366 slot 48414519130 results (commit 2c76a4ee75079956aa0ff064d0c4d90e781c5876)

## Hosts per cell

| scenario | arm | host |
|---|---|---|
| realloc_x2_cold | sefer | AMD EPYC 7763 64-Core Processor (4 logical cores) |
| realloc_x2_cold | sefer_rm1 | Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz (4 logical cores) |
| realloc_x2_cold | mi | AMD EPYC 9V74 80-Core Processor (4 logical cores) |
| realloc_x2_warm | sefer | Intel(R) Xeon(R) 6975P-C (4 logical cores) |
| realloc_x2_warm | sefer_rm1 | Intel(R) Xeon(R) 6975P-C (4 logical cores) |
| realloc_x2_warm | mi | Intel(R) Xeon(R) 6975P-C (4 logical cores) |
| realloc_x1p25 | sefer | Intel(R) Xeon(R) 6975P-C (4 logical cores) |
| realloc_x1p25 | sefer_rm1 | AMD EPYC 9V45 96-Core Processor (4 logical cores) |
| realloc_x1p25 | mi | AMD EPYC 9V45 96-Core Processor (4 logical cores) |

## realloc_x2_cold - deterministic realloc counters (identical across all 5 reps per cell; descriptive medians only for ns_per_op / peak_rss / faults, same host per cell)

| arm | host | realloc_calls | realloc_inplace | realloc_move_dest_small | realloc_move_dest_large_realloc_move | realloc_move_dest_large_alloc | realloc_move_bytes | realloc_move_origin_realloc_move | realloc_move_origin_alloc | advice_attempts | advice_applicable |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| sefer | AMD EPYC 7763 64-Core Processor (4 logical cores) | 16 | 3 | 11 | 2 | 0 | 2359232 | 13 | 0 | null | false |
| sefer_rm1 | Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz (4 logical cores) | 16 | 3 | 11 | 2 | 0 | 2359232 | 13 | 0 | 1 | true |
| mi | AMD EPYC 9V74 80-Core Processor (4 logical cores) | None | None | None | None | None | None | None | None | null | false |

### realloc_x2_cold - descriptive medians over 5 reps (one host per cell, never pooled across cells)

| arm | ns_per_op median | peak_rss median (bytes) | faults median |
|---|---|---|---|
| sefer | 79225.944 | 5558272 | 1286 |
| sefer_rm1 | 56417.611 | 7647232 | 775 |
| mi | 47365.556 | 21819392 | 179 |

## realloc_x2_warm - deterministic realloc counters (identical across all 5 reps per cell; descriptive medians only for ns_per_op / peak_rss / faults, same host per cell)

| arm | host | realloc_calls | realloc_inplace | realloc_move_dest_small | realloc_move_dest_large_realloc_move | realloc_move_dest_large_alloc | realloc_move_bytes | realloc_move_origin_realloc_move | realloc_move_origin_alloc | advice_attempts | advice_applicable |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| sefer | Intel(R) Xeon(R) 6975P-C (4 logical cores) | 16 | 3 | 11 | 2 | 0 | 2359232 | 13 | 0 | null | false |
| sefer_rm1 | Intel(R) Xeon(R) 6975P-C (4 logical cores) | 16 | 3 | 11 | 2 | 0 | 2359232 | 13 | 0 | 1 | true |
| mi | Intel(R) Xeon(R) 6975P-C (4 logical cores) | None | None | None | None | None | None | None | None | null | false |

### realloc_x2_warm - descriptive medians over 5 reps (one host per cell, never pooled across cells)

| arm | ns_per_op median | peak_rss median (bytes) | faults median |
|---|---|---|---|
| sefer | 49597.611 | 5554176 | 1293 |
| sefer_rm1 | 40239.111 | 7655424 | 779 |
| mi | 39768.611 | 21823488 | 179 |

## realloc_x1p25 - deterministic realloc counters (identical across all 5 reps per cell; descriptive medians only for ns_per_op / peak_rss / faults, same host per cell)

| arm | host | realloc_calls | realloc_inplace | realloc_move_dest_small | realloc_move_dest_large_realloc_move | realloc_move_dest_large_alloc | realloc_move_bytes | realloc_move_origin_realloc_move | realloc_move_origin_alloc | advice_attempts | advice_applicable |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| sefer | Intel(R) Xeon(R) 6975P-C (4 logical cores) | 32 | 0 | 32 | 0 | 0 | 384352 | 32 | 0 | null | false |
| sefer_rm1 | AMD EPYC 9V45 96-Core Processor (4 logical cores) | 32 | 0 | 32 | 0 | 0 | 384352 | 32 | 0 | 0 | false |
| mi | AMD EPYC 9V45 96-Core Processor (4 logical cores) | None | None | None | None | None | None | None | None | null | false |

### realloc_x1p25 - descriptive medians over 5 reps (one host per cell, never pooled across cells)

| arm | ns_per_op median | peak_rss median (bytes) | faults median |
|---|---|---|---|
| sefer | 6303.794 | 3649536 | 332 |
| sefer_rm1 | 6421.735 | 3641344 | 331 |
| mi | 8598.706 | 9248768 | 174 |

## Geometry replay (independent, from p337_geometric_sizes)

- x2 chain: 16 steps, sizes (new) 128..4194304 B (endpoint 4194304 B)
- x1.25 chain: 32 steps, endpoint 96256 B (never reaches the 1 MiB target inside the 32-step cap)
- x1.25: all 32 steps move (no in-place), old-size (min(old,new)) sum = 384352 B (= 384,352), matching realloc_move_bytes in every x1p25 cell
- x2: replayed sum of min(old,new) over all 16 steps = 4194240 B; moved-copy sum (realloc_move_bytes) = 2359232 B; the three in-place steps (1-based) [13, 14, 15] have old sizes [262144, 524288, 1048576] summing 1835008 B = 4194240 - 2359232; the old sizes omitted from the moved sum are exactly those three steps

<!-- END GENERATED P366 TABLES -->
