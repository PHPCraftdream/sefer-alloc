# P426 — growmix/grow64 free-interval Callgrind one-window profile: design + slot draft: no runtime code and no default changed (task #401)

Status: DESIGN + MANUAL-ONLY SLOT DRAFT. Artifacts include the design, slot, fixtures and selftest tooling; the
diagnostic-only judge hooks are also implemented as described in §3 (judge
example only: `examples/g1_wild_judge/scenarios.rs`, `enabled.rs`,
`slow_path_diag.rs`). Nothing dispatched, nothing measured, no `.github/`
file touched, no allocator runtime change, and no default change: no `src/**`
or `crates/**` file was modified by this task. The allocator runtime,
defaults, `.github/` workflows, measurement and dispatch are untouched.

Companion files:

- Slot (workflow_dispatch only, never referenced by `.github/`):
  `docs/perf/p426/p426_slot.yml`
- Strict Callgrind parser / fail-closed digest / selftest:
  `docs/perf/p426/p426_slot_tools.py`
- Committed synthetic fixtures (parser tests; NOT real measurements):
  `docs/perf/p426/fixture/`

References: P425 §§0, 5, 6, 8–10, 14; P421 §§2, 4 plus the #389 slot-review
corrections recorded in `OPEN_ITEMS.md` (item 160); P418 slot structure
(`docs/perf/p418/p418_slot.yml`) and P380 §7 (in
`P380_G1_SMALL_GAP_PARITY_STUDY.md` — GO thresholds and decision protocol,
"All rows reported per host, never pooled"); P380 profile scale (§2 T2: scale
0.125); P395 §5.1.1 (same-window identity); P371 §"P395 §5.1/§5.1.1"
(`P371_SLOW_PATH_DIAGNOSTIC_RESULTS.md`).

## 0. Question and scope (P425 §0 inheritance)

P425 §0 asks: what causes the growmix/grow64 free-interval user-time excess
over mimalloc, and is it instructions? P425 §9 defines exactly one missing
measurement — a Callgrind profile restricted to the free interval — and
P425 §14 recommends it as the single next step. This document specifies that
measurement and its slot. It answers nothing by itself: no run, no numbers of
its own, no mechanism claim.

## 1. Observed basis (P421 §2/§4; never re-derived here)

OBSERVED (P421 run, per-scenario hosts, never pooled; see P425 §6 for the
host attribution):

- `growmix` free window: user CPU sefer 119.9 / 117.5 ms vs mi 64.7 / 60.1 ms
  → gap **+55.2 / +57.3 ms**; the sefer *fill* interval user time is LOWER
  than mi's, so the whole growmix clean gap is user time in the free window.
- `grow64`: excess in BOTH the fill and the free interval (free-interval user
  ≈ +22/+23 ms, fill user positive as well; free-interval minor faults 281 vs
  1). The P421 free window also contains the existing
  `/proc/self/smaps` sampler work, which the P324-style timed window excludes.
- No function-level cause is established for either interval (P425 §13
  unknown 1). The P292 whole-process Ir ratios explain grow64 fully and
  growmix/wild only partly, with simulated-cache suspects, but no
  free-interval-restricted instruction profile exists.

This document does not claim any cause. It prepares the tool that could
establish or refute instruction-cause hypotheses *inside the free window
only*.

## 2. Mechanism: Callgrind toggle-collect on two non-inlined judge markers

Proposed Callgrind invocation shape (per profiled invocation, on the
diagnostic judge binary):

```
valgrind --tool=callgrind \
    --collect-atstart=no \
    --compress-pos=no \
    --toggle-collect='*callgrind_free_growmix_interval*' \
    ./vj-diag growmix <arm> 1 0.125
```

and `*callgrind_free_grow64_interval*` for the grow64 job. Properties:

- `--collect-atstart=no` starts collection OFF; the toggle switches it on at
  marker entry. Collection stops when the toggle function returns (Callgrind
  toggles are entry/exit symmetric for the matched function), so the window
  is marker-entry → marker-return, synchronous, in-process, no watcher.
