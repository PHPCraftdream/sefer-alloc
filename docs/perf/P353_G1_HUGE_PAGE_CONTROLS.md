# P353 — G1 huge-page controls measurement report (noadv/off/threshold arms)

`bench` — measurement only. This report changes no allocator code, default, feature or user knob. The measured conclusions — the generated directional-verdict lines, the threshold sweep (in these measurement arms the knob threshold was reduced from the 8 MiB default to 2/4 MiB) and the per-cell RSS owner rule (≤ +10% median ratio or ≤ +64 MiB median delta) — live in the generated block below and the [board](p353/p353_board.md); every measured number behind these statements lives in the generated block, and the narrative cites those rows rather than restating values or directions, carrying no measured number or directional result of its own.

## What was measured

Two manual CI slots, each a paired rotation of the G1 judge `g1_wild_judge` over nine scenarios (`grow64`, `grow1k`, `growmix`, `regrow`, `wild`, `phase`, `large`, `large_dense`, `vecgrow`), seed 1, scale 1, 12 repetitions, six labels per slot; the 12 repetitions form two full six-label rotations in total, so every label takes every position exactly twice per scenario. The record counts per run and slot are stated in the generated block.

- Slot `ctl` (`p353x-slot`): `b` (sefer default), `noadv` (sefer_noadv: default tuple but advice only for the `ReallocMoveOnly` origin), `off` (sefer_off: `huge_page_mode` Off), `rm1` (Always, 1 MiB minimum, `PayloadPrefix`, `ReallocMoveOnly`), `ctl` (sefer again, noise floor), `mi` (mimalloc).
- Slot `thp` (`p354x-slot`): `b`, `thp2` (Always from 2 MiB, both origins, legacy four-key config), `thp4` (Always from 4 MiB, same shape), `noadv`, `ctl`, `mi`.

Scenario operations (definitions from the judge source and task specification, not results): `large` allocates, replaces and frees blocks, writing the first and last byte of each block; `large_dense` does the same but writes one byte in every 4 KiB page of each newly allocated block; `vecgrow` is a realloc chain in which every newly added 4 KiB page is written.

Each launch ran the judge binary once in its own process; the reducer asserts the checksum matches across all six labels of each `(rep, scenario)`. `fresh_advice_telemetry` records advice-wrapper attempts and submitted bytes per origin, not realloc operations or moves.

## Allocator layer under test

The harness directly calls `GlobalAlloc` on static allocators through `#[inline(never)]` shims; `#[global_allocator]` is not installed. The verdict is limited to this harness-level layer and does not claim behavior for an allocator installed process-wide.

## Hosts and source identity

Sources are verified per run against the committed `machine.txt` files; the board table carries the exact hosts, HEADs, run IDs, binary SHA-256 and raw-file digests ([board](p353/p353_board.md), CSV). All six runs used rustc 1.100.1, four logical cores, Linux THP `always [madvise] never`.

- Slot `ctl`, HEAD `c5525ad95ea279458cbb604810503f9acf10c5fd`: run IDs `48165508354` (AMD EPYC 9V74), `48165521426` and `48165534939` (AMD EPYC 7763).
- Slot `thp`, HEAD `48588ea9c577f027734a3cb9a36376b46d817d1e`: run IDs `48167089135` (AMD EPYC 9V45), `48167104842` (Intel Xeon 6975P-C), `48167117390` (Intel Xeon Platinum 8573C, exact capitalization as recorded in `machine.txt`).

PR #450 (the `sefer_noadv`/`sefer_off` arms and the `large_dense`/`vecgrow` scenarios) was **unmerged at measurement time**; both measured HEADs predate it. Status at publication, read from `git log origin/main` visible in this worktree: the visible main tip is merge `49c5d0d2f` "Merge pull request #450 … p362-g1-ctl-arms-20261208", so PR #450 **is observed merged in the visible history at publication**.

## Tables

The generated [board](p353/p353_board.md) and [CSV](p353/p353_board.csv) own the full per-run tables: run provenance, paired timing ratios for all nine scenarios (95% Student-t intervals from 12 paired log ratios, t=2.201), paired peak-RSS ratios, per-label medians for `large`, `large_dense` and `vecgrow`, and fresh-advice activation totals. Timing below 1 means the numerator is faster. No across-host pooled estimate is made; every interval belongs to one run on one host.

<!-- board:begin -->
### Generated measurement headline

