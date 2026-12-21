# P617 realloc x2 warm kernel/fault split — slot results (run 2 + two SS8(a) repeats)

Verdict: **D in all three valid runs** — in-run contradiction with the P609 archived reference; by the frozen letter priority D is evaluated FIRST on Job W and suppresses X/Y/Z', so no split letter exists for this package (design §3.1/§3.2). The run 1 dispatch (50677777549) is VOID before any verdict: the O3 judge rejected it (post-timer `proc_stats` read inside the realloc-counter window; see `docs/perf/p617/results/README.md`); run 2 is the first valid dispatch of the SAME slot definition, rep1 and rep2 are its two SS8(a) repeats.

Hand-written constants of this report (checked by `docs/perf/p617/p617_results_digest.py check` with exact occurrence counts OUTSIDE the GENERATED blocks): run ids run2 = 50691168885, rep1 = 50691815439, rep2 = 50692457976, void run 1 = 50677777549; source commit 9ca4ff3c2f779e76625152b48f39341c4a78c538, carrier commit 2c9783ee8c4881157a4aca1584f226b655c0415c; anchor window [0.98, 1.02]; thresholds 0.90 / 1.10 / 0.50 / 100 ms / 0.20; P609 archived reference values 0.5121, 1.4602, 2.8516. Everything else — every table, interval, split, gate verdict and hash — lives in the GENERATED blocks below; the hand-written figures outside the GENERATED blocks are: the constants listed in this paragraph (each checked with exact occurrence counts against values derived from the frozen SLOT constants / the manifest); the compressed/uncompressed archive size ranges quoted in the open-questions section (checked verbatim against manifest-computed values); the three explicitly listed derived figures (the repeat-job CPU-class chain in the open-questions section and the adequacy-gate fail counters in the NOT-settled section, each checked against recomputed data with exact occurrence counts); and the hand-written data claims — the size-range sentence in the open-questions section and the parenthetical in the adequacy section that rep1 passes the wall sub-gate while its width is n/a — which are readings of the manifest / the GENERATED:ss8 per-run verdicts rather than independently recomputed. Nothing in the tables is hand-typed.

## Procedure SS8(a)

Design §2.4, verbatim:

> Within each job the `sefer_control/sefer` paired 95% interval must lie in
> [0.98, 1.02] (the P607/P615 anchor window,
> `docs/perf/P615_LARGE_DENSE_FAULT_PATH_SLOT_DESIGN.md:69`,
> `docs/perf/p615/p615_slot.yml:50-51,55-58`). If it leaves the window: re-dispatch
> THIS SAME slot definition up to two additional repeats (same commit, same
> arm list) as separate runs; if the anchor still fails, that job's time
> verdict is UNKNOWN (job W) and the split verdict is Z' (job R, §3). Arms are
> never added after dispatch; no host is pooled.

Application: run 2 (50691168885) is the first VALID dispatch; its Job W anchor left the window, so the two allowed repeats of the same definition (same commit, same arm list) were dispatched — rep1 (50691815439) and rep2 (50692457976) — after which SS8(a) is exhausted. Per §2.4, a Job W anchor that still fails after the repeats makes the Job W time verdict UNKNOWN; the split side of §2.4 refers to job R after ITS anchor procedure, and every Job R anchor in this package is inside the window (GENERATED:ss8), so no Job R repeat was ever owed. Trigger (iv) is the literal §2.4 wording — the anchor being outside the window "after the §2.4 repeats" — and it FIRES in Job W of all three runs.

Two readings, same letter. The P615 results report (`docs/perf/P615_LARGE_DENSE_FAULT_PATH_SLOT_RESULTS.md`, Procedure SS8(a)) distinguishes two readings, quoted there verbatim: R-A — "the design's per-job control gate" — reads "each job's control anchor (`sefer_control`/`sefer` CI in [0.98, 1.02]) is read from its own artifact; the primary dispatch is run 1", and the repeats "are reported descriptively and are never pooled or used to replace the primary"; R-B — "stricter; NOT adopted" there — says "a control failure in ANY dispatch downgrades that scenario's time verdict to UNKNOWN". P615 adopted the R-A reading because design §3 gates the claim on the per-job control anchor. Applied here (run 1 VOID, so the first VALID dispatch — run 2 — stands in as the primary): under R-A the primary run 2 carries the verdict, its Job W anchor is outside [0.98, 1.02], §2.4 trigger (iv) FIRES → D; the two repeats are never pooled and cannot replace the primary. Under R-B the outcome is D as well: a control failure in ANY dispatch (all three Job W anchors fail) downgrades the time verdict, and the frozen D-first priority still issues D. And under any third reading, stricter or softer, the letter is still D in every run, because trigger (ii) (sefer_hpbmin1/mi upper <= 1.10) fires on Job W data in all three runs independently of the anchor, and D is evaluated FIRST and suppresses X/Y/Z' (design §3.1). The per-run trigger values are in GENERATED:ratios_W_*; the conclusion is stated once: at each of the readings the outcome letter is D.

Consistency check: the digest actually re-runs the frozen slot tooling on real data — `p617_results_digest.py` imports `p617_slot_tools.py` by path (unmodified) and calls `SLOT.reduce_both` on the unpacked warm/repeat raw streams of each run; the resulting `OUTCOME:` verdict line is archived verbatim in the GENERATED:ss8 block and asserted consistent with the recomputed D triggers (reduce_both prints `OUTCOME: D` for all three runs). Independently, the digest recomputation is cross-checked against the archived per-job `reducer.txt` programmatically: the six ratio rows per job and the control anchors (point/interval/PASS-FAIL rounded to the reducer figures), the D triggers, the split S point/interval, the adequacy gate with its per-arm wall medians (cross-checked against the frozen `reduce_both` output), the residual reproduction and the tentative letter; the oracle lines O1–O4 are parsed back and eight of their scalars are compared against the frozen `SLOT` constants and structural denominators (`JOB_BUDGET`, `JOB_REPEAT`, `n_steps`, `n_large_steps`, REPS, census_den), with the O3 "N/M" numerators checked against the constant denominator rather than against recomputed census counts. The grid line is only parsed (fail-closed if absent) — its three numbers are NOT re-compared; the regime-SHAPE verdict and the identity/hosts figures are re-printed without a `reducer.txt` comparison.

