# P592 (#472) Free-Side Candidate Negative Report

Status: NEGATIVE — both archived #472/#592 free-side candidates are rejected as
measured-value plays. Everything below is **counterfactual codegen estimation**
from already-published Callgrind counters; **no measurement was performed**,
**no bench slots were spent**, and nothing here is a wall-clock claim.

## Provenance and isolation

* Inputs are committed, published documents only:
  `docs/perf/P590_PRODUCTION_CALLGRIND_PROFILE_RESULTS.md` (Callgrind call
  counts, scale 0.125, sefer arms), `docs/perf/p496/P496_ROUTE_OUTCOMES.md`
  (scale-1 `free_count` per scenario), and the committed P592 raw-profile
  archive `docs/perf/p592_callgrind/results/p592-callgrind-49661249197-49662576270.tar.gz`
  with its manifest `docs/perf/p592_callgrind/results/manifest.sha256.json`
  (raw `cg-*.out` callgrind profiles of both runs; the scale-1 growmix free
  count 1,460,193 is `Run::free` calls-in in run `49662576270`, published as
  such in `docs/perf/P592_CALLGRIND_CACHESIM_RESULTS.md`). Only the raw
  profile member names `cg-growmix-1-sefer.out` / `cg-grow64-1-sefer.out` are
  cited; no other archive members are named or used.
* Scale-1 call counts were verified in this session against the **raw
  Callgrind profiles of run `49662576270` as archived in that committed
  package** (members `cg-growmix-1-sefer.out`, `cg-grow64-1-sefer.out`;
  member listing verified this session with the Python standard-library
  `tarfile` module, since no `tar -tzf`-capable tool was available in this
  environment):
  every incoming call edge into `free_magazine_full_fast` and
  `flush_class_internal` was parsed from the raw `cfn=`/`calls=` records with
  the callgrind fn-id compression rule honoured. The earlier statement that
  this evidence was "present only in the run archive, not published under
  docs/perf" is superseded: the raw profiles are now committed in the
  `docs/perf/p592_callgrind` package.
* The two candidate patches are archived verbatim under
  `docs/perf/p592/candidates/` (byte-for-byte copies; SHA-256 pinned in the
  generated tables and the manifest). Their historical verification was
  `cargo check`/`cargo clippy` only, at authoring time in the p592 worktree;
  that verification is **unverified** here (no cargo commands were run for this
  package) and carries no correctness or performance weight.
* Safe isolation preserved: this package is documentation-only (markdown, one
  CSV, one manifest, one generator script). No allocator source is modified, no
  callgrind package files touched; the non-package files edited are
  `OPEN_ITEMS.md` (card 160: the #483 update plus the card-160 caller-edge
  correction consolidated there), `P597_FREE_DIRECT_DESIGN.md` (fact 5 of the
  fact table plus the closing fact-table note), and the test-classification
  inventories `TEST_TARGET_CLASSIFICATION_20261115.md` and
  `docs/test_target_classification_20261115.csv` (classification refresh);
  no git writes.

## Mechanisms

* **Candidate 1 (`1-recycled-prefix`)** — in `flush_class_internal`, the local
  recycled-base record `[*mut u8; 16]` is unconditionally zero-initialized
  (a 16 × 8-byte = 128-byte store chain) on every call, but only the
  `recycled_n`-prefix is ever read. The patch makes it a
  `[MaybeUninit<*mut u8>; 16]` prefix-initialized record, eliminating the dead
  zeroing stores. Model: **~9 Ir saved per generic `flush_class_internal`
  call** (codegen estimate for the removed unconditional stores).
* **Candidate 2 (`2-fullfast-redundant-count`)** — in the
  `free_magazine_full_fast` tail, the `cnt == TCACHE_CAP` conjunct is
  redundant: both call sites already gate on `cnt >= FREE_PARK_CAP[c]`, the
  magazine holds `count <= TCACHE_CAP`, and the retained
  `FREE_PARK_CAP[c] == TCACHE_CAP` conjunct forces `cnt == TCACHE_CAP` exactly
  when it holds. Removing it saves **at most 1 Ir per full-magazine fast-tail
  event** (one always-true compare+branch). The scale-0.125 Callgrind profile
  shows `free_magazine_full_fast` is called essentially once per
  `flush_class_internal` (22,478 vs 22,504 growmix; 261,110 vs 261,111
  grow64), i.e. this conjunct evaluated on virtually every flush call.

## Corrected estimate using the published P590 counters (scale 0.125, sefer arms)

