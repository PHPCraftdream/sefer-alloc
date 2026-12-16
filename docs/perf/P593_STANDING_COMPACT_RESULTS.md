# P593 — Standing compact-segment-prefix evidence, default vs compact (measurement only)

Task: #482 evidence packaging. Measurement-only package; no runtime or default
configuration is changed by this report or its digests.

## What was measured, and where

Two independent P583-standard CI slot runs of the standard P583 judge
(`g1_wild_judge`, `--features production` for the judge's own production base;
seed 1, scale 1, seven scenarios × seven rounds × two comparator ABBA blocks ×
four positions = 392 records per run), archived verbatim from CI raw data:

**Allocator layer under test:** the `g1_wild_judge` judge exercises its `sefer`,
`mi` and `sys` arms through direct `GlobalAlloc` trait calls
(`std::alloc::GlobalAlloc::alloc`/`dealloc`) dispatched by the explicit arm
match in `examples/g1_wild_judge/dispatch.rs` (`a_alloc` → `SEFER.alloc(l)` for
the `sefer_alloc::SeferAlloc` statics, `MI.alloc(l)` for
`mimalloc::MiMalloc`, `System.alloc(l)` for `std::alloc::System`). No
`#[global_allocator]` attribute is registered anywhere in
`examples/g1_wild_judge/` (verified read-only 2026-12-16), so a real
`#[global_allocator]` chain is NOT measured by this package; these results must
not be generalized to one.

| Run | Slot tag | Slot commit | Slot tree | Cargo.lock SHA-256 | Passport features | Host CPU |
|---|---|---|---|---|---|---|
| 49698557636 | `archive/p593-standing-default-20261216` | `b3645915ed968ad66a5a8de3056d04c8b2ef9ca4` | `fe07e920dbbba7778d477847dae0f6683d93c11b` | `d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4` | `production` | AMD EPYC 9V74 80-Core Processor |
| 49698603825 | `archive/p593-standing-compact-20261216` | `fef16b0c51eb57af52de6bb50f04d351f4f98329` | `2bc05c07a1b6d029088570c707378dadf61550dc` | `d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4` | `production+compact-segment-prefix` | Intel(R) Xeon(R) 6973P-C |

Both source trees were clean (`status.txt` empty, `passport.txt`
`tree_clean=true`); kernel `7.0.0-1020-azure`, glibc 2.43, mimalloc 0.1.52,
rustc 1.100.1 in both runs. The Cargo.lock hash is identical at both slot tags
and matches the archived `cargo-lock.sha256` files of both runs.

Both slot commits predate the PR 566 merge: read-only git ancestry (checked
2026-12-16) shows both `b3645915e…` and `fef16b0c5…` have the PR 565 merge
`431515103ab1af8c6d8762543306e87f99afc97d` as parent and precede the PR 566
merge `3c16a95c4681af3742a114990db53f79f488fa83` (2026-12-16T04:37Z). The
compact run's passport features `production+compact-segment-prefix` therefore
reflect an explicit opt-in at its slot tree, not the later production default;
and because the two runs sit on different source commits (default vs
explicit-compact passports) as well as different hosts, the default-vs-compact
contrast here is NOT a same-source causal comparison.

## Provenance and reproduction

Raw CI data (journals, order files, per-record raw JSON, identity files) is
archived as one deterministic archive under 2 MiB with no binaries and no
stderr:

- `docs/perf/p593/results/p593-standing-49698557636-49698603825.tar.gz` (members
  prefixed `49698557636/` and `49698603825/`), inventory and SHA-256 of every
  member and of the archive in
  `docs/perf/p593/results/manifest.sha256.json`.

Every table and every ratio in the GENERATED block below is computed by exactly
one committed script from the archived members only (the script does not invoke
Node, a reducer, or `.rush/data`):

