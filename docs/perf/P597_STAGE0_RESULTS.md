# P597 Stage 0 free-direct prototype: results (NO-GO)

## Scope and provenance

Measurement-only report for the P597 Stage 0 prototype of `free-direct` (design:
`docs/perf/P597_FREE_DIRECT_DESIGN.md`; card 160 of `docs/perf/OPEN_ITEMS.md`). Runtime code,
defaults, APIs and shipped behavior are unchanged: the prototype lives in
`docs/perf/p597/measurement.patch` under `--cfg p597_fd` (FD-B) / `--cfg p597_fd_mag` (FD-A), was
applied on a throwaway carrier branch for the two slot runs, and is archived here as evidence
only. It never merges. Every result here is a **RESULT UNDER CFG**, evaluated only against the
preregistered Stage 0 rule of the design (§6.1; §7 decision item), and no default change is authorized or
recommended. No allocator data was altered or executed locally; the archived judge binaries were
not run.

**Allocator layer under test:** observed — `g1_wild_judge` calls the arm's `SeferAlloc` methods
directly through the judge's dispatch path; it is **not** installed as a process
`#[global_allocator]`. Every P597 conclusion therefore applies to this judge's G1 whole-scenario
direct `SeferAlloc` call path (the layer `free-direct` changes: own-thread Small free and the
Small alloc it feeds), not to a universal global-allocator path.

Slot identities (full identity, per-file and per-member sha256, and first-attempt history in
`docs/perf/p597/results/manifest.sha256.json`):

- **Time/RSS slot** — GitHub Actions run `49925483675`. Measured source: prototype commit
  `e013290369d0eaf9cc4fe1a56c3d97fa0ac69d0d`, prototype tree `155817e11ee4074a9fdc7924017eadebc08e4e5c`.
  Carrier: slot commit `d143fc3f47a7965b128d236cf4a3a591e71249ef` (tree
  `087f2e4afa60360b367cbc4b7b337a614822f78e`, tag `archive/p627-p597-time-20261216`) — adds only
  the workflow carrier on top of the prototype. 784 paired ABBA samples
  (7 scenarios × 7 rounds × 4 comparators × 4 positions) + 14 activation-oracle records.
- **Callgrind slot** — run `49935137347`. Measured source: prototype commit
  `6c0bd8cff7cf9d1f3d824ec319982584aead3fdd`, prototype tree `5dc2022ccb341de633519adb2ec7fbb7d6dd825e`.
  Carrier: slot commit `3bd00639bc645909d8c0794a18dc12210f2b311b` (tree
  `d60fd1173c820a754af9d0314a9c332362d7e6c4`, tag `archive/p632-p597-cg-20261217`) — adds only
  the workflow carrier. 30 raw profiles (10 cells × 3 arms), valgrind 3.26.0.

Hosts: the time/RSS slot ran as one job on **one VM** (`runnervm5g69j`, kernel
`7.0.0-1020-azure`, `ubuntu-latest`); within-slot comparisons are single-host paired ABBA.
The Callgrind slot ran on a **different** single VM (`runnervmee2he`, kernel `7.0.0-1024-azure`);
Callgrind Ir totals are deterministic machine counters, but this is a **single run**, so no
inter-run variance exists for the Ir figures and Ir is not time (design §8 point 8).

Raw artifacts and reproduction: `docs/perf/p597/results/manifest.sha256.json` plus four archives,
`docs/perf/p597/results/p597-stage0-time-49925483675.tar.gz` (raw.jsonl, oracle.jsonl,
result.json, order/provenance/host/kernel/toolchain/binaries files) and
`docs/perf/p597/results/p597-stage0-callgrind-49935137347.tar.gz` (callgrind.jsonl, oracle.jsonl,
result.json, all 30 per-cell raw counter JSONs, all 30 valgrind stderr logs, metadata,
SHA256SUMS.txt). The 30 raw Callgrind `.out.gz` profiles (1,905,772 bytes total) are committed
VERBATIM as a single UNCOMPRESSED tar,
`docs/perf/p597/results/p597-stage0-callgrind-profiles-49935137347.tar` (1,935,360 bytes < the
2,097,152-byte ceiling; the members are already gzip-compressed, so the tar is not recompressed) —
CI artifacts are temporary, so the profiles live in-repo; the manifest lists the tar's sha256 plus
per-profile byte size, sha256 and `summary:` Ir, and the digest decompresses every profile and
cross-checks its `summary:` Ir against the `callgrind.jsonl` `total_ir` of the same
scenario/arm/scale cell (30/30 match). Digest:
`docs/perf/p597/p597_stage0_digest.py` (`python -B -I`, stdlib only) — it verifies the archives
against the manifest, REUSES the slot reducer `docs/perf/p597/p597_results_digest.py` for all
statistics and validation (no duplicated statistics), asserts its recomputed output equals the
archived slot `result.json` files, and writes
`docs/perf/P597_STAGE0_RESULTS_summary.csv` plus every table below between GENERATED markers
(18 markers = 9 sections); every results table is inside GENERATED markers. The only table outside them is the first-attempts HISTORY table above, transcribed from the manifest's `first_attempts` records (no measured values). The manifest itself is HAND-MAINTAINED — no code in this package writes it — and `--check` recomputes and verifies every sha256 OF A FILE IN THIS PACKAGE that it records (archives, archive members, the 30 profiles, prototype files, report, CSV, digest) against the committed bytes.

## What was measured

Stage 0 (design §6.1): a measurement-only prototype of the own-thread Small free without the
magazine, arms `b` (production), `x` (FD-B: free = pending swap + single-block link through the
existing `flush_class_at_root`; alloc = pending LIFO-1, then the existing scalar Small path), `xa`
(FD-A: direct free, magazine kept for alloc), `b2` (A/A control), `mi` (mimalloc reference). Time
slot: seven scenarios (`grow64`, `grow1k`, `growmix`, `regrow`, `large`, `wild`, `phase`), seven
ABBA rounds, corrected paired geometric mean with 95 % Student-t interval (df = 6), median peak
RSS. Callgrind slot: `Ir` per operation and per-call anchor inventories for arms `sefer`,
`sefer-fd` (FD-B), `mi`; scale 1 and 0.125 for `grow64`/`growmix`, 0.125 elsewhere, plus
`--cache-sim=yes` for `wild` and `phase` (Ir totals move only marginally with cache-sim
on/off: largest deviation is `wild` sefer, 35,160,352 − 35,158,676 = 1,676 Ir over
35,158,676 = 0.0048 %; `phase` sefer 1,801 over 868,997,077 = 0.00021 %; see the GENERATED
table).

## First attempts (history only; none of these runs contributes a number)

| Run | Slot | Slot commit | Carrier tag | Failure reason |
|---|---|---|---|---|
| 49821425769 | time/RSS | `9a8febaba210c8a2cbc975e7f58f6e3b5d1556ec` | `archive/p608-p597-time-20261216` | activation-oracle step rejected by the old P371 gate ("0 magazine cursor events"); FD-B bypasses the magazine by construction, so the gate was wrong for this arm. Its `raw.jsonl` is used ONLY as a "replicate without oracle" replica (reduced in the replica GENERATED table at the end of this section), never mixed with the main run |
| 49821497691 | Callgrind | `017b53937b22edacf6c4ab0c1e5dd0d05f1b592c` | `archive/p609-p597-cg-20261216` | `callgrind_annotate --threshold=0` prints no functions |
| 49912589550 | time/RSS | `9679088429e490b627468391132ec0b12d705461` | `archive/p624-p597-time-20261216` | helper expected exactly one JSON line; the diagnostic build prints 23 RESULT lines + the JSON |
| 49912684682 | Callgrind | `16bd74041bcdf7c4eee68d6c2d6a7632216c1f68` | `archive/p625-p597-cg-20261216` | magazine anchors required for the FD arm, which has no magazine |
| 49925549959 | Callgrind | `76ce10d6e8cf022dce8c1aac7cbea7be12876c42` | `archive/p628-p597-cg-20261216` | cache-sim profile with omitted trailing zeros (parser fix landed as `6c0bd8cff`) |

