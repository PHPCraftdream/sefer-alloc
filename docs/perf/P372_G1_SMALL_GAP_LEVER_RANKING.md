# P372 — G1 Small-Size Gap: Lever Ranking and Prototype Plan

Status: design document (documentation-only task). No code, tests, builds, benchmarks, or
profiling were run while producing this file. All commands/checks referenced below are
CI/owner-owned and were **not** executed here.

Scope notes (owner-set):

- Huge-page levers (P353/P358 huge-page arms) are **out of scope**; P358 huge-page measurements
  are reported below for context only and **no huge-page arm is proposed**.
- `large_dense` is **out of scope**.
- P358 report artifacts (`docs/perf/p358/p358_board.md`) are **absent from this worktree**; they
  were reviewed from the supplied sibling reporting branch and are cited as an external
  report-branch source. All other citations are repo-relative `file:line` in this checkout.

## Allocator layer under test

The P320/P324B/P358 G1 judge measurements cited here use
  direct `GlobalAlloc` calls on static allocator objects via non-inlined shims;
  `#[global_allocator]` is **not** installed in that judge harness. Therefore all timing
  evidence in this document is limited to that direct-call judge path and does **not**
  establish installed-global / `Box`-drop behavior. Sources:
  `docs/perf/P320_G1_GAP_PROFILES.md`, `docs/perf/P324B_G1_JUDGE_INTEL_AND_REPEATS.md`,
  `docs/perf/P350_G1_REALLOC_MOVE_ARMS.md`; P358 from the external report branch
  (`docs/perf/p358/p358_board.md`); and `docs/perf/P345_NEGATIVE_DISCOVERY_CACHE.md:19-21`,
  which specifically documents this G1 judge path (cited for the harness description only;
  **no P345 measurements are claimed here**). No broader coverage is claimed.

Evidence labeling used throughout:

- **OBSERVED** — a number or behavior directly measured/reported in a cited document or
  visible in source in this checkout.
- **INFERRED** — a derived quantity (e.g., a savings formula or an upper-bound Ir/op figure)
  computed in a cited document from observed data; it is still an estimate, never converted to
  wall-clock time.
- **HYPOTHESIS** — a proposed causal mechanism not yet demonstrated by paired measurement.

Standing rule: **Ir (instruction counts) are never translated to nanoseconds.** Scenario time
percent is **UNKNOWN** wherever no paired timer measurement exists (P320 §4 edits are all
unmeasured; `docs/perf/P320_G1_GAP_PROFILES.md:112`).

---

## 1. Problem statement and current evidence base (OBSERVED)

The G1 gap is Sefer's small-size-path performance deficit vs mi/mimalloc on the judge
scenarios. Key measured baselines:

- Callgrind Ir/op, Sefer vs mi grow64 (all from `docs/perf/P320_G1_GAP_PROFILES.md:8-13`):
  Sefer 144.30 vs mi 102.56 Ir/op (140.7%); growmix 263.90 vs 226.01 (116.8%). These four
  figures — wild 106.7%, regrow 99.9%, phase 101.3%, grow1k 91.2% — are **Callgrind
  instruction-count ratios (total Ir as % of mi), not timed ratios**
  (`docs/perf/P320_G1_GAP_PROFILES.md:8` and the per-scenario table `:42-51`). Timed ratios
  are separate and host-dependent: raw-definition sefer/mi regrow 1.136 [1.120; 1.152],
  phase 1.166 [1.144; 1.188], grow1k 1.045 [1.036; 1.054]
  (`docs/perf/P320_G1_GAP_PROFILES.md:11`); sampler-corrected paired ratios
  (`docs/perf/P324B_G1_JUDGE_INTEL_AND_REPEATS.md:8-11`) below. P320's own wild timed
  ratio is **excluded** here because those raw ratios include the judge's
  `/proc/self/smaps` sampler time (`docs/perf/P320_G1_GAP_PROFILES.md:18`); corrected wild
  timing comes from P324B instead. Fastpath grow64 37.63 vs 36.49 Ir/op — the hot fast
  path is close; the gap lives in slow paths.
- grow64 slow-path attribution (OBSERVED, `docs/perf/P320_G1_GAP_PROFILES.md:53-77`):
  `find_segment` 12.20 Ir/op, flush 11.93 Ir/op, `try_carve` 10.48 Ir/op.
  growmix: flush 47.22 Ir/op at 761 Ir/call and 0.0621 calls/op; `try_carve` 16.59;
  find-segment 11.31. Wild `lane_second_chance` 12.93 Ir/op. Scan loop ~7.7 segments/call
  (74.8% of find Ir); growmix flush loop 8 iterations; `try_carve` 248 straightline
  instructions. **All candidate edits in P320 §4 are unmeasured** (`:112`).
- Judge paired-time ratios, corrected/sampler-corrected
  (`docs/perf/P324B_G1_JUDGE_INTEL_AND_REPEATS.md:7-11,101-130`): AMD wild 1.237–1.295,
  Intel 1.047–1.058; phase AMD 1.131–1.148, Intel 1.043–1.048; grow64 1.283, growmix 1.138,
  regrow 1.073 on Intel 6975P-C. Host dependence is strong (also
  `docs/perf/P322_G1_SEEDS_VS_MIMALLOC.md:7-13,32-57`: all 16 seeds are losses at scale 1 and
  results are host-dependent; `docs/perf/P322B_G1_SEEDS_INTEL_COVERAGE.md`).
- Memory-bound slow-path simulation (`docs/perf/P326_G1_MEMORY_BOUND_SLOW_PATHS.md:8-19,27-42`):
  AMD gaps are mostly user time; simulated misses attributed by line (scan `kind_at`
  `scan.rs:475`, bin head `:502`; flush head `alloc_core_small_magazine.rs:805`,
  `live_count` `:912`, `segment_id` `:902`; `dealloc_fast.rs:164`). These are D1/LL cache
  simulations plus a branch model — **descriptive, not causal**; time-gap parity is unknown.
- Hardware counters (`docs/perf/P327_G1_HARDWARE_COUNTERS_LOCAL.md:8-19,21-32`): one
  Tiger Lake/WSL2 host. growmix +148.4 cycles/op and +61.0 active dTLB-walk cycles/op —
  **descriptive, explicitly not a causal share** (correction at `:17-19`); source attribution:
  flush 23.45 and find 7.32 active walk cycles/op; wild +0.19 branch mispredicts/op is an
  **observed counter delta** (`:13`) — converting it to ~4 cycles/op assumes 20 cycles per
  mispredict (`:11`). The judge's own `Run::free` read of the block being freed accounts for +27.3 active-walk
  cycles/op in the source attribution (`P327:10`); this is not the flush-block prefetch result.
  Separately, flush-block prefetch (`P327:15`) is within the `ctl`/`b` noise floor in
  `growmix` and in `regrow`, `wild`, `phase`, `grow1k`, but **costs +1.8% to +2.4% in
  `grow64` on three of the four hosts (Callgrind Ir +2.1%)** (`P327:15`). P322B scale-vs-heap-size statement:
  `docs/perf/P322B_G1_SEEDS_INTEL_COVERAGE.md:10`. P327 does **not** prove a timing mechanism.
- P358 external report-branch board (`docs/perf/p358/p358_board.md:1-15,21-59,105-172`,
  external source, not in this worktree): 3 runs × 12 pairs on EPYC 7763, EPYC 9V45, Intel
  8573C. Paired ratios `b/mi`: large 0.6670 / 0.6575 / 0.5340; wild 1.2484 / 1.2266 / 0.9618;
  phase 1.1665 / 1.1140 / 1.0441. Proper scope: three host-specific runs, no pooled estimate; the
  auto/usable huge-page arms from P358 are reported there only and are **excluded** from
  lever recommendations here. Per-cell RSS guard from P358 (`:105-172`): ratio ≤ 1.10 OR
  delta ≤ 64 MiB — adopted below.
- Rejected/diagnostic context: `docs/perf/P337_JUDGE_ARMS_REALLOC_COPY.md:5-17` (not G1) and
  `docs/perf/P350_G1_REALLOC_MOVE_ARMS.md:3,11,30-46,70-75,88-90` (NULL-activation artifact;
  whether realloc actually moves is unknown; the large arm is not a clean mechanism control) —
  realloc/move is a **non-candidate** and may not be used to explain the gap.

### 1.1 Source-of-truth code sites (OBSERVED, this checkout)

- Flush path: `flush_class_internal` with the L-4 `recycled_bases` buffer and `flush_run`,
  ordering `old_head` → `write_next`/state FREE → `set_head` → `publish_nonempty` →
  `sub_live` → release/pool, `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_magazine.rs:654-739,762-924`;
  per-run `canonical_base_of` call at `alloc_core_small_magazine.rs:719-726`;
  `Node::write_next` at `alloc_core_small_magazine.rs:873`.
