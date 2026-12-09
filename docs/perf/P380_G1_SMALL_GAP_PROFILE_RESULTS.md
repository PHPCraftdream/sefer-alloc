# P380 — G1 small-size gap: profile, disassembly and paired-time results (measurement only)

Commit class: `bench` — this report adds measurements and slot corrections; no shipping, default or feature code changed.
Companion: `docs/perf/P380_G1_SMALL_GAP_PROFILE_RESULTS_summary.csv`; tables below are the verbatim output of
`docs/perf/p380/p380_results_digest.py` run on the committed raw data (nothing is typed by hand).
Study design and parity criteria: `docs/perf/P380_G1_SMALL_GAP_PARITY_STUDY.md`. Earlier lever ranking: `docs/perf/P372_G1_SMALL_LEVERS_RANKING.md`.

## 0. Identity of what was measured

- Source: `main` at `d2ee8f7eede006decb593877cf8b70db65aacf37` (PR 460 merge). The measured trees differ from it only in the workflow file
  `.github/workflows/g1-leafpool-paired.yml`, which carried the slot (`docs/perf/p380/p380_paired_slot.yml`, `docs/perf/p380/p380_profile_slot.yml`).
- Runs: paired `48270464109` (timed build `production internals`, 8 paired repetitions per scenario; separate diagnostic build
  `production internals bench-internals` for the counters), profile `48274767299` (fp build for `perf record -e cpu-clock`, plain build for Callgrind).
  Two earlier profile runs (`48270417069`, `48272492458`) failed on slot defects, listed in section 5; their data is not used.
- Host: GitHub-hosted runner, AMD EPYC 9V74 (4 logical cores), Linux 7.0 azure kernel, THP `madvise`, rustc 1.100.1 (`machine.txt` in each results folder).
  One CPU model only. Binary hashes are in `sha256.txt` of each folder.
- Entry point under test: the `g1_wild_judge` example's `sefer` arm, which drives the real `SeferAlloc` (`#[global_allocator]` path through the judge's `a_alloc`/`a_dealloc`), against its `mi` arm (mimalloc).
  The allocator code is inlined into the judge functions, so symbol-level tables separate it from the harness only where stated.
- Regime: default configuration of both arms; scale 1 for timing and perf, scale 0.125 for Callgrind.

## 1. Findings

1. **Parity (upper bound of the paired 95% interval <= 1.1) is not met in any of the six scenarios on this host** (T1).
2. **The instruction count explains the gap only in `grow64` and `growmix`** (T2: Ir ratio 1.442 against time ratio 1.215, and 1.139 against 1.132).
   In `regrow`, `wild`, `phase` and `large_dense` the Ir ratio is 0.909-1.031 while the time ratio is 1.123-2.970, so there the gap is time per instruction
   (memory system and kernel), not extra instructions. This is consistent with the earlier conclusion that Ir is not time (P335/P336).
3. **The bank hit rate is not the lever** (T3). Where the bank probe is used the hit rate is 0.9196-1.0000; in `grow64` the magazine flush never reaches the
   bank (0 probes in 2,095,086 flush lookups), so improving the bank cannot help the largest instruction gap.
4. **`grow64`: the allocator-side instruction count is 2.025 times mimalloc's** (T5; the three harness functions differ by at most 7 Ir between the arms).
   Three slow-path functions — `find_segment_with_free_impl`, `flush_class_internal`, `try_carve_batch` — hold 181,141,850 Ir, which is 45.5% of sefer's
   allocator-side Ir (denominator 398,411,701). The inlined fast path in `a_alloc`/`a_dealloc` is the rest. Whole-function removal of the three is not a
   possible lever (the work must still happen); the measured gap is 201,705,910 Ir (398,411,701 - 196,705,791). The P372 conclusion stands: no single
   function-level lever closes the gap. The call counts (T7, from the `calls=` records of the raw Callgrind output) separate frequency from cost: in `grow64` sefer enters the refill path
   (`find_segment_with_free_impl`, `try_carve_batch`) 31.2-31.3 times per 1000 operations and `flush_class_internal` 62.3 times, while mimalloc enters its page-queue slow path 7.8 times;
   in `growmix` and `regrow` sefer enters its slow path LESS often than mimalloc (31.3 against 116.3 and 22.6 against 81.9 per 1000 operations) and the cost per entry is what remains
   (594 and 532 Ir per call for the two refill functions and 708 Ir per call for the flush in `growmix`). So `grow64` is a frequency gap (a larger batch per entry is the lever) and
   `growmix` and `regrow` are per-entry-cost gaps (cheaper entries are the lever); `wild` and `phase` enter the slow path about once per 1000 operations or less, so it is not their cost.