```
python -B -I docs/perf/p593/p593_results_digest.py --write      # regenerate block + CSV
python -B -I docs/perf/p593/p593_results_digest.py --check      # verify archive, report block and CSV
python -B -I docs/perf/p593/p593_results_digest.py --selftest   # algorithm + tamper selftest
```

The reduction reuses the P583 reducer semantics committed in
`docs/perf/p583/p583_slot_tools.py`: per block two `sefer` and two comparator
runs; per-round ratio = mean(sefer `ns_per_op`) / mean(comparator
`ns_per_op`); geometric mean over the seven round ratios; 95% Student-t
interval on the log ratios (df=6, tcrit=2.447); RSS medians per arm; dual
memory rule (ratio > 1.10 AND signed delta > 64 MiB). Historical
`ns_per_op_raw` is never a decision input.

## What is NOT proved

- The two runs ran on **different VMs with different CPUs** (AMD EPYC 9V74 vs
  Intel Xeon 6973P-C). This package does NOT prove that the compact feature
  causes the default-vs-compact differences between the two runs; cross-host
  differences are never pooled, compared causally, or given a confidence
  interval across runs.
- All intervals are **within-run-only** (seven rounds of one job on one VM).
  They describe that run's noise, not host-to-host or CI-to-CI variance.
- No claim about mimalloc-relative standing ratios beyond the archived
  comparator arms of these two runs.

## Do not repeat / revisit trigger

Do not re-run this package unless one of: (a) the compact feature's layout
gates or `StateByte` region sizes change; (b) a new standing slot lands on a
CPU class not yet covered (EPYC 9V74 and Xeon 6973P-C are covered here);
(c) the P419 memory rule or the P583 reducer semantics change.

## PR 566 citation audit

PR 566 (#566, merged 2026-12-16) states in its Evidence section that "a
standing run on another host (Intel Xeon 6973P-C) gave the same memory
numbers" as the P595 compact deltas (grow64 +75.9, growmix +64.5, regrow
+34.3 MiB). The recomputed standing compact-run (49698603825) sefer-vs-mi
signed deltas are compared against that citation in the GENERATED block,
including an explicit match/discrepancy listing.

<!-- P593-GENERATED-START -->

### (a) Per-run, per-comparator corrected time, sefer over comparator (P583 semantics)

Per-round ratio = mean(sefer `ns_per_op`) / mean(comparator `ns_per_op`) within the four-record ABBA block; geometric mean over the seven round ratios; 95% Student-t interval on the log ratios (df=6, tcrit=2.447). Historical `ns_per_op_raw` is never used. Parity predeclared as CI upper bound <= 1.10.