- Discovery/scan: `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/scan.rs:224-398,402-500`
  (discovery, directory, ingress, trust-negative, active scan, kind check; `:454-481` preserves
  the full-slot walk with the early kind check — not safe to bypass).
- **A per-class cursor already ships**: `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/class_cursor.rs:1-55,100-228`
  — validates nonempty before pop and starts the next scan after the cursor. Any "last segment
  per class" cache idea is therefore a *duplicate of an existing mechanism*, not a new lever.
- Free path: `crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs:107-222`
  (`second_chance`, `bank_chance`, `second_accept` and checks; no body write on magazine push;
  `#[cold]`/`#[inline(never)]` on `second_chance`/`bank_chance`).
- Refill/large rescue: `crates/core/sefer-registry/src/registry/heap_core/alloc/hot.rs:754-867`.
- Bank hash: `crates/core/sefer-segment/src/segment/segment_table/impl_group/hash.rs:84-96`
  (`bank_find`, read-only) vs `:47-65` (`bank_probe_arm`, mutating — not usable in flush).
- Scan integrity constraint: early `kind_at` in `linear_scan` guards the sidecar
  metadata read/drain; checking only the returned segment is too late
  (`docs/research/328_scan_integrity_options.md:5-27`, recommendation "no change"). Any
  candidate must preserve this check and routed-ingress semantics (ghost P23).

### 1.2 Ghost / invariant constraints (OBSERVED, catalog and protocol)

- Ghost protocols in `docs/verification/ghost-rules.json`: P5 route pin `:229-258`; P6
  route-pin cache `:260-279`; P7 `:282-306`; P8 `:308-330`; P10 `:359-382`; P11 active-kind
  `:385-406`; P12 depot `:409-430`; P23 ingress `:646-670`.
- Rule catalogs: `P7/sidecar-bitmap` / `P8/leaf-classes` `:1113-1132`;
  `small-sidecar/no-dense-in-prod` (narrow prohibition only) `:5033-5057`;
  `small-sidecar/uses-class-leaves` `:5060-5087`.
- P10 owner rules: `owner-drain/credit-plain` `:5317-5336`, `credit-store` `:5339-5367`,
  `issue` `:5370-5399`, `issue-one` `:5401-5429`, `retire-batch` `:5431-5459`,
  `retire` `:5461-5490`, `release-after-empty` `:5492-5513`; P12 `depot/flush-reloads-parked`
  `:3328-3351`; bind-once/owner-only also apply.
- Atomic-site counters: `counter/directory-stats` `:1453-1465` (all Small directory statics),
  `counter/per-heap` `:1468-1484`, `counter/tier1-bump` `:1495-1505`. Purely read-only edits
  need **no** atomic additions; any new diagnostic counter needs a classified scope entry and
  a test (`docs/GHOST_CHECKS_PLAN.md:30-50,111-155,182-213` — R1 ordering, R2 atomic
  inventory, R3 sequence, R4 guard, R5 sole path, R6 ghost, R9 hygiene, R10 declaration;
  catalog/fixtures must track new ordered sites).
- Correctness context: P1-box aliasing is an OPEN known defect, item 164
  (`docs/correctness-open-items/TRACKED_correctness_residuals.md:122-130`); R1-01 forbids
  direct push while a dealloc frame is live
  (`docs/research/253D_flush_run_bookkeeping.md:409-415`).

### 1.3 Prior campaign bookkeeping facts (OBSERVED, cited)

- 253D flush-run bookkeeping (`docs/research/253D_flush_run_bookkeeping.md:35-60,107-128,134-167,171-204,212-265,274-381,419-476`):
  growmix 7.967 segment groups/call, 8.058 blocks/call, 1.011 blocks/group; grow64 1 group,
  8.032 blocks/group. `recycled_bases` zero-init costs 9 Ir/call ⇒ 0.559 Ir/op growmix /
  0.560 Ir/op grow64. The `MaybeUninit` prefix is exactly write-before-read with `recycled_n`,
  but needs an unsafe init-prefix proof. Fixed call bookkeeping already 29 Ir/call;
  `live_count` is already batched once per run (no merge win). Grouping and deferred counters
  rejected/unknown; wrapper inline model ceiling 2.607 Ir/op growmix / 2.616 grow64 (estimate
  only); O2 1.297–2.16 gross Ir/op growmix with soundness risk; O3 net estimate +2.47..+3.47
  growmix, −0.12 probe-only grow64 — not recommended.
- 253C flush segment lookup (`docs/research/253C_flush_segment_lookup.md:123-160,199-209,238-267,281-300,310-345`):
  `bank_find` on flush only after own-cache miss; savings formula
  `0.29627·(25·h − C)` Ir/op with C estimated 9–13 Ir/probe; all-hit potential 3.56–4.74 Ir/op
  growmix; misses regress 2.67–3.86 Ir/op; break-even h **estimated** 36–52%; **h UNKNOWN**.
  **Label: evidence from an older campaign/tree — do not merge baselines with P320/P253D.**
  Stable pre-grouping was rejected there (40–100 Ir/flush overhead, no duplicate frequency).
  `bank_find` uses the exact stored canonical pointer; bank entries are cleared with
  `own_cache` on unregister/recycle.
- 305D (`docs/research/305D_flush_bin_live_prefetch_design.md:20-60,71-90,184-237,239-265`):
  grouping already not recommended; the color/prefetch time question is closed; P327/P300
  cache hypothesis has no time support; this worktree has complete source annotation. Do not
  propose grouping or prefetch as favorable options.
- OPEN status (`docs/perf/OPEN_ITEMS.md:145-151,162-182`): G1 gap open; carve-first NO-GO;
  P345 not promoted; blockless behavior unresolved. X5/T10 scan-hint rejection and the
  per-class hint/segment-queue triggers at `docs/perf/OPEN_ITEMS.md:1850-1905`.

### 1.4 Baseline `b/mi` per-host tables (OBSERVED, quoted verbatim; no aggregation)

These are the existing baseline sefer/mi paired time ratios (`b/mi`) for the five small
scenarios, one table per campaign, kept **separate — no pooling across campaigns or hosts**.
Every row is copied exactly from the cited source; nothing is calculated or aggregated here.

**Campaign 1 — P350 board** (`docs/perf/p350/p350_board.md:3`: paired geometric means and
two-sided 95% Student-t confidence intervals from 12 paired repetition log ratios, t=2.201).
Run hosts (`docs/perf/p350/p350_board.md:13-15`): run1 Intel Xeon 6975P-C, run2/run3 AMD EPYC
7763. Column `b/mi`:

| Scenario | Source row | run1 (Intel 6975P-C) | run2 (AMD 7763) | run3 (AMD 7763) |
|---|---|---|---|---|
| grow64 | `docs/perf/p350/p350_board.md:25-27` | 1.1874 [1.1750; 1.2000] | 1.1841 [1.1707; 1.1977] | 1.1864 [1.1691; 1.2040] |
| growmix | `docs/perf/p350/p350_board.md:41-43` | 1.1354 [1.1243; 1.1466] | 1.1788 [1.1472; 1.2112] | 1.1780 [1.1672; 1.1889] |
| regrow | `docs/perf/p350/p350_board.md:49-51` | 1.0920 [1.0758; 1.1084] | 1.1301 [1.0927; 1.1688] | 1.0960 [1.0726; 1.1200] |
| wild | `docs/perf/p350/p350_board.md:57-59` | 1.0537 [1.0205; 1.0879] | 1.2157 [1.2012; 1.2303] | 1.2267 [1.1963; 1.2579] |
| phase | `docs/perf/p350/p350_board.md:65-67` | 1.0405 [1.0158; 1.0658] | 1.0937 [1.0548; 1.1341] | 1.1313 [1.1182; 1.1446] |

**Campaign 2 — P353 slot `ctl`** (separate campaign; **not pooled with P350**). Board
`docs/perf/p353/p353_board.md:3`: 12 pairs, same Student-t method. Run hosts
(`docs/perf/p353/p353_board.md:11-13`): run1 AMD EPYC 9V74, run2/run3 AMD EPYC 7763. Column
`b/mi`:

| Scenario | Source row | run1 (EPYC 9V74) | run2 (AMD 7763) | run3 (AMD 7763) |
|---|---|---|---|---|
| grow64 | `docs/perf/p353/p353_board.md:23-25` | 1.2915 [1.2091; 1.3796] | 1.2530 [1.2375; 1.2687] | 1.2579 [1.2449; 1.2711] |
| growmix | `docs/perf/p353/p353_board.md:39-41` | 1.1624 [1.1491; 1.1759] | 1.1869 [1.1717; 1.2023] | 1.1769 [1.1653; 1.1886] |
| regrow | `docs/perf/p353/p353_board.md:47-49` | 1.1867 [1.1672; 1.2065] | 1.1261 [1.1091; 1.1434] | 1.1077 [1.0883; 1.1275] |
| wild | `docs/perf/p353/p353_board.md:55-57` | 1.2946 [1.2717; 1.3180] | 1.2527 [1.2426; 1.2629] | 1.2501 [1.2419; 1.2583] |
| phase | `docs/perf/p353/p353_board.md:63-65` | 1.1612 [1.1352; 1.1877] | 1.1601 [1.1461; 1.1742] | 1.1516 [1.1336; 1.1699] |

