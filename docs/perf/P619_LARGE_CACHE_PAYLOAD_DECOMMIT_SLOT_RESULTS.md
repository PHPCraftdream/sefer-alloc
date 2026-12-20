# P619 — large-cache payload decommit flag, slot results: verdict D in all three runs; measurement-only; runtime and defaults unchanged; `perf(runtime)` is not used

Slot `p756-p619-slot-run1-20261220` (design
`docs/perf/P619_LARGE_CACHE_PAYLOAD_DECOMMIT_FLAG_DESIGN.md`; slot package
`docs/perf/p619/`; runs 50677677953, 50678983706, 50680152891). **Verdict:
outcome letter `D` (design SS3.4) in EACH of the three runs** (frozen tool,
`GENERATED:P619:outcome_run1`, `..._rep1`, `..._rep2` below). By the frozen
rule, **D = stop; reconcile the within-run contradiction BEFORE any flag or
default conclusion; the default is untouched.** This report records the
letters computed by the frozen tool and does NOT override them, does NOT
re-weigh the criteria, and draws NO conclusion about enabling or disabling
the flag. No allocator code was executed locally; the judge binary is not
committed (sha256 per run in
`docs/perf/p619/results/manifest.sha256.json` and inside the archive).

Key measured figures live in the `GENERATED:P619:*` blocks of
THIS report; the enumerated hand-written prose constants are checked by the
digest `--check` (regenerated and verified end-to-end from the committed archive
by `python -B -I -X utf8 docs/perf/p619/p619_results_digest.py --check`,
which re-reads `docs/perf/p619/results/p619-slot-runs-*.tar.gz`, unpacks
each run's members into a temp dir, asserts the per-run renders
byte-identical to their archived `p619_reduced_summary.txt`, and byte-checks
these report blocks, the digest file
`docs/perf/p619/results/p619_results_digest.md` and the companion CSV
`docs/perf/P619_LARGE_CACHE_PAYLOAD_DECOMMIT_SLOT_RESULTS_summary.csv`).
The hand-written prose carries an explicit list of hand-written constants
(run ids, the grid shape, the boundary/ON segment ratio "about 18×", the
boundary segment counts "boundary 4045 vs baseline/ON 226", the rep2
ON/sefer paired GM "1.40×", the run1 paired GM "2.04", the
`anon_huge_peak` medians "about 108 MiB" / "about 90 MiB" / "about 508 MiB",
the journal size "4.55 MiB", the archive size "990101-byte", and the
identity hashes: carrier commit `19860973ff445b3e3f13fd216f6e625c60446c4e`,
carrier tree `cdb2cca1cb6fcaa226c076a7fd35ba3c532fd5a7`, source commit
`ce6384e3ce5203d7bc05c5008016de1b7f9e4c9e`, source tree
`88b355e8928ad7d4b63d33bc185209468dbd8af6`). These ARE checked by
`p619_results_digest.py --check` (`verify_prose_constants`): the checker
strips every GENERATED BEGIN/END block and counts every occurrence of each
constant in the hand-written prose outside them — the expected count is
computed when the blocks are GENERATED and stored next to the needle in
the constants list — so editing ANY single occurrence, including the list
entry or the usage site, fails the check; each needle verified against the
value COMPUTED from the data, so a hand-edit of the prose (e.g. "2.04" ->
"2.05") fails the check, while a change inside a GENERATED block is caught
by the block byte-comparison. Every other MEASURED figure in the report
lives in GENERATED blocks; apart from the list above the prose only names
blocks, design constants and references, not measurements.
Archive + manifest + excerpts + storage policy:
`docs/perf/p619/results/README.md`. The digest script is
`docs/perf/p619/p619_results_digest.py`.

## What was measured, in plain words

Three CI jobs ran the same frozen benchmark grid (6 scenarios × 7 rounds ×
2 comparators × 4 sefer-family arm blocks × 4 records, seed 1, scale 1,
one host per job, hosts never pooled; `GENERATED:P619:identity`), plus 120
diagnostic records per run for counter evidence. Four arms per scenario
differ ONLY in one config flag on the judge's `SeferAlloc::with_config`
surface: `sefer` (default, large-payload cache ON by its retention
budget), `sefer_control` (a no-op control whose time ratio to `sefer` is
the trust anchor), `sefer_decommit_on` (the candidate flag: actively
decommits cached Large payloads), `sefer_cache_off` (the retention
boundary: cache budget zeroed — INTENDED as the upper bound of the flag's
memory win and an upper bound of its time cost). Measured per record: peak
RSS, end RSS, time, and raw process counters (`seg_reserved`,
`thp_advised_bytes`, page faults, `anon_huge_peak`,
`LARGE_PAYLOAD_DECOMMITS`, `P381_LARGE_CACHE_HITS`). The question the slot
was built to answer: does turning the decommit flag ON give a real memory
win at an acceptable time cost, well enough to consider flipping a
default? The frozen answer procedure instead fired **D: the data contradict
themselves** (next section).

## The D contradiction (numbers from `GENERATED:P619:d_keys_large`)

In the `large` scenario of run 50677677953 (the per-run letters and D
forms are in `GENERATED:P619:identity` and `GENERATED:P619:d_keys_large`):

- the ON arm's median peak RSS is **below** the `sefer_cache_off` boundary
  arm's median peak by more than the 5 bp noise band, and ON is
  "substantial vs sefer" in `large` AND `wild` in all three runs
  (`GENERATED:P619:outcome_*`);
- simultaneously the time guards fail (`GENERATED:P619:time_*`,
  `GENERATED:P619:mi_guard_split_*`), so ON is not a clean win either.

That is the contradiction: ON beats even the arm that was supposed to be
the *upper bound* of the flag's benefit, while failing time guards — so
neither A/B/C applies and the frozen precedence (Z' > D > A/B/C, design
SS3.4) selects D. The frozen rule does not adjudicate *why*; that is the
reconciliation work below.

## Tables: 6 scenarios × 4 arms — memory, time, oracles, outcome, counters

All per-run tables are GENERATED blocks of this report:

- memory/time grid (medians over all 28 clean records of an arm in a
  scenario): `GENERATED:P619:memory_time_run1`, `..._rep1`, `..._rep2`
- on/off time, control anchor, boundary (informational) time:
  `GENERATED:P619:time_run1`, `..._rep1`, `..._rep2`
- oracles R26-4 / R30-8: `GENERATED:P619:oracles_run1`, `..._rep1`,
  `..._rep2`
- frozen tool outcome: `GENERATED:P619:outcome_run1`, `..._rep1`,
  `..._rep2`
- raw process counters: `GENERATED:P619:counters_run1`, `..._rep1`,
  `..._rep2`
- arm/mi guard failure split (inherited vs created):
  `GENERATED:P619:mi_guard_split_run1`, `..._rep1`, `..._rep2`

The CSV columns map 1:1 onto these blocks
(`docs/perf/P619_LARGE_CACHE_PAYLOAD_DECOMMIT_SLOT_RESULTS_summary.csv`;
written by the digest, `--check`-verified).

## Control anchor SS8(a) (from `GENERATED:P619:ss8_procedure`)

The block computes, per run, how many of the six scenario anchors sit
inside the window and which scenarios fell outside; it also states which
runs have ALL anchors clean. The two re-dispatches were driven by run1's
anchor failures AND by rep1's anchor failures (in `large`, `wild` and
`grow1k` — see the block and `GENERATED:P619:time_rep1`).

**Adopted reading (R-A), following the P615 precedent (its §Procedure
SS8(a): reading R-A was accepted; reading R-B — "stricter" — was explicitly
NOT adopted): the last clean repeat carries the verdict.** Under R-A, rep2
is the verdict run: its anchors are clean in all six scenarios, its time
guards are evaluable — and its letter is still D (`GENERATED:P619:outcome_rep2`),
because D is a MEMORY-axis contradiction that does not depend on the time
axis. Under the alternative, stricter reading (a failed anchor consumes a
repeat and leaves the time axis UNKNOWN), the letter is likewise D in all
three runs. **The report follows R-A and states plainly: under BOTH
readings the letter is D.** The report does not adopt the stricter reading
and does not recommend it.

## Reconciling the D contradiction (hypothesis; observation vs inference separated)

All numbers below live in `GENERATED:P619:counters_run1`, `..._rep1`,
`..._rep2` (medians of `seg_reserved`, `thp_advised_bytes`, `faults`,
`anon_huge_peak`, `peak_rss` per scenario × arm over all clean records) and
`GENERATED:P619:d_keys_large`.

**Observable (read directly off the counter blocks, all three runs):**

- On the `large` scenario the `sefer_cache_off` boundary arm reserves
  about 18× more segments (`seg_reserved`, boundary 4045 vs baseline/ON 226
  in `large`) than the `sefer` baseline, ON arm and control; it also carries a much larger
  `thp_advised_bytes` ledger and the highest page-fault count of the four
  sefer-family arms.
- The boundary arm's `anon_huge_peak` in `large` is far BELOW the
  baseline's: fresh reservations get THP advice, but the boundary arm's
  constant re-reservations never build a comparable huge-page
  population, while the ON arm's `anon_huge_peak` is lower still (its
  decommits split existing huge pages).
- The boundary arm's time in `large` is the worst of all arms
  (`GENERATED:P619:time_*` boundary lines) — well above ON's.

**Design facts (quoted, not inferred):** THP advice "is applied ONCE per
fresh reservation and never on a cache hit or an in-place growth" ("Must
run while the caller still owns the live `Segment`, once per fresh
reservation, never for a cache hit or an in-place growth",
`advise_fresh_large.rs:48-49`), and "`MADV_DONTNEED` zaps the payload's
PTEs and therefore SPLITS existing THP huge pages in the payload; a re-hit
re-faults ordinary pages and no advice re-establishes huge pages"
(design §1.5). The judge "end-touches only first/last bytes per block"
(design §3.3, `examples/g1_wild_judge/run.rs:92-95`).

**Hypothesis (INFERRED - this is the inferred part, clearly separated from
the observations above; no stronger claim is made than the counters
support):** the `cache_off` boundary re-reserves fresh segments and each
fresh reservation re-gets THP advice (design §1.5), so in `large` it
RETAINS the larger huge-page population of the two (median `anon_huge_peak`
about 108 MiB vs ON's about 90 MiB - both far below the baseline's about
508 MiB); its peak may therefore be inflated by huge-page granularity
relative to truly per-byte live data. ON's decommit SPLITS existing huge
pages (the lowest `anon_huge_peak` of the three arms) and converts reuse
into re-faults, consistent with its elevated time cost (ON/sefer paired GM
2.04 in run1, 1.40× in rep2); the counters do not isolate the fault
granularity of those re-faults, and nothing here explains ON's
below-boundary peak causally.

**Minimal diagnostics (proposal, NOT run here):** this report's counter
blocks (summarizing `seg_reserved`, `thp_advised_bytes`, `faults`,
`anon_huge_peak`, `peak_rss` from the archive) are the first step; what
remains UNRESOLVED is the causal chain — whether the boundary peak excess
is really THP-granularity (a THP `never` arm would decide it) and whether
ON's below-boundary peak is a peak-timing artifact of the judge's
first/last-byte touch pattern (design §3.3) rather than a true lower
footprint. Both need a NEW preregistered slot; §3.7 forbids parameter
tweaking inside this one.

## What is NOT proven

