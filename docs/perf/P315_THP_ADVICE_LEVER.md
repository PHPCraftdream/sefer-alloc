# P315 — huge-page advice for blocks of 2 MiB and more cuts the realloc chain by 1.4 to 2 times; lowering the minimum to 1 MiB does nothing for 1 MiB blocks

`bench` — measurement only. This report changes no code, no default and no feature. P314 (`docs/perf/P314_HUGE_PAGES_AND_GATE_SAME_HOST.md`) found that mimalloc's working set is backed by transparent huge pages under the system mode `madvise` and Sefer's is not. This report tests, without any product change, the lever the README points to: the probe's new arm `sefer-thp` is the same `SeferAlloc` configured through the public config with `huge_page_mode(Always)` and `huge_page_block_min_bytes(1 MiB)` (the shipped default minimum is larger), against the default `sefer` and mimalloc, on the six cells of the P313 probe. Three runs on three host types: run 1 AMD EPYC 9V45 (`47656198306`), run 2 Intel Xeon 6975P-C (`47657411299`), run 3 AMD EPYC 7763 (`47657415350`); THP `madvise`, `production,alloc-stats,internals` build, 972 launches per run (six permutations of the three arms per cell and repetition, nine repetitions). The decision to change a default stays with the owner.

## 0. Verdict

Ratios are geometric means of nine paired repetitions with a 95% interval; below 1 the first named arm is faster. The cross-run tables of section 2 are derived by `docs/perf/p315/p315_summary.mjs` from the three committed per-run reports and the raw records.

1. **The configuration was applied and verified.** On all 324 `sefer-thp` launches of each run, the resolved tuple and the runtime tuple equal the request (`Always`, 1048576 B minimum, budget 0), and the registry config-conflict and THP tuple-conflict deltas are zero. A launch that disagreed would have aborted.
2. **For blocks of about 1 MiB the lowered minimum changes nothing.** `alloc_zeroed` 1 MiB: the advised bytes of every `sefer-thp` launch are 0, the timed faults and the huge-page residency are those of the default arm (timed minor faults of the two Sefer arms warm 16129 or 16130 and fresh 33782 or 33783, against 25 and 74 for mimalloc; `AnonHugePages` 0 for both Sefer arms against 98304 and 143360 KiB for mimalloc, in every run), and `sefer-thp` / `sefer` is 1.011 [1.000; 1.022], 0.999 [0.994; 1.004], 0.999 [0.994; 1.004] warm and 1.002 [0.984; 1.020], 0.996 [0.983; 1.009], 0.994 [0.991; 0.998] fresh (runs 1 to 3). **Cause, from the source:** `ThpAdvice::extent` advises the 2 MiB-aligned prefix of the payload span, `floor(span / 2 MiB) * 2 MiB`, so a span of about 1 MiB yields no advice whatever the minimum. A huge page needs a whole 2 MiB, so a block below 2 MiB cannot be covered by advising its own range.
3. **For the x2 chain up to 4 MiB the advice works, on all three host types.** Advised bytes 4194304 per launch; timed minor faults 588 (cold) and 489 (warm) against 1099 and 1000 for the default arm and 8 and 3 for mimalloc; `AnonHugePages` at the end of the phase 4096 KiB against 0 (default) and 18432 KiB (mimalloc). `sefer-thp` / `sefer`: cold 0.555 [0.547; 0.562], 0.798 [0.775; 0.822], 0.555 [0.544; 0.567]; warm 0.515 [0.495; 0.537], 0.724 [0.694; 0.754], 0.506 [0.492; 0.519] (runs 1 to 3).
4. **Against mimalloc the lever closes most of the realloc gap of P308 and P314.** `sefer-thp` / mimalloc, x2 chain, cold: 0.712 [0.696; 0.728], 0.522 [0.500; 0.545], 0.729 [0.709; 0.749] (faster than mimalloc on all three); warm: 1.244 [1.217; 1.272], 0.852 [0.808; 0.899], 1.189 [1.153; 1.225] (slower by a quarter or a fifth on the two AMD hosts, faster on the Intel host). The default arm's warm ratio to mimalloc on the same runs is the quotient of the two tables, about 2.4 on the AMD hosts (consistent with P314).
5. **The price is resident set, and it is small here.** Timed resident-set delta of the x2 chain: 4432 KiB (cold) and 4140 KiB (warm) against 2388 and 2096 KiB for the default arm, one huge page more. This slot does not measure the cost the existing judges measure (P290: under system `always`, wild-touch workloads rose from 123 to 1126 MiB), so it cannot support a default change by itself.
6. **The x1.25 chain (ends at 94 KiB) is not affected and its gap is host-dependent.** `sefer-thp` / `sefer` 0.991, 1.003, 0.965 (cold) and 0.999, 0.971, 1.010 (warm); against mimalloc the default-equivalent ratio is above 1 on the two AMD hosts (cold 1.388 [1.306; 1.475] and 1.543 [1.458; 1.632]; warm 1.348 [1.285; 1.415] and 1.527 [1.465; 1.591]) and below 1 on the Intel host (0.735 [0.680; 0.793] and 0.627 [0.599; 0.656]). This is the small-block realloc path; no THP lever applies; it is a separate target on AMD hosts.
7. **What this means for the owner's decision.** Lowering `huge_page_block_min_bytes` to 2 MiB or 4 MiB would give, for blocks from 2 MiB up, the measured effect of items 3 and 4 at a cost of one huge page of resident set per such block; the evidence does not cover the sparse-touch workloads that motivated the 8 MiB default, so the wild and phase judges must run first. For blocks between 1 MiB and 2 MiB, which is where the `alloc_zeroed` 1 MiB gap of P311 and P314 lives, advising does not work with the present policy and a different construction would be needed (for example advising the whole 4 MiB-aligned reservation, or packing such blocks into shared huge-page-backed spans); its resident-set cost is not measured. **No default is changed here.**
8. **Not measured:** the existing wild and phase judges with the lower minimum, the installed `#[global_allocator]` path, and any hosts beyond the three; the gate of R34-23 is not part of this slot (it is in P314).