A sixth failure never reached a run: the first timed-arm build failed with **E0061** (arity of the
fallback append), found and fixed pre-run in prototype commit `460a994c2`.

**Replica (no oracle):** the first time-slot attempt (`49821425769`) produced 784 timed samples
but its oracle step failed, so it has no reducer result. Its `raw.jsonl` IS archived as
`docs/perf/p597/results/p597-stage0-replica-time-49821425769.tar.gz` and reduced into its own
GENERATED table below with the SAME paired statistics function as the main run, labeled
**replicate without activation oracle; same hostname as the main run's host record
(`runnervm5g69j`, read from the replica's archived host.txt); the identity of the physical VM is
NOT established — neither equality with nor difference from the main run's machine is proven
(identical hostname ≠ same machine, P590 precedent); earlier prototype revision; not combined
with the main run** — the table also gives, per scenario, the log difference
ln(replica x/b) − ln(main x/b) against the main run. The main run (`49925483675`) carries full
oracle validation and is the sole source of every decision number.

<!-- GENERATED:P597-STAGE0-DIGEST:replica BEGIN -->
Replicate WITHOUT activation oracle (run `49821425769`, slot commit `9a8febaba210c8a2cbc975e7f58f6e3b5d1556ec`, tag `archive/p608-p597-time-20261216`, oracle step failed on the old P371 gate): same ABBA statistics function as the main run, applied to the replica's 784 paired records. An earlier prototype revision on a VM whose archived host record is hostname `runnervm5g69j` (identical to the main run's hostname; an identical hostname does NOT establish that the physical VM was the same, and no difference is established either); NOT combined with the main run. The comparison column is the LOG DIFFERENCE of the paired geometric means, ln(replica x/b) - ln(main x/b) (i.e. the ratio of ratios, exp of it).

| Scenario | replica x/b | replica xa/b | replica b2/b | replica mi/b | ln(replica x/b) - ln(main x/b) |
|---|---|---|---|---|---|
| grow64 | 2.5501 [2.5139; 2.5869] | 1.0482 [1.0151; 1.0823] | 1.0035 [0.9923; 1.0147] | 0.9090 [0.8882; 0.9302] | -0.0348 (geomeans 2.5501/2.6404) |
| grow1k | 1.4145 [1.3956; 1.4336] | 1.0258 [0.9736; 1.0809] | 0.9979 [0.9921; 1.0037] | 1.0624 [1.0445; 1.0806] | +0.0010 (geomeans 1.4145/1.4131) |
| growmix | 1.3128 [1.2574; 1.3707] | 1.1328 [1.1255; 1.1401] | 1.0064 [0.9814; 1.0321] | 0.8960 [0.8924; 0.8997] | -0.0030 (geomeans 1.3128/1.3168) |
| regrow | 1.1597 [1.1428; 1.1769] | 1.0698 [1.0563; 1.0834] | 0.9965 [0.9835; 1.0096] | 0.8812 [0.8628; 0.8999] | -0.0035 (geomeans 1.1597/1.1638) |
| large | 1.0018 [0.9975; 1.0061] | 1.0024 [0.9979; 1.0070] | 1.0075 [0.9953; 1.0198] | 1.4041 [1.3843; 1.4241] | -0.0005 (geomeans 1.0018/1.0023) |
| wild | 1.6773 [1.6682; 1.6865] | 1.3038 [1.2947; 1.3130] | 0.9982 [0.9854; 1.0111] | 0.7596 [0.7390; 0.7808] | +0.0053 (geomeans 1.6773/1.6685) |
| phase | 1.7415 [1.7252; 1.7581] | 1.2446 [1.2293; 1.2602] | 1.0018 [0.9736; 1.0309] | 0.8658 [0.8558; 0.8758] | +0.0073 (geomeans 1.7415/1.7289) |
<!-- GENERATED:P597-STAGE0-DIGEST:replica END -->


## Results vs the preregistered rule (design §6.1; §7 decision item)

The preregistered Stage 0 go rule: go to Stage 1 only if some scenario has x/b upper bound < 1.00
**and** no scenario has x/b lower bound > 1.05 (production candidate additionally requires upper
≤ 1.01 everywhere, RSS ratio ≤ 1.02 and no dual RSS breach vs `mi`; an opt-in trade-off requires
one upper < 1.00 AND one lower > 1.00).

<!-- GENERATED:P597-STAGE0-DIGEST:time-ratios BEGIN -->
| Scenario | x (FD-B) / b geomean [95% CI] | xa (FD-A) / b | b2 (A/A) / b | x / mi | x RSS / b ratio | x RSS - b (MiB) |
|---|---|---|---|---|---|---|
| grow64 | 2.6404 [2.5921; 2.6895] (7/7 paired rounds) | 1.0638 [1.0394; 1.0888] | 1.0094 [0.9961; 1.0229] | 2.8253 [2.7498; 2.9027] | 0.9999 (1297876992/1297942528 B) | -0.06 |
| grow1k | 1.4131 [1.3999; 1.4265] (7/7 paired rounds) | 1.0136 [0.9975; 1.0300] | 0.9932 [0.9794; 1.0072] | 1.3043 [1.2753; 1.3340] | 1.0001 (1102653440/1102573568 B) | +0.08 |
| growmix | 1.3168 [1.3011; 1.3327] (7/7 paired rounds) | 1.1231 [1.1110; 1.1354] | 0.9971 [0.9809; 1.0136] | 1.4935 [1.4633; 1.5244] | 0.9853 (1267523584/1286481920 B) | -18.08 |
| regrow | 1.1638 [1.1394; 1.1887] (7/7 paired rounds) | 1.0473 [1.0288; 1.0662] | 0.9967 [0.9806; 1.0131] | 1.3405 [1.2929; 1.3899] | 0.9807 (640665600/653258752 B) | -12.01 |
| large | 1.0023 [0.9910; 1.0137] (7/7 paired rounds) | 1.0065 [0.9964; 1.0166] | 1.0041 [0.9936; 1.0147] | 0.7145 [0.6978; 0.7316] | 1.0072 (555339776/551364608 B) | +3.79 |
| wild | 1.6685 [1.6381; 1.6995] (7/7 paired rounds) | 1.2878 [1.2728; 1.3029] | 1.0010 [0.9884; 1.0137] | 2.2061 [2.1601; 2.2532] | 0.9259 (111894528/120852480 B) | -8.54 |
| phase | 1.7289 [1.6180; 1.8474] (7/7 paired rounds) | 1.2545 [1.2391; 1.2700] | 0.9841 [0.9456; 1.0241] | 1.9845 [1.9037; 2.0687] | 0.9316 (289273856/310501376 B) | -20.24 |
<!-- GENERATED:P597-STAGE0-DIGEST:time-ratios END -->