**Campaign 3 — P353 slot `thp`** (separate campaign; **not pooled**). These `b/mi` rows are
the baseline arm of the THP controls; the huge-page knob columns in that board are reported
there only and are **not proposed** here. Run hosts (`docs/perf/p353/p353_board.md:253-255`):
run1 AMD EPYC 9V45, run2 Intel Xeon 6975P-C, run3 Intel Xeon Platinum 8573C. Column `b/mi`:

| Scenario | Source row | run1 (EPYC 9V45) | run2 (Intel 6975P-C) | run3 (Intel Platinum 8573C) |
|---|---|---|---|---|
| grow64 | `docs/perf/p353/p353_board.md:265-267` | 1.2855 [1.2615; 1.3101] | 1.3090 [1.2899; 1.3284] | 1.2489 [1.2327; 1.2653] |
| growmix | `docs/perf/p353/p353_board.md:281-283` | 1.2529 [1.2385; 1.2675] | 1.1337 [1.1209; 1.1466] | 1.0783 [1.0654; 1.0914] |
| regrow | `docs/perf/p353/p353_board.md:289-291` | 1.2810 [1.2457; 1.3174] | 1.0958 [1.0825; 1.1093] | 1.0780 [1.0481; 1.1087] |
| wild | `docs/perf/p353/p353_board.md:297-299` | 1.2815 [1.2330; 1.3319] | 1.0192 [1.0106; 1.0279] | 1.0434 [1.0287; 1.0584] |
| phase | `docs/perf/p353/p353_board.md:305-307` | 1.1262 [1.1015; 1.1515] | 1.0544 [1.0464; 1.0624] | 1.0732 [1.0574; 1.0891] |

**Non-pooling note.** P324B is **not the same statistic or campaign**: it uses 16 seeds × 6
paired repetitions per seed with seed-cluster analysis
(`docs/perf/P324B_G1_JUDGE_INTEL_AND_REPEATS.md:3`); its results remain evidence but stay
**separate** from the P350/P353 tables above. **Selection rule:** the `b/mi` baselines used
in this document are the P353 slot `ctl` and slot `thp` tables and the P350 board table,
each with the exact per-row citations above; the P350 board uses run1 Intel 6975P-C and
runs 2–3 AMD 7763. **No `b/mi` row is interpreted as an across-host pooled figure.**

---

## 2. Ranked lever overview

Ranks are for *investigation priority*, not expected time win; scenario time % is UNKNOWN for
every unmeasured candidate. "Ir/op ceiling" means the whole-function Ir/op attributed in P320
(removing it entirely is the theoretical max saving) — INFERRED from OBSERVED Callgrind data.

| # | Lever | Type | Best evidence (Ir/op) | Time % | Risk | Rank / verdict |
|---|-------|------|----------------------|--------|------|----------------|
| 1 | Flush-only read-only `bank_find` after own-cache miss | conditional micro-opt | est. +3.56..4.74 all-hit growmix; −2.67..−3.86 on miss (253C, older tree, INFERRED) | UNKNOWN | read-only, low; data-gated on h | **High** — prototype only if measured h exceeds the break-even (h > 52% if relying on the old estimated band; §3.1) |
| 2 | `MaybeUninit` for `recycled_bases` prefix | exact codegen | ceiling 0.559 growmix / 0.560 grow64 Ir/op (253D, OBSERVED-derived) | UNKNOWN | very low | **High** — lowest-risk prototype |
| 3 | Wild/phase second-chance simplification (no block body) | exploratory | 12.93 Ir/op whole-function ceiling (P320); +0.19 mispredicts/op (P327, non-causal, `P327:11`) | UNKNOWN | medium; mechanism unproven | **Medium-low — NO-GO for behavior; lane-activation diagnostic first (§3.3) |
| 4 | Discovery-loop optimization (keep early kind check) | research/diagnostic | 12.20 grow64 / 11.31 growmix Ir/op ceiling (P320) | UNKNOWN | high (cache/hint levers rejected) | Low — NO-GO for behavior; visit-profile diagnostic only (§3.4) |
| 5 | `try_carve_batch` cold setup / codegen simplification (not carve-first) | codegen | 10.48 grow64 / 16.59 growmix Ir/op ceiling (P320) | UNKNOWN | medium (P8/P10 leaf-promotion edges) | Low-medium — NO-GO until p375-style Ir attribution finds a removable block (§3.5) |
| 6 | `#[inline]`/`#[cold]` boundary tuning from disassembly | codegen | wrapper-inline model 2.607/2.616 Ir/op (253D estimate); P254: keep large body outlined | UNKNOWN | layout/host-sensitive | NO-GO as change; keep boundaries |
| 7 | Grouping blocks by segment (stable reordering within a blocks slice) | closed negative | mean run 1.011 blocks/group; grow64 1 group; estimated pass cost 40–100 Ir/flush — **model estimate, not a measured A/B; no implementation timing A/B exists** (253C, `253C:199-209,281-300`) | estimated negative net (modeled overhead) | — | **REJECTED** |
| 8 | Software prefetch (headers P325; flush blocks P327) | closed negative | P327 `:15`: within noise in growmix/regrow/wild/phase/grow1k; grow64 **+1.8%..+2.4% on 3 of 4 hosts**, Callgrind Ir +2.1% | no benefit; grow64 regressions | — | **REJECTED** |

Also explicitly rejected (do not re-propose): carve-first growth
(`docs/perf/P336_CARVE_FIRST_PROTOTYPE.md:9-14,35-40,50-52` — wild RSS 1.724–1.726 and time
1.030–1.082 regressions, `Ok(0)/Err` bug); direct/no-magazine own-thread free
(`docs/perf/P335_DIRECT_FREE_NO_GO.md:9-15` — grow64 2–3% but wild 1.281–1.285, phase
1.193–1.219, touches block body, P1-box aliasing); negative discovery cache
(`docs/perf/P345_NEGATIVE_DISCOVERY_CACHE.md:9-17` — RSS unresolved at 3 decimals, gain host
dependent, CI includes 1 in 16/21 runs, no invalidation proof); huge pages (out of scope);
realloc/move (P337/P350, non-candidate); first-time per-class cursor addition (B4 cursor
already ships, §1.1); scan-hint/segment-queue X5/T10 (`docs/perf/OPEN_ITEMS.md:1850-1905`);
prefetch-header (P325 NO-GO); 253D O2/O3 wrappers (soundness risk / negative net).

---

## 3. Per-candidate detail

### 3.1 Candidate 1 — Flush-only read-only `bank_find` after own-cache miss (RANK: high, data-gated)

**Mechanism.** In `flush_run`, each run currently resolves the bank via `canonical_base_of`
per run (`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_magazine.rs:719-726`).
Proposal: after the existing own-cache lookup misses, call the read-only
`bank_find` (`crates/core/sefer-segment/src/segment/segment_table/impl_group/hash.rs:84-96`)
before falling back to the full canonicalization path. **No mutation**: `bank_probe_arm`
(`hash.rs:47-65`) is excluded. Correctness anchor: `bank_find` returns the exact stored
canonical pointer and bank entries are cleared with `own_cache` on unregister/recycle
(`docs/research/253C_flush_segment_lookup.md:310-345`), so read-only reuse cannot return a
stale bank.

**Evidence.** INFERRED (older 253C campaign/tree — do not merge baselines): savings formula
`0.29627·(25·h − C)` Ir/op, C ≈ 9–13 Ir/probe (**estimate**, not a confirmed sharp gate);
all-hit +3.56..4.74 Ir/op growmix; miss
regression −2.67..−3.86 Ir/op; break-even h **estimated** 36–52% (`docs/research/253C_flush_segment_lookup.md:123-160,199-209,238-267,281-300`).
**h (hit rate) is UNKNOWN** and is the gating datum. growmix makes 0.0621 flush calls/op with
761 Ir/call (P320), so flush is where the multiplier lives. Scenario time %: **UNKNOWN**.

**Ghost/atomics.** Read-only in production ⇒ no atomic-site additions. The required hit/miss
diagnostic must be **benchmark/bench-internals only**, not a production counter; if it is
implemented as a counter anywhere, it needs a classified scope under
`counter/directory-stats` / `counter/per-heap` conventions (`ghost-rules.json:1453-1484`) and
an R2 inventory + test per `docs/GHOST_CHECKS_PLAN.md:111-155`. Prefer measuring h inside the
bench harness diagnostics to avoid any catalog change.

