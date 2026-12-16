# P595 — Same-VM production vs production+compact A/B evidence (measurement only)

Task: #482 evidence packaging. Measurement-only package; no runtime or default
configuration is changed by this report or its digests. The compact feature is
in production since PR 566 (merged 2026-12-16); this report only packages the
measurement evidence, which was captured BEFORE that merge (see below).

## What was measured, and where

Run `49700706612` is one CI job on ONE VM comparing three arms in ABBA blocks,
seven scenarios × seven rounds (392 records), seed 1, scale 1:

- `D` = `production` **at the measured slot tree, which predates the PR 566
  merge** (compact off at that tree, payload start 270336 B). D must NOT be
  described as today's post-PR566 default; PR 566 subsequently merged this
  same layout into production.
- `C` = `production+compact-segment-prefix` — explicit production+compact on
  the SAME source and VM as D (compact on, payload start 8192 B)
- `mi` = mimalloc 0.1.52

**Allocator layer under test:** the `g1_wild_judge` judge drives every arm
through direct `GlobalAlloc` trait calls (`std::alloc::GlobalAlloc::alloc`/
`dealloc`) dispatched by the explicit arm match in
`examples/g1_wild_judge/dispatch.rs` (`a_alloc`): the `D` and `C` arms call
`SEFER.alloc(l)` on `sefer_alloc::SeferAlloc` statics and the `mi` arm calls
`MI.alloc(l)` on `mimalloc::MiMalloc`. No `#[global_allocator]` attribute is
registered anywhere in `examples/g1_wild_judge/` (verified read-only
2026-12-16), so a real `#[global_allocator]` chain is NOT measured by this
package; these results must not be generalized to one.

**There is NO `System` arm in this measurement.** The measurement slot is the
workflow `g1-leafpool-paired.yml` in the immutable archive tag
`archive/p595-ab-compact-20261216`, whose block schedule is only
`m`: D,mi,mi,D and `c`: D,C,C,D (verified read-only with
`git show archive/p595-ab-compact-20261216:.github/workflows/g1-leafpool-paired.yml`);
the archive order file contains only the labels D, C and mi. All comparisons
in this report are between D, C and mi only; any System-vs-other statement is
out of scope of P595 and must not be inferred from this run.

Identity (all from archived identity files or the immutable slot tag
`archive/p595-ab-compact-20261216`):

- slot commit `c78ed1c27aa01fa6cce72b2dc9b4fe7b4548043f` — read-only git
  ancestry (checked 2026-12-16): its parent is the PR 565 merge
  `431515103ab1af8c6d8762543306e87f99afc97d` and it predates the PR 566 merge
  `3c16a95c4681af3742a114990db53f79f488fa83` (merged 2026-12-16T04:37Z), so
  production at this slot did not yet include compact-segment-prefix
- slot tree `1572d11482cd88b26f617c5ecbf1a38b2c4a482a`
- Cargo.lock SHA-256 `d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4`.
  `cargo-lock.sha256` was MISSING from the downloaded artifact; the value was
  recovered read-only from the immutable slot tag:
  `git show archive/p595-ab-compact-20261216:Cargo.lock | sha256sum`
- host `runnervm5g69j` (`host.txt`), CPU `AMD EPYC 7763 64-Core Processor`
  (`lscpu.txt`), kernel `7.0.0-1020-azure`, glibc 2.43, rustc 1.100.1

## Provenance and reproduction

- `docs/perf/p595/results/p595-49700706612.tar.gz` — journal, order, all 392
  per-record raw JSON files and the identity files (no binaries, no stderr);
  SHA-256 of every member and of the archive in
  `docs/perf/p595/results/manifest.sha256.json`.

One committed script derives every table below from the archived members only
(it does not invoke Node, a reducer, or `.rush/data`):

```
python -B -I docs/perf/p595/p595_results_digest.py --write      # regenerate block + CSV
python -B -I docs/perf/p595/p595_results_digest.py --check      # verify archive, report block and CSV
python -B -I docs/perf/p595/p595_results_digest.py --selftest   # algorithm + tamper selftest
```

Reduction semantics follow the P583 slot conventions as computed by the
production reducer: per round a paired block (label `m`: D,mi,mi,D or label
`c`: D,C,C,D), per-round ratio = geometric mean of the two within-block
position pairs (e.g. C1/D1 and C2/D2 paired by ABBA position), geometric mean
over the seven round ratios, 95% Student-t interval on log ratios (df=6,
tcrit=2.447); RSS medians per arm with the dual memory rule (ratio > 1.10 AND
signed delta > 64 MiB).

## What is NOT proved

