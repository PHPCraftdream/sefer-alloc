# P382 — Realloc large-copy flag: evidence-only check

Documentation only. No benchmark, test, cargo invocation, example, or binary
was run by the task for this report. The final required verification of this
document — the documentation gate verifier, the exact machine-path grep, and
the line count — is **pending orchestrator re-run** and is not claimed here
(this text has changed materially since any earlier verification; see
Section 9 for the pending checklist). An earlier version of this document
was verified ALL GREEN, but that result applies to the earlier version only.
Every measured value below is copied exactly from the cited
repository-relative file and line.

## 0. Allocator layer under test

- The P337 evidence cited throughout this report exercises the allocator
directly: it calls `GlobalAlloc` on static allocator instances through
thin wrapper functions (marked `#[inline]` in `examples/p337_fault_probe.rs`,
about lines 303-352), i.e. the harness entrypoint is a direct global-
allocator call rather than a container or generic wrapper path
(`docs/perf/P337_JUDGE_ARMS_REALLOC_COPY.md:25-27`).
- No `#[global_allocator]` is installed by the harness; the verdict scope is
therefore only the harness entrypoint described above
(`docs/perf/P337_JUDGE_ARMS_REALLOC_COPY.md:25-27`).

## 1. Scope and method

- Evidence base: P337 paired timing ratios. Each value is a geometric-mean
  paired timed ns/op ratio with a 95% two-sided Student-t CI (df 8), always
  numerator arm / denominator arm; `<1` means the numerator is faster
  (`docs/perf/p337/p337_board.md:3`, method block
  `docs/perf/p337/p337_board.md:13-16`).
- Arm configurations (five arms, six unchanged P313 cells), quoted exactly
  from `docs/perf/P337_JUDGE_ARMS_REALLOC_COPY.md:21`: default: THP Always,
  8 MiB minimum, `PayloadPrefix`, `Both`; usable-prefix: THP Always, 1 MiB
  minimum, `UsablePrefix`, `Both`; realloc-move: THP Always, 1 MiB minimum,
  `PayloadPrefix`, `ReallocMoveOnly`; alloc-only: THP Always, 1 MiB minimum,
  `UsablePrefix`, `AllocOnly`.
- Best selection per run: the lowest reported point ratio among the measured
  Sefer arms (`arm / mi` column) for that cell and run. Ties are resolved by
  the narrower reported upper CI endpoint, noted inline where used.
- Classification (owner criterion supplied for this task): **qualifying** if
  the upper CI endpoint ≤ 1.1; **point-only** if the point ≤ 1.1 but the
  upper CI endpoint > 1.1; otherwise **no flag**. This per-run,
  interval-endpoint rule is the task owner's criterion; it is consistent
  with the P337 board's own convention that "classification is based on the
  full reported CI, not point estimate"
  (`docs/perf/p337/p337_board.md:331`) and with the P353-style owner guard
  framing (ratio-based thresholds evaluated per cell,
  `docs/perf/P353_G1_HUGE_PAGE_CONTROLS.md:82`).

## 2. P337: all six cells × three runs (18 best-per-run rows)

All values copied exactly from `docs/perf/p337/p337_board.md` (`arm / mi`
column, paired ratios [95% CI]). Only best-per-run rows are shown (see
"Best selection per run" in Section 1); a labeled non-best supplemental row
follows the table so that each of the three classification categories of
Section 10.5 appears as explicit row evidence.

Categories are the exact full labels used in Section 10.5:
`flag with upper 95% interval ≤ 1.1`, `flag only by point estimate (interval
upper > 1.1)`, `no flag`.

| Cell | Run | Best arm/setting | Point [CI] | Cite | Classification |
|---|---|---|---|---|---|
| z1m-warm | run1 | realloc-move | 0.993 [0.987; 0.998] | `docs/perf/p337/p337_board.md:23` | flag with upper 95% interval ≤ 1.1 |
| z1m-warm | run2 | realloc-move | 0.986 [0.979; 0.994] | `docs/perf/p337/p337_board.md:27` | flag with upper 95% interval ≤ 1.1 |
| z1m-warm | run3 | usable-prefix | 1.136 [1.130; 1.141] | `docs/perf/p337/p337_board.md:32` | no flag |
| z1m-fresh | run1 | realloc-move | 1.087 [1.082; 1.091] | `docs/perf/p337/p337_board.md:40` | flag with upper 95% interval ≤ 1.1 |
| z1m-fresh | run2 | alloc-only | 1.069 [1.059; 1.080] | `docs/perf/p337/p337_board.md:43` | flag with upper 95% interval ≤ 1.1 |
| z1m-fresh | run3 | usable-prefix (or alloc-only) | 1.093 [1.091; 1.095] | `docs/perf/p337/p337_board.md:47` / `docs/perf/p337/p337_board.md:49` | flag with upper 95% interval ≤ 1.1 |
| realloc-x2-4mib-copied | run1 | realloc-move | 0.965 [0.919; 1.013] | `docs/perf/p337/p337_board.md:57` | flag with upper 95% interval ≤ 1.1 |
| realloc-x2-4mib-copied | run2 | realloc-move | 1.005 [0.973; 1.037] | `docs/perf/p337/p337_board.md:61` | flag with upper 95% interval ≤ 1.1 |
| realloc-x2-4mib-copied | run3 | realloc-move | 0.721 [0.714; 0.729] | `docs/perf/p337/p337_board.md:65` | flag with upper 95% interval ≤ 1.1 |
| realloc-x1p25-1mib-copied | run1 | default (sefer) | 1.590 [1.523; 1.661] | `docs/perf/p337/p337_board.md:72` | no flag |
| realloc-x1p25-1mib-copied | run2 | default (sefer) | 1.654 [1.553; 1.762] | `docs/perf/p337/p337_board.md:76` | no flag |
| realloc-x1p25-1mib-copied | run3 | usable-prefix | 1.382 [1.332; 1.435] | `docs/perf/p337/p337_board.md:83` | no flag |
| realloc-x2-4mib-copied-warm | run1 | realloc-move | 1.624 [1.589; 1.661] | `docs/perf/p337/p337_board.md:91` | no flag |
| realloc-x2-4mib-copied-warm | run2 | realloc-move | 1.620 [1.578; 1.664] | `docs/perf/p337/p337_board.md:95` | no flag |
| realloc-x2-4mib-copied-warm | run3 | realloc-move | 1.132 [1.117; 1.148] | `docs/perf/p337/p337_board.md:99` | no flag |
| realloc-x1p25-1mib-copied-warm | run1 | default (sefer) | 1.629 [1.611; 1.647] | `docs/perf/p337/p337_board.md:106` | no flag |
| realloc-x1p25-1mib-copied-warm | run2 | usable-prefix | 1.545 [1.490; 1.603] | `docs/perf/p337/p337_board.md:113` | no flag |
| realloc-x1p25-1mib-copied-warm | run3 | realloc-move | 1.400 [1.353; 1.447] | `docs/perf/p337/p337_board.md:116` | no flag |