**Diagnostic handoff — exact instrumentation point (`canonical_base_of` vs
`canonical_base_of_mut`).** The flush path currently calls the **immutable**
`self.table.canonical_base_of(candidate)`
(`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_magazine.rs:719`);
`SegmentTable::canonical_base_of` takes `&self`
(`crates/core/sefer-segment/src/segment/segment_table/impl_group/segment_table_impl.rs:826`).
Therefore **read-only-branch diagnostic counters inside that `SegmentTable` `&self` function
cannot directly mutate shared state** — this document does **not** claim the current function
accepts `&mut`. The existing hit/miss counters (`CONTAINS_BASE_TIER1_HITS`/`MISSES`)
originate in the **mutable** `canonical_base_of_mut`
(`segment_table_impl.rs:749-787`), and the current G1 judge output only aggregates them
(`examples/g1_wild_judge/enabled.rs:765-772`); **neither directly attributes the flush
candidate**. Options for the flush-specific h/cost oracle: an external bench harness;
bench-internals snapshot counters behind a **dedicated mutable diagnostic wrapper**; or a
**diagnostic cloned-counter side** (cloned table/counter state) — any counter state written
by the `&self` path must be external snapshot or clone, not in-place mutation.
Proposed counters: flush lookup invocations; memo hits; own-cache hits after memo miss;
both-tier misses; bank probes and bank hits; hash fallback; hash probe steps (proposed).
All diagnostic timing is **unpaired and excluded from the timed cohort**. The
candidate-specific **displaced hash cost** is measured by a diagnostic-on-same-key forced
`hash_find` on every recorded bank hit through the `&self` path, with Callgrind per-site
Ir on identical keys; it is **not added into the timed run**. The **h > 52%** figure is only
a rough pre-screen from the old 253C model — not a confirmed threshold; measurements and
comparisons stay **unpooled** (per-host rows only).

**Risk / memory.** No unsafe, no body access, no allocation-shape change; RSS change expected
zero (guard still applies: ≤ +10% OR ≤ +64 MiB per cell). Worst risk is a small grow64 time
regression on low-h workloads — preregistered no-regression check below.

**Effort (rough estimate only, not a measurement).** ~30–80 LOC across
`alloc_core_small_magazine.rs` (miss-branch call) and a thin cross-crate wrapper facade near
`crates/core/sefer-segment/src/segment/segment_table/impl_group/hash.rs`; cfg
`p372_flush_bank_find`, disabled by default. Tests: new `tests/p372_flush_bank_find.rs`;
existing `tests/regression_batch_flush.rs` (L-4 cases) must stay green.

**First-prototype measurement handoff — exact lookup sites and counters (candidate 1).**
The flush-side lookup to instrument is `SegmentTable::canonical_base_of(&self, base)` at
`crates/core/sefer-segment/src/segment/segment_table/impl_group/segment_table_impl.rs:826-839`
(verified in this checkout): the memo check is at `:830-832`, the `own_cache` check at
`:833-837`, and the `hash_find` fallback at `:838`. Counters to record at exactly those
points, per flush bank attempt: flush canonical lookup invocations; memo hits;
`own_cache` hits after a memo miss; both-tier misses; and on each flush bank attempt, bank
probes/hits and hash-fallback invocations. **Important negative scoping:** the existing
`CONTAINS_BASE_TIER1_HITS/MISSES` counters come from the *mutating*
`canonical_base_of_mut` (`segment_table_impl.rs:749-787`) and do **NOT** measure this
read-only flush `canonical_base_of`; likewise the existing judge fields at
`examples/g1_wild_judge/enabled.rs:765-772` (`lane_second_chance`, `tier1_hits`,
`tier1_misses`) are unrelated aggregates — neither can be reused as the candidate-1 h
oracle. For the candidate-specific displaced hash cost **on the same bank hits**: a
diagnostic-only branch may, on each bank hit, additionally invoke the actual `hash_find`
on that exact same key (confirming the returned canonical pointer matches) and use
Callgrind self-Ir/call-count or probe-step diagnostics to quantify only those exact hit
keys; this double-work diagnostic is **never a timed arm**. Proposed bench-internals
counter names (labels, **not existing counters**): `P372_FLUSH_LOOKUPS`,
`P372_MEMO_HITS`, `P372_OWN_CACHE_HITS`, `P372_TIER1_DOUBLE_MISSES`, `P372_BANK_PROBES`,
`P372_BANK_HITS`, `P372_HASH_FALLBACKS`, `P372_HASH_PROBE_STEPS`. They live in the
diagnostic build only; if implemented as statics they must be cataloged under
`counter/statics` (`ghost-rules.json:1436-1450`) or the `counter/tier1-bump` scope
(`:1495-1505`), with R2 inventory/test/fixture entries as needed
(`docs/GHOST_CHECKS_PLAN.md:111-155`). The external paired `b/x/ctl/mi` behavior-arm
protocol (§6.2) stays unchanged: `b` and `ctl` are identical cfg-absent builds and `x` is
the only cfg-enabled slot. The P253C "h > 52%" figure remains an **old model
orientation** (`docs/research/253C_flush_segment_lookup.md:123-160`), not a validated
threshold; the measured h and measured break-even replace it.

**GO/NO-GO.** GO for a *measurement-first* prototype only: step 1 is an instrumentation arm
reporting h **and the actual candidate-specific `bank_find`/probe call cost** in growmix (the
253C C = 9–13 Ir/probe is an estimate from an older tree, not a confirmed sharp gate).
Step 2 (behavioral cfg) proceeds only if the measured h clears the measured break-even; if
relying on the old estimated 36–52% band, require **h > 52%** to clear the worst end of the
band — alternatively report the conditional break-even range explicitly, with **no
behavioral GO on an uncertain crossing**. Otherwise NO-GO without further work.

### 3.2 Candidate 2 — `MaybeUninit` for the `recycled_bases` prefix (RANK: high)

**Mechanism.** `recycled_bases` (L-4) is zero-initialized on entry and the prefix
`0..recycled_n` is written before any read within the same flush call
(`alloc_core_small_magazine.rs:654-739`; 253D analysis `docs/research/253D_flush_run_bookkeeping.md:107-128`).
Switching the buffer to `MaybeUninit` and tracking validity with `recycled_n` removes the
zero-init: **9 Ir/call ⇒ 0.559 Ir/op growmix / 0.560 Ir/op grow64** (OBSERVED-derived,
253D `:35-60,107-128`).

**Ghost/invariant constraints (must be explicitly preserved).** The relevant P10 owner rules
remain tied to their existing sites: `owner-drain/credit-retire-batch`
(`docs/verification/ghost-rules.json:5431-5459`) is the `sub_live` rule allowed in
`flush_run` — `flush_run` uses this batched rule and fires `sub_live(accepted_count)` once
after `set_head`, with the retire-credit-batch invariant holding **exactly once per run**;
`owner-drain/credit-retire` (`ghost-rules.json:5461-5490`) is the `SegmentMeta::dec_live`
rule allowed only in `AllocCore::dealloc_small` or `reclaim_sidecar_record` (not in
`flush_run`) and is unchanged at those other local-free/reclaim sites. The init-buffer
change to `recycled_bases`
does not move these call sites or their order (they stay at the same points in
`flush_class_internal`/`flush_run`, `alloc_core_small_magazine.rs:654-924`). R1-01 — no
direct push while a dealloc frame is live (`docs/research/253D_flush_run_bookkeeping.md:409-415`)
— stays unchanged; the buffer type change does not touch any push path. No atomic-site or
rule-catalog change is expected.

**Evidence limits.** This is an exact Ir figure, not a time estimate; scenario time % is
**UNKNOWN** and the saving is far below the measured gap (grow64 140.7% Ir/op ratio), so it
**cannot close the gap alone** — it is the best low-risk, exactly-specified codegen target.

**Unsafe/memory risk.** Requires an unsafe init-prefix proof (write-before-read within the
call, prefix bounded by `recycled_n`) — the proof obligation 253D explicitly flags. No RSS
change expected (same buffer); guard still applies. R1-01 unchanged (no push while dealloc
frame live, `253D:409-415`).

**Effort (rough).** ~20–60 LOC, single file `alloc_core_small_magazine.rs`, cfg
`p372_recycled_bases_maybe_uninit`, disabled by default. Tests: new
`tests/p372_recycled_bases_prefix.rs` (init-prefix proof + prefix-bound cases); existing L-4
coverage in `tests/regression_batch_flush.rs`; `tests/heap_core_depot.rs` as applicable.
Verification requirement: confirm in Callgrind/objdump **artifacts** (owner-run) that the
zero-init is actually eliminated (Ir/op move, not just source-level belief).

