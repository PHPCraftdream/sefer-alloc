# P313 — where the faults of 1 MiB `alloc_zeroed` fall, and the realloc chains in the same probe

`bench` — measurement only. This report changes no code, no default and no feature. It answers the open question of the two research notes (`docs/research/312_zeroed_1mib_faults_design.md`, `docs/research/310_large_realloc_copy_design.md`): P311 and P308 reported `wait4` totals for a whole process, so the faults of Sefer's `alloc_zeroed` 1 MiB cells (37632 and 21056 against 172 and 171) and of the realloc gate (1827 against 115) could not be assigned to a phase. The probe `examples/p313_fault_probe.rs` (PR 407) takes `getrusage` snapshots at the boundaries of setup, the timed region and teardown inside the process, and reads Sefer's counters outside the timed region.

## 0. Verdict

Time ratios Sefer / mimalloc, geometric mean of nine paired repetitions with a 95% interval (below 1 means Sefer is faster). One workflow run (`47629027749`) on one hosted machine, an Intel Xeon Platinum 8370C (4 logical cores), THP `madvise`, `production,alloc-stats,internals` build, 216 launches. **This is a different host type from P311 (AMD EPYC 9V74) and from the two P308 hosts; ratios of different hosts are not comparable, and the host changes the picture (item 1).**