- The toggle pattern is a WILDCARD SUBSTRING matched against the symbol
  table; the marker functions are `#[inline(never)]` with the unique names
  `callgrind_free_growmix_interval` and `callgrind_free_grow64_interval`
  (exact proposed names). Matching a unique mangled-symbol substring avoids
  any `#[no_mangle]` / FFI / unsafe seam: Rust symbol identity is not needed,
  only uniqueness of the substring in the binary's symbols. The names are
  NOT exported with `no_mangle` unless the code worker decides it necessary;
  this design does not require it.
- `#[inline(never)]` keeps the wrapper a real frame so the toggle can fire on
  entry and exit, and keeps the marker out of the caller's cost.

### 2.1 P284 precedent — and its exact limits

The P284 experiment (RP2 owner phase) used this general idiom — toggle-collect
on a function made `#[inline(never)]` (`owner_alloc_timed`), matched by
wildcard substring — and documented inclusive callees from the resulting
profiles. P284 is HISTORICAL PRECEDENT that the idiom works in general; it is
NOT proof that this exact binary/build behaves the same. Specifically
UNVERIFIED until an owner-authorized run of this slot:

- optimized/LTO symbol identity: the source `[profile.release]` uses thin
  LTO and one codegen unit; whether both markers survive as exactly-one
  symbols with the expected substring in THIS binary must be checked by a
  symbol audit / smoke run before any series is accepted;
- toggle behavior (entry/exit symmetry, no double-arm);
- marker call accounting (`calls=1` per profiled invocation);
- inclusion/exit semantics (what Callgrind counts inside vs across the
  toggle boundary).
- P284's results are never cited as verifying this particular code.

### 2.2 Rejected candidates (with reasons)

1. **Valgrind client requests** (`VALGRIND_START_INSTRUMENTATION` /
   `..._STOP_...`): need an FFI/unsafe seam and a new dependency absent from
   the judge; rejected for this task's constraints.
2. **Marker file / slot-side watcher**: cannot synchronously delimit
   in-process boundaries with in-window instruction attribution; anything
   file-watch based observes the window only after it closed.
3. **`--collect-atstart=no` alone**: turns collection off at start but never
   creates a CLOSE boundary; there is no event to re-enable a toggle without
   a function to toggle on. Rejected alone; used only together with the
   marker toggle.

## 3. Judge changes (implemented — diagnostic-only, judge example files)

The judge-side diagnostic hooks are IMPLEMENTED (task #401; diagnostic-only,
no allocator runtime change). Actual file/function changes:

- `examples/g1_wild_judge/scenarios.rs`: `#[inline(never)]` marker
  functions named exactly `callgrind_free_grow64_interval`
  (`scenarios::callgrind_free_grow64_interval`, called from
  `scenarios::grow_fixed` when `callgrind_free_interval` is set and the
  `slow_path_diag::callgrind_free_gate` passes) and
  `callgrind_free_growmix_interval` (`scenarios::callgrind_free_growmix_interval`,
  called from the growmix path in `enabled.rs`). growmix wraps the shuffle
  + teardown (free) work between the existing fill/free boundaries; grow64
  wraps its P421 `post_last_allocation` → `post_last_free` work. Marker
  bodies contain ONLY the existing interval workload — never a phase mark
  and never a counter read — so the sefer and `mi` marker bodies stay
  symmetric and counters add no in-window Ir; the P421 start/end phase
  marks sit outside the Callgrind marker window.
- `examples/g1_wild_judge/enabled.rs`: bracket/snapshot of the EXISTING
  counters immediately OUTSIDE the marker (after the P421 start-boundary
  mark, before marker entry) and JSON handoff
  of the deltas as the appended `free_interval_counters` field with the
  ACTUAL nested shape emitted by the judge
  (`enabled.rs` result assembly, gated by
  `slow_path_diag::callgrind_free_gate` for grow64/growmix only):

  ```json
  "free_interval_counters": {
    "slow_path":    { ... exactly the 13 P371 slow-path counters, in
                       slow_path_diag.rs order: "slow_find_segment_calls"
                       index 0 ... "slow_find_impl_forced_rescue_calls"
                       index 12 ... },
    "flush_lookup": { "flush_canonical_calls", "flush_memo_misses",
                       "flush_own_cache_misses", "flush_bank_probe_calls",
                       "flush_bank_probe_hits", "flush_hash_find_bank_probe",
                       "flush_hash_find_fallback" },
    "scope": "within_callgrind_free_marker_after_p421_start_boundary_mark"
  }
  ```

  The snapshot also brackets the P421 `phase_deltas` marks, whose exact
  source label sequence per scenario is part of acceptance:
  growmix `fill_complete`, `free_complete`, `window_end`; grow64
  `post_last_allocation`, `post_last_free`, `window_end`. Counter snapshots
  happen outside marker entry/exit; the P421 END mark runs FIRST after the
  marker return (so the `phase_deltas` window closes at the original
  boundary without charging it counter-snapshot work), then the post
  snapshot follows, still outside the marker; no new counter sites; deltas
  are plain `checked_sub` and fail closed on decrease.