- One host (AMD EPYC 7763), one slot, one job: nothing here generalizes to
  other CPU classes or other CI runners, and **no cross-run or cross-host
  inference of any kind** is made or supported.
- All intervals are within-run-only (seven rounds of this job); they do not
  bound run-to-run variance.
- No direct C/mi paired block exists in this design; the compact-over-mimalloc
  time analogue is derived per round as the product of the paired C/D and
  D/mi round ratios (the same derivation PR 566 used) and is reported with
  its df=6 interval of the derived per-round products.
- No claim that the memory deltas generalize beyond the exact scenarios,
  scales and seed of this run (the P419 dual-rule breach status for the
  default build remains tracked as item 164, OPEN).
- Citation precision: the PR cites large C/D=0.9976 as POINT ONLY (no CI); the
  omitted comparison is specifically large C/mi, not large globally. Its
  derived compact-over-mimalloc (C/mi) cell is absent from PR 566 and appears
  here only as a derived recomputation. The PR 566 body cites derived C/mi
  cells for SIX scenarios (grow64, growmix, regrow, grow1k, wild, phase; of
  these, grow64/grow1k/wild/phase are POINT ONLY and growmix/regrow include a
  CI). The GENERATED block section (c) records the citation precision of every
  audited row (POINT ONLY rows are matched on the point estimate alone).
- The GENERATED block section (d) computes the parity verdict (CI upper
  <= 1.10) across ALL SEVEN scenarios from the per-round C/D x D/mi products
  (df=6, product invariant asserted by the digest): **3 of 7** (numerator 3 of
  denominator 7) — grow1k 0.9387, regrow 1.0822 and large 0.6850 are in
  parity; growmix (1.1192), grow64 (1.2297), wild (1.2779) and phase (1.1574)
  exceed 1.10. The PR 566 body itself only explicitly discusses parity for
  grow1k and regrow (against the above-threshold grow64/growmix/wild/phase
  cells it lists); the all-seven parity verdict here is the computed criterion
  requested as the evidence standard, NOT a claim about what the PR body
  states, and the PR's explicit parity sentence names only 2 of the 7 cells.
- The grow64 default-vs-mimalloc delta is printed as +142.0 MiB in the PR 566
  body and repeated in `CHANGELOG.md` (unreleased 0.3.0 section); the raw
  median is +141.9453125 MiB (+141.9 at one decimal). Both citations are kept:
  the difference is rounding-level only and the BREACH conclusion is unchanged.
- The archive contains no CI job log, so the warning count of the full gate
  output is not recorded and cannot be verified from the archived bytes.

## Do not repeat / revisit trigger

Do not re-run this package unless: (a) the compact feature's layout gates or
`StateByte` region sizes change; (b) the AB/D/mi block protocol or the dual
memory rule changes; (c) a production-default change lands that could move
peak RSS or `grow64`/`growmix`/`regrow` time, and a same-VM paired control
point is needed.

## PR 566 citation audit

Every numeric figure in the merged PR 566 body that references run
49700706612 (memory deltas for D vs mi and C vs mi; compact-over-default time
cells; compact-over-mimalloc time cells) is recomputed from the archived raw
records and compared to the verbatim PR 566 text in the GENERATED block, with
an explicit MATCH/DISCREPANCY listing and a discrepancy count.

<!-- P595-GENERATED-START -->

### (a) Time: compact over default (C/D) and default over mimalloc (D/mi), same VM

Per-round ratio = geometric mean of the two within-block position pairs (label `m`: D,mi,mi,D; label `c`: D,C,C,D; e.g. C1/D1 and C2/D2 paired by ABBA position); geometric mean over seven round ratios; 95% Student-t interval on log ratios (df=6, tcrit=2.447). Historical `ns_per_op_raw` is never used.

| Scenario | C/D point GM [95% CI] | D/mi point GM [95% CI] | C/mi derived point GM [95% CI] |
|---|---|---|---|
| grow64 | 1.0231 [0.9435, 1.1094] | 1.1067 [1.0965, 1.1170] | 1.1323 [1.0426, 1.2297] |
| grow1k | 0.9555 [0.9458, 0.9652] | 0.9622 [0.9436, 0.9812] | 0.9193 [0.9004, 0.9387] |
| growmix | 0.9852 [0.9752, 0.9953] | 1.1164 [1.1023, 1.1307] | 1.0999 [1.0809, 1.1192] |
| regrow | 0.9798 [0.9652, 0.9947] | 1.0797 [1.0503, 1.1098] | 1.0579 [1.0342, 1.0822] |
| large | 0.9976 [0.9881, 1.0072] | 0.6811 [0.6758, 0.6865] | 0.6795 [0.6741, 0.6850] |
| wild | 1.0006 [0.9914, 1.0098] | 1.2480 [1.2274, 1.2690] | 1.2488 [1.2203, 1.2779] |
| phase | 0.9910 [0.9637, 1.0190] | 1.1364 [1.1280, 1.1449] | 1.1261 [1.0957, 1.1574] |