The estimates below use the **P590 published counters** as both numerator
drivers and denominators: the denominator for the per-free column is the same
profile's `Run::free` call count (growmix 182,510; grow64 2,097,152), and the
denominator for the percentage column is the same profile's program-total Ir.
These are per-scenario Ir shares under Callgrind instrumentation, not
wall-clock or any-machine percentages.

## Verdict vs. the ~6 Ir/free target

The aspirational target for a free-side change of this class is roughly
**6 Ir per free**. Both candidates fall far short:

* Candidate 1: 202,536 / 182,510 = 1.1097 (growmix) and 2,349,999 / 2,097,152
  = 1.1206 (grow64) Ir per `Run::free` — as a fraction of the ~6 Ir/free goal
  that is 1.1097/6 ≈ 0.185 (18.5%, numerator 1.1097 Ir/free, denominator 6
  Ir/free goal) and 1.1206/6 ≈ 0.187 (18.7%, numerator 1.1206, denominator 6).
* Candidate 2: 22,478 / 182,510 = 0.1232 (growmix) and 261,110 / 2,097,152 =
  0.1246 (grow64; 4-decimal CEILING of the exact ratio 0.124507 — a display
  rounded down to 0.1245 is a truncation, not a valid bound) Ir per free —
  0.1232/6 ≈ 0.021 (2.1%) and 0.1246/6 ≈ 0.021 (2.1%) of the goal, an upper
  bound (the removed conjunct was always true in the profiled path).

The gap cannot be closed by re-deriving the arithmetic: even taken together
the two candidates save under 1.3 Ir per free at scale 0.125. The conclusion
is negative regardless of small errors in the per-call Ir models (the models
would have to be off by ~5× for candidate 1 to reach the target).

## Discrepancy vs the supplied REPORT.md estimates — corrected (prior text misread the REPORT)

An earlier version of this section claimed the supplied REPORT stated C1
savings of roughly 0.28 Ir/free (growmix) and 0.125 Ir/free (grow64). That
was a **misread of the REPORT**: 0.125 Ir/free is the REPORT's **candidate 2**
grow64 figure, not candidate 1's, and the REPORT's growmix C1 figure is
~1.12 Ir/free. Of the scale-1 figures below, only the **C1** numbers are
REPORT-stated; they were subsequently verified against raw run annotations
exactly as given (those annotations are preparation-time artifacts and are
NOT committed). The **C2 grow64** figure below is this package's own
correction of the REPORT's
incomplete 2,095,845 subset
(the enclosing-function NAME `dealloc_fast` comes from the NOT-committed
annotations and is not derivable from committed data, but the edge
NUMBERS themselves are derivable from the committed raw profile
`p592-49662576270/cg-grow64-1-sefer.out`),
not a REPORT number, and the **C2 growmix** figure is the sum of the three
incoming edges recorded in the raw profile member `p592-49662576270/
cg-growmix-1-sefer.out` of the committed archive
`docs/perf/p592_callgrind/results/p592-callgrind-49661249197-49662576270.tar.gz`
(which coincides with the calls-in total published in
`docs/perf/P592_CALLGRIND_CACHESIM_RESULTS.md`) —
the REPORT stated no growmix C2 figure at all:

* C1 growmix: 181,872 calls × 9 = 1,636,848 Ir; 1,636,848 / 1,460,193 frees
  ≈ **1.121 Ir/free**.
* C1 grow64: 546 calls × 9 = 4,914 Ir; 4,914 / 16,777,216 frees ≈
  **0.000293 Ir/free**.
* C2 grow64: the full incoming-edge sum is 2,096,088 calls: the edge record
  at annotation lines 1874–1875 of `incl-grow64-1-sefer.txt` (2,095,845
  calls, enclosing function `dealloc_fast`, itself reached from the
  `a_dealloc` dispatch path) plus a second, distinct incoming edge of 243
  calls at annotation lines 1985–1986 from the enclosing function
  `lane_bank_chance`. Both edges are also read directly from the RAW profile
  member `p592-49662576270/cg-grow64-1-sefer.out` of the committed archive:
  2,095,845 calls (caller `fn=(1692) a_dealloc`, edge line 15285,
  `cfn=(1712)`/`calls=2095845` at raw lines 15287–15288) and 243 calls (caller
  `fn=(1704) lane_bank_chance`, edge line 12845, `cfn=(1712)`/`calls=243` at
  raw lines 12847–12848); the annotation `incl-grow64-1-sefer.txt` is NOT
  committed (preparation-time artifact only), the committed raw profile is the
  authority. ≤2,096,088 / 16,777,216 frees = 0.12493658…, i.e.
  **≤0.124937 Ir/free** (exact fraction 2096088/16777216, rounded UP at six
  decimals; a display rounded down to 0.124936 is a truncation, not a valid
  bound).
