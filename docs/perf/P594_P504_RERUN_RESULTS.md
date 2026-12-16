# P594 — P504 slot repeat on main before the PR 566 merge (measurement only)

Task: #482 evidence packaging. Measurement-only package; no runtime or default
configuration is changed by this report or its digests.

## What was measured, and where

Run `49699640972` is a repeat of the P504 slot protocol on **main before the
PR 566 merge**. The slot was prepared from then-current main after the P590/P591
work but BEFORE PR 566 merged, so the production feature set at this slot did
NOT yet include `compact-segment-prefix`; the `on` arm enables the feature
explicitly (its archived records are compact-on with payload start 8192 B,
while the `b`/`b2`/`mi` arms are compact-off). The slot is
identified by the immutable slot tag `archive/p594-p504-main-20261216`:

**Allocator layer under test:** the `g1_wild_judge` judge drives every hand
through direct `GlobalAlloc` trait calls (`std::alloc::GlobalAlloc::alloc`/
`dealloc`) dispatched by the explicit arm match in
`examples/g1_wild_judge/dispatch.rs` (`a_alloc`): this run's `b`/`b2`/`on`
hands call `SEFER.alloc(l)` on `sefer_alloc::SeferAlloc` statics and the `mi`
hand calls `MI.alloc(l)` on `mimalloc::MiMalloc`. No `#[global_allocator]`
attribute is registered anywhere in `examples/g1_wild_judge/` (verified
read-only 2026-12-16), so a real `#[global_allocator]` chain is NOT measured by
this package; these results must not be generalized to one.

- slot commit `4589752e4a823f7cf64bbf3ca3f6276b4534ea75` — read-only git
  ancestry (checked 2026-12-16): its parent is the PR 565 merge
  `431515103ab1af8c6d8762543306e87f99afc97d` and it predates the PR 566 merge
  `3c16a95c4681af3742a114990db53f79f488fa83` (merged 2026-12-16T04:37Z)
- slot tree `c78bd2134c01ae36bf74ab695af832efa2e5c325`
- Cargo.lock SHA-256 `d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4`
  (recovered read-only: `git show archive/p594-p504-main-20261216:Cargo.lock | sha256sum`)
- host CPU: **not captured in the archived artifacts**; the run is identified by
  run id plus the immutable slot tag, not by host metadata.

Eight P504 scenarios (`grow64`, `grow1k`, `growmix`, `regrow`, `large`,
`large_dense`, `wild`, `phase`), 10 repetitions per hand (`b`, `b2`, `on`,
`mi`), seed 10, scale 1; 320 raw NDJSON records archived verbatim (8 scenario
files x 4 hands x 10 repetitions; none dropped, none imputed). The P504 slot
yaml runs these eight scenarios as an EIGHT-job matrix, each measurement job on
`ubuntu-latest`; the archive contains no `host`/`lscpu` member and no
per-scenario host identity, so every CPU identity is UNKNOWN from the archived
artifact: the eight scenario cells are eight separate jobs, not one host, and
are never pooled. The archive also contains no CI job log, so the warning count
of the full gate output is not recorded and cannot be verified from the
archived bytes. The P504
protocol and expectations (`docs/perf/p504/p504_results_digest.py`, P504
report) are reused: paired corrected `ns_per_op` on `on/b` with a paired-t
interval on log ratios (df=9, t95=2.262); median peak RSS per arm with the
dual memory rule (ratio > 1.10 AND signed delta > 64 MiB); #443 segment-count
model targets grow64 274/257, growmix 311/292, regrow 156/146 checked on every
repetition. No cross-host pooling: this run is compared against the P504 slot
expectations only through the predeclared targets, never by pooling samples
across runs.

## Provenance and reproduction

- `docs/perf/p594/results/p594-49699640972.tar.gz` — the eight raw NDJSON
  files (no binaries, no stderr), each file's SHA-256 and the archive SHA-256
  in `docs/perf/p594/results/manifest.sha256.json`.

One committed script derives every table below from the archived members only
(it does NOT invoke Node or the production reducer and does NOT read
`.rush/data`):

```
python -B -I docs/perf/p594/p594_results_digest.py --write      # regenerate block + CSV
python -B -I docs/perf/p594/p594_results_digest.py --check      # verify archive, report block and CSV
python -B -I docs/perf/p594/p594_results_digest.py --selftest   # algorithm + tamper selftest
```

