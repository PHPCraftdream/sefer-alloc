# P282 — `small-pool-adaptive` in `production`: the iai-callgrind perf-gate

`perf(runtime)` gate report — `production` now includes `small-pool-adaptive` (adaptive retention
of empty Small segments, ceiling 64 segments / 256 MiB, baseline pool unchanged at 4 segments /
16 MiB; task #282, PR 378). Wall-clock evidence for the change is the paired RP2 judge
(`docs/perf/P281_RP2_OWNER_PHASE_FIRST_MEASUREMENT.md`) and the earlier paired measurement
(`docs/perf/P222_PAIRED_RESULT.md`); this report is only the instruction-count gate.

## 0. Verdict

1. **The perf-gate is green in both rows on the final sources** (round 4, run 47165293332, head
   `7978aec9`; round 3 on the closed PR 378 branch, same code trees, gives identical numbers): 106
   benches, none over the +10 % Ir limit, largest increase 1.88 % (thin-LTO) and 1.36 % (no-LTO),
   both on 4 MiB large-cache benches.
2. **It was red twice before, for two different reasons, and both are fixed in this PR** (§2): the
   adaptive decay hook had lost the "nothing pooled, no clock read" fast exit that the cold edges
   rely on (round 1: six benches over the limit), and `decomp_full_cycle_8x` pre-fills a pool whose
   admission cap is no longer the baseline cap (round 2: one bench over the limit, +15.2 % / +13.7 %).
3. **The timed hot operation is unchanged**: the magazine hit costs the same Ir as before (change of
   the one operation 0, §3). What remains is a heap-creation constant of +54 Ir (no-LTO) or +105 to
   +129 Ir (thin-LTO) on the benches that create a heap, and +24 to +26 Ir on the one large-cache hit.
4. **Not refreshed here:** the README wall-clock table (`npm run bench:table`) and
   `docs/perf/IAI_BASELINE.md`. A local run is not allowed by the repository rule and no CI job
   renders either; the gate above compares each head against `main` built in the same job, which is
   the comparison that matters for this change.

## 1. What was measured

`benches/perf_gate_iai.rs` through the CI workflow `perf-gate` (manual dispatch on the PR branch):
106 iai-callgrind benches, the head built and run against a `main` baseline saved in the same job,
two rows — thin-LTO and no-LTO with user-default codegen — features `production bench-internals
internals`. The statistic is the `Instructions` line `head|baseline` that iai-callgrind prints; the
gate limit is +10 % Ir. Ir is deterministic, so there is one sample per bench and row. The raw job
logs are `docs/perf/p282/round{1,2,3,4}_{thin,nolto}.log.gz`; every table below is printed by
`docs/perf/p282/iai_gate_report.mjs` from them, and `P282_ADAPTIVE_POOL_PRODUCTION_IAI_GATE_summary.csv`
holds every bench of every round and row.

| round | run | head | what it contained |
|---|---|---|---|
| 1 | 47153360160 | `ac7b6227` | `production` + `small-pool-adaptive`, main merged, pinned test counts fixed |
| 2 | 47158359211 | `50b521ab` | + the fast early-exit of the decay hook |
| 3 | 47160489398 | `8e63cec5` | + `decomp_full_cycle_8x` pre-fills by the effective admission cap |
| 4 | 47165293332 | `7978aec9` | the same sources as round 3, rebuilt as four commits with valid subjects on a clean branch |

Rounds 1–3 ran on the branch of PR 378, which was closed in favour of this PR: the commit-prefix
lint (R30-12) rejects the subject of one of its commits (`fix(perf):` on a change that touches only
examples and tests), and a pushed history cannot be rewritten without a force-push. This PR carries
the same sources as `32b9386e`, `c4e20759`, `b42a16e1` and `7978aec9`; the code trees are identical
(`git diff 8e63cec5 7978aec9 -- crates src Cargo.toml tests examples` is empty; only the comment of the
bench header differs, condensed to keep `benches/perf_gate_iai.rs` at its structure-limits baseline of
3698 lines), which is what round 4 confirms. Commit ids in §2 are given as `PR 378 branch / this PR`.

## 2. The three rounds

| round | run | head | row | benches | changed | over +10 % | largest increase | lowest change |
|---|---|---|---|---|---|---|---|---|
| 1 | 47153360160 | `ac7b6227` | thin-LTO | 106 | 75 | 6 | decomp_full_cycle_8x 15.69 % | growth16_4n -0.04 % |
| 1 | 47153360160 | `ac7b6227` | no-LTO | 106 | 75 | 4 | decomp_full_cycle_8x 14.92 % | growth16_2n 0.00 % |
| 2 | 47158359211 | `50b521ab` | thin-LTO | 106 | 75 | 1 | decomp_full_cycle_8x 15.21 % | growth16_4n -0.04 % |
| 2 | 47158359211 | `50b521ab` | no-LTO | 106 | 75 | 1 | decomp_full_cycle_8x 13.69 % | growth16_2n 0.00 % |
| 3 | 47160489398 | `8e63cec5` | thin-LTO | 106 | 75 | 0 | large_cache_payload_prefill_only_4mib 1.88 % | decomp_full_cycle_8x -5.63 % |
| 3 | 47160489398 | `8e63cec5` | no-LTO | 106 | 75 | 0 | large_cache_hit_only_4mib 1.36 % | decomp_full_cycle_8x -7.42 % |
| 4 | 47165293332 | `7978aec9` | thin-LTO | 106 | 75 | 0 | large_cache_payload_prefill_only_4mib 1.88 % | decomp_full_cycle_8x -5.63 % |
| 4 | 47165293332 | `7978aec9` | no-LTO | 106 | 75 | 0 | large_cache_hit_only_4mib 1.36 % | decomp_full_cycle_8x -7.42 % |

Rows are the two gate jobs; "changed" counts benches whose Ir differs from the baseline at all
(75 of 106 in every round and row — almost all of them by a constant of a few dozen to a few
hundred Ir). The lowest-change column shows the smallest value, not a decrease, where nothing fell.

### 2.1 Round 1: the decay hook lost its fast exit

Benches over the +10 % Ir limit, per round and row (Ir main → Ir head):

| round | row | bench | main | head | delta | delta % |
|---|---|---|---|---|---|---|
| 1 | thin-LTO | large_cache_prefill_only_4mib | 17938 | 20217 | +2279 | 12.70 % |
| 1 | thin-LTO | large_cache_hit_only_4mib | 19375 | 21915 | +2540 | 13.11 % |
| 1 | thin-LTO | large_cache_payload_prefill_only_4mib | 17998 | 20301 | +2303 | 12.80 % |
| 1 | thin-LTO | large_cache_payload_hit_only_4mib | 18017 | 20296 | +2279 | 12.65 % |
| 1 | thin-LTO | large_cache_free_slot_search_cycle_only | 37938 | 42336 | +4398 | 11.59 % |
| 1 | thin-LTO | decomp_full_cycle_8x | 32332 | 37406 | +5074 | 15.69 % |
| 1 | no-LTO | large_cache_prefill_only_4mib | 18345 | 20860 | +2515 | 13.71 % |
| 1 | no-LTO | large_cache_hit_only_4mib | 19868 | 22680 | +2812 | 14.15 % |
| 1 | no-LTO | large_cache_free_slot_search_cycle_only | 39967 | 44858 | +4891 | 12.24 % |
| 1 | no-LTO | decomp_full_cycle_8x | 35094 | 40329 | +5235 | 14.92 % |
| 2 | thin-LTO | decomp_full_cycle_8x | 32332 | 37249 | +4917 | 15.21 % |
| 2 | no-LTO | decomp_full_cycle_8x | 35094 | 39898 | +4804 | 13.69 % |

Six benches in the thin-LTO row and four in the no-LTO row crossed the limit: the 4 MiB large-cache
benches, the free-slot search and `decomp_full_cycle_8x`. The large-cache benches allocate and free
4 MiB Large segments, and every Large alloc, free and reclaim edge calls `maybe_decay_small_pool`.
That hook has a documented contract of one branch when nothing is pooled (comment in `reserve.rs`),
and the adaptive variant had lost it: with an empty pool it still read the monotonic clock on every
call. The pair table of §3 shows its price in round 1: one extra large-cache hit cost +261 Ir
thin-LTO. Commit `50b521ab` / `b42a16e1` restores the early exit (nothing pooled and the target at its floor: return, timer
disarmed so the first pooled admission primes it) and skips the live-Small scan once the target
equals the ceiling. Round 2 confirms it: the large-cache benches fell from +11.6…14.2 % to
+0.6…1.9 %. The hot benches' set-up constant did not move between round 1 and round 4 (§3), so the
clock was not its source.

### 2.2 Round 2: `decomp_full_cycle_8x` pre-fills the wrong pool

Only `decomp_full_cycle_8x` stayed over the limit (rows above, round 2: +4917 Ir thin-LTO, +4804 Ir
no-LTO). The bench pre-fills the empty-segment pool with `dbg_pool_cap() + 2` isolated reserve+release
cycles so that "releases take the release path". Under the adaptive pool the admission cap of such
cycles is the adaptive target, which stays at its floor of one segment (no other Small segment is
live), not the baseline cap of 4. With the baseline-cap pre-fill the bench took the OS release path
on about 13 of its 14 cycles instead of 10, and each release path costs a segment recycle, a route
deregistration and an unmap: the extra Ir are about four more segment releases, not per-cycle
overhead of the pool bookkeeping. Commit `8e63cec5` / `7978aec9` pre-fills by the effective cap
(`dbg_adaptive_pool_ceiling().min(1)` under `small-pool-adaptive` + `internals`, the baseline cap
otherwise), the bench's stated premise. The bench is a change to the measurement, not to the
allocator, and is disclosed as such; the round-3 value is below the baseline because the pre-fill is
now shorter (3 cycles instead of 6) while the timed 8 cycles are unchanged.

## 3. Final state (round 4; round 3 is identical)

Final round (4): `decomp_full_cycle_8x` and the four benches that moved most in absolute Ir (main → head):

| bench | thin-LTO main | thin-LTO head | delta | no-LTO main | no-LTO head | delta |
|---|---|---|---|---|---|---|
| decomp_full_cycle_8x | 32332 | 30512 | -1820 | 35094 | 32489 | -2605 |
| growth16_4n | 19996395 | 19988298 | -8097 | 20206828 | 20215079 | +8251 |
| large_cache_eviction_hit_only_41x4mib | 269240 | 271608 | +2368 | 288567 | 290589 | +2022 |
| large_cache_eviction_prefill_only_41x4mib | 158162 | 159374 | +1212 | 169000 | 170038 | +1038 |
| large_cache_free_slot_search_cycle_only | 37938 | 38491 | +553 | 39967 | 40405 | +438 |

Set-up constant versus timed operation. In each pair the second arm is the first plus one terminal operation, so the difference of the two heads minus the difference of the two baselines is the change of that one operation:

| round | pair | row | prefill-only delta | hit-only delta | change of the one operation |
|---|---|---|---|---|---|
| 1 | alloc_magazine_prefill_only_16b / alloc_magazine_hit_only_16b | thin-LTO | +105 | +105 | +0 |
| 1 | alloc_magazine_prefill_only_16b / alloc_magazine_hit_only_16b | no-LTO | +54 | +54 | +0 |
| 1 | alloc_zeroed_magazine_prefill_only_16b / alloc_zeroed_magazine_hit_only_16b | thin-LTO | +129 | +105 | -24 |
| 1 | alloc_zeroed_magazine_prefill_only_16b / alloc_zeroed_magazine_hit_only_16b | no-LTO | +54 | +54 | +0 |
| 1 | large_cache_prefill_only_4mib / large_cache_hit_only_4mib | thin-LTO | +2279 | +2540 | +261 |
| 1 | large_cache_prefill_only_4mib / large_cache_hit_only_4mib | no-LTO | +2515 | +2812 | +297 |
| 2 | alloc_magazine_prefill_only_16b / alloc_magazine_hit_only_16b | thin-LTO | +105 | +105 | +0 |
| 2 | alloc_magazine_prefill_only_16b / alloc_magazine_hit_only_16b | no-LTO | +54 | +54 | +0 |
| 2 | alloc_zeroed_magazine_prefill_only_16b / alloc_zeroed_magazine_hit_only_16b | thin-LTO | +129 | +105 | -24 |
| 2 | alloc_zeroed_magazine_prefill_only_16b / alloc_zeroed_magazine_hit_only_16b | no-LTO | +54 | +54 | +0 |
| 2 | large_cache_prefill_only_4mib / large_cache_hit_only_4mib | thin-LTO | +314 | +340 | +26 |
| 2 | large_cache_prefill_only_4mib / large_cache_hit_only_4mib | no-LTO | +246 | +270 | +24 |
| 3 | alloc_magazine_prefill_only_16b / alloc_magazine_hit_only_16b | thin-LTO | +105 | +105 | +0 |
| 3 | alloc_magazine_prefill_only_16b / alloc_magazine_hit_only_16b | no-LTO | +54 | +54 | +0 |
| 3 | alloc_zeroed_magazine_prefill_only_16b / alloc_zeroed_magazine_hit_only_16b | thin-LTO | +129 | +105 | -24 |
| 3 | alloc_zeroed_magazine_prefill_only_16b / alloc_zeroed_magazine_hit_only_16b | no-LTO | +54 | +54 | +0 |
| 3 | large_cache_prefill_only_4mib / large_cache_hit_only_4mib | thin-LTO | +314 | +340 | +26 |
| 3 | large_cache_prefill_only_4mib / large_cache_hit_only_4mib | no-LTO | +246 | +270 | +24 |
| 4 | alloc_magazine_prefill_only_16b / alloc_magazine_hit_only_16b | thin-LTO | +105 | +105 | +0 |
| 4 | alloc_magazine_prefill_only_16b / alloc_magazine_hit_only_16b | no-LTO | +54 | +54 | +0 |
| 4 | alloc_zeroed_magazine_prefill_only_16b / alloc_zeroed_magazine_hit_only_16b | thin-LTO | +129 | +105 | -24 |
| 4 | alloc_zeroed_magazine_prefill_only_16b / alloc_zeroed_magazine_hit_only_16b | no-LTO | +54 | +54 | +0 |
| 4 | large_cache_prefill_only_4mib / large_cache_hit_only_4mib | thin-LTO | +314 | +340 | +26 |
| 4 | large_cache_prefill_only_4mib / large_cache_hit_only_4mib | no-LTO | +246 | +270 | +24 |

- **The hot operation is unchanged.** The magazine hit adds exactly 0 Ir to the operation in the
  no-LTO row and in the thin-LTO row of `alloc_magazine_*`; `alloc_zeroed_magazine_*` shows 0
  (no-LTO) and −24 (thin-LTO).
- **Heap-creation constant.** Every bench that creates a heap pays +54 Ir (no-LTO) or +105 to +129 Ir
  (thin-LTO) once. The only set-up code the feature adds is the resolution of the adaptive ceiling in
  `AllocCore::new_with_config` and the fields it initialises; this is attribution by reading the code,
  not a profile (the gate keeps no baseline profile). The constant is the same in the prefill-only and hit-only arms of a pair, which is why
  the difference of the pair is 0.
- **Cold edges.** The one 4 MiB large-cache hit costs +24 Ir (no-LTO) or +26 Ir (thin-LTO) more: the
  fast exit of the decay hook is not free (a load, a compare and one store), where the pre-change
  hook's empty-pool exit was a single branch. That is 1.4–1.9 % of the large-cache benches and
  accepted; a cheaper form (an inline fast path in front of a cold slow path) is possible if the
  cold edges ever matter.
- **Growth benches.** `growth16_4n` moves by −8097 / +8251 Ir of about 20 million (0.04 %), in
  opposite directions in the two rows: layout noise, not a trend.

## 4. Limits

- Ir is blind to kernel time and to cache and page-fault effects, which are what the adaptive pool
  changes; the wall-clock evidence is in `P281_…` and `P222_…`.
- One sample per bench and row (Ir is deterministic), on GitHub-hosted runners; the baseline is
  `main` (`2d9af78a`) in all four rounds.
- `bench:table` and `IAI_BASELINE.md` were not refreshed (§0 item 4).

## 5. Reproduce

```text
gh workflow run perf-gate --ref <branch>
node docs/perf/p282/iai_gate_report.mjs --csv docs/perf/P282_ADAPTIVE_POOL_PRODUCTION_IAI_GATE_summary.csv
```

The second command reads the six gzip job logs committed under `docs/perf/p282/`; a new dispatch
produces new logs to put in their place.