* C2 growmix: the full incoming-edge sum for `free_magazine_full_fast`
  (growmix-1-sefer, run 49662576270) is **162,183 = 575 + 143,367 + 18,241**,
  all three edges read from the RAW profile member `p592-49662576270/
  cg-growmix-1-sefer.out` of the committed archive
  `docs/perf/p592_callgrind/results/p592-callgrind-49661249197-49662576270.tar.gz`:
  **575** calls (raw edge at lines 16249–16250, `cfn=(1742)`; raw enclosing
  frame `a_dealloc`; the uncommitted annotation `incl-growmix-1-sefer.txt`
  shows the same edge at lines 1677–1678 inside `dealloc_fast`, whose
  definition is at annotation line 1629 — the annotation is NOT committed,
  so this annotation-derived statement is not derivable from committed
  data) +
  **143,367** calls (raw edge at lines 13129–13130; the raw profile records
  it under the `fn=(1718) lane_bank_chance` outline copy at raw line 13086 —
  the raw profile shows the chain a_dealloc → lane_second_chance →
  lane_bank_chance → free_magazine_full_fast; `lane_second_accept` appears
  only in the uncommitted annotation `incl-growmix-1-sefer.txt` lines
  1788–1789, not derivable from committed data) +
  **18,241** calls (raw edge at lines 13174–13175, caller
  `dealloc_fast::lane_second_chance`, `cfn=(1742)`; this edge is ABSENT from
  the uncommitted annotation, omitted by callgrind_annotate's inclusion
  threshold — the annotation is NOT committed) =
  **162,183**.
  The directly-accounted partial sum per the uncommitted annotation
  (annotation not committed) is only **143,942 = 575 + 143,367**
  (the `lane_second_chance` edge is raw-profile-only); 143,942 is a partial
  bound, NOT the total. ≤162,183 / 1,460,193
  frees ≈ **≤0.111070 Ir/free** (ceiling at 6 decimals of the exact ratio
  162,183/1,460,193 = 0.11106956…; the 143,942 bound over the
  annotation-derived subset (annotation not committed)
  = 143,942/1,460,193 = 0.09857737… (truncated downward; valid as a lower
  partial bound over the annotation-derived subset)).

### The supplied (not committed) REPORT — exact contents and reproduction

The REPORT referenced by this package is a **supplied candidate-estimates
document, not a committed artifact** (it is not under docs/perf and is not
regenerated by any script here). Its exact figures, by its own text: C1
growmix "181,872 calls × 9 Ir = 1,636,848 Ir total; 1,636,848 / 1,460,193
frees ≈ 1.12 Ir/free"; C1 grow64 "546 calls × 9 Ir = 4,914 Ir total; 4,914 /
16,777,216 frees ≈ 0.00029 Ir/free"; C2 grow64 "at the known CI grow64 edge
count of 2,095,845 `free_magazine_full_fast` entries, the gross saving is ≲
2.1M Ir (~0.125 Ir/free)". Its derivation is reproducible from the committed
P592 archive alone: read the incoming call edges of
`flush_class_internal`/`free_magazine_full_fast` from the raw
`cg-{growmix,grow64}-1-sefer.out` members of
`docs/perf/p592_callgrind/results/p592-callgrind-49661249197-49662576270.tar.gz`
(run `49662576270`, cache+branch sim), apply the ~9 Ir/call (C1) and ≤1 Ir/event
(C2) codegen models, and divide by the scale-1 free counts 1,460,193 (growmix)
and 16,777,216 (grow64). Its C2 grow64 numerator used the 2,095,845 entry
count alone, omitting the 243-call `lane_bank_chance` edge (corrected
above). The **REPORT stated no growmix C2 figure at all**, and the earlier
attribution of the 143,942 growmix sum to the REPORT was wrong twice over:
143,942 is the directly-accounted partial edge sum per the uncommitted
annotation (annotation NOT committed; 575 `dealloc_fast` + 143,367 — the
latter recorded by the raw profile under `lane_bank_chance`, whose raw
profile shows the chain a_dealloc → lane_second_chance → lane_bank_chance →
free_magazine_full_fast; `lane_second_accept` appears only in the
uncommitted annotation), not a REPORT figure, and the REPORT
contains no growmix C2 number from which any edge could be "omitted". The
corrected totals above supersede it: the growmix 162,183 total is the sum of
the three raw-profile edges (including the 18,241 `lane_second_chance` edge
that only the raw profile records); it coincides with the calls-in total in
`docs/perf/P592_CALLGRIND_CACHESIM_RESULTS.md`. This
correction changes no verdict: every bound stays far below the ~6 Ir/free
target.