## What is NOT proved

- No host identity is archived for this run, so nothing here establishes which
  CPU class the run measured or how it compares across CPU classes.
- The intervals are within-run-only (10 paired repetitions of one job); they do
  not bound run-to-run or CI-to-CI variance.
- Nothing here re-opens the P504 predeclared NO-GO verdict of the original
  slot: that verdict belonged to the original P504 run and criteria, and this
  report makes no GO/NO-GO decision.

## Do not repeat / revisit trigger

Do not re-run this package unless: (a) the compact feature or its layout gates
change again; (b) the P504 slot protocol or the #443 segment-count model
targets change; (c) a future change to the production feature set needs a
post-merge P504-protocol control point.

## PR 566 citation audit

PR 566 (#566, merged 2026-12-16) cites, for the P504 slot (run 49612174155):
"The P504 slot (ten repetitions, instrumented builds) had point estimates
below 1.00 in all eight cells with five upper bounds above 1.00, which is why
its predeclared criterion C2 reported NO-GO." That citation describes the
ORIGINAL P504 run and is verified by the committed P504 package
(`docs/perf/p504/p504_results_digest.py --check`), not recomputed here. For
contrast, this repeat recomputes its own criterion-C2 axis in the GENERATED
block section (d): **2 of 8** cells cross the 95% upper bound above 1.00
(`large` 1.0033, `large_dense` 1.0180), against **5 of 8** in the original P504
run (grow64, wild, phase, large, large_dense). Both counts are labelled per
run; this repeat does NOT replace, revise or re-open the original P504 NO-GO
verdict, and no GO/NO-GO decision is made for this run. This
run (49699640972) is the pre-merge slot repeat: its slot commit descends from
the PR 565 merge `4315151` and predates the PR 566 merge `3c16a95c`, so
production at the measured tree did not yet include compact-segment-prefix and
the `on` arm explicitly enables the feature. Its recomputed time and memory
values are in the GENERATED block below and are NOT cited by PR 566 — any
future citation of a "P504 slot on main before the PR 566 merge" must use these
numbers, and no claim is made here about PR 566 status at the measurement time
beyond the verified ancestry above.

<!-- P594-GENERATED-START -->

### (a) Segment-count oracle (#443 model targets) — checked on all 10 repetitions per hand

| Scenario | Expected b = b2 | Expected on | Observed b | b2 | on | All match |
|---|---:|---:|---|---|---|---|
| grow64 | 274 | 257 | 274 | 274 | 257 | YES |
| growmix | 311 | 292 | 311 | 311 | 292 | YES |
| regrow | 156 | 146 | 156 | 156 | 146 | YES |

### (b) Peak RSS medians: on/mi (owner rule), b/mi (control), derived on/b

Medians of 10 repetitions per hand; every ratio is numerator/denominator arm medians and every delta is signed numerator minus denominator, in MiB with both arms stated. Owner-rule breach requires BOTH ratio > 1.10 AND delta > 64 MiB. on/b is derived here, not a production output.

| Scenario | on/mi ratio | on-mi (MiB) | on/mi breach | b/mi ratio | b-mi (MiB) | b/mi breach | on/b ratio | on-b (MiB) |
|---|---:|---:|---|---:|---:|---|---:|---:|
| grow64 | 1.0652 | +75.8 | no breach | 1.1221 | +141.9 | BREACH | 0.9493 | -66.1 |
| grow1k | 1.0091 | +9.5 | no breach | 1.0741 | +77.2 | no breach | 0.9395 | -67.7 |
| growmix | 1.0572 | +66.5 | no breach | 1.1242 | +144.4 | BREACH | 0.9404 | -77.9 |
| regrow | 1.0583 | +34.3 | no breach | 1.1225 | +72.1 | BREACH | 0.9427 | -37.8 |
| large | 0.3593 | -930.5 | no breach | 0.3593 | -930.5 | no breach | 1.0000 | +0.0 |
| large_dense | 1.0521 | +111.1 | no breach | 1.0530 | +113.1 | no breach | 0.9991 | -2.0 |
| wild | 0.2763 | -311.8 | no breach | 0.2947 | -303.9 | no breach | 0.9376 | -7.9 |
| phase | 0.5631 | -232.8 | no breach | 0.5966 | -215.0 | no breach | 0.9438 | -17.9 |

Median peak RSS per arm (bytes, median of 10 repetitions):

| Scenario | b | b2 | on | mi |
|---|---:|---:|---:|---:|
| grow64 | 1367355392 | 1367324672 | 1298018304 | 1218553856 |
| grow1k | 1173716992 | 1173712896 | 1102688256 | 1092718592 |
| growmix | 1370423296 | 1370427392 | 1288755200 | 1218973696 |
| regrow | 693067776 | 693094400 | 653383680 | 617418752 |
| large | 547166208 | 547215360 | 547190784 | 1522890752 |
| large_dense | 2354515968 | 2354511872 | 2352390144 | 2235926528 |
| wild | 133156864 | 133193728 | 124854272 | 451811328 |
| phase | 333355008 | 333355008 | 314619904 | 558749696 |

### (c) Time on/b: paired corrected `ns_per_op`, geometric mean, 95%% paired-t CI on log ratios (df=9, t95=2.262)

| Scenario | Point GM | 95% CI | Median pair ratio |
|---|---:|---|---:|
| grow64 | 0.9797 | [0.9741, 0.9853] | 0.9811 |
| grow1k | 0.9453 | [0.9138, 0.9778] | 0.9514 |
| growmix | 0.9746 | [0.9577, 0.9919] | 0.9770 |
| regrow | 0.9849 | [0.9780, 0.9919] | 0.9848 |
| large | 0.9959 | [0.9886, 1.0033] | 0.9971 |
| large_dense | 0.9867 | [0.9564, 1.0180] | 0.9911 |
| wild | 0.9698 | [0.9527, 0.9872] | 0.9617 |
| phase | 0.9878 | [0.9808, 0.9949] | 0.9876 |

### (d) Repeat time-criterion count vs the original P504 slot (labels only, no verdict replacement)

Predeclared P504 criterion C2: 95%% paired-t upper bound <= 1.00 per cell. Counts are labelled per run and neither run replaces the other.

| Scenario | Point GM | 95%% CI upper | Upper > 1.00 |
|---|---:|---:|---|
| grow64 | 0.9797 | 0.9853 | no |
| grow1k | 0.9453 | 0.9778 | no |
| growmix | 0.9746 | 0.9919 | no |
| regrow | 0.9849 | 0.9919 | no |
| large | 0.9959 | 1.0033 | CROSSES |
| large_dense | 0.9867 | 1.0180 | CROSSES |
| wild | 0.9698 | 0.9872 | no |
| phase | 0.9878 | 0.9949 | no |

This repeat run 49699640972: **2 of 8** cells cross upper > 1.00 (large, large_dense).
Original P504 slot (run 49612174155, committed report `docs/perf/P504_COMPACT_PREFIX_RESULTS.md`): **5 of 8** cells (grow64, wild, phase, large, large_dense).
The original P504 predeclared NO-GO verdict is NOT replaced, revised or re-opened by this repeat; no GO/NO-GO decision is made here.
Matrix/host note: the P504 slot yaml runs the eight scenarios as EIGHT separate jobs, each on `ubuntu-latest`; the archive has no `host`/`lscpu` member and no per-scenario host identity, so every CPU identity is UNKNOWN from the archived artifact and the eight cells are not one host.
Source data accounting: 320 archived NDJSON records (8 scenario files x 4 hands x 10 repetitions); every rendered row above is derived from exactly those records; none dropped, none imputed.
Gate-output note: the archive contains no CI job log, so the warning count of the full gate output is not recorded and cannot be verified from the archived bytes.

Identity: run 49699640972; immutable slot tag `archive/p594-p504-main-20261216`; slot commit 4589752e4a823f7cf64bbf3ca3f6276b4534ea75; slot tree c78bd2134c01ae36bf74ab695af832efa2e5c325; Cargo.lock SHA-256 d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4 (recovered read-only via `git show archive/p594-p504-main-20261216:Cargo.lock | sha256sum`). Host/CPU are not captured in the archived artifacts: each of the eight scenario jobs ran on `ubuntu-latest` and its CPU identity is unknown from the archive; the eight cells are never pooled as one host.
<!-- P594-GENERATED-END -->
