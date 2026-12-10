# P415 — Huge page size thresholds on `large_dense` and `large` (measurement-only)

**Status: measurement-only `bench` evidence.** This report documents the P415 slot run; it changes no runtime code and no shipped default. The user-set size knobs (`huge_page_block_min_bytes`, `huge_page_realloc_min_bytes`) are unchanged and remain opt-in. Companion digest CSV: [`P415_HUGE_PAGE_SIZE_THRESHOLDS_RESULTS_summary.csv`](P415_HUGE_PAGE_SIZE_THRESHOLDS_RESULTS_summary.csv); raw records, host identity and the digest script are under `docs/perf/p415/`.

## 1. Question and scope

Task #385 (owner decision of 2026-12-10: the user, not a bare flag, chooses the huge-page size). Question: how much does a global minimum Large size for the huge-page hint (arms `sefer_thp4` = 4 MiB, `sefer_thp2` = 2 MiB; `Always` mode at requested-size minima, payload-prefix/both extent, as defined by the judge) change time and peak RSS against the default `sefer` arm and against mimalloc (`mi`), on the two Large scenarios `large_dense` (many live Large blocks) and `large` (sparse Large blocks). This does not test any maximum knob.

**Entry point under test:** direct allocator calls from the G1 judge (`examples/g1_wild_judge`), a synthetic direct-call workload, not a `#[global_allocator]` production chain. Build: `production internals bench-internals alloc-decommit` (instrumented; the same binary serves all four arms of a job, so any instrumentation cost is common to the arms).

## 2. Run and source identity

- CI run `48550673375` (manual dispatch of the slot copied from `docs/perf/p415/p415_slot.yml` over the measurement workflow on a throwaway branch). Slot source commit `56e52eedf3acdd5b1cca5e9442506ed941fd4f7b` (throwaway branch `p415-slot-20261210`, kept on the remote as source identity), base `538e28f433af63b12c912c7f8b34a4c1596a38ae` (`main` with the slot draft and the size-knob documentation merged). The measured tree differs from the base only in the workflow file.
- One job and one host per scenario: `large` and `large_dense`, both AMD EPYC 7763 (4 logical cores) but on different runner kernels (`7.0.0-1020-azure` and `7.0.0-1024-azure`); THP `madvise`. All four arms of a job run in rotation on that host (20 paired repetitions, one binary). **Paired comparisons are valid only inside a job; the two jobs are never pooled.**
- Per-job binary hash, host identity and smoke records are in `docs/perf/p415/results/<scenario>-48550673375/`. Raw records are stored gzip-compressed (`raw.jsonl.gz`, source SHA-256 in `raw.jsonl.sha256`) per the repository storage policy; no binary is included.
- Validation inside the slot (fail closed): exactly 80 records per job (20 repetitions x 4 arms), one checksum and one `ops` value per scenario; no failure file content (`failures.txt` is empty in both jobs).

## 3. Method

Time metric: root `ns_per_op` of the judge record. Intervals: per-repetition log ratio, geometric mean, two-sided Student-t 95% (df = 19). Memory: medians of root `peak_rss` against `sefer`; the memory rule is violated only when the peak RSS ratio is above 1.10 AND the delta is above 64 MiB. All tables below are generated from the committed records by `docs/perf/p415/p415_results_digest.py`; nothing is transcribed by hand.

<!-- BEGIN GENERATED P415 RESULTS (docs/perf/p415/p415_results_digest.py, verbatim) -->
### Generated P415 measurement digest (recomputed from committed raw records)

Paired geometric means of root ns_per_op with 95% Student-t intervals over per-rep log ratios (20 pairs per scenario, one host per scenario job; hosts are NOT pooled).
Memory: medians of root peak_rss against `sefer`; violation iff ratio > 1.10 AND delta > 64 MiB.

#### large
cpu: AMD EPYC 7763 64-Core Processor (4 logical cores); kernel: Linux 7.0.0-1020-azure x86_64 GNU/Linux; pairs: 20

| arm | time / sefer [95% CI] | time / mi [95% CI] | peak RSS median MiB | RSS / sefer | delta MiB | memory rule | faults median | anon huge peak median MiB |
|---|---|---|---:|---:|---:|---|---:|---:|
| sefer | 1.0000 [1.0000; 1.0000] | 0.6648 [0.6555; 0.6742] | 527.9 | 1.0000 | 0.0 | ok | 4412 | 510.0 |
| sefer_thp4 | 1.1167 [1.0984; 1.1353] | 0.7423 [0.7326; 0.7522] | 626.9 | 1.1876 | 99.0 | VIOLATION | 4229 | 610.0 |
| sefer_thp2 | 1.1653 [1.1483; 1.1826] | 0.7747 [0.7629; 0.7866] | 680.8 | 1.2898 | 153.0 | VIOLATION | 3689 | 666.0 |
| mi | 1.5043 [1.4832; 1.5257] | 1.0000 [1.0000; 1.0000] | 1228.3 | 2.3269 | 700.4 | VIOLATION | 841 | 1224.0 |