| Run (features) | Scenario | Comparator | Point GM [95% CI] | Time verdict |
|---|---|---|---|---|
| 49698557636 (production) | grow64 | mi | 1.1168 [1.0894, 1.1449] | SLOWER |
| 49698557636 (production) | grow64 | sys | 0.3494 [0.3453, 0.3535] | parity |
| 49698557636 (production) | grow1k | mi | 0.9800 [0.9471, 1.0140] | parity |
| 49698557636 (production) | grow1k | sys | 0.1608 [0.1548, 0.1671] | parity |
| 49698557636 (production) | growmix | mi | 1.1287 [1.1114, 1.1463] | SLOWER |
| 49698557636 (production) | growmix | sys | 0.2499 [0.2451, 0.2549] | parity |
| 49698557636 (production) | regrow | mi | 1.1617 [1.1294, 1.1949] | SLOWER |
| 49698557636 (production) | regrow | sys | 0.3209 [0.3147, 0.3272] | parity |
| 49698557636 (production) | large | mi | 0.7152 [0.7082, 0.7222] | parity |
| 49698557636 (production) | large | sys | 3.2686 [3.2165, 3.3215] | SLOWER |
| 49698557636 (production) | wild | mi | 1.2161 [1.2068, 1.2255] | SLOWER |
| 49698557636 (production) | wild | sys | 0.7408 [0.7241, 0.7579] | parity |
| 49698557636 (production) | phase | mi | 1.1312 [1.1159, 1.1467] | SLOWER |
| 49698557636 (production) | phase | sys | 0.5022 [0.4891, 0.5157] | parity |
| 49698603825 (production+compact-segment-prefix) | grow64 | mi | 1.1104 [1.0580, 1.1654] | SLOWER |
| 49698603825 (production+compact-segment-prefix) | grow64 | sys | 0.5744 [0.5558, 0.5936] | parity |
| 49698603825 (production+compact-segment-prefix) | grow1k | mi | 0.9757 [0.9418, 1.0108] | parity |
| 49698603825 (production+compact-segment-prefix) | grow1k | sys | 0.4750 [0.4620, 0.4884] | parity |
| 49698603825 (production+compact-segment-prefix) | growmix | mi | 1.0434 [1.0246, 1.0625] | parity |
| 49698603825 (production+compact-segment-prefix) | growmix | sys | 0.4650 [0.4564, 0.4738] | parity |
| 49698603825 (production+compact-segment-prefix) | regrow | mi | 1.0558 [1.0480, 1.0638] | parity |
| 49698603825 (production+compact-segment-prefix) | regrow | sys | 0.4815 [0.4724, 0.4907] | parity |
| 49698603825 (production+compact-segment-prefix) | large | mi | 0.5474 [0.5429, 0.5519] | parity |
| 49698603825 (production+compact-segment-prefix) | large | sys | 10.2864 [10.1783, 10.3956] | SLOWER |
| 49698603825 (production+compact-segment-prefix) | wild | mi | 1.0043 [0.9672, 1.0427] | parity |
| 49698603825 (production+compact-segment-prefix) | wild | sys | 0.7643 [0.7448, 0.7844] | parity |
| 49698603825 (production+compact-segment-prefix) | phase | mi | 1.0341 [1.0237, 1.0446] | parity |
| 49698603825 (production+compact-segment-prefix) | phase | sys | 0.4755 [0.4646, 0.4867] | parity |

### (b) Peak RSS medians and dual rule (ratio > 1.10 AND signed delta > 64 MiB)

Medians over the 14 per-arm records of each run; every ratio is numerator/denominator arm medians and every delta is signed numerator minus denominator, in MiB with both numerator and denominator stated.