5. **`large_dense` confirms the page-fault mechanism behind blocker #363** (T4): sefer's whole-process samples are 3.31 times mi's (2294/693), its page-fault samples 4.38 times (1266/289) and
   its page-zeroing samples 1.67 times (450/270), while the instruction count is lower than mi's (T2, 0.909). The extra cost is kernel work for pages that mi keeps mapped and reuses.
6. **`wild`**: the free-path lanes `lane_second_chance` (T6: 9.5% of the cell's top-8 user period) and `lane_bank_chance` (6.0%, in the hot-address summaries under `results/profile/hotaddr/`) appear among sefer's top user symbols with no
   counterpart in mi; the Ir ratio is only 1.031 against a time ratio of 1.308. Hypothesis, not established: these lanes are latency-bound (cache misses, branch mispredictions).
7. **Slot defects found and fixed** (section 5).

## 2. Tables (generated)

### T1. Paired time, sefer / mi (slot p380_paired_slot, 8 paired repetitions per scenario, one hosted Linux runner)

| scenario | sefer ns/op | mi ns/op | ratio sefer/mi | 95% interval (t, df=7) | upper bound <= 1.1 |
|---|---:|---:|---:|---|---|
| grow64 | 11.6 | 9.6 | 1.2151 | [1.1900; 1.2409] | no |
| growmix | 72.1 | 63.7 | 1.1317 | [1.0581; 1.2105] | no |
| regrow | 71.9 | 61.3 | 1.1745 | [1.1347; 1.2156] | no |
| wild | 18.4 | 14.1 | 1.3080 | [1.2879; 1.3283] | no |
| phase | 14.7 | 13.1 | 1.1233 | [1.1095; 1.1373] | no |
| large_dense | 45579.7 | 15348.5 | 2.9696 | [2.8963; 3.0448] | no |

### T2. Instruction count (Callgrind, plain build, scale 0.125, one run per cell) against the time ratio

| scenario | Ir sefer | Ir mi | Ir ratio (numerator: sefer Ir, denominator: mi Ir) | time ratio (T1) | gap explained by instructions |
|---|---:|---:|---:|---:|---|
| grow64 | 658,464,127 | 456,758,224 | 1.442 | 1.215 | yes |
| growmix | 99,203,483 | 87,074,099 | 1.139 | 1.132 | yes |
| regrow | 56,484,287 | 58,660,901 | 0.963 | 1.175 | no (time ratio exceeds Ir ratio by more than 0.05) |
| wild | 35,233,994 | 34,159,431 | 1.031 | 1.308 | no (time ratio exceeds Ir ratio by more than 0.05) |
| phase | 861,983,614 | 863,999,360 | 0.998 | 1.123 | no (time ratio exceeds Ir ratio by more than 0.05) |
| large_dense | 7,017,837 | 7,722,437 | 0.909 | 2.970 | no (time ratio exceeds Ir ratio by more than 0.05) |

### T3. Bank lookup on the magazine-flush path (bench-internals diagnostic pass, per-thread window, reps 1..4)

| scenario | flush canonical calls | bank probes (min..max over reps) | probes / calls | bank hit rate (hits / probes) |
|---|---:|---|---:|---|
| grow64 | 2,095,086 | 0..0 | 0.000 | n/a (0 probes) |
| growmix | 1,450,899 | 1,287,218..1,288,259 | 0.888 | 0.9196..0.9423 |
| regrow | 151,472 | 12..12 | 0.000 | 1.0000..1.0000 |
| wild | 7,609 | 1,934..1,934 | 0.254 | 1.0000..1.0000 |
| phase | 94,153 | 37,697..38,236 | 0.406 | 0.9991..0.9991 |
| large_dense | 557 | 93..93 | 0.167 | 1.0000..1.0000 |

### T4. Sampled share by place (perf cpu-clock, fp build, whole process incl. setup and read-out; reps 1+2 summed)

| scenario | samples sefer | samples mi | page-fault share sefer | page-fault share mi | page-zeroing samples sefer | page-zeroing samples mi |
|---|---:|---:|---:|---:|---:|---:|
| grow64 | 1703 | 1384 | 364/1703 = 21.4% | 331/1384 = 23.9% | 169 | 176 |
| growmix | 933 | 751 | 260/933 = 27.9% | 204/751 = 27.2% | 195 | 162 |
| regrow | 685 | 588 | 121/685 = 17.7% | 127/588 = 21.6% | 77 | 89 |
| wild | 782 | 533 | 73/782 = 9.3% | 73/533 = 13.7% | 17 | 64 |
| phase | 2375 | 1920 | 88/2375 = 3.7% | 85/1920 = 4.4% | 47 | 78 |
| large_dense | 2294 | 693 | 1266/2294 = 55.2% | 289/693 = 41.7% | 450 | 270 |

### T5. grow64 Callgrind self Ir by function (sefer against mi; judge Run::alloc / Run::free / run_main are identical in both arms)

sefer: total 658,464,127

| self Ir | share of total | function |
|---:|---:|---|
| 119,537,664 | 18.15% | `judge Run::alloc` |
| 102,760,448 | 15.61% | `judge Run::free` |
| 87,296,351 | 13.26% | `judge a_dealloc` |
| 86,023,128 | 13.06% | `AllocCore::find_segment_with_free_impl` |
| 70,647,816 | 10.73% | `judge a_alloc` |
| 50,520,114 | 7.67% | `AllocCore::flush_class_internal` |
| 44,598,608 | 6.77% | `AllocCore::try_carve_batch` |
| 37,754,314 | 5.73% | `judge run_main` |
| 11,444,762 | 1.74% | `HeapCore::free_magazine_full` |

mi: total 456,758,224

| self Ir | share of total | function |
|---:|---:|---|
| 119,537,664 | 26.17% | `judge Run::alloc` |
| 102,760,448 | 22.50% | `judge Run::free` |
| 46,071,742 | 10.09% | `mi_theap_malloc_aligned` |
| 44,066,835 | 9.65% | `mi_free` |
| 37,754,321 | 8.27% | `judge run_main` |
| 25,165,824 | 5.51% | `_mi_page_malloc_zero` |
| 23,068,672 | 5.05% | `judge a_alloc` |
| 14,680,064 | 3.21% | `judge a_dealloc` |
| 12,582,912 | 2.75% | `mi_malloc_aligned` |

Allocator-side Ir in grow64 (total minus the three harness functions: sefer 260,052,426, mi 260,052,433): sefer 398,411,701, mi 196,705,791, ratio sefer/mi 2.025.

### T6. Hot user symbols by sampled period (address-resolved from perf report -D; top 5 per cell, share of the cell's top-8 user period)

- grow64-sefer: 22.4% `judge a_dealloc`; 20.0% `judge Run::alloc`; 16.4% `judge a_alloc`; 12.4% `judge Run::free`; 10.0% `AllocCore::find_segment_with_free_impl`
- grow64-mi: 22.2% `mi_free`; 15.8% `judge Run::free`; 14.8% `judge Run::alloc`; 9.2% `_mi_page_malloc_zero`; 8.9% `judge run_main`
- growmix-sefer: 57.5% `judge Run::free`; 14.0% `judge run_main`; 9.3% `judge Run::alloc`; 7.1% `judge a_alloc`; 5.6% `AllocCore::flush_class_internal`
- growmix-mi: 51.9% `judge Run::free`; 20.7% `judge run_main`; 7.0% `_mi_page_malloc_zero`; 4.6% `mi_theap_malloc_aligned`; 4.6% `judge Run::alloc`
- regrow-sefer: 40.9% `judge Run::free`; 31.2% `AllocCore::try_drain_freelist_batch`; 10.3% `judge Run::alloc`; 6.5% `judge run_main`; 5.2% `judge a_alloc`
- regrow-mi: 45.5% `judge Run::free`; 35.0% `_mi_page_malloc_zero`; 6.0% `judge run_main`; 3.3% `mi_theap_collect_ex`; 2.7% `judge Run::alloc`
- wild-sefer: 26.1% `judge Run::alloc`; 17.9% `judge a_alloc`; 14.7% `judge scenarios::burst`; 11.2% `judge Run::free`; 9.5% `dealloc_fast::lane_second_chance`
- wild-mi: 22.2% `judge scenarios::burst`; 18.5% `_mi_page_malloc_zero`; 11.4% `judge Run::free`; 11.4% `judge Run::alloc`; 10.5% `judge run_main`
- phase-sefer: 27.7% `judge Run::alloc`; 18.3% `judge a_alloc`; 16.4% `judge Run::free`; 15.7% `judge scenarios::burst`; 11.2% `judge a_dealloc`
- phase-mi: 23.1% `_mi_page_malloc_zero`; 22.9% `judge scenarios::burst`; 15.5% `judge Run::free`; 10.9% `judge Run::alloc`; 8.4% `mi_free`
- large_dense-sefer: 96.0% `judge run_main`; 0.7% `judge Run::free`; 0.7% `<sefer_segment::segment::segment_route::directory::route_directory::Shard>::locate`; 0.7% `<sefer_segment::segment::segment_route::directory::route_directory::RouteDirectory>::register_route`; 0.4% `judge Run::alloc`
- large_dense-mi: 96.1% `judge run_main`; 1.1% `judge Run::free`; 0.6% `mi_bitmap_setN`; 0.3% `mi_bchunk_try_find_and_clearNC`; 0.3% `mi_bbitmap_try_find_and_clearNX`

### T7. Slow-path entries per 1000 operations (Callgrind `calls=` records; one op = one alloc or one free) and self Ir per call

| scenario | ops | find_segment_with_free_impl calls (per 1000 ops; self Ir per call) | try_carve_batch calls (per 1000 ops; Ir per call) | flush_class_internal calls (per 1000 ops; Ir per call) | refill_magazine_miss calls | mi page-queue slow path calls (per 1000 ops) |
|---|---:|---|---|---|---:|---:|
| grow64 | 4,194,304 | 131,072 (31.2; 656 Ir/call) | 131,106 (31.3; 340 Ir/call) | 261,111 (62.3; 193 Ir/call) | 131,072 | 32,801 (7.8) |
| growmix | 365,020 | 11,420 (31.3; 594 Ir/call) | 11,493 (31.5; 532 Ir/call) | 22,504 (61.7; 708 Ir/call) | 11,420 | 42,442 (116.3) |
| regrow | 274,218 | 6,211 (22.6; 463 Ir/call) | 5,794 (21.1; 531 Ir/call) | 16,179 (59.0; 206 Ir/call) | 8,575 | 22,448 (81.9) |
| wild | 187,461 | 227 (1.2; Ir/call n/a (outside the top-function table)) | 208 (1.1; Ir/call n/a (outside the top-function table)) | 261 (1.4; Ir/call n/a (outside the top-function table)) | 5,888 | 270 (1.4) |
| phase | 5,738,717 | 2,756 (0.5; Ir/call n/a (outside the top-function table)) | 2,721 (0.5; Ir/call n/a (outside the top-function table)) | 5,554 (1.0; 215 Ir/call) | 168,783 | 13,173 (2.3) |
| large_dense | 1,316 | 30 (22.8; Ir/call n/a (outside the top-function table)) | 25 (19.0; Ir/call n/a (outside the top-function table)) | 66 (50.2; Ir/call n/a (outside the top-function table)) | 66 | 41 (31.2) |


## 3. What these data cannot support

- **No causal attribution for the time gaps of `regrow`, `wild` and `phase`.** The hosted runner exposed only the software clock event (the slot's `cpu-clock` fallback was used,
  `sampling: yes` in `machine.txt`), so cache-miss, TLB and branch-miss counters were not available; the statement "time per instruction, not instructions" rests on T1 against T2 only.
- **Perf samples are whole-process.** They include setup, the read-out after the timed region and kernel work outside it, so sample ratios are not time ratios
  (for example `wild`: T4 samples against T1). T4 and T6 localize cost; they do not measure the timed region.
- **Small samples.** Callgrind is one run per cell at scale 0.125; perf has two runs per cell (hundreds to about two thousand samples per cell); the paired timing has n = 8 per scenario on one host and one CPU model.
- **Allocator code is inlined into the judge functions** (`a_alloc`, `a_dealloc`); symbol shares in T6 therefore mix harness and allocator code and are used only for the named slow-path and lane symbols.
- **Disassembly.** 190 address-resolved listings (artifact `objdump/`, not committed: 13 MiB) show that the hot sefer symbols are mostly straight-line code with few calls; inside the non-harness hot symbols of
  `grow64` and `growmix` the call sites are the cold helpers `drain_segment_side*`, `maybe_materialize_*`, `process_ingress` and `release_or_pool_em*` (each at most eight sites).
  The listings of `a_alloc` and `a_dealloc` (the judge's dispatch with the inlined sefer fast path) contain no direct `call` to a sefer function; the calls they do contain are indirect (`call *...(%rip)` through the GOT, the dispatch to the other arms'
  allocators), and the only direct calls in the judge's `Run::alloc` and `Run::free` are the harness's clock reads. (Correction of the first version of this paragraph, which said the listings had no `call` instruction at all: that scan counted direct calls only.)
  No small hot sefer helper left as an out-of-line call was found on the fast path, so no inlining lever is supported by this data.

## 4. Next measurements (what would change a decision)

1. **Done in this report (T7): slow-path call counts and cost per call.** The next step for `grow64` is a bounded study of serving more operations per slow-path entry (the refill and flush batch
   sizes are fixed at 16 allocations and 8 frees per entry in this cell); read the earlier NO-GO results first, because they bound the useful batch size (the flush-size sweep recorded in the
   repository history as a NO-GO, and P335/P336 for the carve-first refill). For `growmix` and `regrow` the next step is the cost per entry (about 600 and 500 Ir for the two refill functions).
2. **Hardware counters on a host with a PMU** (cache, TLB, branch events) for `regrow`, `wild`, `phase`: the only way to test the latency-bound hypothesis. Hosted runners did not provide them.
3. **`large_dense`**: handled by the dense-Large retention work (blocker #363); T4 is its baseline.

## 5. Slot corrections made in this change

`docs/perf/p380/p380_profile_slot.yml` failed twice before producing the data used here:

1. Flamegraph rendering called `inferno-flamegraph -o`, which that tool does not accept (it writes to stdout); the later disassembly step then failed only because it ran without the report dumps.
2. The address resolver's `PERF_RECORD_MMAP2` pattern did not allow the `<build-id>` field, so no mapping of the sampled binary was found, and its fail-closed format gate counted records only at the start of a line
   (`perf report -D` prefixes each record with a timestamp), so the gate never fired and the failure looked like "nothing resolvable". Both are fixed; the fixed parser was run on the earlier run's dumps before the final run and
   resolved all 24 runs with 0 unmatched addresses.

## 6. Reproduction and retained evidence

- Re-run: copy `docs/perf/p380/p380_paired_slot.yml` or `docs/perf/p380/p380_profile_slot.yml` over `.github/workflows/g1-leafpool-paired.yml` on a throwaway branch of the commit in section 0 and start it with a manual `workflow_dispatch`.
- Derivation: `python3 docs/perf/p380/p380_results_digest.py --paired <paired artifact dir> --profile <profile artifact dir> --out-csv <csv> --out-md <md> --base-sha <sha> --paired-run <id> --profile-run <id>`.
- Committed: `docs/perf/p380/results/paired/` (raw and diagnostic JSON lines gzip, in-slot summary, machine, hashes), `docs/perf/p380/results/profile/` (in-slot summary, machine, hashes, 18 flamegraph SVGs gzip, 24 hot-address summaries).
- Not committed (over the 2 MiB policy ceiling or not cited): the 24 `perf.data` files, the folded stacks, the Callgrind outputs and the 190 disassembly listings stay in the GitHub artifacts of runs `48274767299` (retention 90 days); the summary CSV and the hashes above are the reproducible surface.