<!-- GENERATED:P597-STAGE0-DIGEST:go-no-go BEGIN -->
- Scenario cells with x/b upper bound < 1.00: 0 of 7 (none).
- Scenario cells with x/b lower bound > 1.05: 6 of 7 (grow64, grow1k, growmix, regrow, wild, phase).
- Reducer verdict: no_go = True; candidate_for_production = False; opt_in_tradeoff = False.
- b2/b A/A control: interval contains 1 in 7 of 7 scenarios (rule: at least 6).
<!-- GENERATED:P597-STAGE0-DIGEST:go-no-go END -->

**Decision: Stage 0 = NO-GO.** Zero of seven scenarios has x/b upper bound < 1.00 and six of seven
have lower bound > 1.05; the reducer's own preregistered classes return
`no_go = True`, `candidate_for_production = False`, `opt_in_tradeoff = False`. **Stage 1 (task
#479) is not built.** `opt_in_tradeoff = false`: there is no winning parameter worth a flag — the
only favorable cells are RSS (`wild` median 111,894,528 / 120,852,480 B = 0.9259, −8,957,952 B,
i.e. −7.41 % of b; `phase` 289,273,856 / 310,501,376 B = 0.9316, −21,227,520 B, −6.84 %; among
growth scenarios only `growmix` −1.47 % (1,267,523,584/1,286,481,920) and `regrow` −1.93 %
(640,665,600/653,258,752) move at all, while `grow64` 0.9999 and `grow1k` 1.0001 are unchanged), and they come with paired time geomeans of 1.6685 (`wild`) and 1.7289
(`phase`) over b — that is (1.6685 − 1) = +0.6685 and (1.7289 − 1) = +0.7289, i.e. +66.85 % and
+72.89 % MORE time per operation than b. A trade-off that loses +66.85 % / +72.89 % time to save
−7.41 % / −6.84 % RSS in scenarios where FD-B's heap already sits far below `mi` (x/mi RSS
`wild` 0.2536 = 111,894,528 / 441,165,824, `phase` 0.5045 = 289,273,856 / 573,431,808) is not
flag-worthy under the owner rule of 2026-12-16 (a trade-off ships as a user flag; OPEN_ITEMS item
160, update of task #477).

**Against the G1 goal (reported separately per the design §7 decision item 5.4, not part of the decision):**
x/mi upper bound ≤ 1.10 holds in exactly one of seven scenarios (`large`, upper 0.7316); in the
other six the x/mi upper bounds are 1.33–2.90 (GENERATED table). FD-B moves the allocator
further from the ≤ 1.10 G1 parity goal, not closer.

The A/A control passed everywhere: b2/b interval contains 1 in 7 of 7 scenarios (rule: ≥ 6).
Every arm checksum was equal within each scenario across all repetitions (reducer-asserted).

## Activation oracles

Separate untimed diagnostic builds; counters are never taken from timed runs.

**FD-B (`x`):** direct-free share is 100 % in every scenario (fd_frees = own_small_frees in all
seven cells), registry magazine pushes are 0 everywhere.

<!-- GENERATED:P597-STAGE0-DIGEST:oracle-fd-b BEGIN -->
| Scenario | fd_frees/own_small_frees | registry_magazine_pushes | fd_pending_hits | fd_scalar_allocs | slow_find_segment_calls | magazine_cursor_events | oracle_pass |
|---|---|---|---|---|---|---|---|
| grow64 | 16777216/16777216 = 1.000000 | 0 | 0 | 16777216 | 524288 | 0 | True |
| grow1k | 1048576/1048576 = 1.000000 | 0 | 0 | 1048576 | 32832 | 0 | True |
| growmix | 1460193/1460193 = 1.000000 | 0 | 0 | 1460193 | 52776 | 0 | True |
| regrow | 1095765/1095765 = 1.000000 | 0 | 26 | 1095739 | 30148 | 0 | True |
| large | 1147/1147 = 1.000000 | 0 | 583 | 564 | 15 | 0 | True |
| wild | 4282551/4282551 = 1.000000 | 0 | 83613 | 4198938 | 175022 | 0 | True |
| phase | 18324887/18324887 = 1.000000 | 0 | 367815 | 17957072 | 25679 | 0 | True |
<!-- GENERATED:P597-STAGE0-DIGEST:oracle-fd-b END -->

Prototype limitation, stated explicitly: in `grow64` the FD-B oracle shows `fd_pending_hits = 0`
and `fd_scalar_allocs = 16777216` — **the FD-B alloc side always took the scalar path in that
scenario**. Pending-hit shares per scenario (pending hits / own_small_frees): `grow64`
0/16,777,216 (0 %); `grow1k` 0/1,048,576 (0 %); `growmix` 0/1,460,193 (0 %); `regrow`
26/1,095,765 (0.002 %); `wild` 83,613/4,282,551 (1.95 %); `phase` 367,815/18,324,887 (2.0 %);
`large` 583/1,147 (**50.8 %** — 583 pending hits + 564 scalar allocs = own_small_frees). The
"always-scalar" characterization therefore holds exactly for the growth scenarios (`grow64`,
`grow1k`, `growmix`, `regrow`), where the workload drains the single pending entry every round,
and must not be generalized to `large` (50.8 %) or stretched to `wild`/`phase` (1.95 %/2.0 %). The verdict therefore applies to the measured configuration. Stage 1's `alloc_direct` (design
§3.5 steps 4–5) is the SAME scalar `alloc_small` with carve-with-refill; it differs from the
measured prototype only by (a) the byte-budgeted carve batch (`refill_n_for_class(block_size) −
1`, 64 KiB, instead of the fixed 31) and (b) the bounded Large-probe — so the measured alloc-side
loss (`a_alloc` ~511 Ir/call through `carve_block_with_refill`) would REMAIN in Stage 1 unless
those two differences change it; the prototype does NOT cover them, nor any other free-path
implementation; see §What is not proven.

**FD-A (`xa`):** direct free 100 % everywhere, zero magazine pushes, and magazine events present
in every scenario (`magazine_cursor_events` > 0 is oracle-mandatory for FD-A), i.e. the FD-A
alloc side really did run through the magazine.

<!-- GENERATED:P597-STAGE0-DIGEST:oracle-fd-a BEGIN -->
| Scenario | fd_frees/own_small_frees | registry_magazine_pushes | fd_links | fd_pending_hits | fd_scalar_allocs | slow_find_segment_calls | magazine_cursor_events | oracle_pass |
|---|---|---|---|---|---|---|---|---|
| grow64 | 16777216/16777216 = 1.000000 | 0 | 16777215 | 0 | 0 | 1048576 | 1048576 | True |
| grow1k | 1048576/1048576 = 1.000000 | 0 | 1048575 | 0 | 0 | 65536 | 65536 | True |
| growmix | 1460193/1460193 = 1.000000 | 0 | 1460167 | 0 | 0 | 91272 | 91272 | True |
| regrow | 1095765/1095765 = 1.000000 | 0 | 1095739 | 0 | 0 | 49512 | 71956 | True |
| large | 1147/1147 = 1.000000 | 0 | 1140 | 0 | 0 | 390 | 951 | True |
| wild | 4282551/4282551 = 1.000000 | 0 | 4282502 | 0 | 0 | 350642 | 600341 | True |
| phase | 18324887/18324887 = 1.000000 | 0 | 18324854 | 0 | 0 | 74787 | 1030439 | True |
<!-- GENERATED:P597-STAGE0-DIGEST:oracle-fd-a END -->