- **Allocator layer.** All arms are direct `GlobalAlloc` calls through
  the judge (`examples/g1_wild_judge`), NOT the installed
  `#[global_allocator]` chain (design SS0). Nothing here measures a real
  application. Per design §3.6, a SECOND installed-chain slot is NOT
  required by this design — the design states the slot prices the judge
  layer and that "the default flip's own verification (§6) runs the
  canonical installed-allocator `bench:table` + IAI on CI, which covers
  that layer at the standard bench set"; a dedicated installed-chain slot
  is only the named revisit trigger if the owner wants application-layer
  confirmation. That §6 verification has not been run and remains part of
  the future flip, not of this slot.
- **One host per run; hosts differ across runs** (`GENERATED:P619:host`).
  No figure is pooled across runs; cross-run comparisons above are
  qualitative only.
- **CPU CLASS changed between run1/rep1 and the verdict run rep2:** run1
  and rep1 ran on AMD EPYC (azure kernels), rep2 - the run whose verdict
  is adopted under R-A - ran on Intel Xeon (aws kernel)
  (`GENERATED:P619:host`). Design §3.7 names "a host-class change" a
  revisit trigger (P615's letter-D precedent). Recorded here as a
  LIMITATION / open item for the owner: the D verdict itself is a
  memory-axis contradiction (memory rule, not the time axis), and D holds
  in ALL THREE runs including the two same-class runs, but any future
  re-dispatch or default-flip evidence should account for the class
  change; no machine names are recorded in this report (see the
  `GENERATED:P619:host` block).
- **THP/transparent huge pages and madvise behavior** are recorded
  (`always [madvise] never` in all three runs) but not controlled as a
  variable.
- **Time axis per the adopted R-A reading:** rep2's anchors are clean, so
  under R-A the time guards of rep2 are evaluable - and they still fail:
  the on/off guard fails in `large` and the arm/mi guard fails in
  `growmix` and `wild` (the only arm/mi failure CREATED by the flag in
  rep2; `GENERATED:P619:mi_guard_split_rep2`, `GENERATED:P619:outcome_rep2`).
  Under
  the stricter reading the time axis is UNKNOWN; the letter is D either
  way.
- **No flag/default decision is made or authorized by this package.** D
  (all three runs) mandates reconciliation first; the default is
  untouched, and `perf(runtime)` was not used.

## Open questions (for the parent task)

1. SS8(a) is now settled procedurally: the adopted reading is R-A (last
   clean repeat carries the verdict), per the P615 precedent; the stricter
   reading is recorded and NOT adopted. What remains open is the owner's
   reconciliation of the D contradiction itself.
2. Whether the boundary-arm re-interpretation above should redefine what
   "boundary" means for future slots: by design (P619 design :55/:125) the
   cache_off boundary is an UPPER bound on the flag's WIN, i.e. a LOWER
   bound on the flag's peak memory — and in all three runs it proved an
   UNRELIABLE lower bound (INFERRED hypothesis, unresolved: inflated by
   huge-page granularity). A design
   question, not decidable from this data.
3. Whether the §3.7 "do not repeat" trigger permits the minimal
   diagnostics above (THP `never` pair; dense-touch ON variant) as NEW
   preregistered slots.
4. Storage policy for the three ~4.55 MiB (uncompressed) `journal.jsonl`
   files committed INSIDE the 990101-byte tar.gz — see
   `docs/perf/p619/results/README.md`.

## Identities (from the artifact files; two DISTINCT trees recorded separately)

- carrier branch: `p756-p619-slot-run1-20261220`; carrier commit
  `19860973ff445b3e3f13fd216f6e625c60446c4e`; carrier tree
  `cdb2cca1cb6fcaa226c076a7fd35ba3c532fd5a7` (per-run `commit.txt` /
  `tree.txt`, fail-closed checked by the digest).
- source commit (main): `ce6384e3ce5203d7bc05c5008016de1b7f9e4c9e`;
  source tree `88b355e8928ad7d4b63d33bc185209468dbd8af6`; the carrier
  differs from the source ONLY in `.github/workflows/g1-leafpool-paired.yml`
  — no source code or Cargo.toml change.
- future archive tag (to be created by the parent task; no tag created
  here): `archive/p756-p619-slot-run1-20261220`.
- per-run passports (CI run id, CPU model, kernel release, features,
  binary sha256): `manifest.sha256.json` `runs` and the
  `GENERATED:P619:host` block; runner hostnames are REDACTED in this
  report (P619's own stricter choice — the P613 package, by contrast,
  stores its hostname openly in its manifest) and appear only inside the
  archive members.
- package provenance: the digest script
  `docs/perf/p619/p619_results_digest.py` is the single generator of every
  GENERATED block, the digest file and the CSV (the script is under the
  1000-line package limit; the exact line count is recorded in
  `docs/perf/p619/results/README.md`). The repo-level
  `scripts/verify-structure-limits.mjs` / `verify-doc-inventories.mjs` do
  NOT audit `docs/` content and are not cited as package verification; the
  package's own verification is the digest `--check` above.

<!-- GENERATED:P619:identity BEGIN -->
### P619 slot runs identity (GENERATED; one CI job per run, one host per run; runs never pooled; every figure within-run; the three runs share the frozen slot identity, asserted equal)

- run1: run id 50677677953 (artifact dir p619-run1); commit 19860973ff445b3e3f13fd216f6e625c60446c4e; tree cdb2cca1cb6fcaa226c076a7fd35ba3c532fd5a7; features `production internals bench-internals`; cargo_lock_sha256 d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4; binary sha256 f58023e99146656dc5b70e07791e509176fa07d425223b7683bf6996924d2d26
- rep1: run id 50678983706 (artifact dir p619-50678983706); commit 19860973ff445b3e3f13fd216f6e625c60446c4e; tree cdb2cca1cb6fcaa226c076a7fd35ba3c532fd5a7; features `production internals bench-internals`; cargo_lock_sha256 d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4; binary sha256 ca27da87c9074f22e03ddab0e04dae0a3dd911032d9cfde9626c66c286a234df
- rep2: run id 50680152891 (artifact dir p619-50680152891); commit 19860973ff445b3e3f13fd216f6e625c60446c4e; tree cdb2cca1cb6fcaa226c076a7fd35ba3c532fd5a7; features `production internals bench-internals`; cargo_lock_sha256 d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4; binary sha256 98a474cab470e6e2a4b9ee76f444d4c5cf02e19d8478c90d099d2abd384a7139
- grid per run: 1344 clean records (6 scenarios x 7 rounds x 2 comparators x 4 ABBA arm blocks x 4) + 120 diagnostic records (n=5 per sefer-family arm x scenario); sefer-family clean 672
- SS8(a) procedure (computed from the anchors): run1 (50677677953): anchors inside window 5/6 scenarios (numerator = scenarios with CI inside [0.98, 1.02], denominator = all 6); outside: regrow
- outcome letters across the three runs: run1 = D, rep1 = D, rep2 = D (see d_keys_large for the per-run D forms)
<!-- GENERATED:P619:identity END -->
<!-- GENERATED:P619:host BEGIN -->
### Host facts (GENERATED; ONE host per run; hosts are never pooled and every figure is within-run only; the three runs of the SS8(a) repeat procedure landed on runner VMs whose CPU model may differ ACROSS runs -- recorded per run, not pooled)

- run1 (50677677953):
  - host: <redacted-runner-hostname>
  - kernel: Linux <redacted-runner-hostname> 7.0.0-1024-azure #25-Ubuntu SMP PREEMPT Wed Dec  2 14:21:04 UTC 2026 x86_64 GNU/Linux
  - cpu: AMD EPYC 9V74 80-Core Processor
  - thp: always [madvise] never
  - libc: glibc 2.43
  - rustc: rustc 1.100.1 (20ddd0171 2026-11-25)
  - cargo: cargo 1.100.1 (3acc79c0c 2026-11-05)
  - mimalloc: version = "0.1.52"
- rep1 (50678983706):
  - host: <redacted-runner-hostname>
  - kernel: Linux <redacted-runner-hostname> 7.0.0-1024-azure #25-Ubuntu SMP PREEMPT Wed Dec  2 14:21:04 UTC 2026 x86_64 GNU/Linux
  - cpu: AMD EPYC 9V45 96-Core Processor
  - thp: always [madvise] never
  - libc: glibc 2.43
  - rustc: rustc 1.100.1 (20ddd0171 2026-11-25)
  - cargo: cargo 1.100.1 (3acc79c0c 2026-11-05)
  - mimalloc: version = "0.1.52"
- rep2 (50680152891):
  - host: <redacted-runner-hostname>
  - kernel: Linux <redacted-runner-hostname> 7.0.0-1021-aws #22-Ubuntu SMP PREEMPT Wed Dec  2 13:39:49 UTC 2026 x86_64 GNU/Linux
  - cpu: Intel(R) Xeon(R) 6975P-C
  - thp: always [madvise] never
  - libc: glibc 2.43
  - rustc: rustc 1.100.1 (20ddd0171 2026-11-25)
  - cargo: cargo 1.100.1 (3acc79c0c 2026-11-05)
  - mimalloc: version = "0.1.52"
- CPU model identical across the three runs: False (run1 = AMD EPYC 9V74 80-Core Processor; rep1 = AMD EPYC 9V45 96-Core Processor; rep2 = Intel(R) Xeon(R) 6975P-C)
<!-- GENERATED:P619:host END -->
<!-- GENERATED:P619:ss8_procedure BEGIN -->
### SS8(a) control-anchor procedure, computed from the data (GENERATED; window [0.98, 1.02] on the sefer_control/sefer CI; per run the scenarios whose anchor is INSIDE the window are counted -- nothing here is hand-typed)

- run1 (50677677953): anchors inside window 5/6 scenarios (numerator = scenarios with CI inside [0.98, 1.02], denominator = all 6); outside: regrow
- rep1 (50678983706): anchors inside window 3/6 scenarios (numerator = scenarios with CI inside [0.98, 1.02], denominator = all 6); outside: large, wild, grow1k
- rep2 (50680152891): anchors inside window 6/6 scenarios (numerator = scenarios with CI inside [0.98, 1.02], denominator = all 6); outside: none -> time axis TRUSTED for this run
- repeats consumed: run1 failed in regrow -> re-dispatch 1 (rep1) failed in large, wild, grow1k -> re-dispatch 2 (rep2); runs with ALL anchors clean: rep2 (numerator = fully clean runs, denominator = 3 runs); ADOPTED READING (P615 precedent): the last clean repeat carries the verdict; under the alternative stricter reading (any failed anchor keeps the time axis UNKNOWN) that reading is recorded and NOT adopted (the report prose lists it; the per-run letters stay whatever SLOT.outcome computes above)
<!-- GENERATED:P619:ss8_procedure END -->
<!-- GENERATED:P619:d_keys_large BEGIN -->
### D-contradiction key numbers in `large` (GENERATED; run 50677677953; medians over ALL 28 clean records of the arm; per-run letters run1 = D, rep1 = D, rep2 = D, computed by the frozen SLOT.outcome and asserted equal to the archived summaries; per-run D forms at the bottom)

- ON (sefer_decommit_on) median peak: 114212864 B (108.9 MiB)
- boundary (sefer_cache_off) median peak: 149977088 B (143.0 MiB)
- baseline (sefer) median peak: 551571456 B (526.0 MiB)
- ON/baseline ratio (numerator = ON median = 114212864 B, denominator = baseline median = 551571456 B): 0.2071
- boundary/baseline ratio (numerator = boundary median = 149977088 B, denominator = baseline median = 551571456 B): 0.2719
- ON boundary gap (numerator = boundary median - ON median = 35764224 B, denominator = baseline median = 551571456 B): 6.4841%; ON median strictly below the boundary beyond the 5 bp noise band: True (computed HERE by the frozen SLOT._gt_band wrapper gt_band on exact rationals; False would fail the block)
- per-run letters (D forms per run; no outcome changes any default, design SS3.4; D = stop and reconcile before any flag/default conclusion): run1 = D (beyond band: True; D form (a)); rep1 = D (beyond band: True; D form (a)); rep2 = D (beyond band: True; D form (a))
<!-- GENERATED:P619:d_keys_large END -->
<!-- GENERATED:P619:memory_time_run1 BEGIN -->
### Run run1 (50677677953): memory and time, 6 scenarios x 4 arms (GENERATED; medians over ALL 28 clean records of an arm in a scenario; bytes exact, MiB display only; time = frozen slot estimator, GM of per-round block-mean ns_per_op log ratios, 95% Student-t df=6; vs-sefer reduction % numerator = sefer median minus arm median, denominator = sefer median; substantial = design SS3.3a >= 10% AND >= 16 MiB in BOTH comparator block pairs, computed by the frozen tool; dual memory rule > 1.10 AND > 64 MiB is the default-safety breach indicator)

| scenario | arm | n | median peak (B) | median (MiB) | min (B) | max (B) | sefer reduction (num/den) | substantial | mem rule vs sys | mem rule vs mi | time GM vs mi [95% CI] | time GM vs sys [95% CI] | paired GM vs sefer [95% CI] |
|---|---|---:|---:|---:|---:|---:|---|---|---|---|---|---|---|
| growmix | sefer | 28 | 1286662144 | 1227.1 | 1286516736 | 1286717440 | +0.00% (numerator = sefer block median minus arm block median (mi blocks) = +0 B, denominator = sefer block median (mi blocks) = 1286703104 B) | no | BREACH | no breach | 1.2946 [1.2488, 1.3420] | 0.2920 [0.2862, 0.2980] | n/a (base) |
| growmix | sefer_control | 28 | 1286678528 | 1227.1 | 1286569984 | 1286717440 | +0.00% (numerator = sefer block median minus arm block median (mi blocks) = +38912 B, denominator = sefer block median (mi blocks) = 1286703104 B) | no | BREACH | no breach | 1.2996 [1.2861, 1.3132] | 0.2889 [0.2859, 0.2919] | 0.9959 [0.9835, 1.0085] |
| growmix | sefer_decommit_on | 28 | 1286696960 | 1227.1 | 1286598656 | 1286717440 | +0.00% (numerator = sefer block median minus arm block median (mi blocks) = +10240 B, denominator = sefer block median (mi blocks) = 1286703104 B) | no | BREACH | no breach | 1.3066 [1.2850, 1.3286] | 0.2887 [0.2832, 0.2944] | 0.9946 [0.9845, 1.0049] |
| growmix | sefer_cache_off | 28 | 1286692864 | 1227.1 | 1286561792 | 1286717440 | +0.00% (numerator = sefer block median minus arm block median (mi blocks) = +8192 B, denominator = sefer block median (mi blocks) = 1286703104 B) | no | BREACH | no breach | 1.2794 [1.2110, 1.3516] | 0.2891 [0.2828, 0.2955] | 0.9967 [0.9881, 1.0055] |
| regrow | sefer | 28 | 653457408 | 623.2 | 653242368 | 653492224 | +0.00% (numerator = sefer block median minus arm block median (mi blocks) = +0 B, denominator = sefer block median (mi blocks) = 653443072 B) | no | BREACH | no breach | 1.1411 [1.1223, 1.1602] | 0.3201 [0.3139, 0.3264] | n/a (base) |
| regrow | sefer_control | 28 | 653475840 | 623.2 | 653287424 | 653500416 | +0.00% (numerator = sefer block median minus arm block median (mi blocks) = +0 B, denominator = sefer block median (mi blocks) = 653443072 B) | no | BREACH | no breach | 1.1361 [1.0707, 1.2054] | 0.3219 [0.3164, 0.3276] | 1.0055 [0.9904, 1.0208] |
| regrow | sefer_decommit_on | 28 | 653463552 | 623.2 | 653275136 | 653500416 | -0.00% (numerator = sefer block median minus arm block median (mi blocks) = -2048 B, denominator = sefer block median (mi blocks) = 653443072 B) | no | BREACH | no breach | 1.1297 [1.1095, 1.1504] | 0.3183 [0.3116, 0.3252] | 0.9879 [0.9688, 1.0074] |
| regrow | sefer_cache_off | 28 | 653451264 | 623.2 | 653238272 | 653496320 | -0.00% (numerator = sefer block median minus arm block median (mi blocks) = -22528 B, denominator = sefer block median (mi blocks) = 653443072 B) | no | BREACH | no breach | 1.1187 [1.1001, 1.1376] | 0.3194 [0.3158, 0.3230] | 0.9924 [0.9748, 1.0102] |
| large | sefer | 28 | 551571456 | 526.0 | 551518208 | 551591936 | +0.00% (numerator = sefer block median minus arm block median (mi blocks) = +0 B, denominator = sefer block median (mi blocks) = 551569408 B) | no | BREACH | no breach | 0.7119 [0.7069, 0.7169] | 3.2721 [3.2362, 3.3085] | n/a (base) |
| large | sefer_control | 28 | 551577600 | 526.0 | 551493632 | 551596032 | -0.00% (numerator = sefer block median minus arm block median (mi blocks) = -10240 B, denominator = sefer block median (mi blocks) = 551569408 B) | no | BREACH | no breach | 0.7042 [0.6909, 0.7178] | 3.2427 [3.2070, 3.2787] | 0.9994 [0.9956, 1.0032] |
| large | sefer_decommit_on | 28 | 114212864 | 108.9 | 114151424 | 114249728 | +79.29% (numerator = sefer block median minus arm block median (mi blocks) = +437360640 B, denominator = sefer block median (mi blocks) = 551569408 B) | YES | BREACH | no breach | 1.4493 [1.4210, 1.4781] | 6.3551 [5.8221, 6.9370] | 2.0410 [2.0127, 2.0698] |
| large | sefer_cache_off | 28 | 149977088 | 143.0 | 149913600 | 150032384 | +72.81% (numerator = sefer block median minus arm block median (mi blocks) = +401590272 B, denominator = sefer block median (mi blocks) = 551569408 B) | YES | BREACH | no breach | 3.1756 [3.0938, 3.2596] | 14.2178 [13.9346, 14.5067] | 4.4381 [4.3722, 4.5050] |
| wild | sefer | 28 | 121024512 | 115.4 | 120901632 | 121090048 | +0.00% (numerator = sefer block median minus arm block median (mi blocks) = +0 B, denominator = sefer block median (mi blocks) = 121028608 B) | no | BREACH | no breach | 1.3308 [1.2926, 1.3702] | 0.7675 [0.7596, 0.7755] | n/a (base) |
| wild | sefer_control | 28 | 121059328 | 115.5 | 120815616 | 121090048 | -0.02% (numerator = sefer block median minus arm block median (mi blocks) = -28672 B, denominator = sefer block median (mi blocks) = 121028608 B) | no | BREACH | no breach | 1.3043 [1.2646, 1.3452] | 0.7535 [0.7264, 0.7816] | 0.9971 [0.9853, 1.0091] |
| wild | sefer_decommit_on | 28 | 97789952 | 93.3 | 97693696 | 97894400 | +19.21% (numerator = sefer block median minus arm block median (mi blocks) = +23248896 B, denominator = sefer block median (mi blocks) = 121028608 B) | YES | no breach | no breach | 1.4604 [1.4254, 1.4962] | 0.8654 [0.8532, 0.8777] | 1.1166 [1.1000, 1.1335] |
| wild | sefer_cache_off | 28 | 97710080 | 93.2 | 97525760 | 97775616 | +19.26% (numerator = sefer block median minus arm block median (mi blocks) = +23314432 B, denominator = sefer block median (mi blocks) = 121028608 B) | YES | no breach | no breach | 1.8993 [1.8657, 1.9336] | 1.1314 [1.1046, 1.1589] | 1.4554 [1.4302, 1.4811] |
| phase | sefer | 28 | 310726656 | 296.3 | 310611968 | 310779904 | +0.00% (numerator = sefer block median minus arm block median (mi blocks) = +0 B, denominator = sefer block median (mi blocks) = 310728704 B) | no | BREACH | no breach | 1.1626 [1.1401, 1.1854] | 0.5059 [0.4961, 0.5159] | n/a (base) |
| phase | sefer_control | 28 | 310700032 | 296.3 | 310558720 | 310747136 | +0.01% (numerator = sefer block median minus arm block median (mi blocks) = +30720 B, denominator = sefer block median (mi blocks) = 310728704 B) | no | BREACH | no breach | 1.1508 [1.1417, 1.1599] | 0.5042 [0.4994, 0.5090] | 0.9916 [0.9808, 1.0025] |
| phase | sefer_decommit_on | 28 | 304533504 | 290.4 | 304402432 | 304582656 | +1.99% (numerator = sefer block median minus arm block median (mi blocks) = +6178816 B, denominator = sefer block median (mi blocks) = 310728704 B) | no | BREACH | no breach | 1.1686 [1.1541, 1.1834] | 0.5146 [0.5097, 0.5196] | 1.0114 [1.0002, 1.0227] |
| phase | sefer_cache_off | 28 | 304498688 | 290.4 | 304365568 | 304570368 | +2.00% (numerator = sefer block median minus arm block median (mi blocks) = +6230016 B, denominator = sefer block median (mi blocks) = 310728704 B) | no | BREACH | no breach | 1.2366 [1.2014, 1.2729] | 0.5344 [0.5271, 0.5418] | 1.0618 [1.0434, 1.0806] |
| grow1k | sefer | 28 | 1102786560 | 1051.7 | 1102700544 | 1102802944 | +0.00% (numerator = sefer block median minus arm block median (mi blocks) = +0 B, denominator = sefer block median (mi blocks) = 1102780416 B) | no | no breach | no breach | 0.9631 [0.9456, 0.9808] | 0.1596 [0.1559, 0.1634] | n/a (base) |
| grow1k | sefer_control | 28 | 1102759936 | 1051.7 | 1102622720 | 1102802944 | +0.00% (numerator = sefer block median minus arm block median (mi blocks) = +12288 B, denominator = sefer block median (mi blocks) = 1102780416 B) | no | no breach | no breach | 0.9264 [0.8934, 0.9606] | 0.1616 [0.1593, 0.1639] | 1.0037 [0.9949, 1.0127] |
| grow1k | sefer_decommit_on | 28 | 1102780416 | 1051.7 | 1102663680 | 1102811136 | -0.00% (numerator = sefer block median minus arm block median (mi blocks) = -10240 B, denominator = sefer block median (mi blocks) = 1102780416 B) | no | no breach | no breach | 0.9471 [0.9233, 0.9715] | 0.1606 [0.1570, 0.1643] | 1.0033 [0.9964, 1.0102] |
| grow1k | sefer_cache_off | 28 | 1102768128 | 1051.7 | 1102675968 | 1102802944 | +0.00% (numerator = sefer block median minus arm block median (mi blocks) = +18432 B, denominator = sefer block median (mi blocks) = 1102780416 B) | no | no breach | no breach | 0.9595 [0.9432, 0.9760] | 0.1614 [0.1599, 0.1628] | 1.0019 [0.9931, 1.0108] |

Comparator bases (medians over ALL their clean records per scenario; statistics named by code):
- mi: median peak 1218969600 B (1162.5 MiB) over n=56 per scenario; example growmix: 1218969600 B over n=56
- sys: median peak 1122721792 B (1070.7 MiB) over n=56 per scenario; example growmix: 1122721792 B over n=56
<!-- GENERATED:P619:memory_time_run1 END -->
<!-- GENERATED:P619:memory_time_rep1 BEGIN -->
### Run rep1 (50678983706): memory and time, 6 scenarios x 4 arms (GENERATED; medians over ALL 28 clean records of an arm in a scenario; bytes exact, MiB display only; time = frozen slot estimator, GM of per-round block-mean ns_per_op log ratios, 95% Student-t df=6; vs-sefer reduction % numerator = sefer median minus arm median, denominator = sefer median; substantial = design SS3.3a >= 10% AND >= 16 MiB in BOTH comparator block pairs, computed by the frozen tool; dual memory rule > 1.10 AND > 64 MiB is the default-safety breach indicator)

| scenario | arm | n | median peak (B) | median (MiB) | min (B) | max (B) | sefer reduction (num/den) | substantial | mem rule vs sys | mem rule vs mi | time GM vs mi [95% CI] | time GM vs sys [95% CI] | paired GM vs sefer [95% CI] |
|---|---|---:|---:|---:|---:|---:|---|---|---|---|---|---|---|
| growmix | sefer | 28 | 1286684672 | 1227.1 | 1286451200 | 1286721536 | +0.00% (numerator = sefer block median minus arm block median (mi blocks) = +0 B, denominator = sefer block median (mi blocks) = 1286672384 B) | no | BREACH | no breach | 1.2788 [1.2679, 1.2899] | 0.3265 [0.3243, 0.3287] | n/a (base) |
| growmix | sefer_control | 28 | 1286703104 | 1227.1 | 1286586368 | 1286717440 | -0.00% (numerator = sefer block median minus arm block median (mi blocks) = -30720 B, denominator = sefer block median (mi blocks) = 1286672384 B) | no | BREACH | no breach | 1.2824 [1.2722, 1.2928] | 0.3242 [0.3215, 0.3269] | 1.0013 [0.9963, 1.0063] |
| growmix | sefer_decommit_on | 28 | 1286686720 | 1227.1 | 1286615040 | 1286721536 | -0.00% (numerator = sefer block median minus arm block median (mi blocks) = -12288 B, denominator = sefer block median (mi blocks) = 1286672384 B) | no | BREACH | no breach | 1.2761 [1.2641, 1.2882] | 0.3205 [0.3166, 0.3245] | 1.0014 [0.9939, 1.0090] |
| growmix | sefer_cache_off | 28 | 1286680576 | 1227.1 | 1286529024 | 1286717440 | -0.00% (numerator = sefer block median minus arm block median (mi blocks) = -6144 B, denominator = sefer block median (mi blocks) = 1286672384 B) | no | BREACH | no breach | 1.2326 [1.1710, 1.2973] | 0.3218 [0.3181, 0.3255] | 1.0007 [0.9941, 1.0073] |
| regrow | sefer | 28 | 653445120 | 623.2 | 653209600 | 653500416 | +0.00% (numerator = sefer block median minus arm block median (mi blocks) = +0 B, denominator = sefer block median (mi blocks) = 653432832 B) | no | BREACH | no breach | 1.1987 [1.1812, 1.2166] | 0.3603 [0.3576, 0.3630] | n/a (base) |
| regrow | sefer_control | 28 | 653447168 | 623.2 | 653287424 | 653496320 | -0.00% (numerator = sefer block median minus arm block median (mi blocks) = -10240 B, denominator = sefer block median (mi blocks) = 653432832 B) | no | BREACH | no breach | 1.1877 [1.1667, 1.2091] | 0.3615 [0.3539, 0.3693] | 1.0055 [0.9993, 1.0117] |
| regrow | sefer_decommit_on | 28 | 653438976 | 623.2 | 653250560 | 653492224 | -0.00% (numerator = sefer block median minus arm block median (mi blocks) = -16384 B, denominator = sefer block median (mi blocks) = 653432832 B) | no | BREACH | no breach | 1.1985 [1.1765, 1.2209] | 0.3679 [0.3589, 0.3772] | 1.0103 [0.9993, 1.0213] |
| regrow | sefer_cache_off | 28 | 653449216 | 623.2 | 653246464 | 653500416 | -0.00% (numerator = sefer block median minus arm block median (mi blocks) = -16384 B, denominator = sefer block median (mi blocks) = 653432832 B) | no | BREACH | no breach | 1.1982 [1.1842, 1.2124] | 0.3655 [0.3581, 0.3731] | 1.0125 [1.0007, 1.0245] |
| large | sefer | 28 | 551555072 | 526.0 | 551473152 | 551604224 | +0.00% (numerator = sefer block median minus arm block median (mi blocks) = +0 B, denominator = sefer block median (mi blocks) = 551553024 B) | no | BREACH | no breach | 0.6618 [0.6532, 0.6706] | 4.2796 [4.1897, 4.3714] | n/a (base) |
| large | sefer_control | 28 | 551553024 | 526.0 | 551469056 | 551596032 | -0.00% (numerator = sefer block median minus arm block median (mi blocks) = -24576 B, denominator = sefer block median (mi blocks) = 551553024 B) | no | BREACH | no breach | 0.6810 [0.6385, 0.7264] | 4.3863 [4.2263, 4.5523] | 1.0204 [0.9769, 1.0659] |
| large | sefer_decommit_on | 28 | 114198528 | 108.9 | 114143232 | 114249728 | +79.30% (numerator = sefer block median minus arm block median (mi blocks) = +437358592 B, denominator = sefer block median (mi blocks) = 551553024 B) | YES | BREACH | no breach | 1.3468 [1.2532, 1.4474] | 8.3488 [8.1777, 8.5235] | 1.9878 [1.8979, 2.0820] |
| large | sefer_cache_off | 28 | 150001664 | 143.1 | 149897216 | 150032384 | +72.80% (numerator = sefer block median minus arm block median (mi blocks) = +401541120 B, denominator = sefer block median (mi blocks) = 551553024 B) | YES | BREACH | no breach | 3.0219 [2.8138, 3.2453] | 19.2285 [18.6599, 19.8144] | 4.5094 [4.3397, 4.6858] |
| wild | sefer | 28 | 121034752 | 115.4 | 120844288 | 121090048 | +0.00% (numerator = sefer block median minus arm block median (mi blocks) = +0 B, denominator = sefer block median (mi blocks) = 121022464 B) | no | BREACH | no breach | 1.2321 [1.2207, 1.2437] | 0.7572 [0.7328, 0.7824] | n/a (base) |
| wild | sefer_control | 28 | 121047040 | 115.4 | 120897536 | 121085952 | -0.03% (numerator = sefer block median minus arm block median (mi blocks) = -30720 B, denominator = sefer block median (mi blocks) = 121022464 B) | no | BREACH | no breach | 1.1829 [1.1018, 1.2699] | 0.7490 [0.7402, 0.7578] | 0.9908 [0.9775, 1.0043] |
| wild | sefer_decommit_on | 28 | 97800192 | 93.3 | 97636352 | 97857536 | +19.19% (numerator = sefer block median minus arm block median (mi blocks) = +23222272 B, denominator = sefer block median (mi blocks) = 121022464 B) | YES | no breach | no breach | 1.3884 [1.3581, 1.4193] | 0.8520 [0.8191, 0.8861] | 1.1353 [1.1213, 1.1495] |
| wild | sefer_cache_off | 28 | 97730560 | 93.2 | 97591296 | 97898496 | +19.23% (numerator = sefer block median minus arm block median (mi blocks) = +23267328 B, denominator = sefer block median (mi blocks) = 121022464 B) | YES | no breach | no breach | 1.8651 [1.8278, 1.9032] | 1.1458 [1.1301, 1.1618] | 1.5151 [1.4904, 1.5403] |
| phase | sefer | 28 | 310710272 | 296.3 | 310566912 | 310747136 | +0.00% (numerator = sefer block median minus arm block median (mi blocks) = +0 B, denominator = sefer block median (mi blocks) = 310697984 B) | no | BREACH | no breach | 1.1066 [1.0889, 1.1245] | 0.4856 [0.4799, 0.4914] | n/a (base) |
| phase | sefer_control | 28 | 310693888 | 296.3 | 310583296 | 310747136 | +0.00% (numerator = sefer block median minus arm block median (mi blocks) = +2048 B, denominator = sefer block median (mi blocks) = 310697984 B) | no | BREACH | no breach | 1.0633 [1.0206, 1.1079] | 0.4850 [0.4748, 0.4955] | 0.9972 [0.9841, 1.0104] |
| phase | sefer_decommit_on | 28 | 304523264 | 290.4 | 304394240 | 304590848 | +1.99% (numerator = sefer block median minus arm block median (mi blocks) = +6184960 B, denominator = sefer block median (mi blocks) = 310697984 B) | no | BREACH | no breach | 1.1206 [1.0951, 1.1467] | 0.4986 [0.4925, 0.5048] | 1.0165 [1.0039, 1.0294] |
| phase | sefer_cache_off | 28 | 304508928 | 290.4 | 304357376 | 304566272 | +1.99% (numerator = sefer block median minus arm block median (mi blocks) = +6174720 B, denominator = sefer block median (mi blocks) = 310697984 B) | no | BREACH | no breach | 1.1925 [1.1744, 1.2108] | 0.5255 [0.5094, 0.5421] | 1.0762 [1.0464, 1.1068] |
| grow1k | sefer | 28 | 1102751744 | 1051.7 | 1102606336 | 1102807040 | +0.00% (numerator = sefer block median minus arm block median (mi blocks) = +0 B, denominator = sefer block median (mi blocks) = 1102751744 B) | no | no breach | no breach | 1.0014 [0.9952, 1.0077] | 0.2117 [0.2088, 0.2146] | n/a (base) |
| grow1k | sefer_control | 28 | 1102784512 | 1051.7 | 1102667776 | 1102811136 | -0.00% (numerator = sefer block median minus arm block median (mi blocks) = -16384 B, denominator = sefer block median (mi blocks) = 1102751744 B) | no | no breach | no breach | 0.9985 [0.9745, 1.0231] | 0.2187 [0.2000, 0.2392] | 1.0215 [0.9735, 1.0718] |
| grow1k | sefer_decommit_on | 28 | 1102774272 | 1051.7 | 1102589952 | 1102802944 | -0.00% (numerator = sefer block median minus arm block median (mi blocks) = -22528 B, denominator = sefer block median (mi blocks) = 1102751744 B) | no | no breach | no breach | 0.9838 [0.9628, 1.0052] | 0.2084 [0.2032, 0.2137] | 1.0015 [0.9904, 1.0127] |
| grow1k | sefer_cache_off | 28 | 1102774272 | 1051.7 | 1102725120 | 1102811136 | -0.00% (numerator = sefer block median minus arm block median (mi blocks) = -26624 B, denominator = sefer block median (mi blocks) = 1102751744 B) | no | no breach | no breach | 0.9825 [0.9581, 1.0075] | 0.2094 [0.2045, 0.2144] | 0.9977 [0.9870, 1.0085] |

Comparator bases (medians over ALL their clean records per scenario; statistics named by code):
- mi: median peak 1218973696 B (1162.5 MiB) over n=56 per scenario; example growmix: 1218973696 B over n=56
- sys: median peak 1122738176 B (1070.7 MiB) over n=56 per scenario; example growmix: 1122738176 B over n=56
<!-- GENERATED:P619:memory_time_rep1 END -->
<!-- GENERATED:P619:memory_time_rep2 BEGIN -->
### Run rep2 (50680152891): memory and time, 6 scenarios x 4 arms (GENERATED; medians over ALL 28 clean records of an arm in a scenario; bytes exact, MiB display only; time = frozen slot estimator, GM of per-round block-mean ns_per_op log ratios, 95% Student-t df=6; vs-sefer reduction % numerator = sefer median minus arm median, denominator = sefer median; substantial = design SS3.3a >= 10% AND >= 16 MiB in BOTH comparator block pairs, computed by the frozen tool; dual memory rule > 1.10 AND > 64 MiB is the default-safety breach indicator)

| scenario | arm | n | median peak (B) | median (MiB) | min (B) | max (B) | sefer reduction (num/den) | substantial | mem rule vs sys | mem rule vs mi | time GM vs mi [95% CI] | time GM vs sys [95% CI] | paired GM vs sefer [95% CI] |
|---|---|---:|---:|---:|---:|---:|---|---|---|---|---|---|---|
| growmix | sefer | 28 | 1286825984 | 1227.2 | 1286733824 | 1286930432 | +0.00% (numerator = sefer block median minus arm block median (mi blocks) = +0 B, denominator = sefer block median (mi blocks) = 1286791168 B) | no | BREACH | no breach | 1.1155 [1.1085, 1.1226] | 0.4605 [0.4544, 0.4666] | n/a (base) |
| growmix | sefer_control | 28 | 1286844416 | 1227.2 | 1286774784 | 1286930432 | -0.00% (numerator = sefer block median minus arm block median (mi blocks) = -53248 B, denominator = sefer block median (mi blocks) = 1286791168 B) | no | BREACH | no breach | 1.1179 [1.1065, 1.1295] | 0.4541 [0.4484, 0.4599] | 0.9993 [0.9924, 1.0062] |
| growmix | sefer_decommit_on | 28 | 1286791168 | 1227.2 | 1286709248 | 1286926336 | +0.00% (numerator = sefer block median minus arm block median (mi blocks) = +4096 B, denominator = sefer block median (mi blocks) = 1286791168 B) | no | BREACH | no breach | 1.1181 [1.0982, 1.1383] | 0.4584 [0.4527, 0.4641] | 1.0049 [0.9911, 1.0189] |
| growmix | sefer_cache_off | 28 | 1286848512 | 1227.2 | 1286696960 | 1286934528 | -0.00% (numerator = sefer block median minus arm block median (mi blocks) = -57344 B, denominator = sefer block median (mi blocks) = 1286791168 B) | no | BREACH | no breach | 1.1189 [1.1085, 1.1294] | 0.4633 [0.4588, 0.4678] | 0.9993 [0.9885, 1.0102] |
| regrow | sefer | 28 | 653563904 | 623.3 | 653414400 | 653701120 | +0.00% (numerator = sefer block median minus arm block median (mi blocks) = +0 B, denominator = sefer block median (mi blocks) = 653568000 B) | no | BREACH | no breach | 1.0419 [1.0293, 1.0546] | 0.4380 [0.4305, 0.4456] | n/a (base) |
| regrow | sefer_control | 28 | 653565952 | 623.3 | 653434880 | 653709312 | +0.00% (numerator = sefer block median minus arm block median (mi blocks) = +0 B, denominator = sefer block median (mi blocks) = 653568000 B) | no | BREACH | no breach | 1.0422 [1.0335, 1.0510] | 0.4400 [0.4377, 0.4424] | 0.9978 [0.9938, 1.0018] |
| regrow | sefer_decommit_on | 28 | 653606912 | 623.3 | 653422592 | 653709312 | -0.01% (numerator = sefer block median minus arm block median (mi blocks) = -45056 B, denominator = sefer block median (mi blocks) = 653568000 B) | no | BREACH | no breach | 1.0411 [1.0322, 1.0500] | 0.4390 [0.4337, 0.4443] | 0.9971 [0.9888, 1.0055] |
| regrow | sefer_cache_off | 28 | 653565952 | 623.3 | 653426688 | 653705216 | +0.00% (numerator = sefer block median minus arm block median (mi blocks) = +0 B, denominator = sefer block median (mi blocks) = 653568000 B) | no | BREACH | no breach | 1.0383 [1.0264, 1.0503] | 0.4415 [0.4368, 0.4462] | 1.0000 [0.9938, 1.0063] |
| large | sefer | 28 | 551667712 | 526.1 | 551608320 | 551809024 | +0.00% (numerator = sefer block median minus arm block median (mi blocks) = +0 B, denominator = sefer block median (mi blocks) = 551667712 B) | no | BREACH | no breach | 0.5530 [0.5473, 0.5587] | 10.0246 [9.5679, 10.5030] | n/a (base) |
| large | sefer_control | 28 | 551671808 | 526.1 | 551624704 | 551804928 | +0.00% (numerator = sefer block median minus arm block median (mi blocks) = +2048 B, denominator = sefer block median (mi blocks) = 551667712 B) | no | BREACH | no breach | 0.5554 [0.5525, 0.5583] | 10.1208 [9.8803, 10.3671] | 1.0010 [0.9875, 1.0147] |
| large | sefer_decommit_on | 28 | 114335744 | 109.0 | 114188288 | 114462720 | +79.27% (numerator = sefer block median minus arm block median (mi blocks) = +437325824 B, denominator = sefer block median (mi blocks) = 551667712 B) | YES | BREACH | no breach | 0.7795 [0.7672, 0.7920] | 13.8145 [13.4592, 14.1791] | 1.4018 [1.3731, 1.4311] |
| large | sefer_cache_off | 28 | 150157312 | 143.2 | 150061056 | 150233088 | +72.79% (numerator = sefer block median minus arm block median (mi blocks) = +401541120 B, denominator = sefer block median (mi blocks) = 551667712 B) | YES | BREACH | no breach | 1.6097 [1.5530, 1.6685] | 29.2331 [28.2925, 30.2051] | 2.8915 [2.8239, 2.9607] |
| wild | sefer | 28 | 121200640 | 115.6 | 121106432 | 121303040 | +0.00% (numerator = sefer block median minus arm block median (mi blocks) = +0 B, denominator = sefer block median (mi blocks) = 121202688 B) | no | BREACH | no breach | 1.0534 [1.0199, 1.0881] | 0.7650 [0.7587, 0.7714] | n/a (base) |
| wild | sefer_control | 28 | 121206784 | 115.6 | 121061376 | 121294848 | -0.02% (numerator = sefer block median minus arm block median (mi blocks) = -22528 B, denominator = sefer block median (mi blocks) = 121202688 B) | no | BREACH | no breach | 1.0183 [0.9991, 1.0379] | 0.7666 [0.7569, 0.7766] | 0.9933 [0.9818, 1.0051] |
| wild | sefer_decommit_on | 28 | 97933312 | 93.4 | 97808384 | 97996800 | +19.21% (numerator = sefer block median minus arm block median (mi blocks) = +23279616 B, denominator = sefer block median (mi blocks) = 121202688 B) | YES | no breach | no breach | 1.1289 [1.1170, 1.1410] | 0.8266 [0.8200, 0.8331] | 1.0703 [1.0510, 1.0900] |
| wild | sefer_cache_off | 28 | 97853440 | 93.3 | 97783808 | 97980416 | +19.25% (numerator = sefer block median minus arm block median (mi blocks) = +23334912 B, denominator = sefer block median (mi blocks) = 121202688 B) | YES | no breach | no breach | 1.3403 [1.3244, 1.3563] | 0.9791 [0.9746, 0.9837] | 1.2725 [1.2519, 1.2934] |
| phase | sefer | 28 | 310822912 | 296.4 | 310751232 | 310906880 | +0.00% (numerator = sefer block median minus arm block median (mi blocks) = +0 B, denominator = sefer block median (mi blocks) = 310865920 B) | no | BREACH | no breach | 1.0532 [1.0302, 1.0767] | 0.4777 [0.4751, 0.4803] | n/a (base) |
| phase | sefer_control | 28 | 310820864 | 296.4 | 310751232 | 310951936 | +0.02% (numerator = sefer block median minus arm block median (mi blocks) = +47104 B, denominator = sefer block median (mi blocks) = 310865920 B) | no | BREACH | no breach | 1.0447 [1.0377, 1.0517] | 0.4795 [0.4748, 0.4844] | 0.9964 [0.9847, 1.0082] |
| phase | sefer_decommit_on | 28 | 304672768 | 290.6 | 304594944 | 304799744 | +1.99% (numerator = sefer block median minus arm block median (mi blocks) = +6195200 B, denominator = sefer block median (mi blocks) = 310865920 B) | no | BREACH | no breach | 1.0596 [1.0509, 1.0684] | 0.4870 [0.4851, 0.4889] | 1.0122 [1.0031, 1.0213] |
| phase | sefer_cache_off | 28 | 304678912 | 290.6 | 304537600 | 304779264 | +1.99% (numerator = sefer block median minus arm block median (mi blocks) = +6176768 B, denominator = sefer block median (mi blocks) = 310865920 B) | no | BREACH | no breach | 1.0997 [1.0865, 1.1131] | 0.5008 [0.4973, 0.5043] | 1.0427 [1.0300, 1.0555] |
| grow1k | sefer | 28 | 1102759936 | 1051.7 | 1102635008 | 1102815232 | +0.00% (numerator = sefer block median minus arm block median (mi blocks) = +0 B, denominator = sefer block median (mi blocks) = 1102761984 B) | no | no breach | no breach | 0.9638 [0.9404, 0.9877] | 0.4476 [0.4406, 0.4547] | n/a (base) |
| grow1k | sefer_control | 28 | 1102780416 | 1051.7 | 1102606336 | 1102815232 | -0.00% (numerator = sefer block median minus arm block median (mi blocks) = -20480 B, denominator = sefer block median (mi blocks) = 1102761984 B) | no | no breach | no breach | 0.9578 [0.9504, 0.9653] | 0.4462 [0.4428, 0.4497] | 0.9954 [0.9859, 1.0049] |
| grow1k | sefer_decommit_on | 28 | 1102776320 | 1051.7 | 1102610432 | 1102811136 | -0.00% (numerator = sefer block median minus arm block median (mi blocks) = -18432 B, denominator = sefer block median (mi blocks) = 1102761984 B) | no | no breach | no breach | 0.9631 [0.9530, 0.9732] | 0.4483 [0.4421, 0.4545] | 0.9974 [0.9854, 1.0095] |
| grow1k | sefer_cache_off | 28 | 1102800896 | 1051.7 | 1102610432 | 1102811136 | -0.00% (numerator = sefer block median minus arm block median (mi blocks) = -36864 B, denominator = sefer block median (mi blocks) = 1102761984 B) | no | no breach | no breach | 0.9520 [0.9370, 0.9672] | 0.4499 [0.4435, 0.4563] | 0.9988 [0.9843, 1.0135] |

Comparator bases (medians over ALL their clean records per scenario; statistics named by code):
- mi: median peak 1219057664 B (1162.6 MiB) over n=56 per scenario; example growmix: 1219057664 B over n=56
- sys: median peak 1122885632 B (1070.9 MiB) over n=56 per scenario; example growmix: 1122885632 B over n=56
<!-- GENERATED:P619:memory_time_rep2 END -->
<!-- GENERATED:P619:time_run1 BEGIN -->
### Run run1 (50677677953): on/off time, control anchor SS8(a), boundary time (GENERATED; frozen estimator; the UPPER bound is the on/off decision edge: <= 1.10 not worse, <= 0.90 improvement; control window [0.98, 1.02] on the CI; boundary time is INFORMATIONAL, the upper bound of the flag cost)

- growmix on/off (sefer_decommit_on/sefer): GM 0.9946 [0.9845, 1.0049] -> not_worse=PASS improvement=no
- regrow on/off (sefer_decommit_on/sefer): GM 0.9879 [0.9688, 1.0074] -> not_worse=PASS improvement=no
- large on/off (sefer_decommit_on/sefer): GM 2.0410 [2.0127, 2.0698] -> not_worse=FAIL improvement=no
- wild on/off (sefer_decommit_on/sefer): GM 1.1166 [1.1000, 1.1335] -> not_worse=FAIL improvement=no
- phase on/off (sefer_decommit_on/sefer): GM 1.0114 [1.0002, 1.0227] -> not_worse=PASS improvement=no
- grow1k on/off (sefer_decommit_on/sefer): GM 1.0033 [0.9964, 1.0102] -> not_worse=PASS improvement=no

- growmix control anchor (sefer_control/sefer): GM 0.9959 CI [0.9835, 1.0085] -> in window [0.98, 1.02] (trusted)
- regrow control anchor (sefer_control/sefer): GM 1.0055 CI [0.9904, 1.0208] -> OUTSIDE window [0.98, 1.02] (timing UNKNOWN for this run)
- large control anchor (sefer_control/sefer): GM 0.9994 CI [0.9956, 1.0032] -> in window [0.98, 1.02] (trusted)
- wild control anchor (sefer_control/sefer): GM 0.9971 CI [0.9853, 1.0091] -> in window [0.98, 1.02] (trusted)
- phase control anchor (sefer_control/sefer): GM 0.9916 CI [0.9808, 1.0025] -> in window [0.98, 1.02] (trusted)
- grow1k control anchor (sefer_control/sefer): GM 1.0037 CI [0.9949, 1.0127] -> in window [0.98, 1.02] (trusted)

- growmix boundary time (sefer_cache_off/sefer, informational): 0.9967 [0.9881, 1.0055]
- regrow boundary time (sefer_cache_off/sefer, informational): 0.9924 [0.9748, 1.0102]
- large boundary time (sefer_cache_off/sefer, informational): 4.4381 [4.3722, 4.5050]
- wild boundary time (sefer_cache_off/sefer, informational): 1.4554 [1.4302, 1.4811]
- phase boundary time (sefer_cache_off/sefer, informational): 1.0618 [1.0434, 1.0806]
- grow1k boundary time (sefer_cache_off/sefer, informational): 1.0019 [0.9931, 1.0108]
<!-- GENERATED:P619:time_run1 END -->
<!-- GENERATED:P619:time_rep1 BEGIN -->
### Run rep1 (50678983706): on/off time, control anchor SS8(a), boundary time (GENERATED; frozen estimator; the UPPER bound is the on/off decision edge: <= 1.10 not worse, <= 0.90 improvement; control window [0.98, 1.02] on the CI; boundary time is INFORMATIONAL, the upper bound of the flag cost)

- growmix on/off (sefer_decommit_on/sefer): GM 1.0014 [0.9939, 1.0090] -> not_worse=PASS improvement=no
- regrow on/off (sefer_decommit_on/sefer): GM 1.0103 [0.9993, 1.0213] -> not_worse=PASS improvement=no
- large on/off (sefer_decommit_on/sefer): GM 1.9878 [1.8979, 2.0820] -> not_worse=FAIL improvement=no
- wild on/off (sefer_decommit_on/sefer): GM 1.1353 [1.1213, 1.1495] -> not_worse=FAIL improvement=no
- phase on/off (sefer_decommit_on/sefer): GM 1.0165 [1.0039, 1.0294] -> not_worse=PASS improvement=no
- grow1k on/off (sefer_decommit_on/sefer): GM 1.0015 [0.9904, 1.0127] -> not_worse=PASS improvement=no

- growmix control anchor (sefer_control/sefer): GM 1.0013 CI [0.9963, 1.0063] -> in window [0.98, 1.02] (trusted)
- regrow control anchor (sefer_control/sefer): GM 1.0055 CI [0.9993, 1.0117] -> in window [0.98, 1.02] (trusted)
- large control anchor (sefer_control/sefer): GM 1.0204 CI [0.9769, 1.0659] -> OUTSIDE window [0.98, 1.02] (timing UNKNOWN for this run)
- wild control anchor (sefer_control/sefer): GM 0.9908 CI [0.9775, 1.0043] -> OUTSIDE window [0.98, 1.02] (timing UNKNOWN for this run)
- phase control anchor (sefer_control/sefer): GM 0.9972 CI [0.9841, 1.0104] -> in window [0.98, 1.02] (trusted)
- grow1k control anchor (sefer_control/sefer): GM 1.0215 CI [0.9735, 1.0718] -> OUTSIDE window [0.98, 1.02] (timing UNKNOWN for this run)

- growmix boundary time (sefer_cache_off/sefer, informational): 1.0007 [0.9941, 1.0073]
- regrow boundary time (sefer_cache_off/sefer, informational): 1.0125 [1.0007, 1.0245]
- large boundary time (sefer_cache_off/sefer, informational): 4.5094 [4.3397, 4.6858]
- wild boundary time (sefer_cache_off/sefer, informational): 1.5151 [1.4904, 1.5403]
- phase boundary time (sefer_cache_off/sefer, informational): 1.0762 [1.0464, 1.1068]
- grow1k boundary time (sefer_cache_off/sefer, informational): 0.9977 [0.9870, 1.0085]
<!-- GENERATED:P619:time_rep1 END -->
<!-- GENERATED:P619:time_rep2 BEGIN -->
### Run rep2 (50680152891): on/off time, control anchor SS8(a), boundary time (GENERATED; frozen estimator; the UPPER bound is the on/off decision edge: <= 1.10 not worse, <= 0.90 improvement; control window [0.98, 1.02] on the CI; boundary time is INFORMATIONAL, the upper bound of the flag cost)

- growmix on/off (sefer_decommit_on/sefer): GM 1.0049 [0.9911, 1.0189] -> not_worse=PASS improvement=no
- regrow on/off (sefer_decommit_on/sefer): GM 0.9971 [0.9888, 1.0055] -> not_worse=PASS improvement=no
- large on/off (sefer_decommit_on/sefer): GM 1.4018 [1.3731, 1.4311] -> not_worse=FAIL improvement=no
- wild on/off (sefer_decommit_on/sefer): GM 1.0703 [1.0510, 1.0900] -> not_worse=PASS improvement=no
- phase on/off (sefer_decommit_on/sefer): GM 1.0122 [1.0031, 1.0213] -> not_worse=PASS improvement=no
- grow1k on/off (sefer_decommit_on/sefer): GM 0.9974 [0.9854, 1.0095] -> not_worse=PASS improvement=no

- growmix control anchor (sefer_control/sefer): GM 0.9993 CI [0.9924, 1.0062] -> in window [0.98, 1.02] (trusted)
- regrow control anchor (sefer_control/sefer): GM 0.9978 CI [0.9938, 1.0018] -> in window [0.98, 1.02] (trusted)
- large control anchor (sefer_control/sefer): GM 1.0010 CI [0.9875, 1.0147] -> in window [0.98, 1.02] (trusted)
- wild control anchor (sefer_control/sefer): GM 0.9933 CI [0.9818, 1.0051] -> in window [0.98, 1.02] (trusted)
- phase control anchor (sefer_control/sefer): GM 0.9964 CI [0.9847, 1.0082] -> in window [0.98, 1.02] (trusted)
- grow1k control anchor (sefer_control/sefer): GM 0.9954 CI [0.9859, 1.0049] -> in window [0.98, 1.02] (trusted)

- growmix boundary time (sefer_cache_off/sefer, informational): 0.9993 [0.9885, 1.0102]
- regrow boundary time (sefer_cache_off/sefer, informational): 1.0000 [0.9938, 1.0063]
- large boundary time (sefer_cache_off/sefer, informational): 2.8915 [2.8239, 2.9607]
- wild boundary time (sefer_cache_off/sefer, informational): 1.2725 [1.2519, 1.2934]
- phase boundary time (sefer_cache_off/sefer, informational): 1.0427 [1.0300, 1.0555]
- grow1k boundary time (sefer_cache_off/sefer, informational): 0.9988 [0.9843, 1.0135]
<!-- GENERATED:P619:time_rep2 END -->
<!-- GENERATED:P619:oracles_run1 BEGIN -->
### Run run1 (50677677953): oracles R26-4 / R30-8 (GENERATED; counts computed from the records; the frozen tool enforced them fail-closed at collect time)

- R26-4 config identity: 792/792 sefer-family records (clean 672 + diagnostic 120) with p619_stack requested == resolved decommit_cached_payload == the arm's label (true only on sefer_decommit_on) AND config_conflicts_delta == 0
- platform gate decommit_platform_reclaims_and_zeroes: True (constant across all 792 records; on a query-false platform the R30-8 > 0 assertions are gated, never silently waived)
- R30-8 ON-arm LARGE_PAYLOAD_DECOMMITS: 15/15 diagnostic records in large/wild/phase show delta > 0 (== platform gate True)
- R30-8 ON-arm in growmix/regrow/grow1k: 15/15 diagnostic records with delta == 0 (no Large deposits there - the EXPECTED reading)
- R30-8 inverse on OFF arms (sefer/sefer_control/sefer_cache_off): 90/90 diagnostic records with delta == 0
- R30-8 hit-side: P381_LARGE_CACHE_HITS > 0 on the ON arm in large/wild: 10/10 diagnostic records
- `large` ON-arm diagnostic medians over n=5 reps: large_payload_decommits_delta = 4040, p381_large_cache_hits_delta = 3819 (mechanism evidence only, never timing evidence, design SS3.2; NOTE the top-level p381_large_cache_hits_delta field on ON-arm diag records is a stub zero -- the real value lives in the p619_stack records; see results/README.md)
<!-- GENERATED:P619:oracles_run1 END -->
<!-- GENERATED:P619:oracles_rep1 BEGIN -->
### Run rep1 (50678983706): oracles R26-4 / R30-8 (GENERATED; counts computed from the records; the frozen tool enforced them fail-closed at collect time)

- R26-4 config identity: 792/792 sefer-family records (clean 672 + diagnostic 120) with p619_stack requested == resolved decommit_cached_payload == the arm's label (true only on sefer_decommit_on) AND config_conflicts_delta == 0
- platform gate decommit_platform_reclaims_and_zeroes: True (constant across all 792 records; on a query-false platform the R30-8 > 0 assertions are gated, never silently waived)
- R30-8 ON-arm LARGE_PAYLOAD_DECOMMITS: 15/15 diagnostic records in large/wild/phase show delta > 0 (== platform gate True)
- R30-8 ON-arm in growmix/regrow/grow1k: 15/15 diagnostic records with delta == 0 (no Large deposits there - the EXPECTED reading)
- R30-8 inverse on OFF arms (sefer/sefer_control/sefer_cache_off): 90/90 diagnostic records with delta == 0
- R30-8 hit-side: P381_LARGE_CACHE_HITS > 0 on the ON arm in large/wild: 10/10 diagnostic records
- `large` ON-arm diagnostic medians over n=5 reps: large_payload_decommits_delta = 4040, p381_large_cache_hits_delta = 3819 (mechanism evidence only, never timing evidence, design SS3.2; NOTE the top-level p381_large_cache_hits_delta field on ON-arm diag records is a stub zero -- the real value lives in the p619_stack records; see results/README.md)
<!-- GENERATED:P619:oracles_rep1 END -->
<!-- GENERATED:P619:oracles_rep2 BEGIN -->
### Run rep2 (50680152891): oracles R26-4 / R30-8 (GENERATED; counts computed from the records; the frozen tool enforced them fail-closed at collect time)

- R26-4 config identity: 792/792 sefer-family records (clean 672 + diagnostic 120) with p619_stack requested == resolved decommit_cached_payload == the arm's label (true only on sefer_decommit_on) AND config_conflicts_delta == 0
- platform gate decommit_platform_reclaims_and_zeroes: True (constant across all 792 records; on a query-false platform the R30-8 > 0 assertions are gated, never silently waived)
- R30-8 ON-arm LARGE_PAYLOAD_DECOMMITS: 15/15 diagnostic records in large/wild/phase show delta > 0 (== platform gate True)
- R30-8 ON-arm in growmix/regrow/grow1k: 15/15 diagnostic records with delta == 0 (no Large deposits there - the EXPECTED reading)
- R30-8 inverse on OFF arms (sefer/sefer_control/sefer_cache_off): 90/90 diagnostic records with delta == 0
- R30-8 hit-side: P381_LARGE_CACHE_HITS > 0 on the ON arm in large/wild: 10/10 diagnostic records
- `large` ON-arm diagnostic medians over n=5 reps: large_payload_decommits_delta = 4040, p381_large_cache_hits_delta = 3819 (mechanism evidence only, never timing evidence, design SS3.2; NOTE the top-level p381_large_cache_hits_delta field on ON-arm diag records is a stub zero -- the real value lives in the p619_stack records; see results/README.md)
<!-- GENERATED:P619:oracles_rep2 END -->
<!-- GENERATED:P619:outcome_run1 BEGIN -->
### Run run1 (50677677953): frozen tool outcome (GENERATED; parsed from the archived p619_reduced_summary.txt and independently re-derived via the frozen p619_slot_tools.outcome - the two are asserted equal, never re-typed by hand)

- outcome (design SS3.4, precedence Z' > D > A/B/C): D
- ON substantial in: large, wild
- D contradiction: D form (a): large: ON median peak below the sefer_cache_off boundary beyond the 5 bp noise band
- on/off time guard failed (upper > 1.10): large, wild
- arm/mi time guard failed (upper > 1.10): growmix, regrow, large, wild, phase
- new dual-rule breach created by ON vs mi/sys: none
- control anchor trusted in all six scenarios: False; time axis UNKNOWN: True
- D = stop and reconcile before any flag/default conclusion; the default is untouched (frozen rule; not overridden here).
<!-- GENERATED:P619:outcome_run1 END -->
<!-- GENERATED:P619:outcome_rep1 BEGIN -->
### Run rep1 (50678983706): frozen tool outcome (GENERATED; parsed from the archived p619_reduced_summary.txt and independently re-derived via the frozen p619_slot_tools.outcome - the two are asserted equal, never re-typed by hand)

- outcome (design SS3.4, precedence Z' > D > A/B/C): D
- ON substantial in: large, wild
- D contradiction: D form (a): large: ON median peak below the sefer_cache_off boundary beyond the 5 bp noise band
- on/off time guard failed (upper > 1.10): large, wild
- arm/mi time guard failed (upper > 1.10): growmix, regrow, large, wild, phase
- new dual-rule breach created by ON vs mi/sys: none
- control anchor trusted in all six scenarios: False; time axis UNKNOWN: True
- D = stop and reconcile before any flag/default conclusion; the default is untouched (frozen rule; not overridden here).
<!-- GENERATED:P619:outcome_rep1 END -->
<!-- GENERATED:P619:outcome_rep2 BEGIN -->
### Run rep2 (50680152891): frozen tool outcome (GENERATED; parsed from the archived p619_reduced_summary.txt and independently re-derived via the frozen p619_slot_tools.outcome - the two are asserted equal, never re-typed by hand)

- outcome (design SS3.4, precedence Z' > D > A/B/C): D
- ON substantial in: large, wild
- D contradiction: D form (a): large: ON median peak below the sefer_cache_off boundary beyond the 5 bp noise band
- on/off time guard failed (upper > 1.10): large
- arm/mi time guard failed (upper > 1.10): growmix, wild
- new dual-rule breach created by ON vs mi/sys: none
- control anchor trusted in all six scenarios: True; time axis UNKNOWN: False
- D = stop and reconcile before any flag/default conclusion; the default is untouched (frozen rule; not overridden here).
<!-- GENERATED:P619:outcome_rep2 END -->
<!-- GENERATED:P619:counters_run1 BEGIN -->
### Run run1 (50677677953): raw process counters, medians over ALL clean records of an arm in a scenario (sefer-family arms n=28, comparator arms mi/sys n=56; GENERATED; same validated records as every other block; thp_advised_bytes = fresh-reservation MADV_HUGEPAGE advice delta, the huge-page LEDGER, not RSS; the boundary arm's ledger is numerically the largest of the four sefer-family arms in `large` in this run (asserted above); advice is fresh-reservation-only, design §1.5)

| scenario | arm | seg_reserved | thp_advised_bytes (MiB) | faults | anon_huge_peak (MiB) | peak_rss (MiB) |
|---|---|---:|---:|---:|---:|---:|
| growmix | sefer | 291 | 0 (0.0) | 9538 | 1249902592 (1192.0) | 1286662144 (1227.1) |
| growmix | sefer_control | 291 | 0 (0.0) | 9539 | 1249902592 (1192.0) | 1286678528 (1227.1) |
| growmix | sefer_decommit_on | 291 | 0 (0.0) | 9538 | 1249902592 (1192.0) | 1286696960 (1227.1) |
| growmix | sefer_cache_off | 291 | 0 (0.0) | 9539 | 1249902592 (1192.0) | 1286692864 (1227.1) |
| growmix | mi | 0 | 0 (0.0) | 6959 | 1191182336 (1136.0) | 1218969600 (1162.5) |
| growmix | sys | 0 | 0 (0.0) | 273953 | 0 (0.0) | 1122721792 (1070.7) |
| regrow | sefer | 146 | 0 (0.0) | 8762 | 624951296 (596.0) | 653457408 (623.2) |
| regrow | sefer_control | 146 | 0 (0.0) | 8761 | 624951296 (596.0) | 653475840 (623.2) |
| regrow | sefer_decommit_on | 146 | 0 (0.0) | 8762 | 624951296 (596.0) | 653463552 (623.2) |
| regrow | sefer_cache_off | 146 | 0 (0.0) | 8761 | 624951296 (596.0) | 653451264 (623.2) |
| regrow | mi | 0 | 0 (0.0) | 6665 | 597688320 (570.0) | 617390080 (588.8) |
| regrow | sys | 0 | 0 (0.0) | 140270 | 0 (0.0) | 568694784 (542.3) |
| large | sefer | 226 | 1841299456 (1756.0) | 4870 | 532676608 (508.0) | 551571456 (526.0) |
| large | sefer_control | 226 | 1841299456 (1756.0) | 4871 | 532676608 (508.0) | 551577600 (526.0) |
| large | sefer_decommit_on | 226 | 1841299456 (1756.0) | 9048 | 94371840 (90.0) | 114212864 (108.9) |
| large | sefer_cache_off | 4045 | 19769851904 (18854.0) | 11797 | 113246208 (108.0) | 149977088 (143.0) |
| large | mi | 0 | 0 (0.0) | 1299 | 1283457024 (1224.0) | 1288038400 (1228.4) |
| large | sys | 0 | 0 (0.0) | 5624 | 0 (0.0) | 21864448 (20.9) |
| wild | sefer | 313 | 0 (0.0) | 9414 | 88080384 (84.0) | 121024512 (115.4) |
| wild | sefer_control | 313 | 0 (0.0) | 9414 | 88080384 (84.0) | 121059328 (115.5) |
| wild | sefer_decommit_on | 313 | 0 (0.0) | 14384 | 88080384 (84.0) | 97789952 (93.3) |
| wild | sefer_cache_off | 4921 | 0 (0.0) | 18989 | 88080384 (84.0) | 97710080 (93.2) |
| wild | mi | 0 | 0 (0.0) | 1249 | 436207616 (416.0) | 441372672 (420.9) |
| wild | sys | 0 | 0 (0.0) | 9859 | 0 (0.0) | 37593088 (35.9) |
| phase | sefer | 834 | 0 (0.0) | 7168 | 291504128 (278.0) | 310726656 (296.3) |
| phase | sefer_control | 834 | 0 (0.0) | 7169 | 291504128 (278.0) | 310700032 (296.3) |
| phase | sefer_decommit_on | 834 | 0 (0.0) | 9235 | 291504128 (278.0) | 304533504 (290.4) |
| phase | sefer_cache_off | 2817 | 0 (0.0) | 11215 | 291504128 (278.0) | 304498688 (290.4) |
| phase | mi | 0 | 0 (0.0) | 1316 | 568328192 (542.0) | 573478912 (546.9) |
| phase | sys | 0 | 0 (0.0) | 48682 | 0 (0.0) | 196055040 (187.0) |
| grow1k | sefer | 257 | 0 (0.0) | 4624 | 1086324736 (1036.0) | 1102786560 (1051.7) |
| grow1k | sefer_control | 257 | 0 (0.0) | 4624 | 1086324736 (1036.0) | 1102759936 (1051.7) |
| grow1k | sefer_decommit_on | 257 | 0 (0.0) | 4623 | 1086324736 (1036.0) | 1102780416 (1051.7) |
| grow1k | sefer_cache_off | 257 | 0 (0.0) | 4624 | 1086324736 (1036.0) | 1102768128 (1051.7) |
| grow1k | mi | 0 | 0 (0.0) | 3221 | 1080033280 (1030.0) | 1092669440 (1042.1) |
| grow1k | sys | 0 | 0 (0.0) | 268902 | 0 (0.0) | 1101883392 (1050.8) |
<!-- GENERATED:P619:counters_run1 END -->
<!-- GENERATED:P619:counters_rep1 BEGIN -->
### Run rep1 (50678983706): raw process counters, medians over ALL clean records of an arm in a scenario (sefer-family arms n=28, comparator arms mi/sys n=56; GENERATED; same validated records as every other block; thp_advised_bytes = fresh-reservation MADV_HUGEPAGE advice delta, the huge-page LEDGER, not RSS; the boundary arm's ledger is numerically the largest of the four sefer-family arms in `large` in this run (asserted above); advice is fresh-reservation-only, design §1.5)

| scenario | arm | seg_reserved | thp_advised_bytes (MiB) | faults | anon_huge_peak (MiB) | peak_rss (MiB) |
|---|---|---:|---:|---:|---:|---:|
| growmix | sefer | 291 | 0 (0.0) | 9539 | 1249902592 (1192.0) | 1286684672 (1227.1) |
| growmix | sefer_control | 291 | 0 (0.0) | 9540 | 1249902592 (1192.0) | 1286703104 (1227.1) |
| growmix | sefer_decommit_on | 291 | 0 (0.0) | 9540 | 1249902592 (1192.0) | 1286686720 (1227.1) |
| growmix | sefer_cache_off | 291 | 0 (0.0) | 9539 | 1249902592 (1192.0) | 1286680576 (1227.1) |
| growmix | mi | 0 | 0 (0.0) | 6960 | 1191182336 (1136.0) | 1218973696 (1162.5) |
| growmix | sys | 0 | 0 (0.0) | 273954 | 0 (0.0) | 1122738176 (1070.7) |
| regrow | sefer | 146 | 0 (0.0) | 8761 | 624951296 (596.0) | 653445120 (623.2) |
| regrow | sefer_control | 146 | 0 (0.0) | 8763 | 624951296 (596.0) | 653447168 (623.2) |
| regrow | sefer_decommit_on | 146 | 0 (0.0) | 8762 | 624951296 (596.0) | 653438976 (623.2) |
| regrow | sefer_cache_off | 146 | 0 (0.0) | 8762 | 624951296 (596.0) | 653449216 (623.2) |
| regrow | mi | 0 | 0 (0.0) | 6664 | 597688320 (570.0) | 617371648 (588.8) |
| regrow | sys | 0 | 0 (0.0) | 140271 | 0 (0.0) | 568735744 (542.4) |
| large | sefer | 226 | 1841299456 (1756.0) | 4871 | 532676608 (508.0) | 551555072 (526.0) |
| large | sefer_control | 226 | 1841299456 (1756.0) | 4873 | 532676608 (508.0) | 551553024 (526.0) |
| large | sefer_decommit_on | 226 | 1841299456 (1756.0) | 9048 | 94371840 (90.0) | 114198528 (108.9) |
| large | sefer_cache_off | 4045 | 19769851904 (18854.0) | 11800 | 113246208 (108.0) | 150001664 (143.1) |
| large | mi | 0 | 0 (0.0) | 1300 | 1283457024 (1224.0) | 1288050688 (1228.4) |
| large | sys | 0 | 0 (0.0) | 5626 | 0 (0.0) | 21854208 (20.8) |
| wild | sefer | 313 | 0 (0.0) | 9416 | 88080384 (84.0) | 121034752 (115.4) |
| wild | sefer_control | 313 | 0 (0.0) | 9415 | 88080384 (84.0) | 121047040 (115.4) |
| wild | sefer_decommit_on | 313 | 0 (0.0) | 14385 | 88080384 (84.0) | 97800192 (93.3) |
| wild | sefer_cache_off | 4921 | 0 (0.0) | 18990 | 88080384 (84.0) | 97730560 (93.2) |
| wild | mi | 0 | 0 (0.0) | 1250 | 436207616 (416.0) | 441354240 (420.9) |
| wild | sys | 0 | 0 (0.0) | 9860 | 0 (0.0) | 37593088 (35.9) |
| phase | sefer | 834 | 0 (0.0) | 7170 | 291504128 (278.0) | 310710272 (296.3) |
| phase | sefer_control | 834 | 0 (0.0) | 7169 | 291504128 (278.0) | 310693888 (296.3) |
| phase | sefer_decommit_on | 834 | 0 (0.0) | 9235 | 291504128 (278.0) | 304523264 (290.4) |
| phase | sefer_cache_off | 2817 | 0 (0.0) | 11217 | 291504128 (278.0) | 304508928 (290.4) |
| phase | mi | 0 | 0 (0.0) | 1317 | 568328192 (542.0) | 573476864 (546.9) |
| phase | sys | 0 | 0 (0.0) | 48683 | 0 (0.0) | 196055040 (187.0) |
| grow1k | sefer | 257 | 0 (0.0) | 4625 | 1086324736 (1036.0) | 1102751744 (1051.7) |
| grow1k | sefer_control | 257 | 0 (0.0) | 4625 | 1086324736 (1036.0) | 1102784512 (1051.7) |
| grow1k | sefer_decommit_on | 257 | 0 (0.0) | 4625 | 1086324736 (1036.0) | 1102774272 (1051.7) |
| grow1k | sefer_cache_off | 257 | 0 (0.0) | 4624 | 1086324736 (1036.0) | 1102774272 (1051.7) |
| grow1k | mi | 0 | 0 (0.0) | 3222 | 1080033280 (1030.0) | 1092671488 (1042.1) |
| grow1k | sys | 0 | 0 (0.0) | 268903 | 0 (0.0) | 1101895680 (1050.8) |
<!-- GENERATED:P619:counters_rep1 END -->
<!-- GENERATED:P619:counters_rep2 BEGIN -->
### Run rep2 (50680152891): raw process counters, medians over ALL clean records of an arm in a scenario (sefer-family arms n=28, comparator arms mi/sys n=56; GENERATED; same validated records as every other block; thp_advised_bytes = fresh-reservation MADV_HUGEPAGE advice delta, the huge-page LEDGER, not RSS; the boundary arm's ledger is numerically the largest of the four sefer-family arms in `large` in this run (asserted above); advice is fresh-reservation-only, design §1.5)

| scenario | arm | seg_reserved | thp_advised_bytes (MiB) | faults | anon_huge_peak (MiB) | peak_rss (MiB) |
|---|---|---:|---:|---:|---:|---:|
| growmix | sefer | 291 | 0 (0.0) | 9538 | 1249902592 (1192.0) | 1286825984 (1227.2) |
| growmix | sefer_control | 291 | 0 (0.0) | 9537 | 1249902592 (1192.0) | 1286844416 (1227.2) |
| growmix | sefer_decommit_on | 291 | 0 (0.0) | 9538 | 1249902592 (1192.0) | 1286791168 (1227.2) |
| growmix | sefer_cache_off | 291 | 0 (0.0) | 9537 | 1249902592 (1192.0) | 1286848512 (1227.2) |
| growmix | mi | 0 | 0 (0.0) | 6958 | 1191182336 (1136.0) | 1219057664 (1162.6) |
| growmix | sys | 0 | 0 (0.0) | 273952 | 0 (0.0) | 1122885632 (1070.9) |
| regrow | sefer | 146 | 0 (0.0) | 8761 | 624951296 (596.0) | 653563904 (623.3) |
| regrow | sefer_control | 146 | 0 (0.0) | 8761 | 624951296 (596.0) | 653565952 (623.3) |
| regrow | sefer_decommit_on | 146 | 0 (0.0) | 8759 | 624951296 (596.0) | 653606912 (623.3) |
| regrow | sefer_cache_off | 146 | 0 (0.0) | 8761 | 624951296 (596.0) | 653565952 (623.3) |
| regrow | mi | 0 | 0 (0.0) | 6663 | 597688320 (570.0) | 617449472 (588.8) |
| regrow | sys | 0 | 0 (0.0) | 140269 | 0 (0.0) | 568891392 (542.5) |
| large | sefer | 226 | 1841299456 (1756.0) | 4870 | 532676608 (508.0) | 551667712 (526.1) |
| large | sefer_control | 226 | 1841299456 (1756.0) | 4870 | 532676608 (508.0) | 551671808 (526.1) |
| large | sefer_decommit_on | 226 | 1841299456 (1756.0) | 9046 | 94371840 (90.0) | 114335744 (109.0) |
| large | sefer_cache_off | 4045 | 19769851904 (18854.0) | 11796 | 113246208 (108.0) | 150157312 (143.2) |
| large | mi | 0 | 0 (0.0) | 1297 | 1283457024 (1224.0) | 1288056832 (1228.4) |
| large | sys | 0 | 0 (0.0) | 5623 | 0 (0.0) | 22011904 (21.0) |
| wild | sefer | 313 | 0 (0.0) | 9415 | 88080384 (84.0) | 121200640 (115.6) |
| wild | sefer_control | 313 | 0 (0.0) | 9413 | 88080384 (84.0) | 121206784 (115.6) |
| wild | sefer_decommit_on | 313 | 0 (0.0) | 14383 | 88080384 (84.0) | 97933312 (93.4) |
| wild | sefer_cache_off | 4921 | 0 (0.0) | 18988 | 88080384 (84.0) | 97853440 (93.3) |
| wild | mi | 0 | 0 (0.0) | 1249 | 436207616 (416.0) | 441405440 (421.0) |
| wild | sys | 0 | 0 (0.0) | 9858 | 0 (0.0) | 37724160 (36.0) |
| phase | sefer | 834 | 0 (0.0) | 7170 | 291504128 (278.0) | 310822912 (296.4) |
| phase | sefer_control | 834 | 0 (0.0) | 7168 | 291504128 (278.0) | 310820864 (296.4) |
| phase | sefer_decommit_on | 834 | 0 (0.0) | 9233 | 291504128 (278.0) | 304672768 (290.6) |
| phase | sefer_cache_off | 2817 | 0 (0.0) | 11214 | 291504128 (278.0) | 304678912 (290.6) |
| phase | mi | 0 | 0 (0.0) | 1315 | 568328192 (542.0) | 573523968 (547.0) |
| phase | sys | 0 | 0 (0.0) | 48681 | 0 (0.0) | 196177920 (187.1) |
| grow1k | sefer | 257 | 0 (0.0) | 4623 | 1086324736 (1036.0) | 1102759936 (1051.7) |
| grow1k | sefer_control | 257 | 0 (0.0) | 4624 | 1086324736 (1036.0) | 1102780416 (1051.7) |
| grow1k | sefer_decommit_on | 257 | 0 (0.0) | 4623 | 1086324736 (1036.0) | 1102776320 (1051.7) |
| grow1k | sefer_cache_off | 257 | 0 (0.0) | 4623 | 1086324736 (1036.0) | 1102800896 (1051.7) |
| grow1k | mi | 0 | 0 (0.0) | 3220 | 1080033280 (1030.0) | 1092730880 (1042.1) |
| grow1k | sys | 0 | 0 (0.0) | 268901 | 0 (0.0) | 1101905920 (1050.9) |
<!-- GENERATED:P619:counters_rep2 END -->
<!-- GENERATED:P619:mi_guard_split_run1 BEGIN -->
### Run run1 (50677677953): arm/mi guard failures split into INHERITED vs CREATED (GENERATED; INHERITED = the BASELINE sefer arm itself fails the same guard (sefer/mi upper > 1.10) in the same scenario; CREATED = the baseline passes but ON fails; frozen estimator, same data as time_run1)

- INHERITED (baseline sefer/mi upper already > 1.10): growmix (sefer/mi 1.2946 [1.2488, 1.3420]), regrow (sefer/mi 1.1411 [1.1223, 1.1602]), wild (sefer/mi 1.3308 [1.2926, 1.3702]), phase (sefer/mi 1.1626 [1.1401, 1.1854])
- CREATED by the flag (baseline passes, ON fails): large (sefer/mi 0.7119 [0.7069, 0.7169] -> ON/mi 1.4493 [1.4210, 1.4781])
<!-- GENERATED:P619:mi_guard_split_run1 END -->
<!-- GENERATED:P619:mi_guard_split_rep1 BEGIN -->
### Run rep1 (50678983706): arm/mi guard failures split into INHERITED vs CREATED (GENERATED; INHERITED = the BASELINE sefer arm itself fails the same guard (sefer/mi upper > 1.10) in the same scenario; CREATED = the baseline passes but ON fails; frozen estimator, same data as time_rep1)

- INHERITED (baseline sefer/mi upper already > 1.10): growmix (sefer/mi 1.2788 [1.2679, 1.2899]), regrow (sefer/mi 1.1987 [1.1812, 1.2166]), wild (sefer/mi 1.2321 [1.2207, 1.2437]), phase (sefer/mi 1.1066 [1.0889, 1.1245])
- CREATED by the flag (baseline passes, ON fails): large (sefer/mi 0.6618 [0.6532, 0.6706] -> ON/mi 1.3468 [1.2532, 1.4474])
<!-- GENERATED:P619:mi_guard_split_rep1 END -->
<!-- GENERATED:P619:mi_guard_split_rep2 BEGIN -->
### Run rep2 (50680152891): arm/mi guard failures split into INHERITED vs CREATED (GENERATED; INHERITED = the BASELINE sefer arm itself fails the same guard (sefer/mi upper > 1.10) in the same scenario; CREATED = the baseline passes but ON fails; frozen estimator, same data as time_rep2)

- INHERITED (baseline sefer/mi upper already > 1.10): growmix (sefer/mi 1.1155 [1.1085, 1.1226])
- CREATED by the flag (baseline passes, ON fails): wild (sefer/mi 1.0534 [1.0199, 1.0881] -> ON/mi 1.1289 [1.1170, 1.1410])
<!-- GENERATED:P619:mi_guard_split_rep2 END -->
