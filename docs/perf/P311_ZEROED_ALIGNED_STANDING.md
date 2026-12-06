# P311 — zeroed and aligned allocation against mimalloc: faster or at par almost everywhere, one named loss (1 MiB `alloc_zeroed`, fresh)

`bench` — measurement only. This report changes no code, no default and no feature. The census and P308 had no judge for `alloc_zeroed` (the calloc shape) or for aligned allocation at 64 B and 4096 B; the judge `examples/p311_zeroed_aligned_judge.rs` (merged with PR 404) closes that gap, and this is its first paired run against mimalloc.

## 0. Verdict

Time ratios Sefer / mimalloc, geometric mean of nine paired repetitions with a 95% interval (a ratio below 1 means Sefer is faster). One workflow run (`47614303900`) on one hosted machine (AMD EPYC 9V74, THP `madvise`), `production` build, 504 launches.

1. **`alloc_zeroed` 16 B, 256 B and 4 KiB: faster or at par.** Warm (64 live blocks, one replaced per operation): 16 B 0.813 [0.750; 0.882], 256 B 0.803 [0.689; 0.937], 4 KiB 0.673 [0.614; 0.737]. Fresh (batches of 128 new blocks, all live before any is freed): 4 KiB 0.632 [0.565; 0.706]; 16 B 0.937 [0.840; 1.045] and 256 B 0.992 [0.891; 1.104] are at par (the interval contains 1).
2. **`alloc_zeroed` 1 MiB: faster warm, slower fresh.** Warm 0.859 [0.831; 0.888]; **fresh 1.139 [1.111; 1.169]** (13.9% slower) — the only cell of the fourteen where Sefer is significantly slower.
3. **Aligned allocation at 4 KiB: 2.6 to 3.1 times faster** (the reciprocals of the four ratios 0.324 to 0.380). (4 KiB, align 64) warm 0.380 [0.352; 0.412], fresh 0.328 [0.293; 0.367]; (4 KiB, align 4096) warm 0.324 [0.287; 0.365], fresh 0.330 [0.284; 0.383]. (64 B, align 64) is at par: warm 0.903 [0.769; 1.061], fresh 1.108 [0.983; 1.248].
4. **The 1 MiB loss is system time, not user time.** The `wait4` medians of the child (second table of section 2) show, for fresh, 37632 minor faults and 0.0630 s of system CPU for Sefer against 172 faults and 0.0075 s for mimalloc, while Sefer's user CPU is lower (0.1553 s against 0.1755 s); warm shows the same shape (21056 against 171 faults). The judge itself touches two pages of each 1 MiB block, so the faults are the allocator's. **Computed:** those figures. **Not established:** why Sefer takes so many faults (the candidates are pages returned to the kernel on free and faulted in again on the next allocation, or zeroing of memory the kernel already supplied as zero); a follow-up investigates it.
5. **Not measured:** the installed `#[global_allocator]` path (the judge calls the allocator objects directly, section 1), other machines, and any memory axis beyond the `wait4` columns: the peak-resident-set column of the small cells is the Python driver's resident set (21548 KiB in both arms) and carries no information; only the two 1 MiB rows differ between arms (warm 68534 against 144496 KiB, fresh 134294 against 146548 KiB, both including the same driver floor).

## 1. What was measured