## Callgrind (Ir per operation; Ir is NOT time)

Whole-run Ir totals from the raw Callgrind profiles; deterministic counters, one run, different
(single) VM from the time slot — the Ir figure corroborates *where instructions went*, not how
much wall time moved.

<!-- GENERATED:P597-STAGE0-DIGEST:callgrind-ir-per-op BEGIN -->
| Scenario | scale | cache-sim | sefer Ir/op | sefer-fd (FD-B) Ir/op | mi Ir/op | FD/sefer | FD/mi |
|---|---|---|---:|---:|---:|---:|---:|
| grow64 | 0.125 | no | 123.572 (518299564/4194304) | 360.075 (1510265958/4194304) | 110.006 (461397544/4194304) | 2.914 | 3.273 |
| grow64 | 1.0 | no | 123.311 (4137630880/33554432) | 359.865 (12075075228/33554432) | 109.932 (3688710725/33554432) | 2.918 | 3.274 |
| growmix | 0.125 | no | 239.620 (87465983/365020) | 443.607 (161925431/365020) | 242.781 (88620084/365020) | 1.851 | 1.827 |
| growmix | 1.0 | no | 247.495 (722782047/2920386) | 452.978 (1322869556/2920386) | 241.462 (705163186/2920386) | 1.830 | 1.876 |
| large | 0.125 | no | 1434.743 (1888122/1316) | 1718.450 (2261480/1316) | 2029.937 (2671397/1316) | 1.198 | 0.847 |
| phase | 0.125 | no | 151.427 (868997077/5738717) | 286.734 (1645483046/5738717) | 151.689 (870500904/5738717) | 1.894 | 1.890 |
| phase | 0.125 | yes | 151.427 (868998878/5738717) | 286.733 (1645481491/5738717) | 151.691 (870510322/5738717) | 1.894 | 1.890 |
| regrow | 0.125 | no | 183.340 (50275168/274218) | 382.518 (104893398/274218) | 217.259 (59576198/274218) | 2.086 | 1.761 |
| wild | 0.125 | no | 187.552 (35158676/187461) | 342.465 (64198776/187461) | 181.900 (34099214/187461) | 1.826 | 1.883 |
| wild | 0.125 | yes | 187.561 (35160352/187461) | 342.465 (64198850/187461) | 181.901 (34099330/187461) | 1.826 | 1.883 |
<!-- GENERATED:P597-STAGE0-DIGEST:callgrind-ir-per-op END -->

**Key finding (agrees with the per-call table):** the FD-B free side does NOT deliver the
expected saving (design §0.5 expected −45 to −70 Ir per free in `growmix`): `a_dealloc` inclusive
Ir per call drops ONLY in `growmix` — scale 1: 152.2 vs 169.8 = (152.2 − 169.8)/169.8 = −10.4 %;
scale 0.125: 121.8 vs 149.6 = −27.8/149.6 = −18.6 % — and RISES in every other scenario: `grow64`
84.1 vs 58.9 (+25.2/58.9 = +42.8 %) and 84.0 vs 58.7 (+43.1 %); `regrow` 89.6 vs 65.9
(+23.7/65.9 = +36.0 %); `wild` 93.3 vs 56.0 (+37.3/56.0 = +66.6 %); `phase` 83.8 vs 48.6
(+35.2/48.6 = +72.4 %); `large` 746.5 vs 662.6 (+83.9/662.6 = +12.7 %). Even in `growmix` the
absolute drop (−17.6 and −27.8 Ir/call) is far short of the −45…−70 Ir the design estimated.
Meanwhile the alloc side explodes: `a_alloc` inclusive Ir per call rises from 63.6–72.9 to
511.0–511.4 Ir/call at scale 1 (`grow64` 511.4 vs 63.6 = +447.8/63.6 = +704 %), driven by the
scalar path's `carve_block_with_refill` (7,754.1 Ir/call over 524,544 calls in `grow64` s1;
7,624.1 over 46,195 in `growmix` s1). The scalar Small alloc path re-carves and re-links a refill
batch that the magazine refill used to amortize; the measured numbers match the design's stated
risk §8 point 2 — and they are also visible in the whole-`a_dealloc` rise, because FD-B's own
free path pays a per-block link where the magazine batched it. Whole-program Ir/op:
FD/sefer 1.83–2.92 (scenario-dependent), FD/mi 0.85 (`large`) to 3.27 (`grow64`). The cacheyes
cells move at most 1,676/35,158,676 = 0.0048 % of totals (`wild` sefer), consistent with P592's
finding that whole-run Ir is insensitive to cache-sim mode.

Limits: (1) Ir is not time — the paired slot above is the decision input, and it fails the rule
on its own. (2) FD-B has **absent symbols** in the profiles: no `flush_class_internal`,
`try_carve_batch`, `refill_magazine_miss` (no magazine exists in FD-B), and `flush_run`/`pop_free`
are inlined/not emitted — the per-call table prints them as absent, never as zero. The same
profiles show no `find_segment*` fn=/cfn= symbol in any FD-B cell even though the activation
oracle counts `slow_find_segment_calls` > 0 (524,288 in `grow64` s1); the FD-B profiles DO carry
`alloc_small_via_discovery` as an fn= block, i.e. the discovery scan left no separate symbol —
observed from the profiles; no finer inlining attribution is claimed.

<!-- GENERATED:P597-STAGE0-DIGEST:callgrind-per-call BEGIN -->
Ir per call (inclusive Ir / calls). FD-B arm is `sefer-fd`; production `sefer`; the `mi` column gives the same cell's mi arm. Scale 1 (`grow64`, `growmix`) and scale 0.125 (other scenarios), cache-sim off. A label prints `absent` (never zero) when no fn=/cfn= name variant containing it exists in that profile's parsed self/call/calls records, or it has no incoming calls (calls_in = 0: no per-call value is defined); non-inventoried labels are parsed from the raw profile cost lines.

