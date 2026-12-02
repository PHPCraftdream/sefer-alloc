<!-- Task #253E — 2026-12-02 -->
# 253E — the phase/wild fault-count gap vs the wall-clock gap (task #253 part E)

**Class:** measurement-only investigation (`bench` in spirit; no runtime code changed). Read-only
except this untracked report and the two cargo-free Node scripts beside it
(`analyze_253E.mjs`, `pair_runs_253E.mjs`). No build/test/bench/binary was run locally; all data
comes from committed artifacts and downloaded GitHub Actions artifacts, cited by filename only.
Every paragraph marks OBSERVED (read from artifacts, arithmetic by the scripts) vs INFERRED.

**Revision status (work is progressive — this chunk updates finding 5 cleanup):** finding-1 repair done (§0/§1/§1a/§1b/§1c/Q5 and the evidence index rebuilt
from the corrected paired analysis — six artifacts, within-rep paired ratios, p355 rotation
included, p367 kept separate, cross-checked against the published `P257_OWN_SEGMENT_BANK.md` §
"Paired rotation (time)" table). **Finding-2 repair done:** §2 and the classification-dependent
lines of §5/H4 have been rewritten to label all P237 per-fault classification HISTORICAL
(profile artifact 46355520419) and to stop presenting it as a partition of the current paired
fault totals. **Finding-4 repair done:** §7 replaced — the four old proposals are now a single
RANKED experiment table covering H1–H6 (one or more experiments per hypothesis, required columns
as specified), with H7 retained as a competing residual (measured only as a by-product of the
H1/H6 arms; not a required-hypothesis row). **Finding-5 (timing-macro and stale-claim cleanup)
done:** the cross-run macro is now stated as over the FIVE other rotations only (six total
including the p367 primary, which is never folded into its own average); §4 pricing is recomputed
on BOTH the user and kernel axes from the corrected macros and the p367 standalone gaps; the §2
mi class totals now close exactly (796/732 including four kernel samples each — the earlier
"unitemized remainder" claim was an arithmetic mistake); the judge-source paragraphs state the
above-cap/no-op and fault-granularity nuances; §3's P237 vmstat counters are labeled HISTORICAL;
both helpers now assert exactly 12 complete pairs per artifact/scenario and fail loudly
otherwise. No new measurement exists from this report: §7 is designs only, nothing was
executed (and nothing is run locally — all experiments are CI-only per CLAUDE.md; no local
build/test/bench exists for any of them). **Finding-5 residual cleanup (this chunk):** §1a's
table now carries the exact per-scenario Σraw ns/op numerator/denominator columns for head/mi,
head/base and ctl/base (labeled as paired-arm raw sums, not the GM); §1c now lists every
per-artifact GM with its exact Σnum/Σden for all six scenarios (macro stays over the FIVE
non-p367 rotations); §9 gives the exact one-line reproduction command run from the repo root
(the old "root form unsupported" claim was wrong — artifacts live under `docs/research/_artifacts`);
§3's vmstat `thp_fault_alloc` numbers are stated as exact HISTORICAL deltas only, with an explicit
note that the current paired runs record no such counters; §7's page-size dimension is
disambiguated as 4 KiB host base page vs 2 MiB THP PMD coverage (no 64 KiB CI guest claimed); and
§5's H3 arithmetic is reframed as capacity-conflict arithmetic (one candidate line per segment per
fixed offset, N lines contend across N recent segments, hardware may hash indexes, per-op metadata
accesses not observed in any data). **Final zero-trust polish (this chunk):** all callgrind
citations now name the artifacts actually on disk (`_artifacts/p327/<scenario>-<arm>.out` +
`.annotate.txt`/`.valgrind.txt`/`.stdout.txt`, whose `summary:`/`desc:` lines carry every §5
number) instead of the non-existent `g1-callgrind-46598078235` and `g1-callgrind-scale-46599587331`
directories (§0, §5, §9); the garbled §9 reproduction paragraph is repaired into one coherent
statement (exact one-liner `cd docs/research && node pair_runs_253E.mjs && node analyze_253E.mjs`,
run from the repo root) with the orphaned sentence fragment removed and the scripts' printed
output described; no measurement, number, or repaired finding from earlier chunks was changed.

**Repair status: COMPLETE — findings 1–5 addressed, plus the final precision revision (this
chunk).** The final precision revision: (a) both helpers now reject duplicate
`(artifact,scenario,rep,label,arm)` keys and any missing scenario/arm or pair count ≠ 12
(including zero) with a nonzero exit naming the offending key, and print Σnum/Σden inline for
every ratio; both were actually run (`cd docs/research && node pair_runs_253E.mjs && node
analyze_253E.mjs`, exit=0 both; actual output quoted in §9). (b) §3's historical P237
anon_huge_peak corrected to phase 226 / wild 28 MiB sefer (542/416 mimalloc, verified in
`scenarios.<s>.<arm>.run.anon_huge_peak` of the reduced JSON); the 282/80 MiB figures are the
CURRENT p367 values and are now labeled as such; `thp_res`/`thp_hinted` zeros remain
unavailable-readback, not no-advice. (c) causal language tightened: H4's simulated-LL text no
longer claims sefer at/below mimalloc (actual p327: sefer deficit 35,183 vs 31,670 phase,
21,509 vs 18,535 wild; DLmr+DLmw, simulated only); PR361's bank result and H7 no longer claim
dependent loads as the established remaining cause. (d) §7 corrected: H1 requires verified
backing-mode changes in both allocators' hot VMAs; H4's observer needs a `clear_refs` reset
(with the residency-only downgrade stated); H3's offline conflict-count fallback removed (no
addresses in the JSONL; requires live base addresses or `/proc/self/maps` capture); H2 cites
P253_G1_LEAFPOOL_LINUX.md for the leaf-slab transition and keeps P256 as the separate
SmallSidecar design; H5b isolates sidecar `MADV_DONTNEED` from route teardown (never cap-zero).
Finding 3 (§5 cache/routing) is repaired via the cache/routing update: the PR361 bank result (routing calls removed,
no established wall-time gain — `P257_OWN_SEGMENT_BANK.md`) is a COMBINED code-path result at audit scale
(wild `lane_miss` calls 55,104 → 378, `lane_bank_chance` 0 → 64,450; paired head/base interval
contains 1; head/mi gap persists) that does not isolate the cost of the replaced routing calls, and H3 is reframed as capacity-conflict arithmetic rather than
observed per-op metadata accesses (§5). Finding 5 is repaired via the timing-macro and
stale-claim cleanup above (§1a/§1c/§2/§3/§4/§5/§9). **No local build, test, benchmark, or any
binary run was performed for any revision of this report** (all such runs are GitHub-CI-only
per CLAUDE.md); the only local validation was executing the two cargo-free Node scripts
(`pair_runs_253E.mjs`, `analyze_253E.mjs`) over committed/downloaded artifacts, as described in
§9.

**Fourth follow-up repair (this chunk) — COMPLETE.** (1) Timing output/scope: both helpers were
re-run for this chunk (`node pair_runs_253E.mjs` exit=0; `node analyze_253E.mjs` exit=0, printing
`rows=1728 scenarios=6 reps=12 files=6`); §9's quoted excerpts are verbatim from these actual
runs and both helpers already abort nonzero on duplicate/missing/zero-pair data — no helper
change was needed. §0's head/base equivalence claim is now explicitly **p367-only**, with the
p308 counterexample cited by filename and row numbers (`p308/raw.jsonl` rows/lines 10–11: growmix
rep 1 head 11,660 vs base 13,802 faults) and an explanation that the other artifacts also differ
due to the sidecar/code change under comparison — no global bank-only claim remains. The §1
source table was NOT changed: p367 raw sums are phase head 8070 / mi 6800 user_ms and wild head
2070 / mi 1570 user_ms (means 672.500/566.667 and 172.500/130.833; gaps 105.833 → **105.8 ms**
and 41.667 → **41.7 ms**, stated inline with the exact division
105.833 = (8070 − 6800)/12 and 41.667 = (2070 − 1570)/12; a reviewer variant using 6810/1580 is
wrong for this artifact). (2) §5's PR361 paragraph no longer says "evidently not" and no longer
claims the bank result bounds or isolates the cost of the replaced routing calls — it states the
combined experiment result (lane_miss calls 55,104→378, lane_bank_chance 0→64,450; head/base
interval contains 1; head/mi gap persists; does not isolate replaced-call cost, does not
establish dependent loads as remaining cause; H7 only plausible). (3) §2's sidecar-class
citation now names `P253_G1_LEAFPOOL_LINUX.md` as the historical sidecar/leaf class-code slab
transition, with `P256_SIDECAR_SLAB.md` kept as the separate `SmallSidecar` backing design.
(4) §7 rank 1 (H1) gained an explicit PASS/FAIL backing-activation gate: intended backing must
actually differ as designed in BOTH arms, verified per hot VMA from smaps `AnonHugePages`,
`KernelPageSize`, `MMUPageSize` before/after, including `always` (both-arm/system mode); a
failed or equally-collapsed gate INVALIDATES that mode comparison and its time is not
interpreted. Mode root-system and page-size clarifications preserved. (5) §7 rank 2 (H4
observer): reset (`/proc/self/clear_refs` write `1`, permission/readback recorded) now happens
at each phase START, and `Referenced`/`ReferencedAnon` are sampled at the boundary BEFORE the
next reset; unavailable ⇒ no phase-local accessed-footprint claim; output is coarse referenced
footprint only; pagemap present bits = residency, never accessed counts nor page-size-specific
accesses; THP backing breakdown stays per-VMA smaps. (6) §7 rank 7 (H3): the six paired JSONL
artifacts carry no segment base addresses; the offline conflict-count fallback is removed —
required measurement-branch data must emit live segment bases or capture `/proc/self/maps` VMAs
with attribution, and until then no conflict-count result exists (cache set math and caveats
kept). (7) H2's ledger citation now distinguishes P253 (leaf-slab) from P256 (SmallSidecar
backing). (8) §7 rank 6 (H5b) states cap-zero is confounded (removes the route and may release
the sidecar), requires same-config/route-lifecycle arms differing only in sidecar
`MADV_DONTNEED` vs retention, with a measurement-branch-only toggle + readback if no switch
exists. (9) Revision status/conclusion: no stale "work remains" or overclaim; the still-
UNCONFIRMED items are enumerated explicitly — no current per-fault class attribution (§2), no
TLB hardware counters and no real-hardware cache evidence in any artifact (§8), H7 not proven
(plausible candidate only), and none of §7's proposed CI experiments has been run (designs
only). The two Node helper runs are analysis-helper executions, not tests; still no local
build/test/bench/binary anywhere. **Final precision repair (this chunk, doc-only):** §7 rank 4
(H4) no longer promises distinct accessed 4 KiB / 2 MiB page counts — Referenced sampling yields
only a coarse phase-local referenced-footprint delta (reset at phase START, sampled at the
boundary before the next reset, same terms as rank 2), pagemap present bits are residency only,
and THP backing stays a separate per-VMA smaps report; §4's fault-servicing paragraph is softened
from "cannot be the driver" to an evidence-calibrated inference (disfavored under the ASSUMED
band, not causally refuted; residual origin not established). No measurement, number, or
earlier repaired finding changed.

## 0. Data basis

SIX paired 12-rep JSONL artifacts, downloaded from the `g1-leafpool-paired` and
`g1-sidecar-paired` workflows and parsed by `pair_runs_253E.mjs` (the six paths below are the
script's defaults; run it with no arguments from `docs/research`, see §9 — its raw.jsonl paths
are relative to that directory):

- `p367/raw.jsonl` (PRIMARY; byte-identical to the committed `P257_g1_bank_paired_46625181939_raw.jsonl.gz`,
  verified line-for-line — 288 rows each)
- `g1-bank-46623409736/raw.jsonl`
- `g1-bank-46619508718/raw.jsonl`
- `g1-bank-46618359250/raw.jsonl` (the p355 rotation — present in this artifact set, unlike earlier versions of this report which omitted it)
- `g1-bank-46612794317/raw.jsonl`
- `p308/raw.jsonl` (== `g1-sidecar-paired-46573987184/raw.jsonl`)

All six runs contain all six scenarios (`growmix wild regrow grow1k grow64 phase`), 12 reps,
arms `head`/`ctl`/`base` (sefer builds) and `mi` (288 rows = 6 × 12 × 4 per run; composition
verified identical across all six files: `sefer/head` 72, `sefer/ctl` 72, `sefer/base` 72,
`mi/mi` 72). OBSERVED, **p367 (PRIMARY) only**: `head` and `base` fault counts agree to ±3 faults in every
scenario of `p367/raw.jsonl` (e.g. phase 9106.0 vs 9103.0, wild 9368.1 vs 9365.3) and its paired
head/base time GMs are 0.975–1.023
with intervals containing 1 in every scenario — **in the p367 base/head comparison the PR361
own-segment bank does not move fault
counts or wall time measurably in any scenario; the phase/wild gap it was suspected to affect
pre-exists it** (OBSERVED from the head/base rows of `pair_runs_253E.mjs` output).
**This is NOT a global bank-only claim.** The other artifacts are sidecar-paired or otherwise
differ in code under test: `p308/raw.jsonl` (== `g1-sidecar-paired-46573987184/raw.jsonl`) is a
PRIOR sidecar comparison and a direct counterexample — its growmix first pair (rows/lines 10–11
of `p308/raw.jsonl`, rep 1, label `head` vs `base`) has head **11,660** vs base **13,802** faults
(a ~2.1k-fault difference, far outside ±3), and the other bank artifacts also differ from p367
in places because the sidecar/leaf code under comparison changed between runs. The head/base
noise-floor statement above therefore applies to the p367 base/head comparison ONLY; the five
non-p367 artifacts are used solely for the cross-run head/mi macro (§1c), not for a global
head/base equivalence claim.

Prior committed evidence read: `P237_G1_LINUX_ATTRIBUTION.md` + its reduced JSON
`P237_g1_fault_profile_46355520419_reduced.json`, `P238_G1_THP_THRESHOLD_LINUX.md`,
`P238_g1_thp_paired_46359562818_machine.txt`, `P256_SIDECAR_SLAB.md`,
`FAULT_PROBE.md`, `G1_TH1_LINUX_THP.md`, plus downloaded callgrind artifacts
`_artifacts/p327/<scenario>-<sefer|mi>.{out,annotate,valgrind,stdout}.txt` (full callgrind
output with `summary:`/`desc:` lines; sim scale 0.0625).

## 1. Measured table (OBSERVED; means ± sd over 12 reps, PRIMARY artifact `p367/raw.jsonl`; p367 only — no cross-run agreement implied)

Footnote (verified directly from the raw rows, this round): the cross-run picture does NOT uniformly
agree — p308's regrow head mean is 10,712.1667 (raw values 10712×8, 10709, 10713, 10714, 10710,
10715) vs p367's 10,851.8333, and p308's growmix rep-1 first pair (lines 10–11 of `p308/raw.jsonl`)
has head **11,660** vs base **13,802** faults — the same sidecar counterexample cited below. The
table above therefore carries evidence for the p367 artifact only.

| scenario | faults sefer | faults mi | user_ms sefer | user_ms mi | kernel_ms sefer | kernel_ms mi | ns/op sefer | ns/op mi | RSS sefer MiB | RSS mi MiB | anon_huge_peak sefer MiB | anon_huge_peak mi MiB |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| growmix | 11661.3±2.0 | 6492.2±1.7 | 181.7 | 150.8 | 104.2 | 80.8 | 99.8 | 82.3 | 1353 | 1162 | 1308 | 1136 |
| wild | 9368.1±2.3 | 777.3±2.3 | 172.5 | 130.8 | 26.7 | 25.0 | 23.9 | 19.1 | 113 | 421 | 80 | 416 |
| regrow | 10851.8±1.7 | 6195.0±1.6 | 114.2 | 110.8 | 64.2 | 45.0 | 84.8 | 74.7 | 685 | 589 | 650 | 570 |
| grow1k | 8026.2±1.0 | 2748.4±1.3 | 30.8 | 37.5 | 91.7 | 70.0 | 62.5 | 54.1 | 1182 | 1042 | 1152 | 1030 |
| grow64 | 38776.4±2.2 | 33467.7±1.5 | 375.8 | 295.8 | 159.2 | 133.3 | 16.2 | 13.0 | 1302 | 1162 | 1152 | 1030 |
| phase | 9106.0±1.8 | 843.9±1.6 | 672.5 | 566.7 | 45.8 | 30.8 | 19.7 | 16.5 | 310 | 547 | 282 | 542 |

Fault-count sd across 12 reps is ≤ 3 faults everywhere — the fault counts are essentially
deterministic per (scenario, arm); the time axes carry the noise (10 ms granularity, judge source
`examples/g1_wild_judge/enabled.rs` asserts multiples of 10).

### §1a Paired within-rep ratios — PRIMARY artifact, exact cross-check vs `P257_OWN_SEGMENT_BANK.md` § "Paired rotation (time)" (OBSERVED)

