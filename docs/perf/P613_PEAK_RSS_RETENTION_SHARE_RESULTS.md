# P613 — peak-RSS retention share results: measurement-only; runtime and defaults unchanged; `perf(runtime)` is not used

Task #529 (parent #524 / card 168; design `docs/perf/P613_PEAK_RSS_RETENTION_SHARE_DESIGN.md`, PR 623; slot package `docs/perf/p613/`, PR 627). Measurement-only report for the preregistered P613 boundary-arm slot: **runtime code, defaults, thresholds and shipped behavior are unchanged by this package; NO outcome authorizes or recommends a default change** (design §3) — `perf(runtime)` was not used. No allocator code was executed locally; the slot judge binary is NOT committed (its sha256 is recorded in the artifact's `binary.sha256`, the archive, and `manifest.sha256.json`) and was never run from the archive. The frozen `docs/perf/p613/p613_slot_tools.py`, `p613_slot.yml`, `p613_slot_shell_emul.py`, fixtures, `docs/perf/p610/**`, `p607/**` and `p615/**` were not touched. This package also RECORDS a decision made by the owner on 2026-12-20 (relayed by the parent task); it is recorded, not made, here — see "Conditional reading for the owner".

Every table and every number below is reproduced verbatim from the fail-closed digest `docs/perf/p613/p613_results_digest.py` (default mode, `python -B -I -X utf8`), which reads ONLY the committed archive `docs/perf/p613/results/p613-50606584080.tar.gz` (verified against `manifest.sha256.json`), extracts it into a temp dir, runs the FROZEN slot validate/reduce IMPORTED from `docs/perf/p613/p613_slot_tools.py` (never copied), and requires the slot's own render to match the archived `p613_reduced_summary.txt` (the slot's `reduce` output on the runner) BYTE FOR BYTE before any number is printed. No table is hand-written. Companion CSV: `docs/perf/P613_PEAK_RSS_RETENTION_SHARE_RESULTS_summary.csv` (written by the same digest run). Archive layout and reproduction commands: `docs/perf/p613/results/README.md`. Measured numbers appear ONLY inside `GENERATED` blocks; prose outside the blocks names no measured figure and refers to the blocks instead.

## Scope

One CI job, one VM (host identity in the GENERATED `host` block): the preregistered serial grid of design §2.2 — the five breaching scenarios (`growmix`, `regrow`, `large`, `wild`, `phase`) plus the `grow1k` control, comparator pairs `mi`/`sys`, and the SIX sefer-family arm blocks in the frozen order `sefer`, `sefer_lean_pool`, `sefer_lean_large`, `sefer_cache_off`, `sefer_pool_off`, `sefer_floor`; seed 1, scale 1; serial collection, hosts never pooled, every figure within-run. Arms: `sefer` (the production default context anchor), the two P610 arms as WITHIN-RUN outcome-D anchors (NOT a re-sweep — no new conclusion is drawn about those arms), the three boundary arms (`sefer_cache_off` — `budget_bytes(0)`: the memory upper bound of the §3.7.1 flag AND an upper bound of its time cost, because the arm also destroys slot reuse; `sefer_pool_off` — pool `Some(0)`/`Some(0)`: the §3.7.2 bound; `sefer_floor` — both off: the retention ceiling whose remainder is structural), plus the comparators `mi` (owner-chosen memory gate) and `sys` (the design §2.1 memory-rule comparator).

## Allocator layer under test

Direct `GlobalAlloc` calls through `examples/g1_wild_judge.rs` — NOT the installed `#[global_allocator]` chain (design §0: "Direct `GlobalAlloc` calls through `examples/g1_wild_judge.rs` — NOT the installed `#[global_allocator]` chain"). Every arm differs from the others ONLY in its compile-time `Arm` variant + `const` config on the `SeferAlloc::with_config` surface (`examples/g1_wild_judge/p613_stack.rs`, `p610_stack.rs`), so the boundary arms and the eventual §3.7.1 flag differ ONLY in config at exactly this layer; the installed-chain layer adds a second variable that would confound a peak-attribution measurement. Every conclusion and every arm here applies to that judge layer only; behavior of a real application installing Sefer as its `#[global_allocator]` is NOT measured here and NOT claimed.

## Identity

<!-- GENERATED:P613:identity BEGIN -->
### P613 slot run identity (GENERATED; one CI job, one VM; never merged)