| Scenario | Function | sefer Ir/call (incl/calls) | sefer-fd Ir/call (incl/calls) | mi Ir/call (incl/calls) |
|---|---|---|---|---|
| grow64 s1 | a_dealloc | 58.9 (987891265/16777216) | 84.1 (1411616584/16777216) | 31.2 (524050127/16777216) |
| grow64 s1 | a_alloc | 63.6 (1066322506/16777216) | 511.4 (8580590426/16777216) | 64.6 (1083771193/16777216) |
| grow64 s1 | alloc_small | absent | 94.2 (49363161/524288) | absent |
| grow64 s1 | carve_block_with_refill | absent | 7754.1 (4067390779/524544) | absent |
| grow64 s1 | flush_run | absent | absent | absent |
| grow64 s1 | pop_free | absent | absent | absent |
| grow64 s1 | flush_class_internal | 1771.9 (2737611/1545) | absent | absent |
| grow64 s1 | refill_magazine_miss | 477.9 (501134882/1048576) | absent | absent |
| grow64 s1 | try_carve_batch | 301.9 (316656965/1048832) | absent | absent |
| grow64 s1 | find_segment_with_free_impl | 1687.5 (36598848/21688 from profile cost lines) | absent | absent |
| grow64 s1 | mi_free | mi arm only | mi arm only | 22.2 (373055196/16777217) |
| grow64 s1 | mi_malloc_aligned | mi arm only | mi arm only | 53.6 (899221817/16777216) |
| growmix s1 | a_dealloc | 169.8 (247915792/1460193) | 152.2 (222242124/1460193) | 44.7 (65269413/1460193) |
| growmix s1 | a_alloc | 72.9 (106496663/1460193) | 511.0 (746108138/1460193) | 197.6 (288547912/1460193) |
| growmix s1 | alloc_small | absent | 216.2 (32266182/149221) | absent |
| growmix s1 | carve_block_with_refill | absent | 7624.1 (352195558/46195) | absent |
| growmix s1 | flush_run | absent | absent | absent |
| growmix s1 | pop_free | absent | absent | absent |
| growmix s1 | flush_class_internal | 637.0 (116074945/182208) | absent | absent |
| growmix s1 | refill_magazine_miss | 627.8 (57301301/91272) | absent | absent |
| growmix s1 | try_carve_batch | 449.4 (41266757/91825) | absent | absent |
| growmix s1 | find_segment_with_free_impl | 1873.3 (3132076/1672 from profile cost lines) | absent | absent |
| growmix s1 | mi_free | mi arm only | mi arm only | 35.7 (52127689/1460194) |
| growmix s1 | mi_malloc_aligned | mi arm only | mi arm only | 186.6 (272485789/1460193) |
| grow64 s0.125 | a_dealloc | 58.7 (123114051/2097152) | 84.0 (176214772/2097152) | 31.2 (65348851/2097152) |
| grow64 s0.125 | a_alloc | 63.0 (132193420/2097152) | 511.0 (1071676180/2097152) | 64.6 (135476467/2097152) |
| grow64 s0.125 | alloc_small | absent | 83.3 (5462033/65536) | absent |
| grow64 s0.125 | carve_block_with_refill | absent | 7752.7 (508328052/65568) | absent |
| grow64 s0.125 | flush_run | absent | absent | absent |
| grow64 s0.125 | pop_free | absent | absent | absent |
| grow64 s0.125 | flush_class_internal | 321.9 (353176/1097) | absent | absent |
| grow64 s0.125 | refill_magazine_miss | 469.5 (61540452/131072) | absent | absent |
| grow64 s0.125 | try_carve_batch | 301.9 (39582432/131104) | absent | absent |
| grow64 s0.125 | find_segment_with_free_impl | 263.7 (3691140/13999 from profile cost lines) | absent | absent |
| grow64 s0.125 | mi_free | mi arm only | mi arm only | 22.2 (46474496/2097153) |
| grow64 s0.125 | mi_malloc_aligned | mi arm only | mi arm only | 53.6 (112407795/2097152) |
| growmix s0.125 | a_dealloc | 149.6 (27309478/182510) | 121.8 (22234856/182510) | 44.6 (8130841/182510) |
| growmix s0.125 | a_alloc | 72.5 (13240803/182510) | 510.9 (93246755/182510) | 197.2 (35995733/182510) |
| growmix s0.125 | alloc_small | absent | 211.3 (3929140/18597) | absent |
| growmix s0.125 | carve_block_with_refill | absent | 7626.0 (44093405/5782) | absent |
| growmix s0.125 | flush_run | absent | absent | absent |
| growmix s0.125 | pop_free | absent | absent | absent |
| growmix s0.125 | flush_class_internal | 611.5 (13760600/22504) | absent | absent |
| growmix s0.125 | refill_magazine_miss | 620.6 (7087403/11420) | absent | absent |
| growmix s0.125 | try_carve_batch | 450.1 (5170748/11489) | absent | absent |
| growmix s0.125 | find_segment_with_free_impl | 281.9 (303328/1076 from profile cost lines) | absent | absent |
| growmix s0.125 | mi_free | mi arm only | mi arm only | 35.5 (6488264/182511) |
| growmix s0.125 | mi_malloc_aligned | mi arm only | mi arm only | 186.2 (33988123/182510) |
| regrow s0.125 | a_dealloc | 65.9 (9034505/137109) | 89.6 (12283501/137109) | 42.0 (5761493/137109) |
| regrow s0.125 | a_alloc | 71.1 (9750518/137109) | 447.0 (61287349/137109) | 170.9 (23432135/137109) |
| regrow s0.125 | alloc_small | absent | 243.6 (13297176/54578) | absent |
| regrow s0.125 | carve_block_with_refill | absent | 7628.4 (22236870/2915) | absent |
| regrow s0.125 | flush_run | absent | absent | absent |
| regrow s0.125 | pop_free | absent | absent | absent |
| regrow s0.125 | flush_class_internal | 241.1 (906086/3758) | absent | absent |
| regrow s0.125 | refill_magazine_miss | 597.8 (5126527/8575) | absent | absent |
| regrow s0.125 | try_carve_batch | 450.3 (2607568/5791) | absent | absent |
| regrow s0.125 | find_segment_with_free_impl | 200.7 (285190/1421 from profile cost lines) | absent | absent |
| regrow s0.125 | mi_free | mi arm only | mi arm only | 33.0 (4527525/137110) |
| regrow s0.125 | mi_malloc_aligned | mi arm only | mi arm only | 159.9 (21923936/137109) |
| wild s0.125 | a_dealloc | 56.0 (5249295/93728) | 93.3 (8745959/93728) | 30.8 (2884665/93728) |
| wild s0.125 | a_alloc | 41.2 (3864750/93728) | 312.3 (29272515/93728) | 57.3 (5369088/93728) |
| wild s0.125 | alloc_small | absent | 253.5 (17987883/70945) | absent |
| wild s0.125 | carve_block_with_refill | absent | 6676.5 (667652/100) | absent |
| wild s0.125 | flush_run | absent | absent | absent |
| wild s0.125 | pop_free | absent | absent | absent |
| wild s0.125 | flush_class_internal | 265.9 (69399/261) | absent | absent |
| wild s0.125 | refill_magazine_miss | 92.9 (546947/5888) | absent | absent |
| wild s0.125 | try_carve_batch | 280.4 (58332/208) | absent | absent |
| wild s0.125 | find_segment_with_free_impl | 160.8 (15915/99 from profile cost lines) | absent | absent |
| wild s0.125 | mi_free | mi arm only | mi arm only | 21.8 (2041210/93733) |
| wild s0.125 | mi_malloc_aligned | mi arm only | mi arm only | 46.3 (4338080/93728) |
| phase s0.125 | a_dealloc | 48.6 (139472561/2866911) | 83.8 (240310960/2866911) | 31.0 (88914829/2866911) |
| phase s0.125 | a_alloc | 38.0 (108920524/2866911) | 273.7 (784719381/2866911) | 56.6 (162258357/2866911) |
| phase s0.125 | alloc_small | absent | 252.7 (83397038/330081) | absent |
| phase s0.125 | carve_block_with_refill | absent | 7582.1 (9303283/1227) | absent |
| phase s0.125 | flush_run | absent | absent | absent |
| phase s0.125 | pop_free | absent | absent | absent |
| phase s0.125 | flush_class_internal | 204.3 (1134215/5553) | absent | absent |
| phase s0.125 | refill_magazine_miss | 73.1 (12337666/168783) | absent | absent |
| phase s0.125 | try_carve_batch | 300.5 (817067/2719) | absent | absent |
| phase s0.125 | find_segment_with_free_impl | 152.1 (344238/2263 from profile cost lines) | absent | absent |
| phase s0.125 | mi_free | mi arm only | mi arm only | 22.0 (63208382/2870475) |
| phase s0.125 | mi_malloc_aligned | mi arm only | mi arm only | 45.6 (130722336/2866911) |
| large s0.125 | a_dealloc | 662.6 (435998/658) | 746.5 (491198/658) | 885.3 (582495/658) |
| large s0.125 | a_alloc | 1061.9 (698740/658) | 1182.7 (778220/658) | 2014.0 (1325210/658) |
| large s0.125 | alloc_small | absent | 237.5 (14961/63) | absent |
| large s0.125 | carve_block_with_refill | absent | 2975.5 (38682/13) | absent |
| large s0.125 | flush_run | absent | absent | absent |
| large s0.125 | pop_free | absent | absent | absent |
| large s0.125 | flush_class_internal | 96.6 (6376/66) | absent | absent |
| large s0.125 | refill_magazine_miss | 523.1 (34527/66) | absent | absent |
| large s0.125 | try_carve_batch | 136.0 (3399/25) | absent | absent |
| large s0.125 | find_segment_with_free_impl | 234.7 (1643/7 from profile cost lines) | absent | absent |
| large s0.125 | mi_free | mi arm only | mi arm only | 874.9 (576586/659) |
| large s0.125 | mi_malloc_aligned | mi arm only | mi arm only | 2003.0 (1317972/658) |
<!-- GENERATED:P597-STAGE0-DIGEST:callgrind-per-call END -->

