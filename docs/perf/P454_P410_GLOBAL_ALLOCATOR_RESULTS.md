# P454/P410 — installed `#[global_allocator]` slot results: measurement-only; runtime and defaults unchanged; `perf(runtime)` not used

## Scope

Measurement-only report for the P454 slot runs (design `docs/perf/P454_P410_GLOBAL_ALLOCATOR_DESIGN.md`; slot `docs/perf/p454/p454_slot.yml`): paired timing and peak-RSS comparison of `sefer` vs `mi` (and the `sefer_rmmin1` knob arm) under the installed `#[global_allocator]` path. **Measurement-only: runtime code, defaults, APIs and shipped behavior are unchanged; no default change is authorized or recommended by this report** — `perf(runtime)` was not used, and no default flip is proposed. No allocator code was executed locally; the archived binaries are NOT committed (their sha256 per job is in `bin-<scenario>.sha256` and `manifest.json`) and were never run from artifacts.

Every table below is reproduced verbatim from the fail-closed digest `docs/perf/p454/p454_results_digest.py` (default mode, `python -B -I -X utf8`), which first re-runs the FROZEN slot `validate` + `reduce` (imported from `docs/perf/p454/p454_slot_tools.py`, never copied) on the packed archive `docs/perf/p454/results/` and cross-checks the recomputed numbers line-by-line against the archived slot summaries (`slot_summary-<scenario>.md`) BEFORE any number is printed. No table is hand-written. Companion CSV: `docs/perf/P454_P410_GLOBAL_ALLOCATOR_RESULTS_summary.csv` (written by the same digest run). Archive layout and reproduction commands: `docs/perf/p454/results/README.md`.

## Allocator layer under test

Observed through the installed `#[global_allocator]` via `std::alloc` — three process-isolated binaries (one per arm: `sefer`, `sefer_rmmin1`, `mi`), one process per rep (240 unique pids per job; GENERATED `oracles_*`): **not** direct `SeferAlloc` method calls. Every conclusion here applies to the global-allocator path only.

## Identity

<!-- GENERATED:P454-P410:identity BEGIN -->
### P454 slot run identity (GENERATED; two runs, four jobs, never merged)

- timing run id: 50249790312 (jobs realloc_x2_cold, realloc_x2_warm, realloc_x1p25)
- guard run id: 50249795581 (job phase)
- slot commit: c613a3b19ae2993a632b235201a8fa8996947414; slot tree: 42e9021ade99e3497a3bc9965cc2bac74dcd7ffb (`git rev-parse c613a3b19ae2993a632b235201a8fa8996947414^{tree}`)
- source commit (origin/main): 4ae307623807b7f4e642ab2c7bb262d950f0c48e; source tree: 8231c739584ba7e3e51da3167184b4b84a61affb (`git rev-parse 4ae307623807b7f4e642ab2c7bb262d950f0c48e^{tree}`)
- the TWO trees are DISTINCT and are recorded as distinct
- carrier: p698-p454-slot-run1-20261218; archive tag: archive/p698-p454-slot-run1-20261218; runner label: ubuntu-latest
- cargo_lock_sha256: d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4
- one host per job (machine-<job>.txt); jobs are NEVER merged into one measurement:
  - realloc_x2_cold: INTEL(R) XEON(R) PLATINUM 8573C (4 logical cores); kernel Linux 7.0.0-1024-azure x86_64 GNU/Linux; rustc rustc 1.100.1 (20ddd0171 2026-11-25); THP enabled=madvise, defrag=madvise; MemTotal 16365584 kB
  - realloc_x2_warm: AMD EPYC 9V74 80-Core Processor (4 logical cores); kernel Linux 7.0.0-1024-azure x86_64 GNU/Linux; rustc rustc 1.100.1 (20ddd0171 2026-11-25); THP enabled=madvise, defrag=madvise; MemTotal 16366600 kB
  - realloc_x1p25: AMD EPYC 9V74 80-Core Processor (4 logical cores); kernel Linux 7.0.0-1024-azure x86_64 GNU/Linux; rustc rustc 1.100.1 (20ddd0171 2026-11-25); THP enabled=madvise, defrag=madvise; MemTotal 16366604 kB
  - phase: AMD EPYC 7763 64-Core Processor (4 logical cores); kernel Linux 7.0.0-1024-azure x86_64 GNU/Linux; rustc rustc 1.100.1 (20ddd0171 2026-11-25); THP enabled=madvise, defrag=madvise; MemTotal 16366600 kB