- run id: 50606584080 (one job on ubuntu-latest; CI conclusion success; workflow_dispatch; one VM, one host)
- slot commit: 46bf5714478b482d789610900b757efeed6f0ece; slot tree: 244552f87f8e1c2058215f7f7e205afb127fe044 (`git rev-parse 46bf5714478b482d789610900b757efeed6f0ece^{tree}`)
- source commit (origin/main, PR #627 merge): 7bd3b47dff1a06f9b4527255e6d5c4a386818f50; source tree: 8fd6fcf0fe6e89a9735b57f5603b583e0735eac4 (`git rev-parse 7bd3b47dff1a06f9b4527255e6d5c4a386818f50^{tree}`)
- the TWO trees are DISTINCT and are recorded as distinct; the carrier differs from the source ONLY in .github/workflows/g1-leafpool-paired.yml (`git diff --stat 46bf5714478b482d789610900b757efeed6f0ece 7bd3b47dff1a06f9b4527255e6d5c4a386818f50`: 1 file changed) -- no source code or Cargo.toml change
- carrier: p743-p613-slot-run1-20261220 (one-shot branch, deleted after archiving); archive tag: archive/p743-p613-slot-run1-20261220
- one VM, one host, one job; all figures are within-run only
- cargo_lock_sha256: d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4
- features: `production internals bench-internals`; production line: production = ["alloc-global", "alloc-xthread", "alloc-decommit", "fastbin", "alloc-segment-directory", "primordial-lazy-commit", "large-cache-adaptive", "small-pool-adaptive", "compact-segment-prefix"]
<!-- GENERATED:P613:identity END -->

The carrier (one-shot branch, deleted after archiving; carrier and tag named in the GENERATED `identity` block) differs from its source, the PR #627 merge of origin/main, ONLY in `.github/workflows/g1-leafpool-paired.yml` — read-only `git diff --stat` from this worktree shows the single workflow file changed and no source code and no `Cargo.toml` change; the slot tree and the source tree are two DIFFERENT trees (`git rev-parse <sha>^{tree}`), both recorded as distinct in the GENERATED `identity` block and in `manifest.sha256.json`. `commit.txt`/`tree.txt`/`passport.txt` in the artifact match those values (fail-closed checks of the digest). CAVEAT: this is ONE host, ONE job — every figure is "on the measured VM" and nothing stronger is claimed.

## Oracle rows (design §2.2–§2.3)

<!-- GENERATED:P613:oracles BEGIN -->
### Oracle rows (GENERATED; design SS2.2-SS2.3)

- identity features: production internals bench-internals
- Cargo.toml `production` bundle at the slot commit: production = ["alloc-global", "alloc-xthread", "alloc-decommit", "fastbin", "alloc-segment-directory", "primordial-lazy-commit", "large-cache-adaptive", "small-pool-adaptive", "compact-segment-prefix"]
- compact-on payload start (pre-#566 default 270336 B; any non-8192 value voids the run): 1008/1008 sefer-family records with payload start 8192 B (numerator = records carrying payload_start_bytes == 8192 AND effective_compact == true AND expected_payload_start_bytes == 8192, denominator = all 1008 sefer-family records of arms sefer/sefer_lean_pool/sefer_lean_large/sefer_cache_off/sefer_pool_off/sefer_floor)
- boundary R26-4 config oracle: 504/504 boundary records carry p613_stack with requested/resolved and config_conflicts_delta == 0 (R26-4; numerator = boundary records with the oracle object complete and conflicts zero, denominator = all 504 boundary records)
- anchor R26-4 config oracle (p610_stack, checked by the frozen p610 checker): 336/336 anchor records carry p610_stack with requested/resolved and config_conflicts_delta == 0 (R26-4; numerator = anchor records with the oracle object complete and conflicts zero, denominator = all 336 anchor records)
- inverted R30-8, cache arms: 336/336 cache-arm boundary records (sefer_cache_off/sefer_floor) show the INVERTED R30-8 reduced-retention behavior: resolved saved_budget_bytes == 0, resolved cached_used_bytes == 0 and p381_large_cache_hits_delta == 0 (denominator = all 336 cache-arm boundary records)
- inverted R30-8, pool arms: 336/336 pool-arm boundary records (sefer_pool_off/sefer_floor) show the INVERTED R30-8 reduced-retention behavior: resolved pool cap == 0, resolved adaptive ceiling == 0 and small_pool_reuses_delta == 0 (denominator = all 336 pool-arm boundary records)
- positive bind evidence, pool-only arm: 168/168 sefer_pool_off records carry resolved_cache with saved_budget_bytes == 268435456 (the positive bind evidence: the SAME-heap cache readback exists only if the workload bound an owned Sefer heap; denominator = all 168 sefer_pool_off records)
- live_bytes publication (design SS2.3): 504/504 boundary records publish live_bytes > 0 (numerator = records with a positive integer live_bytes, denominator = all 504 boundary records; identical across the three boundary arms within each scenario)
- passport.txt: tree_clean=true, seed=1, scale=1
- record grid: 2016 = 6 scenarios x 7 rounds x 2 comparators x 6 arm blocks x 4 records
- unique grid keys: 2016 unique (scenario, round, block, position, block-arm) keys in 2016 records
- smaps_errors == 0: 2016/2016 records with smaps_errors == 0
- checksum invariance (judge checksum includes the touch pattern and is identical across arms; verified against the records before printing): growmix 336/336 records share one checksum across arms; regrow 336/336 records share one checksum across arms; large 336/336 records share one checksum across arms; wild 336/336 records share one checksum across arms; phase 336/336 records share one checksum across arms; grow1k 336/336 records share one checksum across arms
- render-vs-archived: the slot render matched the archived p613_reduced_summary.txt byte for byte
<!-- GENERATED:P613:oracles END -->

<!-- GENERATED:P613:host BEGIN -->
### Host facts (GENERATED; one runner VM)

- host: runnervmee2he
- kernel: Linux runnervmee2he 7.0.0-1024-azure #25-Ubuntu SMP PREEMPT Wed Dec  2 14:21:04 UTC 2026 x86_64 GNU/Linux
- cpu: INTEL(R) XEON(R) PLATINUM 8573C
- thp: always [madvise] never (active: madvise)
- libc: glibc 2.43
- rustc: rustc 1.100.1 (20ddd0171 2026-11-25)
- cargo: cargo 1.100.1 (3acc79c0c 2026-11-05)
- mimalloc: version = "0.1.52"
- cargo_lock_sha256: d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4
- binary_sha256: 6f469368aab4cbad0bf5e0a53c71a1094ab427d5867b52543f13b2d3c30e4b52
<!-- GENERATED:P613:host END -->

## Preregistered criteria vs outcome

The preregistered criterion (design §3, frozen BEFORE any data): per scenario and boundary arm vs `sefer`, substantial = median peak lower by >= 10% (the owner's stated bar) AND >= 16 MiB (a noise guard only) in BOTH comparator block pairs; "different cases" = K = 2 (>= 2 of the five breaching scenarios, or 1 scenario plus the other axis substantial somewhere). Outcome letters: A/B default to opt-in flags per tunable axis, each with the mandatory §3.5 Documentation plan; C = structural residual, a different lever class; D = contradiction with the P610 arms, checked WITHIN this run against the anchor blocks — form (a): a boundary arm substantial somewhere its same-axis anchor is not; form (b): `sefer_floor`'s median peak HIGHER than a single-axis boundary outside the ±0.05% arm-to-arm noise band. **By design §3, D means STOP and reconcile before any flag work; this report records the letter computed by the frozen tool and does NOT override it.** Time columns are INFORMATIONAL with the standing estimator caveat; no time verdict is made anywhere.

<!-- GENERATED:P613:outcome BEGIN -->
### Outcome (GENERATED; design SS3, computed by the frozen p613_slot_tools.outcome from within-run data only)

outcome (design SS3): D
- H3 artifact guard: no boundary arm lowers the grow1k control (OK)
- sefer_cache_off substantial in: large, wild
- sefer_pool_off substantial in: none
- sefer_floor substantial in: large, wild
- anchor sefer_lean_pool substantial in: none (within-run reference only; no new conclusion about this arm)
- anchor sefer_lean_large substantial in: large (within-run reference only; no new conclusion about this arm)
- D form (a) (boundary arm substantial somewhere its same-axis anchor is not): fired: sefer_cache_off substantial in large, wild but sefer_lean_large is not
- D form (b) (sefer_floor median higher than a single-axis boundary outside the 0.05% noise band; evaluated over 5 breaching scenarios x 2 axis boundary arms = 10 comparisons): not fired (0/10)
- D contradiction list (frozen tool): sefer_cache_off substantial in large, wild but sefer_lean_large is not
- Design note: by design SS3, D means stop and reconcile before any flag work; this report records the letter as computed and does NOT override it; no outcome changes any default.
- Note: sefer_floor is the combined ceiling of both axes and never counts as a second mechanism of its own; time columns are informational (estimator caveat in the boundary block).
- The A/B/C branch is overridden by D when any D hit fires (frozen rule order).
<!-- GENERATED:P613:outcome END -->

The outcome letter is D (see the block above for the exact per-arm substantiality lists, the D form that fired and where, and the H3 guard). Per design §3, D means the P610 reading and this slot's model disagree about where the peak mass sits, and the reconciliation is its own analysis task; no outcome changes any default, threshold, or shipped behavior.

## Retention share of the peak

Design §1 decomposes the peak (kernel `VmHWM` via `proc-memstat`) into live set + allocator overhead + retained-but-free memory + OS effects. The P613 slot measures the boundary arms directly and publishes `live_bytes` — the sampled maximum of `Run.live` at the EXISTING sampler boundaries plus one post-timer read (`examples/g1_wild_judge/p613_stack.rs`) — on every boundary record. Two standing caveats shape every reading below: `live_bytes` is a SAMPLED point, so `VmHWM` (continuous) can exceed it — it is a LOWER bound on live-at-peak and every derived retention share is an UPPER bound (design §2.3); and the judge end-touches blocks, so for `large`/`wild`/`phase` the requested-live bound is NOT tight (RSS-visible live sits far below requested live; design §1.1) — in those scenarios `floor - live` and `sys - live` are NOT a structural-residual measurement. In `growmix`/`regrow`/`grow1k` the §1.1 bound is tight (dense small blocks share pages) and peak-minus-live is a conservative LOWER bound of allocator-held + overhead memory. Definitions of the DERIVED columns: "retained" = sefer − floor (the part of the peak the retention ceiling can return); "structural residual" = floor − live; "System overhead" = sys − live; "gap closure" = (sefer − floor)/(sefer − sys); all carry exact numerators and denominators in the block.

<!-- GENERATED:P613:decomposition BEGIN -->
### Retention share of the peak (GENERATED; design SS1-SS2.3, BY MEASURED DATA -- the P613 question)

Medians over ALL records of the arm in the scenario (sefer 28, sefer_floor 28, sys 84, mi 84 records; a different partition of the same records than the per-comparator-block medians of the boundary table). `live_bytes` is the single constant published on every P613 boundary record (84 per scenario), asserted identical across the three boundary arms. Every DERIVED quantity is marked DERIVED with its exact numerator and denominator; every percent names numerator and denominator. `live_bytes` is a sampled maximum of Run.live at existing sampler boundaries, so VmHWM (continuous) can exceed it -- it is a LOWER bound on live-at-peak, hence the derived retention shares are UPPER bounds (design SS2.3). END-TOUCH caveat (SS1.1) applies to large/wild/phase.

| scenario | sefer median (B) | sefer_floor median (B) | live_bytes (B; sampled max of Run.live) | sys median (B) | mi median (B) | DERIVED retained = sefer - floor (B) | retained (MiB) | retained share of sefer peak (numerator = sefer - floor, denominator = sefer median) | DERIVED structural residual = floor - live (B) | structural residual (MiB) | DERIVED System overhead = sys - live (B) | System overhead (MiB) | DERIVED gap closure (sefer - floor)/(sefer - sys) (numerator / denominator) | gap closure (%) | live-set reading |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---|
| growmix | 1286670336 | 1286666240 | 1073742617 | 1122729984 | 1218977792 | 4096 | 0.0 | 0.0003% | 212923623 | 203.1 | 48987367 | 46.7 | 2/80049 = 0.0025% | 0.0025% | LOWER bound on live-at-peak (sampled max of Run.live at existing sampler boundaries, design SS2.3); SS1.1 requested-live bound TIGHT (small blocks share pages; peak minus live is a conservative LOWER bound of allocator-held + overhead) |
| regrow | 653422592 | 653443072 | 536871028 | 568705024 | 617390080 | -20480 | -0.0 | -0.0031% | 116572044 | 111.2 | 31833996 | 30.4 | -5/20683 = -0.0242% | -0.0242% | LOWER bound on live-at-peak (sampled max of Run.live at existing sampler boundaries, design SS2.3); SS1.1 requested-live bound TIGHT (small blocks share pages; peak minus live is a conservative LOWER bound of allocator-held + overhead) |
| large | 551540736 | 149968896 | 1139356168 | 21856256 | 1288028160 | 401571840 | 383.0 | 72.8091% | -989387272 | -943.6 | -1117499912 | -1065.7 | 39216/51727 = 75.8134% | 75.8134% | sampled max of Run.live = LOWER bound on live-at-peak (SS2.3); END-TOUCH (SS1.1): RSS-visible live far below requested live, so floor-live and sys-live are NOT a structural residual |
| wild | 121016320 | 97714176 | 270412639 | 37584896 | 441327616 | 23302144 | 22.2 | 19.2554% | -172698463 | -164.7 | -232827743 | -222.0 | 5689/20369 = 27.9297% | 27.9297% | sampled max of Run.live = LOWER bound on live-at-peak (SS2.3); END-TOUCH (SS1.1): RSS-visible live far below requested live, so floor-live and sys-live are NOT a structural residual |
| phase | 310663168 | 297730048 | 268653127 | 196050944 | 573468672 | 12933120 | 12.3 | 4.1631% | 29076921 | 27.7 | -72602183 | -69.2 | 6315/55963 = 11.2842% | 11.2842% | sampled max of Run.live = LOWER bound on live-at-peak (SS2.3); END-TOUCH (SS1.1): RSS-visible live far below requested live, so floor-live and sys-live are NOT a structural residual |
| grow1k | 1102774272 | 1102788608 | 1073741824 | 1101889536 | 1092665344 | -14336 | -0.0 | -0.0013% | 29046784 | 27.7 | 28147712 | 26.8 | -7/432 = -1.6204% | -1.6204% | LOWER bound on live-at-peak (sampled max of Run.live at existing sampler boundaries, design SS2.3); SS1.1 requested-live bound TIGHT (small blocks share pages; peak minus live is a conservative LOWER bound of allocator-held + overhead) |

Per-scenario measured live_bytes vs the design SS1.1 derived bounds:
- growmix: live_bytes 1073742617 B -- within the SS1.1 derived interval [1073741824, 1073745920) B
- regrow: live_bytes 536871028 B -- within the SS1.1 derived interval [536870912, 536875008) B
- large: live_bytes 1139356168 B -- OUTSIDE the SS1.1 derived interval [1073741824, 1107296256) B: measured 1139356168 B
- wild: live_bytes 270412639 B -- within the SS1.1 derived upper bound 273429760 B
- phase: live_bytes 268653127 B -- within the SS1.1 derived upper bound 270284032 B
- grow1k: live_bytes 1073741824 B -- exactly the SS1.1 derived live bound (1073741824 B)
- large: live_bytes 1139356168 B exceeds the SS1.1 fill-interval upper end 1107296256 B by 32059912 B (30.57 MiB); `live_bytes` is the max over ALL existing sampler boundaries, which for `large` include the post-fill replacement loop's samples (`examples/g1_wild_judge/scenarios.rs`: 5,000 free+alloc replacements after fill; code reading, explanation INFERRED) -- observed, not a tool verdict.
<!-- GENERATED:P613:decomposition END -->

The block above is the measured answer to the design §1.3 question: how much of each scenario's peak the retention ceiling can return at all, how much of THAT each single axis holds, and what remains structural. Negative `floor - live` / `sys - live` cells for `large`/`wild`/`phase` are the end-touch caveat in action (requested live exceeds RSS-visible live), not a measured negative residual; the per-scenario live-set reading column states this per row. `large`'s measured `live_bytes` sits OUTSIDE the §1.1 fill interval (the block's closing note); the judge publishes the max over ALL sampler boundaries, which for `large` include the post-fill replacement loop's samples — explanation inferred from the judge code, marked INFERRED in the block.

## Descriptive observations (separate from conclusions)

The observations below are DESCRIPTIONS of the recorded values. Nothing here establishes a cause; the design §1 hypotheses remain hypotheses. The numbers live ONLY in the GENERATED blocks.

<!-- GENERATED:P613:boundary BEGIN -->
### Boundary arms vs `sefer` (GENERATED; design SS3: the boundary arms `sefer_cache_off`/`sefer_pool_off`/`sefer_floor` bound what retention flags SS3.7.1/SS3.7.2 could ever return; medians are the frozen tool's per-comparator-block pairing, 14 arm records vs 14 `sefer` records in that comparator's blocks; bytes exact, MiB display only; delta% numerator = arm median minus sefer median, denominator = sefer median; substantial = design SS3 frozen rule: median peak lower by >= 10% AND >= 16 MiB in BOTH comparator block pairs; the dual memory rule vs sys/mi (> 1.10 AND > 64 MiB) is shown INFORMATIVELY; time columns are INFORMATIONAL ONLY (slot estimator: GM of per-round block-mean ns_per_op log ratios, 95% Student-t interval df = 6; NOT the owner's pairwise wording; `sefer_cache_off`'s time column is an UPPER bound of the SS3.7.1 flag cost because the arm also destroys slot reuse); gap closure = (sefer_med - arm_med)/(sefer_med - sys_med) on sys blocks (frozen tool))

| scenario | arm | substantial vs sefer (design SS3) | sefer med / arm med (mi blocks, bytes) | ratio (mi) | delta (mi, MiB) | delta (mi, %) | sefer med / arm med (sys blocks, bytes) | ratio (sys) | delta (sys, MiB) | delta (sys, %) | mem rule vs mi | mem rule vs sys | gap closure of sefer-sys (sys blocks) | time GM vs mi [95% CI] (info) | time GM vs sys [95% CI] (info) |
|---|---|---|---|---:|---:|---:|---|---:|---:|---:|---|---|---:|---|---|
| growmix | sefer_cache_off | no | 1286666240 / 1286692864 | 1.0000 | +0.0 | +0.00% | 1286680576 / 1286682624 | 1.0000 | +0.0 | +0.00% | no breach | BREACH | -0.000 | 1.1126 [1.0967, 1.1288] | 0.4723 [0.4623, 0.4826] |
| growmix | sefer_pool_off | no | 1286666240 / 1286645760 | 1.0000 | -0.0 | -0.00% | 1286680576 / 1286688768 | 1.0000 | +0.0 | +0.00% | no breach | BREACH | -0.000 | 1.1323 [1.1043, 1.1610] | 0.4751 [0.4669, 0.4836] |
| growmix | sefer_floor | no | 1286666240 / 1286660096 | 1.0000 | -0.0 | -0.00% | 1286680576 / 1286676480 | 1.0000 | -0.0 | -0.00% | no breach | BREACH | 0.000 | 1.1232 [1.1074, 1.1392] | 0.4732 [0.4701, 0.4762] |
| regrow | sefer_cache_off | no | 653438976 / 653434880 | 1.0000 | -0.0 | -0.00% | 653410304 / 653414400 | 1.0000 | +0.0 | +0.00% | no breach | BREACH | -0.000 | 1.0480 [1.0342, 1.0621] | 0.4610 [0.4572, 0.4650] |
| regrow | sefer_pool_off | no | 653438976 / 653412352 | 1.0000 | -0.0 | -0.00% | 653410304 / 653430784 | 1.0000 | +0.0 | +0.00% | no breach | BREACH | -0.000 | 1.0428 [1.0274, 1.0585] | 0.4650 [0.4500, 0.4805] |
| regrow | sefer_floor | no | 653438976 / 653459456 | 1.0000 | +0.0 | +0.00% | 653410304 / 653436928 | 1.0000 | +0.0 | +0.00% | no breach | BREACH | -0.000 | 1.0584 [1.0271, 1.0907] | 0.4588 [0.4567, 0.4608] |
| large | sefer_cache_off | YES | 551532544 / 150018048 | 0.2720 | -382.9 | -72.80% | 551550976 / 150005760 | 0.2720 | -382.9 | -72.80% | no breach | BREACH | 0.758 | 1.9570 [1.9168, 1.9980] | 28.3314 [27.2659, 29.4386] |
| large | sefer_pool_off | no | 551532544 / 551579648 | 1.0001 | +0.0 | +0.01% | 551550976 / 551563264 | 1.0000 | +0.0 | +0.00% | no breach | BREACH | -0.000 | 0.5623 [0.5479, 0.5770] | 8.0863 [7.9186, 8.2575] |
| large | sefer_floor | YES | 551532544 / 149972992 | 0.2719 | -383.0 | -72.81% | 551550976 / 149964800 | 0.2719 | -383.0 | -72.81% | no breach | BREACH | 0.758 | 1.9629 [1.8936, 2.0348] | 28.1507 [27.7317, 28.5760] |
| wild | sefer_cache_off | YES | 120981504 / 97681408 | 0.8074 | -22.2 | -19.26% | 121028608 / 97699840 | 0.8072 | -22.2 | -19.28% | no breach | no breach | 0.280 | 1.3836 [1.3547, 1.4131] | 0.9689 [0.9569, 0.9810] |
| wild | sefer_pool_off | no | 120981504 / 121010176 | 1.0002 | +0.0 | +0.02% | 121028608 / 121006080 | 0.9998 | -0.0 | -0.02% | no breach | BREACH | 0.000 | 1.0452 [1.0246, 1.0662] | 0.7499 [0.7422, 0.7576] |
| wild | sefer_floor | YES | 120981504 / 97703936 | 0.8076 | -22.2 | -19.24% | 121028608 / 97728512 | 0.8075 | -22.2 | -19.25% | no breach | no breach | 0.279 | 1.3451 [1.3042, 1.3872] | 0.9643 [0.9455, 0.9834] |
| phase | sefer_cache_off | no | 310669312 / 304480256 | 0.9801 | -5.9 | -1.99% | 310628352 / 304496640 | 0.9803 | -5.8 | -1.97% | no breach | BREACH | 0.054 | 1.1014 [1.0928, 1.1101] | 0.5155 [0.5032, 0.5281] |
| phase | sefer_pool_off | no | 310669312 / 303892480 | 0.9782 | -6.5 | -2.18% | 310628352 / 303898624 | 0.9783 | -6.4 | -2.17% | no breach | BREACH | 0.059 | 1.0642 [1.0524, 1.0762] | 0.4917 [0.4892, 0.4943] |
| phase | sefer_floor | no | 310669312 / 297734144 | 0.9584 | -12.3 | -4.16% | 310628352 / 297725952 | 0.9585 | -12.3 | -4.15% | no breach | BREACH | 0.113 | 1.1083 [1.0788, 1.1386] | 0.5070 [0.4952, 0.5191] |
| grow1k | sefer_cache_off | no | 1102766080 / 1102743552 | 1.0000 | -0.0 | -0.00% | 1102774272 / 1102755840 | 1.0000 | -0.0 | -0.00% | no breach | no breach | 0.021 | 0.9115 [0.8455, 0.9827] | 0.3896 [0.3865, 0.3928] |
| grow1k | sefer_pool_off | no | 1102766080 / 1102733312 | 1.0000 | -0.0 | -0.00% | 1102774272 / 1102737408 | 1.0000 | -0.0 | -0.00% | no breach | no breach | 0.042 | 0.9316 [0.9102, 0.9535] | 0.3984 [0.3838, 0.4137] |
| grow1k | sefer_floor | no | 1102766080 / 1102784512 | 1.0000 | +0.0 | +0.00% | 1102774272 / 1102794752 | 1.0000 | +0.0 | +0.00% | no breach | no breach | -0.023 | 0.9376 [0.9149, 0.9609] | 0.3900 [0.3845, 0.3955] |
<!-- GENERATED:P613:boundary END -->

<!-- GENERATED:P613:anchors BEGIN -->
### Within-run anchors (GENERATED; P610 arms as within-run outcome-D anchors only -- NOT a re-sweep, no new conclusion about these arms)

| scenario | arm | substantial vs sefer (design SS3) | sefer med / arm med (mi blocks, bytes) | ratio (mi) | delta (mi, MiB) | delta (mi, %) | sefer med / arm med (sys blocks, bytes) | ratio (sys) | delta (sys, MiB) | delta (sys, %) | mem rule vs mi | mem rule vs sys | gap closure of sefer-sys (sys blocks) | time GM vs mi [95% CI] (info) | time GM vs sys [95% CI] (info) |
|---|---|---|---|---:|---:|---:|---|---:|---:|---:|---|---|---:|---|---|
| growmix | sefer_lean_pool | no | 1286666240 / 1286676480 | 1.0000 | +0.0 | +0.00% | 1286680576 / 1286653952 | 1.0000 | -0.0 | -0.00% | no breach | BREACH | 0.000 | 1.1183 [1.0762, 1.1620] | 0.4658 [0.4576, 0.4741] |
| growmix | sefer_lean_large | no | 1286666240 / 1286674432 | 1.0000 | +0.0 | +0.00% | 1286680576 / 1286674432 | 1.0000 | -0.0 | -0.00% | no breach | BREACH | 0.000 | 1.1057 [1.0743, 1.1381] | 0.4682 [0.4638, 0.4727] |
| regrow | sefer_lean_pool | no | 653438976 / 653436928 | 1.0000 | -0.0 | -0.00% | 653410304 / 653481984 | 1.0001 | +0.1 | +0.01% | no breach | BREACH | -0.001 | 1.0321 [0.9949, 1.0707] | 0.4569 [0.4550, 0.4588] |
| regrow | sefer_lean_large | no | 653438976 / 653367296 | 0.9999 | -0.1 | -0.01% | 653410304 / 653428736 | 1.0000 | +0.0 | +0.00% | no breach | BREACH | -0.000 | 1.0391 [1.0227, 1.0557] | 0.4561 [0.4504, 0.4618] |
| large | sefer_lean_pool | no | 551532544 / 551542784 | 1.0000 | +0.0 | +0.00% | 551550976 / 551555072 | 1.0000 | +0.0 | +0.00% | no breach | BREACH | -0.000 | 0.5530 [0.5415, 0.5647] | 8.0263 [7.7972, 8.2621] |
| large | sefer_lean_large | YES | 551532544 / 288720896 | 0.5235 | -250.6 | -47.65% | 551550976 / 288706560 | 0.5234 | -250.7 | -47.66% | no breach | BREACH | 0.496 | 1.6873 [1.6249, 1.7521] | 24.1805 [23.6325, 24.7413] |
| wild | sefer_lean_pool | no | 120981504 / 120997888 | 1.0001 | +0.0 | +0.01% | 121028608 / 121022464 | 0.9999 | -0.0 | -0.01% | no breach | BREACH | 0.000 | 1.0605 [1.0376, 1.0839] | 0.7457 [0.7375, 0.7540] |
| wild | sefer_lean_large | no | 120981504 / 112859136 | 0.9329 | -7.7 | -6.71% | 121028608 / 112828416 | 0.9322 | -7.8 | -6.78% | no breach | BREACH | 0.098 | 1.0685 [1.0492, 1.0883] | 0.7639 [0.7528, 0.7752] |
| phase | sefer_lean_pool | no | 310669312 / 308373504 | 0.9926 | -2.2 | -0.74% | 310628352 / 308408320 | 0.9929 | -2.1 | -0.71% | no breach | BREACH | 0.019 | 1.0510 [1.0367, 1.0656] | 0.4967 [0.4852, 0.5084] |
| phase | sefer_lean_large | no | 310669312 / 307759104 | 0.9906 | -2.8 | -0.94% | 310628352 / 307777536 | 0.9908 | -2.7 | -0.92% | no breach | BREACH | 0.025 | 1.0592 [1.0460, 1.0726] | 0.4955 [0.4895, 0.5016] |
| grow1k | sefer_lean_pool | no | 1102766080 / 1102782464 | 1.0000 | +0.0 | +0.00% | 1102774272 / 1102743552 | 1.0000 | -0.0 | -0.00% | no breach | no breach | 0.035 | 0.9367 [0.9193, 0.9543] | 0.3957 [0.3863, 0.4054] |
| grow1k | sefer_lean_large | no | 1102766080 / 1102747648 | 1.0000 | -0.0 | -0.00% | 1102774272 / 1102747648 | 1.0000 | -0.0 | -0.00% | no breach | no breach | 0.030 | 0.9420 [0.9065, 0.9788] | 0.3900 [0.3862, 0.3938] |
<!-- GENERATED:P613:anchors END -->

<!-- GENERATED:P613:mechanisms BEGIN -->
### Mechanism table (GENERATED; R26-4 / inverted R30-8 class: resolved configs + activation counters; medians over ALL 28 records of an arm in a scenario; boundary counters read from the judge's `p613_stack` oracle object, anchor counters from `p610_stack`, sefer counters from the judge's same-named top-level fields -- DIFFERENT judge fields, never pooled; DESCRIPTIVE -- no rule attaches)

Resolved configs (constant across each arm's 168/168 records; for boundary arms `cached_used_bytes` is excluded from the constant set because it varies post-run):

- sefer_cache_off resolved config (constant across 168/168 records): requested {"adaptive_pool_byte_cap_bytes":134217728,"adaptive_pool_segments":32,"budget_bytes":0,"headroom_bytes":268435456,"pool_byte_cap_bytes":16777216,"pool_segments":4} resolved_cache(ex-cached_used) {"headroom_bytes":268435456,"saved_budget_bytes":0} resolved_pool null
- sefer_pool_off resolved config (constant across 168/168 records): requested {"adaptive_pool_byte_cap_bytes":268435456,"adaptive_pool_segments":64,"budget_bytes":268435456,"headroom_bytes":268435456,"pool_byte_cap_bytes":0,"pool_segments":0} resolved_cache(ex-cached_used) {"headroom_bytes":268435456,"saved_budget_bytes":268435456} resolved_pool {"adaptive_pool_ceiling_segments":0,"pool_cap_segments":0}
- sefer_floor resolved config (constant across 168/168 records): requested {"adaptive_pool_byte_cap_bytes":268435456,"adaptive_pool_segments":64,"budget_bytes":0,"headroom_bytes":268435456,"pool_byte_cap_bytes":0,"pool_segments":0} resolved_cache(ex-cached_used) {"headroom_bytes":268435456,"saved_budget_bytes":0} resolved_pool {"adaptive_pool_ceiling_segments":0,"pool_cap_segments":0}
- sefer_lean_pool resolved config (constant across 168/168 records): requested {"adaptive_pool_byte_cap_bytes":16777216,"adaptive_pool_segments":4,"pool_byte_cap_bytes":16777216,"pool_segments":4} resolved {"adaptive_pool_ceiling_segments":4,"pool_cap_segments":4}
- sefer_lean_large resolved config (constant across 168/168 records): requested {"budget_bytes":67108864,"headroom_bytes":67108864} resolved {"effective_budget_bytes":67108864,"headroom_bytes":67108864,"saved_budget_bytes":67108864}

| scenario | arm | resolved config (constant) | conflicts_delta == 0 | median seg_reserved_delta | median seg_released_delta | median p381 large-cache hits | median small-pool reuses | median cached_used_bytes (post-run) | live_bytes | sefer median seg_reserved | sefer median seg_released | sefer median p381 hits | sefer median cached_used_bytes |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| growmix | sefer_cache_off | req {"adaptive_pool_byte_cap_bytes":134217728,"adaptive_pool_segments":32,"budget_bytes":0,"headroom_bytes":268435456,"pool_byte_cap_bytes":16777216,"pool_segments":4}; res_cache(ex-cu) {"headroom_bytes":268435456,"saved_budget_bytes":0}; res_pool null | 28/28 | 291 | 0 | 0 | 0 | 0 | 1073742617 | 291 | 0 | 0 | 0 |
| growmix | sefer_pool_off | req {"adaptive_pool_byte_cap_bytes":268435456,"adaptive_pool_segments":64,"budget_bytes":268435456,"headroom_bytes":268435456,"pool_byte_cap_bytes":0,"pool_segments":0}; res_cache(ex-cu) {"headroom_bytes":268435456,"saved_budget_bytes":268435456}; res_pool {"adaptive_pool_ceiling_segments":0,"pool_cap_segments":0} | 28/28 | 291 | 0 | 0 | 0 | 0 | 1073742617 | 291 | 0 | 0 | 0 |
| growmix | sefer_floor | req {"adaptive_pool_byte_cap_bytes":268435456,"adaptive_pool_segments":64,"budget_bytes":0,"headroom_bytes":268435456,"pool_byte_cap_bytes":0,"pool_segments":0}; res_cache(ex-cu) {"headroom_bytes":268435456,"saved_budget_bytes":0}; res_pool {"adaptive_pool_ceiling_segments":0,"pool_cap_segments":0} | 28/28 | 291 | 0 | 0 | 0 | 0 | 1073742617 | 291 | 0 | 0 | 0 |
| growmix | sefer_lean_pool | req {"adaptive_pool_byte_cap_bytes":16777216,"adaptive_pool_segments":4,"pool_byte_cap_bytes":16777216,"pool_segments":4}; res {"adaptive_pool_ceiling_segments":4,"pool_cap_segments":4} | 28/28 | 291 | 0 | 0 | 0 | n/a | n/a | 291 | 0 | 0 | 0 |
| growmix | sefer_lean_large | req {"budget_bytes":67108864,"headroom_bytes":67108864}; res {"effective_budget_bytes":67108864,"headroom_bytes":67108864,"saved_budget_bytes":67108864} | 28/28 | 291 | 0 | 0 | 0 | n/a | n/a | 291 | 0 | 0 | 0 |
| regrow | sefer_cache_off | req {"adaptive_pool_byte_cap_bytes":134217728,"adaptive_pool_segments":32,"budget_bytes":0,"headroom_bytes":268435456,"pool_byte_cap_bytes":16777216,"pool_segments":4}; res_cache(ex-cu) {"headroom_bytes":268435456,"saved_budget_bytes":0}; res_pool null | 28/28 | 146 | 102 | 0 | 0 | 0 | 536871028 | 146 | 102 | 0 | 0 |
| regrow | sefer_pool_off | req {"adaptive_pool_byte_cap_bytes":268435456,"adaptive_pool_segments":64,"budget_bytes":268435456,"headroom_bytes":268435456,"pool_byte_cap_bytes":0,"pool_segments":0}; res_cache(ex-cu) {"headroom_bytes":268435456,"saved_budget_bytes":268435456}; res_pool {"adaptive_pool_ceiling_segments":0,"pool_cap_segments":0} | 28/28 | 146 | 134 | 0 | 0 | 0 | 536871028 | 146 | 102 | 0 | 0 |
| regrow | sefer_floor | req {"adaptive_pool_byte_cap_bytes":268435456,"adaptive_pool_segments":64,"budget_bytes":0,"headroom_bytes":268435456,"pool_byte_cap_bytes":0,"pool_segments":0}; res_cache(ex-cu) {"headroom_bytes":268435456,"saved_budget_bytes":0}; res_pool {"adaptive_pool_ceiling_segments":0,"pool_cap_segments":0} | 28/28 | 146 | 134 | 0 | 0 | 0 | 536871028 | 146 | 102 | 0 | 0 |
| regrow | sefer_lean_pool | req {"adaptive_pool_byte_cap_bytes":16777216,"adaptive_pool_segments":4,"pool_byte_cap_bytes":16777216,"pool_segments":4}; res {"adaptive_pool_ceiling_segments":4,"pool_cap_segments":4} | 28/28 | 146 | 130 | 0 | 0 | n/a | n/a | 146 | 102 | 0 | 0 |
| regrow | sefer_lean_large | req {"budget_bytes":67108864,"headroom_bytes":67108864}; res {"effective_budget_bytes":67108864,"headroom_bytes":67108864,"saved_budget_bytes":67108864} | 28/28 | 146 | 102 | 0 | 0 | n/a | n/a | 146 | 102 | 0 | 0 |
| large | sefer_cache_off | req {"adaptive_pool_byte_cap_bytes":134217728,"adaptive_pool_segments":32,"budget_bytes":0,"headroom_bytes":268435456,"pool_byte_cap_bytes":16777216,"pool_segments":4}; res_cache(ex-cu) {"headroom_bytes":268435456,"saved_budget_bytes":0}; res_pool null | 28/28 | 4045 | 4040 | 0 | 0 | 0 | 1139356168 | 226 | 165 | 3819 | 591396864 |
| large | sefer_pool_off | req {"adaptive_pool_byte_cap_bytes":268435456,"adaptive_pool_segments":64,"budget_bytes":268435456,"headroom_bytes":268435456,"pool_byte_cap_bytes":0,"pool_segments":0}; res_cache(ex-cu) {"headroom_bytes":268435456,"saved_budget_bytes":268435456}; res_pool {"adaptive_pool_ceiling_segments":0,"pool_cap_segments":0} | 28/28 | 226 | 166 | 3819 | 0 | 591396864 | 1139356168 | 226 | 165 | 3819 | 591396864 |
| large | sefer_floor | req {"adaptive_pool_byte_cap_bytes":268435456,"adaptive_pool_segments":64,"budget_bytes":0,"headroom_bytes":268435456,"pool_byte_cap_bytes":0,"pool_segments":0}; res_cache(ex-cu) {"headroom_bytes":268435456,"saved_budget_bytes":0}; res_pool {"adaptive_pool_ceiling_segments":0,"pool_cap_segments":0} | 28/28 | 4045 | 4041 | 0 | 0 | 0 | 1139356168 | 226 | 165 | 3819 | 591396864 |
| large | sefer_lean_pool | req {"adaptive_pool_byte_cap_bytes":16777216,"adaptive_pool_segments":4,"pool_byte_cap_bytes":16777216,"pool_segments":4}; res {"adaptive_pool_ceiling_segments":4,"pool_cap_segments":4} | 28/28 | 226 | 165 | 3819 | 0 | n/a | n/a | 226 | 165 | 3819 | 591396864 |
| large | sefer_lean_large | req {"budget_bytes":67108864,"headroom_bytes":67108864}; res {"effective_budget_bytes":67108864,"headroom_bytes":67108864,"saved_budget_bytes":67108864} | 28/28 | 1023 | 1012 | 3022 | 0 | n/a | n/a | 226 | 165 | 3819 | 591396864 |
| wild | sefer_cache_off | req {"adaptive_pool_byte_cap_bytes":134217728,"adaptive_pool_segments":32,"budget_bytes":0,"headroom_bytes":268435456,"pool_byte_cap_bytes":16777216,"pool_segments":4}; res_cache(ex-cu) {"headroom_bytes":268435456,"saved_budget_bytes":0}; res_pool null | 28/28 | 4921 | 4899 | 0 | 0 | 0 | 270412639 | 313 | 227 | 4608 | 268435456 |
| wild | sefer_pool_off | req {"adaptive_pool_byte_cap_bytes":268435456,"adaptive_pool_segments":64,"budget_bytes":268435456,"headroom_bytes":268435456,"pool_byte_cap_bytes":0,"pool_segments":0}; res_cache(ex-cu) {"headroom_bytes":268435456,"saved_budget_bytes":268435456}; res_pool {"adaptive_pool_ceiling_segments":0,"pool_cap_segments":0} | 28/28 | 313 | 227 | 4608 | 0 | 268435456 | 270412639 | 313 | 227 | 4608 | 268435456 |
| wild | sefer_floor | req {"adaptive_pool_byte_cap_bytes":268435456,"adaptive_pool_segments":64,"budget_bytes":0,"headroom_bytes":268435456,"pool_byte_cap_bytes":0,"pool_segments":0}; res_cache(ex-cu) {"headroom_bytes":268435456,"saved_budget_bytes":0}; res_pool {"adaptive_pool_ceiling_segments":0,"pool_cap_segments":0} | 28/28 | 4921 | 4899 | 0 | 0 | 0 | 270412639 | 313 | 227 | 4608 | 268435456 |
| wild | sefer_lean_pool | req {"adaptive_pool_byte_cap_bytes":16777216,"adaptive_pool_segments":4,"pool_byte_cap_bytes":16777216,"pool_segments":4}; res {"adaptive_pool_ceiling_segments":4,"pool_cap_segments":4} | 28/28 | 313 | 227 | 4608 | 0 | n/a | n/a | 313 | 227 | 4608 | 268435456 |
| wild | sefer_lean_large | req {"budget_bytes":67108864,"headroom_bytes":67108864}; res {"effective_budget_bytes":67108864,"headroom_bytes":67108864,"saved_budget_bytes":67108864} | 28/28 | 471 | 433 | 4450 | 0 | n/a | n/a | 313 | 227 | 4608 | 268435456 |
| phase | sefer_cache_off | req {"adaptive_pool_byte_cap_bytes":134217728,"adaptive_pool_segments":32,"budget_bytes":0,"headroom_bytes":268435456,"pool_byte_cap_bytes":16777216,"pool_segments":4}; res_cache(ex-cu) {"headroom_bytes":268435456,"saved_budget_bytes":0}; res_pool null | 28/28 | 2817 | 2747 | 0 | 17 | 0 | 268653127 | 834 | 508 | 1983 | 1073741824 |
| phase | sefer_pool_off | req {"adaptive_pool_byte_cap_bytes":268435456,"adaptive_pool_segments":64,"budget_bytes":268435456,"headroom_bytes":268435456,"pool_byte_cap_bytes":0,"pool_segments":0}; res_cache(ex-cu) {"headroom_bytes":268435456,"saved_budget_bytes":268435456}; res_pool {"adaptive_pool_ceiling_segments":0,"pool_cap_segments":0} | 28/28 | 844 | 533 | 1983 | 0 | 1073741824 | 268653127 | 834 | 508 | 1983 | 1073741824 |
| phase | sefer_floor | req {"adaptive_pool_byte_cap_bytes":268435456,"adaptive_pool_segments":64,"budget_bytes":0,"headroom_bytes":268435456,"pool_byte_cap_bytes":0,"pool_segments":0}; res_cache(ex-cu) {"headroom_bytes":268435456,"saved_budget_bytes":0}; res_pool {"adaptive_pool_ceiling_segments":0,"pool_cap_segments":0} | 28/28 | 2827 | 2772 | 0 | 0 | 0 | 268653127 | 834 | 508 | 1983 | 1073741824 |
| phase | sefer_lean_pool | req {"adaptive_pool_byte_cap_bytes":16777216,"adaptive_pool_segments":4,"pool_byte_cap_bytes":16777216,"pool_segments":4}; res {"adaptive_pool_ceiling_segments":4,"pool_cap_segments":4} | 28/28 | 837 | 524 | 1983 | 8 | n/a | n/a | 834 | 508 | 1983 | 1073741824 |
| phase | sefer_lean_large | req {"budget_bytes":67108864,"headroom_bytes":67108864}; res {"effective_budget_bytes":67108864,"headroom_bytes":67108864,"saved_budget_bytes":67108864} | 28/28 | 1074 | 988 | 1743 | 17 | n/a | n/a | 834 | 508 | 1983 | 1073741824 |
| grow1k | sefer_cache_off | req {"adaptive_pool_byte_cap_bytes":134217728,"adaptive_pool_segments":32,"budget_bytes":0,"headroom_bytes":268435456,"pool_byte_cap_bytes":16777216,"pool_segments":4}; res_cache(ex-cu) {"headroom_bytes":268435456,"saved_budget_bytes":0}; res_pool null | 28/28 | 257 | 223 | 0 | 0 | 0 | 1073741824 | 257 | 223 | 0 | 0 |
| grow1k | sefer_pool_off | req {"adaptive_pool_byte_cap_bytes":268435456,"adaptive_pool_segments":64,"budget_bytes":268435456,"headroom_bytes":268435456,"pool_byte_cap_bytes":0,"pool_segments":0}; res_cache(ex-cu) {"headroom_bytes":268435456,"saved_budget_bytes":268435456}; res_pool {"adaptive_pool_ceiling_segments":0,"pool_cap_segments":0} | 28/28 | 257 | 255 | 0 | 0 | 0 | 1073741824 | 257 | 223 | 0 | 0 |
| grow1k | sefer_floor | req {"adaptive_pool_byte_cap_bytes":268435456,"adaptive_pool_segments":64,"budget_bytes":0,"headroom_bytes":268435456,"pool_byte_cap_bytes":0,"pool_segments":0}; res_cache(ex-cu) {"headroom_bytes":268435456,"saved_budget_bytes":0}; res_pool {"adaptive_pool_ceiling_segments":0,"pool_cap_segments":0} | 28/28 | 257 | 255 | 0 | 0 | 0 | 1073741824 | 257 | 223 | 0 | 0 |
| grow1k | sefer_lean_pool | req {"adaptive_pool_byte_cap_bytes":16777216,"adaptive_pool_segments":4,"pool_byte_cap_bytes":16777216,"pool_segments":4}; res {"adaptive_pool_ceiling_segments":4,"pool_cap_segments":4} | 28/28 | 257 | 251 | 0 | 0 | n/a | n/a | 257 | 223 | 0 | 0 |
| grow1k | sefer_lean_large | req {"budget_bytes":67108864,"headroom_bytes":67108864}; res {"effective_budget_bytes":67108864,"headroom_bytes":67108864,"saved_budget_bytes":67108864} | 28/28 | 257 | 223 | 0 | 0 | n/a | n/a | 257 | 223 | 0 | 0 |

sefer anchor (per scenario; sefer carries the production defaults):
- growmix: adaptive ceiling resolved [32] segments; resolved large-cache headroom [268435456] B; median seg_reserved 291, seg_released 0, p381 hits 0, cached_used_bytes 0 over 28 records
- regrow: adaptive ceiling resolved [32] segments; resolved large-cache headroom [268435456] B; median seg_reserved 146, seg_released 102, p381 hits 0, cached_used_bytes 0 over 28 records
- large: adaptive ceiling resolved [32] segments; resolved large-cache headroom [268435456] B; median seg_reserved 226, seg_released 165, p381 hits 3819, cached_used_bytes 591396864 over 28 records
- wild: adaptive ceiling resolved [32] segments; resolved large-cache headroom [268435456] B; median seg_reserved 313, seg_released 227, p381 hits 4608, cached_used_bytes 268435456 over 28 records
- phase: adaptive ceiling resolved [32] segments; resolved large-cache headroom [268435456] B; median seg_reserved 834, seg_released 508, p381 hits 1983, cached_used_bytes 1073741824 over 28 records
- grow1k: adaptive ceiling resolved [32] segments; resolved large-cache headroom [268435456] B; median seg_reserved 257, seg_released 223, p381 hits 0, cached_used_bytes 0 over 28 records
<!-- GENERATED:P613:mechanisms END -->

Observations (all pointing at the blocks above; the GENERATED `read` block below is the quotable summary):

- Dose dependence of the Large-cache axis (description, NOT a reconciliation of D): on the same cache axis, the P610 anchor `sefer_lean_large` (its P610 budget, listed in the GENERATED `mechanisms` block) and the boundary arm `sefer_cache_off` (budget zero, same block) show a monotone ordering in `large`, `wild` and `phase` — the less the cache retains, the lower the peak ("less retention, bigger drop") — and `sefer_floor` (cache off AND pool off) is indistinguishable from `sefer_cache_off` in `large` and `wild` (the GENERATED `boundary` block) while in `phase` `sefer_floor` sits BELOW `sefer_cache_off` (both arms stay under the design §3 bar there). `sefer_lean_large` is substantial in `large` only while `sefer_cache_off` is substantial in `large` and `wild` — the D form (a) fact printed in the GENERATED `outcome` block. This observation does NOT cancel D and does not re-label it; design §3 keeps D as the letter.

- `growmix`, `regrow` and the `grow1k` control: no arm of the grid moves the peak (the GENERATED `read` block prints the max deviation across all sefer-family arms and both comparators there, inside the ±0.05% band). HYPOTHESIS (marked; not established by this data): the peak in those scenarios is NOT held by retained-but-free memory at all — the decomposition block's `retained` column is at noise level there while the structural/System-overhead columns carry the mass — which would point at a lever class OUTSIDE the retention engine (the design §3 C-branch wording).

- Time (INFORMATIONAL ONLY): the boundary/anchor tables print the slot-estimator time columns with the standing caveat (GM of per-round block-mean log ratios, Student-t df = 6; NOT the owner's pairwise wording). `sefer_cache_off`'s time column is an UPPER bound of the §3.7.1 flag's cost because the arm also destroys slot reuse (design §2.1 caveat). No time verdict is made; the time/memory compromise is the owner's decision.

- Mechanisms: all three boundary arms RESOLVED their off-configs (the GENERATED `oracles` block: boundary R26-4 and inverted R30-8 rows complete; the pool-only arm carries the positive bind evidence), so the arms RAN with the reduced-retention configuration; the mechanism table shows the segment-turnover consequences (the cache-off arms reserve and release far more segments than `sefer` does in `large`/`wild`/`phase`, consistent with no cache absorbing the churn). DIFFERENT judge fields, never pooled.

## Read of the table

<!-- GENERATED:P613:read BEGIN -->
### Read of the table (GENERATED; computed from the SAME cells/tables the boundary, anchors, outcome and decomposition blocks print; the prose, OPEN_ITEMS cards and CHANGELOG may quote ONLY from this block)

- boundary arm sefer_cache_off: SUBSTANTIAL (design SS3) vs sefer in large, wild (large: vs mi -72.80% (-382.9 MiB), vs sys -72.80% (-382.9 MiB); wild: vs mi -19.26% (-22.2 MiB), vs sys -19.28% (-22.2 MiB)); within +/-0.05% of sefer in growmix, regrow, grow1k; outside the band but NOT substantial: phase: vs mi -1.99%, vs sys -1.97%; max |deviation| over the 12 scenario/comparator cells: 72.80%.
- boundary arm sefer_pool_off: not substantial in any breaching scenario; within +/-0.05% of sefer in growmix, regrow, large, wild, grow1k; outside the band but NOT substantial: phase: vs mi -2.18%, vs sys -2.17%; max |deviation| over the 12 scenario/comparator cells: 2.18%.
- boundary arm sefer_floor: SUBSTANTIAL (design SS3) vs sefer in large, wild (large: vs mi -72.81% (-383.0 MiB), vs sys -72.81% (-383.0 MiB); wild: vs mi -19.24% (-22.2 MiB), vs sys -19.25% (-22.2 MiB)); within +/-0.05% of sefer in growmix, regrow, grow1k; outside the band but NOT substantial: phase: vs mi -4.16%, vs sys -4.15%; max |deviation| over the 12 scenario/comparator cells: 72.81%.
- anchor arm sefer_lean_pool: not substantial in any breaching scenario; within +/-0.05% of sefer in growmix, regrow, large, wild, grow1k; outside the band but NOT substantial: phase: vs mi -0.74%, vs sys -0.71%; max |deviation| over the 12 scenario/comparator cells: 0.74%.
- anchor arm sefer_lean_large: SUBSTANTIAL (design SS3) vs sefer in large (large: vs mi -47.65% (-250.6 MiB), vs sys -47.66% (-250.7 MiB)); within +/-0.05% of sefer in growmix, regrow, grow1k; outside the band but NOT substantial: wild: vs mi -6.71%, vs sys -6.78%; phase: vs mi -0.94%, vs sys -0.92%; max |deviation| over the 12 scenario/comparator cells: 47.66%.
- growmix/regrow/grow1k (the scenarios where the P610 lean arms stayed within the band): max |deviation| across all 6 sefer-family arms and both comparators: 0.01%; none is substantial there.
- outcome letter (design SS3): D; D fired: sefer_cache_off substantial in large, wild but sefer_lean_large is not.
- D = stop and reconcile before any flag work; not overridden.
- H3 artifact guard: no boundary arm lowers the grow1k control (OK).
- growmix: sefer median 1286670336 B, floor median 1286666240 B, live_bytes 1073742617 B, sys median 1122729984 B, mi median 1218977792 B; DERIVED retained = sefer - floor = 4096 B (0.0 MiB), share of sefer peak (numerator = sefer - floor, denominator = sefer median) = 0.0003%; DERIVED gap closure (sefer - floor)/(sefer - sys) = 2/80049 = 0.0025%; DERIVED structural residual = floor - live = 212923623 B (203.1 MiB); DERIVED System overhead = sys - live = 48987367 B (46.7 MiB).
- regrow: sefer median 653422592 B, floor median 653443072 B, live_bytes 536871028 B, sys median 568705024 B, mi median 617390080 B; DERIVED retained = sefer - floor = -20480 B (-0.0 MiB), share of sefer peak (numerator = sefer - floor, denominator = sefer median) = -0.0031%; DERIVED gap closure (sefer - floor)/(sefer - sys) = -5/20683 = -0.0242%; DERIVED structural residual = floor - live = 116572044 B (111.2 MiB); DERIVED System overhead = sys - live = 31833996 B (30.4 MiB).
- large: sefer median 551540736 B, floor median 149968896 B, live_bytes 1139356168 B, sys median 21856256 B, mi median 1288028160 B; DERIVED retained = sefer - floor = 401571840 B (383.0 MiB), share of sefer peak (numerator = sefer - floor, denominator = sefer median) = 72.8091%; DERIVED gap closure (sefer - floor)/(sefer - sys) = 39216/51727 = 75.8134%; DERIVED structural residual = floor - live = -989387272 B (-943.6 MiB); DERIVED System overhead = sys - live = -1117499912 B (-1065.7 MiB). [END-TOUCH caveat SS1.1: live bound NOT tight]
- wild: sefer median 121016320 B, floor median 97714176 B, live_bytes 270412639 B, sys median 37584896 B, mi median 441327616 B; DERIVED retained = sefer - floor = 23302144 B (22.2 MiB), share of sefer peak (numerator = sefer - floor, denominator = sefer median) = 19.2554%; DERIVED gap closure (sefer - floor)/(sefer - sys) = 5689/20369 = 27.9297%; DERIVED structural residual = floor - live = -172698463 B (-164.7 MiB); DERIVED System overhead = sys - live = -232827743 B (-222.0 MiB). [END-TOUCH caveat SS1.1: live bound NOT tight]
- phase: sefer median 310663168 B, floor median 297730048 B, live_bytes 268653127 B, sys median 196050944 B, mi median 573468672 B; DERIVED retained = sefer - floor = 12933120 B (12.3 MiB), share of sefer peak (numerator = sefer - floor, denominator = sefer median) = 4.1631%; DERIVED gap closure (sefer - floor)/(sefer - sys) = 6315/55963 = 11.2842%; DERIVED structural residual = floor - live = 29076921 B (27.7 MiB); DERIVED System overhead = sys - live = -72602183 B (-69.2 MiB). [END-TOUCH caveat SS1.1: live bound NOT tight]
- grow1k: sefer median 1102774272 B, floor median 1102788608 B, live_bytes 1073741824 B, sys median 1101889536 B, mi median 1092665344 B; DERIVED retained = sefer - floor = -14336 B (-0.0 MiB), share of sefer peak (numerator = sefer - floor, denominator = sefer median) = -0.0013%; DERIVED gap closure (sefer - floor)/(sefer - sys) = -7/432 = -1.6204%; DERIVED structural residual = floor - live = 29046784 B (27.7 MiB); DERIVED System overhead = sys - live = 28147712 B (26.8 MiB).
<!-- GENERATED:P613:read END -->

## Conditional reading for the owner

- Recorded owner decision (2026-12-20, relayed by the parent task): **the §3.7.1 flag — immediate payload decommit of cached Large blocks while KEEPING the slots — will be made configurable, with DEFAULT ON; its design is ordered as a separate task (P619); this package only records the measured data.** The decision is recorded here as given; it is NOT an outcome letter of this run, does not change this report's letter (D stands as computed by the frozen tool), and the flag's default/value behavior is the P619 design's subject.

- Conditional reading (NOT the letter, NOT a recommendation): IF the owner reconciles the D contradiction as dose dependence of the cache axis (the observation above), then the design §3 A-conditions hold for the cache axis — `sefer_cache_off` substantial (>= 10% AND >= 16 MiB in both comparator block pairs) in the two scenarios printed in the GENERATED `outcome` block — and the §3.7.1 flag design was the branch the frozen rule would have taken absent D. The flag's expected memory win is BOUNDED by the boundary arm's win (never equated to it: the arm also destroys slot reuse, the flag keeps the slots) and its expected time cost is strictly below the boundary arm's — both to be re-verified by the flag's own future gate (design §3). NO outcome of this run changes any default; the default-ON value quoted above is the owner's decision, not this package's.

## Confounds and limits

- ONE VM, ONE host (identity in the GENERATED `host` block: THP `madvise`), one job, seed 1, scale 1. Every figure is within-run only; a second host is required before any statement stronger than "on the measured VM" (design §4).

- The R26-4/inverted-R30-8 oracles exist only in the `production internals bench-internals` build — the preregistered P610-style build deviation (slot README, "Preregistered build deviation"); `production`'s runtime composition is unchanged (identity features string in the GENERATED `oracles` block).

- `live_bytes` is a sampled point (LOWER bound on live-at-peak; design §2.3), and for `large`/`wild`/`phase` the design §1.1 end-touch caveat applies on top (requested live >> RSS-visible live). The `large` measured value sits outside the §1.1 fill interval (see the GENERATED `decomposition` block note); the published max includes the post-fill replacement samples — code reading, INFERRED.

- `sefer_pool_off` binds through the same-heap cache readback (the positive-bind evidence row of the GENERATED `oracles` block); the pool readbacks alone are 0 for both "pool off" and "no bound heap", and the pool axis has NO positive mechanism oracle where pooled reuse is already absent from `sefer` in a scenario (slot README "Oracles" softening note) — the pool arm's null memory result is a BOUND, not a proven mechanism null.

- mimalloc arrives via `libmimalloc-sys` from crates.io and its internals are unknowable here; "`sys` (Rust System) returns memory to the OS immediately" remains the P608 HYPOTHESIS marker; the `sys` rows are a reference point, not an explained mechanism (design §4).

- VmHWM is process-lifetime and continuous; every retention share derived from `live_bytes` is an upper bound (design §2.3).

- The time interval is the slot's estimator, not the owner's pairwise wording; time is informational only.

## What is NOT established

- The CAUSE of the D contradiction (why `sefer_cache_off` is substantial in `wild` while its same-axis anchor `sefer_lean_large` is not — the form (a) fact of the GENERATED `outcome` block) is NOT established; design §3 makes the reconciliation its own analysis task, and this report does not pre-commit one (the dose-dependence reading above is explicitly conditional).

- WHY the `growmix`/`regrow` peaks do not move under ANY arm (the structural-residual hypothesis above is a hypothesis; the decomposition block measures the split, not the mechanism).

- Whether the §3.7.1 flag achieves the boundary arm's memory win while keeping slots, or its time cost — bounded above by the arm, never measured here; the P619 design/implementation carries its own gate.

- Behavior under the installed `#[global_allocator]` chain, in real applications, on THP=`always`, on Windows, or on any second host.

- Any time verdict; the time/memory compromise is the owner's decision (design §3).

## Next steps (hypotheses only — no default recommendation)

- ORDERED BY THE OWNER (decision recorded above; not a hypothesis of this report): the §3.7.1 flag (immediate payload decommit of cached Large blocks, KEEPING the slots) proceeds as the separate P619 design task, configurable, DEFAULT ON. Its Documentation plan is design §3.5 verbatim (NOT duplicated here): rustdoc on the public surface (mechanism, units/range/clamp, default stated verbatim, when-to-enable citing the P613 measured scenarios, the measured trade-off figures quoted from THIS report's GENERATED blocks, interactions with the other retention knobs, `config_conflicts_total()` behavior), a README parameters row + "when to use" paragraph, a CHANGELOG entry, the three tests (default-behavior, boundary values, config-conflict), and the "flag documentation ready" acceptance checklist; the flag gets its own memory+time gate re-verifying the bound/cost statements above.

- HYPOTHESIS (design §3 D-branch): the D contradiction gets its own reconciliation analysis (within-run anchor comparison; no slot re-run) before any further retention work on the wild axis.

- HYPOTHESIS (design §3 C-branch wording, marked): for `growmix`/`regrow` the next lever class is OUTSIDE the retention engine — size-class layout, segment size/granularity, header footprint — as a separate design, NOT another retention sweep.

- HYPOTHESIS (design §4): a second-host replicate before any statement stronger than "on the measured VM".

## Do not repeat / revisit trigger

- Do NOT re-run the P613 slot on the same configuration: this run answers card 168's measurement question once (design §4 "Do not repeat": no arms after dispatch, no hosts pooled, no P610/P608 re-runs).

- Do NOT treat the two P610 anchor blocks as a re-sweep: they are within-run outcome-D references only (design §2.1).

- **Revisit trigger:** a change to the `production` bundle (`Cargo.toml`), to the judge's arm registry, or to any knob's default invalidates this measurement as "current default + tested knobs" — re-read design §2 and re-freeze §3 before any new dispatch; the owner's reconciliation outcome re-opens the D question; the P619 flag design/implementation runs under its own design + gate and does not re-enter this slot; a second host is required before anything stronger.