### (b) Peak RSS medians per arm and dual rule (ratio > 1.10 AND signed delta > 64 MiB)

Medians over all records of the arm in the scenario (D: 28, C: 14, mi: 14); every ratio is numerator/denominator arm medians, every delta signed numerator minus denominator, in MiB with both arms stated.

| Scenario | D median RSS / mi median RSS (bytes) | D/mi ratio | D-mi (MiB) | D/mi breach | C median RSS (bytes) | C/mi ratio | C-mi (MiB) | C/mi breach |
|---|---|---:|---:|---|---:|---:|---:|---|
| grow64 | 1367199744 / 1218359296 | 1.1222 | +141.9 | BREACH | 1297924096 | 1.0653 | +75.9 | no breach |
| grow1k | 1173608448 / 1092581376 | 1.0742 | +77.3 | no breach | 1102577664 | 1.0091 | +9.5 | no breach |
| growmix | 1368324096 / 1218879488 | 1.1226 | +142.5 | BREACH | 1286504448 | 1.0555 | +64.5 | no breach |
| regrow | 692979712 / 617259008 | 1.1227 | +72.2 | BREACH | 653264896 | 1.0583 | +34.3 | no breach |
| large | 553439232 / 1287884800 | 0.4297 | -700.4 | no breach | 551358464 | 0.4281 | -702.4 | no breach |
| wild | 124911616 / 441231360 | 0.2831 | -301.7 | no breach | 120844288 | 0.2739 | -305.5 | no breach |
| phase | 329121792 / 573409280 | 0.5740 | -233.0 | no breach | 310509568 | 0.5415 | -250.7 | no breach |

### (c) PR 566 citation audit against the recomputed raw data

Every numeric claim in the merged PR 566 body that references run 49700706612, recomputed from the archived raw records (claim is hand-entered PR 566 text; recomputed values are derived from the archive). Cited precision records HOW the PR body printed each figure: POINT ONLY = a bare point estimate (no interval), POINT + CI = point and 95% interval; POINT ONLY rows are matched on the point estimate alone — their Recomputed column still shows the recomputed estimate AND its interval, but no interval-matching claim is made for them.

| Claim kind | Scenario | PR 566 claim | Cited precision | Recomputed | Match |
|---|---|---|---|---|---|
| time C/D | grow64 | 1.0231 [0.9435, 1.1094] | POINT + CI | 1.0231 [0.9435, 1.1094] | MATCH |
| time C/D | growmix | 0.9852 [0.9752, 0.9953] | POINT + CI | 0.9852 [0.9752, 0.9953] | MATCH |
| time C/D | regrow | 0.9798 [0.9652, 0.9947] | POINT + CI | 0.9798 [0.9652, 0.9947] | MATCH |
| time C/D | grow1k | 0.9555 [0.9458, 0.9652] | POINT + CI | 0.9555 [0.9458, 0.9652] | MATCH |
| time C/D | large | 0.9976 | POINT ONLY | 0.9976 [0.9881, 1.0072] | MATCH BY POINT |
| time C/D | wild | 1.0006 | POINT ONLY | 1.0006 [0.9914, 1.0098] | MATCH BY POINT |
| time C/D | phase | 0.9910 | POINT ONLY | 0.9910 [0.9637, 1.0190] | MATCH BY POINT |
| time C/mi (per-round C/D x D/mi) | grow64 | 1.1323 | POINT ONLY | 1.1323 [1.0426, 1.2297] | MATCH BY POINT |
| time C/mi (per-round C/D x D/mi) | growmix | 1.0999 [1.0809, 1.1192] | POINT + CI | 1.0999 [1.0809, 1.1192] | MATCH |
| time C/mi (per-round C/D x D/mi) | regrow | 1.0579 [1.0342, 1.0822] | POINT + CI | 1.0579 [1.0342, 1.0822] | MATCH |
| time C/mi (per-round C/D x D/mi) | grow1k | 0.9193 | POINT ONLY | 0.9193 [0.9004, 0.9387] | MATCH BY POINT |
| time C/mi (per-round C/D x D/mi) | wild | 1.2488 | POINT ONLY | 1.2488 [1.2203, 1.2779] | MATCH BY POINT |
| time C/mi (per-round C/D x D/mi) | phase | 1.1261 | POINT ONLY | 1.1261 [1.0957, 1.1574] | MATCH BY POINT |
| memory default (D)/mi delta | grow64 | +142.0 MiB (breach) | delta + breach label | +141.9 MiB (breach) | DISCREPANCY |
| memory default (D)/mi delta | growmix | +142.5 MiB (breach) | delta + breach label | +142.5 MiB (breach) | MATCH |
| memory default (D)/mi delta | regrow | +72.2 MiB (breach) | delta + breach label | +72.2 MiB (breach) | MATCH |
| memory compact (C)/mi delta | grow64 | +75.9 MiB (no breach) | delta + breach label | +75.9 MiB (no breach) | MATCH |
| memory compact (C)/mi delta | growmix | +64.5 MiB (no breach) | delta + breach label | +64.5 MiB (no breach) | MATCH |
| memory compact (C)/mi delta | regrow | +34.3 MiB (no breach) | delta + breach label | +34.3 MiB (no breach) | MATCH |
| time C/mi (per-round C/D x D/mi) | large | NOT CITED in PR 566 | NOT CITED | 0.6795 [0.6741, 0.6850] | NOT CITED (recomputation only; excluded from the citation count) |