| Run (features) | Scenario | Comparator | sefer median RSS / comparator median RSS (bytes) | RSS ratio | Signed delta (MiB) | Memory verdict |
|---|---|---|---|---:|---:|---|
| 49698557636 (production) | grow64 | mi | 1367195648 / 1218385920 | 1.1221 | +141.9 | BREACH |
| 49698557636 (production) | grow64 | sys | 1367197696 / 1479309312 | 0.9242 | -106.9 | no breach |
| 49698557636 (production) | grow1k | mi | 1173608448 / 1092575232 | 1.0742 | +77.3 | no breach |
| 49698557636 (production) | grow1k | sys | 1173618688 / 1101772800 | 1.0652 | +68.5 | no breach |
| 49698557636 (production) | growmix | mi | 1368342528 / 1218955264 | 1.1226 | +142.5 | BREACH |
| 49698557636 (production) | growmix | sys | 1368326144 / 1122654208 | 1.2188 | +234.3 | BREACH |
| 49698557636 (production) | regrow | mi | 692985856 / 617275392 | 1.1227 | +72.2 | BREACH |
| 49698557636 (production) | regrow | sys | 692992000 / 568608768 | 1.2188 | +118.6 | BREACH |
| 49698557636 (production) | large | mi | 553461760 / 1287882752 | 0.4297 | -700.4 | no breach |
| 49698557636 (production) | large | sys | 553437184 / 21776384 | 25.4146 | +507.0 | BREACH |
| 49698557636 (production) | wild | mi | 124915712 / 441262080 | 0.2831 | -301.7 | no breach |
| 49698557636 (production) | wild | sys | 124884992 / 37488640 | 3.3313 | +83.3 | BREACH |
| 49698557636 (production) | phase | mi | 329129984 / 573321216 | 0.5741 | -232.9 | no breach |
| 49698557636 (production) | phase | sys | 329150464 / 195950592 | 1.6798 | +127.0 | BREACH |
| 49698603825 (production+compact-segment-prefix) | grow64 | mi | 1297915904 / 1218351104 | 1.0653 | +75.9 | no breach |
| 49698603825 (production+compact-segment-prefix) | grow64 | sys | 1297922048 / 1479219200 | 0.8774 | -172.9 | no breach |
| 49698603825 (production+compact-segment-prefix) | grow1k | mi | 1102583808 / 1092515840 | 1.0092 | +9.6 | no breach |
| 49698603825 (production+compact-segment-prefix) | grow1k | sys | 1102565376 / 1101809664 | 1.0007 | +0.7 | no breach |
| 49698603825 (production+compact-segment-prefix) | growmix | mi | 1286508544 / 1218887680 | 1.0555 | +64.5 | no breach |
| 49698603825 (production+compact-segment-prefix) | growmix | sys | 1286475776 / 1122654208 | 1.1459 | +156.2 | BREACH |
| 49698603825 (production+compact-segment-prefix) | regrow | mi | 653268992 / 617295872 | 1.0583 | +34.3 | no breach |
| 49698603825 (production+compact-segment-prefix) | regrow | sys | 653264896 / 568608768 | 1.1489 | +80.7 | BREACH |
| 49698603825 (production+compact-segment-prefix) | large | mi | 551340032 / 1287888896 | 0.4281 | -702.4 | no breach |
| 49698603825 (production+compact-segment-prefix) | large | sys | 551352320 / 21770240 | 25.3260 | +505.0 | BREACH |
| 49698603825 (production+compact-segment-prefix) | wild | mi | 120848384 / 441182208 | 0.2739 | -305.5 | no breach |
| 49698603825 (production+compact-segment-prefix) | wild | sys | 120838144 / 37486592 | 3.2235 | +79.5 | BREACH |
| 49698603825 (production+compact-segment-prefix) | phase | mi | 310505472 / 573331456 | 0.5416 | -250.7 | no breach |
| 49698603825 (production+compact-segment-prefix) | phase | sys | 310495232 / 195960832 | 1.5845 | +109.2 | BREACH |

### (c) PR 566 citation audit against the recomputed raw data

PR 566 body: "a standing run on another host (Intel Xeon 6973P-C) gave the same memory numbers" as the P595 compact deltas grow64 +75.9 / growmix +64.5 / regrow +34.3 MiB.

PR 566 cites the P595 compact deltas as "the same memory numbers"; the recomputed standing compact-run deltas are:

| Scenario | PR 566 cited delta (MiB) | Recomputed 49698603825 sefer/mi delta (MiB) | Match (±0.05 MiB) |
|---|---:|---:|---|
| grow64 | +75.9 | +75.9 | MATCH |
| growmix | +64.5 | +64.5 | MATCH |
| regrow | +34.3 | +34.3 | MATCH |

Identity: run 49698557636 slot commit b3645915ed968ad66a5a8de3056d04c8b2ef9ca4 tree fe07e920dbbba7778d477847dae0f6683d93c11b Cargo.lock d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4, host CPU AMD EPYC 9V74 80-Core Processor; run 49698603825 slot commit fef16b0c51eb57af52de6bb50f04d351f4f98329 tree 2bc05c07a1b6d029088570c707378dadf61550dc Cargo.lock d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4, host CPU Intel(R) Xeon(R) 6973P-C. Both passports: tree_clean=true, seed=1, scale=1.
<!-- P593-GENERATED-END -->