## 1. What was measured

Measurement branch `p315-measure-20261206` (workflow slot `g1-leafpool-paired.yml`, manual dispatch; head `3badc21ebe0e85111bccd873aaf1a51bd3d1666f`, a child of the probe commit whose files PR 414 merges unchanged; the slot's workflow is `docs/perf/p315/measurement_branch.patch`). One `--features production,alloc-stats,internals` release binary for the three arms (one sha256 per run in `data/binary.sha256`); the arm is the first argument (`sefer`, `sefer-thp`, `mi`).

1. **Entry point under test.** Direct `GlobalAlloc` calls on a static allocator object per arm (no `#[global_allocator]`), as in P311 to P314.
2. **Schedule and statistic.** For every cell and repetition, six launch triplets, one per permutation of the three arms, so that each arm launches twice in each position; per-repetition ratio of the arm means, then the geometric mean over nine repetitions with a 95% t interval on the logs (8 degrees of freedom). The reducer also reports phase medians of faults, resident set and `AnonHugePages` over the 54 launches of each arm and cell.
3. **Config oracle (requested, resolved, conflict delta, isolation).** Requested tuple, resolved tuple, runtime tuple and the conflict, advised and charged deltas are recorded per `sefer-thp` launch and checked by the probe and by the reducer; one process per launch isolates every launch from the others. The advised-bytes row of section 2 is the mechanism-activation evidence (item 2 and 3): the arm took the advice path exactly in the cells where the source says it can.
4. **Oracles of the reducer.** `docs/perf/p313/p313_reducer.py` (shared with P313 and P314; its self-test runs in CI) rejects, among others, a wrong record count or slot sequence, a record whose binary hash is not the identity hash, a `sefer-thp` record with a missing or unequal tuple or a conflict delta, and a report that does not regenerate byte-identically (`--check`). The committed per-run reports regenerate from the committed raw records and equal the reports of the CI jobs.

## 2. Tables

The cross-run tables follow (`docs/perf/p315/p315_summary.md`, byte-identical to the output of `p315_summary.mjs`; CSV `p315_summary.csv` next to it). The full per-run reports with phase tables are `docs/perf/p315/run1/p315_report.md`, `run2/` and `run3/`.

Time ratio sefer-thp / sefer (default configuration), geometric mean [95% CI] (below 1: the THP arm is faster):

| cell | run1 (AMD EPYC 9V45 96-Core Processor) | run2 (Intel(R) Xeon(R) 6975P-C) | run3 (AMD EPYC 7763 64-Core Processor) |
|---|---:|---:|---:|
| z1m-warm | 1.011 [1.000; 1.022] | 0.999 [0.994; 1.004] | 0.999 [0.994; 1.004] |
| z1m-fresh | 1.002 [0.984; 1.020] | 0.996 [0.983; 1.009] | 0.994 [0.991; 0.998] |
| realloc-x2-4mib-copied | 0.555 [0.547; 0.562] | 0.798 [0.775; 0.822] | 0.555 [0.544; 0.567] |
| realloc-x1p25-1mib-copied | 0.991 [0.956; 1.027] | 1.003 [0.951; 1.057] | 0.965 [0.922; 1.010] |
| realloc-x2-4mib-copied-warm | 0.515 [0.495; 0.537] | 0.724 [0.694; 0.754] | 0.506 [0.492; 0.519] |
| realloc-x1p25-1mib-copied-warm | 0.999 [0.964; 1.035] | 0.971 [0.935; 1.008] | 1.010 [0.969; 1.052] |

Time ratio sefer-thp / mimalloc, geometric mean [95% CI]:

| cell | run1 (AMD EPYC 9V45 96-Core Processor) | run2 (Intel(R) Xeon(R) 6975P-C) | run3 (AMD EPYC 7763 64-Core Processor) |
|---|---:|---:|---:|
| z1m-warm | 0.986 [0.971; 1.002] | 1.075 [1.058; 1.092] | 1.217 [1.208; 1.226] |
| z1m-fresh | 1.106 [1.087; 1.125] | 1.045 [1.030; 1.060] | 1.288 [1.280; 1.296] |
| realloc-x2-4mib-copied | 0.712 [0.696; 0.728] | 0.522 [0.500; 0.545] | 0.729 [0.709; 0.749] |
| realloc-x1p25-1mib-copied | 1.388 [1.306; 1.475] | 0.735 [0.680; 0.793] | 1.543 [1.458; 1.632] |
| realloc-x2-4mib-copied-warm | 1.244 [1.217; 1.272] | 0.852 [0.808; 0.899] | 1.189 [1.153; 1.225] |
| realloc-x1p25-1mib-copied-warm | 1.348 [1.285; 1.415] | 0.627 [0.599; 0.656] | 1.527 [1.465; 1.591] |

Mechanism evidence, sefer-thp launches: distinct values of `advised_bytes_delta` and `charged_bytes_delta` per cell (bytes):

| cell | run1 (AMD EPYC 9V45 96-Core Processor) | run2 (Intel(R) Xeon(R) 6975P-C) | run3 (AMD EPYC 7763 64-Core Processor) |
|---|---:|---:|---:|
| z1m-warm | 0 | 0 | 0 |
| z1m-fresh | 0 | 0 | 0 |
| realloc-x2-4mib-copied | 4194304 | 4194304 | 4194304 |
| realloc-x1p25-1mib-copied | 0 | 0 | 0 |
| realloc-x2-4mib-copied-warm | 4194304 | 4194304 | 4194304 |
| realloc-x1p25-1mib-copied-warm | 0 | 0 | 0 |
| z1m-warm (charged) | 0 | 0 | 0 |
| z1m-fresh (charged) | 0 | 0 | 0 |
| realloc-x2-4mib-copied (charged) | 0 | 0 | 0 |
| realloc-x1p25-1mib-copied (charged) | 0 | 0 | 0 |
| realloc-x2-4mib-copied-warm (charged) | 0 | 0 | 0 |
| realloc-x1p25-1mib-copied-warm (charged) | 0 | 0 | 0 |

Timed phase, Sefer default / sefer-thp / mimalloc: minor faults, resident-set delta (KiB) and `AnonHugePages` at the end of the phase (KiB):

| cell, quantity | run1 (AMD EPYC 9V45 96-Core Processor) | run2 (Intel(R) Xeon(R) 6975P-C) | run3 (AMD EPYC 7763 64-Core Processor) |
|---|---:|---:|---:|
| z1m-warm, minor faults | 16130 / 16129 / 25 | 16130 / 16130 / 25 | 16129 / 16129 / 25 |
| z1m-warm, RSS delta KiB | 64516 / 64516 / 27332 | 64516 / 64516 / 27284 | 64516 / 64516 / 27288 |
| z1m-warm, AnonHugePages end KiB | 0 / 0 / 98304 | 0 / 0 / 98304 | 0 / 0 / 98304 |
| z1m-fresh, minor faults | 33783 / 33782 / 74 | 33783 / 33783 / 74 | 33782 / 33782 / 74 |
| z1m-fresh, RSS delta KiB | 131644 / 131640 / 140004 | 131644 / 131644 / 139940 | 131640 / 131640 / 139946 |
| z1m-fresh, AnonHugePages end KiB | 0 / 0 / 143360 | 0 / 0 / 143360 | 0 / 0 / 143360 |
| realloc-x2-4mib-copied, minor faults | 1099 / 588 / 8 | 1099 / 588 / 8 | 1099 / 588 / 8 |
| realloc-x2-4mib-copied, RSS delta KiB | 2388 / 4432 / 14340 | 2388 / 4432 / 14340 | 2388 / 4432 / 14340 |
| realloc-x2-4mib-copied, AnonHugePages end KiB | 0 / 4096 / 18432 | 0 / 4096 / 18432 | 0 / 4096 / 18432 |
| realloc-x2-4mib-copied-warm, minor faults | 1000 / 489 / 3 | 1000 / 489 / 3 | 1000 / 489 / 3 |
| realloc-x2-4mib-copied-warm, RSS delta KiB | 2096 / 4140 / 6144 | 2096 / 4140 / 6144 | 2096 / 4140 / 6144 |
| realloc-x2-4mib-copied-warm, AnonHugePages end KiB | 0 / 4096 / 18432 | 0 / 4096 / 18432 | 0 / 4096 / 18432 |


## 3. Reproduction

1. `gh workflow run g1-leafpool-paired.yml --ref p315-measure-20261206` (the branch is deleted after this report; re-create it by applying `docs/perf/p315/measurement_branch.patch` to the parent commit of its head, then dispatch).
2. Download the artifact into an empty directory and run `python3 docs/perf/p313/p313_reducer.py <dir>/raw.jsonl.gz --report p315_report.md`.
3. Check a committed run: `python3 docs/perf/p313/p313_reducer.py docs/perf/p315/run1/data/raw.jsonl.gz --check --report docs/perf/p315/run1/p315_report.md`; the cross-run tables: `node docs/perf/p315/p315_summary.mjs --dir docs/perf/p315 --check docs/perf/p315`.