Counts are over the committed raw records of both slots (slot `ctl` 6 labels × 9 scenarios × 12 repetitions = 648 records per run; 3 runs × 648 records per run = 1944 slot total; slot `thp` 6 labels × 9 scenarios × 12 repetitions = 648 records per run; 3 runs × 648 records per run = 1944 slot total; 3888 records total). Every interval is a paired 95% Student-t interval from 12 log ratios of one run; no across-host pooling.

Slot `ctl` paired timing-ratio interval classifications over all 27 run×scenario cells:
- noadv/b: 4 of 27 above 1; 19 of 27 contains 1; 4 of 27 below 1.
- off/b: 6 of 27 above 1; 18 of 27 contains 1; 3 of 27 below 1.
- rm1/b: 4 of 27 above 1; 17 of 27 contains 1; 6 of 27 below 1.
- ctl/b: 0 of 27 above 1; 27 of 27 contains 1; 0 of 27 below 1.
- b/mi: 19 of 27 above 1; 2 of 27 contains 1; 6 of 27 below 1.
- noadv/mi: 19 of 27 above 1; 2 of 27 contains 1; 6 of 27 below 1.
- off/mi: 23 of 27 above 1; 1 of 27 contains 1; 3 of 27 below 1.

Slot `thp` paired timing-ratio interval classifications over all 27 run×scenario cells:
- thp2/b: 6 of 27 above 1; 17 of 27 contains 1; 4 of 27 below 1.
- thp4/b: 3 of 27 above 1; 20 of 27 contains 1; 4 of 27 below 1.
- noadv/b: 3 of 27 above 1; 20 of 27 contains 1; 4 of 27 below 1.
- ctl/b: 0 of 27 above 1; 25 of 27 contains 1; 2 of 27 below 1.
- b/mi: 19 of 27 above 1; 1 of 27 contains 1; 7 of 27 below 1.
- thp2/mi: 19 of 27 above 1; 1 of 27 contains 1; 7 of 27 below 1.
- thp4/mi: 20 of 27 above 1; 2 of 27 contains 1; 5 of 27 below 1.

`large` and `large_dense` paired timing ratios, geometric mean over the 12 pairs per run (numerator / denominator; 6 runs, 2 slots):

| Slot | Run | noadv/b (`large`) | off/b (`large`) | rm1/b (`large`) | thp2/b (`large`) | thp4/b (`large`) | noadv/b (`large_dense`) | off/b (`large_dense`) | rm1/b (`large_dense`) | thp2/b (`large_dense`) | thp4/b (`large_dense`) | b/mi (`large_dense`) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ctl | run1 | 0.3569 | 0.3784 | 0.3539 | — | — | 2.2685 | 2.2764 | 2.2604 | — | — | 2.9667 |
| ctl | run2 | 0.3039 | 0.3231 | 0.3021 | — | — | 2.2826 | 2.3012 | 2.2929 | — | — | 3.0820 |
| ctl | run3 | 0.3016 | 0.3234 | 0.2999 | — | — | 2.2756 | 2.2909 | 2.2810 | — | — | 3.0511 |
| thp | run1 | 0.3088 | — | — | 1.1638 | 1.1258 | 2.1228 | — | — | 0.8870 | 0.9313 | 2.4055 |
| thp | run2 | 0.1464 | — | — | 1.2216 | 1.1460 | 1.6354 | — | — | 0.9206 | 0.9476 | 1.7937 |
| thp | run3 | 0.1532 | — | — | 1.1987 | 1.1222 | 1.6847 | — | — | 0.9008 | 0.9266 | 1.9694 |

`vecgrow` paired timing ratios (geometric mean [95% CI] over 12 pairs per run): rm1/b 1.0048 [0.9691; 1.0418], 0.9709 [0.9523; 0.9898], 0.9700 [0.9446; 0.9961] — point estimates 0.9700-1.0048, minimum lower CI bound 0.9446, so the largest point-estimate departure from 1 is 3.0% while the interval still admits a larger effect; off/b 1.5620 [1.4698; 1.6599], 1.7457 [1.7057; 1.7867], 1.7498 [1.6946; 1.8067] (both ctl slot; wholly above 1); noadv/b 1.0012 [0.9865; 1.0161], 1.0021 [0.9819; 1.0227], 0.9906 [0.9609; 1.0211] (ctl slot) and 1.0337 [0.9552; 1.1187], 1.0059 [0.9877; 1.0245], 1.0032 [0.9672; 1.0407] (thp slot); b/mi 0.9070 [0.8739; 0.9414], 0.9714 [0.9530; 0.9903], 0.9644 [0.9355; 0.9941] (ctl slot) and 0.9351 [0.9226; 0.9479], 0.9658 [0.9550; 0.9768], 0.9616 [0.9411; 0.9825] (thp slot), every interval wholly below 1.