Supplemental table (non-best alternative, explicitly **not** part of the
best-per-run rows above):

| Cell | Run | Arm/setting | Point [CI] | Cite | Classification |
|---|---|---|---|---|---|
| realloc-x2-4mib-copied | run2 | usable-prefix (non-best alternative) | 1.095 [1.058; 1.135] | `docs/perf/p337/p337_board.md:62` | flag only by point estimate (interval upper > 1.1) |

Notes:

- z1m-warm run3: usable-prefix and alloc-only share the same point; the
  usable-prefix row is used because its reported upper endpoint (1.141,
  `docs/perf/p337/p337_board.md:32`) is narrower than alloc-only's (1.142,
  `docs/perf/p337/p337_board.md:30`). z1m-fresh run3: usable-prefix and
  alloc-only report the identical ratio at
  `docs/perf/p337/p337_board.md:47` and `docs/perf/p337/p337_board.md:49`.
- The realloc-move configuration in the flag-with-upper-95%-interval-≤-1.1
cold-x2 rows is exactly
  the shipped user setting "THP Always, 1 MiB minimum, `PayloadPrefix`,
  `ReallocMoveOnly`" (`docs/perf/P337_JUDGE_ARMS_REALLOC_COPY.md:21`).
- Supplemental non-best alternative (explicitly not a best-per-run row): the
  supplemental table above shows cold x2 run2 usable-prefix 1.095
  [1.058; 1.135] (`docs/perf/p337/p337_board.md:62`) classified **flag only
  by point estimate (interval upper > 1.1)** — point-only (point ≤ 1.1,
  upper > 1.1). No best-per-run row above is point-only.
- x1.25 cells are not Large-realloc evidence: the two x1.25 Small-chain
  cells end at 96,256 B (~94 KiB), not 1 MiB
  (`docs/perf/p337/p337_board.md:141`, endpoint check
  `docs/perf/p337/p337_board.md:333`). See Section 2.1.
- **z1m cells are `alloc_zeroed`, not realloc evidence.** In
  `examples/p337_fault_probe.rs`, the z1m workload allocates with
  `galloc_zeroed`: the warm setup calls it at
  `examples/p337_fault_probe.rs:692-697`; the timed warm phase frees and
  re-allocates zeroed at `examples/p337_fault_probe.rs:723-736`; the fresh
  timed batch allocates zeroed at `examples/p337_fault_probe.rs:738-758`.
  Therefore **every z1m cell in the table above — including z1m-warm run3
  (1.136 [1.130; 1.141], `docs/perf/p337/p337_board.md:32`) — is a zeroed-
  allocation measurement, not a realloc result**; z1m-warm run3 in
  particular is `alloc_zeroed`, not a realloc outcome. The z1m rows must
  not be cited as evidence about the large-realloc move/copy target of
  #310; only the x2 (Large realloc) cells are.

### 2.1 x1.25 is a Small chain, not Large, and its first-touch lead is separate

- The x1.25 cells exercise a Small-size-class chain (64 B to 96,256 B,
  small segments), not the Large path (`docs/perf/p337/p337_board.md:141`,
  endpoint check `docs/perf/p337/p337_board.md:333`; arm distinction
  `docs/perf/P337_JUDGE_ARMS_REALLOC_COPY.md:7`). They are therefore not
  evidence about the Large x2 realloc target.
- The x1.25 first-touch/page-fault lead is a **separate Small-path**
  thread: P318 reports 143 4 KiB minor faults vs mimalloc 1 on the x1.25
  chain, and first-touch cost of 1.24× / 2.07× / 3.03× the cold gap on
  AMD (`docs/perf/P318_FIRST_TOUCH_COST.md:3,7-12`), with the experiment
  explicitly measuring **no allocator**
  (`docs/perf/P318_FIRST_TOUCH_COST.md:16-21`).
- Scope: the P318 first-touch evidence explains a page-fault cost on the
  Small x1.25 chain; it **does not explain** the Large x2 warm gap, and
  P318 establishes **no THP lever result**. The two threads (x1.25 Small
  first-touch vs Large x2 warm copy/fault/advice) must not be conflated.

### 2.2 Numbered category summary (P337 cells, explicit three-category terms)

Categories are the exact full labels used in Section 10.5. This summary
covers the best-per-run rows of Section 2 only (the non-best supplemental
point-only row of Section 2 is not repeated here); no row below is pooled
across runs.