**GO/NO-GO.** GO as low-risk prototype; promote only with the artifact-confirmed Ir reduction,
zero RSS delta, and green L-4 tests. It is not expected to move paired time outside noise.

### 3.3 Candidate 3 — Wild/phase second-chance path simplification, no block-body access (RANK: medium-low, NO-GO for behavior until the activation diagnostic)

**Concrete proposed source change: none.** NO SPECIFIC removable exact source sequence has been
found in the lane sources; therefore the verdict is **NO-GO for any behavioral change until the
diagnostic below has run**. What exists today is only a mechanism hypothesis and whole-function
Ir ceilings — not a removable segment.

**Per-scenario Ir evidence (OBSERVED, P320):** `wild` `lane_second_chance` 12.93 Ir/op
(`docs/perf/P320_G1_GAP_PROFILES.md:67`); the same function in `growmix` costs 11.30 Ir/op
(`:59`) and in `regrow` 4.62 Ir/op (`:63`); in `phase` it is only 0.22 Ir/op
(`docs/perf/P320_G1_GAP_PROFILES.md:71` — the `phase / sefer` source row). The scenario total-Ir
ratios are INFERRED aggregates: `phase` total Ir is ~101.3% of mi (`P320:50`) — the
instructions do not explain phase's time gap. P320 `:11` attributes `regrow`/`phase`/`wild`
time to faults and layout (minor-fault medians there, `P320:11`), and
`docs/perf/P326_G1_MEMORY_BOUND_SLOW_PATHS.md:8,29` correct this: the AMD mismatch is
**mostly user time**, not fault time, and "the time gap at instruction parity has no
confirmed cause" (`P326:29`). Consequently:

- **`phase`** has a 0.22 Ir/op function, no Ir limitation, and a time gap that P320 attributes to
  the page-fault and memory-layout regime while P326 leaves the cause unconfirmed — it is **not** a
  likely beneficiary of this lever absent a separate concrete mechanism.
- **`regrow`** is likewise not instruction-limited (total Ir −0.22, ratio 99.9% of mi,
  `P320:48`; function rows flush 12.35, find 12.25, carve 11.12 Ir/op at `P320:63`); timed
  regrow sefer/mi ratios vary **1.08–1.28 across the specified host evidence**
  (`docs/perf/P320_G1_GAP_PROFILES.md:11` raw 1.136 [1.120; 1.152]; P324B
  `docs/perf/P324B_G1_JUDGE_INTEL_AND_REPEATS.md:11` 1.073 [1.068; 1.079] Intel 6975P-C;
  P350/P353 `b/mi` rows in §1.4). Removing instructions is **not time recovery** here: the
  scenario is not instruction-limited, and the page-placement/TLB/fault cost candidates are not
  identified by instruction counts (`P320:11`; corrected toward user time by
  `P326:8`, cause still unconfirmed `P326:29`). Scenario time % for a lane edit: **UNKNOWN**.

**Mechanism status (HYPOTHESIS).** Wild/phase gaps may involve the free-side second-chance /
magazine lanes (`second_chance`/`bank_chance` in
`crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs:107-222`, already
`#[cold]`/`#[inline(never)]`; refill-side counterpart
`crates/core/sefer-registry/src/registry/heap_core/alloc/hot.rs:754-867`). Any change must be
without block-body access — body-touching variants are forbidden (P335 NO-GO, preserved; P1-box
item 164 OPEN). P327's wild +0.19 branch-mispredicts/op is observational, single-host, not
causal (`docs/perf/P327_G1_HARDWARE_COUNTERS_LOCAL.md:11`). WILD2's second-chance path already
ships; this is a review candidate, not a fresh proposal.

**Required diagnostic (gates any behavior).** The current judge oracle is **insufficient**:
`examples/g1_wild_judge/enabled.rs:765-772` exposes only aggregates (`lane_second_chance`
activation count, Tier1 hits/misses) — it cannot partition the two cache tiers (memo vs
own_cache) or quantify bank hits. The diagnostic must record, per scenario, the chain
**lane memo-miss → own_cache miss → bank hit/miss → accept/reject** activations **plus Ir at
the exact sites**. Production lane code itself stays without body writes.

**Ghost / atomic-site catalog (only if bench-internals counters are added):** classify new
sites under `counter/per-heap` (`docs/verification/ghost-rules.json:1468-1484`) /
`counter/tier1-bump` (`:1495-1505`) / `counter/statics` (`:1436-`) with atomic-inventory (R2)
tests per `docs/GHOST_CHECKS_PLAN.md:111-155`.

**Protocols touched if behavior ever changes:** P5 route-pin / P6 route-pin cache
(`ghost-rules.json:229-279`) only if routing/pin touch is changed; P23 ingress
(`:646-670`, `P23/ingress :1085-`) if the fallback's remote publication/take/arm/drain is
altered; P10 owner credits (`owner-drain/credit-*`, `:5317-5513`) if an accepted
magazine/freelist/live-credit transition changes.

**Tests (named for any behavioral follow-on; this task does not run them):** new
`tests/p372_lane_activation_oracle.rs` (diagnostic); existing
`tests/wild2_lane_second_chance.rs` and `tests/r6_t33_t05_own_free_kind_and_class.rs` (both
verified present in this checkout); `tests/loom_g1_ingress_exact.rs` and
`tests/loom_terminal_owner_drain.rs` if a protocol site is touched.

**GO/NO-GO.** The **diagnostic arm itself is non-gating** (no acceptance ratio applies to it).
A later behavioral prototype GOes only if, on at least the AMD+Intel target hosts, the target
`wild` `x/b` 95% CI is **wholly < 1**, `ctl/b` CI contains 1, per target cell `x/mi` 95% upper
bound ≤ 1.10, and the other small scenarios show no regression beyond control noise. The
**P335 direct-free NO-GO stays preserved** (no body writes, no direct free).

### 3.4 Candidate 4 — Discovery-loop optimization, preserving early kind validation (RANK: low, NO-GO for behavior until the visit-profile diagnostic)

**Concrete proposed source change: none source-supported.** NO-GO behavioral until a diagnostic
determines **which phase of the loop consumes the irreducible work**.

**Required diagnostic counters / histogram (bench-internals; per call):** active slots
visited; kind rejects (an integrity invariant — must **never** be suppressed); bin-empty
visits; sidecar drains and their outcomes; directory candidate hits/misses; ingress
`process_ingress` activations. Needed scenarios: **grow64, growmix, regrow**.
Source paths: `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/scan.rs:224-398,402-500`;
cursor (current, already ships):
`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/class_cursor.rs`.
Do **not** pitch: a new cursor, a negative cache, carve-first, prefetch, or skipping the
integrity check — all are existing/rejected mechanisms (§1.1, §2).

**Evidence & why rank is low.** The cheap accelerators are all closed: software prefetch
NO-GO (P325 header, P327 flush-block, `305D:71-90,184-237`), negative cache NO-GO
(P345), carve-first NO-GO (P336), scan-hint/segment-queue X5/T10 rejected
(`OPEN_ITEMS.md:1850-1905`), and the per-class cursor **already ships**
(`find_segment/class_cursor.rs:1-55,100-228`). Ir/op ceilings only: 12.20 grow64 /
11.31 growmix (P320). **No candidate-specific time percent is known.**

**Tests:** new `tests/p372_discovery_visit_profile.rs` (diagnostic only); if a behavioral
change ever follows, the `tests/segment_directory_a5*` tests apply **only under the actual
verified names** `tests/segment_directory_a5.rs`, `tests/segment_directory_a5_miri.rs`,
`tests/segment_directory_a5_proptest.rs` (glob-verified in this checkout); conditionally as
relevant: `tests/g1_ingress_remote_free_reuse.rs`, `tests/loom_g1_ingress_exact.rs`,
`tests/loom_sidecar_bitmap_actual.rs`, `tests/loom_terminal_owner_drain.rs`,
`tests/loom_active_kind_index.rs`. This task does not run any of them.

**Atomic scopes / ghost rules:** the diagnostic adds bench-internals atomic count sites under
`counter/directory-stats` (`ghost-rules.json:1453-1465`), `counter/statics` (`:1436-`), plus
catalog fixtures; a later behavior change touches P23 ingress/check-seqcst/notify-cas/
arm-release/arm-fence/summary per the P23 ghost rules and the ingress-exact test file IDs;
P7/sidecar-bitmap (`:282-306`), P10 owner-drain credit retire/release (`:5461-5513`), and
P11 active-kind rules (`:385-406`) apply **only if drain/scan ordering changes**. The
candidate does not change writes/data, so no production atomics are added; if code is ever
written, the exact atomic-inventory site changes must be re-checked (R2/R3,
`docs/GHOST_CHECKS_PLAN.md:182-213`).

