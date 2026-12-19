measurement-only; runtime and defaults unchanged; `perf(runtime)` is not used.

# P609 — realloc x2 warm gap diagnosis through the installed `#[global_allocator]`: results (task #516)

## Scope

This report packages the P609 slot results (task #516; design task #506):
the preregistered diagnosis of the realloc x2 warm gap of `sefer` against
`mimalloc` through the REAL installed `#[global_allocator]`. Three
one-host CI jobs of the manual-only slot `docs/perf/p609/p609_slot.yml` on
the disposable carrier `p726-p609-slot-run1-20261219`: `realloc_x2_warm`
(primary), `realloc_x2_cold` (control), `realloc_x1p25` (control).
80 paired reps x 4 process-isolated arms per job, per-rep seed
`rep * 7 + 3`, one fresh process per (rep, arm); hosts are never pooled and
absolute times are never compared across jobs. This report is
measurement-only: it changes no runtime code and no default.

The slot tooling defect found by this run (the `identity` step's
`bin.sha256` parse defect, which made all three CI jobs conclude
`failure`) is fixed in `docs/perf/p609/p609_slot_tools.py` in this same
task; the fix and the offline re-evaluation are recorded below. No
measurement number in this report was produced by hand: every table is
printed by `docs/perf/p609/p609_results_digest.py` from the archived
artifact bytes.

## Allocator layer under test

The REAL installed `#[global_allocator]` reached through `std::alloc`
(`std::alloc::realloc` / `__rust_realloc`), the layer the P454 promotion
question applies to — no direct `SeferAlloc`/`HeapCore`/`AllocCore` method
calls. Four structurally separate example binaries, one `#[global_allocator]`
static per process, one fresh OS process per (rep, arm):
`sefer` (shipped defaults), `sefer_rmmin1`
(`huge_page_realloc_min_bytes(1 MiB)`, the P454 lever), `sefer_hpbmin1`
(`huge_page_block_min_bytes(1 MiB)` ONLY — the design's H1 discriminator),
and `mi` (the frozen P454 mimalloc binary, unchanged reference). The three
Sefer arms share the p609 judge copy of the frozen P454 judge; the workload
is the frozen P454 workload reused via `#[path]`. Diagnostic counters and
the fresh-advice observer are read strictly AFTER the timed region; times
include `bench-internals` instrumentation exactly as P454 reported.

## Identity (three one-host jobs; CI conclusion and the offline re-evaluation)

The carrier, the two distinct trees, the three run ids, the per-job hosts, the binary hashes and the honest CI-conclusion statement are in the GENERATED block; the identity-step CI failure is a slot-tooling defect (parse of `bin.sha256` path-form names), fixed in this task, and the oracle was re-evaluated offline on the same artifact bytes.

<!-- GENERATED:P609:identity BEGIN -->
### P609 slot run identity (GENERATED; three one-host jobs, never merged)

- slot commit: e2e47b8cc5da8e247054a7d8e3ca12abf10e5e06; slot tree: bb9be7d6aa7184f7af7cefbce06f08c2c57237bd (`git rev-parse e2e47b8cc5da8e247054a7d8e3ca12abf10e5e06^{tree}`)
- source commit (origin/main): f6f40e14cec623fe1569c1b4f853d2f0d43a4703; source tree: 6e9d61cc4bd726c4045b45666376cb6afc088c90 (`git rev-parse f6f40e14cec623fe1569c1b4f853d2f0d43a4703^{tree}`)
- the carrier differs from the source ONLY in .github/workflows/g1-leafpool-paired.yml (git diff --stat: 1 file changed, 241 insertions(+), 56 deletions(-)); the TWO trees are DISTINCT and recorded as distinct
- carrier: p726-p609-slot-run1-20261219; archive tag: archive/p726-p609-slot-run1-20261219; workflow: ubuntu-latest (manual dispatch)
- rustc: rustc 1.100.1 (20ddd0171 2026-11-25); Cargo.lock SHA-256: d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4
- warm job: run id 50550668594, artifact p609-realloc_x2_warm-50550668594-1, scenario realloc_x2_warm (primary), ONE host, hosts never pooled, absolute times never compared across jobs
  - host: AMD EPYC 9V74 80-Core Processor (4 logical cores); Linux 7.0.0-1024-azure x86_64 GNU/Linux; MemTotal:       16366604 kB
  - THP enabled: always [madvise] never; THP defrag: always defer defer+madvise [madvise] never
  - binary sha256 (from the artifact's bin.sha256): sefer d51ad80935deddc11b4c4a131b05c294e760012ca485a145092aca5d362497a6; sefer_rmmin1 4d2131cda0af082a9bbd245102ac310ff4abced366c149afcd7eab477207984b; sefer_hpbmin1 fa11d61257711d4f5a03bb5c7300ff4faa3471f29329927e794dd1a218909868; mimalloc 756e44de65abaf96ee60055a0aedb4f3a347073f391315d09d366fd6c9716112
  - identity oracle re-evaluated offline with the FIXED tool on the same artifact bytes: p609 identity ok: ['mimalloc', 'sefer', 'sefer_hpbmin1', 'sefer_rmmin1']
- cold job: run id 50550691100, artifact p609-realloc_x2_cold-50550691100-1, scenario realloc_x2_cold (control), ONE host, hosts never pooled, absolute times never compared across jobs
  - host: AMD EPYC 7763 64-Core Processor (4 logical cores); Linux 7.0.0-1024-azure x86_64 GNU/Linux; MemTotal:       16366600 kB
  - THP enabled: always [madvise] never; THP defrag: always defer defer+madvise [madvise] never
  - binary sha256 (from the artifact's bin.sha256): sefer d51ad80935deddc11b4c4a131b05c294e760012ca485a145092aca5d362497a6; sefer_rmmin1 4d2131cda0af082a9bbd245102ac310ff4abced366c149afcd7eab477207984b; sefer_hpbmin1 fa11d61257711d4f5a03bb5c7300ff4faa3471f29329927e794dd1a218909868; mimalloc a05cccd40e0f5f01617b9ee2315bfb80f811c9df4b35bb8efb766275479966fc
  - identity oracle re-evaluated offline with the FIXED tool on the same artifact bytes: p609 identity ok: ['mimalloc', 'sefer', 'sefer_hpbmin1', 'sefer_rmmin1']
- x1p25 job: run id 50550713661, artifact p609-realloc_x1p25-50550713661-1, scenario realloc_x1p25 (control), ONE host, hosts never pooled, absolute times never compared across jobs
  - host: INTEL(R) XEON(R) PLATINUM 8573C (4 logical cores); Linux 7.0.0-1024-azure x86_64 GNU/Linux; MemTotal:       16365584 kB
  - THP enabled: always [madvise] never; THP defrag: always defer defer+madvise [madvise] never
  - binary sha256 (from the artifact's bin.sha256): sefer d51ad80935deddc11b4c4a131b05c294e760012ca485a145092aca5d362497a6; sefer_rmmin1 4d2131cda0af082a9bbd245102ac310ff4abced366c149afcd7eab477207984b; sefer_hpbmin1 fa11d61257711d4f5a03bb5c7300ff4faa3471f29329927e794dd1a218909868; mimalloc eb2368c52623871aa8ea86e12fa68306f0a902a11536819f575a450689bdce34
  - identity oracle re-evaluated offline with the FIXED tool on the same artifact bytes: p609 identity ok: ['mimalloc', 'sefer', 'sefer_hpbmin1', 'sefer_rmmin1']
- CI job conclusion: FAILURE for all three runs -- caused by the bin.sha256 parse defect in the identity step (p609_slot_tools.py compared sha256sum-format PATHS `target/p609-<scenario>/bin/<name>` against bare names); all earlier steps (smoke, 80x4 rotation, validate 320 records, reduce) were green and artifacts were uploaded (if: always()). The identity oracle re-evaluated OFFLINE with the FIXED tool on the same artifact bytes passes for all three jobs; the CI failure status is the tool defect, not a measurement defect, and is NOT masked here
<!-- GENERATED:P609:identity END -->

### Oracles

<!-- GENERATED:P609:oracles_realloc_x2_warm BEGIN -->
### Oracles realloc_x2_warm (GENERATED; O1/O2/O3 hard-asserted per record by the frozen p609_slot_tools.validate; numerators/denominators inline)

- grid: 320 records = 80 paired reps x 4 arms; 320 unique (rep, arm) keys; per-rep seed == rep * 7 + 3 in all 4 arms; process isolation one_arm_per_process
- O1 config (R26-4): requested == resolved == process tuple, zero conflict deltas, for every Sefer arm in every record (validator-enforced; sefer_hpbmin1 resolved min_bytes 1048576, huge_page_realloc_min_bytes null)
- O2 rmmin1 activation: ReallocMove fresh-advice attempts > 0 in 80/80 records of sefer_rmmin1 (denominator 80); plain-sefer arms carry 80/80 records with 0 attempts (advice_applicable false)
- O3 path census (sefer): realloc_calls == derived chain steps 16 in 80/80 records; inplace + move_dest_large_realloc_move == derived Large steps 5 in 80/80 records (SMALL_MAX=258752)
- anon_huge_pages_kib: integer >= 0 on linux in every Sefer record (coverage proxy, NOT a fault count)
- identity (post-dispatch VOID oracle, fixed tool, offline): PASS on the archived bin.sha256 + machine.txt bytes
<!-- GENERATED:P609:oracles_realloc_x2_warm END -->

<!-- GENERATED:P609:oracles_realloc_x2_cold BEGIN -->
### Oracles realloc_x2_cold (GENERATED; O1/O2/O3 hard-asserted per record by the frozen p609_slot_tools.validate; numerators/denominators inline)

- grid: 320 records = 80 paired reps x 4 arms; 320 unique (rep, arm) keys; per-rep seed == rep * 7 + 3 in all 4 arms; process isolation one_arm_per_process
- O1 config (R26-4): requested == resolved == process tuple, zero conflict deltas, for every Sefer arm in every record (validator-enforced; sefer_hpbmin1 resolved min_bytes 1048576, huge_page_realloc_min_bytes null)
- O2 rmmin1 activation: ReallocMove fresh-advice attempts > 0 in 80/80 records of sefer_rmmin1 (denominator 80); plain-sefer arms carry 80/80 records with 0 attempts (advice_applicable false)
- O3 path census (sefer): realloc_calls == derived chain steps 16 in 80/80 records; inplace + move_dest_large_realloc_move == derived Large steps 5 in 80/80 records (SMALL_MAX=258752)
- anon_huge_pages_kib: integer >= 0 on linux in every Sefer record (coverage proxy, NOT a fault count)
- identity (post-dispatch VOID oracle, fixed tool, offline): PASS on the archived bin.sha256 + machine.txt bytes
<!-- GENERATED:P609:oracles_realloc_x2_cold END -->

<!-- GENERATED:P609:oracles_realloc_x1p25 BEGIN -->
### Oracles realloc_x1p25 (GENERATED; O1/O2/O3 hard-asserted per record by the frozen p609_slot_tools.validate; numerators/denominators inline)

- grid: 320 records = 80 paired reps x 4 arms; 320 unique (rep, arm) keys; per-rep seed == rep * 7 + 3 in all 4 arms; process isolation one_arm_per_process
- O1 config (R26-4): requested == resolved == process tuple, zero conflict deltas, for every Sefer arm in every record (validator-enforced; sefer_hpbmin1 resolved min_bytes 1048576, huge_page_realloc_min_bytes null)
- O2 rmmin1 activation: ReallocMove fresh-advice attempts > 0 in 0/80 records of sefer_rmmin1 (denominator 80); plain-sefer arms carry 80/80 records with 0 attempts (advice_applicable false)
- O3 path census (sefer): realloc_calls == derived chain steps 32 in 80/80 records; inplace + move_dest_large_realloc_move == derived Large steps 0 in 80/80 records (SMALL_MAX=258752)
- anon_huge_pages_kib: integer >= 0 on linux in every Sefer record (coverage proxy, NOT a fault count)
- identity (post-dispatch VOID oracle, fixed tool, offline): PASS on the archived bin.sha256 + machine.txt bytes
<!-- GENERATED:P609:oracles_realloc_x1p25 END -->

## Ratios (per job; never pooled)

<!-- GENERATED:P609:ratios_realloc_x2_warm BEGIN -->
### Ratios realloc_x2_warm (GENERATED; paired per-rep log-ratio geometric mean, Student-t 95% interval, df = 79; numerator/denominator named per row; ratios within this one job only, hosts and jobs never pooled)

| ratio | role | point [95% interval] |
|---|---|---:|
| sefer_hpbmin1/sefer | primary | 0.5121 [0.5069; 0.5173] |
| sefer_hpbmin1/sefer_rmmin1 | primary | 0.9762 [0.9658; 0.9868] |
| sefer_rmmin1/sefer | context | 0.5246 [0.5200; 0.5291] |
| sefer/mi | context | 2.8516 [2.7625; 2.9435] |
| sefer_hpbmin1/mi | context | 1.4602 [1.4139; 1.5081] |
<!-- GENERATED:P609:ratios_realloc_x2_warm END -->

<!-- GENERATED:P609:ratios_realloc_x2_cold BEGIN -->
### Ratios realloc_x2_cold (GENERATED; paired per-rep log-ratio geometric mean, Student-t 95% interval, df = 79; numerator/denominator named per row; ratios within this one job only, hosts and jobs never pooled)

| ratio | role | point [95% interval] |
|---|---|---:|
| sefer_hpbmin1/sefer | informational | 0.5572 [0.5471; 0.5675] |
| sefer_hpbmin1/sefer_rmmin1 | informational | 0.9740 [0.9571; 0.9913] |
| sefer_rmmin1/sefer | context | 0.5721 [0.5647; 0.5795] |
| sefer/mi | context | 1.1843 [1.1548; 1.2145] |
| sefer_hpbmin1/mi | context | 0.6599 [0.6409; 0.6795] |
<!-- GENERATED:P609:ratios_realloc_x2_cold END -->

<!-- GENERATED:P609:ratios_realloc_x1p25 BEGIN -->
### Ratios realloc_x1p25 (GENERATED; paired per-rep log-ratio geometric mean, Student-t 95% interval, df = 79; numerator/denominator named per row; ratios within this one job only, hosts and jobs never pooled)

| ratio | role | point [95% interval] |
|---|---|---:|
| sefer_hpbmin1/sefer | informational | 0.9824 [0.9536; 1.0120] |
| sefer_hpbmin1/sefer_rmmin1 | informational | 0.9853 [0.9551; 1.0164] |
| sefer_rmmin1/sefer | context | 0.9970 [0.9697; 1.0252] |
| sefer/mi | context | 0.3546 [0.3424; 0.3671] |
| sefer_hpbmin1/mi | context | 0.3483 [0.3347; 0.3625] |
<!-- GENERATED:P609:ratios_realloc_x1p25 END -->

## Memory and THP coverage proxy

<!-- GENERATED:P609:memory_thp_realloc_x2_warm BEGIN -->
### Memory and THP coverage proxy realloc_x2_warm (GENERATED; median peak RSS per arm over 80 reps; AnonHugePages medians are a coverage proxy, explicitly NOT a fault count)

| arm | median peak RSS (MiB) | median anon_huge_pages_kib |
|---|---:|---:|
| sefer | 5.1 | 0.0 |
| sefer_rmmin1 | 7.1 | 4096.0 |
| sefer_hpbmin1 | 7.1 | 4096.0 |
| mi | 20.6 | n/a (frozen p454 record carries no field) |
<!-- GENERATED:P609:memory_thp_realloc_x2_warm END -->

<!-- GENERATED:P609:memory_thp_realloc_x2_cold BEGIN -->
### Memory and THP coverage proxy realloc_x2_cold (GENERATED; median peak RSS per arm over 80 reps; AnonHugePages medians are a coverage proxy, explicitly NOT a fault count)

| arm | median peak RSS (MiB) | median anon_huge_pages_kib |
|---|---:|---:|
| sefer | 5.1 | 0.0 |
| sefer_rmmin1 | 7.1 | 4096.0 |
| sefer_hpbmin1 | 7.1 | 4096.0 |
| mi | 20.6 | n/a (frozen p454 record carries no field) |
<!-- GENERATED:P609:memory_thp_realloc_x2_cold END -->

<!-- GENERATED:P609:memory_thp_realloc_x1p25 BEGIN -->
### Memory and THP coverage proxy realloc_x1p25 (GENERATED; median peak RSS per arm over 80 reps; AnonHugePages medians are a coverage proxy, explicitly NOT a fault count)

| arm | median peak RSS (MiB) | median anon_huge_pages_kib |
|---|---:|---:|
| sefer | 3.3 | 0.0 |
| sefer_rmmin1 | 3.3 | 0.0 |
| sefer_hpbmin1 | 3.3 | 0.0 |
| mi | 10.6 | n/a (frozen p454 record carries no field) |
<!-- GENERATED:P609:memory_thp_realloc_x1p25 END -->

## Path census

<!-- GENERATED:P609:census_realloc_x2_warm BEGIN -->
### Path census realloc_x2_warm (GENERATED; per-arm medians over 80 reps; derived O3 expectations: realloc_calls == 16, inplace + move_dest_large_realloc_move == 5)

| arm | realloc_calls | inplace | move_dest_large_realloc_move | fresh-advice attempts |
|---|---:|---:|---:|---:|
| sefer | 16.0 | 3.0 | 2.0 | 0.0 |
| sefer_rmmin1 | 16.0 | 3.0 | 2.0 | 1.0 |
| sefer_hpbmin1 | 16.0 | 3.0 | 2.0 | 1.0 |
| mi | n/a | n/a | n/a | null (no Sefer observer) |
<!-- GENERATED:P609:census_realloc_x2_warm END -->

<!-- GENERATED:P609:census_realloc_x2_cold BEGIN -->
### Path census realloc_x2_cold (GENERATED; per-arm medians over 80 reps; derived O3 expectations: realloc_calls == 16, inplace + move_dest_large_realloc_move == 5)

| arm | realloc_calls | inplace | move_dest_large_realloc_move | fresh-advice attempts |
|---|---:|---:|---:|---:|
| sefer | 16.0 | 3.0 | 2.0 | 0.0 |
| sefer_rmmin1 | 16.0 | 3.0 | 2.0 | 1.0 |
| sefer_hpbmin1 | 16.0 | 3.0 | 2.0 | 1.0 |
| mi | n/a | n/a | n/a | null (no Sefer observer) |
<!-- GENERATED:P609:census_realloc_x2_cold END -->

<!-- GENERATED:P609:census_realloc_x1p25 BEGIN -->
### Path census realloc_x1p25 (GENERATED; per-arm medians over 80 reps; derived O3 expectations: realloc_calls == 32, inplace + move_dest_large_realloc_move == 0)

| arm | realloc_calls | inplace | move_dest_large_realloc_move | fresh-advice attempts |
|---|---:|---:|---:|---:|
| sefer | 32.0 | 0.0 | 0.0 | 0.0 |
| sefer_rmmin1 | 32.0 | 0.0 | 0.0 | 0.0 |
| sefer_hpbmin1 | 32.0 | 0.0 | 0.0 | 0.0 |
| mi | n/a | n/a | n/a | null (no Sefer observer) |
<!-- GENERATED:P609:census_realloc_x1p25 END -->

## Preregistered criteria vs outcome (by the letter)

<!-- GENERATED:P609:decision_warm BEGIN -->
### Preregistered decision criteria C1-C5, realloc_x2_warm (GENERATED; thresholds frozen in the design BEFORE any data; priority C1 > C2 > C3 > C4, else the C5 residual; re-evaluated by the FIXED p609_slot_tools.reduce with the cold job's plain-sefer fresh-advice census median 0.0 as the C2 argument -- the runner summary ran without it and both evaluations give the same verdicts)

Note on the criterion LETTER vs the descriptive picture: C1's hpbmin1/rmmin1 interval is [0.9658; 0.9868] (GENERATED ratios_realloc_x2_warm) -- 1.0 is NOT inside it (0.9868 < 1.0), so the preregistered C1 does NOT fire despite all three descriptive components pointing the same way; the runner's printed C1 line claimed "covers 1.0" unconditionally -- that was a PRINT defect (the criterion logic always checked coverage correctly), fixed in p609_slot_tools.py in this task; verdicts are NOT fitted.

- C1 (H1, destination-span THP): hpbmin1/sefer point 0.5121 upper 0.5173 <= 0.6; hpbmin1/rmmin1 [0.9658; 0.9868] does NOT cover 1.0; median AnonHugePages sefer 0.0 KiB, hpbmin1 4096.0 KiB -> does not fire
- C2 (H1b, cache-inherited policy): median warm sefer census 0.0 vs cold census median 0.0 -> does not fire
- C3 (H2, missed in-place): share of sefer warm reps with realloc_inplace == 0 is 0.000 >= 0.95, derived Large steps 5 >= 1 -> does not fire
- C4 (H3, fresh-reservation cost): median sefer census 0.0 > 1, sefer/rmmin1 lower CI 1.8899 > 1.0 -> does not fire
- C5 residual: NO criterion fired -> the cause is NOT in the sefer-side mechanisms enumerated in the design; write the residual into OPEN_ITEMS with the per-rep counter table. NO default change is authorized by ANY outcome; both knobs stay opt-in.
<!-- GENERATED:P609:decision_warm END -->

## Digest vs runner summary crosscheck

<!-- GENERATED:P609:summary_crosscheck BEGIN -->
### Digest vs runner summary crosscheck (GENERATED; the recomputed frozen reduce against the archived p609_summary.md of each job, line by line)

- realloc_x2_warm: 1 line differs -- exactly the C1 print line (artifact: "covers 1.0" unconditionally; fixed tool: "does NOT cover 1.0"); the C1 verdict ("does not fire") is IDENTICAL; every other line byte-matches
- realloc_x2_cold: 0 lines differ (byte-identical)
- realloc_x1p25: 0 lines differ (byte-identical)
<!-- GENERATED:P609:summary_crosscheck END -->

## Descriptive observations (SEPARATE from the preregistered verdicts)

The following are OBSERVATIONS read off the GENERATED blocks above; none of
them is a causal conclusion, and the preregistered criteria above were
frozen before any data and are applied by their letter, not by how
suggestive these observations are.

- The `sefer_hpbmin1` arm reproduces the `sefer_rmmin1` effect on both x2
  jobs: the warm `hpbmin1/sefer` ratio (GENERATED `ratios_realloc_x2_warm`)
  and the warm `rmmin1/sefer` ratio are close, and the warm
  `hpbmin1/rmmin1` interval sits just below 1.0 — OBSERVATION, not proof of
  a shared mechanism; per the preregistered letter the interval does NOT
  cover 1.0, so criterion C1 does not fire.
- The same convergence appears on the cold control job (GENERATED
  `ratios_realloc_x2_cold`), and on the x1p25 control job both knob arms are
  indistinguishable from plain `sefer` (GENERATED
  `ratios_realloc_x1p25`) — the knob effects are x2-chain-specific, as in
  P454.
- The THP coverage proxy (median `anon_huge_pages_kib`, GENERATED
  `memory_thp_*`) shows plain `sefer` at 0 KiB against 4096 KiB for BOTH
  knob arms on both x2 jobs, and 0 KiB for all Sefer arms on x1p25 —
  AnonHugePages is a coverage PROXY, not a fault count, and this is an
  observation, not an established cause.
- The path census (GENERATED `census_*`) is identical across the three
  Sefer arms: same in-place count, same move destination counts, and the
  fresh-advice observer fires exactly once per rep in each knob arm and
  never in plain `sefer` — the arms differ in the ADVICE they place on the
  destination spans, not in the realloc path shape. The explicit
  between-arm mechanism delta (numerator/denominator from GENERATED
  `census_realloc_x2_warm`): knob arms minus plain `sefer` = +1
  fresh-advice attempt per rep (each knob arm 1 per rep vs plain `sefer` 0
  per rep), while realloc_calls, inplace and move-destination medians are
  identical (+0) across all Sefer arms — the treatment delta is advice-only
  at the measured layer. Delta statement, explicit: `sefer_rmmin1` minus
  `sefer` = +1 fresh-advice attempt per rep; `sefer_hpbmin1` minus `sefer`
  = +1 fresh-advice attempt per rep; `sefer_hpbmin1` minus `sefer_rmmin1`
  = +0 on every census field (GENERATED `census_realloc_x2_warm`).
- Peak-RSS medians (GENERATED `memory_thp_*`) are essentially identical
  between the two knob arms on each x2 job and no dual-rule breach fires in
  any job (artifact `slot_summary-*.md` tables).

The letter-vs-picture divergence is stated plainly: by the preregistered
letter, C1 fails only on its interval-coverage component (the warm
`hpbmin1/rmmin1` upper bound lies below 1.0), while the other two C1
components and the descriptive picture above all point toward the
destination-span THP policy. Changing the frozen threshold to make C1 fire
would be fitting to the data and is NOT done; whether the C1 letter should
be revisited for a FUTURE preregistration is an owner decision, not made
here.

## Confounds and limits

- ONE host per job and THREE different hosts (see the GENERATED `identity`
  block): hosts are never pooled, ratios are within one job only, and
  absolute times are never compared across jobs — cross-job statements in
  this report are made only on ratio-like, per-job quantities.
- n = 80 paired reps per arm per job; the CI widths are what they are
  (GENERATED `ratios_*`); no cross-job noise term exists, so any warm-vs-
  cold comparison across two different hosts inherits host variance that is
  NOT measured.
- Direct-realloc layer only: the workload drives `std::alloc::realloc`
  growth chains; nothing here measures application-shaped allocation mixes.
- mimalloc internals are unknowable in this repo (`libmimalloc-sys` fetched
  from crates.io, not vendored): `mi` is a fixed reference, and every
  mimalloc-side mechanism claim in the design is explicitly public-knowledge
  only.
- `AnonHugePages` from `/proc/self/smaps_rollup` is a coverage proxy read
  after the timed region — it is NOT a page-fault counter, and no per-step
  fault count exists in this slot.
- All thresholds (C1-C5) were frozen in the design BEFORE any data; the
  criterion evaluation above is the frozen letter, and the descriptive
  picture is kept separate from it (see the divergence note in the decision
  block and in Descriptive observations).
- The warm job's runner summary was produced without the C2 cold-census
  argument; this digest re-evaluates the decision table WITH the cold job's
  plain-sefer census median, and both evaluations give the same verdicts
  (GENERATED `decision_warm`, `summary_crosscheck`).

## What is NOT established

- The CAUSE of the warm x2 gap: by the preregistered letter, NO criterion
  fired (C5 residual) — the cause is NOT established to be in the
  sefer-side mechanisms the design enumerated, and it is NOT established to
  be elsewhere either. The descriptive THP-coverage and knob-convergence
  observations above do NOT convert C1 into a fired criterion.
- Anything mimalloc-internal (mremap usage, span recycling, advice
  settings) — public knowledge only, not verified in this repo.
- That AnonHugePages coverage translates into fault-granularity cost: it is
  a proxy; no fault counter was measured.
- Any default change: no outcome of this slot authorizes one; both THP
  knobs stay opt-in (P454 owner decision), and defaults are unchanged.
- Whether the C1 letter's interval-coverage component is the right
  preregistration for a future run — that is a design question for the
  owner, not decided by this report.

## Next steps (each a HYPOTHESIS, none a conclusion)

- H1-family residual (hypothesis): the destination-span THP policy remains
  the leading descriptive candidate for the warm gap — the knob arms
  converge with plain-sefer THP coverage at 0 KiB and knob arms at full
  coverage on the x2 chains — but the preregistered letter did not fire, so
  this stays a hypothesis to be re-preregistered (with a C1 letter whose
  coverage component owner-reviewed) before any further run.
- H1b/H3 cache-state questions (hypotheses): the warm fresh-advice census
  of plain `sefer` was 0 attempts/rep with moves still happening, i.e. the
  census cannot separate cache-hit from fresh move destinations at this
  arm set; any next preregistration should consider a census that
  distinguishes them.
- The C5 residual's registered next input is the per-rep counter table
  (archived raw JSONL, GENERATED `census_*`); no new measurement is
  authorized by this report alone.

## Do not repeat / revisit trigger

- Do NOT re-run the same 4-arm x 3-scenario P609 matrix as a standalone
  question again: it is measured and archived here; a next measurement
  needs a NEW preregistration whose criteria letter the owner has
  explicitly reviewed (in particular the C1 interval-coverage component).
- Do NOT pool hosts across jobs; do NOT compare absolute times across jobs
  (one host per job, different hosts).
- Do NOT sample smaps or counters inside the timed region.
- Do NOT rerun `phase` (P454 do-not-repeat; the knob never activates there).
- Revisit when: the realloc path, either THP knob's decision logic, or the
  judge workload changes; or when a residual mechanism is proposed and
  accepted by the owner for a new preregistration; or when the archived
  identity defect analysis is superseded (e.g. if the CI-side identity step
  is re-run with the fixed tool).

## Evidence

- Raw archive + manifest: `docs/perf/p609/results/` (`manifest.json`, `sidecars.sha256`; `raw.jsonl` stored as deterministic gzip per the raw-log size policy; sidecars byte-identical; `bin/` binaries not archived, their sha256 recorded).
- Digest: `docs/perf/p609/p609_results_digest.py` (default / `--check` / `--selftest` / `--pack --src`); summary CSV `docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS_summary.csv`.
- Design: `docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_DESIGN.md`; slot: `docs/perf/p609/p609_slot.yml` + `docs/perf/p609/p609_slot_tools.py`.