`p367/raw.jsonl` is byte-identical to the run P257 published its paired table from
(`P257_g1_bank_paired_46625181939_raw.jsonl.gz`), so the numbers must reproduce P257 exactly.
They do. Method (both scripts, and P257's published check): per scenario, the 12 within-rep
ratios head-ns/op ÷ mi-ns/op of the SAME rep are computed; reported is their geometric mean and
a 95% t interval over the 12 log-ratios (sample sd, df = 11, t = 2.2010). Base/head and ctl/base
(noise floor) use the same pairing.

| scenario | head/mi time GM (95% t) | this report vs `P257_OWN_SEGMENT_BANK.md` § paired | head/base GM (95% t) | ctl/base GM (95% t) | Σraw ns/op head/mi (Σhead/Σmi) | Σraw ns/op head/base (Σhead/Σbase) | Σraw ns/op ctl/base (Σctl/Σbase) |
|---|---|---|---|---|---|---|---|
| growmix | 1.213 (1.194–1.232) | matches P257 (1.213, 1.194–1.232) | 0.986 (0.972–1.001) | 0.997 (0.981–1.014) | Σ1198.1/Σ987.9 | Σ1198.1/Σ1214.5 | Σ1211.1/Σ1214.5 |
| wild | 1.248 (1.219–1.279) | matches P257 (1.248, 1.219–1.279) | 0.995 (0.972–1.018) | 1.009 (0.992–1.026) | Σ286.5/Σ229.5 | Σ286.5/Σ287.9 | Σ290.5/Σ287.9 |
| regrow | 1.135 (1.108–1.163) | matches P257 (1.135, 1.108–1.163) | 0.982 (0.954–1.010) | 0.980 (0.960–1.002) | Σ1018.0/Σ896.3 | Σ1018.0/Σ1037.8 | Σ1016.6/Σ1037.8 |
| grow1k | 1.156 (1.134–1.178) | matches P257 (1.156, 1.134–1.178) | 0.994 (0.983–1.005) | 0.995 (0.980–1.011) | Σ749.8/Σ648.8 | Σ749.8/Σ754.6 | Σ751.1/Σ754.6 |
| grow64 | 1.246 (1.224–1.268) | matches P257 (1.246, 1.224–1.268) | 1.020 (0.999–1.041) | 1.006 (0.992–1.020) | Σ194.7/Σ156.3 | Σ194.7/Σ190.9 | Σ192.0/Σ190.9 |
| phase | 1.193 (1.145–1.244) | matches P257 (1.193, 1.145–1.244) | 1.023 (0.980–1.069) | 1.002 (0.983–1.020) | Σ236.6/Σ198.0 | Σ236.6/Σ230.9 | Σ231.3/Σ230.9 |

The three Σ columns are exact numeric numerators/denominators per scenario, printed inline by
`pair_runs_253E.mjs` for every ratio: e.g. growmix head/mi Σraw 1198.1/987.9 ns/op, head/base
Σraw 1198.1/1214.5, ctl/base Σraw 1211.1/1214.5; wild 286.5/229.5, 286.5/287.9, 290.5/287.9;
regrow 1018.0/896.3, 1018.0/1037.8, 1016.6/1037.8; grow1k 749.8/648.8, 749.8/754.6, 751.1/754.6;
grow64 194.7/156.3, 194.7/190.9, 192.0/190.9; phase 236.6/198.0, 236.6/230.9, 231.3/230.9
(each pair = Σ of the numerator-arm ns/op over 12 reps ÷ Σ of the denominator-arm ns/op over the
same 12 reps). **These Σ ratios are paired-arm raw sums, NOT the GM itself** — e.g. phase head/mi
Σ236.6/Σ198.0 gives 1.195, slightly above the GM 1.193 by construction; the GM + interval is the
published convention and is what is quoted.

P257's published formulas (§ "Paired rotation (time)", lines 133–185 of `P257_OWN_SEGMENT_BANK.md`):
GM of within-rep paired ratios with a 95% t interval over the log-ratios; `ctl` is the `base`
binary re-run (noise floor), `mi` is mimalloc from the `base` binary, op sequences identical
across arms (checksum-asserted). Same formulas here — no discrepancy to state. Numerator and
denominator of every ratio above: head = `arm=sefer,label=head`, mi = `arm=mi`, base =
`arm=sefer,label=base`, ctl = `arm=sefer,label=ctl`, always same artifact + scenario + rep.

### §1b p367 user-gap arithmetic, kept SEPARATE from any macro average (OBSERVED, exact)

- phase: user_ms head mean 672.5 − mi mean 566.7 = **105.8 ms** (exact: Σhead 8070 − Σmi 6800
  over 12 reps ⇒ 105.833 = (8070 − 6800)/12, rounded to 105.8; paired Δuser over 12 same-rep
  pairs = 105.8 ms; numerator `arm=sefer,label=head`, denominator `arm=mi` of `p367/raw.jsonl`).
  A variant of this arithmetic using 6810/1580 as the sums is WRONG for this artifact — the raw
  p367 user_ms sums are 8070 and 6800.
- wild: 172.5 − 130.8 = **41.7 ms** (exact: Σhead 2070 − Σmi 1570 ⇒ 41.667 = (2070 − 1570)/12).
- These are the PRIMARY run's gaps and are NOT averaged with anything below.

### §1c Paired per-run gaps, macro over the FIVE other rotations (OBSERVED from `pair_runs_253E.mjs`)

There are SIX rotations total including the primary `p367`. The macro below averages the per-artifact
paired means over the **other FIVE rotations only** (`p364`, `p359`, `p355`, `p347`, `p308` — the
directories `g1-bank-46623409736`, `g1-bank-46619508718`, `g1-bank-46618359250` (p355),
`g1-bank-46612794317`, `p308`); `p367` is NEVER folded into its own average. A macro over all six
would be 6 artifacts but would include `p367` and is not used here.

| scenario | 5 other rotations (excl. p367): extraFaults ±sd | Δuser ms | Δkernel ms | head/mi time GM (mean of the 5 per-artifact GMs) | per-artifact head/mi GM, each with its exact Σnum/Σden (run: GM; Σnum/Σden ns/op), in order p364, p359, p355, p347, p308 | p367 alone: extraFaults | p367 Δuser ms |
|---|---|---|---|---|---|---|---|
| growmix | 5169±1 | 27.8±12.1 | 23.7±5.1 | 1.208 | p364: 1.130; Σ1250.9/Σ1107.3 · p359: 1.214; Σ1169.7/Σ963.3 · p355: 1.212; Σ1154.1/Σ952.1 · p347: 1.217; Σ1112.7/Σ914.3 · p308: 1.267; Σ1288.1/Σ1016.2 | 5169±2 | 30.8 |
| wild | 8591±2 | 41.7±3.8 | −2.2±12.8 | 1.239 | p364: 1.094; Σ229.7/Σ210.1 · p359: 1.274; Σ295.5/Σ232.0 · p355: 1.324; Σ294.2/Σ222.3 · p347: 1.257; Σ278.2/Σ221.2 · p308: 1.249; Σ290.4/Σ232.5 | 8591±3 | 41.7 |
| regrow | 4629±63 | 9.0±4.4 | 18.5±1.5 | 1.160 | p364: 1.116; Σ1017.1/Σ911.9 · p359: 1.173; Σ1049.1/Σ894.3 · p355: 1.183; Σ1051.5/Σ888.9 · p347: 1.163; Σ970.4/Σ834.3 · p308: 1.166; Σ1099.6/Σ942.8 | 4657±3 | 3.3 |
| grow1k | 5225±120 | −7.5±3.5 | 23.3±2.9 | 1.127 | p364: 1.055; Σ1150.6/Σ1091.5 · p359: 1.115; Σ693.6/Σ622.5 · p355: 1.151; Σ688.0/Σ597.6 · p347: 1.148; Σ665.5/Σ580.0 · p308: 1.168; Σ800.3/Σ684.0 | 5278±2 | −6.7 |
| grow64 | 5255±121 | 70.8±5.7 | 25.3±4.4 | 1.221 | p364: 1.210; Σ204.7/Σ169.2 · p359: 1.225; Σ187.1/Σ152.7 · p355: 1.237; Σ186.0/Σ150.4 · p347: 1.232; Σ186.1/Σ151.1 · p308: 1.200; Σ194.7/Σ162.2 | 5309±3 | 80.0 |
| phase | 8252±26 | 78.8±19.4 | 11.3±10.2 | 1.142 | p364: 1.070; Σ171.0/Σ159.8 · p359: 1.161; Σ236.8/Σ203.9 · p355: 1.166; Σ234.4/Σ201.0 · p347: 1.158; Σ227.9/Σ196.8 · p308: 1.153; Σ234.0/Σ202.9 | 8262±3 | 105.8 |

Every macro ratio's basis is thus explicit: each per-artifact GM is the geometric mean of the 12
within-rep head÷mi ns/op ratios of that artifact (the Σnum/Σden after each GM is the exact sum of
the numerator-arm ns/op over the sum of the denominator-arm ns/op, over the same 12 reps — a
raw-sum ratio, not the GM itself). The artifact→rotation mapping: p364 =
`g1-bank-46623409736`, p359 = `g1-bank-46619508718`, p355 = `g1-bank-46618359250`,
p347 = `g1-bank-46612794317`, p308 = `p308`.

Basis of each column (exact numerator/denominator): per artifact/scenario, `extraFaults`, `Δuser`,
`Δkernel` are the means over the 12 within-rep head−mi differences (numerator row
`arm=sefer,label=head`, denominator row `arm=mi`, same artifact+scenario+rep); the ±sd is over the
five per-artifact means. The cross-run `head/mi time GM` is the **mean of the five within-artifact
GMs** (each GM itself computed over 12 within-rep ratios) — not a GM over pooled ratios. For
wild the five per-artifact GMs are 1.094, 1.274, 1.324, 1.257, 1.249 (mean 1.239); for phase
1.070, 1.161, 1.166, 1.158, 1.153 (mean 1.142). The full per-artifact GM + Σnum/Σden listing for
ALL six scenarios is in the table column above, straight from `pair_runs_253E.mjs` output.

CORRECTION vs the previous revision of this report: the old table's "mean across the five runs"
(phase +82.2 ms, wild +40.5 ms, extraFaults 8252±23 / 8591±2) silently included the primary
`p367` run itself in its own average — recomputed, (105.8 + 76.3·4)/5 = 82.2 and
(41.7 + 40.2·4)/5 = 40.5. The honest macro over the OTHER five rotations is 78.8±19.4 ms (phase)
and 41.7±3.8 ms (wild) as tabulated above (the earlier printed ±17.4/±3.4 came from a helper
variant that no longer exists; the current helper output is the source of record). All ratios in
this and later sections that were computed as a ratio of across-rep arm means have been replaced
by paired within-rep ratios (numerator row ÷ denominator row of the same artifact/scenario/rep);
`analyze_253E.mjs` pairs on (file, scenario, rep, label, arm) so a base/ctl row can never
overwrite the head row and reps can never be paired across runs. Both helpers now assert exactly
12 complete pairs per artifact/scenario (and reject duplicate rows) before applying df = 11
(t = 2.2010), failing loudly otherwise.

### Q5 — proportionality across the six (OBSERVED from the paired tables above; paired GM ratios, p367 primary plus the six-artifact macro)

There is **no proportional relationship** between fault ratios, user-time ratios and RSS ratios.
Paired within-rep GMs from the primary artifact (`p367/raw.jsonl`; numerator head, denominator mi;
every cell also shows the exact summed numerator/denominator Σnum/Σden of the raw per-rep values):

| scenario | fault GM head/mi (Σfaults) | time (ns/op) GM head/mi, 95% t (Σns/op) | user_ms GM head/mi (Σuser_ms) | RSS GM head/mi (Σpeak_rss bytes) |
|---|---|---|---|---|
| growmix | 1.796 (Σ139935/Σ77906) | 1.213 (1.194–1.232) (Σ1198.1/Σ987.9) | 1.205 (Σ2180/Σ1810) | 1.164 (Σ17027330048/Σ14625349632) |
| wild | 12.052 (Σ112417/Σ9328) | 1.248 (1.219–1.279) (Σ286.5/Σ229.5) | 1.319 (Σ2070/Σ1570) | 0.269 (Σ1421524992/Σ5293539328) |
| regrow | 1.752 (Σ130222/Σ74340) | 1.135 (1.108–1.163) (Σ1018.0/Σ896.3) | 1.028 (Σ1370/Σ1330) | 1.164 (Σ8620797952/Σ7406600192) |
| grow1k | 2.920 (Σ96314/Σ32981) | 1.156 (1.134–1.178) (Σ749.8/Σ648.8) | 0.814 (Σ370/Σ450) | 1.135 (Σ14874697728/Σ13110120448) |
| grow64 | 1.159 (Σ465317/Σ401612) | 1.246 (1.224–1.268) (Σ194.7/Σ156.3) | 1.270 (Σ4510/Σ3550) | 1.121 (Σ16386564096/Σ14619533312) |
| phase | 10.790 (Σ109272/Σ10127) | 1.193 (1.145–1.244) (Σ236.6/Σ198.0) | 1.185 (Σ8070/Σ6800) | 0.568 (Σ3904217088/Σ6878863360) |
- Growth scenarios: fault GM 1.16–2.92 but time GM only 1.14–1.25; RSS GM constant ~1.12–1.16
  regardless of a 1.16× vs 2.9× fault ratio.
- wild/phase: fault GM 10.8–12.05 while time GM stays 1.19–1.25 and the RSS GM is INVERTED
  (sefer 0.27× / 0.57× of mimalloc — sefer is the leaner arm here).
- grow1k: user_ms GM 0.814 (sefer faster in user time) while fault GM 2.920 — the sign of the
  user-time gap is opposite to the fault gap.
INFERRED: fault surplus is a per-scenario mechanism property (its historical class shape is §2;
the CURRENT class split of the paired totals is unknown), not a scaled version of the
time gap; and sefer's compactness in wild/phase rules out "sefer simply uses more memory" framings.

## 2. Q1 — fault classification: HISTORICAL, NOT a partition of the current ~9k fault totals

**Status (repaired, finding 2):** every class and region count in this section is HISTORICAL —
it comes from ONE instrumented profile run, GitHub Actions artifact 46355520419 (reduced into
`P237_g1_fault_profile_46355520419_reduced.json`, narrative in `P237_G1_LINUX_ATTRIBUTION.md`),
recorded with `perf record -e page-faults -c 1 -d` address+call-chain sampling. It is **not** a
direct partition of the current paired judge totals. OBSERVED current paired totals (§1,
`p367/raw.jsonl`) are phase ~9,106 sefer / ~844 mi and wild ~9,368 sefer / ~777 mi; the profile
run's sampled totals were phase 20,596 sefer / 796 mi and wild 12,162 sefer / 732 mi — a
different (instrumented) run, different magnitude, and the current fault split by class is
therefore **UNKNOWN**.

### Historical class table (OBSERVED from `P237_g1_fault_profile_46355520419_reduced.json`,
`scenarios.<name>.<arm>.faults`; sampled per-fault classes, sefer / mi)

| scenario | user_write (payload first-touch) | sidecar | sefer_other (metadata: leaf tables, headers, freelists) | harness_vec (judge) | realloc | mimalloc-class | other | kernel | sampled total sefer / mi |
|---|---|---|---|---|---|---|---|---|---|
| wild | 8,053 / 135 | 101 / – | 623 / – | 35 / 2 | 2,736 / 0 | 13 / 101 | 597 / 490 | 4 / 4 | 12,162 / 732 |
| phase | 13,735 / 103 | 351 / – | 1,518 / – | 494 / 3 | 2,850 / 16 | 12 / 182 | 1,631 / 488 | 5 / 4 | 20,596 / 796 |
| grow64 | 15,557 / – | 17,576 / – | 1,228 / – | 32,771 / 32,769 | 0 | 13 / 562 | 90 / 89 | – / – | 67,239 / – |
| growmix | 15,590 / – | 19,914 / – | 3,494 / – | 5,701 / 5,697 | 37 | 12 / 618 | 94 / 90 | – / – | (see reduced JSON) |

The class columns close EXACTLY for both arms — sefer and mi alike (OBSERVED arithmetic; a
correction to the previous revision, which wrongly claimed an unitemized mi remainder of
"308 / 242 out of 796 / 732"): phase mi 103 + 3 + 16 + 182 + 488 + 4 = 796; wild mi
135 + 2 + 0 + 101 + 490 + 4 = 732; phase sefer 13,735 + 351 + 1,518 + 494 + 2,850 + 12 + 1,631 + 5
= 20,596; wild sefer 8,053 + 101 + 623 + 35 + 2,736 + 13 + 597 + 4 = 12,162. The `kernel` column
(four mi samples per scenario, 4–5 sefer samples) is part of the totals; the mi arms carry no
`sidecar`/`sefer_other` classes (those are sefer-only), shown as `–`.

### Historical first-write region counts (OBSERVED from the same reduced JSON,
`faults.user_write_regions`)

| scenario | regions sefer / mi | single-fault regions | >1-fault regions | faults in multi-fault regions |
|---|---|---|---|---|
| wild | 569 / 135 | 93 / 135 | 476 / 0 | 7,960 / 0 |
| phase | 522 / 103 | 61 / 103 | 461 / 0 | 13,674 / 0 |
| grow64 (sefer) | 290 | 258 | 32 | 15,299 |

**Explicit correction:** the counts 290 total / 258 one-fault regions, previously quoted in this
report's §5 and H4 as phase numbers, are the **grow64 sefer** row of this table — they belong to
a different scenario and must not be assigned to phase or wild. The historical phase/wild region
rows are the ones above (522/103 and 569/135).

(INFERRED class semantics, from `P237_G1_LINUX_ATTRIBUTION.md` §3: `user_write` = first write into
the allocation payload itself; `sidecar` = the class-code table leaves served by `std::alloc::System`
in 4 KiB chunks — the historical sidecar/leaf class-code slab transition behind that class is
`P253_G1_LEAFPOOL_LINUX.md` (leaf tables carved into a dedicated pooled slab); `P256_SIDECAR_SLAB.md`
is a DIFFERENT, separate design that changes the `SmallSidecar` backing/storage and must not be
read as the leaf-pool/class-code transition; `sefer_other` = remaining sefer metadata; `mimalloc`-
class = mi's own metadata; `harness_vec` = the judge's own `Vec` growth, ~equal in both arms.)

### Judge source facts (OBSERVED, `examples/g1_wild_judge/enabled.rs`)

- `Run::alloc` writes **both the FIRST and the LAST byte** of every fresh allocation
  (`p.write(size as u8)` and `p.add(size - 1).write(1)`, lines 293–303); `Run::realloc` writes
  only the new LAST byte of the moved block (`q.add(new - 1).write(2)`, lines 330–335); `Run::free`
  **reads the FIRST byte** (`p.read()`, lines 313–321). So the judge itself generates a
  first-touch write on every fresh allocation (and on every realloc move) — but a write is NOT
  automatically a page fault: the fault happens only when the underlying page is not currently
  resident (never touched, or reclaimed / `MADV_FREE`d / unmapped since), and the OS faults at
  the mapping's granularity (4 KiB base pages, 2 MiB where a THP PMD mapping exists) — many
  judge writes land on already-resident pages and fault nothing.