**GO/NO-GO.** The diagnostic GO is **not** a numerical threshold (no threshold is invented
here): GO to **design** if visits/drains are demonstrated and the eligible fraction is
identified and a candidate proves safe; a later behavioral arm requires the exact paired
`x/b` CI **entirely < 1** in the targeted growth cells (grow64/growmix/regrow), no-worse
results in the other small cells, clean `ctl/b`, and `x/mi` 95% upper ≤ 1.10 — otherwise
NO-GO.

### 3.5 Candidate 5 — `try_carve_batch` cold setup / codegen simplification, **not** carve-first (RANK: low-medium, NO-GO until p375-style attribution)

**Concrete proposed source change: none.** No concrete source block removable has been found;
**NO-GO until a p375-style Callgrind run plus function-scoped disassembly / Ir attribution**
identifies a removable cold setup section in `AllocCore::try_carve_batch` (defined at
`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/alloc_core_small_impl.rs:831`
— verified in this checkout) **vs** the promotion helpers. Carve-first is **not** re-proposed
(P336 NO-GO).

**Evidence.** Only the Ir/op ceilings (10.48 grow64 / 16.59 growmix, P320) and the
248-instruction straightline figure (OBSERVED). **No candidate-specific time percent is
known**; scenario time % is **UNKNOWN**.

**Tests:** new `tests/p372_carve_batch_oracle.rs` — only **after** a removable section is
found; existing `tests/r11_ph3a_magazine_refill_partial.rs` (partial-prepare oracle); if the
sidecar P8 path is used, the proper sidecar P8 tests `tests/loom_sidecar_bitmap_actual.rs`
and `tests/class_leaves_publication_miri.rs` (both verified present).

**Atomic / ghost effect:** carving issues owner credits ⇒ P10 `owner-drain/credit-issue`
(`ghost-rules.json:5370-5399`) and `credit-issue-one` (`:5401-5429`) — together
`ghost-rules.json:5370-5429`; leaf promotion/publication ⇒ P8 / `P8/leaf-classes`
rule catalog at `ghost-rules.json:1123-1132` (§1.2), including the class-leaves
**init-before-publish** and **publish-before-presence** rules (exact generated rule ids to
be read from `docs/verification/ghost-rules.json` when the change is specified); the partial-prepare outcome distinctions must be
preserved (`tests/r11_ph3a_magazine_refill_partial.rs`). If the change is only an instruction
reorder preserving all ordered sites, no new atomic is needed; if any ordered operation is
moved, the R2/R3 exact catalog (`docs/verification/ghost-rules.json`,
`docs/GHOST_CHECKS_PLAN.md:182-213`) must be updated first.

**GO/NO-GO.** A paired criterion applies only on a **later prototype**: `x/b` 95% CI
entirely < 1 in the affected grow64/growmix cells, `ctl/b` CI includes 1, no regression in
any small scenario, and `x/mi` 95% upper bound ≤ 1.10; otherwise NO-GO.

### 3.6 Candidate 6 — `#[inline]`/`#[cold]` boundary tuning (RANK: NO-GO as a change)

**Mechanism.** Hypothesis that layout/outline choices on the flush/free boundary cost Ir.
253D's wrapper inline model gives at most 2.607 Ir/op growmix / 2.616 grow64 (estimate only,
`253D:212-265`). Prior codegen guidance (P254) says keep large bodies outlined and preserve
current cold boundaries (`docs/research/254_inline_codegen_audit.md:533-550`, subsection
"(c) Ranked inline candidates": the ranked rows repeatedly choose "keep outlined" / "no
inline change supported" for large hot bodies); WILD2 layout effects are host-sensitive
with no time attribution.

**Files / functions that would be touched if ever attempted:** the `#[cold]`/`#[inline(never)]`
annotations on `second_chance`/`bank_chance` in
`crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs:107-222`, the
`flush_class_internal`/`flush_run` wrappers in `alloc_core_small_magazine.rs:654-924`, and
the refill wrapper in `crates/core/sefer-registry/src/registry/heap_core/alloc/hot.rs:754-867`.

**Invariant / ghost / atomic-site effect:** none intended — an annotation-only change adds
**no ordered site and no rule**; the P5–P12, P23 protocols are all unaffected. Only if a
future change actually moved a call boundary across an ordered atomic site would a catalog
re-evaluation be required per `docs/GHOST_CHECKS_PLAN.md:182-213` (R1 ordering, R2 atomic
inventory, R3 sequence) — which is why the gate below requires disassembly evidence first.

**Risk:** body/unsafe — none (no body or unsafe changes); RSS guard — applies formally
(≤ +10% OR ≤ +64 MiB per cell) but zero RSS change expected.

**Prototype LOC / tests:** **no prototype recommended, no tests planned.** If a future
per-host disassembly study ever justified it, it would be a small annotation-only diff
(< 20 LOC) plus a full paired rerun — not scheduled in this plan.

**Evidence.** Estimate only; layout effects do not reproduce reliably across hosts.
**Decision/gate: NO-GO** — keep current `#[cold]`/`#[inline(never)]` boundaries
(`dealloc_fast.rs:107-222`). Gate to reopen: per-host disassembly artifact showing a
concrete removable outline cost reproduced on ≥ 2 hosts.

### 3.7 Candidate 7 — REJECTED: grouping blocks by segment / stable block reordering

**Files / functions it would have touched:** `flush_class_internal`/`flush_run` grouping
loop in `alloc_core_small_magazine.rs:654-924` (a pre-pass over the run list to stably
group **blocks by segment base** within a single `blocks` slice before flushing —
`305D_flush_bin_live_prefetch_design.md:207-237`; not "same-bank runs").

**Invariant / ghost / atomic-site effect (had it been pursued):** 305D §5.г states that
within-slice grouping **does not change the ghost/counter inventory** (no new atomic or
ordering sites); what must be preserved is the **stable per-segment order** — magazine LIFO
free-list semantics and half-flush compaction order — and the **L-4 `recycled_bases`
skip/recycled-base semantics** for any merged run (`305D:218-224`). P10 credit retirement
remains **once per run** and is unaffected (`305D:248-249`). No P23 ordering change is
claimed: no evidence exists that routed-ingress observation order would differ.

**Risk:** touches the flush body (not `unsafe`, but a correctness-heavy region); RSS guard
n/a (no allocation change); modeled overhead only: **estimated** pass cost 40–100 Ir/flush
(a 253C model/estimate, not a measured A/B runtime result; no implementation timing A/B
exists).

**Prototype LOC / tests:** **no prototype recommended; no tests planned** (rejected; only
re-open criteria are the 305D §5.г preconditions). The 40–100 Ir/flush pass cost is a
253C **model estimate**, not a measured A/B runtime result; no timing A/B of an implemented
grouping pass exists. 253C modeled the pass cost; no implementation timing A/B exists
(253D gives run-group bookkeeping).

**Evidence / decision:** mean run length 1.011 blocks/group in growmix; grow64 has a single
group per call (`253D:35-60`); a grouping pass costs 40–100 Ir/flush (253C model **estimate**, not a measured A/B; no
implementation timing A/B exists) with no empirical
duplicate frequency (`253C:281-300`); 305D closed the grouping/prefetch time question
(`docs/research/305D_flush_bin_live_prefetch_design.md:20-60`). **Decision: REJECTED — no
gate; do not re-propose.**

### 3.8 Candidate 8 — REJECTED: software prefetch

**Files / functions it would have touched:** header prefetch — the discovery/scan loop in
`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/scan.rs:224-500`
(P325); flush-block prefetch — the run-flush loop in `alloc_core_small_magazine.rs:654-924`
(P327 judge-side).

**Invariant / ghost / atomic-site effect (had it been pursued):** prefetch instructions
alone touch no invariant, ghost protocol, or atomic site (pure hints, no ordering change);
a header-prefetch variant that reordered the `kind_at` check against the sidecar metadata
read would have violated the §1.1 scan-integrity constraint
(`docs/research/328_scan_integrity_options.md:5-27`) — that reorder was the rejected part.

**Risk:** mechanism (P325 scan-header variant): no new atomic/protocol sites, but the P325
patch carried an **unsafe, architecture-specific prefetch wrapper**
(`docs/perf/P325_SCAN_HINTS_NO_GO.md:12-15`: one `#[allow(unsafe_code)]` function issuing
`prefetcht0` on x86_64 and nothing elsewhere); RSS expected unchanged. Measured outcome:
no time effect (realized risk, not residual). **No candidate proposed.**

**Prototype LOC / tests:** **no prototype recommended; no tests planned.** Both variants
were already prototyped and measured in P325/P327.

**Evidence / decision:** header prefetch: P325 NO-GO. Flush-block prefetch: per
`docs/perf/P327_G1_HARDWARE_COUNTERS_LOCAL.md:15`, the patched/base ratio is within the
noise floor `ctl`/`b` in `growmix` (1.0168, 0.9966, 0.9955, 1.0029) and in `regrow`,
`wild`, `phase`, `grow1k`, but `grow64` **costs +1.8% to +2.4% on three of the four
hosts** (AMD EPYC 9V74, AMD EPYC 7763, and Intel Xeon 6975P-C twice; Callgrind Ir
+2.1%) (`P327:15`); the per-host intervals are in `docs/perf/p327/flush_prefetch/p327_fp_tables.md:22,33,44`,
where three `grow64` intervals are wholly above 1. The only observed walk-cycle attribution, +27.3 active-walk cycles/op,
belongs to the judge's own `Run::free`, P327:10;
P327/P300 cache hypothesis has no time support (`305D:184-237`). **Decision: REJECTED —
no gate; do not re-propose.**

---

## 4. Gap-coverage quantitative check — can ranked levers close the gap? (OBSERVED arithmetic; no additivity claims)

The measured P320 Ir/op gaps are **+41.74 grow64** and **+37.89 growmix**
(`docs/perf/P320_G1_GAP_PROFILES.md:46-47`; headline figures also at `P320:8`). This
section asks whether the ranked candidates could plausibly cover those gaps. It
deliberately keeps two views separate and makes **no additive combination across
functions or campaigns**.

**View 1 — grow64 gross whole-function budget.** The three full-function caps — find
12.20 + flush 11.93 + carve 10.48 = **34.61 Ir/op** — come from
`P320:9,55`; 34.61 is **below +41.74** by arithmetic. This counterfactual is
*whole functions removed*, not expected savings: the full flush cap already overlaps the
253D `MaybeUninit` 0.560 Ir/op and the flush bank slot, so neither may be added on top.
Additionally, P253C reports the grow64 hash-region count is **zero** (memo hits only,
`docs/research/253C_flush_segment_lookup.md:121`), so a flush-side bank probe has **no
supported positive grow64 credit** — an unnecessary probe there could regress (the 253C
miss-regression estimate −2.67..−3.86 Ir/op growmix).

**View 2 — growmix gross whole-function budget.** Full function `flush` 47.22 plus find
11.31 plus carve 16.59 (`P320:59`) totals **75.12 Ir/op**, nominally above +37.89
(`P320:47,59`) — but this is a **gross whole-function elimination budget, not an
executable improvement**. `lane_second_chance` is additionally 11.30 Ir/op (`P320:59`),
but candidate 3 has **NO concrete removable segment** and cannot count that as removable.
Candidate 1 (bank) and candidate 2 (`MaybeUninit` init) are *inside* the 47.22 flush
function; the old campaign's bank all-hit 3.56–4.74 (253C) and 253D's MaybeUninit 0.559
are **different-campaign data** and are not added to the full flush cap or combined as a
firm current-candidate subtotal. Candidate 4 and candidate 5 have only whole-function
ceilings — no specific saving.

**Conclusion.** The function totals do **not** prove that the actual ranked candidates
cover either gap: the grow64 gross triad does not (34.61 < 41.74); the growmix gross
total covers only under the counterfactual deletion of entire functions. Repeated paths
overlap and do not sum: bank lookup and `MaybeUninit` are subparts of flush; scan and
directory/ingress may share discovery work; lane accept vs refill paths differ per
scenario; and whole-function ceilings are not simultaneously reachable. **The candidate-specific measured time benefit remains UNKNOWN** for every ranked lever.
**Instruction-side arithmetic cannot be read as time:** existing paired measurements show
reasoning that is positive on instructions can **lose time** — carve-first regressed time
to 1.030–1.082 while changing code (`docs/perf/P336_CARVE_FIRST_PROTOTYPE.md:9-14,35-40`),
and direct free improved grow64 2–3% while regressing wild 1.281–1.285 and phase
1.193–1.219 (`docs/perf/P335_DIRECT_FREE_NO_GO.md:9-15`); both stay NO-GO. So even where a
gross function budget nominally covers a gap, no ranked lever is *known* to close it; only
the scheduled prototypes of §6 (both exactly-specified codegen wins) are justified, and
neither is claimed to close the gap alone.

## 5. Structural redesign hypotheses (HYPOTHESIS only; not ranked, not scheduled)

If the function-level ceilings above are insufficient, the remaining direction is
**structural**: e.g., a new Small free-list organization that reduces or avoids the
magazine-to-segment batched flush entirely (page-/segment-local free lists, off-body
pending links). These are **hypotheses only** — no numeric gains are claimed, the
scenario time benefit is **UNKNOWN**, and the implementation and soundness cost is high:
RSS/metadata budget risk, owner-only/remote ingress interaction, LIFO ordering and the
R1-01 P1-box constraints, the P10 credit lifecycle, and the P7/P8/P23 publication and
ingress protocols all apply. The direct block-body free design stays forbidden (P335
NO-GO, preserved). Validation, if ever attempted: path-activation diagnostics plus full
paired `b/x/ctl/mi` runs across the small scenarios and hosts, throughput/time and RSS
guards, and correctness coverage of LIFO order, double-free, partial prepare, and
remote free, with the relevant Loom/Miri and ghost tests — CI/owner-run only. A related
structural idea (per-segment metadata table) is likewise unmeasured: P300 showed the
cache-miss "color" change did not move time, and the P327 counters are single-host and
non-causal, so neither supports a causal claim here. **This is a future design project,
not a ranked measured win.**

## 6. Recommended near-term prototypes

1. **Measurement-only first step (bank-hit/cost diagnostic, no behavior change)** — measure
   candidate 1's h **and the actual `bank_find`/probe call cost** in growmix (the 253C C =
   9–13 Ir/probe is an old estimate); this is a diagnostic, not a prototype.