Paired peak-RSS ratios (geometric mean over 12 pairs): `large` thp2/b 1.2898, 1.2896, 1.2897; `large` thp4/b 1.1876, 1.1874, 1.1876; `wild` thp2/b 1.5409, 1.5402, 1.5410; `wild` thp4/b 0.9999, 1.0002, 1.0000. On `large_dense` the ctl-slot arms noadv/b, off/b, rm1/b have paired per-repetition peak-RSS ratios 1.0000-1.0001 across runs and ratio of median peak RSS 1.0000-1.0000; on sparse `large` the same arms shrink peak RSS to 0.0720-0.0721 of `b` (paired geometric mean of per-repetition ratios; ratio of median peak RSS 0.0720-0.0721).

`large_dense` medians across the 6 runs: Sefer `b` anon_huge_peak 1291845632-1291845632 bytes versus noadv/off/rm1 18874368-18874368 bytes and thp2 1480589312-1480589312 / thp4 1421869056-1421869056 bytes; anon_huge_peak share of peak_rss on run×label medians: `b` 63.36-63.37% (numerators 1291845632-1291845632 over denominators 2038521856-2038749184 bytes), `mi` 99.77-99.77% (numerators 1893728256-1893728256 over denominators 1898129408-1898178560 bytes); faults across run medians: b/ctl 203910-203912, noadv/off/rm1 652568-652570, thp2 152299-152299, thp4 168650-168652, mi 1127-1128; kernel_ms medians: b/ctl 420-530, noadv/off/rm1 760-1310 (noadv minimum 760), thp2 350-445, thp4 380-470, mi 70-205.

`large` medians: Sefer `b` peak_rss 527.8-528.0 MiB with anon_huge_peak 510.0-510.0 MiB, kernel_ms 45-80; noadv/off/rm1 peak_rss 38.0-38.2 MiB (paired geometric mean of per-repetition peak-RSS ratios to `b` 0.0720-0.0721; ratio of median peak RSS to `b` 0.0720-0.0721) with anon_huge_peak 18.0-18.0 MiB, kernel_ms 10-40; thp2 peak_rss 680.7-680.9 MiB, thp4 626.8-627.0 MiB; mi peak_rss 1228.2-1228.3 MiB with anon_huge_peak 1224.0-1224.0 MiB and kernel_ms 50-140.

Directional verdicts (each statement is backed by a checker assertion; the report narrative cites these lines and carries no measured value of its own):
- `noadv` and `off` are both no-advice-on-alloc arms and trade sparse `large` against dense `large_dense`: on `large` their paired timing intervals are wholly below 1 on every run (paired geometric means noadv/b 0.3016-0.3569 and 0.1464-0.3088, off/b 0.3231-0.3784); on `large_dense` the same pairs are wholly above 1 on every run (noadv/b 2.2685-2.2826 and 1.6354-2.1228, off/b 2.2764-2.3012) — a tradeoff, not a general win.
- Off and `noadv` diverge on `vecgrow`: off/b is wholly above 1 in every ctl-slot run (paired geometric means 1.5620 [1.4698; 1.6599], 1.7457 [1.7057; 1.7867], 1.7498 [1.6946; 1.8067]), while noadv/b intervals contain 1 in every run of both slots.
- `rm1` on `vecgrow`: point estimates 0.9700-1.0048; the largest observed point-estimate departure from 1 is about 3% and the minimum lower CI bound is 0.9446, so the intervals admit a larger effect than the point estimates show.
- Lowering the block threshold from 8 MiB to 2/4 MiB helps dense `large_dense` time (thp2/b and thp4/b wholly below 1 on every thp run) but costs peak RSS on sparse `large` and on `wild` thp2 (guard table above); the per-cell RSS owner rule rejects both threshold candidates on `large` in every run and thp2 on `wild`, while `wild` thp4 passes via both alternatives.
- On `large_dense` the ctl-slot arms are RSS-neutral: paired per-repetition ratios 1.0000-1.0001, ratio of median peak RSS 1.0000-1.0000.