- `examples/g1_wild_judge/slow_path_diag.rs`: the counter snapshot/delta
  helper and the appended `free_interval_counters` JSON emission, plus the
  `callgrind_free_gate()` gate (`WJ_PHASE_DIAG` AND targeted scenario).
  No allocator runtime (`src/**`, `crates/**`) file changed; no defaults
  changed.
- `mi` calls the SAME marker (symmetric window), but reports
  `null` for all Sefer-specific counters (non-Sefer arm, P371 convention).
- P421 phase labels are UNCHANGED; the marker boundaries sit strictly inside
  the P421 start boundary and the P421 end-boundary hook (getrusage/smaps
  boundary work) stays OUTSIDE the Callgrind marker window — implemented in
  the judge hooks above: the end-boundary work runs as the FIRST action
  after marker return (before the post-marker counter snapshot),
  and before the later window_end hook / timer stop
  (`phase_diag::mark_window_end` in `enabled.rs`), never inside
  the marker.

## 4. Slot design (`p426_slot.yml`)

Derived from the p418/p421 slot structure. MANUAL ONLY:
`on: workflow_dispatch`, no PR trigger, no `if:` PR conditions; activation by
an OWNER on a one-shot branch copying the draft over
`.github/workflows/g1-leafpool-paired.yml` (the same activation recipe the
p418/p421 slots document). This docs change never touches `.github/`.

- Matrix `scenario: [growmix, grow64]`; ONE job per scenario; ONE selected
  Linux host per job (`runs-on: ${{ inputs.runner }}`); SEPARATE per-job
  records; jobs and hosts NEVER pooled.
- TWO distinct builds, separate `CARGO_TARGET_DIR`s (P404/P410 lesson):
  - CLEAN binary: `production internals`, `WJ_PHASE_DIAG` explicitly unset
    at build time. Supplies the whole clean paired-time series.
  - DIAG binary: build-time `WJ_PHASE_DIAG=1` plus
    `production internals bench-internals alloc-decommit` (matching
    P418/P421). Supplies the Callgrind series and the diagnostic JSON.
- CLEAN timed pair, SEPARATE from anything else: 20 rotated sefer/mi
  repetitions at scale 1, ONLY the clean binary, no diagnostic env. Only
  these records may support any time statement.
- Callgrind series: diag binary only, scale 0.125 (the P380 profile scale),
  2 reps per arm, arms rotated so each arm leads exactly once (leader mapping
  written to `diag_order.txt`, read by the tools from THAT file / filename
  parity, never from record fields). Callgrind is never a time source.
  Four Callgrind `.out` files per job (2 arms × 2 reps).
- Host/tool/build identity recorded per job (`machine.txt`: host, rustc, CPU,
  THP mode, `Cargo.lock` sha256, binary sha256s).
- Artifacts: raw Callgrind `.out` files and judge JSON records archived
  per job.

## 5. Acceptance per (scenario, arm, rep) — fail closed

Per profiled invocation the strict parser + digest
(`p426_slot_tools.py`, parser/oracle module `p426_callgrind.py`)
require ALL of:

1. The exact marker symbol (`callgrind_free_<scenario>_interval`) appears
   exactly once in the profile; its aggregated calls value, counted from
   EXPLICIT, successfully parsed `calls=<n> ...` call records whose callee
   is the marker ONLY, is exactly `1`, and its own self Ir is > 0. A bare
   `cfn=<marker>` with no `calls=` line contributes NOTHING (no implicit
   1) and therefore fails the == 1 check; records aggregate across parent
   contexts (two `calls=1` records => 2, which fails); an explicit
   `calls=` line that is not syntactically valid (e.g. `calls=garbage`,
   `calls=<n>` with no target positions, or a token-count mismatch) is a
   HARD parse failure, never an ignored unknown directive. For ALL
   identity accounting the required record shape is
   `calls=<n> <exact-position-list>`: the target position list is
   REQUIRED on every explicit `calls=` record (Callgrind's implicit one
   applies only to general call-graph semantics, never to these counts).