1. **`alloc_zeroed` 1 MiB on this host: Sefer is 3.0% slower warm and 5.5% slower fresh.** warm 1.030 [1.007; 1.054], fresh 1.055 [1.043; 1.067]; on the AMD host of P311 the same cells were 0.859 [0.831; 0.888] and 1.139 [1.111; 1.169].
2. **The faults fall inside Sefer's timed region, and they are the first touch of the working set.** Timed-phase minor faults, Sefer / mimalloc: warm 16130 / 26, fresh 33783 / 75; setup: warm 326 / 37 (fresh: 0 / 0). The counts match the working set in 4 KiB pages (64 blocks of 256 pages is 16384 for warm, 128 blocks of 256 pages is 32768 for fresh), and Sefer's counters show that after the first blocks every operation was a large-cache hit followed by an explicit full zero pass (`large_cache_hits` and `large_zero_pass_calls` equal, 5121 warm and 4873 fresh). **Computed:** those figures. The reading that follows is **inferred**: a fresh block skips the zero pass, so its pages are first touched by the zero pass of the first cache hit, which is inside the timed region; later operations reuse resident pages.
3. **User CPU is equal; the difference is system CPU.** Timed user CPU Sefer / mimalloc, microseconds: warm 381616 / 387260, fresh 408406 / 414980 (both arms do one 1 MiB zero pass per operation). Timed system CPU: warm 24078 / 3626, fresh 51063.5 / 17624; mimalloc's warm setup phase additionally takes 8736 (Sefer 815). So mimalloc also pays for populating its working set, with a handful of faults, while Sefer pays 16130 or 33783 faults of 4 KiB each. **Not established:** why mimalloc's population needs so few faults (the likely candidate is transparent huge pages, one fault per 2 MiB, but the probe does not record huge-page residency); a follow-up should read `AnonHugePages` at the phase boundaries.
4. **The cost is one-time per page, so the P311 loss depends on run length.** The timed region of 5120 pairs contains the whole population of the working set once; the steady-state user CPU per operation is equal. A longer run would shrink the ratio toward the user-CPU ratio, and a short-lived working set of fresh blocks (the realistic case for a program that allocates a large calloc'd block once) pays the full population cost. This is a statement about the structure of the numbers, not a measured steady-state ratio.
5. **Realloc chains on this host: Sefer is faster or at par.** x2 to 4 MiB: cold 0.602 [0.577; 0.628], warm 1.042 [0.992; 1.095]; x1.25: cold 0.684 [0.528; 0.886], warm 0.653 [0.572; 0.747]. **The copied-realloc gaps of P308 (1.5 to 4.4 times slower, on an AMD EPYC 7763 and an Intel Xeon 6975P-C) do not reproduce here.** The probe differs from the gate in more than the host (one chain per process, only part of the gate's warm-up), so the data cannot say which factor accounts for it; the host is a candidate and the only one this run can name.
6. **The x1.25 cell is not a Large allocation.** Its capped chain (32 steps) ends at 96256 B, not at the 1 MiB of its historical name, so the P308 cell "x1.25 1 MiB" measured small-block reallocation; this is computed by the reducer from the chain definition and asserted, not typed.
7. **Not measured:** huge-page residency (see 3), the installed `#[global_allocator]` path, other hosts, and the oscillation and neighbour-pressure cells of the gate.

## 1. What was measured

Measurement branch `p313-measure-20261206` (workflow slot `g1-leafpool-paired.yml`, manual dispatch; head `0ebfa985d51cccc7a702f7b966660197734e10da`, a child of the probe commit that PR 407 merges; the workflow, driver and reducer as they ran are `docs/perf/p313/measurement_branch.patch`). One `--features production,alloc-stats,internals` release build, one binary for both arms (sha256 `34c04e36e225724d06dcf6831b7ac9bae82daa84bf5c3c65dd8f19284a615546`, `data/binary.sha256`); the arm is the first argument, the cell the second.

1. **Entry point under test.** `GlobalAlloc::alloc`, `alloc_zeroed`, `realloc` and `dealloc` called directly on a static `SeferAlloc` and a static `MiMalloc` (no `#[global_allocator]`), the shape of the P311 judge. The installed-allocator path calls the same trait methods; this report claims nothing about the wider path.
2. **Cells.** `z1m-warm` (64 live 1 MiB blocks, one replaced per operation), `z1m-fresh` (batches of 128 new 1 MiB blocks all live before any is freed), both 5120 pairs; `realloc-x2-4mib-copied` (64 B to 4 MiB by doubling, 16 steps) and `realloc-x1p25-1mib-copied` (64 B by x1.25 for at most 32 steps), the chain shapes and canary discipline of `examples/r34_23_realloc_direct_gate.rs`, each **cold** (a fresh process) and **warm** (after the untimed x2-to-1-MiB chain that the gate runs first; the gate's other two warm-up patterns are not reproduced). One process per launch, nine repetitions, four launches per repetition (odd: Sefer, mimalloc, mimalloc, Sefer; even: the reverse).
3. **Phases.** `getrusage(RUSAGE_SELF)` is read at the start, after setup, after the timed region and after teardown; the deltas of minor and major faults and user and system CPU are reported per phase, in whole microseconds. Sefer's `AllocStats` and realloc path counters are read before and after, outside the timed region; the mimalloc arm reports null for them. `large_cache_misses` is null for lack of a counter, and the segment counters are not specific to Large.
4. **Statistic.** Per cell, the ratio of the two arms' mean `ns/op` per repetition, then the geometric mean over nine repetitions with a 95% t interval on the logs (8 degrees of freedom); the phase table gives medians over the 18 launches per arm. All of it is computed by the reducer from the raw records.
5. **Oracles of the reducer.** Its self-test (a synthetic 216-record fixture with negative controls) rejects a wrong op count for a cell or op counts that differ within a pair, a wrong arm order or order label, missing launches, a second or unknown binary hash, a checksum that differs across the four launches of a pair, missing, extra or negative phase fields and non-integer microseconds, wrong realloc or Sefer-counter fields (including non-null mimalloc counters), a non-zero child exit, zero CPU or zero time, stdout that disagrees with its parsed data, a wrong THP mode and a missing or doubled identity hash; the committed report regenerates byte-identically from the raw records (`--check`, on the gzip and on the plain file). The check that the checksums agree across the launches of a pair was added to the committed copy of the reducer after the run (the run itself did not assert it); the raw records satisfy it: every cell has exactly one checksum across both arms and all repetitions.
6. **No lever is judged here.** The equal checksums show the arms did the same work (zeroed words read back, canaries verified); they do not prove which Sefer code path ran, which is why the counters of item 3 are recorded.

## 2. Tables

The reducer's report follows (`docs/perf/p313/p313_report.md`, byte-identical).

Derived only from the raw JSONL + machine identity of the p313 slot of
`.github/workflows/g1-leafpool-paired.yml` (measurement branch). One
release binary built with `--features production,alloc-stats,internals`;
both arms are runtime arguments of the SAME binary (single sha256).
Ratio > 1 means Sefer slower (timed ns/op: one zeroed alloc/free pair or
one realloc step of the chain).

HEAD `0ebfa985d51cccc7a702f7b966660197734e10da`, rustc 1.100.1 (20ddd0171 2026-11-25), CPU: Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz (4 logical cores), OS: Linux 7.0.0-1020-azure x86_64 GNU/Linux,
THP enabled: always [madvise] never.
9 repetitions, 6 cells, 4 launches per (cell, rep): odd reps
sefer,mi,mi,sefer; even reps mi,sefer,sefer,mi. Paired per-rep log ratios
of arm means; geometric mean with 95% two-sided Student-t interval
(df 8, t=2.306). Ratios are computed in code from the raw inputs.
`final B` is the realloc chain's computed ACTUAL endpoint (zero cells:
`—`); see the warning below about the capped x1.25 chains.

| cell | ops | final B | ns/op Sefer | ns/op mi | ratio Sefer/mi gm [95% CI] |
|---|---:|---:|---:|---:|---:|
| z1m-warm | 5120 | — | 78625.622 | 76315.587 | 1.030 [1.007; 1.054] |
| z1m-fresh | 5120 | — | 89781.526 | 85107.443 | 1.055 [1.043; 1.067] |
| realloc-x2-4mib-copied | 16 | 4194304 | 85127.955 | 141521.778 | 0.602 [0.577; 0.628] |
| realloc-x1p25-1mib-copied | 32 | 96256 | 7130.396 | 10959.319 | 0.684 [0.528; 0.886] |
| realloc-x2-4mib-copied-warm | 16 | 4194304 | 75058.003 | 72177.007 | 1.042 [0.992; 1.095] |
| realloc-x1p25-1mib-copied-warm | 32 | 96256 | 6296.974 | 9742.335 | 0.653 [0.572; 0.747] |

> **WARNING (x1.25 cells — `realloc-x1p25-1mib-copied` and `realloc-x1p25-1mib-copied-warm`):** this r34_23-capped (max_steps=32) chain ends at 96256 B (~94 KiB), NOT the 1 MiB endpoint labelled in its historical cell name — it is far below P308's 1 MiB Large-class cell and must NOT be treated as Large or as matching P308's 1 MiB cell.

Phase table: probe-reported per-phase medians (setup/timed/teardown)
over the 18 launches of a cell per arm (9 repetitions x 2 launches per arm);
minflt / stime_us / utime_us are integer microseconds measured by the probe
itself via getrusage around each phase. Sefer sefer_stats medians over the
18 sefer launches.

| cell | phase | minflt Sefer / mi | stime us Sefer / mi | utime us Sefer / mi |
|---|---|---:|---:|---:|
| z1m-warm | setup | 326 / 37 | 815 / 8736 | 0 / 0 |
| z1m-warm | timed | 16130 / 26 | 24078 / 3626 | 381616 / 387260 |
| z1m-warm | teardown | 5 / 0 | 3029 / 0 | 245.5 / 16 |
| z1m-warm | sefer stats | config_conflicts=0 decommit_calls=0 foreign_or_unroutable_frees=0 heaps_claimed_high_water=0 large_cache_hits=5121 large_cache_misses=null large_xthread_reclaimed=0 large_zero_pass_calls=5121 segments_released_total=56 segments_reserved_total=63 tcache_hits=0 thp_tuple_conflicts=0 | | |
| z1m-fresh | setup | 0 / 0 | 0.5 / 2 | 0 / 0 |
| z1m-fresh | timed | 33783 / 75 | 51063.5 / 17624 | 408406 / 414980 |
| z1m-fresh | teardown | 0 / 0 | 1 / 0 | 7 / 2 |
| z1m-fresh | sefer stats | config_conflicts=0 decommit_calls=0 foreign_or_unroutable_frees=128 heaps_claimed_high_water=0 large_cache_hits=4873 large_cache_misses=null large_xthread_reclaimed=0 large_zero_pass_calls=4873 segments_released_total=120 segments_reserved_total=247 tcache_hits=0 thp_tuple_conflicts=0 | | |
| realloc-x2-4mib-copied | setup | 0 / 0 | 1.5 / 3 | 0 / 0 |
| realloc-x2-4mib-copied | timed | 1101 / 9 | 1294.5 / 1441.5 | 0 / 903 |
| realloc-x2-4mib-copied | teardown | 0 / 0 | 1 / 2 | 0 / 0 |
| realloc-x2-4mib-copied | sefer stats | config_conflicts=0 decommit_calls=0 foreign_or_unroutable_frees=0 heaps_claimed_high_water=0 large_cache_hits=0 large_cache_misses=null large_xthread_reclaimed=0 large_zero_pass_calls=0 segments_released_total=0 segments_reserved_total=2 tcache_hits=1 thp_tuple_conflicts=0 | | |
| realloc-x1p25-1mib-copied | setup | 0 / 0 | 0 / 3 | 2 / 0 |
| realloc-x1p25-1mib-copied | timed | 144 / 2 | 97 / 291.5 | 103 / 0 |
| realloc-x1p25-1mib-copied | teardown | 0 / 0 | 0 / 1 | 0 / 0 |
| realloc-x1p25-1mib-copied | sefer stats | config_conflicts=0 decommit_calls=0 foreign_or_unroutable_frees=0 heaps_claimed_high_water=0 large_cache_hits=0 large_cache_misses=null large_xthread_reclaimed=0 large_zero_pass_calls=0 segments_released_total=0 segments_reserved_total=0 tcache_hits=2 thp_tuple_conflicts=0 | | |
| realloc-x2-4mib-copied-warm | setup | 106 / 5 | 153.5 / 1157.5 | 0 / 0 |
| realloc-x2-4mib-copied-warm | timed | 1000 / 4 | 1175.5 / 1048.5 | 0 / 0 |
| realloc-x2-4mib-copied-warm | teardown | 0 / 0 | 1 / 2 | 0 / 0 |
| realloc-x2-4mib-copied-warm | sefer stats | config_conflicts=0 decommit_calls=0 foreign_or_unroutable_frees=0 heaps_claimed_high_water=0 large_cache_hits=1 large_cache_misses=null large_xthread_reclaimed=0 large_zero_pass_calls=0 segments_released_total=0 segments_reserved_total=2 tcache_hits=13 thp_tuple_conflicts=0 | | |
| realloc-x1p25-1mib-copied-warm | setup | 106 / 4 | 152 / 1119 | 0 / 0 |
| realloc-x1p25-1mib-copied-warm | timed | 129 / 2 | 199.5 / 281.5 | 0 / 0 |
| realloc-x1p25-1mib-copied-warm | teardown | 0 / 0 | 0 / 1 | 0 / 0 |
| realloc-x1p25-1mib-copied-warm | sefer stats | config_conflicts=0 decommit_calls=0 foreign_or_unroutable_frees=0 heaps_claimed_high_water=0 large_cache_hits=0 large_cache_misses=null large_xthread_reclaimed=0 large_zero_pass_calls=0 segments_released_total=0 segments_reserved_total=1 tcache_hits=7 thp_tuple_conflicts=0 | | |


## 3. Reproduction

1. `gh workflow run g1-leafpool-paired.yml --ref p313-measure-20261206` (the branch is deleted after this report; re-create it by applying `docs/perf/p313/measurement_branch.patch` to the parent commit of its head, then dispatch).
2. Download the artifact into an empty directory and run `python3 docs/perf/p313/p313_reducer.py <dir>/raw.jsonl.gz --report p313_report.md`.
3. Check the committed report: `python3 docs/perf/p313/p313_reducer.py docs/perf/p313/data/raw.jsonl.gz --check --report docs/perf/p313/p313_report.md`; self-test: `python3 docs/perf/p313/p313_reducer.py --selftest`.

## 4. Probe v2 (P314) — gate quartet in the slot + smaps columns (awaiting its slot)

The reducer in this directory now speaks BOTH schemas; the v1 path above is unchanged and the committed `p313_report.md` still regenerates byte-identically from `data/raw.jsonl.gz` (`--check`, verified). Nothing below has been measured: the v2 raw JSONL does not exist yet, so every number the v2 report will add is **not recorded in v1 / awaiting the slot** — nothing is synthesized here.

**Slot layout (v2, `family=p313` records plus a `family=gate` quartet).** 9 repetitions; each repetition is a linear slot sequence `slot_pos` 0..27, contiguous in file order: 0..23 the six probe cells in manifest order × the ABBA/BAAB quartet (`slot_pos = cell_index*4 + pos`), 24..27 the `realloc_direct_gate` quartet (`r34_23` gate, one chain-sampling process per launch) in the same parity order (odd `sefer,mimalloc,mimalloc,sefer`; even `mimalloc,sefer,sefer,mimalloc`). 252 records total. P313 record keys are unchanged except for the added outer `slot_pos`.

**New probe phase fields.** The nested per-phase objects keep the required non-negative integers `minflt/majflt/utime_us/stime_us` and add nullable non-negative integers `rss_kb_delta`, `anon_huge_kb_delta`, `anon_huge_kb_end` (RSS / `AnonHugePages` deltas and residency at the phase boundaries — the follow-up item 3 of the verdict asked for). `null` means the launch did not record it; the reducer reports `—` when a column has no samples. These columns are **not recorded in v1**.

**machine.txt (v2).** TWO labelled hashes, `probe binary sha256:` and `gate binary sha256:` (they must differ); a single bare `binary sha256:` still selects the v1 path. A gate record whose `bin_sha256` is not the gate hash is a hard error, as is a probe record not matching the probe hash.

**Gate record.** `family=gate`, `cell=realloc_direct_gate`, `arm sefer|mimalloc` (the gate binary's raw command token, distinct from the probe's `sefer|mi`), `rep` 1..9, `pos` 0..3 in the parity sequence, `slot_pos` 24..27, `bin` = gate executable basename, `bin_sha256` = the identity's gate hash, plus `argv`, `exit`, `rusage`, `stdout`. The record carries a top-level `samples` array of exactly 12 rows `[pattern, payload, sample_idx, ns_per_chain, rss, commit]`: `sample_idx` must be 0, `ns_per_chain` a positive integer, `rss`/`commit` non-negative integers, and the (pattern, payload) grid must be exactly the gate's six pattern names (`geometric_x2_4mib`, `geometric_x2_1mib`, `geometric_x1p5_1mib`, `geometric_x1p25_1mib`, `shrink_grow_osc`, `neighbour_pressure`) × `copied`/`untouched` with no duplicates. The `SAMPLE,...` CSV lines of the gate's stdout must parse to exactly those 12 rows.

**Reducer v2 oracles.** Total 252 records; per-rep `slot_pos` sequence exactly 0..27 in file order; 24 probe + 4 gate per rep; hashes matched by family against the two identity hashes; exit/rusage/stdout checks as in v1; gate SAMPLE count/schema/coverage and stdout echo; the new nullable smaps schema (required v1 fields stay strict). The self-test carries a synthetic 252-record v2 fixture with negative controls (missing/wrong/out-of-order `slot_pos`, dropped gate record, gate sha mismatch, duplicate or missing pattern/payload coverage, `sample_idx ≠ 0`, zero/float `ns_per_chain`, negative `rss`, negative/float/missing smaps fields, gate arm order, stdout SAMPLE echo mismatch, v2 records against a v1 identity) plus the positive control that nullable smaps fields reduce identically.

**What the v2 report will add (all values TODO / awaiting the slot).** (a) rss/anon-huge columns in the phase table; (b) a 12-row gate table — per (pattern, payload), per-rep paired log ratios of Sefer/mi `ns_per_chain` (one SAMPLE per arm per rep), geometric mean with the 95% t interval (df 8); (c) an x2 4 MiB cross-check row: gate `geometric_x2_4mib/copied` ratio against probe `realloc-x2-4mib-copied-warm`, both geometric means plus the code-computed paired gate/probe ratio (difference of the per-rep log ratios, 95% CI). Note that the gate warms every pattern once untimed before its SAMPLE while the P313 warm cell warms only the x2→1 MiB chain, so the cross-check compares shapes, not absolute levels. The historical v1 numbers in sections 0–2 remain the only measured figures of this document.

## Correction (2026-12-07): the `z1m-fresh` teardown freed the last batch twice

The timed loop of `z1m-fresh` freed every batch of 128 blocks but kept the vector, and the untimed teardown freed its contents again, so the last batch was freed twice. Large blocks (1 MiB without `medium-classes`) tolerate that; small-class blocks do not: a release build with `medium-classes-wide` aborted with `sub_live live_count underflow` and a debug build without `misuse-checks` named the site (`small_free_guard` from `Phase::teardown`). The probe now clears the vector after each batch. The timed phase of P313, P315 and the later runs is not affected (the teardown is untimed and the timed loop is unchanged apart from one `Vec::clear` per batch, which the start-of-batch `clear` already did); the teardown rows of `z1m-fresh` in the committed reports measured the second free of the default build and carry no conclusion of these reports.
