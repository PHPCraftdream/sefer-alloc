# Task #222 — paired G1 `regrow` OFF/ON result for `small-pool-adaptive`

Taxonomy: `bench` (measurement). It measures the opt-in feature added by PR #321; nothing in the default build changes.
Elapsed and CPU times on a shared hosted runner; no instruction-count (Ir) claim is made.

## 1. Verdict

**NULL for the stated purpose.** On G1's `regrow` workload the adaptive retention mechanism is not exercised: no
launch of either arm reuses a pooled segment, and the number of segments reserved from the OS is the same in both arms.
The feature is therefore not promoted, and the kernel-time gap of `regrow` against mimalloc is not explained or closed by
it. A small elapsed-time difference exists (section 2) and is reported as such, with its limits (section 4).

## 2. Result

<!-- GENERATED:summary -->
Run `46335026804` on `main` at `2c35b21a99b4ea9bef4f3ce456b7e2cdc3eaa201` (clean tree), AMD EPYC 9V45 96-Core Processor, linux, protocol "A/B/B/A, pairs = one block of 4 launches (A B B A), block value = mean of the 2 same-arm samples", 20 blocks, 80 launches. Workload: G1 `regrow`, seed 1, scale 0.5.

| quantity (mean over 40 launches per arm) | OFF | ON | ON minus OFF | % of OFF |
|---|---:|---:|---:|---:|
| elapsed (ms) | 97.79 | 93.77 | -4.02 | -4.11% |
| kernel time (ms, 10 ms granularity) | 41.00 | 39.50 | -1.50 | -3.66% |
| user time (ms, 10 ms granularity) | 50.25 | 48.50 | -1.75 | -3.48% |
| page faults | 23,758.1 | 23,758.7 | 0.7 | 0.00% |
| segments reserved | 78.0 | 78.0 | 0.0 | 0.00% |
| segments released | 64.0 | 36.0 | -28.0 | -43.75% |
| pooled-segment reuse events | 0.0 | 0.0 | 0.0 | n/a |
| pooled segments after the partial shrink | 0.0 | 0.0 | 0.0 | n/a |
| RSS after the partial shrink (KiB) | 341,268.9 | 341,274.6 | 5.7 | 0.00% |

Paired block statistics on elapsed time (recomputed from the raw block means and equal to the runner's): OFF block mean 97.79 ms, ON 93.77 ms, OFF minus ON 4.02 ms (4.11% of OFF), paired t = 5.41 (df 19, two-sided 95% critical value 2.093), ON faster in 18 of 20 blocks and OFF faster in 2.
<!-- /GENERATED:summary -->

## 3. Did the arms exercise their labelled mechanism?

The runner (`scripts/p222_g1_regrow_paired.mjs`) hard-checks every launch against a path-activation oracle: an ON launch
must reuse at least one pooled segment and hold more than the baseline cap after the partial shrink. That check failed on
block 0, and the script stopped after the 80 launches had run, which is why the workflow's step is red. The raw report was
still written and uploaded, and this report is derived from it. The check is the finding, not a defect of the run.

<!-- GENERATED:oracle -->
| activation check (per launch) | OFF | ON |
|---|---:|---:|
| pooled-segment reuse events greater than 0 | 0 of 40 | 0 of 40 |
| pooled segments after the partial shrink greater than the baseline cap of 4 | 0 of 40 | 0 of 40 |
| resolved adaptive ceiling matches the arm (0 requested / 4 resolved OFF, 32 / 32 ON) | 40 of 40 | 40 of 40 |

Distinct kernel_ms values over all launches: 30, 40, 50.
<!-- /GENERATED:oracle -->

## 4. Reading and limits

- The partial shrink in `regrow` frees every second block, so no segment becomes empty and there is nothing for an empty-segment pool
  to keep. The pool holds no segment after the shrink in either arm, and the regrow phase finds free space inside
  segments that are still live. This follows from the zero counts in section 3; it was not separately traced.
- The reservation count and the fault count are equal in both arms, so the premise that retention avoids re-reserving segments
  is not supported by this workload.
- The ON arm releases fewer segments in total. Where those segments go (they are neither reused nor reserved again) was not traced;
  the elapsed-time difference may come from fewer release calls, but this report does not attribute it.
- `kernel_ms` and `user_ms` come from a 10 ms-granular source here, so the CPU-time rows cannot resolve a difference of a few
  milliseconds. The elapsed rows are the finer instrument.
- One shared hosted runner, one workload shape (seed 1, scale 0.5), one run. A significant paired t on elapsed time does not make
  the difference a product claim, and no default is changed on this evidence.

## 5. Consequence

- `small-pool-adaptive` stays opt-in. A workload in which segments do become empty and are regrown (a full free followed by a
  regrow) is the only place the mechanism could matter; there is no measurement of one yet.
- The `regrow` kernel-time gap needs a different lever. `#229` (user and kernel time on a real machine) is the next place to look.

## 6. Reproduction

1. `gh workflow run p222-g1-paired --ref main` (manual, `.github/workflows/p222-g1-paired.yml`), or use the committed
   `P222_paired_46335026804_report.json.gz` directly.
2. `node scripts/p222_paired_report.mjs --check` re-derives every number above from that file. The script recomputes the paired
   statistics and asserts them against the runner's, and asserts that the oracle counts are the ones the text above relies on.

## 7. Dated clarifier (2026-12-03, task #282)

Section 5's "`small-pool-adaptive` stays opt-in" recorded the verdict at measurement time (run `46335026804`). Task #282 has since promoted the feature into `production`; that promotion is NOT based on this report — it rests on the P276 RP2 remote-free drain evidence, whose workload shape (segments that empty and regrow) is exactly the shape §5 identified as the only place the mechanism could matter. The NULL verdict above remains valid for the G1 `regrow` workload and is unchanged; the numbers in this report are not re-measured or re-verified under the promoted bundle.