Per-cell RSS owner rule (pass iff median peak-RSS ratio <= 1.10 OR median delta <= 64 MiB, per run×scenario×arm on the 12-rep median peak RSS of the cell; negative deltas satisfy the delta arm):

| Slot | Pair | Scenario | median ratio (min-max over runs) | median delta (min-max, MiB) | runs failing both conditions (of 3) |
|---|---|---|---:|---:|---:|
| ctl | noadv/b | grow64 | 1.0000-1.0000 | -0.01-0.03 | 0 |
| ctl | off/b | grow64 | 1.0000-1.0000 | 0.01-0.04 | 0 |
| ctl | rm1/b | grow64 | 1.0000-1.0000 | -0.00-0.06 | 0 |
| ctl | noadv/b | grow1k | 1.0000-1.0000 | 0.00-0.02 | 0 |
| ctl | off/b | grow1k | 1.0000-1.0000 | -0.01-0.00 | 0 |
| ctl | rm1/b | grow1k | 1.0000-1.0000 | 0.01-0.01 | 0 |
| ctl | noadv/b | growmix | 1.0000-1.0000 | -0.01-0.01 | 0 |
| ctl | off/b | growmix | 1.0000-1.0000 | -0.02-0.02 | 0 |
| ctl | rm1/b | growmix | 1.0000-1.0000 | 0.00-0.01 | 0 |
| ctl | noadv/b | regrow | 1.0000-1.0000 | -0.00-0.01 | 0 |
| ctl | off/b | regrow | 1.0000-1.0000 | -0.03-0.02 | 0 |
| ctl | rm1/b | regrow | 1.0000-1.0000 | 0.01-0.02 | 0 |
| ctl | noadv/b | wild | 1.0000-1.0003 | -0.01-0.03 | 0 |
| ctl | off/b | wild | 0.9998-1.0002 | -0.03-0.03 | 0 |
| ctl | rm1/b | wild | 0.9998-1.0001 | -0.02-0.01 | 0 |
| ctl | noadv/b | phase | 0.9999-1.0001 | -0.04-0.02 | 0 |
| ctl | off/b | phase | 1.0000-1.0001 | -0.01-0.02 | 0 |
| ctl | rm1/b | phase | 0.9999-1.0000 | -0.03-0.01 | 0 |
| ctl | noadv/b | large | 0.0720-0.0721 | -489.76--489.75 | 0 |
| ctl | off/b | large | 0.0720-0.0721 | -489.78--489.75 | 0 |
| ctl | rm1/b | large | 0.0720-0.0721 | -489.78--489.74 | 0 |
| ctl | noadv/b | large_dense | 1.0000-1.0000 | -0.05--0.04 | 0 |
| ctl | off/b | large_dense | 1.0000-1.0000 | -0.06--0.05 | 0 |
| ctl | rm1/b | large_dense | 1.0000-1.0000 | -0.05--0.04 | 0 |
| ctl | noadv/b | vecgrow | 0.9999-1.0000 | -0.02--0.01 | 0 |
| ctl | off/b | vecgrow | 0.9998-1.0000 | -0.05-0.01 | 0 |
| ctl | rm1/b | vecgrow | 0.9999-1.0000 | -0.02--0.01 | 0 |
| thp | thp2/b | grow64 | 1.0000-1.0000 | -0.02-0.03 | 0 |
| thp | thp4/b | grow64 | 1.0000-1.0000 | 0.01-0.05 | 0 |
| thp | noadv/b | grow64 | 1.0000-1.0000 | -0.01-0.04 | 0 |
| thp | thp2/b | grow1k | 1.0000-1.0000 | -0.04-0.04 | 0 |
| thp | thp4/b | grow1k | 1.0000-1.0000 | -0.03-0.02 | 0 |
| thp | noadv/b | grow1k | 1.0000-1.0000 | -0.04-0.04 | 0 |
| thp | thp2/b | growmix | 1.0000-1.0000 | -0.06--0.02 | 0 |
| thp | thp4/b | growmix | 1.0000-1.0000 | -0.06--0.01 | 0 |
| thp | noadv/b | growmix | 1.0000-1.0000 | -0.06--0.01 | 0 |
| thp | thp2/b | regrow | 1.0000-1.0000 | -0.01-0.01 | 0 |
| thp | thp4/b | regrow | 1.0000-1.0000 | -0.03-0.02 | 0 |
| thp | noadv/b | regrow | 1.0000-1.0000 | -0.03-0.01 | 0 |
| thp | thp2/b | wild | 1.5401-1.5410 | 64.40-64.43 | 3 |
| thp | thp4/b | wild | 0.9998-1.0003 | -0.02-0.04 | 0 |
| thp | noadv/b | wild | 0.9999-1.0001 | -0.01-0.01 | 0 |
| thp | thp2/b | phase | 0.9999-1.0000 | -0.04-0.00 | 0 |
| thp | thp4/b | phase | 0.9998-1.0000 | -0.06-0.01 | 0 |
| thp | noadv/b | phase | 1.0000-1.0000 | -0.01-0.01 | 0 |
| thp | thp2/b | large | 1.2896-1.2898 | 152.93-152.94 | 3 |
| thp | thp4/b | large | 1.1874-1.1876 | 98.96-99.02 | 3 |
| thp | noadv/b | large | 0.0721-0.0724 | -489.76--489.75 | 0 |
| thp | thp2/b | large_dense | 1.0000-1.0000 | -0.01-0.01 | 0 |
| thp | thp4/b | large_dense | 1.0000-1.0000 | -0.03-0.01 | 0 |
| thp | noadv/b | large_dense | 1.0000-1.0000 | -0.08--0.05 | 0 |
| thp | thp2/b | vecgrow | 1.0000-1.0001 | -0.01-0.02 | 0 |
| thp | thp4/b | vecgrow | 1.0000-1.0000 | -0.01-0.01 | 0 |
| thp | noadv/b | vecgrow | 1.0000-1.0000 | -0.01-0.01 | 0 |