<!-- GENERATED:P597-STAGE0-DIGEST:callgrind-absent BEGIN -->
Absent-from-profile anchors in the `sefer-fd` (FD-B) records (nulls, never zero). Reasons are rendered by this digest from the record identity; they name the real archived profile for each group.

| Scenario | scale | cache-sim | Label | Reason |
|---|---|---|---|---|
| grow64 | 0.125 | no | flush_class_internal | FD-B has no magazine: the free-direct own-free path removes the magazine store; no fn=/cfn= for this magazine symbol exists in the archived raw profile cg-grow64-sefer-fd-s0.125-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar) |
| grow64 | 0.125 | no | flush_run | the flush_run symbol is ABSENT from the archived raw profile cg-grow64-sefer-fd-s0.125-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar): no fn=/cfn= named flush_run exists there, i.e. the compiler inlined it and no symbol survived (no specific inline attribute is asserted as fact); it is not counted anywhere, never proxied or zeroed |
| grow64 | 0.125 | no | pop_free | no fn=/cfn= containing pop_free exists in the archived raw profile cg-grow64-sefer-fd-s0.125-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar); inlined / not emitted; never mapped to enclosing totals, proxies, or zero |
| grow64 | 0.125 | no | refill_magazine_miss | FD-B has no magazine: the free-direct own-free path removes the magazine store; no fn=/cfn= for this magazine symbol exists in the archived raw profile cg-grow64-sefer-fd-s0.125-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar) |
| grow64 | 0.125 | no | try_carve_batch | FD-B has no magazine: the free-direct own-free path removes the magazine store; no fn=/cfn= for this magazine symbol exists in the archived raw profile cg-grow64-sefer-fd-s0.125-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar) |
| grow64 | 1.0 | no | flush_class_internal | FD-B has no magazine: the free-direct own-free path removes the magazine store; no fn=/cfn= for this magazine symbol exists in the archived raw profile cg-grow64-sefer-fd-s1.0-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar) |
| grow64 | 1.0 | no | flush_run | the flush_run symbol is ABSENT from the archived raw profile cg-grow64-sefer-fd-s1.0-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar): no fn=/cfn= named flush_run exists there, i.e. the compiler inlined it and no symbol survived (no specific inline attribute is asserted as fact); it is not counted anywhere, never proxied or zeroed |
| grow64 | 1.0 | no | pop_free | no fn=/cfn= containing pop_free exists in the archived raw profile cg-grow64-sefer-fd-s1.0-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar); inlined / not emitted; never mapped to enclosing totals, proxies, or zero |
| grow64 | 1.0 | no | refill_magazine_miss | FD-B has no magazine: the free-direct own-free path removes the magazine store; no fn=/cfn= for this magazine symbol exists in the archived raw profile cg-grow64-sefer-fd-s1.0-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar) |
| grow64 | 1.0 | no | try_carve_batch | FD-B has no magazine: the free-direct own-free path removes the magazine store; no fn=/cfn= for this magazine symbol exists in the archived raw profile cg-grow64-sefer-fd-s1.0-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar) |
| growmix | 0.125 | no | flush_class_internal | FD-B has no magazine: the free-direct own-free path removes the magazine store; no fn=/cfn= for this magazine symbol exists in the archived raw profile cg-growmix-sefer-fd-s0.125-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar) |
| growmix | 0.125 | no | flush_run | the flush_run symbol is ABSENT from the archived raw profile cg-growmix-sefer-fd-s0.125-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar): no fn=/cfn= named flush_run exists there, i.e. the compiler inlined it and no symbol survived (no specific inline attribute is asserted as fact); it is not counted anywhere, never proxied or zeroed |
| growmix | 0.125 | no | pop_free | no fn=/cfn= containing pop_free exists in the archived raw profile cg-growmix-sefer-fd-s0.125-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar); inlined / not emitted; never mapped to enclosing totals, proxies, or zero |
| growmix | 0.125 | no | refill_magazine_miss | FD-B has no magazine: the free-direct own-free path removes the magazine store; no fn=/cfn= for this magazine symbol exists in the archived raw profile cg-growmix-sefer-fd-s0.125-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar) |
| growmix | 0.125 | no | try_carve_batch | FD-B has no magazine: the free-direct own-free path removes the magazine store; no fn=/cfn= for this magazine symbol exists in the archived raw profile cg-growmix-sefer-fd-s0.125-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar) |
| growmix | 1.0 | no | flush_class_internal | FD-B has no magazine: the free-direct own-free path removes the magazine store; no fn=/cfn= for this magazine symbol exists in the archived raw profile cg-growmix-sefer-fd-s1.0-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar) |
| growmix | 1.0 | no | flush_run | the flush_run symbol is ABSENT from the archived raw profile cg-growmix-sefer-fd-s1.0-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar): no fn=/cfn= named flush_run exists there, i.e. the compiler inlined it and no symbol survived (no specific inline attribute is asserted as fact); it is not counted anywhere, never proxied or zeroed |
| growmix | 1.0 | no | pop_free | no fn=/cfn= containing pop_free exists in the archived raw profile cg-growmix-sefer-fd-s1.0-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar); inlined / not emitted; never mapped to enclosing totals, proxies, or zero |
| growmix | 1.0 | no | refill_magazine_miss | FD-B has no magazine: the free-direct own-free path removes the magazine store; no fn=/cfn= for this magazine symbol exists in the archived raw profile cg-growmix-sefer-fd-s1.0-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar) |
| growmix | 1.0 | no | try_carve_batch | FD-B has no magazine: the free-direct own-free path removes the magazine store; no fn=/cfn= for this magazine symbol exists in the archived raw profile cg-growmix-sefer-fd-s1.0-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar) |
| large | 0.125 | no | flush_class_internal | FD-B has no magazine: the free-direct own-free path removes the magazine store; no fn=/cfn= for this magazine symbol exists in the archived raw profile cg-large-sefer-fd-s0.125-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar) |
| large | 0.125 | no | flush_run | the flush_run symbol is ABSENT from the archived raw profile cg-large-sefer-fd-s0.125-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar): no fn=/cfn= named flush_run exists there, i.e. the compiler inlined it and no symbol survived (no specific inline attribute is asserted as fact); it is not counted anywhere, never proxied or zeroed |
| large | 0.125 | no | pop_free | no fn=/cfn= containing pop_free exists in the archived raw profile cg-large-sefer-fd-s0.125-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar); inlined / not emitted; never mapped to enclosing totals, proxies, or zero |
| large | 0.125 | no | refill_magazine_miss | FD-B has no magazine: the free-direct own-free path removes the magazine store; no fn=/cfn= for this magazine symbol exists in the archived raw profile cg-large-sefer-fd-s0.125-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar) |
| large | 0.125 | no | try_carve_batch | FD-B has no magazine: the free-direct own-free path removes the magazine store; no fn=/cfn= for this magazine symbol exists in the archived raw profile cg-large-sefer-fd-s0.125-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar) |
| phase | 0.125 | no | flush_class_internal | FD-B has no magazine: the free-direct own-free path removes the magazine store; no fn=/cfn= for this magazine symbol exists in the archived raw profile cg-phase-sefer-fd-s0.125-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar) |
| phase | 0.125 | no | flush_run | the flush_run symbol is ABSENT from the archived raw profile cg-phase-sefer-fd-s0.125-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar): no fn=/cfn= named flush_run exists there, i.e. the compiler inlined it and no symbol survived (no specific inline attribute is asserted as fact); it is not counted anywhere, never proxied or zeroed |
| phase | 0.125 | no | pop_free | no fn=/cfn= containing pop_free exists in the archived raw profile cg-phase-sefer-fd-s0.125-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar); inlined / not emitted; never mapped to enclosing totals, proxies, or zero |
| phase | 0.125 | no | refill_magazine_miss | FD-B has no magazine: the free-direct own-free path removes the magazine store; no fn=/cfn= for this magazine symbol exists in the archived raw profile cg-phase-sefer-fd-s0.125-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar) |
| phase | 0.125 | no | try_carve_batch | FD-B has no magazine: the free-direct own-free path removes the magazine store; no fn=/cfn= for this magazine symbol exists in the archived raw profile cg-phase-sefer-fd-s0.125-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar) |
| phase | 0.125 | yes | flush_class_internal | FD-B has no magazine: the free-direct own-free path removes the magazine store; no fn=/cfn= for this magazine symbol exists in the archived raw profile cg-phase-sefer-fd-s0.125-cacheyes.out.gz (p597-stage0-callgrind-profiles-49935137347.tar) |
| phase | 0.125 | yes | flush_run | the flush_run symbol is ABSENT from the archived raw profile cg-phase-sefer-fd-s0.125-cacheyes.out.gz (p597-stage0-callgrind-profiles-49935137347.tar): no fn=/cfn= named flush_run exists there, i.e. the compiler inlined it and no symbol survived (no specific inline attribute is asserted as fact); it is not counted anywhere, never proxied or zeroed |
| phase | 0.125 | yes | pop_free | no fn=/cfn= containing pop_free exists in the archived raw profile cg-phase-sefer-fd-s0.125-cacheyes.out.gz (p597-stage0-callgrind-profiles-49935137347.tar); inlined / not emitted; never mapped to enclosing totals, proxies, or zero |
| phase | 0.125 | yes | refill_magazine_miss | FD-B has no magazine: the free-direct own-free path removes the magazine store; no fn=/cfn= for this magazine symbol exists in the archived raw profile cg-phase-sefer-fd-s0.125-cacheyes.out.gz (p597-stage0-callgrind-profiles-49935137347.tar) |
| phase | 0.125 | yes | try_carve_batch | FD-B has no magazine: the free-direct own-free path removes the magazine store; no fn=/cfn= for this magazine symbol exists in the archived raw profile cg-phase-sefer-fd-s0.125-cacheyes.out.gz (p597-stage0-callgrind-profiles-49935137347.tar) |
| regrow | 0.125 | no | flush_class_internal | FD-B has no magazine: the free-direct own-free path removes the magazine store; no fn=/cfn= for this magazine symbol exists in the archived raw profile cg-regrow-sefer-fd-s0.125-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar) |
| regrow | 0.125 | no | flush_run | the flush_run symbol is ABSENT from the archived raw profile cg-regrow-sefer-fd-s0.125-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar): no fn=/cfn= named flush_run exists there, i.e. the compiler inlined it and no symbol survived (no specific inline attribute is asserted as fact); it is not counted anywhere, never proxied or zeroed |
| regrow | 0.125 | no | pop_free | no fn=/cfn= containing pop_free exists in the archived raw profile cg-regrow-sefer-fd-s0.125-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar); inlined / not emitted; never mapped to enclosing totals, proxies, or zero |
| regrow | 0.125 | no | refill_magazine_miss | FD-B has no magazine: the free-direct own-free path removes the magazine store; no fn=/cfn= for this magazine symbol exists in the archived raw profile cg-regrow-sefer-fd-s0.125-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar) |
| regrow | 0.125 | no | try_carve_batch | FD-B has no magazine: the free-direct own-free path removes the magazine store; no fn=/cfn= for this magazine symbol exists in the archived raw profile cg-regrow-sefer-fd-s0.125-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar) |
| wild | 0.125 | no | flush_class_internal | FD-B has no magazine: the free-direct own-free path removes the magazine store; no fn=/cfn= for this magazine symbol exists in the archived raw profile cg-wild-sefer-fd-s0.125-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar) |
| wild | 0.125 | no | flush_run | the flush_run symbol is ABSENT from the archived raw profile cg-wild-sefer-fd-s0.125-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar): no fn=/cfn= named flush_run exists there, i.e. the compiler inlined it and no symbol survived (no specific inline attribute is asserted as fact); it is not counted anywhere, never proxied or zeroed |
| wild | 0.125 | no | pop_free | no fn=/cfn= containing pop_free exists in the archived raw profile cg-wild-sefer-fd-s0.125-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar); inlined / not emitted; never mapped to enclosing totals, proxies, or zero |
| wild | 0.125 | no | refill_magazine_miss | FD-B has no magazine: the free-direct own-free path removes the magazine store; no fn=/cfn= for this magazine symbol exists in the archived raw profile cg-wild-sefer-fd-s0.125-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar) |
| wild | 0.125 | no | try_carve_batch | FD-B has no magazine: the free-direct own-free path removes the magazine store; no fn=/cfn= for this magazine symbol exists in the archived raw profile cg-wild-sefer-fd-s0.125-cacheno.out.gz (p597-stage0-callgrind-profiles-49935137347.tar) |
| wild | 0.125 | yes | flush_class_internal | FD-B has no magazine: the free-direct own-free path removes the magazine store; no fn=/cfn= for this magazine symbol exists in the archived raw profile cg-wild-sefer-fd-s0.125-cacheyes.out.gz (p597-stage0-callgrind-profiles-49935137347.tar) |
| wild | 0.125 | yes | flush_run | the flush_run symbol is ABSENT from the archived raw profile cg-wild-sefer-fd-s0.125-cacheyes.out.gz (p597-stage0-callgrind-profiles-49935137347.tar): no fn=/cfn= named flush_run exists there, i.e. the compiler inlined it and no symbol survived (no specific inline attribute is asserted as fact); it is not counted anywhere, never proxied or zeroed |
| wild | 0.125 | yes | pop_free | no fn=/cfn= containing pop_free exists in the archived raw profile cg-wild-sefer-fd-s0.125-cacheyes.out.gz (p597-stage0-callgrind-profiles-49935137347.tar); inlined / not emitted; never mapped to enclosing totals, proxies, or zero |
| wild | 0.125 | yes | refill_magazine_miss | FD-B has no magazine: the free-direct own-free path removes the magazine store; no fn=/cfn= for this magazine symbol exists in the archived raw profile cg-wild-sefer-fd-s0.125-cacheyes.out.gz (p597-stage0-callgrind-profiles-49935137347.tar) |
| wild | 0.125 | yes | try_carve_batch | FD-B has no magazine: the free-direct own-free path removes the magazine store; no fn=/cfn= for this magazine symbol exists in the archived raw profile cg-wild-sefer-fd-s0.125-cacheyes.out.gz (p597-stage0-callgrind-profiles-49935137347.tar) |
<!-- GENERATED:P597-STAGE0-DIGEST:callgrind-absent END -->