## What is established / NOT established

- Established (by these data only): the D triggers and the D-first letter D in all three valid runs, the per-run control anchors, the Job R split intervals and gate verdicts, and the recomputed oracle facts — all in the GENERATED blocks below.
- NOT established / limits — the allocator layer: "The REAL installed `#[global_allocator]` reached through `std::alloc`" (design, "Allocator layer under test", verbatim fragment) is a DESIGN STATEMENT, backed in the records only by the self-recorded `entrypoint` string written by the judge itself; the data do not independently prove the layer. Also limits, not findings: ONE host per job and hosted runner VMs (constraints of the slot); hosts and jobs are never pooled; every figure is within its own job. The passports are per job, not per run (GENERATED:hosts).
- NOT established — transfer to the P609 single-chain window: the design scopes any X/Y split verdict to the repeated regime; §3.2 states an X letter "is NOT, by itself, a verdict about the archived P609 single-chain residual". Nothing here licenses reading the Job R split as a claim about the P609 window.
- NOT changed — defaults: "No outcome changes any default, threshold, shipped behavior, `Cargo.toml` feature, or knob default" (design §3.2); both THP minimum handles stay opt-in.
- NOT settled — Job R stability across runs: the repeated-window wall medians and the Job R ratios differ across the three runs (GENERATED:ratios_R_*); the three repeat jobs ran on three different CPU classes (passports in GENERATED:hosts; that the CPU class is the cause is INFERRED, not proven, and the digest never pools the runs). The design's own revisit trigger anticipates exactly this: "Revisit when the realloc path, either THP knob's decision logic, the judge workload, the record form, or the host class changes" (design §6).
- Units note: the per-arm wall medians in the GENERATED:ratios_R_* blocks are MILLISECONDS; the frozen `reduce_both` output labels that line `wall_ns` — an inherited label quirk of the frozen `p617_slot_tools.py` (left unmodified by this package); the digest parses that line back, asserts it equals the recomputed medians and prints the corrected unit.
- NOT met — Job R adequacy in all three runs: the FULL resolution gate (every arm's median repeated-window wall >= 100 ms AND the bootstrap CI-width sub-gate, width n/a counted as FAIL) fails 3/3; the wall sub-gate alone fails 2/3 (rep1 passes wall but its width is n/a). Per-run verdicts and the summary line are computed in GENERATED:ss8; any future split reading must clear this gate.

## Open owner questions

1. Scope of D: design §3.1 pre-registers D as "a contradiction flag for the owner to re-scope, NOT a defect conclusion" (on different host classes the magnitudes may legitimately differ). The owner decides the re-scoping before any next slot; the digest only records that all three runs agree on D.
2. Artifact storage policy: CLAUDE.md counts tiers by UNCOMPRESSED size while the P613/P619 packers guard the COMPRESSED archive size; P613/P619 disclosed the same tension. This package fits BOTH readings (per-archive compressed 28374–30733 B; per-archive uncompressed 950.5–962.1 KiB, each member individually tier 2 and gzip-compressed inside its tar.gz — see results/README.md; both ranges are --check-verified against the manifest). The package nevertheless keeps the question of revisiting the policy open; it does not claim the tension is resolved in general.
3. Repeat-job host classes differ ACROSS runs (EPYC 7763 → 8573C → EPYC 9V45) while every warm job stayed on EPYC 7763 (GENERATED:hosts). The design revisit trigger "…the record form, or the host class changes" has therefore formally fired WITHIN one package. Recommendation to the owner: treat cross-run Job R comparisons as non-evidence (the design already forbids pooling) and require a single host class for any future split-carrying dispatch.

## Package files

- `docs/perf/p617/p617_results_digest.py` — the digest (build / check / selftest).
- `docs/perf/p617/p617_pack_results.py` — the deterministic packer (archives + manifest; separate file per the P619 precedent — the digest is near the 1000-line repo limit; `--selftest`).
- `docs/perf/p617/results/` — six deterministic tar.gz archives + `manifest.sha256.json` + `README.md`.
- `docs/perf/P617_REALLOC_X2_WARM_KERNEL_FAULT_SPLIT_SLOT_RESULTS.md` — this report.
- `docs/perf/P617_REALLOC_X2_WARM_KERNEL_FAULT_SPLIT_SLOT_RESULTS_summary.csv` — summary CSV (written ONLY by the digest).
- Design: `docs/perf/P617_REALLOC_X2_WARM_KERNEL_FAULT_SPLIT_SLOT_DESIGN.md`; frozen tooling: `docs/perf/p617/p617_slot_tools.py`; slot: `docs/perf/p617/p617_slot.yml`.

<!-- GENERATED:P617:identity BEGIN -->
### P617 slot runs identity (GENERATED; one CI job per archive, one host per job; jobs and runs never pooled; every figure within its own job; recomputed from the six committed archives + manifest.sha256.json)

- run2: run id 50691168885; archives p617-run2-warm.tar.gz / p617-run2-repeat.tar.gz; host.txt member sha256 42c4e48425f813d7fba669f8f09c035e088889854fe6d980288b28e2820fc5c2; both jobs' machine.txt git HEAD = carrier commit 2c9783ee8c4881157a4aca1584f226b655c0415c (asserted); dispatch seed 617; features `production internals bench-internals`; rustc `rustc 1.100.1 (20ddd0171 2026-11-25)`; Cargo.lock sha256 d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4; frozen validation line Job W: p617 validation ok: 400 records, kind=timing scenario=realloc_x2_warm schema=p617-global-allocator-record v2; Job R: p617 validation ok: 400 records, kind=timing scenario=realloc_x2_warm_repeat schema=p617-global-allocator-record v2
- rep1: run id 50691815439; archives p617-rep1-warm.tar.gz / p617-rep1-repeat.tar.gz; host.txt member sha256 42c4e48425f813d7fba669f8f09c035e088889854fe6d980288b28e2820fc5c2; both jobs' machine.txt git HEAD = carrier commit 2c9783ee8c4881157a4aca1584f226b655c0415c (asserted); dispatch seed 617; features `production internals bench-internals`; rustc `rustc 1.100.1 (20ddd0171 2026-11-25)`; Cargo.lock sha256 d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4; frozen validation line Job W: p617 validation ok: 400 records, kind=timing scenario=realloc_x2_warm schema=p617-global-allocator-record v2; Job R: p617 validation ok: 400 records, kind=timing scenario=realloc_x2_warm_repeat schema=p617-global-allocator-record v2
- rep2: run id 50692457976; archives p617-rep2-warm.tar.gz / p617-rep2-repeat.tar.gz; host.txt member sha256 42c4e48425f813d7fba669f8f09c035e088889854fe6d980288b28e2820fc5c2; both jobs' machine.txt git HEAD = carrier commit 2c9783ee8c4881157a4aca1584f226b655c0415c (asserted); dispatch seed 617; features `production internals bench-internals`; rustc `rustc 1.100.1 (20ddd0171 2026-11-25)`; Cargo.lock sha256 d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4; frozen validation line Job W: p617 validation ok: 400 records, kind=timing scenario=realloc_x2_warm schema=p617-global-allocator-record v2; Job R: p617 validation ok: 400 records, kind=timing scenario=realloc_x2_warm_repeat schema=p617-global-allocator-record v2
- source commit 9ca4ff3c2f779e76625152b48f39341c4a78c538, source tree 2fcfe5a96256eb902d0b3f1a3ed441667e3c3bd8; carrier commit 2c9783ee8c4881157a4aca1584f226b655c0415c (differs from the source ONLY by the workflow file); archive tag archive/p762-p617-slot-run2-20261220 (recorded, not inferred)
- void run 1 = 50677777549: NO archive in this package (run 1 is invalid: the O3 judge defect, fixed by PR #641; run 2 is the first valid dispatch of the SAME slot definition; see results/README.md)
- grid per job: 400 records = 80 paired reps x 5 arms; per-rep seed == rep*7+3; one fresh process per (rep, arm)
<!-- GENERATED:P617:identity END -->

<!-- GENERATED:P617:hosts BEGIN -->
### Host passports (GENERATED; parsed verbatim from each job's machine.txt; the runner hostname is masked here, in results/README.md and in the manifest with the SAME marker (single source in the packer) and stays verbatim ONLY inside the archive host.txt members; ONE host per job; hosts never pooled; the CPU-class split is per JOB, not per RUN -- recorded as passport, interpretation INFERRED and left to the owner)

- run2 Job W (50691168885): host [masked runner hostname -- see host.txt inside the archive]; cpu AMD EPYC 7763 64-Core Processor (4 logical cores); MemTotal 16366600 kB; kernel Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled: always [madvise] never; THP defrag: always defer defer+madvise [madvise] never
- run2 Job R (50691168885): host [masked runner hostname -- see host.txt inside the archive]; cpu AMD EPYC 7763 64-Core Processor (4 logical cores); MemTotal 16366600 kB; kernel Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled: always [madvise] never; THP defrag: always defer defer+madvise [madvise] never
- rep1 Job W (50691815439): host [masked runner hostname -- see host.txt inside the archive]; cpu AMD EPYC 7763 64-Core Processor (4 logical cores); MemTotal 16366596 kB; kernel Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled: always [madvise] never; THP defrag: always defer defer+madvise [madvise] never
- rep1 Job R (50691815439): host [masked runner hostname -- see host.txt inside the archive]; cpu INTEL(R) XEON(R) PLATINUM 8573C (4 logical cores); MemTotal 16365584 kB; kernel Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled: always [madvise] never; THP defrag: always defer defer+madvise [madvise] never
- rep2 Job W (50692457976): host [masked runner hostname -- see host.txt inside the archive]; cpu AMD EPYC 7763 64-Core Processor (4 logical cores); MemTotal 16366596 kB; kernel Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled: always [madvise] never; THP defrag: always defer defer+madvise [madvise] never
- rep2 Job R (50692457976): host [masked runner hostname -- see host.txt inside the archive]; cpu AMD EPYC 9V45 96-Core Processor (4 logical cores); MemTotal 16366600 kB; kernel Linux 7.0.0-1024-azure x86_64 GNU/Linux; THP enabled: always [madvise] never; THP defrag: always defer defer+madvise [madvise] never
- host.txt fact (COMPUTED, not asserted by hand): the three warm host.txt members are compared by sha256 (42c4e48425f813d7fba669f8f09c035e088889854fe6d980288b28e2820fc5c2), all six by the masked hostname equality, and the manifest records the same member sha256 for all six; the SAME hostname string is recorded in all six jobs, which span 3 CPU classes -- the host field does NOT identify a host; machine.txt (cpu/kernel/MemTotal) is the recorded passport
- all three warm jobs on one CPU class (AMD EPYC 7763 64-Core Processor (4 logical cores)): True; the three repeat jobs on 3 distinct CPU classes (run2 = AMD EPYC 7763 64-Core Processor (4 logical cores); rep1 = INTEL(R) XEON(R) PLATINUM 8573C (4 logical cores); rep2 = AMD EPYC 9V45 96-Core Processor (4 logical cores))
<!-- GENERATED:P617:hosts END -->

<!-- GENERATED:P617:oracles_run2 BEGIN -->
### Run run2 (50691168885): oracles recomputed from raw.jsonl (GENERATED; the frozen validator enforced these fail-closed on the runner -- see p617_validation.txt; the digest RECOUNTS the same facts from the records instead of trusting its exit status; what the digest does NOT re-derive is taken from p617_validation.txt and named as such)

Job W (`realloc_x2_warm`):
- grid: 400/400 records, 400 unique (rep, arm) pairs
- v2 schema 'p617-global-allocator-record' v2: 400/400 records; entrypoint `installed_global_allocator`: 400/400
- per-rep seed == rep*7+3: 400/400 records; window.mode single_chain: 400/400
- O1 config: zero config/tuple conflict deltas in 320/320 Sefer records (mi n/a); window.cache_budget_bytes == 268435456 in 320/320 Sefer records, null in the 80 mi records
- O2 activation: knob arms fresh-advice attempts == 1 in 160/160 knob records (denominator = all 320 Sefer records for the recorded plain arms)
- O3 census: realloc_calls == 16 in 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5 in 320/320
- O4 split fields: tick_ms == 10, nonnegative faults, user_ms/kernel_ms multiples of 10: 400/400 records (full revalidation of every key set is NOT re-implemented here -- it is taken from the archived p617_validation.txt line quoted in the identity block)
Job R (`realloc_x2_warm_repeat`):
- grid: 400/400 records, 400 unique (rep, arm) pairs
- v2 schema 'p617-global-allocator-record' v2: 400/400 records; entrypoint `installed_global_allocator`: 400/400
- per-rep seed == rep*7+3: 400/400 records; window.mode repeated_chain: 400/400
- O1 config: zero config/tuple conflict deltas in 320/320 Sefer records (mi n/a); window.cache_budget_bytes == 4194304 in 320/320 Sefer records, null in the 80 mi records
- O2 activation: knob arms fresh-advice attempts == 512 in 160/160 knob records (denominator = all 320 Sefer records for the recorded plain arms)
- O3 census: realloc_calls == 8192 in 320/320 Sefer records; inplace + move_dest_large_realloc_move == 2560 in 320/320
- O4 split fields: tick_ms == 10, nonnegative faults, user_ms/kernel_ms multiples of 10: 400/400 records (full revalidation of every key set is NOT re-implemented here -- it is taken from the archived p617_validation.txt line quoted in the identity block)
<!-- GENERATED:P617:oracles_run2 END -->

<!-- GENERATED:P617:ratios_W_run2 BEGIN -->
### Run run2 Job W: paired time ratios (GENERATED; realloc_x2_warm; frozen estimator: GM of per-rep ns_per_op log ratios, Student-t 95% interval df = 79; recomputed from raw.jsonl by the frozen ratio_ci AND by an independent mirror in the digest (asserted equal), then asserted to round to the archived reducer.txt figures; NOT hand-typed)

| ratio | role | point [95% interval] | recomputed == reducer.txt |
|---|---|---|---|
| sefer_control/sefer | control anchor | 0.9566 [0.9336; 0.9801] | yes |
| sefer_hpbmin1/sefer | primary | 0.4436 [0.4310; 0.4565] | yes |
| sefer_hpbmin1/sefer_rmmin1 | context | 0.9300 [0.9075; 0.9531] | yes |
| sefer_rmmin1/sefer | context | 0.4770 [0.4659; 0.4883] | yes |
| sefer/mi | context | 2.3187 [2.2640; 2.3748] | yes |
| sefer_hpbmin1/mi | primary | 1.0286 [1.0031; 1.0547] | yes |

- control anchor (sefer_control/sefer): 0.9566 [0.9336; 0.9801] in [0.98, 1.02]: FAIL
- P609 archived reference (control of reproducibility, NOT a repeat claim), printed by code from the frozen P609_REFERENCE: sefer_hpbmin1/sefer in-run 0.4436 [0.4310; 0.4565] vs P609 0.5121 [0.5069; 0.5173]; sefer_hpbmin1/mi in-run 1.0286 [1.0031; 1.0547] vs P609 1.4602 [1.4139; 1.5081]; sefer/mi in-run 2.3187 [2.2640; 2.3748] vs P609 2.8516 [2.7625; 2.9435]
- D triggers (frozen, evaluated FIRST; values recomputed from raw.jsonl, asserted equal to the archived reducer.txt):
  - (i) sefer_hpbmin1/sefer upper > 0.90: no
  - (ii) sefer_hpbmin1/mi upper <= 1.10: FIRES
  - (iii) sefer/mi upper <= 1.10: no
  - (iv) Job W control anchor sefer_control/sefer outside [0.98, 1.02]: FIRES
- Job W letter: D (in-run contradiction with P609; no X/Y/Z' letter is issued on top of D; owner re-scopes)
<!-- GENERATED:P617:ratios_W_run2 END -->

<!-- GENERATED:P617:ratios_R_run2 BEGIN -->
### Run run2 Job R: paired time ratios (GENERATED; realloc_x2_warm_repeat; frozen estimator: GM of per-rep ns_per_op log ratios, Student-t 95% interval df = 79; recomputed from raw.jsonl by the frozen ratio_ci AND by an independent mirror in the digest (asserted equal), then asserted to round to the archived reducer.txt figures; NOT hand-typed)

| ratio | role | point [95% interval] | recomputed == reducer.txt |
|---|---|---|---|
| sefer_control/sefer | control anchor | 0.9981 [0.9968; 0.9993] | yes |
| sefer_hpbmin1/sefer | primary | 0.1753 [0.1746; 0.1760] | yes |
| sefer_hpbmin1/sefer_rmmin1 | context | 0.9839 [0.9781; 0.9897] | yes |
| sefer_rmmin1/sefer | context | 0.1782 [0.1776; 0.1788] | yes |
| sefer/mi | context | 8.1629 [8.1327; 8.1931] | yes |
| sefer_hpbmin1/mi | primary | 1.4311 [1.4230; 1.4392] | yes |

- control anchor (sefer_control/sefer): 0.9981 [0.9968; 0.9993] in [0.98, 1.02]: PASS
- split S = 10 ms * sum(d_stime_ticks) / sum(d_wall_ns) over the 80 paired reps (numerator = paired kernel-tick difference sefer_hpbmin1 - mi, denominator = paired wall_ns difference, same repeated window), deterministic paired bootstrap 10000 resamples, splitmix64 seed 617:
  - split S point: 1.9872
  - split S 95% bootstrap interval: [1.9457; 2.0288]
- adequacy gate: min arm median repeated-window wall 58.9 ms >= 100 ms: FAIL; bootstrap CI width 0.0831 <= 0.20: PASS
- adequacy per-arm median repeated-window wall (ms; the frozen reduce_both output labels this line `wall_ns` -- an inherited frozen-tool label quirk; the values are MILLISECONDS, and the digest parses the reduce_both line back and asserts it equals these recomputed medians): sefer=483.6ms, sefer_control=482.6ms, sefer_rmmin1=86.0ms, sefer_hpbmin1=84.3ms, mi=58.9ms
- repeated-window residual reproduction (sefer_hpbmin1/mi upper > 1.10): PASS (1.4311 [1.4230; 1.4392])
- regime-SHAPE gate (Job R per-chain medians of inplace / move_dest_large_realloc_move / move_dest_small == Job W per-rep medians for every Sefer arm, exact rationals): PASS
- the single-job reducer.txt tentative letter was Z' -- it was tentative, superseded by D (D-first priority)
<!-- GENERATED:P617:ratios_R_run2 END -->

<!-- GENERATED:P617:oracles_rep1 BEGIN -->
### Run rep1 (50691815439): oracles recomputed from raw.jsonl (GENERATED; the frozen validator enforced these fail-closed on the runner -- see p617_validation.txt; the digest RECOUNTS the same facts from the records instead of trusting its exit status; what the digest does NOT re-derive is taken from p617_validation.txt and named as such)

Job W (`realloc_x2_warm`):
- grid: 400/400 records, 400 unique (rep, arm) pairs
- v2 schema 'p617-global-allocator-record' v2: 400/400 records; entrypoint `installed_global_allocator`: 400/400
- per-rep seed == rep*7+3: 400/400 records; window.mode single_chain: 400/400
- O1 config: zero config/tuple conflict deltas in 320/320 Sefer records (mi n/a); window.cache_budget_bytes == 268435456 in 320/320 Sefer records, null in the 80 mi records
- O2 activation: knob arms fresh-advice attempts == 1 in 160/160 knob records (denominator = all 320 Sefer records for the recorded plain arms)
- O3 census: realloc_calls == 16 in 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5 in 320/320
- O4 split fields: tick_ms == 10, nonnegative faults, user_ms/kernel_ms multiples of 10: 400/400 records (full revalidation of every key set is NOT re-implemented here -- it is taken from the archived p617_validation.txt line quoted in the identity block)
Job R (`realloc_x2_warm_repeat`):
- grid: 400/400 records, 400 unique (rep, arm) pairs
- v2 schema 'p617-global-allocator-record' v2: 400/400 records; entrypoint `installed_global_allocator`: 400/400
- per-rep seed == rep*7+3: 400/400 records; window.mode repeated_chain: 400/400
- O1 config: zero config/tuple conflict deltas in 320/320 Sefer records (mi n/a); window.cache_budget_bytes == 4194304 in 320/320 Sefer records, null in the 80 mi records
- O2 activation: knob arms fresh-advice attempts == 512 in 160/160 knob records (denominator = all 320 Sefer records for the recorded plain arms)
- O3 census: realloc_calls == 8192 in 320/320 Sefer records; inplace + move_dest_large_realloc_move == 2560 in 320/320
- O4 split fields: tick_ms == 10, nonnegative faults, user_ms/kernel_ms multiples of 10: 400/400 records (full revalidation of every key set is NOT re-implemented here -- it is taken from the archived p617_validation.txt line quoted in the identity block)
<!-- GENERATED:P617:oracles_rep1 END -->

<!-- GENERATED:P617:ratios_W_rep1 BEGIN -->
### Run rep1 Job W: paired time ratios (GENERATED; realloc_x2_warm; frozen estimator: GM of per-rep ns_per_op log ratios, Student-t 95% interval df = 79; recomputed from raw.jsonl by the frozen ratio_ci AND by an independent mirror in the digest (asserted equal), then asserted to round to the archived reducer.txt figures; NOT hand-typed)

| ratio | role | point [95% interval] | recomputed == reducer.txt |
|---|---|---|---|
| sefer_control/sefer | control anchor | 0.9524 [0.9316; 0.9738] | yes |
| sefer_hpbmin1/sefer | primary | 0.4354 [0.4234; 0.4478] | yes |
| sefer_hpbmin1/sefer_rmmin1 | context | 0.9276 [0.9104; 0.9452] | yes |
| sefer_rmmin1/sefer | context | 0.4694 [0.4576; 0.4814] | yes |
| sefer/mi | context | 2.3058 [2.2519; 2.3609] | yes |
| sefer_hpbmin1/mi | primary | 1.0040 [0.9788; 1.0298] | yes |

- control anchor (sefer_control/sefer): 0.9524 [0.9316; 0.9738] in [0.98, 1.02]: FAIL
- P609 archived reference (control of reproducibility, NOT a repeat claim), printed by code from the frozen P609_REFERENCE: sefer_hpbmin1/sefer in-run 0.4354 [0.4234; 0.4478] vs P609 0.5121 [0.5069; 0.5173]; sefer_hpbmin1/mi in-run 1.0040 [0.9788; 1.0298] vs P609 1.4602 [1.4139; 1.5081]; sefer/mi in-run 2.3058 [2.2519; 2.3609] vs P609 2.8516 [2.7625; 2.9435]
- D triggers (frozen, evaluated FIRST; values recomputed from raw.jsonl, asserted equal to the archived reducer.txt):
  - (i) sefer_hpbmin1/sefer upper > 0.90: no
  - (ii) sefer_hpbmin1/mi upper <= 1.10: FIRES
  - (iii) sefer/mi upper <= 1.10: no
  - (iv) Job W control anchor sefer_control/sefer outside [0.98, 1.02]: FIRES
- Job W letter: D (in-run contradiction with P609; no X/Y/Z' letter is issued on top of D; owner re-scopes)
<!-- GENERATED:P617:ratios_W_rep1 END -->

<!-- GENERATED:P617:ratios_R_rep1 BEGIN -->
### Run rep1 Job R: paired time ratios (GENERATED; realloc_x2_warm_repeat; frozen estimator: GM of per-rep ns_per_op log ratios, Student-t 95% interval df = 79; recomputed from raw.jsonl by the frozen ratio_ci AND by an independent mirror in the digest (asserted equal), then asserted to round to the archived reducer.txt figures; NOT hand-typed)

| ratio | role | point [95% interval] | recomputed == reducer.txt |
|---|---|---|---|
| sefer_control/sefer | control anchor | 0.9990 [0.9972; 1.0008] | yes |
| sefer_hpbmin1/sefer | primary | 0.3396 [0.3369; 0.3425] | yes |
| sefer_hpbmin1/sefer_rmmin1 | context | 1.0011 [0.9918; 1.0105] | yes |
| sefer_rmmin1/sefer | context | 0.3393 [0.3386; 0.3400] | yes |
| sefer/mi | context | 2.8059 [2.7977; 2.8141] | yes |
| sefer_hpbmin1/mi | primary | 0.9530 [0.9468; 0.9593] | yes |

- control anchor (sefer_control/sefer): 0.9990 [0.9972; 1.0008] in [0.98, 1.02]: PASS
- split S = 10 ms * sum(d_stime_ticks) / sum(d_wall_ns) over the 80 paired reps (numerator = paired kernel-tick difference sefer_hpbmin1 - mi, denominator = paired wall_ns difference, same repeated window), deterministic paired bootstrap 10000 resamples, splitmix64 seed 617:
  - split S NOT computable (nonpositive wall-residual sum)
- adequacy gate: min arm median repeated-window wall 129.4 ms >= 100 ms: PASS; bootstrap CI width n/a <= 0.20: FAIL
- adequacy per-arm median repeated-window wall (ms; the frozen reduce_both output labels this line `wall_ns` -- an inherited frozen-tool label quirk; the values are MILLISECONDS, and the digest parses the reduce_both line back and asserts it equals these recomputed medians): sefer=383.4ms, sefer_control=382.7ms, sefer_rmmin1=130.0ms, sefer_hpbmin1=129.4ms, mi=136.1ms
- repeated-window residual reproduction (sefer_hpbmin1/mi upper > 1.10): FAIL (0.9530 [0.9468; 0.9593])
- regime-SHAPE gate (Job R per-chain medians of inplace / move_dest_large_realloc_move / move_dest_small == Job W per-rep medians for every Sefer arm, exact rationals): PASS
- the single-job reducer.txt tentative letter was Z' -- it was tentative, superseded by D (D-first priority)
<!-- GENERATED:P617:ratios_R_rep1 END -->

<!-- GENERATED:P617:oracles_rep2 BEGIN -->
### Run rep2 (50692457976): oracles recomputed from raw.jsonl (GENERATED; the frozen validator enforced these fail-closed on the runner -- see p617_validation.txt; the digest RECOUNTS the same facts from the records instead of trusting its exit status; what the digest does NOT re-derive is taken from p617_validation.txt and named as such)

Job W (`realloc_x2_warm`):
- grid: 400/400 records, 400 unique (rep, arm) pairs
- v2 schema 'p617-global-allocator-record' v2: 400/400 records; entrypoint `installed_global_allocator`: 400/400
- per-rep seed == rep*7+3: 400/400 records; window.mode single_chain: 400/400
- O1 config: zero config/tuple conflict deltas in 320/320 Sefer records (mi n/a); window.cache_budget_bytes == 268435456 in 320/320 Sefer records, null in the 80 mi records
- O2 activation: knob arms fresh-advice attempts == 1 in 160/160 knob records (denominator = all 320 Sefer records for the recorded plain arms)
- O3 census: realloc_calls == 16 in 320/320 Sefer records; inplace + move_dest_large_realloc_move == 5 in 320/320
- O4 split fields: tick_ms == 10, nonnegative faults, user_ms/kernel_ms multiples of 10: 400/400 records (full revalidation of every key set is NOT re-implemented here -- it is taken from the archived p617_validation.txt line quoted in the identity block)
Job R (`realloc_x2_warm_repeat`):
- grid: 400/400 records, 400 unique (rep, arm) pairs
- v2 schema 'p617-global-allocator-record' v2: 400/400 records; entrypoint `installed_global_allocator`: 400/400
- per-rep seed == rep*7+3: 400/400 records; window.mode repeated_chain: 400/400
- O1 config: zero config/tuple conflict deltas in 320/320 Sefer records (mi n/a); window.cache_budget_bytes == 4194304 in 320/320 Sefer records, null in the 80 mi records
- O2 activation: knob arms fresh-advice attempts == 512 in 160/160 knob records (denominator = all 320 Sefer records for the recorded plain arms)
- O3 census: realloc_calls == 8192 in 320/320 Sefer records; inplace + move_dest_large_realloc_move == 2560 in 320/320
- O4 split fields: tick_ms == 10, nonnegative faults, user_ms/kernel_ms multiples of 10: 400/400 records (full revalidation of every key set is NOT re-implemented here -- it is taken from the archived p617_validation.txt line quoted in the identity block)
<!-- GENERATED:P617:oracles_rep2 END -->

<!-- GENERATED:P617:ratios_W_rep2 BEGIN -->
### Run rep2 Job W: paired time ratios (GENERATED; realloc_x2_warm; frozen estimator: GM of per-rep ns_per_op log ratios, Student-t 95% interval df = 79; recomputed from raw.jsonl by the frozen ratio_ci AND by an independent mirror in the digest (asserted equal), then asserted to round to the archived reducer.txt figures; NOT hand-typed)

| ratio | role | point [95% interval] | recomputed == reducer.txt |
|---|---|---|---|
| sefer_control/sefer | control anchor | 0.9757 [0.9522; 0.9998] | yes |
| sefer_hpbmin1/sefer | primary | 0.4400 [0.4288; 0.4516] | yes |
| sefer_hpbmin1/sefer_rmmin1 | context | 0.9310 [0.9090; 0.9534] | yes |
| sefer_rmmin1/sefer | context | 0.4727 [0.4618; 0.4838] | yes |
| sefer/mi | context | 2.2927 [2.2421; 2.3443] | yes |
| sefer_hpbmin1/mi | primary | 1.0089 [0.9832; 1.0352] | yes |

- control anchor (sefer_control/sefer): 0.9757 [0.9522; 0.9998] in [0.98, 1.02]: FAIL
- P609 archived reference (control of reproducibility, NOT a repeat claim), printed by code from the frozen P609_REFERENCE: sefer_hpbmin1/sefer in-run 0.4400 [0.4288; 0.4516] vs P609 0.5121 [0.5069; 0.5173]; sefer_hpbmin1/mi in-run 1.0089 [0.9832; 1.0352] vs P609 1.4602 [1.4139; 1.5081]; sefer/mi in-run 2.2927 [2.2421; 2.3443] vs P609 2.8516 [2.7625; 2.9435]
- D triggers (frozen, evaluated FIRST; values recomputed from raw.jsonl, asserted equal to the archived reducer.txt):
  - (i) sefer_hpbmin1/sefer upper > 0.90: no
  - (ii) sefer_hpbmin1/mi upper <= 1.10: FIRES
  - (iii) sefer/mi upper <= 1.10: no
  - (iv) Job W control anchor sefer_control/sefer outside [0.98, 1.02]: FIRES
- Job W letter: D (in-run contradiction with P609; no X/Y/Z' letter is issued on top of D; owner re-scopes)
<!-- GENERATED:P617:ratios_W_rep2 END -->

<!-- GENERATED:P617:ratios_R_rep2 BEGIN -->
### Run rep2 Job R: paired time ratios (GENERATED; realloc_x2_warm_repeat; frozen estimator: GM of per-rep ns_per_op log ratios, Student-t 95% interval df = 79; recomputed from raw.jsonl by the frozen ratio_ci AND by an independent mirror in the digest (asserted equal), then asserted to round to the archived reducer.txt figures; NOT hand-typed)

| ratio | role | point [95% interval] | recomputed == reducer.txt |
|---|---|---|---|
| sefer_control/sefer | control anchor | 0.9984 [0.9919; 1.0049] | yes |
| sefer_hpbmin1/sefer | primary | 0.1568 [0.1559; 0.1578] | yes |
| sefer_hpbmin1/sefer_rmmin1 | context | 1.0007 [0.9956; 1.0059] | yes |
| sefer_rmmin1/sefer | context | 0.1567 [0.1557; 0.1578] | yes |
| sefer/mi | context | 9.5390 [9.4612; 9.6174] | yes |
| sefer_hpbmin1/mi | primary | 1.4962 [1.4848; 1.5076] | yes |

- control anchor (sefer_control/sefer): 0.9984 [0.9919; 1.0049] in [0.98, 1.02]: PASS
- split S = 10 ms * sum(d_stime_ticks) / sum(d_wall_ns) over the 80 paired reps (numerator = paired kernel-tick difference sefer_hpbmin1 - mi, denominator = paired wall_ns difference, same repeated window), deterministic paired bootstrap 10000 resamples, splitmix64 seed 617:
  - split S point: 1.8212
  - split S 95% bootstrap interval: [1.7688; 1.8736]
- adequacy gate: min arm median repeated-window wall 55.6 ms >= 100 ms: FAIL; bootstrap CI width 0.1047 <= 0.20: PASS
- adequacy per-arm median repeated-window wall (ms; the frozen reduce_both output labels this line `wall_ns` -- an inherited frozen-tool label quirk; the values are MILLISECONDS, and the digest parses the reduce_both line back and asserts it equals these recomputed medians): sefer=532.9ms, sefer_control=533.2ms, sefer_rmmin1=83.5ms, sefer_hpbmin1=83.7ms, mi=55.6ms
- repeated-window residual reproduction (sefer_hpbmin1/mi upper > 1.10): PASS (1.4962 [1.4848; 1.5076])
- regime-SHAPE gate (Job R per-chain medians of inplace / move_dest_large_realloc_move / move_dest_small == Job W per-rep medians for every Sefer arm, exact rationals): PASS
- the single-job reducer.txt tentative letter was Z' -- it was tentative, superseded by D (D-first priority)
<!-- GENERATED:P617:ratios_R_rep2 END -->

<!-- GENERATED:P617:ss8 BEGIN -->
### SS8(a) control-anchor procedure, computed from the data (GENERATED; window [0.98, 1.02] on the sefer_control/sefer CI of JOB W; nothing hand-typed)

- run2 (50691168885): Job W control anchor 0.9566 [0.9336; 0.9801] -> OUTSIDE window
- rep1 (50691815439): Job W control anchor 0.9524 [0.9316; 0.9738] -> OUTSIDE window
- rep2 (50692457976): Job W control anchor 0.9757 [0.9522; 0.9998] -> OUTSIDE window
- anchors run x job (both jobs of every run; W and R are separate one-host jobs, never pooled):
  - run2 (50691168885): Job W 0.9566 [0.9336; 0.9801] -> OUTSIDE; Job R 0.9981 [0.9968; 0.9993] -> inside
  - rep1 (50691815439): Job W 0.9524 [0.9316; 0.9738] -> OUTSIDE; Job R 0.9990 [0.9972; 1.0008] -> inside
  - rep2 (50692457976): Job W 0.9757 [0.9522; 0.9998] -> OUTSIDE; Job R 0.9984 [0.9919; 1.0049] -> inside
- runs with the Job W anchor OUTSIDE the window: 3 of 3 (run2, rep1, rep2); the two allowed SS8(a) repeats did NOT bring it back -- the procedure is exhausted
- frozen reduce_both on the unpacked warm/repeat raw streams of each run (SLOT.reduce_both, imported; the verdict line is archived verbatim here and asserted consistent with the recomputed D triggers):
  - run2: `OUTCOME: D — in-run contradiction with P609 recorded; all in-run Job W/Job R tables are printed; no X/Y/Z' letter is issued on top of D; the owner re-scopes before any next slot.` (recomputed d_fires=yes, letter=D)
  - rep1: `OUTCOME: D — in-run contradiction with P609 recorded; all in-run Job W/Job R tables are printed; no X/Y/Z' letter is issued on top of D; the owner re-scopes before any next slot.` (recomputed d_fires=yes, letter=D)
  - rep2: `OUTCOME: D — in-run contradiction with P609 recorded; all in-run Job W/Job R tables are printed; no X/Y/Z' letter is issued on top of D; the owner re-scopes before any next slot.` (recomputed d_fires=yes, letter=D)
- Job R adequacy gate per run (wall sub-gate = every arm median repeated-window wall >= 100 ms; width sub-gate = bootstrap CI width <= 0.20, n/a counts as FAIL; the FULL gate passes only if BOTH sub-gates pass):
  - run2: wall FAIL (58.9 ms), width PASS (0.0831) -> FULL gate FAIL
  - rep1: wall PASS (129.4 ms), width FAIL (n/a) -> FULL gate FAIL
  - rep2: wall FAIL (55.6 ms), width PASS (0.1047) -> FULL gate FAIL
- summary: the FULL adequacy gate FAILS in 3 of 3 runs; the wall sub-gate alone FAILS in 2 of 3
- letters (D-first, frozen): run2 = D, rep1 = D, rep2 = D
- under the literal §2.4 trigger-(iv) reading ("outside [0.98, 1.02] after the §2.4 repeats") AND under any stricter or softer alternative reading, the letter is D in every run: trigger (ii) fires on Job W data independently of the anchor (see the GENERATED triggers table above), and D is evaluated FIRST and suppresses X/Y/Z'
- Job R: the reducer's tentative Z' in every run was tentative and is superseded by D; no X/Y/Z' letter exists in this package
<!-- GENERATED:P617:ss8 END -->

<!-- GENERATED:P617:csv BEGIN -->
### Summary CSV contents (GENERATED; `P617_REALLOC_X2_WARM_KERNEL_FAULT_SPLIT_SLOT_RESULTS_summary.csv`; one row per (run, job); the arm/mi and on/off (knob-pair hpbmin1/rmmin1) columns are computed BY the same frozen estimator (SLOT.ratio_ci) as every other ratio column, not by a separate formula)

```
run_id,run_label,run_letter_job,scenario,cpu,records,ctrl_gm,ctrl_ci_low,ctrl_ci_high,ctrl_in_window,hpbmin1_sefer_gm,hpbmin1_sefer_ci_low,hpbmin1_sefer_ci_high,hpbmin1_mi_gm,hpbmin1_mi_ci_low,hpbmin1_mi_ci_high,sefer_mi_gm,sefer_mi_ci_low,sefer_mi_ci_high,rmmin1_sefer_gm,rmmin1_sefer_ci_low,rmmin1_sefer_ci_high,onoff_hpbmin1_rmmin1_gm,onoff_hpbmin1_rmmin1_ci_low,onoff_hpbmin1_rmmin1_ci_high,d_i_fired,d_ii_fired,d_iii_fired,d_iv_fired,d_fires,letter,split_point,split_ci_low,split_ci_high,split_computable,adequacy_min_wall_ms,adequacy_wall_ok,adequacy_ci_width,adequacy_width_ok,residual_upper,residual_reproduced,regime_shape_ok,tentative_single_job_letter
50691168885,run2,W,realloc_x2_warm,AMD EPYC 7763 64-Core Processor (4 logical cores),400,0.9566,0.9336,0.9801,no,0.4436,0.4310,0.4565,1.0286,1.0031,1.0547,2.3187,2.2640,2.3748,0.4770,0.4659,0.4883,0.9300,0.9075,0.9531,no,yes,no,yes,yes,D,,,,,,,,,,,,
50691168885,run2,R,realloc_x2_warm_repeat,AMD EPYC 7763 64-Core Processor (4 logical cores),400,0.9981,0.9968,0.9993,yes,0.1753,0.1746,0.1760,1.4311,1.4230,1.4392,8.1629,8.1327,8.1931,0.1782,0.1776,0.1788,0.9839,0.9781,0.9897,,,,,,,1.9872,1.9457,2.0288,yes,58.9,no,0.0831,yes,1.4392,yes,yes,Z'
50691815439,rep1,W,realloc_x2_warm,AMD EPYC 7763 64-Core Processor (4 logical cores),400,0.9524,0.9316,0.9738,no,0.4354,0.4234,0.4478,1.0040,0.9788,1.0298,2.3058,2.2519,2.3609,0.4694,0.4576,0.4814,0.9276,0.9104,0.9452,no,yes,no,yes,yes,D,,,,,,,,,,,,
50691815439,rep1,R,realloc_x2_warm_repeat,INTEL(R) XEON(R) PLATINUM 8573C (4 logical cores),400,0.9990,0.9972,1.0008,yes,0.3396,0.3369,0.3425,0.9530,0.9468,0.9593,2.8059,2.7977,2.8141,0.3393,0.3386,0.3400,1.0011,0.9918,1.0105,,,,,,,,,,no,129.4,yes,,no,0.9593,no,yes,Z'
50692457976,rep2,W,realloc_x2_warm,AMD EPYC 7763 64-Core Processor (4 logical cores),400,0.9757,0.9522,0.9998,no,0.4400,0.4288,0.4516,1.0089,0.9832,1.0352,2.2927,2.2421,2.3443,0.4727,0.4618,0.4838,0.9310,0.9090,0.9534,no,yes,no,yes,yes,D,,,,,,,,,,,,
50692457976,rep2,R,realloc_x2_warm_repeat,AMD EPYC 9V45 96-Core Processor (4 logical cores),400,0.9984,0.9919,1.0049,yes,0.1568,0.1559,0.1578,1.4962,1.4848,1.5076,9.5390,9.4612,9.6174,0.1567,0.1557,0.1578,1.0007,0.9956,1.0059,,,,,,,1.8212,1.7688,1.8736,yes,55.6,no,0.1047,yes,1.5076,yes,yes,Z'
```
<!-- GENERATED:P617:csv END -->