Discrepancy count: 1 of 19 NUMERIC CITATIONS audited — memory default (D)/mi delta grow64: claimed +142.0 MiB (breach), recomputed +141.9 MiB (breach). The table above additionally contains 1 recomputed row(s) for figures PR 566 does NOT cite (time C/mi (per-round C/D x D/mi) large); they are excluded from the citation denominator and are neither matches nor discrepancies.

CHANGELOG cross-check: `CHANGELOG.md` (unreleased 0.3.0 section) repeats the PR 566 rounded grow64 D/mi delta "+142.0 MiB"; the recomputed raw median is +141.9453125 MiB (displayed +141.9 at one decimal). Both citations are kept: the rounded published value and the exact recomputed median differ only at the rounding level and the BREACH conclusion is unchanged.

### (d) Derived C/mi parity verdict across ALL SEVEN scenarios (CI upper bound <= 1.10)

No direct C/mi paired block exists in this design; the per-round C/D x D/mi products (df=6) are the only C/mi analogue, and the parity verdict is COMPUTED from them (product invariant asserted by the digest). The PR 566 body only explicitly discusses parity for grow1k and regrow (against the above-threshold grow64, growmix, wild and phase cells it lists), cites C/mi cells for those SIX scenarios, and omits only the `large` C/mi cell from its C/mi citations (its `large` C/D point 0.9976 IS cited, point-only); the parity verdict below is the requested criterion COMPUTED across ALL SEVEN scenarios and is NOT a claim about what the PR body states.

| Scenario | C/mi derived point GM [95% CI] | CI upper | Upper <= 1.10 |
|---|---|---:|---|
| grow64 | 1.1323 [1.0426, 1.2297] | 1.2297 | above |
| grow1k | 0.9193 [0.9004, 0.9387] | 0.9387 | parity |
| growmix | 1.0999 [1.0809, 1.1192] | 1.1192 | above |
| regrow | 1.0579 [1.0342, 1.0822] | 1.0822 | parity |
| large | 0.6795 [0.6741, 0.6850] | 0.6850 | parity |
| wild | 1.2488 [1.2203, 1.2779] | 1.2779 | above |
| phase | 1.1261 [1.0957, 1.1574] | 1.1574 | above |

Parity count (derived C/mi CI upper <= 1.10): numerator 3 of denominator 7 scenarios (grow1k, regrow, large).
PR 566 explicit parity data: its body only explicitly discusses parity for grow1k and regrow ("are in parity"), stated against the above-threshold scenarios it lists (growmix cited WITH a CI whose upper (1.1192) EXCEEDS 1.10; grow64 (upper 1.2297), wild (1.2779) and phase (1.1574) cited above parity); `large` is omitted ONLY from the PR body C/mi citation/parity list and its citation table (its `large` C/D point 0.9976 IS cited, point-only) and appears here only as a recomputation (recomputed upper 0.6850, in parity under the all-seven computed criterion).
Gate-output note: the archive contains no CI job log, so the warning count of the full gate output is not recorded and cannot be verified from the archived bytes.

Identity: run 49700706612, slot commit c78ed1c27aa01fa6cce72b2dc9b4fe7b4548043f, slot tree 1572d11482cd88b26f617c5ecbf1a38b2c4a482a, Cargo.lock SHA-256 d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4 (missing from the downloaded artifact; recovered read-only via `git show archive/p595-ab-compact-20261216:Cargo.lock | sha256sum`), host runnervm5g69j, CPU AMD EPYC 7763 64-Core Processor.
<!-- P595-GENERATED-END -->