| # | Cell | Run | Point [CI] | Category | Cite |
|---|---|---|---|---|---|
| 1 | realloc-x2-4mib-copied (cold x2) | run1 | 0.965 [0.919; 1.013] | flag with upper 95% interval ≤ 1.1 | `docs/perf/p337/p337_board.md:57` |
| 2 | realloc-x2-4mib-copied (cold x2) | run2 | 1.005 [0.973; 1.037] | flag with upper 95% interval ≤ 1.1 | `docs/perf/p337/p337_board.md:61` |
| 3 | realloc-x2-4mib-copied (cold x2) | run3 | 0.721 [0.714; 0.729] | flag with upper 95% interval ≤ 1.1 | `docs/perf/p337/p337_board.md:65` |
| 4 | z1m-fresh (cold z1m-fresh; **zeroed allocation, not realloc**) | run1 | 1.087 [1.082; 1.091] | flag with upper 95% interval ≤ 1.1 | `docs/perf/p337/p337_board.md:40` |
| 5 | z1m-fresh (cold z1m-fresh; **zeroed allocation, not realloc**) | run2 | 1.069 [1.059; 1.080] | flag with upper 95% interval ≤ 1.1 | `docs/perf/p337/p337_board.md:43` |
| 6 | z1m-fresh (cold z1m-fresh; **zeroed allocation, not realloc**) | run3 | 1.093 [1.091; 1.095] | flag with upper 95% interval ≤ 1.1 | `docs/perf/p337/p337_board.md:47` / `docs/perf/p337/p337_board.md:49` |
| 7 | realloc-x2-4mib-copied-warm (warm x2) | run1 | 1.624 [1.589; 1.661] | no flag | `docs/perf/p337/p337_board.md:91` |
| 8 | realloc-x2-4mib-copied-warm (warm x2) | run2 | 1.620 [1.578; 1.664] | no flag | `docs/perf/p337/p337_board.md:95` |
| 9 | realloc-x2-4mib-copied-warm (warm x2) | run3 | 1.132 [1.117; 1.148] | no flag | `docs/perf/p337/p337_board.md:99` |
| 10 | realloc-x1p25-1mib-copied (x1.25 Small chain) | run1 | 1.590 [1.523; 1.661] | no flag | `docs/perf/p337/p337_board.md:72` |
| 11 | realloc-x1p25-1mib-copied (x1.25 Small chain) | run2 | 1.654 [1.553; 1.762] | no flag | `docs/perf/p337/p337_board.md:76` |
| 12 | realloc-x1p25-1mib-copied (x1.25 Small chain) | run3 | 1.382 [1.332; 1.435] | no flag | `docs/perf/p337/p337_board.md:83` |
| 13 | realloc-x1p25-1mib-copied-warm (x1.25 Small chain) | run1 | 1.629 [1.611; 1.647] | no flag | `docs/perf/p337/p337_board.md:106` |
| 14 | realloc-x1p25-1mib-copied-warm (x1.25 Small chain) | run2 | 1.545 [1.490; 1.603] | no flag | `docs/perf/p337/p337_board.md:113` |
| 15 | realloc-x1p25-1mib-copied-warm (x1.25 Small chain) | run3 | 1.400 [1.353; 1.447] | no flag | `docs/perf/p337/p337_board.md:116` |

Notes: rows 4-6 are `alloc_zeroed` measurements (Section 2 notes), not
realloc outcomes; rows 10-15 are Small-chain cells, not Large-realloc
evidence (Section 2.1). z1m-warm run3 (1.136 [1.130; 1.141],
`docs/perf/p337/p337_board.md:32`) is likewise zeroed allocation and
classified no flag; it is omitted from this summary only because this
table tracks the four requested cells (cold x2, cold z1m-fresh, warm x2,
x1.25), and z1m-warm appears fully in Section 2.

## 3. P353 vecgrow: best directly reported user-configured arm/mi ratio

Configs (`docs/perf/P353_G1_HUGE_PAGE_CONTROLS.md:9-10`): slot `ctl` arms
are `b` (sefer default), `noadv` (default tuple but advice only for the
`ReallocMoveOnly` origin), `off` (`huge_page_mode` Off), `rm1` (Always,
1 MiB minimum, `PayloadPrefix`, `ReallocMoveOnly`), `ctl` (noise floor),
`mi` (mimalloc); slot `thp` arms are `b`, `thp2` (Always from 2 MiB), `thp4`
(Always from 4 MiB), `noadv`, `ctl`, `mi`.

Slot `ctl`, vecgrow (`docs/perf/p353/p353_board.md:85-89`). The directly
reported ratio columns include `b/mi` (default), `noadv/mi`, and `off/mi`;
`rm1/mi` is **not** reported (`rm1` appears only as `rm1/b`, and no ratio
product is formed here). The best arm per run among these directly reported
Sefer/user-configured `arm/mi` rows — i.e. best among directly reported
ratios only, since `rm1/mi` is absent and not inferable — is:

| Run | Best directly reported arm/mi | Point [CI] | Cite | Classification |
|---|---|---|---|---|
| run1 | b/mi | 0.9070 [0.8739; 0.9414] | `docs/perf/p353/p353_board.md:87` | flag with upper 95% interval ≤ 1.1 |
| run2 | b/mi | 0.9714 [0.9530; 0.9903] | `docs/perf/p353/p353_board.md:88` | flag with upper 95% interval ≤ 1.1 |
| run3 | noadv/mi | 0.9552 [0.9413; 0.9694] | `docs/perf/p353/p353_board.md:89` | flag with upper 95% interval ≤ 1.1 |

Comparisons, all quoted from the same rows: run1 `b/mi` 0.9070
(`docs/perf/p353/p353_board.md:87`) vs `noadv/mi` 0.9081
(`docs/perf/p353/p353_board.md:87`) vs `off/mi` 1.4167
(`docs/perf/p353/p353_board.md:87`); run2 `b/mi` 0.9714
(`docs/perf/p353/p353_board.md:88`) vs `noadv/mi` 0.9735
(`docs/perf/p353/p353_board.md:88`) vs `off/mi` 1.6959
(`docs/perf/p353/p353_board.md:88`); run3 `noadv/mi` 0.9552
(`docs/perf/p353/p353_board.md:89`) vs `b/mi` 0.9644
(`docs/perf/p353/p353_board.md:89`) vs `off/mi` 1.6874
(`docs/perf/p353/p353_board.md:89`). `off/mi` is far above 1.1 in every run
and never the best. Run3's best is `noadv` — a user setting (default tuple
with advice restricted to the `ReallocMoveOnly` origin,
`docs/perf/P353_G1_HUGE_PAGE_CONTROLS.md:9`) — while run1/run2's best is the
default `b/mi`; in all cases the selection is best among the directly
reported ratios only, because `rm1/mi` is not present in the board and is
**not inferred** by combining `rm1/b` with `b/mi`. All three selected
intervals have upper endpoint ≤ 1.1 → qualifying.