Guard outcome: `thp2` fails the rule on `wild` in every run (ratio and delta both above the thresholds); `thp2` fails the rule on `large` in every run (ratio and delta both above the thresholds); `thp4` fails the rule on `large` in every run (ratio and delta both above the thresholds); `wild` thp4 passes via both alternatives (median ratio 1.0001, median delta 0.02 MiB); every ctl-slot cell passes on at least one alternative.

Fresh-advice activation (telemetry counts advice-wrapper attempts and submitted bytes, not realloc operations or moves): slot `ctl` — active records (realloc_move attempts > 0) as active of total: noadv 36 of 324 (all `vecgrow`, median 10 attempts and 293601280 submitted bytes per active record); rm1 36 of 324 (all `vecgrow`, median 11 attempts and 297795584 submitted bytes per active record); off 0 of 324 with both origins at zero attempts and zero bytes in every record; alloc medians: noadv median 0 attempts and 0 submitted bytes over all 324 records, off median 0 attempts and 0 submitted bytes over all 324 records, rm1 median 0 attempts and 0 submitted bytes over all 324 records. slot `thp` — active records (realloc_move attempts > 0) as active of total: noadv 36 of 324 (all `vecgrow`, median 10 attempts and 293601280 submitted bytes per active record); alloc medians: noadv median 0 attempts and 0 submitted bytes over all 324 records. Telemetry is absent from every b/ctl/mi/thp2/thp4 record (2592 records; 3888 total minus 1296 telemetry-label records).

Source integrity: 6 of 6 runs decompress to exactly the committed raw.sha256 digest and raw.bytes count; all 3888 checksums agree within their (rep, scenario) group; every record matches its slot rotation position.
<!-- board:end -->

## Checked verdicts

The generated block above is asserted by the board checker against the full dataset; every measured direction and number lives there, including the generated directional-verdict lines. The prose below only names those generated statements; it states no measured value or directional result of its own.

**(a) Advice-origin controls.** The generated directional-verdict lines covering the two no-advice-on-alloc arms, the paired peak-RSS paragraph and the medians tables carry this verdict; the residency data cited there is descriptive, not a mechanism proof.

**(b) Realloc-move hint.** The generated `rm1` `vecgrow` line (point-estimate span, largest point-estimate departure, minimum lower CI bound) and the fresh-advice activation paragraph carry this verdict, including the statement that the intervals admit a larger effect than the point estimates.

**(c) Dense Large gap to mimalloc and threshold sweep.** The generated `b/mi` `large_dense` assertions, the threshold-sweep directional line and the guard-outcome sentence under the per-cell RSS owner rule table carry this verdict, including the per-cell guard outcomes named there.

**(d) `<2 MiB` huge-page eligibility is hypothesis only.** The observation that blocks below 2 MiB do not receive huge pages is consistent with the recorded anon_huge_peak shares and fault counts in the generated block, but direct bytes-by-size-class advice data was not measured, so "smaller blocks cannot get huge pages under THP madvise" is stated as a hypothesis, not a demonstrated fact.