### P590 vs P592 baseline difference (grow64 generic flush 261,111 vs 1,101)

P590's profile is of source `abac984f` (PR561 head); P592's slot commits build
source `431515103` (PR565 head). These are **distinct commits**: `abac984f`
is a verified git ancestor of `431515103`, i.e. the P590 profile source is
older, and the intervening range touches the free path — in particular
commit `ee7b7a72d` ("flush a same-segment magazine half at the freed block's
root") introduced `flush_class_at_root`/`free_magazine_half_at_root`, which
did not exist at `abac984f`. The scale is the same in both profiles (0.125,
2,097,152 frees in grow64), so scale does not explain the generic
`flush_class_internal` call difference (P590 grow64 261,111 vs P592
grow64-0.125 1,101) — and growmix is identical in both profiles (22,504
generic flush calls each), so the divergence is grow64-specific and
corresponds in direction to that structural free-path change. However, **no
run in this package isolates the cause** (each profile is a single
whole-program run of a different tree), so beyond "distinct baselines, older
P590 source, one structural candidate commit identified" the attribution
remains **UNRESOLVED**; scale is excluded as the cause.

These REPORT numbers are **scale-1 call edge counts read from the raw
annotation artifacts** (the annotations are preparation-time artifacts and
are NOT committed), not a scale-mismatched blend. The independently
published P590 scale-0.125 estimates above (C1 1.1097/1.1206, C2
0.1232/0.1246) are a **separate, self-consistent scale-0.125 dataset** and
remain the only numbers used in this package's estimates. The INVALID blend
section below mixes scales and is context only.

Note on the absolute Ir percentages: every percentage in this package has an
explicit **numerator** (candidate saved Ir = call count × per-call Ir model,
from the P590 scale-0.125 sefer-arm profile) and an explicit **denominator**
(the same profile's program-total Ir), shown inline in the generated tables
below.

## Scale-1 context and why it is not used for the estimate

Using the **scale-1 P496 published `free_count`** as the denominator for
candidate 1's saved Ir yields roughly **0.139 Ir/free (growmix:
202,536 / 1,459,665)** and **0.140 Ir/free (grow64: 2,349,999 / 16,777,216)**.
This mixing is **not valid** as a corrected estimate: the saved-Ir numerator
comes from scale-0.125 Callgrind profiles, whose call counts scale
differently from scale-1 execution. The scale-1 call counts themselves are
verifiable from the committed `docs/perf/p592_callgrind` raw-profile archive
(re-derived by `docs/perf/p592_callgrind/p592_results_digest.py`), but the
saved-Ir models are scale-0.125 codegen estimates, so the honest corrected estimate remains the scale-0.125
self-consistent one above. Note the REPORT's own scale-1 C1 figures (~1.121
growmix, ~0.000293 grow64) are themselves verified correct against those raw
profiles; this paragraph concerns only the invalid blend above.

## Generated numerical tables

The block below is emitted (and checked) by
`docs/perf/p592/p592_cand_digest.py`; rows are never hand-transcribed.

<!-- P592 CAND DIGEST TABLES:BEGIN (generated; do not edit by hand) -->