Slot `thp`, vecgrow (`docs/perf/p353/p353_board.md:325-331`), best of the
directly reported `thp2/mi` / `thp4/mi`:

| Run | Best arm/mi | Point [CI] | Cite | Classification |
|---|---|---|---|---|
| run1 | thp2/mi | 0.9263 [0.9133; 0.9395] | `docs/perf/p353/p353_board.md:329` | flag with upper 95% interval ≤ 1.1 |
| run2 | thp2/mi | 0.9508 [0.9351; 0.9668] | `docs/perf/p353/p353_board.md:330` | flag with upper 95% interval ≤ 1.1 (point 0.9508 vs thp4 0.9509, same line) |
| run3 | thp4/mi | 0.9478 [0.9267; 0.9693] | `docs/perf/p353/p353_board.md:331` | flag with upper 95% interval ≤ 1.1 |

All six vecgrow rows (three ctl, three thp) qualify under the ≤ 1.1
upper-endpoint rule.

## 4. Answer to the owner rule

**YES — a qualifying flag exists under the literal existential criterion "if
there is a winning flag, task is done"; this is a statement that a flag
exists, not a claim that the task is closed.** The task outcome remains
**PARTIAL** (Section 10.6). The existing configuration
`THP Always, 1 MiB minimum,
`PayloadPrefix`, `ReallocMoveOnly`` (the realloc-move arm,
`docs/perf/P337_JUDGE_ARMS_REALLOC_COPY.md:21`) has, in the cold
realloc-x2-4mib-copied cell, upper CI endpoint ≤ 1.1 in each of the three
runs: 0.965 [0.919; 1.013] (`docs/perf/p337/p337_board.md:57`), 1.005
[0.973; 1.037] (`docs/perf/p337/p337_board.md:61`), and 0.721 [0.714; 0.729]
(`docs/perf/p337/p337_board.md:65`).

**But this is emphatically not a universal win.** In the warm
realloc-x2-4mib-copied-warm cell the best measured Sefer-arm intervals and
points remain above 1.1: 1.624 [1.589; 1.661]
(`docs/perf/p337/p337_board.md:91`), 1.620 [1.578; 1.664]
(`docs/perf/p337/p337_board.md:95`), 1.132 [1.117; 1.148]
(`docs/perf/p337/p337_board.md:99`). This "no qualifying warm-x2 flag"
statement is scoped to the **P337 three-run AMD matrix only**: the separate
P315 Intel campaign does qualify (0.852 [0.808; 0.899], Section 10.3), and
P329 is point-only (Section 10.2). The warm/cold distinction must be kept
explicit. Under the owner's existential criterion the cold-x2 RMove result
meets the literal rule, but per the continuation review the task outcome is
**PARTIAL** (Section 10.6): #310's large-realloc copied workload must be
assessed by its target cells, and the P337 warm-x2 AMD rows and the x1.25
Small chain remain unresolved.

## 5. Residual explanations and levers for the nonqualifying warm x2 cell

### 5.1 Observed code paths

- **OBSERVED (code):** in-place grow happens only when
  `payload_off + new_eff <= span_usable`
  (`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/realloc_fastpath.rs:434-474`:
  fit check at `:444-445`); otherwise the request falls to the slow
  move leg — alloc new mapping / copy / free — as designed in
  `docs/research/310_large_realloc_copy_design.md:30-40` (copy site cited
  there at `docs/research/310_large_realloc_copy_design.md:32-34`).
- **OBSERVED (code):** the fresh-mapping slow path is
  `alloc_large_slow` (`crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large.rs:551-574`),
  which does a genuinely fresh OS reservation on every successful path.
- **OBSERVED (measurement):** P337 timed-phase medians show the cold x2
  baseline cost structure: run1 cold x2 `sefer` minflt 1099 / stime
  1465.5 µs / RSS delta 2388 KiB vs `sefer-realloc-move` 588 / 870 /
  4432 KiB (`docs/perf/p337/p337_board.md:227-229`); run2 cold x2 `sefer`
  1099 / 1467 / 2388 vs realloc-move 588 / 884 / 4432
  (`docs/perf/p337/p337_board.md:257-259`); run1 warm x2 `sefer` 999 /
  1340 / 2096 vs realloc-move 488 / 743 / 4140
  (`docs/perf/p337/p337_board.md:237-239`); run2 warm x2 `sefer` 999 /
  1346.5 / 2096 vs realloc-move 488 / 761 / 4140
  (`docs/perf/p337/p337_board.md:267-269`). Realloc-move roughly halves
  faults and stime in both temperatures, yet the warm timed ratio vs
  mimalloc stays above 1.1 (Section 4).
- **OBSERVED (code):** THP advice targets fresh mappings only
  (`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/advise_fresh_large.rs:44-58`);
  `ReallocMoveOnly` applies advice only to the new move destination
  (`advise_fresh_large.rs:121-134`), with extent geometry config there
  (`advise_fresh_large.rs:207-218`). A cache-hit/in-place growth never sees
  the advice function.
- **HYPOTHESIS (labelled, not concluded):** P337 has no copied-byte oracle
  and its page-fault contribution is not causally isolated
  (`docs/research/310_large_realloc_copy_design.md:226-235` gap list;
  §10 design `docs/research/310_large_realloc_copy_design.md:254-297`).
  Any attribution of the remaining warm gap to memcpy vs faults vs advice
  placement is hypothesis, not conclusion.

### 5.2 Reserved tail / user lever (LRC)

- **OBSERVED (code):** the `large-reserved-capacity` feature can commit just
  the tail while keeping the same pointer
  (`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/realloc_fastpath.rs:475-523`,
  helper doc/commit semantics `:533-550`, reserved-capacity read
  `:592-634`).
