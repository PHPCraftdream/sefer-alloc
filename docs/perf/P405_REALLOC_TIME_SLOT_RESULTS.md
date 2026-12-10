# P405 — Realloc-time slot results (docs-only measurement report)

Status: **measurement report; code and defaults unchanged.** This document
reports the executed preregistered P405 realloc-time slot (design
`docs/perf/P405_REALLOC_TIME_SLOT_DESIGN.md`, slot draft
`docs/perf/p405/p405_slot.yml`, task #364, artifacts of run `48442638932`).
It is a `bench`-class, measurement-only verdict: no allocator code, no
default, and no feature composition changed. The GO/NO-GO decision is the
owner's; this report supplies the preregistered numbers and criterion flags
only.

Related: card 161 in `docs/perf/OPEN_ITEMS.md`.

## 1. What was measured (measurement scope, not a product claim)

**Allocator layer under test / entry point under test:** the hosted-direct-call judge layer only — `g1_wild_judge` making direct `a_alloc`/`a_realloc` calls with NO `#[global_allocator]` installed; the P337 geometric realloc chains, three preregistered scenarios and arms as listed below. This is NOT a `#[global_allocator]`-substrate measurement and its verdict does not generalize to one.

- The direct-call judge `g1_wild_judge` (`a_alloc`/`a_realloc` direct calls,
  NO `#[global_allocator]`), three scenarios: `realloc_x2_cold`
  (informational), `realloc_x2_warm` (owner decision-relevant),
  `realloc_x1p25` (owner decision-relevant); arms `sefer` (default
  configuration), `sefer_rm1` (rm1 advice configuration), `mi` (mimalloc).
- Every arm ran on the SAME single build per job with
  `production internals bench-internals`: the realloc counters require
  `bench-internals`, so **all reported times include the instrumentation
  overhead**. Nothing in this report is, or may be quoted as, uninstrumented
  performance.
- 40 paired repetitions per scenario (120 measured records), one smoke per
  arm; paired rotation as preregistered; one host and one binary per
  scenario; nothing pooled across scenarios or hosts.
- Primary paired-ratio metric: `realloc_wall_ns / ops` (the preregistered
  slot-reducer definition; `realloc_wall_ns` is the judge's own timed-region
  timer and the design-designated ratio time). Control metric: the separate
  judge-recorded `ns_per_op` field. Paired ratios are geometric means of
  within-repetition ratios with a Student-t 95% interval, df = 39,
  tcrit = 2.022691 (n = 40 pairs), exactly as preregistered.
- Percentages in this report state numerator and denominator explicitly:
  pct = (point ratio − 1) × 100, i.e. numerator = (ratio − 1),
  denominator = 1, unit percent.

## 2. Source identity and slot defect log

- Two slot runs were dispatched; their code states were NOT identical, and
  no single HEAD covers both:
  - **Run 1** — run ID `48441308927`, slot commit
    `2da4f1c03feabd9469e3111f725aec6182978d56`. Its capture pipeline was
    defective (verdict output landed in `raw.jsonl`; see the defect log
    below). No run 1 artifacts or data were preserved; nothing in this
    report comes from run 1.
  - **Run 2** — run ID `48442638932`, slot commit
    `0377bfb91e4cb9b2dbbb7e6f6e766ca0d23fbcc8`, main base
    `b44038df9c647745af34aedd2d73b398cd998c4e`, dispatched manually on a
    temporary branch as supplied. **All artifacts reported here belong to
    run 2 only**: every scenario's `machine.txt` records the run 2 commit
    `0377bfb91e4cb9b2dbbb7e6f6e766ca0d23fbcc8`, and the digest verifies
    this fail-closed.
- Host identity per scenario (from `machine.txt`, printed by the digest).
  These are the recorded CPU/kernel strings only; the artifacts carry no
  host identifier, so nothing beyond these recorded values is claimed:
  - The recorded CPU/kernel identity of `realloc_x2_cold` (AMD EPYC 9V74
    80-Core Processor, Linux 7.0.0-1020-azure) differs from that of
    `realloc_x2_warm` and `realloc_x1p25` (Intel(R) Xeon(R) 6975P-C, Linux
    7.0.0-1018-aws); rustc 1.100.1 in all three. The artifacts do not carry
    host IDs, so whether two or three physical hosts were involved is not
    observable from the evidence; nothing is compared across scenarios —
    every ratio is within-scenario, paired on one recorded host identity and
    one binary.
- Judge binary SHA-256 per scenario (from `bin.sha256`, copied verbatim):
  `realloc_x2_cold` `1b4584fd8b6b0eaf3b3848480bc2e32bbc25894bdc42ad52772150bc2a525a93`;
  `realloc_x2_warm` `14cf556af59791026aae2790e6b6ba59917f86938382e4b05a8f90050df25e17`;
  `realloc_x1p25` `83eef77dfe7b0d88e296d7ca89a69e789966ca3f91483e524d75624a3c383794`.
  (Three different binaries, one per scenario job, as preregistered.)
- **Defect log (both slot runs, `git status.txt` was empty in every recorded
  directory and is therefore NOT copied into the evidence tree):**
  1. Run 1 (`48441308927`, commit
     `2da4f1c03feabd9469e3111f725aec6182978d56`): the capture pipeline wrote
     the `jq -e -c` verdict output (`true`/`false` lines) into `raw.jsonl`
     instead of the JSON records; run 1's artifacts are superseded, no run 1
     data was preserved, and run 1 is not reproduced here.
  2. Run 2 (the run reported here, `48442638932`, commit `0377bfb...`): the
     slot validator required the nonexistent record field `elapsed_ns`; all three scenario jobs failed at the Validate records step
     because the validator required nonexistent `elapsed_ns`; the
     actual judge records carry the timed-region timer at
     `realloc_counters.realloc_wall_ns` and the separate judge metric
     `ns_per_op` at the record root. The validator in
     `docs/perf/p405/p405_slot.yml` has been fixed to the actual fields;
     the run's data were digested OFFLINE by
     `docs/perf/p405/p405_results_digest.py` after the fact. The slot was
     NOT rerun (no rerun without a parent decision); the preregistered
     embedded reducer PYRED was extracted verbatim from the slot YAML and
     executed unchanged on the raw records as the offline substitute
     (§6), and it passes and agrees with the digest.
  3. Run-2 data are offline-digested (as stated above) and the slot was not
     rerun absent a parent decision; the reported artifacts are run 2 only.

## 3. Raw evidence identity

Per scenario under `docs/perf/p405/results/<scenario>/`:
`raw.jsonl.gz` (120 records, gzipped individually), `smoke.jsonl` (3
records), `machine.txt`, `bin.sha256`. Unpacked SHA-256 and sizes:

| scenario | file | bytes (unpacked) | SHA-256 (unpacked) |
|---|---|---:|---|
| realloc_x2_cold | raw.jsonl | 307491 | `a4d9ba3c033e6ddf22c93e040b0ae4e2205312633213692f48c643bdbf8c425e` |
| realloc_x2_cold | smoke.jsonl | 7656 | `90badd825e47fd76465a35b911bc7d8364614febb9c8b092cfba20b311f00165` |
| realloc_x2_cold | machine.txt | 450 | `dcd5d6a5e39b7d0893c833983682e19c1c3ff4492d816af26ee5bab15518f097` |
| realloc_x2_cold | bin.sha256 | 109 | `8de8c3dbb7bd9689b294ffa82bdeb048381727785c85a5359800b465d9c7021e` |
| realloc_x2_warm | raw.jsonl | 307364 | `2efdf18c7a3a56bb9847b494376b2bea05a031f097936478b5dd587708e72c6b` |
| realloc_x2_warm | smoke.jsonl | 7652 | `cc39dc221b39936a637b541d820c6331bfafd81f9bb8c49d55e7957c1216a443` |
| realloc_x2_warm | machine.txt | 441 | `37a7921688a47b2d9a1defa94505d439ae62a78c0e9dec1e55b3322e4cfd7098` |
| realloc_x2_warm | bin.sha256 | 109 | `dde434400d162bf5a799cd03592364d5385d8bc6b5295688a6d2072edcd0e11d` |
| realloc_x1p25 | raw.jsonl | 304615 | `bd13ad0d0125d3039fd92cb2663eafb01fe7473738faabebfa5f71bb52e2a50d` |
| realloc_x1p25 | smoke.jsonl | 7584 | `c066bf723763a4df3a71c74cf726f6f63f40267ba4850e37c62f96cb3089f552` |
| realloc_x1p25 | machine.txt | 439 | `9035e9cfe7c3012a3b907ed805087372a0fda2f0dfe33a0df4e550fb24da3dcd` |
| realloc_x1p25 | bin.sha256 | 107 | `c765b13c320344bbba4c074654477022c6786dc954bf1b844cf6e19f63d23531` |

Evidence notes, verified and recorded for honesty. Every claim below was
re-verified by hash/size computation over the committed evidence (commands
and outputs in §6):

- Compressed `raw.jsonl.gz` sizes: 8699 / 8546 / 8097 bytes (cold / warm /
  x1p25); compressed SHA-256: cold `213f21bf3fca050659c596f14f499d11c04530377a42012f3e07a75771c1e050`,
  warm `a6ceb2db3afa72be14f58cbb7331d2c26ce7fa06d2f483abdfe22105c6673c9f`,
  x1p25 `c857dd4784718f43e41507a0639e35cab78a5c98443f5c57389141eb31047cf6`.
- Unpacked `raw.jsonl` sizes (307491 / 307364 / 304615 bytes) and SHA-256
  (table above) are computed by decompressing the committed compressed
  evidence — this identity is VERIFIED against the committed bytes.
- Original source identity IS established by DIRECT comparison: the
  original raw machine-input files of this run were supplied by the owner
  from an external, read-only source tree (folders
  `p405-slot-<scenario>-48442638932`, each holding `raw.jsonl.gz`,
  `smoke.jsonl`, `machine.txt`, `bin.sha256`, and an empty `status.txt`;
  the machine-local source paths are deliberately not reproduced in this
  report). A read-only byte comparison of every source file against the
  committed evidence was run (`python -B -I`, helper mode
  `--compare-source`, §6): **the compressed `raw.jsonl.gz` bytes are
  byte-identical to the source (and therefore the unpacked bytes, sizes
  307491 / 307364 / 304615 and SHA-256 as tabulated above, are the exact
  decompression of the source originals); `smoke.jsonl`, `machine.txt` and
  `bin.sha256` are byte-identical as well** (sizes 7656/7652/7584,
  450/441/439, 109/109/107; SHA-256 as tabulated in §3). `status.txt` was
  empty (0 bytes) in every source directory and matches the committed
  decision not to copy it. Bit-identity of the committed evidence to the
  original source-tree bytes is therefore ESTABLISHED by direct
  comparison; the earlier draft's statement that the pre-gzip source
  originals were not preserved is RETRACTED as wrong.
- The `status.txt` files were empty (0 bytes) in all three
  directories and were deliberately not copied; their emptiness is the
  content being preserved (a clean build tree at measurement time).

## 4. Results tables

The block below is generated by
`docs/perf/p405/p405_results_digest.py` (`python -B -I`) and is copied
VERBATIM; byte identity of this block against
`docs/perf/p405/p405_tables.generated.md` is verified by
`--check-report` (§6). Do not edit the block by hand.

<!-- BEGIN GENERATED P405 RESULTS TABLES (docs/perf/p405/p405_results_digest.py, verbatim) -->
### P405 slot results (run 48442638932, HEAD 0377bfb91e4cb9b2dbbb7e6f6e766ca0d23fbcc8)

Generated by `docs/perf/p405/p405_results_digest.py` (Python stdlib only, `python -B -I`, `--results-dir docs/perf/p405/results`). 120 measured records per scenario (40 paired repetitions x 3 arms), one host and one binary per scenario. PRIMARY paired-ratio metric: `realloc_wall_ns / ops` (the preregistered slot-reducer definition); CONTROL: the judge-recorded `ns_per_op` field. Paired ratios are geometric means of within-repetition ratios with a Student-t 95% interval (df = 39, tcrit = 2.022691). All times include bench-internals instrumentation overhead: this is NOT uninstrumented performance. Percentages state numerator and denominator explicitly: pct = (point ratio - 1) x 100, i.e. numerator = (ratio - 1), denominator = 1, unit percent. The GO/NO-GO decision is the owner's.

#### realloc_x2_cold (host: AMD EPYC 9V74 80-Core Processor (4 logical cores))

| arm | median realloc_wall_ns (ns) | median ns_per_op = realloc_wall_ns/ops (ns) | median judge ns_per_op (ns) | median peak RSS (MiB) | median end RSS (MiB) | median faults |
|---|---:|---:|---:|---:|---:|---:|
| sefer | 1616572 | 89809.6 | 81291.8 | 5.3 | 5.3 | 1289 |
| sefer_rm1 | 980693 | 54482.9 | 47750.6 | 7.3 | 7.3 | 781 |
| mi | 1076452 | 59802.9 | 52982.6 | 20.9 | 20.9 | 181 |

| pair (numerator/denominator) | metric | point | 95% interval | upper <= 1.10? | pct: numerator = point - 1, denominator = 1 (percent) | criterion |
|---|---|---:|---|---|---:|---|
| sefer/mi | primary realloc_wall_ns/ops | 1.5506 | [1.4999; 1.6030] | n/a | +55.06 = ((1.5506) - 1) / 1 x 100 | informational only (no owner timing criterion) |
| sefer/mi | control judge ns_per_op | 1.5764 | [1.5217; 1.6332] | n/a | +57.64 = ((1.5764) - 1) / 1 x 100 | control metric |
| sefer_rm1/mi | primary realloc_wall_ns/ops | 0.9246 | [0.9002; 0.9496] | n/a | -7.54 = ((0.9246) - 1) / 1 x 100 | not an owner criterion |
| sefer_rm1/mi | control judge ns_per_op | 0.9057 | [0.8789; 0.9333] | n/a | -9.43 = ((0.9057) - 1) / 1 x 100 | control metric |
| sefer_rm1/sefer | primary realloc_wall_ns/ops | 0.5963 | [0.5838; 0.6090] | n/a | -40.37 = ((0.5963) - 1) / 1 x 100 | separate row/flag-choice evidence, not an owner criterion |
| sefer_rm1/sefer | control judge ns_per_op | 0.5745 | [0.5622; 0.5870] | n/a | -42.55 = ((0.5745) - 1) / 1 x 100 | control metric |

Unpacked raw.jsonl identity for this scenario: 307491 bytes, SHA-256 a4d9ba3c033e6ddf22c93e040b0ae4e2205312633213692f48c643bdbf8c425e (decompressed from the committed raw.jsonl.gz).

| arm | median peak RSS (MiB) | peak-RSS ratio vs sefer | peak-RSS delta vs sefer (MiB) | breach (ratio > 1.10 AND delta > 64 MiB) |
|---|---:|---:|---:|---|
| sefer | 5.3 | 1.0000 = 5568512 / 5568512 | +0.0 = (5568512 - 5568512) / 1048576 | no |
| sefer_rm1 | 7.3 | 1.3737 = 7649280 / 5568512 | +2.0 = (7649280 - 5568512) / 1048576 | no |
| mi | 20.9 | 3.9283 = 21874688 / 5568512 | +15.6 = (21874688 - 5568512) / 1048576 | no |

Memory rule (ratio > 1.10 AND delta > 64 MiB vs current `sefer`): no breach in this scenario. end RSS and faults are reported above for information only.

#### realloc_x2_warm (host: Intel(R) Xeon(R) 6975P-C (4 logical cores))

| arm | median realloc_wall_ns (ns) | median ns_per_op = realloc_wall_ns/ops (ns) | median judge ns_per_op (ns) | median peak RSS (MiB) | median end RSS (MiB) | median faults |
|---|---:|---:|---:|---:|---:|---:|
| sefer | 1099677 | 61093.2 | 56595.7 | 5.3 | 5.3 | 1296 |
| sefer_rm1 | 844016 | 46889.8 | 43473.8 | 7.3 | 7.3 | 788 |
| mi | 1005668 | 55870.4 | 52287.4 | 20.9 | 20.9 | 182 |

| pair (numerator/denominator) | metric | point | 95% interval | upper <= 1.10? | pct: numerator = point - 1, denominator = 1 (percent) | criterion |
|---|---|---:|---|---|---:|---|
| sefer/mi | primary realloc_wall_ns/ops | 1.1040 | [1.0691; 1.1399] | no | +10.40 = ((1.1040) - 1) / 1 x 100 | owner criterion NOT met |
| sefer/mi | control judge ns_per_op | 1.0952 | [1.0616; 1.1299] | n/a | +9.52 = ((1.0952) - 1) / 1 x 100 | control metric |
| sefer_rm1/mi | primary realloc_wall_ns/ops | 0.8318 | [0.8008; 0.8639] | n/a | -16.82 = ((0.8318) - 1) / 1 x 100 | not an owner criterion |
| sefer_rm1/mi | control judge ns_per_op | 0.8275 | [0.7968; 0.8594] | n/a | -17.25 = ((0.8275) - 1) / 1 x 100 | control metric |
| sefer_rm1/sefer | primary realloc_wall_ns/ops | 0.7534 | [0.7256; 0.7823] | n/a | -24.66 = ((0.7534) - 1) / 1 x 100 | separate row/flag-choice evidence, not an owner criterion |
| sefer_rm1/sefer | control judge ns_per_op | 0.7556 | [0.7281; 0.7841] | n/a | -24.44 = ((0.7556) - 1) / 1 x 100 | control metric |

Unpacked raw.jsonl identity for this scenario: 307364 bytes, SHA-256 2efdf18c7a3a56bb9847b494376b2bea05a031f097936478b5dd587708e72c6b (decompressed from the committed raw.jsonl.gz).

| arm | median peak RSS (MiB) | peak-RSS ratio vs sefer | peak-RSS delta vs sefer (MiB) | breach (ratio > 1.10 AND delta > 64 MiB) |
|---|---:|---:|---:|---|
| sefer | 5.3 | 1.0000 = 5570560 / 5570560 | +0.0 = (5570560 - 5570560) / 1048576 | no |
| sefer_rm1 | 7.3 | 1.3765 = 7667712 / 5570560 | +2.0 = (7667712 - 5570560) / 1048576 | no |
| mi | 20.9 | 3.9301 = 21893120 / 5570560 | +15.6 = (21893120 - 5570560) / 1048576 | no |

Memory rule (ratio > 1.10 AND delta > 64 MiB vs current `sefer`): no breach in this scenario. end RSS and faults are reported above for information only.

#### realloc_x1p25 (host: Intel(R) Xeon(R) 6975P-C (4 logical cores))

| arm | median realloc_wall_ns (ns) | median ns_per_op = realloc_wall_ns/ops (ns) | median judge ns_per_op (ns) | median peak RSS (MiB) | median end RSS (MiB) | median faults |
|---|---:|---:|---:|---:|---:|---:|
| sefer | 240597 | 7076.4 | 6010.5 | 3.5 | 3.5 | 334 |
| sefer_rm1 | 239556 | 7045.8 | 5972.2 | 3.5 | 3.5 | 336 |
| mi | 836892 | 24614.5 | 22511.0 | 8.9 | 8.9 | 175 |

| pair (numerator/denominator) | metric | point | 95% interval | upper <= 1.10? | pct: numerator = point - 1, denominator = 1 (percent) | criterion |
|---|---|---:|---|---|---:|---|
| sefer/mi | primary realloc_wall_ns/ops | 0.2848 | [0.2750; 0.2949] | yes | -71.52 = ((0.2848) - 1) / 1 x 100 | owner criterion MET |
| sefer/mi | control judge ns_per_op | 0.2646 | [0.2563; 0.2731] | n/a | -73.54 = ((0.2646) - 1) / 1 x 100 | control metric |
| sefer_rm1/mi | primary realloc_wall_ns/ops | 0.2835 | [0.2742; 0.2930] | n/a | -71.65 = ((0.2835) - 1) / 1 x 100 | not an owner criterion |
| sefer_rm1/mi | control judge ns_per_op | 0.2627 | [0.2543; 0.2713] | n/a | -73.73 = ((0.2627) - 1) / 1 x 100 | control metric |
| sefer_rm1/sefer | primary realloc_wall_ns/ops | 0.9954 | [0.9569; 1.0355] | n/a | -0.46 = ((0.9954) - 1) / 1 x 100 | separate row/flag-choice evidence, not an owner criterion |
| sefer_rm1/sefer | control judge ns_per_op | 0.9927 | [0.9540; 1.0330] | n/a | -0.73 = ((0.9927) - 1) / 1 x 100 | control metric |

Unpacked raw.jsonl identity for this scenario: 304615 bytes, SHA-256 bd13ad0d0125d3039fd92cb2663eafb01fe7473738faabebfa5f71bb52e2a50d (decompressed from the committed raw.jsonl.gz).

| arm | median peak RSS (MiB) | peak-RSS ratio vs sefer | peak-RSS delta vs sefer (MiB) | breach (ratio > 1.10 AND delta > 64 MiB) |
|---|---:|---:|---:|---|
| sefer | 3.5 | 1.0000 = 3682304 / 3682304 | +0.0 = (3682304 - 3682304) / 1048576 | no |
| sefer_rm1 | 3.5 | 0.9956 = 3665920 / 3682304 | -0.0 = (3665920 - 3682304) / 1048576 | no |
| mi | 8.9 | 2.5273 = 9306112 / 3682304 | +5.4 = (9306112 - 3682304) / 1048576 | no |

Memory rule (ratio > 1.10 AND delta > 64 MiB vs current `sefer`): no breach in this scenario. end RSS and faults are reported above for information only.

Memory-rule summary across all reported scenarios: no breach in any scenario

Owner criterion verdict inputs (primary sefer/mi upper bounds): realloc_x2_cold = 1.6030; realloc_x2_warm = 1.1399; realloc_x1p25 = 0.2949
<!-- END GENERATED P405 RESULTS TABLES -->

The preregistered embedded slot reducer (PYRED) was extracted verbatim from
`docs/perf/p405/p405_slot.yml` and run unchanged, `python -B -I`, on each
scenario's raw records: all three runs pass and agree with the digest
exactly — cold `sefer/mi` 1.5506 [1.4999; 1.6030], warm `sefer/mi` 1.1040
[1.0691; 1.1399], x1p25 `sefer/mi` 0.2848 [0.2750; 0.2949]; arm medians and
RSS figures identical to §4. No discrepancy exists to fix.

## 5. Verdict against the preregistered criteria

Owner timing criterion (preregistered): upper bound of the paired 95%
interval of `sefer/mi` ≤ 1.10 on `realloc_x2_warm` AND on `realloc_x1p25`;
cold x2 informational. Applied exactly, from the primary metric:

| scenario | sefer/mi point (95% interval) | criterion flag |
|---|---|---|
| realloc_x2_warm | 1.1040 [1.0691; 1.1399] | **NOT met** (upper 1.1399 > 1.10) |
| realloc_x1p25 | 0.2848 [0.2750; 0.2949] | **MET** (upper 0.2949 ≤ 1.10) |
| realloc_x2_cold | 1.5506 [1.4999; 1.6030] | informational only |

**The owner's goal is NOT achieved on the warmed x2 chain**: the interval
crosses the 1.10 threshold — it does not lie wholly above 1.10 — but its
upper bound 1.1399 exceeds the preregistered criterion of 1.10 (point
+10.40 %, i.e. numerator = 1.1040 − 1,
denominator = 1), so the default `sefer` is measurably slower than
mimalloc on this chain on this host under this instrumented build. The
x1.25 chain passes with a large margin (sefer ≈ 3.5× faster; point
−71.52 %, numerator = 0.2848 − 1, denominator = 1). Per the preregistered
reporting duty, because the warm x2 `sefer/mi` exceeds 1.10, the candidate
costs REFLECTED BY THE COUNTERS in the failing chain are: the 13 moves per
chain (11 Small-class moves and 2 Large `ReallocMove` moves, 2,359,232
bytes copied per chain, 3 of 16 reallocs in place), against a zero-move
equivalent. No time attribution beyond these counted moves is claimed.

`sefer_rm1/sefer` (separate row/flag-choice evidence, not a substitute for
the criterion): warm x2 0.7534 [0.7256; 0.7823] (rm1 faster than default on
this chain), x1p25 0.9954 [0.9569; 1.0355] (interval straddles 1), cold x2
0.5963 [0.5838; 0.6090]. The rm1 x2 oracle held everywhere:
`realloc_advice_applicable = true` with exactly 1 advice attempt per
record; x1p25 advice not applicable with exactly 0 attempts; ordinary
`sefer` attempts null. This is evidence about the rm1 flag choice only and
does not by itself justify any default or advertising change.

**Owner memory rule** (applied exactly, per scenario, to every arm vs
current `sefer`; breach iff median peak-RSS ratio > 1.10 AND median delta >
64 MiB): **no breach in any scenario** — the largest ratio is `mi` 3.93
with delta +15.6 MiB (cold), which fails the AND; `sefer_rm1` reaches
ratio 1.38 with delta +2.0 MiB (warm), also no breach. No performance win
or loss in this slot coincides with a rule violation, so no breach-related
owner escalation is triggered by these numbers. The standing preregistered
owner question (design §8: an owner decision on a passing ratio with a
breach belongs to the owner alone) remains open in the abstract, but no
data in this run activates it.

Observed mechanism, fields only: the counter oracle held on all 120×2
Sefer records (x2: 16 calls, 3 in-place, 13 moves, 2,359,232 B; x1.25:
32 calls, 0 in-place, 32 Small moves, 384,352 B); timed minor faults are
~1296 (sefer) vs ~182 (mi) on x2 and ~335 vs ~175 on x1p25; median peak
RSS is 5.3 / 7.3 / 20.9 MiB (sefer / rm1 / mi) on x2 and 3.5 / 3.5 / 8.9
MiB on x1p25. No causal time explanation is claimed from these fields.

## 6. Verification and reproduction

All checks below were run; exact commands and the concrete outputs/exit
codes observed are shown. Nothing is a placeholder: every command below is
the command that was executed, from the repository root.

Digest (regenerates the CSV and generated tables; exit 0):

```
python -B -I docs/perf/p405/p405_results_digest.py --results-dir docs/perf/p405/results
# output (excerpt):
# [identity] all three scenario machine.txt git HEADs equal 0377bfb91e4cb9b2dbbb7e6f6e766ca0d23fbcc8 (run 48442638932)
# [identity] realloc_x2_cold: host = AMD EPYC 9V74 80-Core Processor (4 logical cores); raw unpacked bytes = 307491, sha256 = a4d9ba3c033e6ddf22c93e040b0ae4e2205312633213692f48c643bdbf8c425e
# [identity] realloc_x2_warm: host = Intel(R) Xeon(R) 6975P-C (4 logical cores); raw unpacked bytes = 307364, sha256 = 2efdf18c7a3a56bb9847b494376b2bea05a031f097936478b5dd587708e72c6b
# [identity] realloc_x1p25: host = Intel(R) Xeon(R) 6975P-C (4 logical cores); raw unpacked bytes = 304615, sha256 = bd13ad0d0125d3039fd92cb2663eafb01fe7473738faabebfa5f71bb52e2a50d
# [write] .../docs/perf/P405_REALLOC_TIME_SLOT_RESULTS_summary.csv
# [write] .../docs/perf/p405/p405_tables.generated.md
# exit 0

python -B -I docs/perf/p405/p405_results_digest.py --self-test                                      # exit 0
python -B -I docs/perf/p405/p405_results_digest.py --results-dir docs/perf/p405/results --check-report docs/perf/P405_REALLOC_TIME_SLOT_RESULTS.md
# [check-report] OK: extracted generated block is byte-for-byte identical to the freshly generated tables ...   exit 0
```

Raw-evidence hash/size verification (exit 0; every number in §3 above was
recomputed from the committed bytes, compressed and unpacked):

```
sha256sum docs/perf/p405/results/*/raw.jsonl.gz docs/perf/p405/results/*/smoke.jsonl docs/perf/p405/results/*/machine.txt docs/perf/p405/results/*/bin.sha256
stat -c "%n %s" docs/perf/p405/results/*/raw.jsonl.gz docs/perf/p405/results/*/smoke.jsonl docs/perf/p405/results/*/machine.txt docs/perf/p405/results/*/bin.sha256
python -B -I docs/perf/p405/p405_results_digest.py --results-dir docs/perf/p405/results
# the digest itself decompresses each committed raw.jsonl.gz (gzip.decompress)
# and prints the unpacked byte length and SHA-256 per scenario, fail-closed;
# its [identity] lines above are that computation's actual output.
```

Original-source comparison (exit 0; the owner-supplied external read-only
source tree of this run's raw machine-inputs). The source root is passed
via the operator-supplied environment variable `$P405_SOURCE_ROOT` — an
assumed read-only directory holding this run's source folders
(`p405-slot-<scenario>-48442638932`); its actual machine-local path is
deliberately not reproduced in this report:

```
python -B -I docs/perf/p405/p405_embedded_validation.py --compare-source "$P405_SOURCE_ROOT"
```

Observed (all required source artifacts present and byte-identical to the
committed evidence; `status.txt` present and empty — 0 bytes — in every
source directory and deliberately not copied, as expected, not compared
to any committed file):

```
[source-compare] scenario realloc_x2_cold
  raw.jsonl.gz compressed 8699 vs 8699 equal=True; unpacked 307491 vs 307491 equal=True; match=True
  smoke.jsonl src=7656 committed=7656 equal=True; match=True
  machine.txt src=450 committed=450 equal=True; match=True
  bin.sha256 src=109 committed=109 equal=True; match=True
  status.txt src exists, size=0 bytes; expected-empty(0 bytes)=True; committed: deliberately not copied (expected, not a mismatch)
[source-compare] scenario realloc_x2_warm
  raw.jsonl.gz compressed 8546 vs 8546 equal=True; unpacked 307364 vs 307364 equal=True; match=True
  smoke.jsonl src=7652 committed=7652 equal=True; match=True
  machine.txt src=441 committed=441 equal=True; match=True
  bin.sha256 src=109 committed=109 equal=True; match=True
  status.txt src exists, size=0 bytes; expected-empty(0 bytes)=True; committed: deliberately not copied (expected, not a mismatch)
[source-compare] scenario realloc_x1p25
  raw.jsonl.gz compressed 8097 vs 8097 equal=True; unpacked 304615 vs 304615 equal=True; match=True
  smoke.jsonl src=7584 committed=7584 equal=True; match=True
  machine.txt src=439 committed=439 equal=True; match=True
  bin.sha256 src=107 committed=107 equal=True; match=True
  status.txt src exists, size=0 bytes; expected-empty(0 bytes)=True; committed: deliberately not copied (expected, not a mismatch)
p405_embedded_validation: OK
# exit 0
```

The comparison is fail-closed: a missing or unequal required artifact
(`raw.jsonl.gz` compressed and unpacked, `smoke.jsonl`, `machine.txt`,
`bin.sha256`) exits nonzero with an explicit mismatch list.

Embedded validator/reducer, exact extraction and run on the real raw
inputs (no placeholder commands). The reusable helper
`docs/perf/p405/p405_embedded_validation.py` extracts the PYVAL/PYRED
heredoc bodies byte-exactly from `docs/perf/p405/p405_slot.yml` (dedented
by the YAML block indentation), decompresses each scenario's committed
`raw.jsonl.gz` into a fresh OS-temporary directory (no repository writes)
and runs each extracted script UNCHANGED with `python -B -I` against the
real records, printing the exact command, exit code and full output:

```
python -B -I docs/perf/p405/p405_embedded_validation.py
```

Concrete results observed (exit 0 on all six runs; the printed commands run
with cwd = the temporary directory, so no machine-local paths appear; the
reducer's full markdown output per scenario is reproduced in condensed
form — every number below is the actual printed output):

```
PYVAL extracted bytes=7869 sha256=a38001ea2c028d9469d83b1ff2d0ac253bd8b0cf319856442739e6c1fcfc3ddb
PYRED extracted bytes=3550 sha256=235b6775f9abdccda10092df2f1e25f4c753d69200c80451ae9a7caa1980ed84
$ python -B -I p405_pyval.py raw.jsonl realloc_x2_cold    # cwd = temporary directory
   validation ok: 120 records, scenario=realloc_x2_cold, all arms/reps present, oracle passed
   exit=0
$ python -B -I p405_pyred.py raw.jsonl p405_summary.md realloc_x2_cold
   | sefer/mi | 1.5506 [1.4999; 1.6030] | informational only |
   | sefer_rm1/mi | 0.9246 [0.9002; 0.9496] | not an owner criterion |
   | sefer_rm1/sefer | 0.5963 [0.5838; 0.6090] | not an owner criterion |
   | sefer | 1616572 | 89809.6 | 5.3 | 1.0000 | 0.0 | no |
   | sefer_rm1 | 980693 | 54482.9 | 7.3 | 1.3737 | 2.0 | no |
   | mi | 1076452 | 59802.9 | 20.9 | 3.9283 | 15.6 | no |
   exit=0
$ python -B -I p405_pyval.py raw.jsonl realloc_x2_warm
   validation ok: 120 records, scenario=realloc_x2_warm, all arms/reps present, oracle passed
   exit=0
$ python -B -I p405_pyred.py raw.jsonl p405_summary.md realloc_x2_warm
   | sefer/mi | 1.1040 [1.0691; 1.1399] | no |
   | sefer_rm1/mi | 0.8318 [0.8008; 0.8639] | not an owner criterion |
   | sefer_rm1/sefer | 0.7534 [0.7256; 0.7823] | not an owner criterion |
   | sefer | 1099677 | 61093.2 | 5.3 | 1.0000 | 0.0 | no |
   | sefer_rm1 | 844016 | 46889.8 | 7.3 | 1.3765 | 2.0 | no |
   | mi | 1005668 | 55870.4 | 20.9 | 3.9301 | 15.6 | no |
   exit=0
$ python -B -I p405_pyval.py raw.jsonl realloc_x1p25
   validation ok: 120 records, scenario=realloc_x1p25, all arms/reps present, oracle passed
   exit=0
$ python -B -I p405_pyred.py raw.jsonl p405_summary.md realloc_x1p25
   | sefer/mi | 0.2848 [0.2750; 0.2949] | yes |
   | sefer_rm1/mi | 0.2835 [0.2742; 0.2930] | not an owner criterion |
   | sefer_rm1/sefer | 0.9954 [0.9569; 1.0355] | not an owner criterion |
   | sefer | 240597 | 7076.4 | 3.5 | 1.0000 | 0.0 | no |
   | sefer_rm1 | 239556 | 7045.8 | 3.5 | 0.9956 | -0.0 | no |
   | mi | 836892 | 24614.5 | 8.9 | 2.5273 | 5.4 | no |
   exit=0
p405_embedded_validation: OK
```

The PYRED outputs agree with the digest exactly (points, intervals, arm
medians, RSS figures in §4) — no discrepancy exists to fix.

Authorized node checks and the strict YAML parse (exit 0 on each):

```
node scripts/verify-gate-report.mjs docs/perf/P405_REALLOC_TIME_SLOT_RESULTS.md    # exit 0
node scripts/verify-structure-limits.mjs                                           # exit 0
node scripts/verify-doc-inventories.mjs                                            # exit 0
node scripts/ghost_inventory.mjs --check                                           # exit 0
python -B -I -c "import yaml; yaml.safe_load(open('docs/perf/p405/p405_slot.yml', encoding='utf-8')); print('yaml parse ok')"   # exit 0, "yaml parse ok"
```

Digest re-run commands (no machine-local paths; run from the repository
root):

```
python -B -I docs/perf/p405/p405_results_digest.py --results-dir docs/perf/p405/results
python -B -I docs/perf/p405/p405_results_digest.py --results-dir docs/perf/p405/results --check-report docs/perf/P405_REALLOC_TIME_SLOT_RESULTS.md
python -B -I docs/perf/p405/p405_results_digest.py --self-test
```

## 7. Questions for the owner (open; no decision is taken here)

These are the five straightforward decision questions this slot's numbers
put to the owner, stated plainly. This report takes no decision on any of
them; the GO/NO-GO and any default change belong to the owner alone.

1. **Warm x2 criterion missed — accept NO-GO or choose a follow-up
   measurement?** The decision-relevant warmed x2 chain does not meet the
   preregistered criterion: sefer/mi 1.1040 [1.0691; 1.1399]; the interval
   crosses 1.10 (lower bound 1.0691 below the threshold) and its upper bound
   1.1399 exceeds the criterion of 1.10
   (+10.40 %, numerator = point − 1, denominator = 1) on the
   instrumented build on this host. Does the owner accept this as NO-GO on
   the warm x2 chain, or select a follow-up measurement (e.g. another
   host, an uninstrumented confirmation, or an application-level mix —
   none of which this slot covers)?
2. **Is the x1p25 evidence sufficient?** x1p25 passes with a large margin
   (0.2848 [0.2750; 0.2949], sefer ≈ 3.5× faster), but only as a
   direct-call, instrumented measurement with no uninstrumented
   confirmation. Is that evidence sufficient for the owner's purpose, or
   is an uninstrumented confirmation wanted before any weight is placed
   on it?
3. **Investigate `sefer_rm1` as an opt-in?** rm1 is faster than default
   sefer on both x2 chains (cold 0.5963 [0.5838; 0.6090], warm 0.7534
   [0.7256; 0.7823]) and neutral on x1p25 (0.9954 [0.9569; 1.0355]), with
   the advice oracle held on every record and no memory breach. Does the
   owner want a follow-up investigation of `rm1` as an opt-in
   configuration (correctness tests, uninstrumented timing, broader
   scenario coverage), or not?
4. **Keep the memory rule as preregistered?** The owner memory rule
   (breach iff median peak-RSS ratio > 1.10 AND median delta > 64 MiB vs
   `sefer`, per scenario) was not breached anywhere in this slot (largest
   `mi` ratio 3.93 with delta +15.6 MiB fails the AND). Does the owner
   keep the rule as preregistered for future slots, or revise it?
5. **Authorize any rerun?** Run 2's validator defect was fixed in the slot
   YAML and the data were digested offline (defect log §2); the slot was
   not rerun. Does the owner authorize any rerun of the slot (e.g. on a
   fixed validator, another host, or for the warm x2 question), or is the
   run-2 evidence final for this campaign?

## 8. Limitations

- All times include bench-internals instrumentation overhead; this is NOT
  uninstrumented performance and cannot be compared with uninstrumented
  numbers.
- The recorded CPU/kernel identity of `realloc_x2_cold` differs from that of
  `realloc_x2_warm`/`realloc_x1p25` (no host IDs in the artifacts); other
  hosts, other allocation sizes,
  and application-level mixes are not covered by this slot; the broader G1
  guard was not exercised.
- Direct judge calls are decision-relevant for this explicit chain entry
  path but insufficient alone to change the default (design §4).
- `end_rss` and `faults` are reported for information; no causality is
  claimed from them.

No cargo/test/bench/prohibited command was run for this report; no git
writes; no `.github/` changes; no measurement was rerun.