2. **Candidate 2 (`MaybeUninit` prefix)** — first *code-changing* prototype: lowest risk,
   exact spec, cfg `p372_recycled_bases_maybe_uninit`.
3. **Candidate 1 (`bank_find` on flush, read-only)** — behavioral cfg
   `p372_flush_bank_find` only if the measured h clears the measured break-even
   (h > 52% if relying on the old estimated 36–52% band — preregistered); higher ceiling,
   data-gated.

Only candidates 1 and 2 are prototyped (2 candidates, matching the owner question: q1's
"bank_find first" means the diagnostic/measurement gate starts first; the first code-changing
prototype is MaybeUninit due to lower risk, while bank_find remains the higher-ceiling,
data-gated behavioral lever).

Candidate 3 (wild diagnostic) is a follow-on diagnostic arm, not a behavioral prototype.

### 6.1 Exact future file plan (nothing edited in this task)

- Production candidates: `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_magazine.rs`
  (flush miss-branch + `recycled_bases` type).
- Cross-crate lookup wrapper: `crates/core/sefer-segment/src/segment/segment_table/impl_group/hash.rs`
  or a segment-table facade as needed (read-only path only).
- Diagnostics: existing bench-internals stats/counters only; no production counter (avoids
  `counter/*` catalog changes; if a counter is ever added it must enter
  `counter/directory-stats`/`counter/per-heap` scope with an R2 fixture and test).
- Judge slot: use `examples/g1_wild_judge` as two separate binaries plus **external paired
  build labels**; **no new in-process runtime enum arms are added for the behavioral
  candidates** (bank_find and MaybeUninit reuse the existing `sefer` and `mi` binary runtime
  labels unchanged). The exact, consistent label set is:
  - bank_find candidate: binary runtime labels `sefer`, `mi` (unchanged, existing); paired
    external build slots `b` (base, `p372_flush_bank_find` **absent**), `x` (candidate, built
    with `p372_flush_bank_find` **enabled** — the only slot with the cfg), `ctl` (control,
    built identically to `b`, cfg absent), `mi` (mi runtime, built without the cfg). The h
    and candidate-specific `bank_find`/probe call-cost oracle is **not** a timing arm: it
    comes either from bench-internals counts in owner CI or from a separate diagnostic-only
    artifact/build (explicitly excluded from the `b/x/ctl/mi` timing set); the behavioral
    `b/x/ctl/mi` pair above runs only if that precondition passes.
  - MaybeUninit candidate: binary runtime labels `sefer`, `mi` (unchanged); paired external
    build slots `b` (base, `p372_recycled_bases_maybe_uninit` **absent**), `x` (candidate,
    built with `p372_recycled_bases_maybe_uninit` **enabled**), `ctl` (identical to `b`,
    cfg absent), `mi` (mi runtime, cfg absent). Same rule as candidate 1: any init-prefix
    artifact check is diagnostic-only (Callgrind/objdump artifact or bench-internals), not
    a timing arm.
  That is the whole set — for each behavior candidate, `b` and `ctl` are built identically
  with the custom cfg absent and `x` is the only cfg-enabled slot; no slot ever pairs a
  "candidate" and "variant" that both enable the same cfg; no extra
  `examples/g1_wild_judge` source arms are introduced for candidates 1 or 2.
