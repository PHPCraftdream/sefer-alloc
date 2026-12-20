# P616 — realloc x2 warm residual gap readout from the archived P609 diagnostics: analysis-only; runtime and defaults unchanged; `perf(runtime)` is not used

Task #528 step (parent card 165 in `docs/perf/OPEN_ITEMS.md`). Analysis-only document: it reads the ALREADY-COLLECTED P609 diagnostic records (three one-host CI jobs, 80 paired reps x 4 process-isolated arms each, archived under `docs/perf/p609/results/`), inventories which diagnostic fields exist, derives the per-arm readout and the component deltas from those records, lists the existing levers and flag-documentation gaps, and preregisters the next-step outcomes. **No new measurement was taken, no code was changed, no default changed, `perf(runtime)` was not used; `docs/perf/p609/**` is untouched.** Every number below lives ONLY inside `GENERATED` blocks printed by `docs/perf/p616/p616_diag_readout.py` (`python -B -I -X utf8`, default / `--check` / `--selftest`; reads ONLY the committed P609 archive, verified per file against `docs/perf/p609/results/manifest.json` and `sidecars.sha256`; imports the frozen `p609_slot_tools.py` by path; cross-checks the recomputed frozen reduce against each archived `slot_summary-<scenario>.md` line by line). Companion summary CSV: `docs/perf/P616_REALLOC_X2_WARM_RESIDUAL_GAP_READOUT_summary.csv`.

## Scope