2. Collected total Ir inside the window is > 0.
3. The raw header declares the Ir event (`events:` includes `Ir`) and a
   REQUIRED, non-conflicting collected total: at least one of
   `summary:`/`totals:` MUST be present, a duplicate declaration of either
   is rejected, and if BOTH are present they must be equal. All costs are
   parsed as Ir instruction counts. The parser supports the real
   Callgrind text format (P395 §"position-accurate"; P253 `cob=`
   precedent): header `version:`/`creator:`/`pid:`/`cmd:`/`part:`/`desc:`/
   `positions:`/`events:`/`summary:`/`totals:`; body `ob=` (caller object
   context; `cob=` is the distinct CALLEE object context of the NEXT call
   record, consumed by it, so a call without `cob=` keys the callee in the
   caller's object; functions are keyed by (object, name), so the same
   spelling in distinct objects stays distinct and is never merged),
   `fl=`/`fi=`/`fe=`, `cfi=`/`cfl=`, `jump=`/`jcnd=`, `fn=`, `cfn=` in
   BOTH compressed `fn=(id) name` / `cfn=(id) name` form — a first
   occurrence BINDS the id (bind EXACTLY ONCE; bare `(id)` usages may
   forward-reference the definition and resolve against that single
   binding, so a later conflicting definition can never re-bind an
   earlier edge) — and plain uncompressed `fn=name`/`cfn=` form; fn/cfn
   share ONE compressed-id namespace and ob/cob share the OBJECT
   namespace (exactly as the real callgrind writer emits them; the two
   namespaces are never mixed, so no fn/object id collision can occur);
   `calls=<n> <exact-position-list>` with the target position list
   REQUIRED and validated as exactly pos_count valid position tokens (a
   bare `calls=<n>` with no target positions, a token-count mismatch, or a
   malformed position token is a HARD parse failure), and
   the FOLLOWING cost line as the callee's INCLUSIVE cost (never the
   caller's self cost; `calls=` is optional after `cfn=` — the parser
   records whether the count was explicit and keeps the implicit 1 for
   graph/reachability purposes, but the ORACLE counts marker calls AND
   impl calls from
   explicit `calls=` records ONLY, per §5 item 1 and item 3); a cost line is EXACTLY
   pos_count position tokens
   (decimal, HEX absolute `0xcf950` as in the real P380 profiles,
   relative `+N`/`-N`, or `*`) + up to len(events) event tokens —
   trailing zero event counters may be OMITTED (real callgrind emits e.g.
   a bare `* *` cost line after `jump=`/`jcnd=` lines) — and event
   tokens are plain NON-NEGATIVE decimals only — signed tokens are never
   events (a `+777`/`-777` net-zero pair is rejected). Compressed-name
   syntax follows the format spec exactly: only `(digit+)` is a
   compressed reference (a real name like `(below main)` is a plain
   name). A malformed pending
   call structure fails: a `cfn=` — with or without an explicit `calls=` —
   must be IMMEDIATELY followed by its inclusive cost line, so a second
   `calls=`, an interrupting `fn=`/`cfn=`, a `cob=` re-target of the
   pending record, and pending cfn=/calls= state at EOF all fail.
   Unknown metadata/directive tags are skipped, never a fatal unrecognized
   record: unknown `word=` body tags and unknown `word: value` HEADER
   metadata keys (optional Callgrind keys and arbitrary names) in the
   beginning/header section are both skipped; the missing-Ir check is NOT
   weakened (an events header without Ir remains a HARD failure — unknown
   event units are never interpreted). A malformed explicit `calls=` line
   (`calls=garbage`, or `calls=<n>` with no target position list) is a
   hard failure, never skipped as an unknown
   directive. The selftest additionally parses the
   committed REAL P380 profile
   `docs/perf/p380/results/profile/cg/growmix-sefer.out.gz` (read-only,
   stdlib gzip, parse_callgrind ONLY — the marker/sanity oracle is NOT
   applied to that unrelated whole-process profile) as grammar evidence
   that the parser accepts a REAL existing profile; this is explicitly
   NOT a new measurement. The slot additionally passes
   `--compress-pos=no` explicitly in BOTH the smoke and the series
   Valgrind commands, so a correct parse never depends on compression
   settings. NO nanosecond/time inference anywhere.