#### large_dense
cpu: AMD EPYC 7763 64-Core Processor (4 logical cores); kernel: Linux 7.0.0-1024-azure x86_64 GNU/Linux; pairs: 20

| arm | time / sefer [95% CI] | time / mi [95% CI] | peak RSS median MiB | RSS / sefer | delta MiB | memory rule | faults median | anon huge peak median MiB |
|---|---|---|---:|---:|---:|---|---:|---:|
| sefer | 1.0000 [1.0000; 1.0000] | 2.8187 [2.7722; 2.8660] | 1944.2 | 1.0000 | 0.0 | ok | 203912 | 1232.0 |
| sefer_thp4 | 0.9190 [0.9017; 0.9366] | 2.5903 [2.5256; 2.6566] | 1944.2 | 1.0000 | 0.0 | ok | 168655 | 1356.0 |
| sefer_thp2 | 0.8712 [0.8620; 0.8805] | 2.4556 [2.4177; 2.4942] | 1944.2 | 1.0000 | 0.0 | ok | 152302 | 1412.0 |
| mi | 0.3548 [0.3489; 0.3607] | 1.0000 [1.0000; 1.0000] | 1810.3 | 0.9311 | -133.9 | ok | 1132 | 1806.0 |

<!-- END GENERATED P415 RESULTS -->

## 4. Reading of the results

OBSERVED (numbers above):

1. **`large_dense`: lower thresholds help a little, at no memory cost.** `sefer_thp4` is faster than `sefer` by about 8% and `sefer_thp2` by about 13% (intervals exclude 1); peak RSS is identical to `sefer` (ratio 1.0000, delta 0 MiB); page faults drop by about 17% and 25% and the huge-page-backed resident peak grows by about 124 and 180 MiB. The memory rule is not violated.
2. **`large_dense` is not brought near parity by size alone.** On this host `sefer` is about 2.8 times slower than `mi`; with `sefer_thp2` it is still about 2.5 times slower. A user-chosen threshold explains at most a small part of the gap (the target is a ratio of at most 1.10).
3. **`large`: lower thresholds hurt.** `sefer_thp4` is about 12% and `sefer_thp2` about 17% slower than `sefer` (intervals exclude 1), and peak RSS grows by about 99 and 153 MiB (ratios 1.19 and 1.29): both arms violate the memory rule. `sefer` itself is faster than `mi` on `large` (about 0.66 on this host), and still faster with the thresholds.

INFERRED (not separately measured): the opposite signs on the two scenarios fit the documented trade of the knob: a low minimum makes every Large block of that size resident as huge pages, which pays off when many of those blocks are live together (`large_dense`) and costs memory and fault work when they are sparse (`large`). The data here show the sign and size of the effect; they do not isolate the mechanism.

## 5. Consequences

- No default changes. A global 2 or 4 MiB minimum is not safe as a default (`large` violates the memory rule), which agrees with P353 and P410. The user-set size remains the correct form of the control; the README section "How to choose a threshold for your workload" already tells the user to pick the size from the workload.
- The user guidance can now quote one measured example: for a workload shaped like `large_dense`, a 2 MiB minimum bought about 13% time at no peak-RSS cost on one hosted AMD EPYC 7763 runner; for a sparse workload shaped like `large` it cost about 17% time and 153 MiB. These figures are from one host per scenario and must not be read as a general rule.
- `large_dense` parity with `mi` needs another lever; the remaining open candidates are in the `docs/perf/OPEN_ITEMS.md` #363 card (for example the opt-in idle release of the retained cache designed in P416).

## 6. Limits of this evidence

One slot run, one job (host) per scenario, 20 pairs; no repeat on other hosts and no other thresholds (for example 8 MiB and above, or per-origin settings). Direct-call judge on an instrumented build, not a `#[global_allocator]` chain. The `sefer` arm of `large_dense` is 2.8 times `mi` here but 1.78 times on the Intel host of P410: absolute `mi` ratios are host-dependent and must not be compared across jobs.