<!-- GENERATED:P454-P410:identity END -->

One GitHub Actions timing run (50249790312) plus one guard run (50249795581); slot commit `c613a3b19ae2993a632b235201a8fa8996947414` (slot tree from the GENERATED `identity` block, quoted verbatim there) vs source commit `4ae307623807b7f4e642ab2c7bb262d950f0c48e` from `origin/main` — both `git rev-parse <sha>^{tree}`-verified, and the GENERATED `identity` block records the two trees as DISTINCT. Carrier `p698-p454-slot-run1-20261218`, preserved as archive tag `archive/p698-p454-slot-run1-20261218`. Each job ran on its OWN host (GENERATED `identity`): cold job on Intel Xeon Platinum 8573C; warm and x1p25 jobs on separate AMD EPYC 9V74 VMs; phase guard job on AMD EPYC 7763. Hosts are NOT merged across jobs — every table is per-job.

## Preregistered criteria vs outcome

Owner criterion (frozen before data): the upper bound of the paired 95% CI of `sefer_rmmin1/sefer` must be ≤ 1.00 **on the warm x2 timing job AND on the phase guard job**. From the GENERATED blocks (quoted verbatim):

- warm x2 (GENERATED `ratios_realloc_x2_warm`): `sefer_rmmin1/sefer 0.4720 [0.4671; 0.4768]` — upper 0.4768 ≤ 1.00 → **MET** (CSV verdict `upper<=1.00:yes`).
- phase guard (GENERATED `ratios_phase`): `sefer_rmmin1/sefer 0.9985 [0.9932; 1.0039]` — upper 1.0039 > 1.00 → **NOT MET** (CSV verdict `upper<=1.00:no`; the slot's own summary row reads `| sefer_rmmin1/sefer | primary | 0.9985 [0.9932; 1.0039] | no |`).

Outcome: the owner criterion is MET on warm and NOT MET on phase. Consequence: **no default recommendation; the rmmin1 knob stays opt-in; the default remains None (unchanged)**.

<!-- GENERATED:P454-P410:oracles_realloc_x2_cold BEGIN -->
### Oracles: realloc_x2_cold (kind `timing`, run 50249790312; GENERATED)

- grid: 240 = 80 reps x 3 arms
- unique process pids: 240/240
- R26-4 config identity (requested==resolved==process): 160/160 Sefer records (requested == resolved == process; numerator = records passing, denominator = all Sefer records)
- R26-4 conflict deltas == 0: 160/160 Sefer records with config_conflicts_delta == 0 AND tuple_conflicts_delta == 0
- R30-8 rmmin1 ReallocMove activation: positive reps 80/80 (numerator = reps with rmmin1 ReallocMove advice attempts > 0, denominator = 80 reps); rule: count > 0 required; counts min 1, max 1
- paired seed formula: 80/80 reps with seed == rep * 7 + 3 in all 3 arms (sefer seeds 10..563)
- paired checksum: 80/80 reps with identical checksum across arms
- paired ops: 80/80 reps with identical ops across arms
- mi absent observer stays null: 80/80 mi records with null observer (never 0)
<!-- GENERATED:P454-P410:oracles_realloc_x2_cold END -->

<!-- GENERATED:P454-P410:ratios_realloc_x2_cold BEGIN -->
### Time ratios: realloc_x2_cold (GENERATED; paired geometric mean of per-rep ns_per_op log ratios, Student-t 95%, df = 79, tcrit = 1.990450; identical to the slot reduce output)

| ratio | point [95% interval] |
|---|---:|
| sefer_rmmin1/sefer | 0.7622 [0.7502; 0.7743] |
| sefer_rmmin1/mi | 0.4482 [0.4358; 0.4609] |
| sefer/mi | 0.5880 [0.5726; 0.6039] |

Header-ratio arithmetic asserted by this digest: (sefer_rmmin1/sefer) x (sefer/mi) == sefer_rmmin1/mi (geometric means of nested log ratios multiply; verified per job before printing), and ns_per_op == wall_ns/ops in every record.
<!-- GENERATED:P454-P410:ratios_realloc_x2_cold END -->

<!-- GENERATED:P454-P410:rss_realloc_x2_cold BEGIN -->
### Peak RSS: realloc_x2_cold (GENERATED; medians over 80 reps; identical to the slot reduce output)

| arm | median peak RSS (MiB) | ratio vs sefer | delta vs sefer (MiB) |
|---|---:|---:|---:|
| sefer | 5.1 | 1.0000 | +0.0 |
| sefer_rmmin1 | 7.1 | 1.3917 | +2.0 |
| mi | 20.6 | 4.0337 | +15.5 |
<!-- GENERATED:P454-P410:rss_realloc_x2_cold END -->

<!-- GENERATED:P454-P410:oracles_realloc_x2_warm BEGIN -->
### Oracles: realloc_x2_warm (kind `timing`, run 50249790312; GENERATED)

- grid: 240 = 80 reps x 3 arms
- unique process pids: 240/240
- R26-4 config identity (requested==resolved==process): 160/160 Sefer records (requested == resolved == process; numerator = records passing, denominator = all Sefer records)
- R26-4 conflict deltas == 0: 160/160 Sefer records with config_conflicts_delta == 0 AND tuple_conflicts_delta == 0
- R30-8 rmmin1 ReallocMove activation: positive reps 80/80 (numerator = reps with rmmin1 ReallocMove advice attempts > 0, denominator = 80 reps); rule: count > 0 required; counts min 1, max 1
- paired seed formula: 80/80 reps with seed == rep * 7 + 3 in all 3 arms (sefer seeds 10..563)
- paired checksum: 80/80 reps with identical checksum across arms
- paired ops: 80/80 reps with identical ops across arms
- mi absent observer stays null: 80/80 mi records with null observer (never 0)
<!-- GENERATED:P454-P410:oracles_realloc_x2_warm END -->

<!-- GENERATED:P454-P410:ratios_realloc_x2_warm BEGIN -->
### Time ratios: realloc_x2_warm (GENERATED; paired geometric mean of per-rep ns_per_op log ratios, Student-t 95%, df = 79, tcrit = 1.990450; identical to the slot reduce output)

| ratio | point [95% interval] |
|---|---:|
| sefer_rmmin1/sefer | 0.4720 [0.4671; 0.4768] |
| sefer_rmmin1/mi | 1.3650 [1.3129; 1.4191] |
| sefer/mi | 2.8921 [2.7837; 3.0047] |

Header-ratio arithmetic asserted by this digest: (sefer_rmmin1/sefer) x (sefer/mi) == sefer_rmmin1/mi (geometric means of nested log ratios multiply; verified per job before printing), and ns_per_op == wall_ns/ops in every record.
<!-- GENERATED:P454-P410:ratios_realloc_x2_warm END -->

<!-- GENERATED:P454-P410:rss_realloc_x2_warm BEGIN -->
### Peak RSS: realloc_x2_warm (GENERATED; medians over 80 reps; identical to the slot reduce output)

| arm | median peak RSS (MiB) | ratio vs sefer | delta vs sefer (MiB) |
|---|---:|---:|---:|
| sefer | 5.1 | 1.0000 | +0.0 |
| sefer_rmmin1 | 7.1 | 1.3914 | +2.0 |
| mi | 20.6 | 4.0344 | +15.5 |
<!-- GENERATED:P454-P410:rss_realloc_x2_warm END -->

<!-- GENERATED:P454-P410:oracles_realloc_x1p25 BEGIN -->
### Oracles: realloc_x1p25 (kind `timing`, run 50249790312; GENERATED)

- grid: 240 = 80 reps x 3 arms
- unique process pids: 240/240
- R26-4 config identity (requested==resolved==process): 160/160 Sefer records (requested == resolved == process; numerator = records passing, denominator = all Sefer records)
- R26-4 conflict deltas == 0: 160/160 Sefer records with config_conflicts_delta == 0 AND tuple_conflicts_delta == 0
- R30-8 rmmin1 ReallocMove activation: positive reps 0/80 (numerator = reps with rmmin1 ReallocMove advice attempts > 0, denominator = 80 reps); rule: count == 0 required; counts min 0, max 0
- paired seed formula: 80/80 reps with seed == rep * 7 + 3 in all 3 arms (sefer seeds 10..563)
- paired checksum: 80/80 reps with identical checksum across arms
- paired ops: 80/80 reps with identical ops across arms
- mi absent observer stays null: 80/80 mi records with null observer (never 0)
<!-- GENERATED:P454-P410:oracles_realloc_x1p25 END -->

<!-- GENERATED:P454-P410:ratios_realloc_x1p25 BEGIN -->
### Time ratios: realloc_x1p25 (GENERATED; paired geometric mean of per-rep ns_per_op log ratios, Student-t 95%, df = 79, tcrit = 1.990450; identical to the slot reduce output)

| ratio | point [95% interval] |
|---|---:|
| sefer_rmmin1/sefer | 0.9176 [0.8971; 0.9385] |
| sefer_rmmin1/mi | 1.0061 [0.9759; 1.0372] |
| sefer/mi | 1.0965 [1.0649; 1.1290] |

Header-ratio arithmetic asserted by this digest: (sefer_rmmin1/sefer) x (sefer/mi) == sefer_rmmin1/mi (geometric means of nested log ratios multiply; verified per job before printing), and ns_per_op == wall_ns/ops in every record.
<!-- GENERATED:P454-P410:ratios_realloc_x1p25 END -->

<!-- GENERATED:P454-P410:rss_realloc_x1p25 BEGIN -->
### Peak RSS: realloc_x1p25 (GENERATED; medians over 80 reps; identical to the slot reduce output)

| arm | median peak RSS (MiB) | ratio vs sefer | delta vs sefer (MiB) |
|---|---:|---:|---:|
| sefer | 3.3 | 1.0000 | +0.0 |
| sefer_rmmin1 | 3.3 | 0.9959 | -0.0 |
| mi | 10.6 | 3.2064 | +7.3 |
<!-- GENERATED:P454-P410:rss_realloc_x1p25 END -->

<!-- GENERATED:P454-P410:oracles_phase BEGIN -->
### Oracles: phase (kind `guard`, run 50249795581; GENERATED)

- grid: 240 = 80 reps x 3 arms
- unique process pids: 240/240
- R26-4 config identity (requested==resolved==process): 160/160 Sefer records (requested == resolved == process; numerator = records passing, denominator = all Sefer records)
- R26-4 conflict deltas == 0: 160/160 Sefer records with config_conflicts_delta == 0 AND tuple_conflicts_delta == 0
- R30-8 rmmin1 ReallocMove activation: positive reps 0/80 (numerator = reps with rmmin1 ReallocMove advice attempts > 0, denominator = 80 reps); rule: numeric, no threshold (guard); counts min 0, max 0
- paired seed formula: 80/80 reps with seed == rep * 7 + 3 in all 3 arms (sefer seeds 10..563)
- paired checksum: 80/80 reps with identical checksum across arms
- paired ops: 80/80 reps with identical ops across arms
- mi absent observer stays null: 80/80 mi records with null observer (never 0)
<!-- GENERATED:P454-P410:oracles_phase END -->

<!-- GENERATED:P454-P410:ratios_phase BEGIN -->
### Time ratios: phase (GENERATED; paired geometric mean of per-rep ns_per_op log ratios, Student-t 95%, df = 79, tcrit = 1.990450; identical to the slot reduce output)

| ratio | point [95% interval] |
|---|---:|
| sefer_rmmin1/sefer | 0.9985 [0.9932; 1.0039] |
| sefer_rmmin1/mi | 1.1925 [1.1860; 1.1992] |
| sefer/mi | 1.1943 [1.1863; 1.2024] |

Header-ratio arithmetic asserted by this digest: (sefer_rmmin1/sefer) x (sefer/mi) == sefer_rmmin1/mi (geometric means of nested log ratios multiply; verified per job before printing), and ns_per_op == wall_ns/ops in every record.
<!-- GENERATED:P454-P410:ratios_phase END -->

<!-- GENERATED:P454-P410:rss_phase BEGIN -->
### Peak RSS: phase (GENERATED; medians over 80 reps; identical to the slot reduce output)

| arm | median peak RSS (MiB) | ratio vs sefer | delta vs sefer (MiB) |
|---|---:|---:|---:|
| sefer | 297.5 | 1.0000 | +0.0 |
| sefer_rmmin1 | 297.5 | 1.0000 | -0.0 |
| mi | 546.5 | 1.8370 | +249.0 |
<!-- GENERATED:P454-P410:rss_phase END -->

## Descriptive observations (observation separate from conclusion; numbers only from the GENERATED blocks above, quoted verbatim)

- Warm x2 and phase: `sefer` is slower than `mi` — GENERATED `ratios_realloc_x2_warm` shows `sefer/mi 2.8921 [2.7837; 3.0047]` and GENERATED `ratios_phase` shows `sefer/mi 1.1943 [1.1863; 1.2024]` (both intervals entirely above 1).
- Cold x2: `sefer` is faster than `mi` — GENERATED `ratios_realloc_x2_cold` shows `sefer/mi 0.5880 [0.5726; 0.6039]`.
- RSS: `mi`'s median peak RSS exceeds `sefer`'s on every job (GENERATED `rss_*` tables: e.g. phase `mi 546.5` vs `sefer 297.5`). The slot's "dual-rule breach" row in `slot_summary-phase.md` therefore refers to **`mi` relative to `sefer`** (a breach by the mi arm), NOT to any `sefer` memory breach.
- The rmmin1 knob activated in the x2 timing jobs' rmmin1 arm (GENERATED `oracles_realloc_x2_cold`/`oracles_realloc_x2_warm`: `positive reps 80/80`) and did not activate in x1p25/phase (GENERATED `oracles_realloc_x1p25`, `oracles_phase`: `positive reps 0/80`).

## Session-rule table (sefer vs mi)

Owner session rule — time parity upper ≤ 1.10; RSS-ratio breach iff ratio > 1.10 AND delta > 64 MiB. This is the **owner session rule, not a preregistered P454 criterion**. In the phase row the breach is `mi`'s (mi ratio/delta vs sefer), not a sefer memory breach.

<!-- GENERATED:P454-P410:session_rule BEGIN -->
### Owner session rule: sefer vs mi (GENERATED; owner session rule, NOT a preregistered P454 criterion)

Time: upper bound of the paired 95% CI of sefer/mi (session parity bound 1.10). Memory: median peak-RSS ratio sefer/mi with signed delta; breach iff ratio > 1.10 AND delta > 64 MiB (the dual rule as stated by the owner for sefer-vs-mi sessions). Each job ran on its OWN host; rows are per-job, never pooled.

| job | sefer/mi time upper | parity <= 1.10 | median RSS ratio sefer/mi | delta (MiB) | breach (ratio>1.10 AND delta>64 MiB) |
|---|---:|---|---:|---:|---|
| realloc_x2_cold | 0.6039 | yes | 4.0337 | +15.5 | no |
| realloc_x2_warm | 3.0047 | no | 4.0344 | +15.5 | no |
| realloc_x1p25 | 1.1290 | no | 3.2064 | +7.3 | no |
| phase | 1.2024 | no | 1.8370 | +249.0 | YES |
<!-- GENERATED:P454-P410:session_rule END -->

## Confounds and limits

- One host per job; different hosts across jobs (GENERATED `identity`). **No cross-job conclusions** are drawn; rows are per-job and never pooled.
- n=80 paired reps per job; per-rep seed `seed == rep * 7 + 3` (GENERATED `oracles_*`).
- CI widths here are heuristic — paired per-rep log ratios on a shared CI runner; **the CI width itself is not a result**.
- Same-host classes but different VM instances may differ in noise; the phase job is a guard run, not a timing run.

## What is NOT established

- Anything about other hosts, other THP modes (e.g. THP=always), or pooled behavior across hosts.
- The knob's effect on real applications (the workload is the slot's synthetic judge only).
- The cause of the `sefer`/`mi` gap on warm x2 (GENERATED `ratios_realloc_x2_warm`) — **not investigated** here; the numbers are descriptive.

## Next steps (hypotheses only; not conclusions)

- Hypothesis: the warm x2 gap could be allocator-size-class behavior under the installed global-allocator path; testing it would require a dedicated slot.
- Hypothesis: rmmin1's phase non-activation (GENERATED `oracles_phase`) is workload-conditional; a phase-like workload with reallocation churn might activate it.
- These are hypotheses for future slots; nothing here authorizes a change.

## Do not repeat / revisit trigger

This exact configuration has been measured; **do not re-run on the same config**. Revisit only when the realloc path, the knob, or the judge workload changes — a new slot with a new preregistration would then be required.