One question: WHERE is the residual of the best P609 arm (`sefer_hpbmin1`, warm ratio vs `mi` `1.4602 [1.4139; 1.5081]`, GENERATED `deltas` block; the same numbers are the P609 report's GENERATED `ratios_realloc_x2_warm`, `docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:114-118`) — in the kernel/fault path or in user space (instructions on the realloc path, copy work of `ReallocMove`, in-place vs move)? P609 froze criteria C1-C5 before any data (`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_DESIGN.md:101-106`); by the preregistered letter no criterion fired and the result is the C5 residual — the cause is not established (`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:217-227`). This readout tests whether the archived P609 records can settle the kernel/user split of that residual, with the owner's 2026-12-20 bar: a difference is substantial at >= 10% relative to the relevant base, judged on the UPPER bound of the paired 95% interval ratio (the conservative edge; the lower bound is optimistic — `docs/perf/P615_LARGE_DENSE_FAULT_PATH_SLOT_DESIGN.md:68`).

## Allocator layer under test

The REAL installed `#[global_allocator]` reached through `std::alloc` (`std::alloc::realloc` / `__rust_realloc`), the layer the P454 promotion question applies to — NOT a direct `SeferAlloc`/`HeapCore`/`AllocCore` handle call; every record carries `entrypoint: installed_global_allocator` (GENERATED `inventory` block; `docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:26-40`; design `docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_DESIGN.md:87`). Four structurally separate example binaries, one `#[global_allocator]` static per process (`SeferAlloc` for the three Sefer arms, `mimalloc::MiMalloc` for `mi`), one fresh OS process per (rep, arm): `sefer` (shipped defaults), `sefer_rmmin1` (`huge_page_realloc_min_bytes(1 MiB)`), `sefer_hpbmin1` (`huge_page_block_min_bytes(1 MiB)` only), `mi` (frozen P454 binary, unchanged reference). A statement here prices the installed-global-allocator layer only; the direct-`GlobalAlloc` G1 judge layer is a DIFFERENT layer and is NOT measured or claimed by this readout.

## Identity

GENERATED block (archive verification, run ids, per-job hosts and THP state, record counts):

<!-- GENERATED:P616-READOUT:identity BEGIN -->
### P609 archive identity (GENERATED; three one-host jobs, never merged)

- slot commit: e2e47b8cc5da8e247054a7d8e3ca12abf10e5e06; source commit (origin/main): f6f40e14cec623fe1569c1b4f853d2f0d43a4703
- carrier: p726-p609-slot-run1-20261219; archive tag: archive/p726-p609-slot-run1-20261219; runner: ubuntu-latest
- archive dir verified: `docs/perf/p609/results/` -- 30 stored files sha256+bytes vs manifest.json, sidecars.sha256 verified (31 entries); raw JSONL.gz decompressed into a temp dir; every text file CR = 0; frozen `p609_slot_tools.validate_records` passed on 960 records (320 per job)
- realloc_x2_warm job: run id 50550668594, scenario realloc_x2_warm (primary), host AMD EPYC 9V74 80-Core Processor (4 logical cores); Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled always [madvise] never; THP defrag always defer defer+madvise [madvise] never; 320 records (80 paired reps x 4 arms)
- realloc_x2_cold job: run id 50550691100, scenario realloc_x2_cold (control), host AMD EPYC 7763 64-Core Processor (4 logical cores); Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled always [madvise] never; THP defrag always defer defer+madvise [madvise] never; 320 records (80 paired reps x 4 arms)
- realloc_x1p25 job: run id 50550713661, scenario realloc_x1p25 (control), host INTEL(R) XEON(R) PLATINUM 8573C (4 logical cores); Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled always [madvise] never; THP defrag always defer defer+madvise [madvise] never; 320 records (80 paired reps x 4 arms)
- machine sidecars (all three jobs): features `production internals bench-internals`, git HEAD == e2e47b8cc5da8e247054a7d8e3ca12abf10e5e06, Cargo.lock SHA-256 == d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4, cpu/kernel/MemTotal/THP lines match the manifest jobs
<!-- GENERATED:P616-READOUT:identity END -->

The archive is three one-host CI jobs on three DIFFERENT hosts (`AMD EPYC 9V74 80-Core Processor (4 logical cores)`, `AMD EPYC 7763 64-Core Processor (4 logical cores)`, `INTEL(R) XEON(R) PLATINUM 8573C (4 logical cores)`; one host per job); jobs and hosts are NEVER pooled and absolute times are never compared across jobs — every ratio statement is within one job only. The three jobs concluded `failure` in CI ONLY because of the identity-step `bin.sha256` parse defect, fixed and re-evaluated offline on the same bytes (`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:42-70`); the records themselves passed all oracles (the script re-runs the frozen validate on all 960 records). Judge binaries are not committed; their sha256 travel in the archive sidecars and `manifest.json`.

## Data inventory

GENERATED block (field → present → producer file:line):

<!-- GENERATED:P616-READOUT:inventory BEGIN -->
Field presence over ALL 960 P609 records (3 jobs x 320; present = non-null in every record; SEFER ONLY = non-null in all Sefer records and null/absent on all mi records):

| field | present | source (producer) |
|---|---|---|
| `rep` | YES (960/960) | `docs/perf/p609/p609_slot.yml:211` |
| `schema` | YES (960/960) | `examples/p609_global_allocator_shared/sefer_judge.rs:388`; `examples/p454_global_allocator_shared/mimalloc_judge.rs:58` |
| `schema_version` | YES (960/960) | `examples/p609_global_allocator_shared/sefer_judge.rs:388`; `examples/p454_global_allocator_shared/mimalloc_judge.rs:58` |
| `entrypoint` | YES (960/960) | `examples/p609_global_allocator_shared/sefer_judge.rs:389`; `examples/p454_global_allocator_shared/mimalloc_judge.rs:59` |
| `scenario` | YES (960/960) | `examples/p609_global_allocator_shared/sefer_judge.rs:390`; `examples/p454_global_allocator_shared/mimalloc_judge.rs:60` |
| `arm` | YES (960/960) | `examples/p609_global_allocator_shared/sefer_judge.rs:390`; `examples/p454_global_allocator_shared/mimalloc_judge.rs:60` |
| `binary` | YES (960/960) | `examples/p609_global_allocator_shared/sefer_judge.rs:390`; `examples/p454_global_allocator_shared/mimalloc_judge.rs:60` |
| `global_allocator` | YES (960/960) | `examples/p609_global_allocator_shared/sefer_judge.rs:390`; `examples/p454_global_allocator_shared/mimalloc_judge.rs:61` |
| `seed` | YES (960/960) | `examples/p609_global_allocator_shared/sefer_judge.rs:391`; `examples/p454_global_allocator_shared/mimalloc_judge.rs:62` |
| `scale` | YES (960/960) | `examples/p609_global_allocator_shared/sefer_judge.rs:391`; `examples/p454_global_allocator_shared/mimalloc_judge.rs:62` |
| `ops` | YES (960/960) | `examples/p609_global_allocator_shared/sefer_judge.rs:391`; `examples/p454_global_allocator_shared/mimalloc_judge.rs:62` |
| `wall_ns` | YES (960/960) | `examples/p609_global_allocator_shared/sefer_judge.rs:391`; `examples/p454_global_allocator_shared/mimalloc_judge.rs:62` |
| `ns_per_op` | YES (960/960) | `examples/p609_global_allocator_shared/sefer_judge.rs:391`; `examples/p454_global_allocator_shared/mimalloc_judge.rs:62` |
| `peak_rss` | YES (960/960) | `examples/p609_global_allocator_shared/sefer_judge.rs:392`; `examples/p454_global_allocator_shared/mimalloc_judge.rs:63` |
| `end_rss` | YES (960/960) | `examples/p609_global_allocator_shared/sefer_judge.rs:392`; `examples/p454_global_allocator_shared/mimalloc_judge.rs:63` |
| `checksum` | YES (960/960) | `examples/p609_global_allocator_shared/sefer_judge.rs:392`; `examples/p454_global_allocator_shared/mimalloc_judge.rs:63` |
| `process.pid` | YES (960/960) | `examples/p609_global_allocator_shared/sefer_judge.rs:393`; `examples/p454_global_allocator_shared/mimalloc_judge.rs:64` |
| `process.isolation` | YES (960/960) | `examples/p609_global_allocator_shared/sefer_judge.rs:393`; `examples/p454_global_allocator_shared/mimalloc_judge.rs:64` |
| `anon_huge_pages_kib` | SEFER ONLY (720/960; 0/240 mi) | `examples/p609_global_allocator_shared/sefer_judge.rs:392` |
| `config.requested` | SEFER ONLY (720/960; 0/240 mi) | `examples/p609_global_allocator_shared/sefer_judge.rs:350` |
| `config.resolved` | SEFER ONLY (720/960; 0/240 mi) | `examples/p609_global_allocator_shared/sefer_judge.rs:350` |
| `config.process` | SEFER ONLY (720/960; 0/240 mi) | `examples/p609_global_allocator_shared/sefer_judge.rs:350` |
| `config.requested_min_bytes` | SEFER ONLY (720/960; 0/240 mi) | `examples/p609_global_allocator_shared/sefer_judge.rs:348` |
| `config.requested_realloc_min_bytes` | PARTIAL (240/960) | `examples/p609_global_allocator_shared/sefer_judge.rs:348` |
| `config.config_conflicts_delta` | SEFER ONLY (720/960; 0/240 mi) | `examples/p609_global_allocator_shared/sefer_judge.rs:351` |
| `config.tuple_conflicts_delta` | SEFER ONLY (720/960; 0/240 mi) | `examples/p609_global_allocator_shared/sefer_judge.rs:351` |
| `path_oracle.observer_name` | SEFER ONLY (720/960; 0/240 mi) | `examples/p609_global_allocator_shared/sefer_judge.rs:396` |
| `path_oracle.observer_count` | SEFER ONLY (720/960; 0/240 mi) | `examples/p609_global_allocator_shared/sefer_judge.rs:397` |
| `realloc_counters.realloc_calls` | SEFER ONLY (720/960; 0/240 mi) | `examples/p609_global_allocator_shared/sefer_judge.rs:367` |
| `realloc_counters.realloc_inplace` | SEFER ONLY (720/960; 0/240 mi) | `examples/p609_global_allocator_shared/sefer_judge.rs:367` |
| `realloc_counters.realloc_move_dest_small` | SEFER ONLY (720/960; 0/240 mi) | `examples/p609_global_allocator_shared/sefer_judge.rs:367` |
| `realloc_counters.realloc_move_dest_large_realloc_move` | SEFER ONLY (720/960; 0/240 mi) | `examples/p609_global_allocator_shared/sefer_judge.rs:368` |
| `realloc_counters.realloc_move_dest_large_alloc` | SEFER ONLY (720/960; 0/240 mi) | `examples/p609_global_allocator_shared/sefer_judge.rs:368` |
| `realloc_counters.realloc_move_bytes` | SEFER ONLY (720/960; 0/240 mi) | `examples/p609_global_allocator_shared/sefer_judge.rs:369` |
| `realloc_counters.realloc_move_origin_realloc_move` | SEFER ONLY (720/960; 0/240 mi) | `examples/p609_global_allocator_shared/sefer_judge.rs:369` |
| `realloc_counters.realloc_move_origin_alloc` | SEFER ONLY (720/960; 0/240 mi) | `examples/p609_global_allocator_shared/sefer_judge.rs:370` |
| `realloc_advice_attempts` | SEFER ONLY (720/960; 0/240 mi) | `examples/p609_global_allocator_shared/sefer_judge.rs:399` |
| `realloc_advice_applicable` | YES (960/960) | `examples/p609_global_allocator_shared/sefer_judge.rs:399` |
| `user_ms` | NO (0/960) | — (absent; not emitted; G1 judge only: `examples/g1_wild_judge/enabled.rs:692`, `examples/g1_wild_judge/metrics.rs:86`) |
| `kernel_ms` | NO (0/960) | — (absent; not emitted; G1 judge only: `examples/g1_wild_judge/enabled.rs:692`, `examples/g1_wild_judge/metrics.rs:86`) |
| `faults` | NO (0/960) | — (absent; not emitted; G1 judge only: `examples/g1_wild_judge/enabled.rs:692`, `examples/g1_wild_judge/metrics.rs:86`) |
| `thp_req` | NO (0/960) | — (absent; not emitted; no VMA/smaps THP request-resolution field in either judge) |
| `thp_res` | NO (0/960) | — (absent; not emitted; no VMA/smaps THP request-resolution field in either judge) |
| `madvise_calls` | NO (0/960) | — (absent; not emitted; only the ReallocMove fresh-advice attempt counter exists (`path_oracle.observer_count`, `examples/p609_global_allocator_shared/sefer_judge.rs:298`)) |
| `munmap_calls` | NO (0/960) | — (absent; not emitted; no release call counts in the record) |
| `large_cache_hits` | NO (0/960) | — (absent; not emitted by design: `examples/p609_global_allocator_shared/sefer_judge.rs:23`) |
| `span_usable` | NO (0/960) | — (absent; not emitted; no per-rep OPT-G decline geometry or decline reason) |
| `per_step_sizes` | NO (0/960) | — (absent; not emitted; only aggregate realloc counters over the timed window) |

Absent from the P609 record form (question asked, data does not have): `user_ms` / `kernel_ms` / `faults` (the G1 judge's per-process CPU/fault reader exists only at the other judge layer, `examples/g1_wild_judge/metrics.rs:86`); VMA/smaps THP request-resolution fields; `madvise`/`munmap` call counts (only the ReallocMove fresh-advice attempt counter exists); Large-cache hit/miss counts (`examples/p609_global_allocator_shared/sefer_judge.rs:23`); per-step geometry or OPT-G decline reasons; per-rep timing intervals for diagnostic fields.
<!-- GENERATED:P616-READOUT:inventory END -->

Notes the table needs: `config.requested_realloc_min_bytes` is PARTIAL (240/960) because only the 240 `sefer_rmmin1` records (80 reps x 3 jobs) set it; `anon_huge_pages_kib` exists on the 720 Sefer records but the frozen P454 `mi` record carries no such field; `realloc_counters.*` and `path_oracle.*` values are null on the 240 `mi` records (frozen P454 schema, no Sefer observers); `realloc_advice_applicable` is non-null everywhere (boolean) but true only for `sefer_rmmin1` on the x2 jobs (GENERATED `readout` note). The record form carries NO `user_ms`, `kernel_ms`, or `faults` field (0/960 records) — those fields exist at the G1 judge layer only (`examples/g1_wild_judge/metrics.rs:86`) and were never added to the installed-global-allocator judge.

## Readout (GENERATED)

<!-- GENERATED:P616-READOUT:readout BEGIN -->
Per-job diagnostic readout, n = 80 paired reps per arm. Clean timing series: ns_per_op = wall_ns / ops (paired Student-t 95% intervals are in the `deltas` block); diagnostic counters/gauges below are exact per-rep values reported as median [min..max] (NO intervals: each field is a census, counter or coverage proxy). `user_ms` / `kernel_ms` / `faults` are NOT in any P609 record (see `inventory`) -> no user/kernel/fault split is derived here.

### realloc_x2_warm (primary; host AMD EPYC 9V74 80-Core Processor (4 logical cores); 80 paired reps x 4 arms)

| arm | n | ops | ns_per_op med [min..max] | wall_ns med [min..max] | peak_rss MiB med | anon_huge_pages_kib med [min..max] | fresh-advice attempts med [min..max] (reps>0) |
|---|---:|---:|---|---|---:|---|---|
| `sefer` | 80 | 18 [18..18] | 67378.7 [65219.9..72779.1] | 1212816 [1173958..1310023] | 5.109 | 0 [0..0] | 0 [0..0] (0/80) |
| `sefer_rmmin1` | 80 | 18 [18..18] | 35260.6 [33672.9..40245.0] | 634691 [606112..724410] | 7.109 | 4096 [4096..4096] | 1 [1..1] (80/80) |
| `sefer_hpbmin1` | 80 | 18 [18..18] | 34636.6 [30749.6..37694.6] | 623458 [553493..678502] | 7.105 | 4096 [4096..4096] | 1 [1..1] (80/80) |
| `mi` | 80 | 18 [18..18] | 23227.5 [18364.8..31533.0] | 418094 [330567..567594] | 20.598 | n/a (no field) | n/a (no observer) |

Path census (Sefer arms only; the frozen P454 `mi` record carries null counters and no observer):

| arm | realloc_calls | inplace | move_dest_small | move_dest_large_realloc_move | move_dest_large_alloc | move_bytes | origin_realloc_move | origin_alloc |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `sefer` | 16 [16..16] | 3 [3..3] | 11 [11..11] | 2 [2..2] | 0 [0..0] | 2.35923e+06 [2.35923e+06..2.35923e+06] | 13 [13..13] | 0 [0..0] |
| `sefer_rmmin1` | 16 [16..16] | 3 [3..3] | 11 [11..11] | 2 [2..2] | 0 [0..0] | 2.35923e+06 [2.35923e+06..2.35923e+06] | 13 [13..13] | 0 [0..0] |
| `sefer_hpbmin1` | 16 [16..16] | 3 [3..3] | 11 [11..11] | 2 [2..2] | 0 [0..0] | 2.35923e+06 [2.35923e+06..2.35923e+06] | 13 [13..13] | 0 [0..0] |
| `mi` | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |

### realloc_x2_cold (control; host AMD EPYC 7763 64-Core Processor (4 logical cores); 80 paired reps x 4 arms)

| arm | n | ops | ns_per_op med [min..max] | wall_ns med [min..max] | peak_rss MiB med | anon_huge_pages_kib med [min..max] | fresh-advice attempts med [min..max] (reps>0) |
|---|---:|---:|---|---|---:|---|---|
| `sefer` | 80 | 18 [18..18] | 77715.0 [74867.2..93336.7] | 1398870 [1347609..1680061] | 5.113 | 0 [0..0] | 0 [0..0] (0/80) |
| `sefer_rmmin1` | 80 | 18 [18..18] | 44013.6 [38758.6..49913.9] | 792246 [697654..898450] | 7.111 | 4096 [4096..4096] | 1 [1..1] (80/80) |
| `sefer_hpbmin1` | 80 | 18 [18..18] | 43612.4 [34989.8..52114.7] | 785022 [629817..938064] | 7.113 | 4096 [4096..4096] | 1 [1..1] (80/80) |
| `mi` | 80 | 18 [18..18] | 66220.7 [52905.6..132239.4] | 1191973 [952300..2380310] | 20.602 | n/a (no field) | n/a (no observer) |

Path census (Sefer arms only; the frozen P454 `mi` record carries null counters and no observer):

| arm | realloc_calls | inplace | move_dest_small | move_dest_large_realloc_move | move_dest_large_alloc | move_bytes | origin_realloc_move | origin_alloc |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `sefer` | 16 [16..16] | 3 [3..3] | 11 [11..11] | 2 [2..2] | 0 [0..0] | 2.35923e+06 [2.35923e+06..2.35923e+06] | 13 [13..13] | 0 [0..0] |
| `sefer_rmmin1` | 16 [16..16] | 3 [3..3] | 11 [11..11] | 2 [2..2] | 0 [0..0] | 2.35923e+06 [2.35923e+06..2.35923e+06] | 13 [13..13] | 0 [0..0] |
| `sefer_hpbmin1` | 16 [16..16] | 3 [3..3] | 11 [11..11] | 2 [2..2] | 0 [0..0] | 2.35923e+06 [2.35923e+06..2.35923e+06] | 13 [13..13] | 0 [0..0] |
| `mi` | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |

### realloc_x1p25 (control; host INTEL(R) XEON(R) PLATINUM 8573C (4 logical cores); 80 paired reps x 4 arms)

| arm | n | ops | ns_per_op med [min..max] | wall_ns med [min..max] | peak_rss MiB med | anon_huge_pages_kib med [min..max] | fresh-advice attempts med [min..max] (reps>0) |
|---|---:|---:|---|---|---:|---|---|
| `sefer` | 80 | 34 [34..34] | 6982.9 [6027.8..9743.1] | 237420 [204945..331264] | 3.309 | 0 [0..0] | 0 [0..0] (0/80) |
| `sefer_rmmin1` | 80 | 34 [34..34] | 7077.8 [6003.9..9715.5] | 240645 [204131..330327] | 3.309 | 0 [0..0] | 0 [0..0] (0/80) |
| `sefer_hpbmin1` | 80 | 34 [34..34] | 6857.5 [5938.8..10574.9] | 233154 [201920..359546] | 3.309 | 0 [0..0] | 0 [0..0] (0/80) |
| `mi` | 80 | 34 [34..34] | 19868.8 [14815.3..29933.5] | 675540 [503719..1017740] | 10.602 | n/a (no field) | n/a (no observer) |

Path census (Sefer arms only; the frozen P454 `mi` record carries null counters and no observer):

| arm | realloc_calls | inplace | move_dest_small | move_dest_large_realloc_move | move_dest_large_alloc | move_bytes | origin_realloc_move | origin_alloc |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `sefer` | 32 [32..32] | 0 [0..0] | 32 [32..32] | 0 [0..0] | 0 [0..0] | 384352 [384352..384352] | 32 [32..32] | 0 [0..0] |
| `sefer_rmmin1` | 32 [32..32] | 0 [0..0] | 32 [32..32] | 0 [0..0] | 0 [0..0] | 384352 [384352..384352] | 32 [32..32] | 0 [0..0] |
| `sefer_hpbmin1` | 32 [32..32] | 0 [0..0] | 32 [32..32] | 0 [0..0] | 0 [0..0] | 384352 [384352..384352] | 32 [32..32] | 0 [0..0] |
| `mi` | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |

Notes: `path_oracle.advice_applicable` true counts (an oracle-applicability marker, NOT an advice-activity flag): realloc_x2_warm: sefer 0/80, sefer_rmmin1 80/80, sefer_hpbmin1 0/80; realloc_x2_cold: sefer 0/80, sefer_rmmin1 80/80, sefer_hpbmin1 0/80; realloc_x1p25: sefer 0/80, sefer_rmmin1 0/80, sefer_hpbmin1 0/80; `path_oracle.observer_count` is the ReallocMove fresh-advice attempts per rep in the table above. `config.config_conflicts_delta` and `config.tuple_conflicts_delta` are 0 in 720/720 Sefer records across the three jobs.
<!-- GENERATED:P616-READOUT:readout END -->

<!-- GENERATED:P616-READOUT:deltas BEGIN -->
Component ratios and deltas per job (paired per-rep log-ratio geometric mean, Student-t 95% interval, df = 79; within ONE job only, hosts and jobs never pooled; DERIVED FROM THE ARCHIVED P609 RECORDS).

### realloc_x2_warm (primary)

| ratio | role | point [95% interval] |
|---|---|---|
| sefer_hpbmin1/sefer | primary | 0.5121 [0.5069; 0.5173] |
| sefer_hpbmin1/sefer_rmmin1 | primary | 0.9762 [0.9658; 0.9868] |
| sefer_rmmin1/sefer | context | 0.5246 [0.5200; 0.5291] |
| sefer/mi | context | 2.8516 [2.7625; 2.9435] |
| sefer_hpbmin1/mi | context | 1.4602 [1.4139; 1.5081] |
| sefer_rmmin1/mi | context | 1.4958 [1.4503; 1.5427] |

| component (median-of-arm difference) | sefer_hpbmin1 - mi | sefer_hpbmin1 - sefer |
|---|---|---|
| ns_per_op (ns/op) | +11409.1 | -32742.1 |
| wall_ns (ns) | +205364 | -589358 |
| peak_rss (MiB) | -13.492 | +1.996 |
| anon_huge_pages_kib (KiB) | n/a (field absent) | +4096 |
| fresh-advice attempts (per rep) | n/a (field absent) | +1 |
| realloc_calls (per rep) | n/a (field absent) | +0 |
| realloc_inplace (per rep) | n/a (field absent) | +0 |
| realloc_move_dest_small (per rep) | n/a (field absent) | +0 |
| realloc_move_dest_large_realloc_move (per rep) | n/a (field absent) | +0 |
| realloc_move_dest_large_alloc (per rep) | n/a (field absent) | +0 |
| realloc_move_bytes (bytes per rep) | n/a (field absent) | +0 |
| `user_ms` / `kernel_ms` / `faults` | NOT AVAILABLE (absent) | NOT AVAILABLE (absent) |

- hpbmin1 - mi wall residual: median-of-arm ns_per_op difference +11409.1 ns/op (denominator); kernel/fault share NOT COMPUTABLE (no `kernel_ms`/`faults` fields); user-space share NOT COMPUTABLE (no `user_ms` field).
- path census across the three Sefer arms: identical in 80/80 reps on every counter field (per-rep tuple of all 8 counters).
- substantial threshold (>= 10% on the UPPER bound of the paired 95% interval): sefer_hpbmin1/sefer upper 0.5173 <= 0.90: YES (substantial improvement); sefer_hpbmin1/mi upper 1.5081 > 1.10: YES (remaining gap substantial).

### realloc_x2_cold (control)

| ratio | role | point [95% interval] |
|---|---|---|
| sefer_hpbmin1/sefer | informational | 0.5572 [0.5471; 0.5675] |
| sefer_hpbmin1/sefer_rmmin1 | informational | 0.9740 [0.9571; 0.9913] |
| sefer_rmmin1/sefer | context | 0.5721 [0.5647; 0.5795] |
| sefer/mi | context | 1.1843 [1.1548; 1.2145] |
| sefer_hpbmin1/mi | context | 0.6599 [0.6409; 0.6795] |
| sefer_rmmin1/mi | context | 0.6775 [0.6605; 0.6950] |

| component (median-of-arm difference) | sefer_hpbmin1 - mi | sefer_hpbmin1 - sefer |
|---|---|---|
| ns_per_op (ns/op) | -22608.4 | -34102.6 |
| wall_ns (ns) | -406950 | -613848 |
| peak_rss (MiB) | -13.488 | +2.000 |
| anon_huge_pages_kib (KiB) | n/a (field absent) | +4096 |
| fresh-advice attempts (per rep) | n/a (field absent) | +1 |
| realloc_calls (per rep) | n/a (field absent) | +0 |
| realloc_inplace (per rep) | n/a (field absent) | +0 |
| realloc_move_dest_small (per rep) | n/a (field absent) | +0 |
| realloc_move_dest_large_realloc_move (per rep) | n/a (field absent) | +0 |
| realloc_move_dest_large_alloc (per rep) | n/a (field absent) | +0 |
| realloc_move_bytes (bytes per rep) | n/a (field absent) | +0 |
| `user_ms` / `kernel_ms` / `faults` | NOT AVAILABLE (absent) | NOT AVAILABLE (absent) |

- hpbmin1 - mi wall residual: median-of-arm ns_per_op difference -22608.4 ns/op (denominator); kernel/fault share NOT COMPUTABLE (no `kernel_ms`/`faults` fields); user-space share NOT COMPUTABLE (no `user_ms` field).
- path census across the three Sefer arms: identical in 80/80 reps on every counter field (per-rep tuple of all 8 counters).
- substantial threshold (>= 10% on the UPPER bound of the paired 95% interval): sefer_hpbmin1/sefer upper 0.5675 <= 0.90: YES (substantial improvement); sefer_hpbmin1/mi upper 0.6795 > 1.10: no.

### realloc_x1p25 (control)

| ratio | role | point [95% interval] |
|---|---|---|
| sefer_hpbmin1/sefer | informational | 0.9824 [0.9536; 1.0120] |
| sefer_hpbmin1/sefer_rmmin1 | informational | 0.9853 [0.9551; 1.0164] |
| sefer_rmmin1/sefer | context | 0.9970 [0.9697; 1.0252] |
| sefer/mi | context | 0.3546 [0.3424; 0.3671] |
| sefer_hpbmin1/mi | context | 0.3483 [0.3347; 0.3625] |
| sefer_rmmin1/mi | context | 0.3535 [0.3428; 0.3646] |

| component (median-of-arm difference) | sefer_hpbmin1 - mi | sefer_hpbmin1 - sefer |
|---|---|---|
| ns_per_op (ns/op) | -13011.4 | -125.5 |
| wall_ns (ns) | -442386 | -4266 |
| peak_rss (MiB) | -7.293 | +0.000 |
| anon_huge_pages_kib (KiB) | n/a (field absent) | +0 |
| fresh-advice attempts (per rep) | n/a (field absent) | +0 |
| realloc_calls (per rep) | n/a (field absent) | +0 |
| realloc_inplace (per rep) | n/a (field absent) | +0 |
| realloc_move_dest_small (per rep) | n/a (field absent) | +0 |
| realloc_move_dest_large_realloc_move (per rep) | n/a (field absent) | +0 |
| realloc_move_dest_large_alloc (per rep) | n/a (field absent) | +0 |
| realloc_move_bytes (bytes per rep) | n/a (field absent) | +0 |
| `user_ms` / `kernel_ms` / `faults` | NOT AVAILABLE (absent) | NOT AVAILABLE (absent) |

- hpbmin1 - mi wall residual: median-of-arm ns_per_op difference -13011.4 ns/op (denominator); kernel/fault share NOT COMPUTABLE (no `kernel_ms`/`faults` fields); user-space share NOT COMPUTABLE (no `user_ms` field).
- path census across the three Sefer arms: identical in 80/80 reps on every counter field (per-rep tuple of all 8 counters).
- substantial threshold (>= 10% on the UPPER bound of the paired 95% interval): sefer_hpbmin1/sefer upper 1.0120 <= 0.90: no; sefer_hpbmin1/mi upper 0.3625 > 1.10: no.

<!-- GENERATED:P616-READOUT:deltas END -->

<!-- GENERATED:P616-READOUT:residual BEGIN -->
### Preregistered next-step outcome X/Y/Z (GENERATED; verdict derived from the archived fields)

- split fields needed for X vs Y: `user_ms` 0/960 records; `kernel_ms` 0/960 records; `faults` 0/960 records (the three jobs: 960 records total)
- kernel/fault share of the sefer_hpbmin1-vs-mi residual: NOT COMPUTABLE (no `kernel_ms` / `faults` fields)
- outcome: Z -- data insufficient: `user_ms` is absent from the P609 record form (first missing: rep 1 arm sefer); the kernel/fault vs user-space split cannot be computed
<!-- GENERATED:P616-READOUT:residual END -->

<!-- GENERATED:P616-READOUT:crosscheck BEGIN -->
### Archived summary crosscheck (GENERATED; recomputed frozen p609_slot_tools.reduce vs archived slot_summary-<scenario>.md, line by line)

- realloc_x2_warm: 1 line differs -- exactly the C1 print line (archived "covers 1.0"; fixed tool "does NOT cover 1.0"), verdict identical; every other line byte-matches
- realloc_x2_cold: 0 lines differ (byte-identical)
- realloc_x1p25: 0 lines differ (byte-identical)
- warm C1-C5 re-evaluated with the cold job's plain-sefer fresh-advice census median 0: C5 residual (no criterion fired)
<!-- GENERATED:P616-READOUT:crosscheck END -->

Reading, observation separated from conclusion:

- **Observation (path census)**: the three Sefer arms have an identical realloc path census in 80/80 reps of each job — warm x2: `realloc_calls 16 [16..16]`, `inplace 3 [3..3]`, `move_dest_small 11 [11..11]`, `move_dest_large_realloc_move 2 [2..2]`, `move_bytes 2.35923e+06 [2.35923e+06..2.35923e+06]`, `origin_realloc_move 13 [13..13]`; x1p25: `realloc_calls 32 [32..32]`, `move_dest_small 32 [32..32]`, `move_bytes 384352 [384352..384352]` (GENERATED `readout` block). The between-arm mechanism delta on the warm job is advice-only: +1 fresh-advice attempt per rep and 4096 vs 0 median `anon_huge_pages_kib` in both knob arms vs plain `sefer` (`sefer` 0 [0..0] and 0/80 reps; `sefer_rmmin1` and `sefer_hpbmin1` 1 [1..1] and 80/80 reps each; GENERATED `readout`/`deltas` blocks; the same observations appear in `docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:182-191`, `:147-156`).
- **Observation (timing ratios)**: warm `sefer_hpbmin1/sefer 0.5121 [0.5069; 0.5173]`, `sefer_hpbmin1/mi 1.4602 [1.4139; 1.5081]`, `sefer/mi 2.8516 [2.7625; 2.9435]`, `sefer_hpbmin1/sefer_rmmin1 0.9762 [0.9658; 0.9868]`; cold `sefer_hpbmin1/sefer 0.5572 [0.5471; 0.5675]`, `sefer_hpbmin1/mi 0.6599 [0.6409; 0.6795]`; x1p25 `sefer_hpbmin1/sefer 0.9824 [0.9536; 1.0120]`, `sefer_hpbmin1/mi 0.3483 [0.3347; 0.3625]` (GENERATED `deltas` block). By the preregistered threshold on the conservative (upper) edge, the existing knob effect is substantial on warm (`upper 0.5173 <= 0.90`) and the remaining `sefer_hpbmin1/mi` gap is still substantial (`upper 1.5081 > 1.10`) (GENERATED `deltas` block threshold lines).
- **Observation (the split is absent)**: `user_ms`, `kernel_ms` and `faults` are present in 0/960 records (GENERATED `inventory`/`residual` blocks); the warm `sefer_hpbmin1 - mi` wall residual has a median-of-arm `ns_per_op` difference of `+11409.1` ns/op and `wall_ns` difference of `+205364` ns (GENERATED `deltas` block), but neither the kernel/fault share nor the user-space share is computable from these records. The identical Sefer path census says the sefer-vs-knob difference is advice/THP-associated at the measured layer; it does NOT split the knob-vs-`mi` residual, and `mi` carries no counters/observers at all.
- **Conclusion (Z)**: the archived P609 records do not contain the fields needed to decide kernel/fault vs user-space dominance; see the preregistered outcome below.

## Candidate levers and flag documentation plans

Inventory of EXISTING handles on the realloc path (name, where set, default, units) — none change here; both THP minimum handles are ALREADY public fields of `LargeCacheConfig` under the `alloc-decommit` feature (a `production` member, `Cargo.toml:561`), not behind an experimental feature:

| handle | where set | default (units) |
|---|---|---|
| `LargeCacheConfig.huge_page_block_min_bytes` | setter `crates/core/sefer-policy/src/large_cache_config/thp.rs:65`; field `crates/core/sefer-policy/src/large_cache_config.rs:323` | `None` -> `ThpTuple::DEFAULT_MIN_BYTES` = 8 MiB (`crates/core/sefer-policy/src/policy/large_thp_runtime/thp_tuple.rs:95`); bytes, stored without validation/rounding, `0` admits every fresh Large request |
| `LargeCacheConfig.huge_page_realloc_min_bytes` | setter `crates/core/sefer-policy/src/large_cache_config/thp.rs:138`; field `crates/core/sefer-policy/src/large_cache_config.rs:351` (doc fragment `crates/core/sefer-policy/src/large_cache_config/p410_realloc_min_bytes_field.md`); runtime builder `crates/core/sefer-policy/src/policy/large_thp_runtime/state/runtime_policy/huge_page_policy.rs:153` | `None` = inherit `huge_page_block_min_bytes` (`Some(0)` valid; `Option<usize>`, bytes, no validation/rounding); effective minimum resolved at `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/advise_fresh_large.rs:177-180` |
| `LargeCacheConfig.huge_page_mode` / `_extent` / `_origins` / `_budget_bytes` / `_gradient` | `crates/core/sefer-policy/src/large_cache_config/thp.rs:42` / `:101` / `:117` / `:77` / `:89` | `Always` on supported Linux / `PayloadPrefix` / `Both` / `0` unlimited advised bytes / `CAUTIOUS` |
| runtime THP setter `SeferAlloc::set_huge_page_policy` / `HugePagePolicy` | `crates/core/sefer-policy/src/policy/large_thp_runtime/state/runtime_policy/huge_page_policy.rs:153` | versioned process-wide policy superseding the first-config tuple for NEW fresh Large reservations |
| realloc path itself (no handle) | `crates/core/sefer-registry/src/registry/heap_core/free/realloc.rs:139` (A1 drain `:200-210`, in-place attempt `:231-247`, move leg `:400-411`, copy bound `:454`); OPT-G geometry `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/realloc_fastpath.rs:433-455` | in-place grow only when `payload_off + new_eff <= span_usable`; otherwise a `ReallocMove` move of `min(old, new)` bytes |

Data-driven assessment: the one lever the archived data show moving warm x2 time by >= 10% on the conservative edge is the THP minimum on fresh Large destinations (the global `huge_page_block_min_bytes` or the `ReallocMove`-specific `huge_page_realloc_min_bytes`, both 1 MiB arms: `sefer_hpbmin1/sefer 0.5121 [0.5069; 0.5173]`, `sefer_rmmin1/sefer 0.5246 [0.5200; 0.5291]`, GENERATED `deltas` block) — and both handles ALREADY EXIST as documented opt-in public fields (an existing knob is not a new flag; a default change is NOT authorized by any P609/P616 outcome: P609 C5, `docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:226`, and the P454 owner decision quoted at `CHANGELOG.md:90`). Because the residual mechanism is unresolved (outcome Z), NO new flag is justified for implementation today; the candidates below are HYPOTHESES ONLY — possible experimental judge arms for the next preregistered slot, default = today's behavior in every case, direction "hypothesis, not measured":

- **CAND-1 `realloc_advise_on_cache_hit` (TBD name)**: type bool, default `false` (= today: a fresh Large mapping reused from the Large cache gets no advice — `advise_fresh_large.rs:48-49`, design F5 `docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_DESIGN.md:31`, and `README.md:2669` notes a reused mapping does not reapply a later policy). Hypothesis: applying the current policy on a cache-hit `ReallocMove` destination removes the cache-inherited VMA-policy asymmetry (H1b, design `:49-53`); direction not measured; risks: `madvise` on an already-mapped/partly-touched span, interaction with the origin filter, the advised-byte budget ledger and the below-minimum pin, and the `Off` pin semantics.
- **CAND-2 `thp_below_min_pin` (TBD name)**: type enum (`PinNoHugepage` = today's conditional `MADV_NOHUGEPAGE` pin on a below-minimum fresh mapping when neither cache-compatible geometry nor reserved capacity can serve the minimum — `advise_fresh_large.rs:181-196` — vs `LeaveUnchanged`), default = today's pin. Hypothesis: the permanent Linux-only pin on below-minimum fresh mappings is the cache-inherited asymmetry source (H1/H1b); direction not measured; risks: cache reuse may inherit whatever THP state the mapping has, kernel THP mode dependent.
- **CAND-3 `realloc_move_span_segments` (TBD name)**: type integer segments (>= 1; clamp to a documented range), default `1` (= today's whole-`SEGMENT` rounding, design F5 `:31`). Hypothesis: reserving an extra segment for a Large `ReallocMove` destination lets OPT-G grow in place (`realloc_fastpath.rs:433-455`) instead of a move; the census shows `inplace 3` vs `move_dest_large_realloc_move 2` and `move_bytes 2.35923e+06` per warm rep (GENERATED `readout` block), and `mi` carries no counters so its behavior is unknown (mimalloc internals unobservable, design F8 `:34`); direction not measured; risks: +4 MiB reserved/committed span per such destination (RSS), interaction with `budget_bytes`/`headroom_bytes`, `exact-span-large` and `large-reserved-capacity`.

**Documentation plan (applies to EACH candidate; without it a candidate is incomplete):**

- **rustdoc (public API)**: mechanism name and OS call; units; accepted range and clamps; exact default = today's behavior; when to enable (only after a P617-style diagnostic shows the residual mechanism); the measured trade-off with numbers quoted verbatim from THIS document's GENERATED blocks (warm `sefer_hpbmin1/sefer 0.5121 [0.5069; 0.5173]`, `sefer_hpbmin1/mi 1.4602 [1.4139; 1.5081]`, `sefer_hpbmin1 - mi` `ns_per_op` median-of-arm difference `+11409.1`, `anon_huge_pages_kib` 4096 vs 0 KiB, `move_bytes 2.35923e+06`) and from P609/P410, marked one-host evidence; interaction with `huge_page_mode`/`_extent`/`_origins`/`_budget_bytes`/`huge_page_block_min_bytes`/`huge_page_realloc_min_bytes`; first-config-wins semantics and the conflict accounting: the THP tuple's conflict counter is `ThpRuntime::conflicts()` / `AllocCore::dbg_thp_tuple_conflicts()` (the per-heap `config_conflicts_total()` is a different counter, `README.md:2669`).
- **README**: settings table row (`Settings at a glance` + `Parameters`) and a "when to use" paragraph.
- **CHANGELOG**: entry under the current month block when the flag lands.
- **Tests in `tests/`**: default behavior unchanged; boundary values; a config-conflict test asserting the conflict counter on a second differing publication WITH a counterfactual (without the second publication the counter must stay 0, `tests/j13b_thp_publish_first_wins.rs:31-107` pattern).
- **Acceptance checklist ("flag documentation is ready")**: rustdoc names units+range+default+trade-off with cited measured numbers; README row and "when to use"; CHANGELOG entry; the three tests green on CI; no default change; first-config-wins and the conflict counter documented; a row in `docs/USER_FLAGS_AUDIT.md`; opt-in ONLY (`production` unchanged).
- **Feature / EV-1 price**: the existing handles live in `LargeCacheConfig` under `alloc-decommit` (a `production` member) — no `Cargo.toml` edit was needed to use or measure them. If a candidate is implemented behind a NEW cargo feature, that feature edit is one heavy EV-1 evidence-registry re-verification cycle (`docs/perf/P615_LARGE_DENSE_FAULT_PATH_SLOT_DESIGN.md:107-109`); implementing it as a plain `alloc-decommit`-gated `LargeCacheConfig` field (like the existing THP knobs) avoids a feature edit but still pays the normal docs/tests work.

**Documentation audit of the EXISTING public knobs (checklist check; docs are NOT changed in this task):**

- Rustdoc: present for both (`crates/core/sefer-policy/src/large_cache_config/thp.rs:47-68` for `huge_page_block_min_bytes`; `thp.rs:122-141` plus the included `crates/core/sefer-policy/src/large_cache_config/p410_realloc_min_bytes_field.md` for `huge_page_realloc_min_bytes`), names units (bytes), range (`Some(0)` valid, stored without validation/rounding; six-word `u64` codec saturates on decode — `README.md:701`, `README.md:706`), default (`8 MiB` / `None`), when to enable and the measured P410/P353/P415 trade-off with numbers. GAP: the realloc-knob docs state first-wins semantics (`p410_realloc_min_bytes_field.md:12-19`, `README.md:2707`) but do NOT name the conflict counter that observes a conflicting second tuple publication; `README.md:2669` names `thp_tuple_conflicts` only for the Stage B paragraph, and the distinction from `config_conflicts_total()` is not stated next to these knobs.
- README: rows exist at `README.md:651-652` (Settings at a glance), `:701-706` (Parameters), `:2666-2723` (THP section, bullets and illustrative `text` block), `:2776-2777`, `:2857` (when-to-use row for dense Large; `:2677` covers realloc chains). GAP: both realloc-knob README rows (`README.md:652`, `README.md:706`) open bold `**` in the default cell and never close it (`| \`.huge_page_realloc_min_bytes\` (**implemented; measured in P410; still opt-in, default \`None\`)`).
- CHANGELOG: entries exist (`CHANGELOG.md:167` for the #410 knob; P353/P316/P415 entries for the global minimum, e.g. `CHANGELOG.md:259`).
- Tests: `tests/p410_realloc_move_thp_min.rs` (default tuple, `0`/`1` boundary pack, first-publication conflicts == 0 at `:66`, `:99`, real realloc ReallocMove advice positive control), `tests/p410_realloc_move_thp_min_above_size.rs` (above-threshold negative), `tests/j13b_thp_tuple_codec.rs:70-85` (`Some(0)`, `Some(4 MiB)`, `usize::MAX` roundtrip, presence flag bit 22 / word 5), `tests/j13b_thp_publish_first_wins.rs:31-107` (conflict count on second differing publication — for the legacy knobs only). GAP: no second-differing-publication conflict test for `huge_page_realloc_min_bytes` itself (the legacy-knob test's candidate list at `tests/j13b_thp_publish_first_wins.rs:48-76` does not include it; `tests/p410_realloc_move_thp_min.rs` asserts conflicts == 0 only for the first publication).
- `docs/USER_FLAGS_AUDIT.md`: a row for `huge_page_block_min_bytes` exists (`:57`); GAP: NO row for `huge_page_realloc_min_bytes` (the table `:44-75` predates task #410).
- Measured evidence currency: the docs cite P410 direct-call numbers only; the installed-`#[global_allocator]` P609 numbers (GENERATED `deltas` block here) are not yet cited (optional doc refresh, not a measurement change).

## Preregistered next-step outcomes X/Y/Z with the verdict

Preregistered HERE, before any new measurement:

- **X — kernel/fault path dominates the `sefer_hpbmin1`-vs-`mi` warm residual** -> next step: a NEW preregistered fault-path diagnostic slot **P617** for realloc (not a repeat of P609: the record form gains the split fields): arms = the existing handles (`sefer`, `sefer_rmmin1`, `sefer_hpbmin1`) plus `mi` rebuilt as a same-shape diagnostic judge (the frozen P454 `mi` record lacks `user_ms`/`kernel_ms`/`faults`), with CAND-1/CAND-2/CAND-3 as experimental judge arms if the owner wants them; scenarios `realloc_x2_warm` primary + `realloc_x2_cold`/`realloc_x1p25` controls; n=80 paired reps, seed `rep * 7 + 3`; substantial = >= 10% on the UPPER bound of the paired 95% interval ratio vs the relevant base; read the exact fault counters (`minflt`/`majflt` deltas over the timed window) plus `user_ms`/`kernel_ms` (10 ms quantized), `anon_huge_pages_kib`, advice attempts and the path census; no `Cargo.toml` edits (arms are example binaries in the existing `production internals bench-internals` features); collection emulator contract as in P610/P615 (`--emul` shell emulation run via `python -B -I -X utf8` by path, RESULT-preamble raw records, block-local positions 1..4, `order.txt` with the arm order per block, identity parsed by basename).
- **Y — user space dominates** -> a different lever class (instructions on the realloc path, copy volume of `ReallocMove`) -> a separate design; NOT selected.
- **Z — data insufficient** (the split fields are missing) -> extend the diagnostic record first: add `user_ms`, `kernel_ms`, `faults` (exact `minflt`/`majflt`) deltas over the timed window to the installed-`#[global_allocator]` record for ALL FOUR arms (including a rebuilt same-shape `mi` diagnostic arm), keep the paired timing series and oracles O1-O3, and keep the same four-arm x three-scenario matrix as a NEW preregistration with owner-reviewed criteria (P609's do-not-repeat, `docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:351-365`).
- **VERDICT: Z.** `user_ms`, `kernel_ms` and `faults` are absent from every P609 record (GENERATED `inventory` block: 0/960 each; GENERATED `residual` block: outcome Z). The residual cannot be attributed to the kernel/fault path or to user space from these records; the archived data show only that the existing knob arms differ from plain `sefer` by +1 fresh-advice attempt/rep and 4096 vs 0 KiB AnonHugePages while their path census is identical, and that a substantial remaining gap vs `mi` persists (GENERATED `deltas` block).

## Confounds and limits

- Diagnostic records: the counters/coverage fields are exact per-rep values with n=80 but NO intervals (medians and [min..max] only); the timing ratios DO have paired Student-t 95% intervals (df = 79) from the clean series — power for the kernel/user split is zero because the fields do not exist.
- ONE host per job and three different hosts (GENERATED `identity` block); hosts and jobs are never pooled, absolute times are never compared across jobs, and the warm/cold/x1p25 cross-job statements are ratio-like, per-job quantities only.
- `anon_huge_pages_kib` is a post-timed-region `/proc/self/smaps_rollup` coverage proxy (read AFTER the timed region), explicitly NOT a page-fault counter (`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:305-307`).
- mimalloc internals are unobservable in this repo (`libmimalloc-sys` from crates.io, not vendored); `mi` is a fixed reference with null counters/observers and no `anon_huge_pages_kib` field (`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_DESIGN.md:34`).
- Times include `bench-internals` instrumentation exactly as P454 reported (`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:38-40`).
- The three CI jobs concluded `failure` because of the slot tool's identity-step `bin.sha256` parse defect; the identity oracle re-evaluated offline passes on the same bytes (`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:69`).
- This readout is analysis-only: no new measurement, no code change, no default change.

## What is NOT established

- The cause of the realloc x2 warm gap (P609's preregistered letter is C5 residual, `docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:319-323`).
- Whether the `sefer_hpbmin1`-vs-`mi` residual is kernel/fault-dominated or user-space-dominated: the required fields are absent (GENERATED `residual` block).
- Any causal mechanism inside mimalloc.
- Any effect of CAND-1/CAND-2/CAND-3 (never measured; hypotheses only).
- Any default change: no outcome of P609 or this readout authorizes one; both knobs stay opt-in.
- Whether the existing knob's warm gain generalizes beyond this workload shape, host class or the installed-global-allocator layer.

## Do not repeat / revisit trigger

- Do NOT re-derive this readout from the same archive — the script's `--check` is the reproduction path.
- Do NOT re-run the P609 four-arm x three-scenario matrix as a standalone question again (`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:351-356`); a next measurement needs a NEW preregistration (with the split fields added) whose criteria letter the owner has explicitly reviewed.
- Do NOT re-run P454's exact three-arm config as a standalone question (`docs/perf/P454_P410_GLOBAL_ALLOCATOR_RESULTS.md:232`); do NOT rerun `phase`; do NOT pool hosts or compare absolute times across jobs; do NOT sample smaps or counters inside the timed region.
- Revisit when: the realloc path, either THP knob's decision logic, or the judge workload changes; when a new preregistration for the split (P617-style) is accepted; or when the P609 record form changes (adding `user_ms`/`kernel_ms`/`faults` would make the split computable).