- Wild/phase lane-activation diagnostic (follow-on only, per candidate 3): if the activation
  oracle cannot be measured inside existing bench-internals harness statistics, add a
  **separate diagnostic build/label** `sefer_p372_lane_diag` in `examples/g1_wild_judge`
  (a bench-internals build, still the `sefer` runtime — not a new runtime enum arm) with the
  corresponding paired slot labels `b` (diagnostic binary), `x_lane_diag` (variant), `ctl`
  (unmodified `sefer` control), `mi`. Counters emitted: per-scenario counts of
  `second_chance` and `bank_chance` activations per op in `dealloc_fast.rs:107-222`, the
  refill-side lane activations in `hot.rs:754-867`, and own-cache miss counts feeding the
  candidate-1 h oracle; emitted to the bench harness only, not into any production
  `counter/*` catalog. **This diagnostic arm is not a behavior-change gate**: its numbers
  only decide whether candidate 3 ever reaches a behavioral prototype and feed the candidate
  1 h preregistration; no acceptance ratio (§6.2) applies to it.
- Custom cfgs: `p372_flush_bank_find` and `p372_recycled_bases_maybe_uninit`, each set only in
  its own candidate build, **absent by default**.
- Tests: new `tests/p372_flush_bank_find.rs`, new `tests/p372_recycled_bases_prefix.rs`;
  keep green `tests/regression_batch_flush.rs` (L-4), `tests/r11_ph3a_magazine_refill_partial.rs`
  (partial-prepare oracle); touch `tests/heap_core_depot.rs`, `tests/loom_terminal_owner_drain.rs`,
  `tests/loom_sidecar_bitmap_actual.rs` only if a changed protocol/site requires it.
- Ghost/CI/catalog changes: expected **none** for both prototypes (read-only; no new ordered
  atomic sites). If any site ordering changes, update `docs/verification/ghost-rules.json`
  catalogs and fixtures per `docs/GHOST_CHECKS_PLAN.md:182-213` before merge.

### 6.2 Measurement protocol (CI/owner-owned; not run here)

- Scenarios: all five small scenarios — grow64, growmix, regrow, wild, phase — seed 1,
  scale 1; paired layout per behavior candidate: `b` = base with the candidate cfg absent,
  `x` = candidate cfg enabled, `ctl` = built identically to `b` (cfg absent), `mi` =
  mimalloc. Plus `large` and
  `vecgrow` as **no-regression controls only** (not targets; `large_dense` excluded).
- 12 paired repetitions per cell; hosts: at least two AMD CI hosts (EPYC 9V74 / 7763 class)
  and one Intel CI host. If prioritizing sample count across 6–7 hosts, report
  **host-specific rows, not pooled** (P322/P324B/P358 all show strong host dependence).
- Acceptance: candidate-vs-base paired time ratio `x/b` with 95% CI entirely < 1 for a target
  improvement; control `ctl/b` CI includes 1; no target/guard-control regression outside
  control noise. Parity objective per target scenario/host: absolute `x/mi` point ratio ≤ 1.10
  **and** 95% upper bound ≤ 1.10 (strictly < 1.10 acceptable). Per-cell RSS guard: ratio
  ≤ 1.10 **OR** delta ≤ 64 MiB (as in P358 `:105-172`).
- Candidate-1 preregistration: measure the exact current candidate h **and the actual
  candidate-specific `bank_find` call cost** (the 253C C = 9–13 Ir/probe is an old
  estimate); the behavioral arm proceeds only if measured h clears the measured break-even.
  If only the old estimated range is used, require **h > 52%** (the worst end of the
  36–52% band); otherwise report the conditional range with no behavioral GO on an
  uncertain crossing. Exact `bank_find` hit count; hash-call reduction in growmix; **no
  grow64 regression** beyond control noise.
- Candidate-2 preregistration: Callgrind/objdump artifact shows the zero-init removed;
  Ir/op moves by the predicted ~0.56; **zero** RSS change; all L-4 tests pass.
- Build-arm labels: `base` (= `b`, cfg absent), `p372-flush-bank-find` and
  `p372-recycled-maybe-uninit` (= `x`, each with its cfg enabled), `ctl` (cfg absent,
  identical to `base`), `mi`; huge-page arms explicitly excluded. These are the same external paired build labels
  named in §6.1 (`b`, `x`, `ctl`, `mi` per candidate); the binary runtime labels inside
  `examples/g1_wild_judge` remain exactly `sefer` and `mi` — no new in-process runtime arms
  for either behavioral candidate. If the wild/phase lane diagnostic (§6.1, candidate 3
  follow-on) is built, its extra label is `sefer_p372_lane_diag` with slots
  `b`/`x_lane_diag`/`ctl`/`mi`, diagnostic-only and non-gating.

### 6.3 Interactions

- Candidates 1 and 2 touch the same function (`flush_run`) but disjoint statements
  (bank lookup vs buffer init); measure separately first, then a combined arm only if both
  pass independently.
- Candidate 2 interacts with L-4 tests and the `recycled_n` invariant; candidate 1 interacts
  with `own_cache` clearing on unregister/recycle (253C) — both covered by
  `tests/regression_batch_flush.rs` plus the new tests.
- Neither interacts with the free-side lanes (candidate 3) or the scan (candidate 4).

---

## 7. Owner questions (open decisions)

1. **Which lever should we prototype first?** Our recommendation: prototype the
   flush `bank_find` (candidate 1) first. Its upside is gated on a real hit rate vs the
   **bank all-hit ceiling of 3.56–4.74 Ir/op growmix** (break-even band h = 36–52% is an old
   estimate; require h > 52% if relying on it), so measuring that gate
   early tells us quickly whether the biggest lever is live. (The 0.56 Ir/op figure belongs
   solely to candidate 2's `MaybeUninit` saving — it is not the bank saving.) If the hit
   rate is too low, fall back to `MaybeUninit` (candidate 2), which is low-risk and
   removes the zero-init but has only a small Ir/op ceiling (~0.56) and no RSS
   change.
   Choices: (a) bank_find first — recommended; (b) MaybeUninit first (safer but
   smaller ceiling); (c) both in parallel.
2. **Is an off-by-default flag acceptable if only some workloads benefit?** Our
   recommendation: yes, an off-by-default flag is acceptable, provided the
   benefiting workloads are clearly identified and non-benefiting workloads show
   no regression when the flag is later enabled by default.
   Choices: (a) off-by-default flag accepted — recommended; (b) require all
   workloads to benefit before any flag; (c) no flag at all (all-or-nothing
   promotion).
3. **Do you want extra judge arms — specifically diagnostic wild/phase lane
   activation arms — and which controls/targets should apply to them?** Our
   recommendation: add the diagnostic wild/phase lane-activation arms as
   non-gating diagnostic-only slots, keep `large` and `vecgrow` as no-regression
   controls only (not targets), and exclude huge-page arms and `large_dense`
   as elsewhere in this plan.
   Choices: (a) add diagnostic wild/phase arms, controls only — recommended;
   (b) add them as full targets with acceptance gates; (c) do not add them.
4. **Do you want to invest in a structural redesign of the slow paths?** The ranked
   function-level levers cannot be shown to close the gap (§4): the grow64 whole-function
   triad is 34.61 Ir/op against +41.74, `MaybeUninit` is about 0.56 Ir/op, and instruction
   savings have not turned into time before (P335, P336). Our recommendation: both, in
   sequence — first the cheap data-gated measurement and prototypes of §6, then a design
   study of a structural alternative (the §5 hypotheses) with its own RSS and correctness
   plan, so the choice does not rest on function-level levers alone.
   Choices: (a) only the data-gated function-level prototypes of §6, accepting that
   `grow64` and `growmix` may stay above the 1.1 threshold; (b) open the structural design
   study now; (c) both in sequence — recommended.

---

## 8. Evidence classification summary

- **OBSERVED**: all Ir/op and ratio numbers in §1; the §4 gap-coverage arithmetic from
  P320 cited rows; source structure in §1.1; ghost catalog
  lines in §1.2; the verbatim `b/mi` baseline tables in §1.4 (P350 board, P353 slots `ctl`
  and `thp`); rejection outcomes in §2 (P335/P336/P345); P358 board numbers (external
  report branch).
- **INFERRED**: Ir/op "ceilings" as upper bounds; 253C savings formula and break-even band;
  253D 0.559/0.560 Ir/op saving (derived from measured 9 Ir/call and call frequencies);
  the §4 sums of whole-function caps (arithmetic on cited rows, explicitly
  non-additive and non-executable).
- **HYPOTHESIS**: candidate 3's lane-simplification mechanism; candidate 5's removable
  cold-setup block; candidate 6's layout cost; the §5 structural redesigns; all causal
  timing mechanisms (explicitly
  rejected as unproven by P326/P327).
- Never stated: Ir→ns conversions; scenario time percentages for unmeasured candidates
  (UNKNOWN); any new performance numbers.
