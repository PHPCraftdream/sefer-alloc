#!/usr/bin/env python3
"""P592 #472 free-side candidate archival digest (single source of numbers).

Emits ALL numerical tables, ratios, the summary CSV, and the SHA-256
manifest for the two archived #472/#592 free-side candidate patches.

Inputs (all committed, documented):
  * docs/perf/P590_PRODUCTION_CALLGRIND_PROFILE_RESULTS.md
      (published Callgrind call counts, scale 0.125, older base;
       growmix sefer arm and grow64 sefer arm tables)
  * docs/perf/p496/P496_ROUTE_OUTCOMES.md
      (published free_count per scenario/scale; used for scale-1 context)
  * docs/perf/p592/candidates/1-recycled-prefix.patch
  * docs/perf/p592/candidates/2-fullfast-redundant-count.patch

Model: counterfactual codegen estimates only.
  Candidate 1: ~9 Ir saved per generic `flush_class_internal` call
               (the eliminated unconditional 16x8-byte zeroing store).
  Candidate 2: <=1 Ir saved per `free_magazine_full_fast` full-magazine
               fast-tail event (one always-true comparison + branch).

Percentages: candidate saving / P590 program-total Ir (same scenario,
sefer arm, scale 0.125) — a scenario-level Ir share, NOT a wall-clock
or any-machine percentage. Per-free: saving / P590 `Run::free` calls
(same profile). The P496 free_count values give the scale-1 context.

No measurement is claimed anywhere in this package.

Usage:
    python -B -I docs/perf/p592/p592_cand_digest.py            # emit outputs
    python -B -I docs/perf/p592/p592_cand_digest.py --selftest # unit checks
    python -B -I docs/perf/p592/p592_cand_digest.py --check    # verify outputs
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys
from fractions import Fraction
from pathlib import Path

PKG_DIR = Path(__file__).resolve().parent
PKG_PARENT = PKG_DIR.parent
REPORT_REL = "docs/perf/P592_FREE_SIDE_CANDIDATES_NEGATIVE.md"
REPORT_PATH = PKG_PARENT / "P592_FREE_SIDE_CANDIDATES_NEGATIVE.md"
TABLES_MARKER_BEGIN = "<!-- P592 CAND DIGEST TABLES:BEGIN (generated; do not edit by hand) -->"
TABLES_MARKER_END = "<!-- P592 CAND DIGEST TABLES:END -->"
REPORT_PROSE_HEAD = """# P592 (#472) Free-Side Candidate Negative Report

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