- **OBSERVED (measurement, R34):** factor-4 LRC kept the same 3 in-place /
  13 declines and was slower (893 µs vs 261 µs median)
  (`docs/research/310_large_realloc_copy_design.md:41-56`).
- **HYPOTHESIS:** a larger reserve factor is unproven, with VA/commit/RSS/
  THP/cache risks named in
  `docs/research/310_large_realloc_copy_design.md:238-252`.
- Proposal if pursued: isolate a reserve-headroom arm with a suitable
  margin and count in-place growths and copies directly; note that commit
  of the tail avoids the copy only when the reserved capacity already
  covers the required end (`realloc_fastpath.rs:444-445` fit, `:475-523`
  commit guard).

### 5.3 mremap — recheck of the old NO-GO

The old NO-GO must be rechecked, not repeated uncritically.

- **OBSERVED:** the design doc records that mimalloc copies on ordinary
  moved realloc (alloc + memcpy + free) and that no `mremap` appears in the
  reviewed mimalloc source, and that `aligned-vmem` exposes no remap
  primitive (`docs/research/310_large_realloc_copy_design.md:61-93`).
- **OBSERVED:** the NO-GO concerns listed there were: new Linux FFI/kernel
  boundary (`mremap(2)` with `MREMAP_MAYMOVE`), 4 MiB address-key routing,
  payload offset/alignment, THP ledger interaction, Windows section model,
  and absent per-cell attribution
  (`docs/research/310_large_realloc_copy_design.md:80-93`,
  verdict `:317-326`).
- **OBSERVED (what P337 changes):** P337 narrows the old "no per-cell
  timing/rusage" block — it now has per-cell paired ratios
  (`docs/perf/p337/p337_board.md:13-16`) and per-cell timed-phase medians
  for faults/system time/RSS (`docs/perf/p337/p337_board.md:211-306`) — but
  still no exact moved-byte oracle (`docs/research/310_large_realloc_copy_design.md:230`).
- **OBSERVED (scope limit of the old neighbor argument):** the medium/sub-VMA
  neighbor-sharing argument (`docs/perf/R22_16_PROMOTION_REMAP_DESIGN.md:218-241`,
  whole-segment remap conflict `:736-759`) applies to carved objects in
  shared medium/small segments; it does not automatically transfer to a
  dedicated Large mapping.
- **Caution:** do not assume mremap is safe or effective. It is Linux-only
  FFI, a moved mapping base changes 4 MiB routing/header/cache/ledger
  assumptions, and alignment/failure atomicity require design and
  prototype. The observed mimalloc fact (it copies) does **not** refute a
  Sefer remap — it only removes the premise "beat mimalloc is impossible".
  The existing NO-GO is **not overturned for implementation now**; a new
  measurement plus isolated correctness design is required
  (`docs/research/310_large_realloc_copy_design.md:317-328`).

### 5.4 Pre-touch / advice

- **OBSERVED (P329):** whole-span advice took 1 MiB warm minor faults from
  16129–16130 to 1–2 (mimalloc 25) and fresh 33781–33783 to 264–265
  (mimalloc 74), at an RSS price of ~×1.96 (warm 65820→129056 KiB) and
  ~×1.98 (fresh 131642→260160 KiB), and the advised arm remained behind
  mimalloc on every host (warm 1.042–1.151, fresh 1.075–1.145)
  (`docs/perf/P329_PAGE_FAULT_LEVERS_1MIB.md:10-12`, behind-mimalloc and
  host-dependence `:11`).
- **HYPOTHESIS:** more pre-touch can move faults at CPU/RSS expense and
  cannot remove the memcpy itself.
- **OBSERVED:** the existing P337 realloc-move THP advice (applied to the
  new move destination, `advise_fresh_large.rs:121-134`) did not bring warm
  x2 under the threshold: 1.624 / 1.620 / 1.132
  (`docs/perf/p337/p337_board.md:91,95,99`).

### 5.5 Reuse / cache

- **OBSERVED (code):** Large cache hits reuse a mapping
  (`crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large.rs:551-555`
  slow-path doc; cache search `:187,331`), but the THP advice function runs
  only on a fresh mapping (`advise_fresh_large.rs:44-58`).
- **HYPOTHESIS:** cache reuse could avoid OS reservation and page faults
  only conditionally; it does not itself remove the payload copy.
- **OBSERVED (probe instrumentation, corrected framing):** the probe
  **does** emit per-cell `moved` and `total` relocation counts
  (`examples/p337_fault_probe.rs:510-515`, serialized at
  `examples/p337_fault_probe.rs:885-901`), and its stats delta includes
  `large_cache_hits` (`examples/p337_fault_probe.rs:632-646`). However,
  the stats post snapshot is taken **after teardown**
  (`examples/p337_fault_probe.rs:516-521`), so the cache-hit count is a
  **whole-cell delta spanning setup + timed phase + teardown — not
  per-phase** attribution. It is therefore incorrect to say that no
  per-cell cache-hit counts exist at all: the source emits a cell-level
  aggregate, but **the committed board does not publish per-phase cache
  hits, and phase attribution is absent**. Additionally the probe lacks an
  exact copied-byte measurement (`copied_bytes` is null at
  `examples/p337_fault_probe.rs:885-886`).

## 6. Plan if the residual warm x2 cell is pursued

This report's overall verdict is **PARTIAL** (Section 10.6): the P337
warm-x2 AMD cell and the x1.25 Small chain remain unresolved, so #310 is
not closed by this document's cross-campaign coverage. The following
applies if the owner chooses to continue on the warm cell.

- **First lever: reserved tail / in-place growth.** This is the
  recommended first prototype for the Large-realloc target, because it
  can eliminate the copy entirely when the reserved tail already covers
  the required end (commit path
  `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/realloc_fastpath.rs:475-523`,
  commit semantics `:533-550`, reserved-capacity read `:592-634`). P337
  shows moved counts but no byte count, so the copy-elimination potential
  is unmeasured; **no measured win is claimed for this lever**. Use an
  isolated controlled prototype and coordinate with #363 on memory
  retention, THP mapping lifetime, and RSS (Section 7); do not re-run
  #363's density experiment.