<!-- GENERATED:P597-STAGE0-DIGEST:rss BEGIN -->
| Scenario | x RSS median (B) | b RSS median (B) | mi RSS median (B) | x/b ratio | x/b delta (B) | x/mi ratio | x/mi delta (B) | dual breach vs mi |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| grow64 | 1297876992 | 1297942528 | 1218365440 | 0.9999 | -65536 | 1.0653 | +79511552 | False |
| grow1k | 1102653440 | 1102573568 | 1092577280 | 1.0001 | +79872 | 1.0092 | +10076160 | False |
| growmix | 1267523584 | 1286481920 | 1218856960 | 0.9853 | -18958336 | 1.0399 | +48666624 | False |
| regrow | 640665600 | 653258752 | 617308160 | 0.9807 | -12593152 | 1.0378 | +23357440 | False |
| large | 555339776 | 551364608 | 1287882752 | 1.0072 | +3975168 | 0.4312 | -732542976 | False |
| wild | 111894528 | 120852480 | 441165824 | 0.9259 | -8957952 | 0.2536 | -329271296 | False |
| phase | 289273856 | 310501376 | 573431808 | 0.9316 | -21227520 | 0.5045 | -284157952 | False |
<!-- GENERATED:P597-STAGE0-DIGEST:rss END -->