- In `wild` (and the `phased` variant sharing this loop, lines 499–544), the slot table has
  **50,000 slots** and every operation draws `k = r.below(slots)` (line 513) — a uniformly random
  slot **with replacement**, not oldest-first and not a FIFO. The free/replace actions are at
  lines 499–544 (op 0..=44 replaces, 65..=84 frees). The above-cap condition at line 514 forces
  `op = 70` (the free-only case) **whenever `run.live > cap`, regardless of whether the selected
  slot is occupied**; because `k` is random, it can select an empty slot, in which case the free
  is a no-op. That is a capacity backpressure on a random slot, NOT evidence that frees run
  oldest-first.
  The only LIFO ordering in the judge is the `burst` path (lines 547–565: allocate 1..1000 small
  blocks, then free them in reverse via `Vec::pop`).
  **Observation vs inference:** the lines above are OBSERVED source facts; any statement that
  wild's replacement policy "approximates LRU" or "frees the oldest" is not supported by the
  source and is retracted.

**Answer to Q1 (restated under the corrected status):** the per-fault address classification
above is HISTORICAL — it describes the instrumented profile run 46355520419 only. The judge's
`faults` field in the current paired artifacts is a bare total; nothing in it distinguishes
payload from metadata from harness memory, and `user_ms`/`kernel_ms` at 10 ms granularity cannot
price a class. **The historical profile cannot answer how the current ~9.1k/~9.4k sefer faults
in phase/wild split by class; the current fault split is UNKNOWN** and would require a fresh
per-fault address recording on the current code (raw dumps of the historical run are uncommitted,
SHA-256s in `input_sha256` of the reduced JSON).

## 3. Q2 — anon_huge / thp counter semantics (OBSERVED from `examples/g1_wild_judge/enabled.rs`)

- `anon_huge_peak` / `anon_huge_end` = the `AnonHugePages:` line of `/proc/self/smaps_rollup`
  (bytes), sampled at every live peak (`ANON_HUGE_PEAK.fetch_max` at burst peaks and before
  free-all) and at end. NOT a counter of huge pages allocated; a snapshot of resident THP-backed
  bytes. **The "anon_huge is zero" framing is refuted by the data**: in the CURRENT paired runs
  the values are large and exactly reproducible (sd = 0 across 12 reps in every scenario/arm;
  p367 sefer phase 282 MiB / wild 80 MiB, p367 mimalloc phase 542 MiB / wild 416 MiB — CURRENT
  `p367/raw.jsonl` values), and the HISTORICAL P237 profile run recorded its own large values
  (sefer phase 226 MiB / wild 28 MiB, mimalloc phase 542 MiB / wild 416 MiB). Historical and
  current numbers are distinct runs and must not be interchanged.
- `thp_req` = `THP_N`, the requested `huge_page_after_segments` threshold baked into the binary
  (4 in these runs — the P238 candidate default that has since landed, see
  `crates/core/sefer-policy/src/large_cache_config.rs`).
- `thp_res` = `AllocCore::dbg_huge_page_after_segments()` (resolved threshold readback; only
  compiled for the sefer_pool arm under `bench-internals`). The recorded `thp_res=0` and
  `thp_hinted=0` mean the counter-reading code was NOT COMPILED INTO these binaries — the 0 is
  "readback unavailable", not "resolved to 0"; do not assert activation state from it.
- `thp_hinted` = `AllocCore::dbg_thp_hinted_small_segments()` (count of small segments actually
  MADV_HUGEPAGE-hinted; the recorded 0 is the same unavailable-readback as `thp_res`, not an
  asserted count). `pool_req`/`pool_res` = requested vs resolved
  pool cap, same story (0 = readback not compiled in, not "pool unresolved" — flagged as an
  observability gap).
- HISTORICAL vmstat counters (P237 profile run 46355520419, NOT the current paired runs — the
  current paired runs record **no `thp_fault_alloc` counters at all**): the profile run's vmstat
  showed `thp_fault_alloc` HISTORICAL DELTAS of 125 (phase sefer) vs 271 (phase mi) and 14 (wild
  sefer) vs 208 (wild mi) — exact deltas of that one historical run only; they are NOT comparable
  to any current run and are not claimed as such. HISTORICAL anon_huge_peak (P237 profile run,
  `scenarios.<s>.<arm>.run.anon_huge_peak` of the reduced JSON — NOT the current paired runs):
  phase sefer **226 MiB** vs mimalloc 542 MiB; wild sefer **28 MiB** vs mimalloc 416 MiB.
  (An earlier revision of this bullet wrongly quoted the CURRENT p367 sefer values 282/80 MiB as
  the historical ones; the current p367 values are 282/80 MiB sefer and 542/416 MiB mimalloc and
  are labeled as current in §1/§3 above.) sefer's historical anon_huge_peak is therefore BELOW
  mimalloc's in both scenarios although THP `enabled = [madvise]`.
  INFERRED (from
  the historical data): sefer's
  `anon_huge_end < anon_huge_peak` in the HISTORICAL profile (e.g. phase 178 vs 226 MiB) reflects
  MADV_FREE/DONTNEED-style decommit shrinking huge-backed residency; sefer's first 3 small segments
  are deliberately not hinted (threshold 4), so its lean scenarios hold a larger 4 KiB-mapped
  fraction than mi.

## 4. Q3 — kernel/user decomposition and fault pricing

**p367 primary, standalone (OBSERVED gap, INFERRED pricing).** Phase: extra faults head−mi =
8,262 (9,106.0 − 843.9); at the assumed band [0.5, 1, 2.5] µs/fault that is
[4.131, 8.262, 20.655] ms of pure fault-servicing cost against a Δuser of 105.8 ms (672.5 − 566.7)
— the implied price needed to explain the WHOLE user gap is 105.8 ms × 1000 / 8,262 =
**12.81 µs/fault**. Kernel axis: Δkernel = 15.0 ms (45.8 − 30.8). Wild: extra faults 8,591
(9,368.1 − 777.3); band cost [4.296, 8.591, 21.478] ms against Δuser 41.7 ms (172.5 − 130.8);
implied **4.85 µs/fault**. Kernel axis: Δkernel = 1.7 ms (26.7 − 25.0).

**Macro over the five other rotations (excl. p367; §1c; mean-based, INFERRED).** Implied
µs/fault = mean Δuser × 1000 / mean extraFaults: phase 78.8±19.4 ms / 8,252±26 → 9.55; wild
41.7±3.8 / 8,591±2 → 4.85; growmix 27.8±12.1 / 5,169±1 → 5.38; regrow 9.0±4.4 / 4,629±63 → 1.94;
grow1k −7.5±3.5 / 5,225±120 → −1.44 (sign flip: sefer WINS user time while taking ~5.2k extra
faults); grow64 70.8±5.7 / 5,255±121 → 13.47. These are ratios of means, not per-rep paired
prices — an observation-level model, since per-fault cost is not directly measurable from the
totals. Macro Δkernel: phase 11.3±10.2 ms, wild −2.2±12.8 ms.

**Caveats (state explicitly).** User and kernel time resolve at 10 ms granularity, so Δuser of
41.7 ms (wild) carries ±10 ms-scale noise per rep; the 0.5–2.5 µs band itself is ASSUMED, not
measured on this runner (§8). The implied prices above are what the fault surplus would have to
cost IF it caused the entire user gap; they do not prove causation, and the band arithmetic
cannot conclusively rule out every fault-cost contribution — only show that a plausible-band
fault price explains at most [4.1–20.7] ms (phase) / [4.3–21.5] ms (p367 wild) of a 105.8/41.7 ms
gap. Both the band and the refutation are bounded by the ASSUMED 0.5–2.5 µs band and the 10 ms
time granularity; no precise causal refutation beyond those bounds is claimed (µs/fault figures
above for p367 and the five other macros are ratio-of-means model prices under those bounds).

**Refutation-calibrated inference (unchanged in substance, now on corrected numbers):** page-fault
servicing (kernel work) is DISFAVORED as the driver of the user-time gap, not causally refuted —
under the ASSUMED 0.5–2.5 µs band (not measured on this runner; no causal per-fault price exists),
the measured extra-fault servicing plausibly accounts for at most the already-stated portion:
even the top of the band prices the whole phase fault surplus at ≤ 20.7 ms of the 105.8 ms p367
Δuser (78.8 ms macro), and wild's Δkernel is ~0 (p367 +1.7 ms, macro −2.2±12.8 ms). In grow1k the
kernel axis dominates (macro Δkernel 23.3±2.9 ms) while sefer WINS user time by 7.5±3.5 ms. This
disfavors but does not causally exclude a kernel/fault contribution, and it does not establish
where the residual gap originates.

## 5. Q4 — what the user-time gap is and is not

OBSERVED (callgrind artifacts `_artifacts/p327/phase-*.{out,annotate.txt}`, `wild-*.{out,annotate.txt}`, sim scale
0.0625):

| | Ir | Dr | D1mr | DLmr | branches (Bc) | indirect mispredicts (Bim) |
|---|---|---|---|---|---|---|
| phase-sefer | 467,768,864 | 112.2M | 993,231 | 14,934 | 44.28M | 377 |
| phase-mi | 466,032,070 | 109.6M | 2,128,271 | 14,829 | 48.27M | 56,758 |
| wild-sefer | 12,665,267 | 2.83M | 102,530 | 16,273 | 1.36M | 501 |
| wild-mi | 12,362,816 | 2.73M | 108,242 | 14,859 | 1.36M | 334 |

- **Instruction count is refuted as the gap's driver**: sefer executes only +0.37% (phase) / +2.4%
  (wild) more Ir than mi, while real user time is +15% / +33%. The gap is memory-timing per
  instruction, not more instructions.
- **Simulated LL DATA misses DO show a sefer deficit** (OBSERVED,
  `docs/research/_artifacts/p327/<scenario>-<arm>.out`, `summary:` line; event order
  `Ir Dr Dw I1mr D1mr D1mw ILmr DLmr DLmw Bc Bcm Bi Bim`; LL data miss = `DLmr + DLmw`,
  read+write, numerator sefer / denominator mimalloc): phase **35,183 / 31,670**
  (DLmr 14,934+20,249 vs 14,829+16,841); wild **21,509 / 18,535** (DLmr 16,273+5,236 vs
  14,859+3,676). The `DLmr`-only (read-miss) columns in the table above look ~equal because the
  deficit lives in `DLmw` — the totals here are read+write. Simulated D1 read misses remain lower
  for sefer in phase (993,231 vs 2,128,271) and ~equal in wild (102,530 vs 108,242). Limitations
  (OBSERVED model facts, from the `desc:` header of the same files): the callgrind model is
  timing-blind; its LL is a *simulated* direct-mapped 256 MiB cache (`LL cache: 268435456 B,
  64 B, direct-mapped`) with no capacity/associativity realism; it is NOT a TLB model and NOT a
  hardware cache — a 4 KiB-vs-2 MiB page mapping difference is invisible to it. So the simulation
  refutes instruction-count stories and shows a simulated LL miss deficit for sefer, but it can
  neither absolve nor convict real cache/TLB mechanisms. The same files' full per-instruction
  event counts (the `summary:` lines) confirm per-instruction volumes but add no timing
  information either. The LL data-miss metric above is SIMULATED-ONLY (callgrind's cache model,
  `DLmr + DLmw`); it supports no timing, TLB, or hardware-cache conclusion in either direction.
 