- **mremap stays a later, higher-cost option** (new Linux FFI/kernel
  boundary, routing and ledger interactions; Section 5.3), behind the
  reserved-tail lever.
- Staged, isolated CI prototype plan per
  `docs/research/310_large_realloc_copy_design.md:254-297`: exactly one
  `{pattern, payload, allocator, candidate}` cell per child process; paired
  rotated schedule with baseline `sefer`, mimalloc, the known realloc-move
  arm, and **one candidate at a time** in this order: (1) reserved-tail
  growth, (2) Linux mremap, (3) prefault/advice, (4) reuse/cache.
- Captures per child/cell: exact completion count, same-pointer/move
  boolean per call, exact copied bytes, Large reservation and cache-hit
  deltas, AllocCore in-place/decline path counts, and per-cell
  `RUSAGE_SELF` minflt/system time plus RSS snapshots (design
  `docs/research/310_large_realloc_copy_design.md:258-269`). The RSS
  snapshots and phase deltas are **diagnostics only**, not the guard.
- GO criterion for a target cell: timed ratio 95% CI upper ≤ 1.1 (same
  rule as Section 1) **and** an RSS guard defined on **median peak RSS**
  per run × scenario × arm: for **each workload cell**, compare the
  candidate arm's **median peak RSS** to the baseline Sefer arm's median
  peak RSS and compute the per-cell **median delta**; accept if the
  median ratio ≤ 1.10 **OR** the median delta ≤ 64 MiB
  (`docs/perf/P353_G1_HUGE_PAGE_CONTROLS.md:82-85`, which defines both
  the ratio and the delta on median peak RSS per run × scenario × arm;
  restated as a P337 follow-up requirement in
  `docs/perf/P337_JUDGE_ARMS_REALLOC_COPY.md:9,17`). **Do not use timed-,
  setup-, or teardown-phase RSS deltas as the guard**; such per-phase RSS
  deltas (and rusage minflt/stime) remain acceptable as separate
  diagnostics only. Untouched cells must
  not regress (pre-registered thresholds,
  `docs/research/310_large_realloc_copy_design.md:290-292`). Never use
  derived (multiplied) arm ratios; report only directly measured ones.
- Platforms and controls: Linux-only for mremap; Windows stays fallback
  with no parity claim (`docs/research/310_large_realloc_copy_design.md:90-93`);
  include a noise-floor `ctl` arm as in P353
  (`docs/perf/P353_G1_HUGE_PAGE_CONTROLS.md:9`) and a content/pointer
  correctness oracle (`docs/research/310_large_realloc_copy_design.md:295-297`).

## 7. #363 overlap and coordination

Per the task brief, external task **#363** is an actively running parallel
effort studying dense Large blocks and memory retention/reuse under huge
pages. This report does not contradict or re-scope that effort. Its scope is
narrower: P382 here considers only realloc move/copy and **must not
duplicate #363's density experiment**. Coordination is required on the
overlapping subjects — reservation retention, cache reuse, THP
mapping-lifetime, and RSS/huge-page behavior (see Sections 5.2, 5.5, and 6)
— before any prototype in those areas is started.

Separately, for local-tree disclosure only: this checkout does not show an
internal #363 card. Local visible references to "#363" are to the unrelated
counter mention at `docs/perf/R22_17_CONTAINS_BASE_FREE_HOT_PATH_GATE.md:291`
(`HARDENED_LARGE_NOOP_COUNT` context, not dense Large retention/reuse). The
local open item 162 (filed as task #354) tracks a closely-related medium-
Large pool/arena study — Sefer 1.794–3.082 of mimalloc on `large_dense` on
all six P353 hosts, no measured lever closing it within the per-cell RSS
owner rule, next step "research a medium-Large pool/arena with an RSS guard"
(`docs/perf/OPEN_ITEMS.md:244-250`, filed-task and next-step at
`docs/perf/OPEN_ITEMS.md:244,249`). This is disclosed as a possible local
overlap for coordination; it is **not** a substitute for, or reinterpretation
of, the owner's task #363.

## 8. Questions to the owner

1. Please confirm the scope of broad closure: is it limited to the P337
   cold-x2 RMove result alone, or do the adjacent warm-x2 campaigns (P315
   Intel qualifying, Section 10.3; P329 point-only, Section 10.2) also
   count toward closure? If they do not, should the P337 AMD warm-x2 gap
   (all three runs above 1.1, Section 2) be filed as a separate follow-up?
2. Task #363 is known (per the task brief) to be actively studying dense
   Large blocks and memory retention/reuse under huge pages. Should/how
   should this report's potential follow-up work (Sections 5.2, 5.5, 6 —
   reservation retention, cache reuse, THP mapping-lifetime, RSS/huge-page
   behavior) be coordinated with #363, given that P382 itself covers only
   realloc move/copy and must not duplicate #363's density experiment?
   Separately: the repo's local open item 162 (task #354,
   `docs/perf/OPEN_ITEMS.md:244-250`) overlaps on medium-Large pool/arena
   study — how should that overlap be handled relative to #363?
3. If work continues beyond the owner's existential rule, which residual
   warm-x2 lever merits one prototype first: reserved tail, Linux-only
   mremap, advice/prefault, or cache reuse?

## 9. Provenance

This report is documentation-only: no benchmark, test, cargo command,
example, or binary was run for this report. The verification of the final
text (`verify-gate-report`, the machine-path search and the changed-file list)
is recorded in the commit message and the pull request description, not in
this document.

Proposed commit message:

```
docs(perf): assess realloc large copy flags
```

## 10. Continuation status: the P337 target matrix stays partial; adjacent campaigns are separate evidence