3a. INDEPENDENT WINDOW ORACLE (parsed profile alone, no judge counters;
    fail closed): the marker symbol matches exactly ONE distinct (object,
    fn name) key; the marker's aggregated parent-side calls value —
    counted from explicit, successfully parsed `calls=` records whose
    callee is the marker ONLY (no implicit 1; records aggregate across
    parent contexts) — is
    exactly 1 and its self Ir is > 0; the call graph built from
    `cfn=`/`calls=` records must contain EVERY positive-self-Ir function
    either as the marker or as a function REACHABLE from it through
    `calls>0` records (under toggle-collect any other positive cost lies
    OUTSIDE the window and fails, naming the function and its Ir; a
    `calls=0` record NEVER creates reachability); the sum of all
    per-function self Ir must EQUAL the `summary:`/`totals:` Ir (tolerance
    0); the marker's INCLUSIVE cost (self Ir + recorded inclusive Ir of
    its direct `calls>0` records) must EQUAL the collected total Ir
    (tolerance 0); the calls=0-implies-zero-inclusive check (a `calls=0`
    record with positive inclusive Ir fails); per-call-site inclusive
    costs are POSITION-SPECIFIC and deliberately NOT equality-checked
    against any computed nested callee cost — no full per-call
    reconciliation is claimed; a pending call record (`cfn=` with or
    without an explicit `calls=`) must be IMMEDIATELY followed by its
    cost line: an interrupting `fn=`/`cfn=` or a `cob=` re-target of the
    pending record fails; a `calls>0` record with a zero inclusive cost
    is not rejected (position-specific);
    sanity bound: the UPPER bound window Ir <= 10^12 holds for EVERY
    profile; the LOWER bound 10^5 holds for every REAL profile. The only
    exception is the selftest path: an EXACT reserved creator constant
    (`callgrind-3.22-synthetic-fixture`) explicitly allowed via
    allow_synthetic=True lowers the bound to >10^3. There is NO
    user-controlled substring opt-out: a real file claiming
    `not-synthetic` still gets the real bound, and `parse`/`digest` of any
    user-supplied file never pass allow_synthetic=True. These bounds are
    truncation/corruption guards, NOT performance thresholds.
4. The judge record carries ACTUAL scenario/arm/rep/scale fields (scale
   never omitted), an exact counters `scope`
   (`within_callgrind_free_marker_after_p421_start_boundary_mark`; any
   unknown/wrong scope fails), the exact 13 `slow_path` + 7 `flush_lookup`
   counter keys (values actual non-bool non-negative integers; ALL null for
   `mi`), and the exact P421 `phase_deltas` source label sequence for its
   scenario (`fill_complete`/`free_complete`/`window_end` for growmix;
   `post_last_allocation`/`post_last_free`/`window_end` for grow64) —
   confirming the Callgrind marker changes did not alter that sequence.