Measurement branch `p311-measure-20261206` (workflow slot `g1-leafpool-paired.yml`, manual dispatch; head `86d231a54d1d6f2dc0c624b1a2746dd88378cc8a`, a child of the judge commit that PR 404 merged; the slot's workflow, driver and reducer as they ran are `docs/perf/p311/measurement_branch.patch`). One `--features production` release build of the example, one binary for both arms (sha256 `6190643364f00135139adb8d17c9814a0613d663ebcf9ba9e16e6aa8973c9f37`, recorded in `data/bin.sha256`; the reducer rejects a second hash); the arm is the first command-line argument.

1. **Entry point under test.** `GlobalAlloc::alloc_zeroed`, `GlobalAlloc::alloc` and `GlobalAlloc::dealloc` called directly on a static `SeferAlloc` and a static `MiMalloc` (no `#[global_allocator]`, no wrapper, no `Vec`/`Box`), the same shape as the direct-call comparison in `benches/global_alloc.rs`. This is the trait implementation that an installed `#[global_allocator]` calls, but the installed path also routes `std` containers through it; this report does not claim anything about that wider path.
2. **Cells.** `alloc_zeroed` with `Layout{16, 256, 4096, 1048576 B; align 1}`, and `alloc` with `Layout{64 B, align 64}`, `{4096 B, align 64}`, `{4096 B, align 4096}`, each in two modes: warm and fresh (definitions in section 0). The number of timed alloc/free pairs is a function of the cell and identical for both arms and both modes: 655360 (16 B, 256 B, 64 B), 163840 (4 KiB cells), 5120 (1 MiB).
3. **Identical work, observed.** Inside the timed region each block is read or written minimally: two 8-byte words read back from a zeroed block (head and tail), or the first and last byte written and read back for an aligned block, plus one mask test of the alignment; the result is folded into a checksum that must be identical across the four launches of a pair. Outside the timed region, before timing, the judge checks every byte of freshly zeroed blocks of the cell's size and every returned pointer's alignment, and aborts on a violation.
4. **Schedule and statistic.** Nine repetitions per cell and mode, four launches per repetition (odd repetitions Sefer, mimalloc, mimalloc, Sefer; even repetitions the reverse), one process per launch, `wait4` resource usage per child. Per cell, the ratio of the two arms' mean `ns/op` in each repetition, then the geometric mean over the nine repetitions with a 95% t interval on the logs (8 degrees of freedom).
5. **Oracles of the reducer.** Its self-test (a synthetic 504-record fixture with negative controls) rejects a missing or duplicated launch, a wrong arm order or order label, a checksum differing across arms, wrong `ops` for the cell, zero or non-finite `ns/op`, a non-zero child exit, zero `wait4` CPU or resident set, a second binary hash, wrong judge schema or echo, a non-canonical checksum, a bad THP mode and a missing identity hash; the committed tables regenerate byte-identically from the raw records (`--check`). A first revision of the reducer printed `NaN` for the resident-set median (a fractional index into an even-sized sample); it was fixed and an assertion on finiteness added before these tables were produced.
6. **No lever is judged here.** This is a standing comparison, not a test of a feature, so no path-activation oracle applies; the validation pass above proves the arms did the same work (zero-filled memory, aligned pointers, equal checksums), not that a particular Sefer code path ran.

## 2. Tables

The reducer's tables follow (`docs/perf/p311/p311_report.md`, byte-identical; the CSV `p311_report.csv` is committed next to it).

Derived only from the raw JSONL + machine identity of workflow
`.github/workflows/g1-leafpool-paired.yml` (measurement slot). One release
`--features production` binary; both arms are runtime arguments of the SAME
binary (single sha256 — no differing arm binary hashes). Ratio > 1 means
Sefer slower (ns/op per alloc/free pair).
HEAD `86d231a54d1d6f2dc0c624b1a2746dd88378cc8a`, rustc `rustc 1.100.1 (20ddd0171 2026-11-25)`, CPU: model name	: AMD EPYC 9V74 80-Core Processor, OS: Linux runnervm5g69j 7.0.0-1020-azure #21-Ubuntu SMP PREEMPT Tue Oct 27 22:34:38 UTC 2026 x86_64 GNU/Linux, THP madvise (recorded).
9 repetitions, 4 launches per (cell, rep): odd reps sefer,mi,mi,sefer;
even reps mi,sefer,sefer,mi. Paired per-rep log ratios of arm means;
geometric mean with 95% two-sided Student-t interval (df 8, t=2.306).
Peak RSS is the wait4 ru_maxrss of the child; it includes the resident set of the launching driver as a floor shared by both arms, so compare the arms within a row only.

| cell | ns/op Sefer | ns/op mi | ratio Sefer/mi gm [95% CI] | peak RSS median Sefer/mi (KiB) |
|---|---:|---:|---:|---:|
| z16/warm | 11.995 | 14.845 | 0.813 [0.750; 0.882] | 21548 / 21548 |
| z16/fresh | 12.967 | 14.003 | 0.937 [0.840; 1.045] | 21548 / 21548 |
| z256/warm | 10.799 | 13.669 | 0.803 [0.689; 0.937] | 21548 / 21548 |
| z256/fresh | 12.378 | 12.535 | 0.992 [0.891; 1.104] | 21548 / 21548 |
| z4096/warm | 44.297 | 66.188 | 0.673 [0.614; 0.737] | 21548 / 21548 |
| z4096/fresh | 52.207 | 83.423 | 0.632 [0.565; 0.706] | 21548 / 21548 |
| z1048576/warm | 25585.087 | 29801.791 | 0.859 [0.831; 0.888] | 68534 / 144496 |
| z1048576/fresh | 38674.141 | 33941.968 | 1.139 [1.111; 1.169] | 134294 / 146548 |
| a64x64/warm | 9.547 | 10.585 | 0.903 [0.769; 1.061] | 21548 / 21548 |
| a64x64/fresh | 11.107 | 10.041 | 1.108 [0.983; 1.248] | 21548 / 21548 |
| a4096x64/warm | 10.456 | 27.349 | 0.380 [0.352; 0.412] | 21548 / 21548 |
| a4096x64/fresh | 17.908 | 54.941 | 0.328 [0.293; 0.367] | 21548 / 21548 |
| a4096x4096/warm | 9.998 | 31.256 | 0.324 [0.287; 0.365] | 21548 / 21548 |
| a4096x4096/fresh | 17.829 | 54.866 | 0.330 [0.284; 0.383] | 21548 / 21548 |

Per-launch wait4 medians over the 18 launches of a cell (9 repetitions x 2 launches per arm); minor faults and CPU of the whole child process, including the validation pass and the setup outside the timed region.

| cell | user CPU s Sefer / mi | system CPU s Sefer / mi | minor faults Sefer / mi |
|---|---:|---:|---:|
| z16/warm | 0.0078 / 0.0088 | 0.0010 / 0.0010 | 124 / 102.5 |
| z16/fresh | 0.0085 / 0.0083 | 0.0010 / 0.0010 | 123.5 / 103 |
| z256/warm | 0.0074 / 0.0084 | 0.0009 / 0.0010 | 133 / 103 |
| z256/fresh | 0.0083 / 0.0081 | 0.0010 / 0.0010 | 132 / 103 |
| z4096/warm | 0.0074 / 0.0100 | 0.0010 / 0.0010 | 248 / 102 |
| z4096/fresh | 0.0088 / 0.0131 | 0.0010 / 0.0010 | 248 / 101.5 |
| z1048576/warm | 0.1348 / 0.1560 | 0.0345 / 0.0070 | 21056 / 171 |
| z1048576/fresh | 0.1553 / 0.1755 | 0.0630 / 0.0075 | 37632 / 172 |
| a64x64/warm | 0.0061 / 0.0063 | 0.0010 / 0.0010 | 124.5 / 104 |
| a64x64/fresh | 0.0076 / 0.0063 | 0.0005 / 0.0010 | 124 / 103 |
| a4096x64/warm | 0.0019 / 0.0047 | 0.0012 / 0.0010 | 247 / 104 |
| a4096x64/fresh | 0.0030 / 0.0086 | 0.0010 / 0.0010 | 248 / 102.5 |
| a4096x4096/warm | 0.0019 / 0.0048 | 0.0009 / 0.0011 | 247 / 104 |
| a4096x4096/fresh | 0.0031 / 0.0083 | 0.0010 / 0.0010 | 247 / 103 |


## 3. Reproduction

1. Dispatch the workflow on the measurement branch: `gh workflow run g1-leafpool-paired.yml --ref p311-measure-20261206` (the branch is deleted after this report; re-create it by applying `docs/perf/p311/measurement_branch.patch` to the parent commit of its head, then dispatch).
2. Download the artifact into an empty directory and run `node docs/perf/p311/p311_zeroed_aligned_report.mjs --dir <dir> --md p311_report.md --csv p311_report.csv`.
3. Check the committed tables: `node docs/perf/p311/p311_zeroed_aligned_report.mjs --dir docs/perf/p311/data --check docs/perf/p311`; self-test: `node docs/perf/p311/p311_zeroed_aligned_report.mjs --selftest`.
4. Raw per-launch records: `docs/perf/p311/data/raw.jsonl.gz` (504 records), machine identity `docs/perf/p311/data/machine.txt`.