This report remains a **partial continuation** with respect to the P337 target
matrix: Sections 2 and 4 cover the 18 best-per-run rows of the six unchanged
P313 cells for the three P337 runs only, and no cross-run pooled verdict, no
pooling across campaigns, and no completion claim for the matrix is made
here. Two scope guards follow from the evidence below:

- The statement "no qualifying warm-x2 flag" holds **only for the P337
  three-run AMD matrix** (Section 2, warm cell rows). It must **not** be
  stated globally: the separate P315 campaign on a separate Intel host does
  produce a qualifying warm x2 interval (Section 10.3), and P329 produces a
  point-only warm x2 result (Section 10.2).
- P353 vecgrow (Section 3) and P358 vecgrow (Section 10.1) are **separate
  campaigns** and are kept separate throughout; neither is merged with the
  other or with the P337 matrix.

The items below are recorded so these distinctions are preserved explicitly,
and Section 10.5 tabulates the adjacent campaigns under the requested three
classification categories.

### 10.1 P358 vecgrow — separate campaign, not merged

- **OBSERVED (config):** the existing `thp2` arm is THP `Always` at a fixed
  2 MiB minimum (`docs/perf/P358_G1_AUTO_USABLE_PREFIX.md:65`, board config).
- **OBSERVED (P358):** the P358 board directly reports the `thp2/mi` vecgrow
  rows, three runs, tabulated below with a clear category per row:

| Run | Ratio (`thp2/mi`) [95% CI] | Category | Cite |
|---|---|---|---|
| run1 | 0.9370 [0.9263; 0.9478] | flag with upper 95% interval ≤ 1.1 | `docs/perf/p358/p358_board.md:57` |
| run2 | 0.9294 [0.9118; 0.9474] | flag with upper 95% interval ≤ 1.1 | `docs/perf/p358/p358_board.md:58` |
| run3 | 0.9543 [0.9305; 0.9786] | flag with upper 95% interval ≤ 1.1 | `docs/perf/p358/p358_board.md:59` |

  All three rows fall in the category **"flag with upper 95% interval
  ≤ 1.1"** (upper CI endpoint ≤ 1.1 in each run).
- **Distinction:** P358 is a **separate campaign**. Its vecgrow rows must
  **not** be merged with the P353 vecgrow rows of Section 3, and must not be
  read as P337 matrix evidence. Runs are kept separate; no pooling.

### 10.2 P329 medium arm — separate build, point-only on the warm x2 cell

- **OBSERVED (P329):** the medium arm is identified as `medium-classes-wide`;
  `sefer-thp` = Always + 1 MiB minimum, nine paired repetitions
  (`docs/perf/p329/p329_summary.md:111-113`).
- **OBSERVED (P329):** ratio `sefer-thp / mi`, warm x2, run1 EPYC 7763 is
  `1.072 [1.011; 1.136]` (`docs/perf/p329/p329_summary.md:137`). The point is
  ≤ 1.1 but the upper CI endpoint is > 1.1, so under the Section 1 rule this
  row is **point-only**, not qualifying.
- **Distinction:** P329 uses a different build (`medium-classes-wide`) and a
  different rotation scheme (both campaigns ran nine repetitions:
  `docs/perf/p329/p329_summary.md:113`,
  `docs/perf/P337_JUDGE_ARMS_REALLOC_COPY.md:21`); it is **not** part of the
  P337 matrix.

### 10.3 P315 — separate campaign and host, not pooled with P337

- **OBSERVED (P315):** the P315 config is THP `Always` / minimum 1 MiB
  (`docs/perf/P315_THP_ADVICE_LEVER.md:3`), measured on run2 Intel Xeon
  6975P-C.
- **OBSERVED (P315):** warm x2 ratio `sefer-thp / mi` for run2 is
  `0.852 [0.808; 0.899]` (`docs/perf/P315_THP_ADVICE_LEVER.md:12`); the
  direct table confirms it (`docs/perf/P315_THP_ADVICE_LEVER.md:44-50`,
  warm cell row at `docs/perf/P315_THP_ADVICE_LEVER.md:50`).
- **Distinction:** P315 is a **separate campaign on a separate host** (Intel
  Xeon 6975P-C). The three P337 runs are AMD. P315 values must **not** be
  pooled with, or presented as, the P337 three-run AMD matrix of Section 2.

### 10.4 P337 probe instrumentation facts (source, observed)

- **OBSERVED (code):** `examples/p337_fault_probe.rs:487-515` brackets each
  entire cell phase: pre snapshots (`rusage_snapshot`/`smaps_snapshot`) are
  taken before setup (`examples/p337_fault_probe.rs:501-506`), telemetry pre
  is taken immediately before the timed phase and telemetry post immediately
  after it (`examples/p337_fault_probe.rs:507-511`).
- **OBSERVED (code):** the timed phase returns `moved` and `reloc_total`
  alongside the rusage post snapshot (`examples/p337_fault_probe.rs:510-515`).
- **OBSERVED (code):** the alloc-stats post snapshot is taken **only after**
  teardown (`examples/p337_fault_probe.rs:516-521`), i.e. the stats delta
  spans setup, timed phase, and teardown of the cell — not the timed phase
  alone.
- **OBSERVED (code):** the emitted JSON directly reports a `realloc` object
  with `moved`, `total` (= `reloc_total`), `inplace_large`,
  `inplace_small`, `fastpath_decline`, and an explicitly **null**
  `copied_bytes` field (`examples/p337_fault_probe.rs:885-886`), the values
  filled from the timed returns and reloc deltas
  (`examples/p337_fault_probe.rs:897-901`, delta helpers
  `:613-627`).
- **OBSERVED (code):** the JSON stats delta includes `large_cache_hits`
  (`examples/p337_fault_probe.rs:632-646`, field formatted at
  `examples/p337_fault_probe.rs:635` and read at
  `examples/p337_fault_probe.rs:642`).