"""
REPORT_PROSE_TAIL = """## Risks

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
"""

# --- Documented, committed input counters ------------------------------------
# Source: docs/perf/P590_PRODUCTION_CALLGRIND_PROFILE_RESULTS.md,
# sefer arms, scale 0.125 (columns "Calls", "Run::free" Calls, program total).
P590 = {
    "growmix": {
        "program_total_ir": 99_308_328,
        "flush_class_internal_calls": 22_504,
        "free_magazine_full_fast_calls": 22_478,
        "run_free_calls": 182_510,
    },
    "grow64": {
        "program_total_ir": 662_128_571,
        "flush_class_internal_calls": 261_111,
        "free_magazine_full_fast_calls": 261_110,
        "run_free_calls": 2_097_152,
    },
}
# Source: docs/perf/p496/P496_ROUTE_OUTCOMES.md (scale-1 sefer free_count).
P496_SCALE1_FREE_COUNT = {"growmix": 1_459_665, "grow64": 16_777_216}

# Model constants (counterfactual codegen estimates, documented in report).
C1_IR_PER_CALL = 9
C2_IR_PER_CALL_MAX = 1
# Scale-1 call edge counts supplied by REPORT.md, CORRECTED 2026-12-16 against
# the raw Callgrind profiles of run 49662576270 as archived in the committed
# package docs/perf/p592_callgrind/results/p592-callgrind-49661249197-49662576270.tar.gz
# (members cg-growmix-1-sefer.out / cg-grow64-1-sefer.out; incoming edges
# parsed from the raw cfn=/calls= records):
#   growmix free_magazine_full_fast: 162,183 = the SUM of the three incoming
#     edges recorded in the RAW profile member p592-49662576270/
#     cg-growmix-1-sefer.out of that archive:
#     575 (edge at raw lines 16249-16250, cfn=(1742); raw enclosing frame
#       a_dealloc; the uncommitted annotation incl-growmix-1-sefer.txt shows
#       the same edge at lines 1677-1678 inside dealloc_fast, defined at
#       annotation line 1629 — the annotation is NOT committed, so this
#       annotation-derived statement is not derivable from committed data)
#       + 143,367 (edge at raw lines 13129-13130; the RAW profile records it
#       under the fn=(1718) lane_bank_chance outline copy at raw line 13086 —
#       the raw profile shows the chain a_dealloc -> lane_second_chance ->
#       lane_bank_chance -> free_magazine_full_fast; lane_second_accept
#       appears only in the uncommitted annotation lines 1788-1789, not
#       derivable from committed data) + 18,241 (edge at
#       raw lines 13174-13175, caller dealloc_fast::lane_second_chance,
#       cfn=(1742); ABSENT from the uncommitted annotation, omitted by
#       callgrind_annotate's inclusion threshold — the annotation is NOT
#       committed). The directly-accounted partial sum per the uncommitted
#       annotation (annotation NOT committed) is only
#       575 + 143,367 = 143,942.
#     grow64 free_magazine_full_fast: 2,096,088 — BOTH incoming edges are
#     recorded in the raw profile and confirmed by the NOT-committed
#     annotation (2,095,845 dealloc_fast context + 243
#     lane_bank_chance context), so the partial-confirmed sum equals the
#     corrected total.
#   growmix flush_class_internal: 181,872; grow64: 546.
# Frees denominators are published counters (P496 / CACHESIM report).
P592_SCALE1_VERIFIED = {
    "growmix": {
        "c1_flush_class_internal_calls": 181_872,
        "c2_free_magazine_full_fast_calls": 162_183,  # sum of the THREE raw-profile edges in p592-49662576270/cg-growmix-1-sefer.out: 575 + 143,367 + 18,241
        "c2_free_magazine_full_fast_calls_partial_confirmed": 143_942,  # directly-accounted partial per the uncommitted annotation (annotation NOT committed): 575 (dealloc_fast) + 143,367 (raw edge recorded under lane_bank_chance; the raw profile shows the chain a_dealloc -> lane_second_chance -> lane_bank_chance -> free_magazine_full_fast); the 18,241 lane_second_chance edge is raw-profile-only
        "frees_published": 1_460_193,  # Run::free calls-in, growmix-1-sefer, docs/perf/P592_CALLGRIND_CACHESIM_RESULTS.md
    },
    "grow64": {
        "c1_flush_class_internal_calls": 546,
        "c2_free_magazine_full_fast_calls": 2_096_088,  # 2,095,845 + 243
        "c2_free_magazine_full_fast_calls_partial_confirmed": 2_096_088,  # both edges recorded in the raw profile and confirmed by the NOT-committed annotation: 2,095,845 + 243
        "frees_published": 16_777_216,  # docs/perf/p496/P496_ROUTE_OUTCOMES.md, scale 1
    },
}
# Back-compat alias (old name referenced the evidence as unpublished; it is
# now committed under docs/perf/p592_callgrind/results/).
P592_SCALE1_VERIFIED_EVIDENCE_UNPUBLISHED = P592_SCALE1_VERIFIED

PATCHES = {
    "1-recycled-prefix": "candidates/1-recycled-prefix.patch",
    "2-fullfast-redundant-count": "candidates/2-fullfast-redundant-count.patch",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def compute() -> dict:
    out: dict = {"scenarios": {}, "patches": {}}
    for scen, c in P590.items():
        frees = c["run_free_calls"]
        c1_ir = c["flush_class_internal_calls"] * C1_IR_PER_CALL
        c2_ir = c["free_magazine_full_fast_calls"] * C2_IR_PER_CALL_MAX
        out["scenarios"][scen] = {
            "scale": 0.125,
            "program_total_ir": c["program_total_ir"],
            "run_free_calls": frees,
            "flush_class_internal_calls": c["flush_class_internal_calls"],
            "free_magazine_full_fast_calls": c["free_magazine_full_fast_calls"],
            "c1_saved_ir": c1_ir,
            "c1_ir_per_free": c1_ir / frees,
            "c1_pct_program_total": 100.0 * c1_ir / c["program_total_ir"],
            "c2_saved_ir_max": c2_ir,
            "c2_ir_per_free_max": c2_ir / frees,
            "c2_pct_program_total_max": 100.0 * c2_ir / c["program_total_ir"],
            "p496_scale1_free_count": P496_SCALE1_FREE_COUNT[scen],
            "c1_ir_per_free_at_scale1_frees": c1_ir / P496_SCALE1_FREE_COUNT[scen],
            "scale1_verified": P592_SCALE1_VERIFIED_EVIDENCE_UNPUBLISHED[scen],
        }
    for scen, v in P592_SCALE1_VERIFIED.items():
        out["scenarios"][scen]["scale1"] = {
            "c1_saved_ir": v["c1_flush_class_internal_calls"] * C1_IR_PER_CALL,
            "c1_ir_per_free": v["c1_flush_class_internal_calls"] * C1_IR_PER_CALL / v["frees_published"],
            "c2_saved_ir_max": v["c2_free_magazine_full_fast_calls"] * C2_IR_PER_CALL_MAX,
            "c2_ir_per_free_max": v["c2_free_magazine_full_fast_calls"] * C2_IR_PER_CALL_MAX / v["frees_published"],
        }
    for name, rel in PATCHES.items():
        out["patches"][name] = {"path": rel, "sha256": sha256_file(PKG_DIR / rel)}
    return out


def fmt(x: float, nd: int = 4) -> str:
    return f"{x:.{nd}f}"


def fmt_ceil(x: Fraction, nd: int = 6) -> str:
    """Exact decimal CEILING of a Fraction at nd decimals (string, no float)."""
    scaled = x * (10**nd)
    n = -((-scaled.numerator) // scaled.denominator)  # ceil division
    sign = "-" if n < 0 else ""
    s = str(abs(n)).rjust(nd + 1, "0")
    return f"{sign}{s[:-nd]}.{s[-nd:]}"


def render_tables(d: dict) -> str:
    lines = []
    lines.append("<!-- P592 CAND DIGEST TABLES:BEGIN (generated; do not edit by hand) -->")
    lines.append("")
    lines.append("### Counterfactual codegen estimates from published P590 Callgrind counters")
    lines.append("(scale 0.125, sefer arms; percentages use the P590 program-total Ir of the same")
    lines.append("scenario/arm as denominator; per-free uses the same profile's `Run::free` calls)")
    lines.append("")
    lines.append("| Scenario | `flush_class_internal` calls | C1 saved Ir | C1 Ir/free | C1 % of program total | `free_magazine_full_fast` calls | C2 saved Ir (max) | C2 Ir/free (max) | C2 % of program total (max) |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for scen in ("growmix", "grow64"):
        s = d["scenarios"][scen]
        pct1 = f"{fmt(s['c1_pct_program_total'])}% ({s['c1_saved_ir']:,}/{s['program_total_ir']:,})"
        # Printed «≤» upper bound: ceiling at the printed precision (4 dp of
        # percent), never round-to-nearest (which can understate the bound).
        pct2 = f"{fmt_ceil(Fraction(s['c2_saved_ir_max'], s['program_total_ir']) * 100, 4)}% ({s['c2_saved_ir_max']:,}/{s['program_total_ir']:,})"
        lines.append(
            f"| {scen} | {s['flush_class_internal_calls']:,} | {s['c1_saved_ir']:,} "
            f"| {fmt(s['c1_ir_per_free'])} ({s['c1_saved_ir']:,}/{s['run_free_calls']:,}) | {pct1} "
            f"| {s['free_magazine_full_fast_calls']:,} | {s['c2_saved_ir_max']:,} "
            f"| {fmt_ceil(Fraction(s['c2_saved_ir_max'], s['run_free_calls']), 4)} ({s['c2_saved_ir_max']:,}/{s['run_free_calls']:,}) | {pct2} |"
        )
    lines.append("")
    lines.append("### Scale-1 context (P496 published free_count; C1 Ir spread over scale-1 frees)")
    lines.append("")
    lines.append("(INVALID blend — scale-mismatched, context only. Every ratio below shows")
    lines.append("its numerator and denominator explicitly.)")
    lines.append("")
    lines.append("| Scenario | P496 scale-1 free_count | C1 saved Ir | C1 Ir/free over scale-1 frees (num/den) | share of ~6 Ir/free goal (num/den) |")
    lines.append("|---|---:|---:|---:|---:|")
    for scen in ("growmix", "grow64"):
        s = d["scenarios"][scen]
        s1 = s["c1_ir_per_free_at_scale1_frees"]
        lines.append(
            f"| {scen} | {s['p496_scale1_free_count']:,} | {s['c1_saved_ir']:,} "
            f"| {fmt(s1)} ({s['c1_saved_ir']:,}/{s['p496_scale1_free_count']:,}) "
            f"| {fmt(s1 / 6.0)} ({fmt(s1)}/6) |"
        )
    lines.append("")
    lines.append("### Scale-1 verified figures, CORRECTED against the raw profiles archived in docs/perf/p592_callgrind/results/")
    lines.append("")
    lines.append("(Provenance table — these corrected scale-1 figures are NOT used in")
    lines.append("any estimate above; the published-only scale-0.125 dataset is the estimate")
    lines.append("basis. Raw evidence: the committed archive")
    lines.append("docs/perf/p592_callgrind/results/p592-callgrind-49661249197-49662576270.tar.gz")
    lines.append("(raw cg-*.out members). Frees denominators are published")
    lines.append("counters. C2 calls columns: the corrected total is the SUM of the")
    lines.append("incoming edges in the RAW profile member p592-49662576270/")
    lines.append("cg-growmix-1-sefer.out (growmix 575 + 143,367 + 18,241 = 162,183:")
    lines.append("575 with raw enclosing frame a_dealloc (the uncommitted")
    lines.append("annotation incl-growmix-1-sefer.txt lines 1677-1678 shows it inside")
    lines.append("dealloc_fast; the annotation is NOT committed, so annotation-derived")
    lines.append("statements are not derivable from committed data); 143,367")
    lines.append("recorded by the raw profile under the fn=(1718) lane_bank_chance")
    lines.append("outline copy at raw line 13086 (the raw profile shows the chain")
    lines.append("a_dealloc -> lane_second_chance -> lane_bank_chance ->")
    lines.append("free_magazine_full_fast; lane_second_accept appears only in the")
    lines.append("uncommitted annotation lines 1788-1789, not derivable from committed")
    lines.append("data); 18,241 from")
    lines.append("lane_second_chance at raw lines 13174-13175, raw-only, absent from")
    lines.append("the uncommitted annotation, omitted by callgrind_annotate's inclusion")
    lines.append("threshold. The")
    lines.append("partial column is the directly-accounted sum per the uncommitted")
    lines.append("annotation (annotation NOT committed)")
    lines.append("(growmix 575+143,367=143,942, a partial bound, NOT the total;")
    lines.append("grow64 2,095,845+243=2,096,088, where both incoming edges are")
    lines.append("recorded in the raw profile member p592-49662576270/cg-grow64-1-sefer.out")
    lines.append("(a_dealloc raw lines 15285/15287-15288; lane_bank_chance raw lines")
    lines.append("12845/12847-12848) and confirmed by the NOT-committed annotation")
    lines.append("incl-grow64-1-sefer.txt lines 1874-1875 and 1985-1986, so the partial sum")
    lines.append("equals the corrected total).")
    lines.append("")
    lines.append("| Scenario | C1 calls | C1 saved Ir | C1 Ir/free (num/den) | C2 calls (sum of raw-profile edges) | C2 calls (annotation-derived partial; annotation NOT committed) | C2 saved Ir (max) | C2 Ir/free (max, ceiling, num/den) | frees (published) |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for scen in ("growmix", "grow64"):
        s1 = d["scenarios"][scen]["scale1"]
        v = P592_SCALE1_VERIFIED[scen]
        lines.append(
            f"| {scen} | {v['c1_flush_class_internal_calls']:,} | {s1['c1_saved_ir']:,} "
            f"| {fmt(s1['c1_ir_per_free'], 6)} ({s1['c1_saved_ir']:,}/{v['frees_published']:,}) "
            f"| {v['c2_free_magazine_full_fast_calls']:,} | {v['c2_free_magazine_full_fast_calls_partial_confirmed']:,} | {s1['c2_saved_ir_max']:,} "
            f"| {fmt_ceil(Fraction(s1['c2_saved_ir_max'], v['frees_published']), 6)} ({s1['c2_saved_ir_max']:,}/{v['frees_published']:,}) "
            f"| {v['frees_published']:,} |"
        )
    lines.append("")
    lines.append("### Patch SHA-256")
    lines.append("")
    lines.append("| Patch | SHA-256 |")
    lines.append("|---|---|")
    for name in sorted(d["patches"]):
        p = d["patches"][name]
        lines.append(f"| `docs/perf/p592/{p['path']}` | `{p['sha256']}` |")
    lines.append("")
    lines.append("<!-- P592 CAND DIGEST TABLES:END -->")
    return "\n".join(lines) + "\n"


def write_csv(d: dict) -> bytes:
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(
        [
            "scenario",
            "scale",
            "source_call_counts",
            "run_free_calls",
            "program_total_ir",
            "candidate",
            "mechanism",
            "ir_per_call_estimate",
            "calls",
            "saved_ir",
            "ir_per_free",
            "pct_numerator_saved_ir",
            "pct_denominator_program_total_ir",
            "pct_of_program_total_ir",
        ]
    )
    for scen in ("growmix", "grow64"):
        s = d["scenarios"][scen]
        w.writerow(
            [
                scen,
                "0.125",
                "P590_PRODUCTION_CALLGRIND_PROFILE_RESULTS.md (sefer arm)",
                s["run_free_calls"],
                s["program_total_ir"],
                "1-recycled-prefix",
                "MaybeUninit prefix for recycled_bases in flush_class_internal (remove 16x8B zeroing)",
                C1_IR_PER_CALL,
                s["flush_class_internal_calls"],
                s["c1_saved_ir"],
                fmt(s["c1_ir_per_free"]),
                s["c1_saved_ir"],
                s["program_total_ir"],
                fmt(s["c1_pct_program_total"]),
            ]
        )
        w.writerow(
            [
                scen,
                "0.125",
                "P590_PRODUCTION_CALLGRIND_PROFILE_RESULTS.md (sefer arm)",
                s["run_free_calls"],
                s["program_total_ir"],
                "2-fullfast-redundant-count",
                "remove redundant cnt==TCACHE_CAP conjunct in free_magazine_full_fast",
                f"<= {C2_IR_PER_CALL_MAX}",
                s["free_magazine_full_fast_calls"],
                s["c2_saved_ir_max"],
                fmt_ceil(Fraction(s["c2_saved_ir_max"], s["run_free_calls"]), 4),
                s["c2_saved_ir_max"],
                s["program_total_ir"],
                # «≤» upper bound: ceiling at the printed precision (4 dp).
                fmt_ceil(Fraction(s["c2_saved_ir_max"], s["program_total_ir"]) * 100, 4),
            ]
        )
    return buf.getvalue().encode("utf-8")


def render_report(tables_md: str) -> str:
    body = REPORT_PROSE_HEAD + tables_md + "\n" + REPORT_PROSE_TAIL
    return body


def write_manifest(d: dict) -> bytes:
    man = {
        "package": "p592-472-free-side-candidate-archival",
        "task": "#472 (candidates supplied under #592)",
        "base_commit_of_candidates": "431515103",
        "nature": "archival only; counterfactual codegen estimates; NO measurements, NO slots spent",
        "historical_verification": "cargo check/clippy only at authoring time in the p592 worktree; no measurement then or now",
        "inputs": {
            "call_counts": "docs/perf/P590_PRODUCTION_CALLGRIND_PROFILE_RESULTS.md (scale 0.125, sefer arms)",
            "free_counts_scale1": "docs/perf/p496/P496_ROUTE_OUTCOMES.md",
            "scale1_raw_call_edges": "docs/perf/p592_callgrind/results/p592-callgrind-49661249197-49662576270.tar.gz + manifest.sha256.json (committed raw cg-*.out profiles of run 49662576270)",
            "supplied_evidence_report": "supplied candidate-estimates REPORT (NOT a committed artifact; its scale-1 call-edge counts are corrected against the archived raw profiles — see scale1_verified_numbers — and its numbers are used in no published-counter calculation)",
        },
        "scale1_verified_numbers": {
            "provenance": "incoming call edges parsed from the raw cg-{growmix,grow64}-1-sefer.out members of the committed docs/perf/p592_callgrind archive on 2026-12-16. C2 growmix 162,183 = the SUM of the three incoming edges in raw profile member p592-49662576270/cg-growmix-1-sefer.out: 575 (raw lines 16249-16250, cfn=(1742), raw enclosing frame a_dealloc; the uncommitted annotation incl-growmix-1-sefer.txt lines 1677-1678 shows it inside dealloc_fast, defined at annotation line 1629 — the annotation is NOT committed, so annotation-derived statements are not derivable from committed data) + 143,367 (raw lines 13129-13130; the raw profile records it under the fn=(1718) lane_bank_chance outline copy at raw line 13086 — the raw profile shows the chain a_dealloc -> lane_second_chance -> lane_bank_chance -> free_magazine_full_fast; lane_second_accept appears only in the uncommitted annotation lines 1788-1789, not derivable from committed data) + 18,241 (raw lines 13174-13175, caller dealloc_fast::lane_second_chance, cfn=(1742); present ONLY in the raw profile, absent from the uncommitted annotation, omitted by callgrind_annotate's inclusion threshold) = 162,183. The directly-accounted partial sum per the uncommitted annotation (annotation NOT committed) is 575 + 143,367 = 143,942; it is a partial bound, NOT the total. C2 grow64 2,096,088 = 2,095,845 + 243: BOTH incoming edges are recorded in the raw profile and confirmed by the NOT-committed annotation (the lane_bank_chance edge was omitted by the supplied REPORT subset), so the partial-confirmed sum equals the corrected total; both edges are recorded in the RAW profile member p592-49662576270/cg-grow64-1-sefer.out of the committed archive (a_dealloc edge raw line 15285, calls=2095845 at raw lines 15287-15288; lane_bank_chance edge raw line 12845, calls=243 at raw lines 12847-12848); the annotation incl-grow64-1-sefer.txt is NOT committed",
            "not_used_in_estimates": True,
            "values": P592_SCALE1_VERIFIED,
        },
        "p590_vs_p592_baseline": {
            "p590_profile_source": "abac984f (PR561 head)",
            "p592_source_baseline": "431515103 (PR565 head)",
            "relation": "distinct commits; abac984f is a verified git ancestor of 431515103, so the P590 profile source is older",
            "intervening_structural_change": "commit ee7b7a72d introduced flush_class_at_root / free_magazine_half_at_root (absent at abac984f)",
            "observation": "P590 grow64 generic flush_class_internal 261,111 vs P592 grow64-0.125 1,101, while growmix is identical (22,504 in both); scale is the same (0.125, 2,097,152 grow64 frees) so scale does not explain it",
            "attribution": "UNRESOLVED beyond distinct baselines: no run isolates the cause; ee7b7a72d is the only structural candidate identified; scale excluded",
        },
        "model": {
            "c1_ir_per_generic_flush_class_internal_call": C1_IR_PER_CALL,
            "c2_ir_per_free_magazine_full_fast_call_max": C2_IR_PER_CALL_MAX,
            "pct_denominator": "P590 program-total Ir, same scenario/sefer arm/scale 0.125",
            "per_free_denominator": "P590 Run::free calls, same profile",
        },
        "patches": d["patches"],
        "do_not_repeat_revisit_trigger": (
            "Do not rerun these same micro-edits or spend slots on them absent a structural "
            "free-path design change; reopen only if the structural free path changes, "
            "especially per docs/perf/P597_FREE_DIRECT_DESIGN.md."
        ),
    }
    return (json.dumps(man, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def selftest() -> None:
    # Hand-checked arithmetic anchors.
    assert C1_IR_PER_CALL == 9 and C2_IR_PER_CALL_MAX == 1
    g = compute()["scenarios"]
    assert g["growmix"]["c1_saved_ir"] == 22_504 * 9 == 202_536
    assert g["grow64"]["c1_saved_ir"] == 261_111 * 9 == 2_349_999
    assert abs(g["growmix"]["c1_ir_per_free"] - 202_536 / 182_510) < 1e-12
    assert abs(g["grow64"]["c1_ir_per_free"] - 2_349_999 / 2_097_152) < 1e-12
    assert abs(g["growmix"]["c1_ir_per_free"] - 1.1097) < 5e-4
    assert abs(g["grow64"]["c1_ir_per_free"] - 1.1206) < 5e-4
    assert g["growmix"]["c2_saved_ir_max"] == 22_478
    assert g["grow64"]["c2_saved_ir_max"] == 261_110
    assert abs(g["grow64"]["c2_ir_per_free_max"] - 261_110 / 2_097_152) < 1e-12
    assert abs(g["grow64"]["c2_ir_per_free_max"] - 0.1245) < 5e-4
    assert abs(g["growmix"]["c2_ir_per_free_max"] - 0.1232) < 5e-4
    assert g["grow64"]["c1_ir_per_free_at_scale1_frees"] == 2_349_999 / 16_777_216
    assert g["growmix"]["c1_ir_per_free_at_scale1_frees"] == 202_536 / 1_459_665
    # Scale-1 verified figures (raw profiles archived in
    # docs/perf/p592_callgrind/results/).
    s1m = g["growmix"]["scale1"]
    s1g = g["grow64"]["scale1"]
    assert s1m["c1_saved_ir"] == 181_872 * 9 == 1_636_848
    assert abs(s1m["c1_ir_per_free"] - 1_636_848 / 1_460_193) < 1e-12
    assert abs(s1m["c1_ir_per_free"] - 1.121) < 5e-4  # ≈1.121
    assert s1g["c1_saved_ir"] == 546 * 9 == 4_914
    assert abs(s1g["c1_ir_per_free"] - 0.000293) < 5e-7  # ≈0.000293
    assert s1g["c2_saved_ir_max"] == 2_095_845 + 243 == 2_096_088
    assert abs(s1g["c2_ir_per_free_max"] - 2_096_088 / 16_777_216) < 1e-12
    assert abs(s1g["c2_ir_per_free_max"] - 0.1249366) < 5e-7  # exact 0.12493658...; displayed bound = ceiling 0.124937 (0.124936 is a truncated display, not a valid bound)
    assert s1m["c2_saved_ir_max"] == 162_183  # sum of the three raw-profile edges: 575 + 143,367 + 18,241 (p592-49662576270/cg-growmix-1-sefer.out)
    assert P592_SCALE1_VERIFIED["growmix"]["c2_free_magazine_full_fast_calls_partial_confirmed"] == 143_367 + 575 == 143_942
    assert P592_SCALE1_VERIFIED["grow64"]["c2_free_magazine_full_fast_calls_partial_confirmed"] == 2_095_845 + 243 == 2_096_088
    assert abs(s1m["c2_ir_per_free_max"] - 162_183 / 1_460_193) < 1e-12  # exact ≈0.11106956
    # Displayed C2 scale-1 max bounds must be ceilings of the exact ratios:
    # the rounded/ceiled displayed bound is always >= the exact Fraction value.
    for scen in ("growmix", "grow64"):
        v = P592_SCALE1_VERIFIED[scen]
        exact = Fraction(v["c2_free_magazine_full_fast_calls"] * C2_IR_PER_CALL_MAX, v["frees_published"])
        disp = fmt_ceil(exact, 6)
        assert Fraction(disp) >= exact, (scen, disp, exact, float(exact))
        assert disp in render_tables(compute()), (scen, disp)
    # DIRECTION assertions for every PRINTED «≤» upper bound in the package
    # (tables.generated.md, the report tables/prose, the summary CSV): the
    # printed bound must be >= the exact ratio and < exact + one ulp of the
    # printed precision (no over-rounding). Equals-ratio displays are excluded.
    ulp4, ulp6 = Fraction(1, 10**4), Fraction(1, 10**6)
    tables1 = render_tables(compute())
    le_bounds = {
        # scale-0.125 C2 Ir/free (max), 4 decimals (tables + report + CSV)
        ("0.1232", Fraction(22_478, 182_510), ulp4),
        ("0.1246", Fraction(261_110, 2_097_152), ulp4),
        # scale-0.125 C2 % of program total (max), 4 decimals of percent
        ("0.0227%", Fraction(22_478 * 100, 99_308_328), ulp4),
        ("0.0395%", Fraction(261_110 * 100, 662_128_571), ulp4),
        # scale-1 verified C2 Ir/free (max, ceiling), 6 decimals (tables +
        # report prose «≤0.111070» / «≤0.124937»)
        ("0.111070", Fraction(162_183, 1_460_193), ulp6),
        ("0.124937", Fraction(2_096_088, 16_777_216), ulp6),
    }
    for disp, exact, ulp in le_bounds:
        assert Fraction(disp.rstrip("%")) >= exact, (disp, exact, float(exact))
        assert Fraction(disp.rstrip("%")) < exact + ulp, (disp, exact, float(exact))
        assert disp in tables1 or disp in REPORT_PROSE_HEAD, (disp)
    assert Fraction("0.111070") >= Fraction(162_183, 1_460_193)  # 0.11106956...
    # Direction assertions for prose claims of P592_FREE_SIDE_CANDIDATES_NEGATIVE.md:
    # "≈0.021 (2.1%)" must be an upward rounding of both 0.1232/6 and 0.1246/6:
    r1 = Fraction(22_478, 182_510) / 6
    r2 = Fraction(261_110, 2_097_152) / 6
    assert Fraction("0.021") >= r1, ("0.021", float(r1))
    assert Fraction("0.021") >= r2, ("0.021", float(r2))
    assert r1 > Fraction("0.0205") and r2 > Fraction("0.0205")  # ceil at 3 decimals
    # "under 1.3 Ir per free at scale 0.125" (Fraction arithmetic, not float):
    assert (202_536 + 22_478) / Fraction(182_510) < Fraction(13, 10)
    assert (2_349_999 + 261_110) / Fraction(2_097_152) < Fraction(13, 10)
    # 0.09857737 truncation: truncate-downward direction is safe for a lower bound
    _part = Fraction(143_942, 1_460_193)
    assert Fraction("0.09857737") <= _part
    assert Fraction("0.09857737") > _part - Fraction(1, 10**8)
    assert "0.11106956" in (REPORT_PROSE_HEAD + render_tables(compute()))
    assert Fraction("0.124937") >= Fraction(2_096_088, 16_777_216)  # 0.12493658...
    for disp in ("0.111070 (162,183/1,460,193)", "0.124937 (2,096,088/16,777,216)"):
        assert disp in render_tables(compute())
    assert "| 162,183 | 143,942 |" in tables1
    assert "1.120981 (1,636,848/1,460,193)" in tables1
    assert "0.000293 (4,914/16,777,216)" in tables1
    assert "0.124937 (2,096,088/16,777,216)" in tables1
    assert "| 2,096,088 | 2,096,088 |" in tables1
    # Exact Fraction bound assertions: every PRINTED upper bound must be >=
    # the exact ratio it displays (ceilings/roundings never understate).
    scale0125_bounds = {
        "0.1232": Fraction(22_478, 182_510),
        "0.1246": Fraction(261_110, 2_097_152),  # 4-decimal ceiling of 0.124507
    }
    for disp, exact in scale0125_bounds.items():
        assert Fraction(disp) >= exact, (disp, exact, float(exact))
        assert f"{disp} (" in tables1
    assert "0.1245 (" not in tables1  # 0.1245 was a truncation, not a valid bound
    assert "0.111070 (162,183/1,460,193)" in tables1
    assert "| 162,183 | 143,942 |" in tables1
    # Percent sanity: percentages are of scenario program totals.
    assert 0 < g["growmix"]["c1_pct_program_total"] < 1
    assert 0 < g["grow64"]["c1_pct_program_total"] < 1
    # Every rendered percentage carries an explicit numerator/denominator.
    tables = render_tables(compute())
    assert "0.2039% (202,536/99,308,328)" in tables
    assert "0.3549% (2,349,999/662,128,571)" in tables
    # C2 percent bounds are ceilings, never round-to-nearest:
    assert "0.0227% (22,478/99,308,328)" in tables
    assert "0.0395% (261,110/662,128,571)" in tables
    assert "1.1097 (202,536/182,510)" in tables
    assert "1.1206 (2,349,999/2,097,152)" in tables
    assert "0.1232 (22,478/182,510)" in tables
    assert "0.1246 (261,110/2,097,152)" in tables
    assert "0.1388 (202,536/1,459,665)" in tables
    assert "0.1401 (2,349,999/16,777,216)" in tables
    assert "0.0231 (0.1388/6)" in tables
    assert "0.0233 (0.1401/6)" in tables
    # Patch digests: pinned from byte-for-byte copies of the supplied patches.
    pinned = {
        "1-recycled-prefix": "ecf88298ab4a1de52854c48c729dcf21aeae22e36f2915c3addf38487adc1558",
        "2-fullfast-redundant-count": "eb3a605b587b63ecd57c4afb05928a52a214e8edf096ea8219bbd4901052bca5",
    }
    for name, want in pinned.items():
        got = compute()["patches"][name]["sha256"]
        assert got == want, (name, got, want)
    print("SELFTEST_OK")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        selftest()
        return 0
    d = compute()
    tables_md = render_tables(d)
    csv_b = write_csv(d)
    man_b = write_manifest(d)
    report = render_report(tables_md)
    outs = {
        "tables.generated.md": tables_md.encode("utf-8"),
        "P592_FREE_SIDE_CANDIDATES_summary.csv": csv_b,
        "manifest.sha256.json": man_b,
        ("../P592_FREE_SIDE_CANDIDATES_NEGATIVE.md"): report.encode("utf-8"),
    }
    if args.check:
        bad = []
        for name, want in outs.items():
            p = (PKG_DIR / name).resolve()
            if not p.exists() or p.read_bytes() != want:
                bad.append(str(p.relative_to(PKG_PARENT)))
        if bad:
            print("CHECK_FAILED: stale/mismatched outputs:", ", ".join(bad))
            return 1
        print("CHECK_OK (4 outputs match regeneration, incl. report)")
        return 0
    for name, data in outs.items():
        (PKG_DIR / name).write_bytes(data)
        print("wrote", ("docs/perf/P592_FREE_SIDE_CANDIDATES_NEGATIVE.md" if name.startswith("..") else f"docs/perf/p592/{name}"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