5. Sefer arm: the exact same-window identity (P395 §5.1.1, P371
   conclusion) `find_calls_delta + rescue_delta == cg_impl_calls` MUST
   hold on BOTH sides, where the deltas come from the record's nested
   `free_interval_counters.slow_path` (same window as the Callgrind
   toggle) and `cg_impl_calls` is the parser's exact MARKER-WINDOW call
   count for the unique `find_segment_with_free_impl` symbol substring,
   counted from EXPLICIT `calls=<n> <exact-position-list>` records ONLY —
   a bare `cfn=<impl>` with no `calls=` line (the format's implicit one)
   contributes NOTHING and never proves presence; the implicit 1 remains a
   general call-graph concept only.
   ABSENCE MAPS TO ZERO: a lack of an explicit `calls=` record for the impl symbol
   inside the confirmed marker window means cg_impl_calls = 0 — there is
   NO mandatory-presence requirement (presence in self-Ir only is also
   just zero). The identity is checked REGARDLESS of record presence and
   covers the zero case: with the §5 item 3a window oracle green, 0 + 0
   == 0 PASSES (also with no window impl record at all); a nonzero delta
   against a zero window `calls=` count — and zero deltas against a
   nonzero count — FAIL. An impl record whose parent lies OUTSIDE the
   marker context never contributes calls, never proves presence, and
   never proves a zero identity (scoping is asserted, not assumed).
6. `mi` arm: all `slow_path` and `flush_lookup` counters in
   `free_interval_counters` are `null` and the profile contains zero calls
   to the Sefer impl symbol (the symbol may be absent for `mi`).
7. Wrong scenario / arm / repetition / scale in the record or filenames, or
   duplicate JSON keys anywhere, fails.

Fail-closed list: absent, ambiguous (multiple (object, fn name) keys
containing the marker substring) or duplicate marker symbol, aggregated
explicit marker `calls` 0 or
> 1 (including two complete call records to the marker), malformed explicit
`calls=` (e.g. `calls=garbage`, or `calls=<n>` with no target position
list), malformed pending
call structure (duplicate `calls=`, interrupted, pending at EOF), missing
or conflicting or duplicate `summary:`/`totals:`, zero
window or marker Ir, signed or non-decimal event tokens, malformed position
or calls-target tokens, positive self Ir outside the toggle window (caller or
any function unreachable from the marker), self-Ir sum vs totals mismatch,
marker-inclusive vs total mismatch, calls=0 record with positive inclusive
Ir, real-profile sanity-bound violation (both ends; no substring
opt-out),
missing diagnostic fields, wrong/unknown counters scope, wrong counter key
sets or bool/non-integer values, wrong or missing
`phase_deltas` sequence,
nonzero Sefer identity deltas with NO window impl record (absence maps to
zero; an impl record outside the marker context never contributes), zero
deltas against a nonzero window impl record, identity
mismatch (both directions, including zero vs nonzero), non-integer
`scale`/missing `scale`, unit errors, duplicate keys.

## 6. Reporting rules

- Report ALL observed self-Ir by (object, function) inside the collection
  window, across arms and reps, plus total window Ir, the per-window ratio
  `sefer/mi` (unitless), impl call counts, and the same-window counters.
  The table is keyed by (object, function name): the SAME function name in
  two distinct objects is printed as two distinct entries (the object is
  shown whenever a name collides across objects) and is never overwritten
  or merged; for EVERY profiled arm/rep the digest asserts that the sum of
  the table entries equals the collected total Ir.
- UNITS ARE EXPLICIT AND PRESERVED: `Ir` = instruction count (not time, not
  ns, not cycles), `calls` = integer call counts. The root judge `ops` field
  is the scenario's TOTAL alloc/free/realloc operation count — a CONTEXT
  value only. It is NOT a count of free operations inside the Callgrind
  window, and NO per-op (Ir/op) normalization is computed or claimed: the
  number of free operations inside the toggle interval is NOT measured by
  this slot and is never inferred from the root `ops` count. Cross-rep
  agreement of the root `ops` value is enforced as a consistency check
  only.
- No GO/NO-GO numeric threshold is introduced by this slot (§8).

## 7. What Callgrind CANNOT show (stated up front)

- No elapsed time, no hardware stalls, no cycle counts, no cache/TLB
  causality, no single-hot-cause guarantee: an Ir excess only says where
  instructions are retired in the window, not that they cause the wall/user
  time gap on real hardware.
- No cross-host pooling: windows from different jobs/hosts are never combined.
- No clean timing: the profiled binary is the instrumented diagnostic build
  at scale 0.125, which differs in build and scale from the clean timed
  binary at scale 1. Instrumentation and scale differences are never washed
  out; profile values are diagnostic-only.

## 8. GO/NO-GO: inherited verbatim, applied to a LATER candidate only

The slot declares NO GO/NO-GO of its own. The P425 §10 GO/NO-GO bullets are
inherited VERBATIM and apply to a LATER runtime CANDIDATE (P380 §7 origin,
"GO thresholds and decision protocol", adopted from P358/P372 §6.2) — never
to this Callgrind-only diagnostic profile, which has no candidate and no
paired-time arm to evaluate:

> - **GO (parity), per scenario/host cell:** paired sefer/mi time ratio with the
>   candidate enabled has 95% upper bound ≤ 1.1 (point ≤ 1.1 required), with the
>   `ctl/b` control interval containing 1. Cells: the five small scenarios
>   (`grow64`, `growmix`, `regrow`, `wild`, `phase`), plus `large`/`vecgrow`
>   no-regression controls within control noise.
> - **Peak RSS guard, per cell vs base `b`:** breach only when
>   **ratio > 1.10 AND delta > 64 MiB** (P380 §7 phrased as pass = ratio ≤ +10%
>   OR delta ≤ +64 MiB; the OPEN_ITEMS #387/P419 text uses the breach form).
> - Rows per host, never pooled. Any flush-path candidate additionally needs the
>   L-4 and partial-prepare oracles green (P380 §7).

(P380 §7 source text, `P380_G1_SMALL_GAP_PARITY_STUDY.md` §7: parity 95%
upper bound ≤ 1.1 with `ctl/b` containing 1; RSS guard ratio ≤ +10% OR delta
≤ +64 MiB; activation/oracle requirements for flush-path candidates; all
rows per host, never pooled.) A future variant that emerges from this
profile's evidence must satisfy these bounds on clean paired time before any
GO; a NO-GO of the profile itself is not defined and not needed.

## 9. Digest self-checks (no invented thresholds)

The committed digest asserts only structural/consistency facts:

- raw event header includes Ir; `calls` values are integers; the marker's
  calls value is counted from explicit, successfully parsed `calls=`
  records only (no implicit 1) and must aggregate to exactly 1;
- per-function self-Ir sums do not exceed the collected Ir total (consistent
  parser accounting), and the printed self-Ir table — keyed by
  (object, function name) so same-name functions in distinct objects are
  accounted separately — sums EXACTLY to the collected total Ir for every
  profiled arm/rep;
- the §5 identity is exact (both sides, including the zero case, with
  absence mapping to zero); window Ir
  is nonzero; the reported statistic is the MEDIAN OF THE PER-REP PAIRED
  window-Ir ratios sefer/mi — every pair is printed, the statistic is
  exactly named and UNITLESS (Ir / Ir; numerator = sefer window Ir,
  denominator = mi window Ir); Ir is an instruction count, NOT time, and
  all pairs come from ONE job on ONE host, never pooled (no per-op
  normalization — §6). The clean reducer keeps the (rep, ratio) link for
  every pair and sorts ratios ONLY on a copy to compute the median; every
  ratio's numerator (sefer) and denominator (mi) are named in the output
  headings. The selftest exercises the reducer on a synthetic series whose
  per-rep mapping is DELIBERATELY NONMONOTONIC in rep (a mere re-numbering
  of reps can no longer preserve the printed output): the printed
  `rep -> ratio` pairs and the exact median are asserted literally, a
  mislabeled-rep control (exchanged per-rep values) is verified to yield a
  DIFFERENT printed mapping, and a record whose embedded rep field
  contradicts its filename is rejected.

NO new numeric GO/NO-GO bound is introduced anywhere.

## 10. Owner questions (numbered, simple language)

1. Should this slot profile BOTH growmix and grow64 when dispatched
   (recommended: growmix first — its whole gap sits in the free window — but
   the slot is prepared to run both scenarios), or should the slot spend
   only the growmix budget first and defer grow64?
2. If the Ir excess turns out to be spread across many functions instead of
   one dominant function, what is the next step? (This design does NOT
   pre-select a single function as "the cause" — that choice would be
   arbitrary — and asks the owner how to proceed: aggregate by subsystem,
   gather a second window/oracle, or stop.)
3. Does this measurement, if it names an instruction-side cause, close any
   part of the small G1 gap to mimalloc — or is it diagnostic-only evidence
   until a runtime candidate is designed and separately measured against the
   P425 §10 / P380 §7 bounds?

## 11. Unverified-until-run list (complete)

Optimized/LTO symbol identity of both markers in THIS binary (thin LTO, one
codegen unit — `#[inline(never)]` + unique name still needs an in-binary
symbol audit/smoke in a later owner-approved run); toggle entry/exit
behavior; marker `calls=1` accounting; inclusion/exit semantics at the
toggle boundary; the exact free-window op counts at scale 0.125. Despite
P284 precedent, none of these is claimed verified by this document.