- **Interpretation (scoped, from the above source):** the probe therefore
  reports a `moved` counter (pointer changes in the timed phase,
  `examples/p337_fault_probe.rs:764-797`), a reloc counter, and in-place/decline counter
  deltas per cell, but **no copied-byte oracle** — `copied_bytes` is
  hard-coded null (`examples/p337_fault_probe.rs:886`). This confirms the
  Section 5.1/5.5 gap framing: attribution of the residual warm gap to
  memcpy vs faults vs advice remains hypothesis. Also, because the stats
  snapshot spans setup + timed + teardown (`:516-521`), the committed
  board does not publish per-phase cache hits; the probe emits a
  cell-level aggregate only (`examples/p337_fault_probe.rs:632-646`), so
  phase attribution of cache hits is absent from the evidence base.

### 10.5 Adjacent campaigns: classification table (requested three categories)

The three requested categories, applied per row, campaigns kept separate (no
pooling of runs across campaigns or within a campaign beyond the per-run
rows):

- **"flag with upper 95% interval ≤ 1.1"** — upper CI endpoint ≤ 1.1
  (qualifying under the Section 1 rule).
- **"flag only by point estimate (interval upper > 1.1)"** — point ≤ 1.1 but
  upper CI endpoint > 1.1 (point-only).
- **"no flag"** — point > 1.1.

| Campaign | Config | Cell / run | Ratio (arm/mi) [95% CI] | Category | Cite |
|---|---|---|---|---|---|
| P358 vecgrow | THP Always, fixed 2 MiB min (`docs/perf/P358_G1_AUTO_USABLE_PREFIX.md:65`) | vecgrow, `thp2/mi`, run1 | 0.9370 [0.9263; 0.9478] | flag with upper 95% interval ≤ 1.1 | `docs/perf/p358/p358_board.md:57` |
| P358 vecgrow | (same) | vecgrow, `thp2/mi`, run2 | 0.9294 [0.9118; 0.9474] | flag with upper 95% interval ≤ 1.1 | `docs/perf/p358/p358_board.md:58` |
| P358 vecgrow | (same) | vecgrow, `thp2/mi`, run3 | 0.9543 [0.9305; 0.9786] | flag with upper 95% interval ≤ 1.1 | `docs/perf/p358/p358_board.md:59` |
| P329 medium-classes-wide | Always + 1 MiB min, 9 paired reps (`docs/perf/p329/p329_summary.md:111-113`) | warm x2, run1 EPYC 7763, `sefer-thp/mi` | 1.072 [1.011; 1.136] | flag only by point estimate (interval upper > 1.1) | `docs/perf/p329/p329_summary.md:137` |
| P315 | Always / 1 MiB min (`docs/perf/P315_THP_ADVICE_LEVER.md:3`) | warm x2, run2 Intel Xeon 6975P-C, `sefer-thp/mi` | 0.852 [0.808; 0.899] | flag with upper 95% interval ≤ 1.1 | `docs/perf/P315_THP_ADVICE_LEVER.md:12` (table `:44-50`, warm row `:50`) |

Notes:

- The P315 row is a **separate campaign on a separate Intel host**; it is
  explicitly **not** pooled with the three P337 AMD runs (which show no
  qualifying warm-x2 flag, Section 2). Consequently, the report does **not**
  claim globally that no warm-x2 flag exists: the P337 AMD matrix has none,
  while the separate P315 Intel campaign qualifies.
- P358, P329, and P315 are adjacent campaigns; none of their rows is P337
  matrix evidence, and P358 is kept separate from P353 (Section 3).

### 10.6 Task verdict: PARTIAL (continuation review)

Per the continuation review, the outcome for #310 is **PARTIAL**, not
closed as a whole on the basis of cross-campaign coverage.

- **(a) Cold x2:** an upper-bound flag exists in P337 realloc-move across
  all three runs — 0.965 [0.919; 1.013] (`docs/perf/p337/p337_board.md:57`),
  1.005 [0.973; 1.037] (`docs/perf/p337/p337_board.md:61`), 0.721
  [0.714; 0.729] (`docs/perf/p337/p337_board.md:65`).
- **(b) Cold z1m-fresh:** a flag exists under the upper bound in P337
  (runs at `docs/perf/p337/p337_board.md:40,43,47,49`, Section 2) — but it
  must be labelled **zeroed allocation, not realloc**: all z1m cells use
  `galloc_zeroed` (`examples/p337_fault_probe.rs:692-697,723-736,738-758`,
  Section 2 notes).
- **(c) Warm x2:** the P337 AMD rows have **no flag at all**
  (`docs/perf/p337/p337_board.md:91,95,99`). The separate P315 Intel
  campaign does have a qualifying flag
  (`docs/perf/P315_THP_ADVICE_LEVER.md:12`), and P329 separate
  medium-classes-wide warm x2 is point-only
  (`docs/perf/p329/p329_summary.md:137`). These campaigns cannot be
  conflated, and no universal "no warm flag" claim can be made — nor can
  their flags be pooled onto the P337 matrix.
- **(d) x1.25:** no flag in P337 (`docs/perf/p337/p337_board.md:72,76,83`),
  and these rows are a Small chain ending at 96,256 B
  (`docs/perf/p337/p337_board.md:141`, endpoint check
  `docs/perf/p337/p337_board.md:333`) — not Large-realloc target evidence.
- **Unresolved items:** the P337 AMD warm-x2 cell (no flag in any run,
  `docs/perf/p337/p337_board.md:91,95,99`); the x1.25 Small first-touch
  issue (Section 2.1); and mechanism attribution — no copied-byte oracle
  (`examples/p337_fault_probe.rs:885-886`) and no per-phase cache-hit
  attribution (Section 5.5).
- **Owner rule vs #310 scope:** the owner's existential rule says the task
  is done if a flag wins. If the owner considers one setting in one
  campaign sufficient, the P337 cold-x2 RMove result technically meets
  that existential rule. But #310's large-realloc copied workload must be
  assessed by its target cells, and the reviewed completeness criterion —
  with the warm-x2 P337 AMD cell and x1.25 Small chain still unresolved —
  leaves the task **PARTIAL pending an explicit owner decision on
  cross-campaign/target scope** (question 1, Section 8). This document does
  not override the owner.