### Counterfactual codegen estimates from published P590 Callgrind counters
(scale 0.125, sefer arms; percentages use the P590 program-total Ir of the same
scenario/arm as denominator; per-free uses the same profile's `Run::free` calls)

| Scenario | `flush_class_internal` calls | C1 saved Ir | C1 Ir/free | C1 % of program total | `free_magazine_full_fast` calls | C2 saved Ir (max) | C2 Ir/free (max) | C2 % of program total (max) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| growmix | 22,504 | 202,536 | 1.1097 (202,536/182,510) | 0.2039% (202,536/99,308,328) | 22,478 | 22,478 | 0.1232 (22,478/182,510) | 0.0227% (22,478/99,308,328) |
| grow64 | 261,111 | 2,349,999 | 1.1206 (2,349,999/2,097,152) | 0.3549% (2,349,999/662,128,571) | 261,110 | 261,110 | 0.1246 (261,110/2,097,152) | 0.0395% (261,110/662,128,571) |

### Scale-1 context (P496 published free_count; C1 Ir spread over scale-1 frees)

(INVALID blend — scale-mismatched, context only. Every ratio below shows
its numerator and denominator explicitly.)

| Scenario | P496 scale-1 free_count | C1 saved Ir | C1 Ir/free over scale-1 frees (num/den) | share of ~6 Ir/free goal (num/den) |
|---|---:|---:|---:|---:|
| growmix | 1,459,665 | 202,536 | 0.1388 (202,536/1,459,665) | 0.0231 (0.1388/6) |
| grow64 | 16,777,216 | 2,349,999 | 0.1401 (2,349,999/16,777,216) | 0.0233 (0.1401/6) |

### Scale-1 verified figures, CORRECTED against the raw profiles archived in docs/perf/p592_callgrind/results/

(Provenance table — these corrected scale-1 figures are NOT used in
any estimate above; the published-only scale-0.125 dataset is the estimate
basis. Raw evidence: the committed archive
docs/perf/p592_callgrind/results/p592-callgrind-49661249197-49662576270.tar.gz
(raw cg-*.out members). Frees denominators are published
counters. C2 calls columns: the corrected total is the SUM of the
incoming edges in the RAW profile member p592-49662576270/
cg-growmix-1-sefer.out (growmix 575 + 143,367 + 18,241 = 162,183:
575 with raw enclosing frame a_dealloc (the uncommitted
annotation incl-growmix-1-sefer.txt lines 1677-1678 shows it inside
dealloc_fast; the annotation is NOT committed, so annotation-derived
statements are not derivable from committed data); 143,367
recorded by the raw profile under the fn=(1718) lane_bank_chance
outline copy at raw line 13086 (the raw profile shows the chain
a_dealloc -> lane_second_chance -> lane_bank_chance ->
free_magazine_full_fast; lane_second_accept appears only in the
uncommitted annotation lines 1788-1789, not derivable from committed
data); 18,241 from
lane_second_chance at raw lines 13174-13175, raw-only, absent from
the uncommitted annotation, omitted by callgrind_annotate's inclusion
threshold. The
partial column is the directly-accounted sum per the uncommitted
annotation (annotation NOT committed)
(growmix 575+143,367=143,942, a partial bound, NOT the total;
grow64 2,095,845+243=2,096,088, where both incoming edges are
recorded in the raw profile member p592-49662576270/cg-grow64-1-sefer.out
(a_dealloc raw lines 15285/15287-15288; lane_bank_chance raw lines
12845/12847-12848) and confirmed by the NOT-committed annotation
incl-grow64-1-sefer.txt lines 1874-1875 and 1985-1986, so the partial sum
equals the corrected total).

| Scenario | C1 calls | C1 saved Ir | C1 Ir/free (num/den) | C2 calls (sum of raw-profile edges) | C2 calls (annotation-derived partial; annotation NOT committed) | C2 saved Ir (max) | C2 Ir/free (max, ceiling, num/den) | frees (published) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| growmix | 181,872 | 1,636,848 | 1.120981 (1,636,848/1,460,193) | 162,183 | 143,942 | 162,183 | 0.111070 (162,183/1,460,193) | 1,460,193 |
| grow64 | 546 | 4,914 | 0.000293 (4,914/16,777,216) | 2,096,088 | 2,096,088 | 2,096,088 | 0.124937 (2,096,088/16,777,216) | 16,777,216 |

### Patch SHA-256

| Patch | SHA-256 |
|---|---|
| `docs/perf/p592/candidates/1-recycled-prefix.patch` | `ecf88298ab4a1de52854c48c729dcf21aeae22e36f2915c3addf38487adc1558` |
| `docs/perf/p592/candidates/2-fullfast-redundant-count.patch` | `eb3a605b587b63ecd57c4afb05928a52a214e8edf096ea8219bbd4901052bca5` |

<!-- P592 CAND DIGEST TABLES:END -->

## Risks

* The per-call Ir models (~9 and ≤1) are codegen estimates, not measured
  deltas; the true saved Ir per call could differ, though the negative verdict
  is robust to any plausible error (see above).
* The percentage column is a Callgrind-Ir share of an instrumented run; it
  must never be quoted as a wall-clock improvement.
* The scale-1 column mixes counters across scales and is context only.
* The patches passed only historical `cargo check`/`cargo clippy`, which is
  unverified here; candidate 1 additionally introduces an `unsafe` slice
  reconstruction whose safety argument is reviewed in the patch comments but
  was never validated by a correctness run in this package.

## Do-not-repeat / revisit trigger

**Do not repeat:** do not re-run, re-measure, or spend additional bench slots
on these same micro-edits; the estimation gap to the ~6 Ir/free target is too
large for measurement to change the verdict, and the free-path micro-cost
space here is exhausted. **Revisit trigger:** reopen only if the structural
free path changes — in particular per the free-direct design in
`docs/perf/P597_FREE_DIRECT_DESIGN.md` — such that flush/full-magazine fast
paths are replaced or their call frequency changes materially. Any future
work must regenerate this report via the digest script rather than hand
editing.