- **Judge working set / order**: the historical profile's harness classes are ~equal across arms
  (P237, profile run only — see §2's HISTORICAL caveat), and
  `head`/`ctl`/`base` arms of sefer (same judge, same rep, rotated order per
  `.github/workflows/g1-leafpool-paired.yml`) agree within noise — judge placement effects are
  bounded small. A no-raw-histogram caveat stands: no raw fault-address histogram is committed,
  so no address-spread statistic is directly computable (UNKNOWN); the historical P237
  `user_write_regions` rows (phase 522 regions/61 single-fault, wild 569/93) describe the
  instrumented profile run, not the current paired runs.
- **4 MiB geometry / address-bit mapping (OBSERVED source facts)**: `SEGMENT_SHIFT = 22`
  (`crates/core/sefer-segment/src/segment/segment_table/impl_group/table_constants.rs:119`),
  `OWN_CACHE_SIZE = 32` (`table_constants.rs:102`) raised for exactly this gap (#229 →
  `P239_G1_OWNCACHE_SIZE_LINUX.md`), so `index_of(addr) = (addr >> 22) & 31` — bits 22..26 of the
  segment base; the PR361 bank is a second direct-mapped table of 512 slots behind it,
  `bank_index_of(addr) = (addr >> 22) & 511` (bits 22..30)
  (`crates/core/sefer-segment/src/segment/segment_table/impl_group/hash.rs:70–73,124–126`),
  stored in the primordial segment right after the hash table (`bank_slot_ptr`, `hash.rs:77–81`,
  footprint `OWN_BANK_SIZE * 16 B = 8 KiB`, `table_constants.rs:109–112`); `own_cache` lives in
  `HeapCore` (`table_constants.rs` #229 comment). A 4 MiB-aligned base therefore collides in
  `own_cache` iff its address bits 22–26 collide — OS-assigned, not controllable (the R32_10 gate
  comment documents that even K == size thrashed on a real run).
- **Hardware cache-set arithmetic for the fixed metadata offsets (INFERRED arithmetic only, not
  measured)**: all metadata sits at fixed offsets within each 4 MiB-aligned segment —
  segment header at offset 0, page map at `page_map_off()` (page-aligned past the header), bin
  table right after the page map, per-granule state bytes after the two bin-table footprints
  (`crates/core/sefer-segment/src/segment/segment_header/segment_header_layout.rs:14–67`). For the
  SAME metadata byte offset in every segment (standard simple set indexing, set-index bits all
  below bit 22), each segment contributes ONE candidate 64 B line mapped to the SAME L1 set — so
  across N simultaneously-recent segments, N distinct lines contend in that set, and N >
  associativity (8–12 for typical 32–48 KiB, 8–12-way L1D with 64–96 sets) would force same-set
  evictions. One line access per operation holds ONLY if the operation touches that one offset in
  ONE segment; the exact number of metadata lines accessed per operation is NOT available in any
  data here, and real hardware may hash or XOR set-index bits (making the aliasing weaker or
  different), so this is CAPACITY-CONFLICT ARITHMETIC, not observed per-op accesses, and no
  particular current N is claimed from the raw data. NOT every metadata line maps to one common
  set, and the fixed metadata range is far larger than 4 KiB. INFERRED from the source geometry
  (segment header at offset 0, `PageMap::FOOTPRINT` = 4 KiB, two `BinTable::FOOTPRINT`s, and the
  per-granule `StateByte::FOOTPRINT` = SEGMENT/MIN_BLOCK = 256 KiB —
  `crates/core/sefer-segment/src/segment/segment_header/segment_header_layout.rs:35–67`;
  `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/reserve.rs:241` reads the
  same boundary), the small metadata prefix ends at `small_meta_end` = **270,336 bytes = 264 KiB**,
  i.e. 270,336 / 64 = **4,224 candidate 64 B cache lines** IF that whole fixed metadata range were
  present and touched. Under the same simplified modulo set indexing that is 4,224 / 64 = **66
  candidate lines per L1 set per segment** (64-set hypothesis) or 4,224 / 96 = **44 candidate
  lines per set** (96-set hypothesis); across N segments the same-offset lines add N copies per
  offset, i.e. 66·N / 44·N candidate lines per set in total respectively. The offset-zero segment
  header line falls in one shared L1 set across all N segments under simple indexing (no current N
  is claimed from the data). These counts are potential IN-RANGE METADATA cache lines only — NOT
  observed accesses and NOT per-operation loads: the exact dynamic lines touched per operation and
  the actual hardware cache indexing/hash are unavailable, so the geometry gives potential
  pressure only, with no empirical severity claim (the earlier "modest, order-limited" phrasing is
  withdrawn as unjustified). Actual common L1 geometry in the 32–48 KiB / 8–12-way / 64 B-line
  hypothesis space is 64–96 sets. For L2/L3 the arithmetic depends on the runner's actual
  geometry, which is UNKNOWN (sizes/set counts vary): typical private L2 ~512 KiB–2 MiB, 8-way,
  64 B → 1024–4096 sets, and the same-offset line aliasing holds only IF the L2 set-index bits sit
  below bit 22, so same-offset metadata lines would alias their respective sets; a full 4 MiB span is 4096·64 = 64K lines and occupies many set
  indices, so only the FIXED-OFFSET metadata lines share indices across segments. Note this is
  ordinary data-cache index arithmetic — distinct from the allocator's own direct-mapped
  address-index tables (`own_cache` bits 22..26, bank bits 22..30 above), which are software
  tables and make NO claim about hardware cache conflicts. H3 is therefore TECHNICALLY PLAUSIBLE
  on the same-offset metadata arithmetic, but the hardware mechanism is UNMEASURED; its one
  measured latency probe was a null (R32_10: "honest null on the wall-clock axis"; a Tier-1 hit
  vs Tier-2 miss differs by ~4 Ir).
- **The live lead for wild's user gap is the free path (HISTORICAL path-activity evidence, NOT a
  causal attribution)**: P237 measured
  `dealloc_fast::lane_miss` + `lane_second_chance` holding 19.5% of sefer's wild CPU samples vs
  5.7% for `mi_free`, and `P238_G1_THP_THRESHOLD_LINUX.md` §5 shows wild's tier-1 lookup miss share
  at 47.3% (2,027,919 of 4,287,580) vs 0.7% for phase. These profiling numbers are historical
  evidence that the free path is ACTIVE in wild — they do not establish causality for the gap. No
  inference of a "dependent-load chain" as the gap's cause is made here; that remains an untested
  hypothesis (H7). What IS measured (banked below): the PR361 combined code-path change at audit
  scale, and the paired data — p257/p367 wild head/base interval 0.995 (0.972–1.018) contains 1
  and head/mi is 1.248 (1.219–1.279). No wall-time gain from the bank is established for wild;
  equally, the removed routing calls' cost cannot be isolated from these paired artifacts, so
  neither "the bank saved nothing" nor "dependent loads carry the gap" is measured here.
- **PR361 routing result (OBSERVED, `docs/perf/P257_OWN_SEGMENT_BANK.md:133–147,174–185`)**: at
  audit scale the bank removed most observed routing fallthrough calls — wild
  `dealloc_fast::lane_miss` calls 55,104 → 378 and `lane_bank_chance` 0 → 64,450 — but the paired
  head/base rotation's wild ratio is 0.995 with interval 0.972–1.018 containing 1, and head/mi is
  1.248 (1.219–1.279), i.e. the gap to mimalloc persists essentially unchanged; kernel calls, page
  faults and peak RSS are also nearly unchanged (P257 §6). This is a COMBINED code-path change at
  audit scale: wild `dealloc_fast::lane_miss` calls 55,104 → 378 and `lane_bank_chance` 0 → 64,450,
  i.e. the measured bank result shows the routing call pattern changed and the paired head/base
  interval contains 1 while the head/mi gap persists — but it does NOT bound or isolate the
  wall-clock cost of the replaced routing calls (a removed call's cost is not separately
  measurable here), and it does not establish dependent loads as the remaining cause. H7 stays a
  plausible candidate only.

### Hypothesis ledger

- **H1 huge-page/TLB** — PARTIALLY SUPPORTED as a *real* mechanism; as the *whole* story it is a
  HYPOTHESIS, not an established claim (no measurement partitions the gap across H1–H6, so "H1 is
  not the whole story" is itself unproven — only that H1 alone does not obviously close it).
  For: sefer holds far less THP residency in phase/wild (§3), i.e. more 4 KiB mappings and more
  TLB pressure with equal Ir; P238 proved lowering the THP threshold (more huge pages) cuts both
  faults AND time in every growth scenario (up to −18% in grow1k), so huge-page coverage has
  proven, repeatable time value on this runner. Against: THP thresholds did NOT close the gap
  ("No threshold closes the gap in any scenario", P238 §0.4), and wild's gap survived t1 too
  (1.41 vs t16's 1.45); anon_huge explains HISTORICAL fault *counts* (4 KiB first-write, P237 profile run — current split unknown, §2), but §4 already
  priced those as too cheap for the user gap — a TLB-miss-per-access story remains plausible but
  is unmeasured (no TLB counters in any committed artifact).
- **H2 metadata first touch** — historically REFUTED for phase/wild in the P237 profile run
  (metadata classes ≈ 0.7–1.9k of 12–21k sampled faults there), historically CONFIRMED as the
  dominant source in grow64/grow1k (~17.5k sidecar faults; class counts from the P237 profile run;
the leaf-slab design is `P253_G1_LEAFPOOL_LINUX.md`, distinct from the separate `SmallSidecar`
backing design `P256_SIDECAR_SLAB.md`). Whether the same class
  split holds for the CURRENT ~9k paired totals is UNKNOWN (§2) — the qualifier is per-scenario
  mechanism shape, not a measured partition of today's runs.
- **H3 cache-set aliasing** — TECHNICALLY PLAUSIBLE by arithmetic, hardware mechanism UNMEASURED:
  same-offset metadata lines of 4 MiB-aligned segments alias fixed L1/L2 set indices across
  segments (see §5 arithmetic), so a set-conflict mechanism is not refuted by geometry; but no
  hardware cache-counter evidence exists, and the one measured latency probe (R32_10) had no
  wall-clock effect; own_cache was already raised 16→32 for wild (P239) and the fault/time gap
  persisted. Note the simulated per-instruction columns (D1/LL rows) cannot establish or refute
  real-cache latency either way.
- **H4 distinct memory touched / cache-sim limitation** — the instruction-count variant is
  REFUTED (Ir parity); the distinct-memory variant is PLAUSIBLE and partially evidenced, but only
  on HISTORICAL profile-run data: in P237's instrumented run sefer took 13,735 payload first-write
  faults in phase vs mi's 103, spread over 522 user_write regions with 61 single-fault regions
  (P237 reduced JSON; note these are the corrected phase/wild region rows — the previously quoted
  290/258 figures are grow64's), i.e. sefer genuinely touched far more distinct 4 KiB pages in
  that run — but the current paired fault split is unknown and the simulation cannot see the
  real-cache/TLB consequences, so this collapses into H1/H6 unless hardware counters say otherwise.
  H4 remains PLAUSIBLE precisely because the simulated miss totals cannot rule out real-cache
  effects: more distinct active metadata lines and accesses can change real hardware cache/TLB
  behavior; the simulated LL data-miss totals in fact show a sefer DEFICIT, not a parity or an
  advantage (phase 35,183 vs 31,670, wild 21,509 vs 18,535, §5), which is simulated-model-only
  data and cannot rule real-cache effects out or in; however the
  per-instruction callgrind artifacts are timing-blind and cannot establish latency for H4 (or
  any hypothesis).
- **H5 decommit/remap churn** — WEAK: strace (P237) shows sefer does 258 `madvise(MADV_HUGEPAGE)`
  and 273 munmap of 8 MiB regions in grow64-scale runs; `anon_huge_end < peak` shows residency is
  given back, but the phase/wild syscall counts are small (tens–hundreds) against multi-second
  runs; cannot price the gap.
- **H6 kernel mapping layout / VMA count** — UNMEASURED: no /proc/self/maps or VMA-count evidence
  in any artifact; kernel-time deltas (§1) are too small to carry the user gap; plausible only as
  a modifier of H1 (more VMAs → slower fault resolution, more TLB flush granularity).
- **H7 (added) wild free-path dependent-load latency** — PLAUSIBLE CANDIDATE ONLY, not
  established (P237 19.5% lane_miss/second_chance samples; 47.3% tier-1 miss share; PR361's bank
  removed most measured routing calls yet wild's gap persists — but the bank result does not
  isolate routing-call cost from dependent-load cost, so it does NOT prove the dependent loads
  are what remains). This is an allocator-code story, not a
  page-mapping story.

## 6. perf availability (OBSERVED from committed machine records; nothing read locally)

- THP: `enabled = always [madvise] never` → madvise-gated; `defrag = always defer defer+madvise
  [madvise] never` (profile run) — `P238_g1_thp_paired_46359562818_machine.txt`, machine blocks in
  `P237_g1_fault_profile_46355520419_reduced.json`.
- `perf_event_paranoid` = **4** on the profile runner (last line of the profile machine block) —
  kernel-wide counting restricted; the g1-fault-profile workflow nonetheless succeeded with
  `perf record -e page-faults -c 1 -d --call-graph fp` and `-F 20000 -e cpu-clock`, i.e. the
  toolchain grants what paranoid 4 would normally deny — treat perf availability as
  workflow-proven but paranoid-value-dependent; a new experiment should re-record the value (the
  workflows already print it in their "Record the machine" step).
- Runners: azure `runnervm3lb7s`, AMD EPYC 7763/9V74 or Intel Xeon 6973P-C depending on run —
  absolute times not comparable across reports (P238 §6 states this).

## 7. Ranked experiment plan, H1–H6 (designs only — REPAIRED, finding 4; no experiment here has been executed)

Every row below is CI-only (workflow_dispatch on a dedicated **measurement branch**, per CLAUDE.md —
no local build/test/bench anywhere in this plan; "no local tests were run" applies to this report
itself). All rows reuse the g1 paired-rotation pattern: one process per arm-run, **9–12 reps**,
within-rep paired ratios with 95% t intervals over log-ratios (the §1a convention), checksum
assertion that op sequences are identical across arms, and a "Record the machine" step that reads
back and archives `enabled` / `defrag` from `/sys/kernel/mm/transparent_hugepage/enabled`, the
hpage size (`AnonHugePages`-visible `HPage` size / `hugepagesz`), `perf_event_paranoid`, CPU model
and binary sha256 — configuration-evidence per the R26-4/R30-8 rules, plus allocator-side
activation readbacks (`thp_res`, `thp_hinted`, `pool_res`) where the bench-internals surface
exists. **Nothing in this table is a measurement: §7 states designs only.** H7 (wild free-path
dependent-load chain) is retained below as an untested competing hypothesis — it is not one of the required
H1–H6 rows, but the H1/H6 arms' fault re-profiles double as its cheapest probe. Terminology note
on rank 1's "page-size dimension": it is a MAPPING-GRANULARITY dimension on this host — 4 KiB base
pages vs 2 MiB THP PMD coverage — never a claim that a 64 KiB-base-page CI guest is actually
available (the rank-1 row itself states this explicitly).

Ranking rationale (INFERRED, from the §5 ledger): H1 ranks first because it has proven, repeatable
time value on this runner (P238: lowering the THP threshold cut faults AND time in every growth
scenario) and a cheap, reversible host-side knob; the shared observer (rank 2) is second because
it unblocks H4 and sharpens every other decision rule; H2 third (proven ~17.5k-fault source in
growth scenarios, the existing P253 leaf-slab design to reuse — P256's SmallSidecar is an
independent, separate design, not the reuse target); H5 fourth (cheap, well-scoped, likely small);
H3 fifth (prior null, expensive to instrument properly); H6 sixth (unmeasured but kernel-time
deltas are small); H7 already has the strongest wild-specific path-activity evidence and is being
attacked by PR361 follow-ups, so it needs no dedicated CI row here beyond what the H1/H6 arms
give for free.

| rank | hypothesis | experiment | workflow changes on a measurement branch | duration | decision rule | what allocator change it would justify | protocol risk |
|---|---|---|---|---|---|---|---|
| 1 | **H1 huge-page/TLB** | THP **system-mode** sweep: for each of `always`, `madvise`, `never` set `/sys/kernel/mm/transparent_hugepage/enabled` via privileged `sudo tee … > /dev/null` **before the run and for BOTH allocator arms** (mode is a host property, not per-allocator config — it changes sefer and mi and everything else on the runner alike; never frame it as an allocator-only toggle), with restore-to-`[madvise]` in the workflow's trap/`finally` even on failure; pair each arm under each mode (sefer-head vs mi within rep), 9–12 reps, all 6 scenarios; per rep record within-rep time/fault ratios, measured page-fault counts, `anon_huge` **per hot VMA from `/proc/self/smaps`** (not only the smaps_rollup peak rollup), and — gated on the recorded `perf_event_paranoid` value — `perf stat -e dTLB-load-misses,cycles,instructions` if the runner grants it; if only software proxies are available, report **page-access counts and fault-address counts separately and label them as different things** (see rank 2); add a consistent **page-size dimension** to every mode: the 4-KiB base-page environment (mode `never`) vs the 2-MiB PMD THP mapping (mode `always`/`madvise` where hints succeed) — a *mapping-granularity* axis on the same 4-KiB-base host, NOT an OS base-page-size axis; if actual OS base-page-size variation is desired (e.g. a matched 4K-base guest vs 64K-base guest/kernel pair), it is available only if CI can provision such matched guests — on an ordinary `ubuntu-latest` hosted runner it is honestly UNAVAILABLE, and THP PMD mapping size must not be conflated with base page size. **Backing-activation gate (PASS/FAIL, applied per mode comparison):** the intended backing change must actually be OBSERVED as designed in BOTH allocator arms — for every mode, verify per hot VMA from `/proc/self/smaps`, before vs after the mode switch, that `AnonHugePages`, `KernelPageSize` and `MMUPageSize` move as intended (mode `always` included — both arms and system mode must show the change; `madvise` arms must show hint-driven changes where hints succeed; `never` must show 4 KiB backing). If either allocator, either arm, or the mode itself does not show the intended backing change, or the change collapses equally in both arms so the mode comparison has no backing contrast, that mode comparison is INVALIDATED/FAILED: do not interpret its time or fault numbers at all — report it as backing-gate FAIL and exclude it from the decision rule. Time is only interpreted for mode pairs that PASS the gate | new `workflow_dispatch` measurement branch; copy/extend the existing `g1-thp-paired` pattern with a privileged pre-step (`sudo tee` write, read-back echo of the file after writing) and a `finally:`/`trap` restore step that writes the saved original mode back and prints it for the log; archive `enabled`, `defrag`, hpage size, the sudo privilege proof (exit code + post-write readback) and a fallback proof: if `sudo tee` fails (e.g. mode locked by the image), the job must record that and fall back to madvise-arm-only comparisons rather than silently claiming the mode changed | one run ≈ P238's paired shape (3 modes × 9–12 reps × 6 scenarios × 2–4 arms, tens of minutes of runner time; bound the whole workflow with a job-level timeout of ~2 h so a hung mode step cannot burn the matrix) | H1 supported if moving mode `madvise`→`always` cuts the within-rep head/mi time ratio toward 1.0 in phase/wild **and** the per-VMA `anon_huge` on sefer's hot ranges rises to ≈ mi's **and** (if available) dTLB-load-misses drop proportionally; refuted as the gap's driver if faults/anon_huge move but the time interval still excludes 1.0 (faults collapse, time doesn't ⇒ an unexplained term remains; H7 dependent-load latency is one untested hypothesis among H1–H6, not confirmed by elimination) | a default-change PR toward wider huge-page coverage (e.g. re-tuning `huge_page_after_segments` below the shipped 4, `perf(runtime)` class) — only if the RSS guard holds (peak RSS still below mi's; mode `always` can raise RSS/thp defrag cost system-wide, which is itself part of the measured evidence) | privileged write may be denied on hosted images (fallback proof required); `always` risks runner-wide RSS/thp-defrag pressure and must not be attributed to the allocator; restore-in-finally must be verified by post-run readback or the mode leaks to subsequent jobs on the same ephemeral runner |
| 2 | shared observer for H1/H4 (between-fault accesses, not fault addresses) | **Accessed-pages sampling with a `clear_refs` reset at the START of each phase**: at each phase START, write `1` to the judge process's own `/proc/self/clear_refs` (if permitted, with permission/readback recorded); then at the phase BOUNDARY — i.e. BEFORE issuing the next phase's reset — sample per-hot-VMA `Referenced`/`ReferencedAnon` from `/proc/self/smaps`, so each sample covers exactly the phase just run (reset-at-start, sample-before-next-reset; sampling AFTER a reset reads ~zero and must never be presented as phase data); `Referenced` without this protocol is cumulative/coarse and cannot attribute accesses to a phase; if `clear_refs` is unavailable (or the readback fails), NO phase-local accessed-footprint claim may be made and the observer degrades to a residency census only, reported as such. The result is a COARSE referenced/accessed FOOTPRINT only. Separately, pagemap present bits show RESIDENCY, not accesses, and not page-size-specific accesses — they must never be used to claim distinct accessed 4 KiB vs 2 MiB access counts; the separate THP backing-size breakdown comes from per-VMA smaps (`AnonHugePages`/`KernelPageSize`), not pagemap; paired across arms within rep; compare distinct-accessed/footprint curves across the phase timeline, not just end-state; the whole metric is a coarse sampled FOOTPRINT, never a TLB-miss count | new measurement branch only: extend the `g1-fault-profile` pattern with a boundary sampler (write 1 to `/proc/self/clear_refs` at the boundary when permission allows; parse `/proc/self/smaps` for the judge's own pid, read per-VMA `Referenced`/`ReferencedAnon` deltas; open `/proc/self/pagemap` for a bounded residency census over the known hot segment range, present bits only); no production code touched | sampling adds seconds per boundary, minutes per run; keep inside the same ~2 h workflow bound | interpretive rule: a page **access**/resident-footprint count is a FOOTPRINT metric; fault-address counts count only first-touch events and say nothing about later re-accesses — never present fault addresses as between-fault access evidence (a fault-address count does not measure accessed pages between faults); supported if the accessed-footprint GM ratio (sefer/mi) on hot ranges exceeds the time GM ratio's footprint prediction, with a stated 95% interval | none directly; it upgrades every other row's decision rule from "fault counts" to "accessed footprint", and gives H4 its evidence | `Referenced` without a `clear_refs` reset is cumulative, is additionally perturbed by kernel reclaim sweeps, and can read low/zero under some configs; `/proc/self/pagemap` PFN fields are restricted (zeroed) for unprivileged users on modern kernels — the census must count *presence bits* only and say so (resident, not accessed); if `clear_refs` is denied, downgrade to residency census and state that phase-local accesses are unmeasured; sampler I/O itself perturbs the run, so sample at boundaries only, never inside timed windows |
| 3 | **H2 metadata first-touch** | Paired A/B with TWO DISTINCT measured designs, kept separate (do not conflate them): (i) the **class-code leaf slab transition is P253_G1_LEAFPOOL_LINUX.md** (leaf tables carved into a dedicated pooled slab — cite P253, NOT P256), paired vs current leaf layout; (ii) **P256_SIDECAR_SLAB.md is a different, independently measured design** that changes the `SmallSidecar` backing/storage (single 2 MiB-aligned sidecar slab) — it is not the leaf-pool change and its evidence must not be read onto H2's leaf-table mechanism; growth shapes first (grow64/grow1k/growmix — historically the ~17.5k-sidecar-fault scenarios), then phase/wild as confirmation rows; paired rotation 9–12 reps with within-rep ratios | extend the `g1-sidecar-paired` pattern on the measurement branch with the chosen arm behind its existing flag — state EXPLICITLY which design (P253 leaf slab or P256 sidecar slab) each arm implements; readbacks: sidecar fault class re-check only if a per-fault profile arm is dispatched, else kernel_ms + fault totals | one run per shape group, ~30–60 min each; both groups inside one workflow ≤ ~2 h | GO if the fault drop matches the sidecar class prediction (growth scenarios: a large drop, phase/wild: ≈0 per the historical ledger) **and** kernel_ms drops by the predicted fault-count × plausible soft-fault cost band **and** the standing small-object Ir kill-gates hold; NO-GO if faults drop but time interval excludes the predicted gain (metadata faults were not on the critical path) | a `perf(opt-in)`/`perf(runtime)` sidecar-slab PR for growth-heavy profiles, with the measured RSS delta (slab is pre-committed — RSS risk is the price of removing first-touch faults) | P256 arm must be checksum-validated as allocation-identical; pre-committed slab raises baseline RSS — guard on peak RSS vs current arm; readback gating (`thp_hinted`-style zeros) must not be read as "not active" |
| 4 | **H4 distinct touched-memory / cache-model limitation** | Hot-VMA referenced-footprint comparison (consumes rank 2's observer): per arm/scenario, the PHASE-LOCAL referenced-footprint delta of the hot VMAs at each boundary — reset at PHASE START, sample at the boundary before the next reset (same protocol terms as rank 2) — expressed as `Referenced`/`ReferencedAnon` KiB (optionally a coarse 4-KiB-equivalent footprint derived from those KiB values); correlate the referenced-footprint ratio against the time GM ratio. EXPLICIT LIMITATION: this measurement CANNOT classify references by backing page size — it does not and cannot yield distinct accessed 4 KiB page counts or distinct 2 MiB page counts; pagemap present bits are RESIDENCY only, not access or page-size information; THP backing is reported SEPARATELY from per-VMA smaps (`AnonHugePages`, `KernelPageSize`/`MMUPageSize` where meaningful), never folded into the footprint metric or called accessed 4K/2M counts | same measurement branch + sampler as rank 2; no allocator change at all — measurement-only | folds into rank 2's runs (no extra workflow) | supported as a real term if distinct-touched-page ratios correlate with time ratios across scenarios (state Pearson r + a 95% interval over the 6 paired scenario ratios); **explicitly: the distinct-page count is a FOOTPRINT, not a TLB miss count** — no ns may be priced from it | none alone; it decides whether the gap tracks footprint (⇒ feeds H1/H6 justification) or does not (⇒ points back to H7) | smaps `Referenced` coarseness (rank 2's risks apply); callgrind's cache model is explicitly NOT hardware evidence — do not cite D1/LL rows as cache proof; correlation over 6 scenarios is weak statistics, interval must be stated |
| 5 | **H5 decommit/remap churn — experiment (a): whole-mapping release vs retain/reuse** | Paired A/B: pool-cap/release arm (small-pool cap 0 — whole 4 MiB mapping released on drain — vs cap 4 or the shipped `pool_segments` setting, which per the pool impl **retains committed pages** in the bank/pool) on growmix/regrow (drain-heavy shapes), 9–12 reps, within-rep ratios; count release/remap churn via strace syscall tallies (`madvise`, `munmap`, `mmap` counts) recorded alongside | measurement branch extends the paired-rotation workflow with a `pool_segments`-parameterized arm pair and a strace -c tally step per arm-run (separate step, not inside timed windows) | ~30–45 min per shape group; ≤ ~1.5 h total | supported if churn counts and kernel_ms drop materially under retain (cap 4) with a stated time interval and the RSS cost is quantified; NOT a gap-driver claim unless the churn delta prices a non-trivial share of Δkernel — the phase/wild syscall counts are historically only tens–hundreds | a pool-cap default or documented profile knob (`pool_segments` tuning, `perf(opt-in)`) with the measured time/RSS trade | retain = RSS retention by design (small-pool admission keeps committed pages — guard peak RSS); strace adds overhead and must not run inside timed reps; kernel-dependent madvise semantics differ across kernel versions — record the runner kernel |
| 6 | **H5 decommit/remap churn — experiment (b): sidecar discard/re-fault loop** | ISOLATED from (a) and from route teardown entirely: this is NOT a pool-cap-zero arm — cap-zero changes the whole-mapping release path (it removes the route and can release the sidecar as a side effect), so a cap-zero-vs-cap-4 comparison is CONFOUNDED with (a)'s route/mapping churn and must never be presented as "sidecar-only". Same allocator config and route lifecycle in both arms; the ONLY difference is sidecar `MADV_DONTNEED` discard between phases vs sidecar retention. If no source-level switch exists for sidecar-only discard, add a measurement-branch-only switch (with a readback proving which side is active) — not an allocator-wide refactor; P256 sidecar spans driven through the explicit discard → re-fault loop vs retained sidecar, paired, growth shapes (where sidecar faults dominate); within-rep fault + time ratios | same measurement branch; a sidecar-only discard toggle arm (MADV_DONTNEED on sidecar spans between phases, same route lifecycle as the retain arm; measurement-branch-only switch + readback if the source lacks one) — deliberately DISTINCT from rank 5's `pool_segments`/cap arm, which changes the whole-mapping route path and would confound the sidecar effect | ~20–40 min | supported only if the discard loop's fault+kernel_ms cost is measurable AND avoidable by retention at no wall-clock loss — decision on the paired interval, not point estimates | a sidecar-retention policy inside the P256 slab design (fold into rank 3's PR if both GO) | mixing (b)'s sidecar arm with (a)'s payload arm would confound both — must be separate arms; MADV_DONTNEED semantics on shared/file-backed spans differ — sidecar spans are anon here, state it |
| 7 | **H3 cache-set aliasing** | Measurement-only paired address/cache-layout comparison: per-segment alignment offset (or offset "coloring" of the sidecar slab, or metadata packing order) shifting segment bases by one cache-set stride vs current, WITHOUT an allocator-wide refactor; keep callgrind rows only as instruction-count context — callgrind is not hardware evidence; the decision needs either real hardware cache-miss/set evidence (`perf stat -e cache-misses,LLC-load-misses`-style, gated on the recorded paranoid value) or a **deterministic conflict count** (computed from live segment base addresses captured by the measurement-branch diagnostic run — the existing JSONL artifacts carry no addresses, see the workflow cell — count of live segment bases colliding in bits 22–26 / in the LLC set index, given the runner's reported cache geometry) plus a wall-time interval | measurement branch adds an alignment-offset arm behind a config knob (if none exists, honestly drop the arm; and the deterministic conflict-count analysis is NOT computable offline from the six existing artifacts — their JSONL rows carry no segment base addresses — so it additionally requires the measurement branch's diagnostic run to emit live segment base addresses OR a `/proc/self/maps` capture of the eligible segment VMAs; with those addresses, map the runner's ACTUAL reported L1/L2 cache geometry (lscpu/sysfs) to real set indices and count actual metadata line indices; NO such data exists today, so the fallback honestly reports "no conflict-count data available") | conflict-count analysis: minutes (offline, no run); hardware-counter run: ~30 min if dispatched | GO to a layout PR only if either (i) hardware counters show a set-conflict miss excess for the colliding layout with a wall-time interval that excludes 1.0, or (ii) the deterministic conflict count is materially different between arms AND the paired wall-time interval moves accordingly; R32_10's prior null says the prior is NO-GO | at most a metadata-packing/alignment tweak (not a refactor), `perf(opt-in)` class, only on a positive decision | paranoid=4 makes hardware cache counters unlikely on hosted runners (the fault-profile workflow previously succeeded despite paranoid 4, but availability is workflow-proven per run, not guaranteed); offline conflict counts assume the LLC geometry reported by the runner matches the accounting — record lscpu topology in the machine step |
| 8 | **H6 kernel VM layout / VMA cost** | Paired mapping-layout comparison: record `/proc/self/maps` VMA count/shape per arm/scenario at boundaries plus `strace -c` syscall counts and wall costs; if (and only if) a measurement-only branch already carries a single-mapping arm vs the current per-segment mappings, pair them; otherwise record VMA/syscall tallies on the existing arms and bound H6 as a modifier of H1 | measurement branch adds a maps-snapshot step (reuse rank 2's sampler timing: boundaries only) and strace tallies (as rank 5); single-mapping arm only if the branch already has it — do not invent allocator code for this chunk | tallies fold into other runs (~minutes); a true single-vs-per-segment paired run would be ~30–45 min if the arm exists | supported as a gap term only if reduced VMA count / syscall count correlates with a wall-clock CI interval that excludes 1.0; otherwise H6 stays a bound (kernel-time deltas are small, §1) and H6 is recorded as refuted-as-driver for phase/wild | at most a mapping-consolidation design note (`perf(opt-in)` exploration), no default change on current evidence | maps/strace steps must stay outside timed windows (overhead); VMA counts differ per kernel/scenario — compare same-kernel arms only; a single-mapping arm likely does not exist today, in which case this row honestly reports tallies only and no causal claim |
| — | **H7 wild free-path dependent-load chain** (competing residual, NOT one of the required H1–H6 rows) | No dedicated CI row: the rank-1 THP sweep plus rank 8's maps/syscall evidence double as its probe
(rank 8 is H6's maps/syscall census, NOT a fault re-profile) — if faults/footprint/TLB move without time moving, and tier-1/bank hit counters (where readback exists) stay high-miss, an unexplained term remains — H7 (dependent-load latency) is one untested candidate among H1–H6 for it, not a confirmed residual | inherits rank 1/8 workflows; optionally add the `dTLB-load-misses` and hit-counter readbacks already listed there | free (folds into ranks 1 and 8) | H7 remains an untested candidate if every H1–H6 experiment moves its proxy but the phase/wild time intervals still exclude 1.0 — that is an unexplained term, NOT a confirmation of H7 by elimination | the PR361 bank follow-up line of work already in flight | elimination is inference, not measurement — the report must never state H7 is "proven" or "confirmed-by-elimination", only that it "survives as one untested hypothesis"; hit counters were absent from the paired artifacts (§8) |

No experiment in this table runs anything locally; all are workflow_dispatch-able CI-only designs
on a measurement branch, and none has been dispatched from this report — §7 contains designs only.
Durations are per-run runner-time estimates in the order of the existing g1 paired workflows, with
explicit job-level bounds so no row promises improbable per-arm profiles; each row records config
resolution + path-activation readbacks and hot-range activation evidence (per-VMA `anon_huge`,
checksummed op sequences, binary sha256, machine block with `enabled`/`defrag`/hpage size/
`perf_event_paranoid`) per the R26-4/R30-8 rules. perf availability note (OBSERVED, §6): the
hosted runner reports `perf_event_paranoid = 4`, yet the g1-fault-profile workflow previously
succeeded — treat hardware-counter rows as "attempt and record, degrade gracefully to the stated
software proxy", never as guaranteed.

## 8. Unknowns (explicit)

- No TLB (dTLB/iTLB) hardware-counter evidence exists in any committed artifact; H1's TLB variant
  and H6 are unmeasured, only bounded by fault pricing and THP-threshold sweeps.
- No raw fault-address histogram is committed (only the reduced class counts + SHA-256s of the
  30-day artifact `g1-fault-profile-46355520419`); live address-spread statistics were not
  computable from what is committed.
- The exact cost per soft fault on the runner is unknown (only the 0.5–2.5 µs band is assumed);
  the 10 ms granularity of user/kernel time makes any per-fault pricing ±broad.
- `thp_res`/`thp_hinted`/`pool_res` readbacks are 0 in these paired runs (feature gating), so
  resolved-config evidence for THIS data rests on the workflow's build flags, not readback
  (flagged under the R26-4 config-evidence rule).
- The wild `realloc` class (2,736 faults, sefer only, HISTORICAL P237 profile run — see §2) is not attributed to judge vs
  allocator code in the committed reduction.
- PR361's bank: bank-hit counters were not part of the paired artifacts, so "bank did not move
  wild" is observed at the time/fault level only; whether the bank ever hits in wild is UNKNOWN
  (the P238-era tier-1 counters pre-date it).

## 9. Evidence index (artifact filenames; no absolute paths)

Downloaded raw rotations (each directory also carries `base-tree.txt`, `bin.sha256`):
`p367/raw.jsonl` (PRIMARY; == `P257_g1_bank_paired_46625181939_raw.jsonl.gz`, byte-verified),
`g1-bank-46623409736/raw.jsonl`, `g1-bank-46619508718/raw.jsonl`,
`g1-bank-46618359250/raw.jsonl` (p355), `g1-bank-46612794317/raw.jsonl`,
`p308/raw.jsonl` (== `g1-sidecar-paired-46573987184/raw.jsonl`);
`_artifacts/p327/phase-sefer.annotate.txt`, `phase-mi.annotate.txt`,
`wild-sefer.annotate.txt`, `wild-mi.annotate.txt` (+ `.out`, `.valgrind.txt`, `.stdout.txt` of the
same stems);
committed: `P257_OWN_SEGMENT_BANK.md` (§ "Paired rotation (time)", § "Page faults and memory"),
`P237_G1_LINUX_ATTRIBUTION.md`, `P237_g1_fault_profile_46355520419_reduced.json`,
`P237_G1_LINUX_FAULT_ATTRIBUTION_summary.csv`, `P238_G1_THP_THRESHOLD_LINUX.md`,
`P238_g1_thp_paired_46359562818_machine.txt`, `P238_G1_THP_THRESHOLD_LINUX_summary.csv`,
`P256_SIDECAR_SLAB.md`, `FAULT_PROBE.md`, `G1_TH1_LINUX_THP.md`;
source: `examples/g1_wild_judge/enabled.rs`,
`crates/core/sefer-segment/src/segment/segment_table/impl_group/{hash.rs,segment_table_impl.rs,table_constants.rs}`,
`crates/core/sefer-policy/src/large_cache_config.rs`;
workflows: `g1-leafpool-paired.yml`, `g1-thp-paired.yml`, `g1-fault-profile.yml`.
Local derivations: `analyze_253E.mjs`, `pair_runs_253E.mjs` (cargo-free Node; print their own
arithmetic, and fail loudly unless every artifact/scenario yields exactly 12 complete pairs).
Exact reproduction (no cargo): the exact one-line command below is run from the REPO ROOT
(the scripts resolve their `_artifacts/...` raw.jsonl default paths relative to `docs/research`,
so the leading `cd` is part of the reproduction):

```
cd docs/research && node pair_runs_253E.mjs --report-summary && node analyze_253E.mjs --report-summary
```

(The flag-free variants run the same logic in verbose form — per-arm diagnostic means and
paired-gap/fault-cost lines per artifact/scenario.)

`pair_runs_253E.mjs` prints, per artifact and scenario, the paired head/mi, head/base and
ctl/base ratios with their exact Σnum/Σden, the paired gaps, and then the macro summaries over
the five other rotations (excl. p367).

**Actual final run (this exact command, this worktree; both helpers exit=0):** the exact commands
run NOW for this section, from `docs/research`, were `node pair_runs_253E.mjs --report-summary`
(exit status **0**) and `node analyze_253E.mjs --report-summary` (exit status **0**). Both
helpers gained a `--report-summary` mode for this check: identical pairing/stat logic, duplicate
rejection and 12-pairs validation unchanged, output compacted to every ratio-interval line
(time head/mi, head/base, ctl/base — and base/mi, user_ms, kernel_ms, faults, peak_rss head/mi in
the pair-runs variant) with exact Σnum/Σden inline, the p367 user gaps, and the five-rotation
macros. It processed 6 artifacts × 6 scenarios × 4 arms × 12 reps with zero duplicate keys and
exactly 12 complete pairs everywhere. These are report data-generation helpers, not tests — no
test suite was run. COMPLETE current output of `node pair_runs_253E.mjs --report-summary`:

```
######## artifact p367 (primary; == P257 paired run 46625181939) ########
== p367 growmix ==  time head/mi: GM=1.213 (1.194-1.232) Σ1198.1/Σ987.9 n=12 | head/base: GM=0.986 (0.972-1.001) Σ1198.1/Σ1214.5 n=12 | ctl/base: GM=0.997 (0.981-1.014) Σ1211.1/Σ1214.5 n=12 | base/mi: GM=1.229 (1.220-1.239) Σ1214.5/Σ987.9 n=12 | user_ms head/mi: GM=1.205 (1.151-1.261) Σ2180.0/Σ1810.0 n=12 | kernel_ms head/mi: GM=1.289 (1.183-1.404) Σ1250.0/Σ970.0 n=12 | faults head/mi: GM=1.796 (1.796-1.797) Σ139935.0/Σ77906.0 n=12 | peak_rss head/mi: GM=1.164 (1.164-1.164) Σ17027330048.0/Σ14625349632.0 n=12
  p367 user gap (head mean − mi mean): 181.7 − 150.8 = 30.8 ms
== p367 wild ==  time head/mi: GM=1.248 (1.219-1.279) Σ286.5/Σ229.5 n=12 | head/base: GM=0.995 (0.972-1.018) Σ286.5/Σ287.9 n=12 | ctl/base: GM=1.009 (0.992-1.026) Σ290.5/Σ287.9 n=12 | base/mi: GM=1.255 (1.232-1.278) Σ287.9/Σ229.5 n=12 | user_ms head/mi: GM=1.319 (1.267-1.373) Σ2070.0/Σ1570.0 n=12 | kernel_ms head/mi: GM=1.070 (0.889-1.287) Σ320.0/Σ300.0 n=12 | faults head/mi: GM=12.052 (12.029-12.075) Σ112417.0/Σ9328.0 n=12 | peak_rss head/mi: GM=0.269 (0.268-0.269) Σ1421524992.0/Σ5293539328.0 n=12
  p367 user gap (head mean − mi mean): 172.5 − 130.8 = 41.7 ms
== p367 regrow ==  time head/mi: GM=1.135 (1.108-1.163) Σ1018.0/Σ896.3 n=12 | head/base: GM=0.982 (0.954-1.010) Σ1018.0/Σ1037.8 n=12 | ctl/base: GM=0.980 (0.960-1.002) Σ1016.6/Σ1037.8 n=12 | base/mi: GM=1.157 (1.127-1.187) Σ1037.8/Σ896.3 n=12 | user_ms head/mi: GM=1.028 (0.940-1.124) Σ1370.0/Σ1330.0 n=12 | kernel_ms head/mi: GM=1.436 (1.267-1.627) Σ770.0/Σ540.0 n=12 | faults head/mi: GM=1.752 (1.751-1.752) Σ130222.0/Σ74340.0 n=12 | peak_rss head/mi: GM=1.164 (1.164-1.164) Σ8620797952.0/Σ7406600192.0 n=12
  p367 user gap (head mean − mi mean): 114.2 − 110.8 = 3.3 ms
== p367 grow1k ==  time head/mi: GM=1.156 (1.134-1.178) Σ749.8/Σ648.8 n=12 | head/base: GM=0.994 (0.983-1.005) Σ749.8/Σ754.6 n=12 | ctl/base: GM=0.995 (0.980-1.011) Σ751.1/Σ754.6 n=12 | base/mi: GM=1.163 (1.145-1.182) Σ754.6/Σ648.8 n=12 | user_ms head/mi: GM=0.814 (0.685-0.967) Σ370.0/Σ450.0 n=12 | kernel_ms head/mi: GM=1.312 (1.215-1.415) Σ1100.0/Σ840.0 n=12 | faults head/mi: GM=2.920 (2.919-2.921) Σ96314.0/Σ32981.0 n=12 | peak_rss head/mi: GM=1.135 (1.135-1.135) Σ14874697728.0/Σ13110120448.0 n=12
  p367 user gap (head mean − mi mean): 30.8 − 37.5 = -6.7 ms
== p367 grow64 ==  time head/mi: GM=1.246 (1.224-1.268) Σ194.7/Σ156.3 n=12 | head/base: GM=1.020 (0.999-1.041) Σ194.7/Σ190.9 n=12 | ctl/base: GM=1.006 (0.992-1.020) Σ192.0/Σ190.9 n=12 | base/mi: GM=1.221 (1.207-1.235) Σ190.9/Σ156.3 n=12 | user_ms head/mi: GM=1.270 (1.233-1.307) Σ4510.0/Σ3550.0 n=12 | kernel_ms head/mi: GM=1.193 (1.137-1.252) Σ1910.0/Σ1600.0 n=12 | faults head/mi: GM=1.159 (1.159-1.159) Σ465317.0/Σ401612.0 n=12 | peak_rss head/mi: GM=1.121 (1.121-1.121) Σ16386564096.0/Σ14619533312.0 n=12
  p367 user gap (head mean − mi mean): 375.8 − 295.8 = 80.0 ms
== p367 phase ==  time head/mi: GM=1.193 (1.145-1.244) Σ236.6/Σ198.0 n=12 | head/base: GM=1.023 (0.980-1.069) Σ236.6/Σ230.9 n=12 | ctl/base: GM=1.002 (0.983-1.020) Σ231.3/Σ230.9 n=12 | base/mi: GM=1.166 (1.151-1.182) Σ230.9/Σ198.0 n=12 | user_ms head/mi: GM=1.185 (1.131-1.240) Σ8070.0/Σ6800.0 n=12 | kernel_ms head/mi: GM=1.487 (1.311-1.687) Σ550.0/Σ370.0 n=12 | faults head/mi: GM=10.790 (10.776-10.804) Σ109272.0/Σ10127.0 n=12 | peak_rss head/mi: GM=0.568 (0.567-0.568) Σ3904217088.0/Σ6878863360.0 n=12
  p367 user gap (head mean − mi mean): 672.5 − 566.7 = 105.8 ms

######## artifact bank-46623409736 ########
== bank-46623409736 growmix ==  time head/mi: GM=1.130 (1.121-1.138) Σ1250.9/Σ1107.3 n=12 | head/base: GM=0.963 (0.956-0.971) Σ1250.9/Σ1298.5 n=12 | ctl/base: GM=1.003 (0.992-1.015) Σ1302.9/Σ1298.5 n=12 | base/mi: GM=1.173 (1.166-1.179) Σ1298.5/Σ1107.3 n=12 | user_ms head/mi: GM=1.065 (1.018-1.115) Σ1600.0/Σ1500.0 n=12 | kernel_ms head/mi: GM=1.218 (1.183-1.253) Σ1960.0/Σ1610.0 n=12 | faults head/mi: GM=1.796 (1.796-1.796) Σ139936.0/Σ77909.0 n=12 | peak_rss head/mi: GM=1.164 (1.164-1.164) Σ17026813952.0/Σ14625456128.0 n=12
== bank-46623409736 wild ==  time head/mi: GM=1.094 (1.061-1.128) Σ229.7/Σ210.1 n=12 | head/base: GM=1.017 (0.981-1.055) Σ229.7/Σ226.0 n=12 | ctl/base: GM=0.996 (0.964-1.030) Σ225.1/Σ226.0 n=12 | base/mi: GM=1.075 (1.038-1.114) Σ226.0/Σ210.1 n=12 | user_ms head/mi: GM=1.410 (1.334-1.491) Σ1620.0/Σ1150.0 n=12 | kernel_ms head/mi: GM=0.447 (0.415-0.482) Σ240.0/Σ540.0 n=12 | faults head/mi: GM=12.052 (12.041-12.064) Σ112413.0/Σ9327.0 n=12 | peak_rss head/mi: GM=0.269 (0.268-0.269) Σ1421488128.0/Σ5293539328.0 n=12
== bank-46623409736 regrow ==  time head/mi: GM=1.116 (1.098-1.134) Σ1017.1/Σ911.9 n=12 | head/base: GM=1.002 (0.982-1.023) Σ1017.1/Σ1014.9 n=12 | ctl/base: GM=1.004 (0.982-1.026) Σ1018.6/Σ1014.9 n=12 | base/mi: GM=1.113 (1.090-1.136) Σ1014.9/Σ911.9 n=12 | user_ms head/mi: GM=1.015 (0.955-1.079) Σ1060.0/Σ1040.0 n=12 | kernel_ms head/mi: GM=1.293 (1.208-1.384) Σ1060.0/Σ820.0 n=12 | faults head/mi: GM=1.751 (1.751-1.752) Σ130225.0/Σ74352.0 n=12 | peak_rss head/mi: GM=1.164 (1.164-1.164) Σ8620101632.0/Σ7406510080.0 n=12
== bank-46623409736 grow1k ==  time head/mi: GM=1.055 (1.032-1.078) Σ1150.6/Σ1091.5 n=12 | head/base: GM=1.003 (0.995-1.010) Σ1150.6/Σ1147.5 n=12 | ctl/base: GM=0.998 (0.990-1.005) Σ1144.9/Σ1147.5 n=12 | base/mi: GM=1.052 (1.027-1.077) Σ1147.5/Σ1091.5 n=12 | user_ms head/mi: GM=0.916 (0.827-1.015) Σ650.0/Σ710.0 n=12 | kernel_ms head/mi: GM=1.159 (1.083-1.241) Σ1690.0/Σ1460.0 n=12 | faults head/mi: GM=2.921 (2.920-2.922) Σ96311.0/Σ32970.0 n=12 | peak_rss head/mi: GM=1.135 (1.135-1.135) Σ14874677248.0/Σ13110038528.0 n=12
== bank-46623409736 grow64 ==  time head/mi: GM=1.210 (1.185-1.236) Σ204.7/Σ169.2 n=12 | head/base: GM=1.005 (0.992-1.017) Σ204.7/Σ203.7 n=12 | ctl/base: GM=1.003 (0.996-1.010) Σ204.3/Σ203.7 n=12 | base/mi: GM=1.204 (1.182-1.227) Σ203.7/Σ169.2 n=12 | user_ms head/mi: GM=1.261 (1.233-1.291) Σ4390.0/Σ3480.0 n=12 | kernel_ms head/mi: GM=1.126 (1.071-1.184) Σ2360.0/Σ2100.0 n=12 | faults head/mi: GM=1.159 (1.159-1.159) Σ465326.0/Σ401610.0 n=12 | peak_rss head/mi: GM=1.121 (1.121-1.121) Σ16386920448.0/Σ14618980352.0 n=12
== bank-46623409736 phase ==  time head/mi: GM=1.070 (1.044-1.096) Σ171.0/Σ159.8 n=12 | head/base: GM=1.009 (0.993-1.026) Σ171.0/Σ169.3 n=12 | ctl/base: GM=1.011 (0.996-1.027) Σ171.3/Σ169.3 n=12 | base/mi: GM=1.060 (1.038-1.083) Σ169.3/Σ159.8 n=12 | user_ms head/mi: GM=1.105 (1.067-1.145) Σ5580.0/Σ5050.0 n=12 | kernel_ms head/mi: GM=0.883 (0.814-0.957) Σ590.0/Σ670.0 n=12 | faults head/mi: GM=10.792 (10.775-10.808) Σ109276.0/Σ10126.0 n=12 | peak_rss head/mi: GM=0.568 (0.568-0.568) Σ3904589824.0/Σ6879215616.0 n=12

######## artifact bank-46619508718 ########
== bank-46619508718 growmix ==  time head/mi: GM=1.214 (1.191-1.238) Σ1169.7/Σ963.3 n=12 | head/base: GM=0.978 (0.960-0.997) Σ1169.7/Σ1195.7 n=12 | ctl/base: GM=0.996 (0.978-1.015) Σ1190.6/Σ1195.7 n=12 | base/mi: GM=1.241 (1.214-1.270) Σ1195.7/Σ963.3 n=12 | user_ms head/mi: GM=1.234 (1.186-1.283) Σ2170.0/Σ1760.0 n=12 | kernel_ms head/mi: GM=1.233 (1.180-1.289) Σ1170.0/Σ950.0 n=12 | faults head/mi: GM=1.796 (1.796-1.796) Σ139941.0/Σ77911.0 n=12 | peak_rss head/mi: GM=1.164 (1.164-1.164) Σ17026977792.0/Σ14626041856.0 n=12
== bank-46619508718 wild ==  time head/mi: GM=1.274 (1.261-1.286) Σ295.5/Σ232.0 n=12 | head/base: GM=1.016 (1.005-1.027) Σ295.5/Σ290.8 n=12 | ctl/base: GM=1.008 (0.994-1.022) Σ293.2/Σ290.8 n=12 | base/mi: GM=1.254 (1.239-1.268) Σ290.8/Σ232.0 n=12 | user_ms head/mi: GM=1.323 (1.287-1.361) Σ2130.0/Σ1610.0 n=12 | kernel_ms head/mi: GM=1.225 (1.071-1.401) Σ320.0/Σ260.0 n=12 | faults head/mi: GM=12.057 (12.037-12.077) Σ112416.0/Σ9324.0 n=12 | peak_rss head/mi: GM=0.269 (0.268-0.269) Σ1421529088.0/Σ5293588480.0 n=12
== bank-46619508718 regrow ==  time head/mi: GM=1.173 (1.157-1.189) Σ1049.1/Σ894.3 n=12 | head/base: GM=1.025 (1.005-1.046) Σ1049.1/Σ1023.0 n=12 | ctl/base: GM=1.007 (0.988-1.027) Σ1030.7/Σ1023.0 n=12 | base/mi: GM=1.144 (1.125-1.164) Σ1023.0/Σ894.3 n=12 | user_ms head/mi: GM=1.078 (1.011-1.150) Σ1490.0/Σ1380.0 n=12 | kernel_ms head/mi: GM=1.500 (1.322-1.703) Σ730.0/Σ490.0 n=12 | faults head/mi: GM=1.752 (1.751-1.752) Σ130223.0/Σ74340.0 n=12 | peak_rss head/mi: GM=1.164 (1.164-1.164) Σ8620167168.0/Σ7406497792.0 n=12
== bank-46619508718 grow1k ==  time head/mi: GM=1.115 (1.093-1.137) Σ693.6/Σ622.5 n=12 | head/base: GM=1.003 (0.990-1.017) Σ693.6/Σ691.3 n=12 | ctl/base: GM=1.002 (0.989-1.016) Σ692.8/Σ691.3 n=12 | base/mi: GM=1.111 (1.082-1.142) Σ691.3/Σ622.5 n=12 | user_ms head/mi: GM=0.674 (0.573-0.792) Σ300.0/Σ440.0 n=12 | kernel_ms head/mi: GM=1.396 (1.305-1.492) Σ1060.0/Σ760.0 n=12 | faults head/mi: GM=2.921 (2.920-2.922) Σ96312.0/Σ32976.0 n=12 | peak_rss head/mi: GM=1.135 (1.135-1.135) Σ14874648576.0/Σ13110108160.0 n=12
== bank-46619508718 grow64 ==  time head/mi: GM=1.225 (1.211-1.239) Σ187.1/Σ152.7 n=12 | head/base: GM=1.008 (1.001-1.015) Σ187.1/Σ185.6 n=12 | ctl/base: GM=1.003 (0.999-1.007) Σ186.1/Σ185.6 n=12 | base/mi: GM=1.215 (1.199-1.233) Σ185.6/Σ152.7 n=12 | user_ms head/mi: GM=1.252 (1.226-1.279) Σ4320.0/Σ3450.0 n=12 | kernel_ms head/mi: GM=1.156 (1.106-1.208) Σ1850.0/Σ1600.0 n=12 | faults head/mi: GM=1.159 (1.159-1.159) Σ465323.0/Σ401626.0 n=12 | peak_rss head/mi: GM=1.121 (1.121-1.121) Σ16386514944.0/Σ14619893760.0 n=12
== bank-46619508718 phase ==  time head/mi: GM=1.161 (1.138-1.185) Σ236.8/Σ203.9 n=12 | head/base: GM=1.008 (0.993-1.023) Σ236.8/Σ234.9 n=12 | ctl/base: GM=0.991 (0.979-1.002) Σ232.6/Σ234.9 n=12 | base/mi: GM=1.152 (1.135-1.169) Σ234.9/Σ203.9 n=12 | user_ms head/mi: GM=1.151 (1.122-1.180) Σ8080.0/Σ7020.0 n=12 | kernel_ms head/mi: GM=1.619 (1.420-1.847) Σ550.0/Σ340.0 n=12 | faults head/mi: GM=10.804 (10.792-10.817) Σ109274.0/Σ10114.0 n=12 | peak_rss head/mi: GM=0.568 (0.568-0.568) Σ3904495616.0/Σ6878785536.0 n=12

######## artifact bank-46618359250 ########
== bank-46618359250 growmix ==  time head/mi: GM=1.212 (1.192-1.232) Σ1154.1/Σ952.1 n=12 | head/base: GM=0.979 (0.969-0.990) Σ1154.1/Σ1178.2 n=12 | ctl/base: GM=1.006 (0.997-1.015) Σ1185.1/Σ1178.2 n=12 | base/mi: GM=1.238 (1.226-1.249) Σ1178.2/Σ952.1 n=12 | user_ms head/mi: GM=1.171 (1.110-1.235) Σ2120.0/Σ1810.0 n=12 | kernel_ms head/mi: GM=1.353 (1.265-1.448) Σ1150.0/Σ850.0 n=12 | faults head/mi: GM=1.796 (1.796-1.796) Σ139932.0/Σ77906.0 n=12 | peak_rss head/mi: GM=1.164 (1.164-1.164) Σ17027387392.0/Σ14625677312.0 n=12
== bank-46618359250 wild ==  time head/mi: GM=1.324 (1.309-1.339) Σ294.2/Σ222.3 n=12 | head/base: GM=0.996 (0.957-1.036) Σ294.2/Σ296.0 n=12 | ctl/base: GM=0.983 (0.939-1.028) Σ290.4/Σ296.0 n=12 | base/mi: GM=1.329 (1.274-1.387) Σ296.0/Σ222.3 n=12 | user_ms head/mi: GM=1.372 (1.318-1.429) Σ2100.0/Σ1530.0 n=12 | kernel_ms head/mi: GM=1.096 (0.888-1.352) Σ320.0/Σ290.0 n=12 | faults head/mi: GM=12.047 (12.030-12.063) Σ112420.0/Σ9332.0 n=12 | peak_rss head/mi: GM=0.268 (0.268-0.269) Σ1421373440.0/Σ5293813760.0 n=12
== bank-46618359250 regrow ==  time head/mi: GM=1.183 (1.168-1.199) Σ1051.5/Σ888.9 n=12 | head/base: GM=1.014 (1.004-1.025) Σ1051.5/Σ1036.6 n=12 | ctl/base: GM=0.999 (0.987-1.012) Σ1035.9/Σ1036.6 n=12 | base/mi: GM=1.166 (1.154-1.179) Σ1036.6/Σ888.9 n=12 | user_ms head/mi: GM=1.111 (1.085-1.138) Σ1500.0/Σ1350.0 n=12 | kernel_ms head/mi: GM=1.417 (1.279-1.570) Σ700.0/Σ500.0 n=12 | faults head/mi: GM=1.751 (1.751-1.752) Σ130222.0/Σ74351.0 n=12 | peak_rss head/mi: GM=1.164 (1.164-1.164) Σ8620646400.0/Σ7406825472.0 n=12
== bank-46618359250 grow1k ==  time head/mi: GM=1.151 (1.123-1.180) Σ688.0/Σ597.6 n=12 | head/base: GM=1.011 (0.989-1.033) Σ688.0/Σ680.3 n=12 | ctl/base: GM=1.002 (0.993-1.012) Σ681.9/Σ680.3 n=12 | base/mi: GM=1.139 (1.115-1.164) Σ680.3/Σ597.6 n=12 | user_ms head/mi: GM=0.698 (0.597-0.816) Σ300.0/Σ430.0 n=12 | kernel_ms head/mi: GM=1.446 (1.325-1.577) Σ1040.0/Σ720.0 n=12 | faults head/mi: GM=2.920 (2.919-2.921) Σ96317.0/Σ32984.0 n=12 | peak_rss head/mi: GM=1.135 (1.135-1.135) Σ14874767360.0/Σ13110288384.0 n=12
== bank-46618359250 grow64 ==  time head/mi: GM=1.237 (1.220-1.254) Σ186.0/Σ150.4 n=12 | head/base: GM=1.002 (0.988-1.016) Σ186.0/Σ185.6 n=12 | ctl/base: GM=1.004 (0.993-1.015) Σ186.3/Σ185.6 n=12 | base/mi: GM=1.234 (1.222-1.247) Σ185.6/Σ150.4 n=12 | user_ms head/mi: GM=1.265 (1.232-1.298) Σ4300.0/Σ3400.0 n=12 | kernel_ms head/mi: GM=1.208 (1.150-1.269) Σ1850.0/Σ1530.0 n=12 | faults head/mi: GM=1.159 (1.159-1.159) Σ465322.0/Σ401619.0 n=12 | peak_rss head/mi: GM=1.121 (1.121-1.121) Σ16386678784.0/Σ14619066368.0 n=12
== bank-46618359250 phase ==  time head/mi: GM=1.166 (1.147-1.185) Σ234.4/Σ201.0 n=12 | head/base: GM=1.002 (0.994-1.011) Σ234.4/Σ233.9 n=12 | ctl/base: GM=0.997 (0.982-1.013) Σ233.2/Σ233.9 n=12 | base/mi: GM=1.163 (1.144-1.183) Σ233.9/Σ201.0 n=12 | user_ms head/mi: GM=1.155 (1.132-1.177) Σ8000.0/Σ6930.0 n=12 | kernel_ms head/mi: GM=1.562 (1.360-1.795) Σ560.0/Σ360.0 n=12 | faults head/mi: GM=10.790 (10.773-10.808) Σ109264.0/Σ10126.0 n=12 | peak_rss head/mi: GM=0.568 (0.567-0.568) Σ3904335872.0/Σ6879256576.0 n=12

######## artifact bank-46612794317 ########
== bank-46612794317 growmix ==  time head/mi: GM=1.217 (1.208-1.226) Σ1112.7/Σ914.3 n=12 | head/base: GM=0.986 (0.980-0.992) Σ1112.7/Σ1128.7 n=12 | ctl/base: GM=0.999 (0.990-1.007) Σ1127.0/Σ1128.7 n=12 | base/mi: GM=1.234 (1.228-1.241) Σ1128.7/Σ914.3 n=12 | user_ms head/mi: GM=1.219 (1.180-1.259) Σ2060.0/Σ1690.0 n=12 | kernel_ms head/mi: GM=1.249 (1.171-1.331) Σ1110.0/Σ890.0 n=12 | faults head/mi: GM=1.796 (1.796-1.797) Σ139952.0/Σ77907.0 n=12 | peak_rss head/mi: GM=1.164 (1.164-1.164) Σ17027051520.0/Σ14625837056.0 n=12
== bank-46612794317 wild ==  time head/mi: GM=1.257 (1.239-1.276) Σ278.2/Σ221.2 n=12 | head/base: GM=0.974 (0.958-0.990) Σ278.2/Σ285.6 n=12 | ctl/base: GM=0.992 (0.977-1.007) Σ283.2/Σ285.6 n=12 | base/mi: GM=1.291 (1.279-1.302) Σ285.6/Σ221.2 n=12 | user_ms head/mi: GM=1.301 (1.254-1.350) Σ1990.0/Σ1530.0 n=12 | kernel_ms head/mi: GM=1.184 (0.997-1.407) Σ300.0/Σ250.0 n=12 | faults head/mi: GM=12.055 (12.041-12.068) Σ112445.0/Σ9328.0 n=12 | peak_rss head/mi: GM=0.268 (0.268-0.269) Σ1421213696.0/Σ5293608960.0 n=12
== bank-46612794317 regrow ==  time head/mi: GM=1.163 (1.143-1.184) Σ970.4/Σ834.3 n=12 | head/base: GM=1.006 (0.986-1.025) Σ970.4/Σ965.1 n=12 | ctl/base: GM=0.993 (0.975-1.011) Σ958.0/Σ965.1 n=12 | base/mi: GM=1.157 (1.136-1.177) Σ965.1/Σ834.3 n=12 | user_ms head/mi: GM=1.089 (1.047-1.132) Σ1340.0/Σ1230.0 n=12 | kernel_ms head/mi: GM=1.433 (1.312-1.565) Σ700.0/Σ490.0 n=12 | faults head/mi: GM=1.752 (1.752-1.752) Σ130250.0/Σ74349.0 n=12 | peak_rss head/mi: GM=1.164 (1.164-1.164) Σ8620179456.0/Σ7407185920.0 n=12
== bank-46612794317 grow1k ==  time head/mi: GM=1.148 (1.127-1.169) Σ665.5/Σ580.0 n=12 | head/base: GM=1.000 (0.994-1.006) Σ665.5/Σ665.5 n=12 | ctl/base: GM=1.001 (0.990-1.012) Σ666.0/Σ665.5 n=12 | base/mi: GM=1.148 (1.123-1.173) Σ665.5/Σ580.0 n=12 | user_ms head/mi: GM=0.813 (0.699-0.946) Σ320.0/Σ390.0 n=12 | kernel_ms head/mi: GM=1.367 (1.316-1.420) Σ970.0/Σ710.0 n=12 | faults head/mi: GM=2.921 (2.920-2.922) Σ96333.0/Σ32977.0 n=12 | peak_rss head/mi: GM=1.135 (1.135-1.135) Σ14874550272.0/Σ13109559296.0 n=12
== bank-46612794317 grow64 ==  time head/mi: GM=1.232 (1.220-1.244) Σ186.1/Σ151.1 n=12 | head/base: GM=1.011 (1.004-1.018) Σ186.1/Σ184.0 n=12 | ctl/base: GM=1.002 (0.996-1.009) Σ184.5/Σ184.0 n=12 | base/mi: GM=1.218 (1.205-1.231) Σ184.0/Σ151.1 n=12 | user_ms head/mi: GM=1.237 (1.207-1.269) Σ4330.0/Σ3500.0 n=12 | kernel_ms head/mi: GM=1.210 (1.140-1.283) Σ1800.0/Σ1490.0 n=12 | faults head/mi: GM=1.159 (1.159-1.159) Σ465344.0/Σ401612.0 n=12 | peak_rss head/mi: GM=1.121 (1.121-1.121) Σ16386629632.0/Σ14619365376.0 n=12
== bank-46612794317 phase ==  time head/mi: GM=1.158 (1.149-1.167) Σ227.9/Σ196.8 n=12 | head/base: GM=1.008 (1.003-1.014) Σ227.9/Σ226.0 n=12 | ctl/base: GM=0.997 (0.992-1.002) Σ225.2/Σ226.0 n=12 | base/mi: GM=1.148 (1.139-1.158) Σ226.0/Σ196.8 n=12 | user_ms head/mi: GM=1.151 (1.140-1.162) Σ7780.0/Σ6760.0 n=12 | kernel_ms head/mi: GM=1.581 (1.327-1.884) Σ520.0/Σ330.0 n=12 | faults head/mi: GM=10.799 (10.782-10.816) Σ109299.0/Σ10121.0 n=12 | peak_rss head/mi: GM=0.568 (0.568-0.568) Σ3904458752.0/Σ6879252480.0 n=12

######## artifact p308 ########
== p308 growmix ==  time head/mi: GM=1.267 (1.240-1.296) Σ1288.1/Σ1016.2 n=12 | head/base: GM=1.003 (0.986-1.020) Σ1288.1/Σ1283.7 n=12 | ctl/base: GM=1.006 (0.990-1.022) Σ1291.4/Σ1283.7 n=12 | base/mi: GM=1.263 (1.245-1.282) Σ1283.7/Σ1016.2 n=12 | user_ms head/mi: GM=1.258 (1.206-1.313) Σ2330.0/Σ1850.0 n=12 | kernel_ms head/mi: GM=1.332 (1.247-1.423) Σ1330.0/Σ1000.0 n=12 | faults head/mi: GM=1.796 (1.795-1.796) Σ139918.0/Σ77922.0 n=12 | peak_rss head/mi: GM=1.164 (1.164-1.164) Σ17027244032.0/Σ14625570816.0 n=12
== p308 wild ==  time head/mi: GM=1.249 (1.232-1.266) Σ290.4/Σ232.5 n=12 | head/base: GM=0.981 (0.966-0.997) Σ290.4/Σ295.9 n=12 | ctl/base: GM=1.007 (0.982-1.033) Σ298.1/Σ295.9 n=12 | base/mi: GM=1.273 (1.250-1.295) Σ295.9/Σ232.5 n=12 | user_ms head/mi: GM=1.300 (1.255-1.348) Σ2080.0/Σ1600.0 n=12 | kernel_ms head/mi: GM=1.107 (0.885-1.383) Σ330.0/Σ300.0 n=12 | faults head/mi: GM=12.044 (12.028-12.059) Σ112391.0/Σ9332.0 n=12 | peak_rss head/mi: GM=0.268 (0.268-0.269) Σ1421123584.0/Σ5293875200.0 n=12
== p308 regrow ==  time head/mi: GM=1.166 (1.138-1.195) Σ1099.6/Σ942.8 n=12 | head/base: GM=0.989 (0.963-1.016) Σ1099.6/Σ1112.3 n=12 | ctl/base: GM=0.983 (0.953-1.014) Σ1092.7/Σ1112.3 n=12 | base/mi: GM=1.179 (1.153-1.206) Σ1112.3/Σ942.8 n=12 | user_ms head/mi: GM=1.105 (1.041-1.174) Σ1530.0/Σ1380.0 n=12 | kernel_ms head/mi: GM=1.375 (1.238-1.526) Σ800.0/Σ580.0 n=12 | faults head/mi: GM=1.729 (1.728-1.729) Σ128546.0/Σ74355.0 n=12 | peak_rss head/mi: GM=1.164 (1.164-1.164) Σ8620126208.0/Σ7407104000.0 n=12
== p308 grow1k ==  time head/mi: GM=1.168 (1.113-1.225) Σ800.3/Σ684.0 n=12 | head/base: GM=0.981 (0.942-1.021) Σ800.3/Σ814.4 n=12 | ctl/base: GM=1.010 (0.972-1.049) Σ823.6/Σ814.4 n=12 | base/mi: GM=1.191 (1.161-1.222) Σ814.4/Σ684.0 n=12 | user_ms head/mi: GM=0.892 (0.743-1.071) Σ430.0/Σ480.0 n=12 | kernel_ms head/mi: GM=1.334 (1.268-1.403) Σ1150.0/Σ860.0 n=12 | faults head/mi: GM=2.823 (2.821-2.824) Σ93089.0/Σ32978.0 n=12 | peak_rss head/mi: GM=1.135 (1.135-1.135) Σ14874591232.0/Σ13109473280.0 n=12
== p308 grow64 ==  time head/mi: GM=1.200 (1.181-1.220) Σ194.7/Σ162.2 n=12 | head/base: GM=0.987 (0.973-1.001) Σ194.7/Σ197.4 n=12 | ctl/base: GM=1.005 (0.989-1.021) Σ198.3/Σ197.4 n=12 | base/mi: GM=1.217 (1.200-1.234) Σ197.4/Σ162.2 n=12 | user_ms head/mi: GM=1.200 (1.165-1.235) Σ4450.0/Σ3710.0 n=12 | kernel_ms head/mi: GM=1.233 (1.185-1.283) Σ2010.0/Σ1630.0 n=12 | faults head/mi: GM=1.151 (1.151-1.151) Σ462108.0/Σ401631.0 n=12 | peak_rss head/mi: GM=1.121 (1.121-1.121) Σ16386314240.0/Σ14619545600.0 n=12
== p308 phase ==  time head/mi: GM=1.153 (1.132-1.174) Σ234.0/Σ202.9 n=12 | head/base: GM=0.975 (0.956-0.995) Σ234.0/Σ240.0 n=12 | ctl/base: GM=1.002 (0.983-1.021) Σ240.5/Σ240.0 n=12 | base/mi: GM=1.183 (1.171-1.195) Σ240.0/Σ202.9 n=12 | user_ms head/mi: GM=1.151 (1.125-1.178) Σ7970.0/Σ6920.0 n=12 | kernel_ms head/mi: GM=1.409 (1.276-1.554) Σ550.0/Σ390.0 n=12 | faults head/mi: GM=10.720 (10.705-10.735) Σ108597.0/Σ10130.0 n=12 | peak_rss head/mi: GM=0.568 (0.568-0.568) Σ3906326528.0/Σ6879395840.0 n=12
== growmix ==
  macro over the five other rotations (excl. p367 primary; n=5): extraFaults=5169±1  Δuser=27.8±12.1ms  Δkernel=23.7±5.1ms  head/mi time GM=1.208 (mean of the five per-artifact GMs)
== wild ==
  macro over the five other rotations (excl. p367 primary; n=5): extraFaults=8591±2  Δuser=41.7±3.8ms  Δkernel=-2.2±12.8ms  head/mi time GM=1.239 (mean of the five per-artifact GMs)
== regrow ==
  macro over the five other rotations (excl. p367 primary; n=5): extraFaults=4629±63  Δuser=9.0±4.4ms  Δkernel=18.5±1.5ms  head/mi time GM=1.160 (mean of the five per-artifact GMs)
== grow1k ==
  macro over the five other rotations (excl. p367 primary; n=5): extraFaults=5225±120  Δuser=-7.5±3.5ms  Δkernel=23.3±2.9ms  head/mi time GM=1.127 (mean of the five per-artifact GMs)
== grow64 ==
  macro over the five other rotations (excl. p367 primary; n=5): extraFaults=5255±121  Δuser=70.8±5.7ms  Δkernel=25.3±4.4ms  head/mi time GM=1.221 (mean of the five per-artifact GMs)
== phase ==
  macro over the five other rotations (excl. p367 primary; n=5): extraFaults=8252±26  Δuser=78.8±19.4ms  Δkernel=11.3±10.2ms  head/mi time GM=1.142 (mean of the five per-artifact GMs)
```

COMPLETE current output of `node analyze_253E.mjs --report-summary` (exit status **0**):

```
rows=1728 scenarios=6 reps=12 files=6

== p367 growmix ==
  head/mi time GM=1.213 (1.194-1.232) n=12 [Σ1198.1/Σ987.9] | user_ms GM=1.205 (1.151-1.261) n=12 [Σ2180.0/Σ1810.0] | kernel_ms GM=1.289 (1.183-1.404) n=12 [Σ1250.0/Σ970.0] | faults GM=1.796 (1.796-1.797) n=12 [Σ139935.0/Σ77906.0] | head/base time GM=0.986 (0.972-1.001) [Σ1198.1/Σ1214.5] | ctl/base time GM=0.997 (0.981-1.014) [Σ1211.1/Σ1214.5]

== p367 wild ==
  head/mi time GM=1.248 (1.219-1.279) n=12 [Σ286.5/Σ229.5] | user_ms GM=1.319 (1.267-1.373) n=12 [Σ2070.0/Σ1570.0] | kernel_ms GM=1.070 (0.889-1.287) n=12 [Σ320.0/Σ300.0] | faults GM=12.052 (12.029-12.075) n=12 [Σ112417.0/Σ9328.0] | head/base time GM=0.995 (0.972-1.018) [Σ286.5/Σ287.9] | ctl/base time GM=1.009 (0.992-1.026) [Σ290.5/Σ287.9]

== p367 regrow ==
  head/mi time GM=1.135 (1.108-1.163) n=12 [Σ1018.0/Σ896.3] | user_ms GM=1.028 (0.940-1.124) n=12 [Σ1370.0/Σ1330.0] | kernel_ms GM=1.436 (1.267-1.627) n=12 [Σ770.0/Σ540.0] | faults GM=1.752 (1.751-1.752) n=12 [Σ130222.0/Σ74340.0] | head/base time GM=0.982 (0.954-1.010) [Σ1018.0/Σ1037.8] | ctl/base time GM=0.980 (0.960-1.002) [Σ1016.6/Σ1037.8]

== p367 grow1k ==
  head/mi time GM=1.156 (1.134-1.178) n=12 [Σ749.8/Σ648.8] | user_ms GM=0.814 (0.685-0.967) n=12 [Σ370.0/Σ450.0] | kernel_ms GM=1.312 (1.215-1.415) n=12 [Σ1100.0/Σ840.0] | faults GM=2.920 (2.919-2.921) n=12 [Σ96314.0/Σ32981.0] | head/base time GM=0.994 (0.983-1.005) [Σ749.8/Σ754.6] | ctl/base time GM=0.995 (0.980-1.011) [Σ751.1/Σ754.6]

== p367 grow64 ==
  head/mi time GM=1.246 (1.224-1.268) n=12 [Σ194.7/Σ156.3] | user_ms GM=1.270 (1.233-1.307) n=12 [Σ4510.0/Σ3550.0] | kernel_ms GM=1.193 (1.137-1.252) n=12 [Σ1910.0/Σ1600.0] | faults GM=1.159 (1.159-1.159) n=12 [Σ465317.0/Σ401612.0] | head/base time GM=1.020 (0.999-1.041) [Σ194.7/Σ190.9] | ctl/base time GM=1.006 (0.992-1.020) [Σ192.0/Σ190.9]

== p367 phase ==
  head/mi time GM=1.193 (1.145-1.244) n=12 [Σ236.6/Σ198.0] | user_ms GM=1.185 (1.131-1.240) n=12 [Σ8070.0/Σ6800.0] | kernel_ms GM=1.487 (1.311-1.687) n=12 [Σ550.0/Σ370.0] | faults GM=10.790 (10.776-10.804) n=12 [Σ109272.0/Σ10127.0] | head/base time GM=1.023 (0.980-1.069) [Σ236.6/Σ230.9] | ctl/base time GM=1.002 (0.983-1.020) [Σ231.3/Σ230.9]

== g1-bank-46623409736 growmix ==
  head/mi time GM=1.130 (1.121-1.138) n=12 [Σ1250.9/Σ1107.3] | user_ms GM=1.065 (1.018-1.115) n=12 [Σ1600.0/Σ1500.0] | kernel_ms GM=1.218 (1.183-1.253) n=12 [Σ1960.0/Σ1610.0] | faults GM=1.796 (1.796-1.796) n=12 [Σ139936.0/Σ77909.0] | head/base time GM=0.963 (0.956-0.971) [Σ1250.9/Σ1298.5] | ctl/base time GM=1.003 (0.992-1.015) [Σ1302.9/Σ1298.5]

== g1-bank-46623409736 wild ==
  head/mi time GM=1.094 (1.061-1.128) n=12 [Σ229.7/Σ210.1] | user_ms GM=1.410 (1.334-1.491) n=12 [Σ1620.0/Σ1150.0] | kernel_ms GM=0.447 (0.415-0.482) n=12 [Σ240.0/Σ540.0] | faults GM=12.052 (12.041-12.064) n=12 [Σ112413.0/Σ9327.0] | head/base time GM=1.017 (0.981-1.055) [Σ229.7/Σ226.0] | ctl/base time GM=0.996 (0.964-1.030) [Σ225.1/Σ226.0]

== g1-bank-46623409736 regrow ==
  head/mi time GM=1.116 (1.098-1.134) n=12 [Σ1017.1/Σ911.9] | user_ms GM=1.015 (0.955-1.079) n=12 [Σ1060.0/Σ1040.0] | kernel_ms GM=1.293 (1.208-1.384) n=12 [Σ1060.0/Σ820.0] | faults GM=1.751 (1.751-1.752) n=12 [Σ130225.0/Σ74352.0] | head/base time GM=1.002 (0.982-1.023) [Σ1017.1/Σ1014.9] | ctl/base time GM=1.004 (0.982-1.026) [Σ1018.6/Σ1014.9]

== g1-bank-46623409736 grow1k ==
  head/mi time GM=1.055 (1.032-1.078) n=12 [Σ1150.6/Σ1091.5] | user_ms GM=0.916 (0.827-1.015) n=12 [Σ650.0/Σ710.0] | kernel_ms GM=1.159 (1.083-1.241) n=12 [Σ1690.0/Σ1460.0] | faults GM=2.921 (2.920-2.922) n=12 [Σ96311.0/Σ32970.0] | head/base time GM=1.003 (0.995-1.010) [Σ1150.6/Σ1147.5] | ctl/base time GM=0.998 (0.990-1.005) [Σ1144.9/Σ1147.5]

== g1-bank-46623409736 grow64 ==
  head/mi time GM=1.210 (1.185-1.236) n=12 [Σ204.7/Σ169.2] | user_ms GM=1.261 (1.233-1.291) n=12 [Σ4390.0/Σ3480.0] | kernel_ms GM=1.126 (1.071-1.184) n=12 [Σ2360.0/Σ2100.0] | faults GM=1.159 (1.159-1.159) n=12 [Σ465326.0/Σ401610.0] | head/base time GM=1.005 (0.992-1.017) [Σ204.7/Σ203.7] | ctl/base time GM=1.003 (0.996-1.010) [Σ204.3/Σ203.7]

== g1-bank-46623409736 phase ==
  head/mi time GM=1.070 (1.044-1.096) n=12 [Σ171.0/Σ159.8] | user_ms GM=1.105 (1.067-1.145) n=12 [Σ5580.0/Σ5050.0] | kernel_ms GM=0.883 (0.814-0.957) n=12 [Σ590.0/Σ670.0] | faults GM=10.792 (10.775-10.808) n=12 [Σ109276.0/Σ10126.0] | head/base time GM=1.009 (0.993-1.026) [Σ171.0/Σ169.3] | ctl/base time GM=1.011 (0.996-1.027) [Σ171.3/Σ169.3]

== g1-bank-46619508718 growmix ==
  head/mi time GM=1.214 (1.191-1.238) n=12 [Σ1169.7/Σ963.3] | user_ms GM=1.234 (1.186-1.283) n=12 [Σ2170.0/Σ1760.0] | kernel_ms GM=1.233 (1.180-1.289) n=12 [Σ1170.0/Σ950.0] | faults GM=1.796 (1.796-1.796) n=12 [Σ139941.0/Σ77911.0] | head/base time GM=0.978 (0.960-0.997) [Σ1169.7/Σ1195.7] | ctl/base time GM=0.996 (0.978-1.015) [Σ1190.6/Σ1195.7]

== g1-bank-46619508718 wild ==
  head/mi time GM=1.274 (1.261-1.286) n=12 [Σ295.5/Σ232.0] | user_ms GM=1.323 (1.287-1.361) n=12 [Σ2130.0/Σ1610.0] | kernel_ms GM=1.225 (1.071-1.401) n=12 [Σ320.0/Σ260.0] | faults GM=12.057 (12.037-12.077) n=12 [Σ112416.0/Σ9324.0] | head/base time GM=1.016 (1.005-1.027) [Σ295.5/Σ290.8] | ctl/base time GM=1.008 (0.994-1.022) [Σ293.2/Σ290.8]

== g1-bank-46619508718 regrow ==
  head/mi time GM=1.173 (1.157-1.189) n=12 [Σ1049.1/Σ894.3] | user_ms GM=1.078 (1.011-1.150) n=12 [Σ1490.0/Σ1380.0] | kernel_ms GM=1.500 (1.322-1.703) n=12 [Σ730.0/Σ490.0] | faults GM=1.752 (1.751-1.752) n=12 [Σ130223.0/Σ74340.0] | head/base time GM=1.025 (1.005-1.046) [Σ1049.1/Σ1023.0] | ctl/base time GM=1.007 (0.988-1.027) [Σ1030.7/Σ1023.0]

== g1-bank-46619508718 grow1k ==
  head/mi time GM=1.115 (1.093-1.137) n=12 [Σ693.6/Σ622.5] | user_ms GM=0.674 (0.573-0.792) n=12 [Σ300.0/Σ440.0] | kernel_ms GM=1.396 (1.305-1.492) n=12 [Σ1060.0/Σ760.0] | faults GM=2.921 (2.920-2.922) n=12 [Σ96312.0/Σ32976.0] | head/base time GM=1.003 (0.990-1.017) [Σ693.6/Σ691.3] | ctl/base time GM=1.002 (0.989-1.016) [Σ692.8/Σ691.3]

== g1-bank-46619508718 grow64 ==
  head/mi time GM=1.225 (1.211-1.239) n=12 [Σ187.1/Σ152.7] | user_ms GM=1.252 (1.226-1.279) n=12 [Σ4320.0/Σ3450.0] | kernel_ms GM=1.156 (1.106-1.208) n=12 [Σ1850.0/Σ1600.0] | faults GM=1.159 (1.159-1.159) n=12 [Σ465323.0/Σ401626.0] | head/base time GM=1.008 (1.001-1.015) [Σ187.1/Σ185.6] | ctl/base time GM=1.003 (0.999-1.007) [Σ186.1/Σ185.6]

== g1-bank-46619508718 phase ==
  head/mi time GM=1.161 (1.138-1.185) n=12 [Σ236.8/Σ203.9] | user_ms GM=1.151 (1.122-1.180) n=12 [Σ8080.0/Σ7020.0] | kernel_ms GM=1.619 (1.420-1.847) n=12 [Σ550.0/Σ340.0] | faults GM=10.804 (10.792-10.817) n=12 [Σ109274.0/Σ10114.0] | head/base time GM=1.008 (0.993-1.023) [Σ236.8/Σ234.9] | ctl/base time GM=0.991 (0.979-1.002) [Σ232.6/Σ234.9]

== g1-bank-46618359250 growmix ==
  head/mi time GM=1.212 (1.192-1.232) n=12 [Σ1154.1/Σ952.1] | user_ms GM=1.171 (1.110-1.235) n=12 [Σ2120.0/Σ1810.0] | kernel_ms GM=1.353 (1.265-1.448) n=12 [Σ1150.0/Σ850.0] | faults GM=1.796 (1.796-1.796) n=12 [Σ139932.0/Σ77906.0] | head/base time GM=0.979 (0.969-0.990) [Σ1154.1/Σ1178.2] | ctl/base time GM=1.006 (0.997-1.015) [Σ1185.1/Σ1178.2]

== g1-bank-46618359250 wild ==
  head/mi time GM=1.324 (1.309-1.339) n=12 [Σ294.2/Σ222.3] | user_ms GM=1.372 (1.318-1.429) n=12 [Σ2100.0/Σ1530.0] | kernel_ms GM=1.096 (0.888-1.352) n=12 [Σ320.0/Σ290.0] | faults GM=12.047 (12.030-12.063) n=12 [Σ112420.0/Σ9332.0] | head/base time GM=0.996 (0.957-1.036) [Σ294.2/Σ296.0] | ctl/base time GM=0.983 (0.939-1.028) [Σ290.4/Σ296.0]

== g1-bank-46618359250 regrow ==
  head/mi time GM=1.183 (1.168-1.199) n=12 [Σ1051.5/Σ888.9] | user_ms GM=1.111 (1.085-1.138) n=12 [Σ1500.0/Σ1350.0] | kernel_ms GM=1.417 (1.279-1.570) n=12 [Σ700.0/Σ500.0] | faults GM=1.751 (1.751-1.752) n=12 [Σ130222.0/Σ74351.0] | head/base time GM=1.014 (1.004-1.025) [Σ1051.5/Σ1036.6] | ctl/base time GM=0.999 (0.987-1.012) [Σ1035.9/Σ1036.6]

== g1-bank-46618359250 grow1k ==
  head/mi time GM=1.151 (1.123-1.180) n=12 [Σ688.0/Σ597.6] | user_ms GM=0.698 (0.597-0.816) n=12 [Σ300.0/Σ430.0] | kernel_ms GM=1.446 (1.325-1.577) n=12 [Σ1040.0/Σ720.0] | faults GM=2.920 (2.919-2.921) n=12 [Σ96317.0/Σ32984.0] | head/base time GM=1.011 (0.989-1.033) [Σ688.0/Σ680.3] | ctl/base time GM=1.002 (0.993-1.012) [Σ681.9/Σ680.3]

== g1-bank-46618359250 grow64 ==
  head/mi time GM=1.237 (1.220-1.254) n=12 [Σ186.0/Σ150.4] | user_ms GM=1.265 (1.232-1.298) n=12 [Σ4300.0/Σ3400.0] | kernel_ms GM=1.208 (1.150-1.269) n=12 [Σ1850.0/Σ1530.0] | faults GM=1.159 (1.159-1.159) n=12 [Σ465322.0/Σ401619.0] | head/base time GM=1.002 (0.988-1.016) [Σ186.0/Σ185.6] | ctl/base time GM=1.004 (0.993-1.015) [Σ186.3/Σ185.6]

== g1-bank-46618359250 phase ==
  head/mi time GM=1.166 (1.147-1.185) n=12 [Σ234.4/Σ201.0] | user_ms GM=1.155 (1.132-1.177) n=12 [Σ8000.0/Σ6930.0] | kernel_ms GM=1.562 (1.360-1.795) n=12 [Σ560.0/Σ360.0] | faults GM=10.790 (10.773-10.808) n=12 [Σ109264.0/Σ10126.0] | head/base time GM=1.002 (0.994-1.011) [Σ234.4/Σ233.9] | ctl/base time GM=0.997 (0.982-1.013) [Σ233.2/Σ233.9]

== g1-bank-46612794317 growmix ==
  head/mi time GM=1.217 (1.208-1.226) n=12 [Σ1112.7/Σ914.3] | user_ms GM=1.219 (1.180-1.259) n=12 [Σ2060.0/Σ1690.0] | kernel_ms GM=1.249 (1.171-1.331) n=12 [Σ1110.0/Σ890.0] | faults GM=1.796 (1.796-1.797) n=12 [Σ139952.0/Σ77907.0] | head/base time GM=0.986 (0.980-0.992) [Σ1112.7/Σ1128.7] | ctl/base time GM=0.999 (0.990-1.007) [Σ1127.0/Σ1128.7]

== g1-bank-46612794317 wild ==
  head/mi time GM=1.257 (1.239-1.276) n=12 [Σ278.2/Σ221.2] | user_ms GM=1.301 (1.254-1.350) n=12 [Σ1990.0/Σ1530.0] | kernel_ms GM=1.184 (0.997-1.407) n=12 [Σ300.0/Σ250.0] | faults GM=12.055 (12.041-12.068) n=12 [Σ112445.0/Σ9328.0] | head/base time GM=0.974 (0.958-0.990) [Σ278.2/Σ285.6] | ctl/base time GM=0.992 (0.977-1.007) [Σ283.2/Σ285.6]

== g1-bank-46612794317 regrow ==
  head/mi time GM=1.163 (1.143-1.184) n=12 [Σ970.4/Σ834.3] | user_ms GM=1.089 (1.047-1.132) n=12 [Σ1340.0/Σ1230.0] | kernel_ms GM=1.433 (1.312-1.565) n=12 [Σ700.0/Σ490.0] | faults GM=1.752 (1.752-1.752) n=12 [Σ130250.0/Σ74349.0] | head/base time GM=1.006 (0.986-1.025) [Σ970.4/Σ965.1] | ctl/base time GM=0.993 (0.975-1.011) [Σ958.0/Σ965.1]

== g1-bank-46612794317 grow1k ==
  head/mi time GM=1.148 (1.127-1.169) n=12 [Σ665.5/Σ580.0] | user_ms GM=0.813 (0.699-0.946) n=12 [Σ320.0/Σ390.0] | kernel_ms GM=1.367 (1.316-1.420) n=12 [Σ970.0/Σ710.0] | faults GM=2.921 (2.920-2.922) n=12 [Σ96333.0/Σ32977.0] | head/base time GM=1.000 (0.994-1.006) [Σ665.5/Σ665.5] | ctl/base time GM=1.001 (0.990-1.012) [Σ666.0/Σ665.5]

== g1-bank-46612794317 grow64 ==
  head/mi time GM=1.232 (1.220-1.244) n=12 [Σ186.1/Σ151.1] | user_ms GM=1.237 (1.207-1.269) n=12 [Σ4330.0/Σ3500.0] | kernel_ms GM=1.210 (1.140-1.283) n=12 [Σ1800.0/Σ1490.0] | faults GM=1.159 (1.159-1.159) n=12 [Σ465344.0/Σ401612.0] | head/base time GM=1.011 (1.004-1.018) [Σ186.1/Σ184.0] | ctl/base time GM=1.002 (0.996-1.009) [Σ184.5/Σ184.0]

== g1-bank-46612794317 phase ==
  head/mi time GM=1.158 (1.149-1.167) n=12 [Σ227.9/Σ196.8] | user_ms GM=1.151 (1.140-1.162) n=12 [Σ7780.0/Σ6760.0] | kernel_ms GM=1.581 (1.327-1.884) n=12 [Σ520.0/Σ330.0] | faults GM=10.799 (10.782-10.816) n=12 [Σ109299.0/Σ10121.0] | head/base time GM=1.008 (1.003-1.014) [Σ227.9/Σ226.0] | ctl/base time GM=0.997 (0.992-1.002) [Σ225.2/Σ226.0]

== p308 growmix ==
  head/mi time GM=1.267 (1.240-1.296) n=12 [Σ1288.1/Σ1016.2] | user_ms GM=1.258 (1.206-1.313) n=12 [Σ2330.0/Σ1850.0] | kernel_ms GM=1.332 (1.247-1.423) n=12 [Σ1330.0/Σ1000.0] | faults GM=1.796 (1.795-1.796) n=12 [Σ139918.0/Σ77922.0] | head/base time GM=1.003 (0.986-1.020) [Σ1288.1/Σ1283.7] | ctl/base time GM=1.006 (0.990-1.022) [Σ1291.4/Σ1283.7]

== p308 wild ==
  head/mi time GM=1.249 (1.232-1.266) n=12 [Σ290.4/Σ232.5] | user_ms GM=1.300 (1.255-1.348) n=12 [Σ2080.0/Σ1600.0] | kernel_ms GM=1.107 (0.885-1.383) n=12 [Σ330.0/Σ300.0] | faults GM=12.044 (12.028-12.059) n=12 [Σ112391.0/Σ9332.0] | head/base time GM=0.981 (0.966-0.997) [Σ290.4/Σ295.9] | ctl/base time GM=1.007 (0.982-1.033) [Σ298.1/Σ295.9]

== p308 regrow ==
  head/mi time GM=1.166 (1.138-1.195) n=12 [Σ1099.6/Σ942.8] | user_ms GM=1.105 (1.041-1.174) n=12 [Σ1530.0/Σ1380.0] | kernel_ms GM=1.375 (1.238-1.526) n=12 [Σ800.0/Σ580.0] | faults GM=1.729 (1.728-1.729) n=12 [Σ128546.0/Σ74355.0] | head/base time GM=0.989 (0.963-1.016) [Σ1099.6/Σ1112.3] | ctl/base time GM=0.983 (0.953-1.014) [Σ1092.7/Σ1112.3]

== p308 grow1k ==
  head/mi time GM=1.168 (1.113-1.225) n=12 [Σ800.3/Σ684.0] | user_ms GM=0.892 (0.743-1.071) n=12 [Σ430.0/Σ480.0] | kernel_ms GM=1.334 (1.268-1.403) n=12 [Σ1150.0/Σ860.0] | faults GM=2.823 (2.821-2.824) n=12 [Σ93089.0/Σ32978.0] | head/base time GM=0.981 (0.942-1.021) [Σ800.3/Σ814.4] | ctl/base time GM=1.010 (0.972-1.049) [Σ823.6/Σ814.4]

== p308 grow64 ==
  head/mi time GM=1.200 (1.181-1.220) n=12 [Σ194.7/Σ162.2] | user_ms GM=1.200 (1.165-1.235) n=12 [Σ4450.0/Σ3710.0] | kernel_ms GM=1.233 (1.185-1.283) n=12 [Σ2010.0/Σ1630.0] | faults GM=1.151 (1.151-1.151) n=12 [Σ462108.0/Σ401631.0] | head/base time GM=0.987 (0.973-1.001) [Σ194.7/Σ197.4] | ctl/base time GM=1.005 (0.989-1.021) [Σ198.3/Σ197.4]

== p308 phase ==
  head/mi time GM=1.153 (1.132-1.174) n=12 [Σ234.0/Σ202.9] | user_ms GM=1.151 (1.125-1.178) n=12 [Σ7970.0/Σ6920.0] | kernel_ms GM=1.409 (1.276-1.554) n=12 [Σ550.0/Σ390.0] | faults GM=10.720 (10.705-10.735) n=12 [Σ108597.0/Σ10130.0] | head/base time GM=0.975 (0.956-0.995) [Σ234.0/Σ240.0] | ctl/base time GM=1.002 (0.983-1.021) [Σ240.5/Σ240.0]
```

Direct raw-sum verification (one-line Node read of `_artifacts/p367/raw.jsonl`, rerun this round,
exit 0): phase user Σhead=8070/Σmi=6800; phase kernel Σhead=550/Σmi=370 (the 12 actual head
kernel_ms values are 40,50,60,50,40,50,40,40,40,40,60,40 — Σ550; a reviewer's "40+10×30+20 = 360"
reconstruction is contradicted by the raw rows and NOT adopted); phase faults Σhead=109272/Σmi=10127;
wild user Σ2070/Σ1570; wild kernel Σ320/Σ300; wild faults Σ112417/Σ9328. These match the
`--report-summary` Σ lines exactly (e.g. p367 phase head/mi kernel_ms GM=1.487 [Σ550.0/Σ370.0]).
Both helpers abort nonzero naming the offending artifact/scenario/key on a duplicate composite key
(artifact|scenario|rep|label|arm), a missing scenario, a missing arm, or any pair count ≠ 12
(including zero); these are report data-generation helpers, not tests — no test suite was run.

Default inputs, in order: `_artifacts/p367/raw.jsonl`, `_artifacts/g1-bank-46623409736/raw.jsonl`,
`_artifacts/g1-bank-46619508718/raw.jsonl`, `_artifacts/g1-bank-46618359250/raw.jsonl`,
`_artifacts/g1-bank-46612794317/raw.jsonl`, `_artifacts/p308/raw.jsonl` (paths relative to
`docs/research`; equivalent explicit paths may be passed as arguments to either script).
`analyze_253E.mjs` prints per-artifact arm means + paired ratios + per-artifact fault-cost
arithmetic.