No dual RSS breach vs `mi` in any scenario (all seven `False`): FD-B does not endanger the memory
gate — it simply does not win time anywhere.

## What is NOT proven

1. **One VM for the time slot, one job per slot.** All 784 timed samples come from one
   `ubuntu-latest` VM (`runnervm5g69j`); between-VM variance is unmeasured. This is also a
   recorded DEVIATION from design §7 ("both slots run one job per scenario"): the slots ran ONE
   job per slot instead of one job per scenario. Given the NO-GO margins (x/b geometric means of
   paired ratios from 1.0023 = +0.23 % in `large` to 2.6404 = +164.04 % in `grow64`, plus the
   independent replica run (earlier prototype revision, same-hostname VM) showing the same losing pattern), a second host cannot
   plausibly flip the preregistered decision; a rerun for confirmation is not warranted (see
   §Do not repeat).
2. **What the prototype does NOT cover.** FD-B's alloc side is ALWAYS-scalar IN THE GROWTH
   SCENARIOS (`fd_pending_hits` = 0 of 16,777,216 in `grow64`, 0 of 1,048,576 in `grow1k`,
   26 of 1,095,765 = 0.002 % in `regrow`; in `large` 583 of 1,147 alloc-side events = 50.8 %).
   Stage 1's `alloc_direct` (design §3.5 steps 4–5) is the same scalar `alloc_small` with
   carve-with-refill and differs only by (a) the byte-budgeted carve batch
   (`refill_n_for_class(block_size) − 1`, 64 KiB) and (b) the bounded Large-probe; the measured
   loss driver (`carve_block_with_refill`, ~7,600–7,750 inclusive Ir/call) REMAINS in Stage 1
   unless those two differences change it. Other free-path implementations are not covered.
3. **No per-function cost split on the time side.** Wall-clock attribution to specific functions
   does not exist (no perf/PMU capture in this package); the Callgrind per-call table is Ir, not
   nanoseconds.
4. Single seed (1), single thread, judge-call path only (not `#[global_allocator]`); multithreaded
   and remote-free shapes are outside Stage 0 by design.

## Do not repeat / revisit trigger

**Do not repeat:**
- Do not re-run either slot to "confirm" the NO-GO. Both slots and their activation oracles are
  debugged end-to-end (five first attempts above document the debugging trail), the reducer's
  preregistered decision classes fail by wide margins, and a second VM would not change the
  verdict class.
- Do not rebuild the FD-B prototype to chase cfg lint hygiene: the slot already passes
  `--check-cfg=cfg(p597_fd) --check-cfg=cfg(p597_fd_mag)` through RUSTFLAGS for every arm build
  (both slot YAMLs carry it), so the prototype cfgs are registered and `unexpected_cfgs` does not
  fire in the slot builds; the cfgs exist only on the throwaway carrier branches, so no
  check.yml `[lints.rust]` registration is warranted.
- Do not spend another slot on FD-A: it is a Stage 0 measurement arm only (design §9.3
  recommendation, retained). Measured, FD-A was CHEAPER than FD-B in time in 6 of 7 scenarios
  (xa/b vs x/b geomeans, e.g. `grow64` 1.0638 vs 2.6404; only `large` is worse on the point
  estimate, 1.0065 vs 1.0023, with overlapping intervals) — FD-A is not a flag candidate either
  (its best cell by upper bound AND point estimate is `large`, 1.0065 [0.9964; 1.0166] — the
  interval contains 1; `grow1k`'s upper is 1.0300 > 1.00), so a further slot on it would
  re-measure an already-decided trade-off.

**Reopen conditions — the same two conditions (card 160 states them in a shorter form):**
- A revised alloc-side DESIGN is produced with evidence — code reading/estimate or a
  bench-internals Ir probe — that it plausibly cuts the measured cost driver,
  `carve_block_with_refill` (~7,600–7,750 inclusive Ir/call), via the two Stage 1 differences
  the prototype did not cover: the byte-budgeted carve batch (`refill_n_for_class(block_size) −
  1`, 64 KiB; design §3.5 step 5) and/or the bounded Large-probe (design §3.5 step 3); link
  `docs/perf/P597_FREE_DIRECT_DESIGN.md` §6.2.
- A measured bench-internals Ir probe of ANY OTHER free-path implementation shows an alloc-side
  cost materially below the measured ~511 Ir/call `a_alloc` (a workload that merely exercises
  the pending LIFO is NOT new evidence: `large` already hits it 583/1,147 = 50.8 % and is
  NO-GO at 1.0023).
A design that reuses the magazine for alloc while keeping the free-side link (the FD-A
direction: `growmix` xa/b 1.1231 vs FD-B 1.3168 suggests the magazine pop is worth keeping)
would be a NEW design, not a reopening of P597.

Card 160 stays OPEN: the G1 free-path gap itself remains open, but **free-direct as a path is
closed for the prototype**.