## Memory and page faults

The board owns the measured `anon_huge_peak`, `faults` and `kernel_ms` medians for `large`, `large_dense` and `vecgrow` (see the generated block and the medians tables). These are descriptive: they correlate the advice settings with residency and kernel time and do not isolate a mechanism, and the `<2 MiB` eligibility statement above remains hypothesis.

## Limitations

Real applications, Windows/macOS, THP `always`/`never`, other buffers (beyond the nine judge scenarios), and the RSS guard under other load shapes were not measured. Hosted machines are shared; each host model has one to three runs; three runs and one seed per slot do not establish broader behavior. The telemetry counts advice-wrapper attempts, not actual moved-realloc operations. No across-host pooled estimate is claimed anywhere.

## Reproduction

Use the exact slot data at `docs/perf/p353/p353_slot_ctl.yml` and `docs/perf/p353/p353_slot_thp.yml`. Copy one into a throwaway workflow branch as a temporary workflow for manual dispatch; **never add it to `.github/workflows/` on main** — the slot file is a measurement workflow, not a product workflow.

1. Record the machine (CPU model and logical core count, THP state, Rust version, commit) and `git status`.
2. Build once with `cargo build --release --example g1_wild_judge --features "production internals bench-internals"`; copy the executable to `$OUT/bin/vj` and record its SHA-256. The binary itself is not uploaded.
3. Smoke the slot's arms, seed 1, scale 0.03125, each launch `vj scenario arm 1 0.03125` in its own process. Slot `ctl`: `wild` for arms `sefer sefer_noadv sefer_off sefer_rm1 mi`, then `large_dense` and `vecgrow` for `sefer` and `sefer_rm1`. Slot `thp`: `wild` for arms `sefer sefer_thp2 sefer_thp4 sefer_noadv mi`, then `large_dense` and `vecgrow` for `sefer` and `sefer_thp2`. Exact smoke behavior (from the slot workflow files): the smoke output is truncated; for each new scenario the output filters lines beginning `{` and keeps the first 900 bytes; the final grep for label and `fresh_advice_telemetry` echoes is suffixed with `|| true` and is therefore **not** a failing validation — the smoke does **not** validate label presence. The `sed` rotation used for the full run injects rep and label only for the primary paired rotation.
4. Rotate scenarios `(grow64 grow1k growmix regrow wild phase large large_dense vecgrow)` and the slot's six labels over repetitions 1–12 with `labels[(rep + scenario_index + k) % 6]`, running each launch as `vj scenario arm 1 1` in its own process. On a launch failure: count it, append the failure and the first 400 bytes of stderr to `failures.txt`, and continue the rotation; after the full rotation fail the job if the failure count is nonzero.
5. Upload exactly `raw.jsonl`, `machine.txt`, `bin.sha256`, `status.txt`, `smoke.txt`, `failures.txt` (the binary is not uploaded).

Negative controls (temporary copies only; originals untouched): corrupting the gzip, mismatching `raw.sha256`/`raw.bytes`, deleting a required field, and setting a checksum to `null` are each rejected by `--check`.

## Next steps

The dense Large gap is handed to item 162 of [OPEN_ITEMS.md](OPEN_ITEMS.md) (medium-Large pool/arena with an RSS guard); item 161 keeps the P337 owner decision open. No allocator code or default changed in this measurement.

## Recommendations

- No default was changed as part of this measurement; whether any default should change is an owner decision. The evidence basis is the per-scenario paired ratios in the generated board and the generated directional-verdict lines for each alternative arm.
- Whether a no-alloc-origin advice setting suits sparse-touch Large-heavy workloads is an owner decision; the evidence base is the generated directional-verdict lines on the no-advice-on-alloc arms and the paired peak-RSS paragraph in the block, not this prose.
- Whether to adopt the 2/4 MiB thresholds is an owner decision; the evidence basis is the generated guard-outcome sentence and the per-cell RSS owner rule table (≤ +10% median ratio or ≤ +64 MiB median delta, both alternatives per cell) in the block.
- Whether realloc-move advice (`rm1`) merits a knob is an owner decision; the generated `rm1` `vecgrow` line and the activation paragraph in the block carry the basis.

No measured number or directional result appears in this section; see the generated block and [board](p353/p353_board.md).
