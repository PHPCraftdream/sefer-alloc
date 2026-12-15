# P432 free-window residual research (task #432) — research / design only; no runtime code and no default changed; Ir is an instruction count, not time

This document is research / design only; no runtime code and no default changed; Ir is an instruction count, not time. It explains, from evidence that already exists in this repository, what work plausibly remains inside the Sefer free window once whole-flush removal has moved the flush out of the timed window, ranks competing explanations, and proposes three bounded follow-up experiments. Nothing was measured, built, profiled or run to produce this document; no runtime code, default, feature, threshold or gate was changed by it.

## Scope and sources (read locally; repo-relative paths only)

Sources this note reads:

- `docs/perf/P428_SYMMETRIC_WINDOW_RESULTS.md` and
  `docs/perf/P428_SYMMETRIC_WINDOW_RESULTS_summary.csv` — the symmetric
  free-order-fold window families and the reducer-emitted decision phrase.
- `docs/perf/P433_P428_CALLGRIND_FUNCTION_TABLE.md` and
  `docs/perf/P433_P428_CALLGRIND_FUNCTION_TABLE_summary.csv` — the strictly
  offline per-function marker-window Callgrind table over the committed P428
  profiles. P433 is Sefer `sefer_off`/`sefer_on` only; the P428 archive
  contains no `mi` Callgrind profiles and the P426 `mi` profiles are never
  substituted (`docs/perf/P433_P428_CALLGRIND_FUNCTION_TABLE.md:17-20`,
  `:75-77`).
- `docs/perf/P426_GROWMIX_FREE_INTERVAL_CALLGRIND_RESULTS.md` — the earlier
  free-interval Callgrind window, a different slot commit with different
  binaries (`:40-47`), used here only as a pre-ablation contrast.
- The task #432 findings, as summarized in the premise of this document, for
  the structural shape of the free path.

Rules of evidence used throughout:

1. Structural code facts are labeled as code facts and are attributed to #432;
   nothing in this document measures anything.
2. Every measured result is referenced by a P433 block/line range, a P428
   block/line range, or the companion CSVs. No measured cell value and no
   derived value is restated here.
3. No percentage is used in this narrative, and no arithmetic is performed on
   any cited figure.
4. Ir is an instruction count and is never converted into elapsed time; the
   P433 blocks are generated from a diagnostic build at a reduced scale and
   say nothing about nanoseconds, cycles, cache or TLB behavior (`:12-20`,
   `:46-62`).

## How to read the P433 rows this note depends on

P433 reports, per (object, function) row: self Ir, incoming calls, self-Ir
share of the marker window, and self Ir per free. The per-free denominator is
the number of explicit `calls=` records to the judge's free symbol
`<g1_wild_judge::enabled::run::Run>::free` inside the window — not root
operations and not wall-clock time (`:36-41`).

Reading rules that matter for the residual question:

- The per-free column divides a row's self Ir by the **whole** free-call
  denominator, whatever that row's own incoming-call count is. A row entered
  less often than once per free therefore yields a *distributed cost per
  free*, not the price of one call to that function. Read such a cell as "this
  amount of the per-free budget is spent in this row", never as "this is what
  one lookup costs".
- The lane rows (`dealloc_fast::lane_second_chance`,
  `dealloc_fast::lane_bank_chance`) are **not pure lookup code**. A successful
  lane hit still performs kind/payload checks and the magazine push (#432), and
  that accept/push work is inside those rows' self Ir. No cell in P433 can be
  read as "the price of the memo or bank probe".
- `Run::free` is the judge's free entry point; `a_dealloc` is the judge's
  dispatch wrapper. `SeferAlloc::dealloc` is `#[inline(always)]`, so the Sefer
  arm's `a_dealloc` self Ir contains the inlined allocator free path and
  whatever that body inlines further, while the `mi` arm's free code is
  out-of-line and separate (`docs/perf/P426_GROWMIX_FREE_INTERVAL_CALLGRIND_RESULTS.md:94-101`).
  The two wrappers are not like-for-like.
- P433 has no `mi` column at all. Any per-free figure in P433 is a Sefer-arm
  figure, so no P433 cell can be used on its own to explain a Sefer-vs-`mi`
  difference.

Blocks used below (row ranges are the block header through the last row this
note cites):

- `growmix sefer_off rep1` — `docs/perf/P433_P428_CALLGRIND_FUNCTION_TABLE.md:81-144`;
  rep2 — `:145-207`.
- `growmix sefer_on rep1` — `:209-225` (header at `:209`; `Run::free`,
  `lane_second_chance`, `lane_bank_chance`, `a_dealloc`, `divert`,
  `free_magazine_full` rows inside that range); rep2 — `:272-287`.
- `grow64 sefer_off rep1` — `:337-414`; rep2 — `:415-492`.
- `grow64 sefer_on rep1` — `:493-513` (header at `:493`; `Run::free`,
  `a_dealloc`, `divert`, `free_magazine_full`/`full_fast`/`park`, lane rows
  inside that range); rep2 — `:554-574`.

Machine-readable copies of the same cells are in
`docs/perf/P433_P428_CALLGRIND_FUNCTION_TABLE_summary.csv` (columns include
`arm`, `repeat`, `self_ir`, `incoming_calls`, `free_calls_under_marker`,
`self_ir_per_free`), so every statement below can be checked without reading
the markdown tables.

## What remains in the Sefer free path per free, tiered

"After moving flush out of the timed window" means the ablation state used by
the F0/ON diagnostic: the freed block is diverted at the flush boundary and
the diverted blocks are returned after the timer (`P428:196`, `:2381`). What
is then left inside the window for each free is the following, in the order a
free actually traverses it.

**Tier 0 — judge-side entry and one payload touch.** The judged
`Run::free` reads one byte of the payload and then invokes the allocator
(#432). So every free carries at least one payload access before any allocator
metadata work begins, and the payload byte is part of the window by
construction. This tier is judge scaffolding, not allocator code, and P433
never attributes a share of any gap to it (`:22-44`).

**Tier 1 — heap memo exact-key/root hit.** The fast lane consults a heap-side
memo keyed on the exact block pointer/root. A hit is the cheapest outcome: no
bank probe, no ownership/hash fallback. This is where most frees are expected
to land in an ordered, single-class workload.

**Tier 2 — memo miss: own_cache, then bank.** On a memo miss the lane consults
the thread-local `own_cache`, and only if that misses does it probe the bank.
The two out-of-line functions `dealloc_fast::lane_second_chance` and
`dealloc_fast::lane_bank_chance` are the visible surface of this tier. Both
rows also contain the accept/push work of a successful lane hit, so this tier
is *memo-miss candidate routing plus acceptance*, not a pure probe price.

**Tier 3 — full ownership / canonical hash fallback.** Only when the cheaper
tiers fail does the route fall back to the owner-checked canonical hash
lookup. That lookup has **no separately attributable P433 row**. The row named
`SegmentTable::hash_find_after_bank_probe_hit` (`growmix sefer_off` at `:97`)
is not this fallback: per #432 it is a single `hash_find` inside the
flush-candidate lookup (`canonical_base_of`) after a bank-probe hit, compiled
only in a `bench-internals` build and run only while a flush-lookup window is
open (`segment_table_impl.rs:851-888`). It prices the flush-window
bank-probe-hit subset of one lookup, not the full canonical fallback of a
current free. Because the flush no longer runs inside the window in `sefer_on`,
that flush-scoped row cannot form there (`:209-225`, `:272-287`, `:493-513`,
`:554-574`), so its absence is structural and says nothing about how often or
at what cost a free reaches the canonical hash. An absent row is never a
measured zero (`P426:102-112` states the same absence rule for an absent frame
row).

**Tier 4 — per-free acceptance and magazine push, then the periodic
magazine-full path.** Every successful lane hit ends with kind/payload checks
and a magazine push. The push is genuinely per free. Magazine **full**
servicing is not: `HeapCore::free_magazine_full`,
`free_magazine_full_fast`, `free_magazine_park`, `park_overflow`,
`depot_park`, `depot_decay` run once per *magazine-full event*, and
`diag::flush_ablate::divert` runs once per *flush event* that would otherwise
have flushed. That event-level scope is directly checkable in the generated
table: in `growmix sefer_on` the incoming-call record on the `divert` row is
the same as the incoming-call record on the OFF-state
`AllocCore::flush_class_internal` row (compare `:91` with `:224`), and the same
relation holds for `grow64` (compare `:349` with `:505`). One diversion
per flush event, not one per free.

**Tier 5 — diagnostic recording and counters (diagnostic build only).** In the
ablation state the route also records diverted blocks for later replay, and
the bench-internals build keeps diagnostic counters. The P428 replay figure is
taken after the timer and outside the decision (`P428:2126`, `:3439`), and
P433 explicitly does not separate replay-buffer write cost from the real free
route inside the window (`:54-57`). The release-state-byte transition helper
is a no-op without misuse-checks, and the debug counters are bench-internals
diagnostics, not production work (#432). Tier 5 exists only in the diagnostic
build; it is part of what P433 measures and not part of the production
default.

So the distinction the ranking below leans on is: **per-free free-path work**
is tiers 0-2 plus the accept/push tail of tier 4; **periodic work** is the
magazine-full family and the flush/depot machinery, entered per event; and
**diagnostic scaffolding** is tier 5 plus whatever the ablation adds to the
per-free path.

## What the ablation visibly changed in the window

- `AllocCore::flush_class_internal` is present in both OFF blocks
  (`growmix` `:91`, `grow64` `:349`) and absent from all four ON blocks,
  while `diag::flush_ablate::divert` appears only in the ON blocks
  (`:224`, `:287`, `:505`, `:566`). The ablation really did move the flush out
  of the timed window and put a per-flush diversion in its place.
- The out-of-line lane rows are **state-invariant**: comparing the OFF and ON
  blocks, `lane_second_chance` and `lane_bank_chance` carry the same
  incoming-call records in both states (`growmix` `:93`/`:95` vs `:220`/`:222`;
  `grow64` `:357`/`:369` vs `:512`/`:519`). Per-free lane entry is not
  what the ablation changed, so the OFF-vs-ON window difference is flush,
  diversion and their inlined consequences — not the lane.
- `free_magazine_full` and the rest of the magazine-full family are present in
  **both** states (`growmix` `:98-101` vs `:226-229`; `grow64` `:350-353`
  vs `:507-510`). Magazine-full servicing therefore survives the
  flush ablation: it is part of the remaining measured free work, and it is
  entered per magazine-full event.
- In `grow64` neither state shows a `hash_find_after_bank_probe_hit` row; that
  row is the flush-scoped bank-probe-hit lookup shim (Tier 3 above), so its
  absence bounds only that sub-slice and says nothing about canonical-hash
  frequency or cost. The out-of-line lane rows carry only a handful of entries
  relative to the free-call denominator (read the `incoming_calls` column at
  `:512`, `:519` against `free_calls_under_marker`). The grow64 per-free cost
  therefore cannot be sitting in those out-of-line lane rows; it must be in
  `Run::free` plus the inlined body inside `a_dealloc` (`:503-504`, `:564-565`)
  plus magazine servicing. This is the single sharpest structural signal in
  the available evidence.

## Pre-ablation contrast (P426) — and why it is not a baseline

P426 measured a free window that still contained the flush: its narrative
describes the growmix Sefer window as dominated by
`AllocCore::flush_class_internal`, with the deallocation lane rows,
`a_dealloc`, the flush-scoped hash-lookup row
`SegmentTable::hash_find_after_bank_probe_hit` (the bank-probe-hit shim, not
the full canonical fallback), and the `free_magazine_*` rows next
(`P426:69-101`), and the string
`flush_ablate::divert` appears nowhere in that report. P426 is also a
different slot commit, a different binary pair and a different archive from
P428 (`P426:40-47`).

Consequences:

- P426 is **not** "the P428 window plus flush", so it cannot be subtracted
  from a P428 figure and must not be used to price flush. It is useful only as
  a contrast in *window content*: before the ablation the flush row and the
  flush-scoped hash-lookup row were visible in the window; after it, the flush
  row is gone, a divert row has appeared, and the lane rows look the same.
- P426's `mi` arm existed at that commit; P428's archive has no `mi` Callgrind
  profile and the P426 profiles are never substituted (`P433:17-20`). A
  Sefer-vs-`mi` instruction-count comparison does not exist in the P428/P433
  material, and this note does not manufacture one.

## Observed facts that bound the residual (no figures restated)

- The P428 F0 (fold-OFF) decision, emitted verbatim by the imported reducer
  for both scenario jobs, is: `verdict: INSUFFICIENT: with valid oracles,
  unchanged route and non-tripped corrected RSS, whole flush removal does not
  reach window parity` — growmix at `P428:170-177` (verdict line `:176`),
  grow64 at `P428:2355-2362` (verdict line `:2361`). The bound relation inside
  the parenthetical is printed only there and in the CSV; it is not repeated
  here.
- The same blocks record that the oracle side conditions held when that
  verdict was reached (valid oracles, unchanged route, corrected RSS not
  tripped), which is why the statement is about insufficient *window parity*
  rather than about an invalid run.
- P428 states plainly that the **cause** of any residual gap is not
  established by these data, and that the two scenario jobs are never pooled
  or cross-compared (`P428:109-126`).
- F0 is the fold-OFF primary state: the fold helper is not invoked in the
  marker body, so whatever the F0 residual is, it is not symmetric
  fold-recording cost (`P428:50-57`).
- growmix applies shuffled/mixed classes to the frees in the window; grow64
  frees are ordered and single-class (#432). That difference is visible in the
  table only through which rows exist: growmix ON keeps the lane rows while
  the flush-scoped hash-lookup row does not form (it exists only in the OFF
  growmix block at `:97`), and grow64 ON keeps lane rows with tiny entry counts
  and the per-free cost sits in the inlined path. Workload shape is therefore
  a first-order confound when comparing the two scenarios' residual stories.
- The summary CSVs are the machine-readable form of every figure referenced
  above: `docs/perf/P428_SYMMETRIC_WINDOW_RESULTS_summary.csv` (window and
  decision families) and
  `docs/perf/P433_P428_CALLGRIND_FUNCTION_TABLE_summary.csv` (per-function
  rows).

## Ranked hypotheses (evidence, then explicit confirming and refuting criteria)

Ranking is by how much of the remaining per-free work the hypothesis can
explain *given the tables as they stand*, not by measured magnitude. No
hypothesis is ranked by a number computed for this note.

### H1 (highest) — the growmix memo-miss route, including its probes and accept work

Claim: in growmix the residual per-free cost is dominated by frees that do not
hit the exact-key memo, so they traverse own_cache, then the bank, and pay the
lane's kind/payload checks and push there.

Evidence for:

- growmix is shuffled and mixed-class (#432), which is exactly the workload in
  which an exact-key memo is expected to miss more often; grow64, which is
  ordered and single-class, does not show the lane rows carrying per-free work
  (`P433:512`, `:519`).
- The growmix ON blocks list `lane_second_chance` and `lane_bank_chance` as
  substantial window rows (`:220`, `:222`, `:283`, `:285`). They list no
  `hash_find_after_bank_probe_hit` row, but that row is only the flush-scoped
  bank-probe-hit hash shim, so its absence is not a canonical-fallback
  measurement. P433 has no separately attributable `lane_miss`,
  `dealloc_routing`, `owned_block_of` or canonical owner-hash row in its ON
  profile, so the table does **not** establish that the residual sits at the
  memo/own_cache/bank tier rather than at the canonical-hash tier: the
  canonical fallback's frequency and cost are not established by it. H1 rests
  on the lane rows' size, not on any hash-row absence.
- The lane rows are numerically large per free but contain push/accept work as
  well (#432), so even a large lane row is compatible with the memo-miss story
  and with its alternative (see H2/H3). This is a real ambiguity, not a
  confirmation.

Would confirm:

- a tier accounting (see experiment E1) showing that an appreciable share of
  growmix frees leave the memo tier and enter own_cache, and from there a
  further appreciable share enter the bank; and
- a perturbation that raises memo-hit rate on the same workload and route
  (larger/associative memo, or a reordering that improves exact-key reuse)
  lowers the free-window per-free cost while class mix, replay and route
  checks stay intact.

Would refute:

- tier accounting showing growmix frees are overwhelmingly memo hits, so the
  lane rows' Ir must be accept/push work rather than miss routing; or
- no free-window change when memo-hit rate is raised at unchanged route and
  workload, which would place the residual in tiers 4-5 instead.

### H2 (second) — grow64's inlined common free path plus magazine servicing

Claim: for grow64 the residual is the ordinary fast-lane body itself —
`Run::free` plus the inlined free path inside `a_dealloc` — together with
per-free magazine push and per-event magazine-full servicing. There is no
mystery path; there is an inlined body whose cost the table cannot decompose,
on a single class, with magazine-full events recurring throughout the free
stream.

Evidence for:

- grow64 ON lists no `hash_find_after_bank_probe_hit` row in either state
  (`:493-552`, `:337-414`); that row is the flush-scoped shim, so its absence
  bounds only that sub-slice and not canonical-hash work. Its out-of-line lane
  rows are entered rarely relative to the free-call denominator (`:512`,
  `:519`). The per-free cost is therefore inside `Run::free` (`:503`) and the
  inlined body in `a_dealloc` (`:504`).
- `free_magazine_full`, `free_magazine_park` and `free_magazine_full_fast` are
  present in the ON window (`:507-509`) and in the OFF window
  (`:350-353`), so magazine-full servicing is inside the measured
  per-free budget and is not removed by the flush ablation.
- P426 already documented that `a_dealloc` is judge dispatch plus the inlined
  allocator free path for the Sefer arm and warned that it is not like-for-like
  with anything on the `mi` side (`P426:94-101`); P433 inherits exactly that
  row shape.

Would confirm:

- an instruction/address-level decomposition (see the alternative experiment)
  showing the inlined free-path body accounts for the bulk of the grow64
  `a_dealloc` self Ir; and
- an experiment that changes only magazine-full frequency or servicing cost
  (magazine depth, park policy) at fixed class mix, route and replay, and
  moves the free-window per-free cost in the expected direction.

Would refute:

- a decomposition showing the inlined body is small and the window is carried
  by rows that are not the free path (for example diagnostic recording), or
- no movement when the magazine-full path is perturbed at unchanged route and
  workload — which would demote magazine servicing and push H3 up.

### H3 (third) — ablation and diagnostic recording overhead (divert/replay and counters)

Claim: a non-trivial part of the measured remaining window is diagnostic
bookkeeping introduced by the ablation itself: the divert record, the replay
buffer write, and the bench-internals counters.

Evidence for:

- the `divert` row exists only in the ON blocks and is listed coarsely high in
  both scenarios (`:224`, `:287`, `:505`, `:566`); it is a pure diagnostic
  construct with no production counterpart;
- P433 states outright that it does not separate replay-buffer write cost
  from the real free route (`:54-57`), and P428 takes its replay figure after
  the timer (`P428:2126`, `:3439`) — so the in-window replay write is measured
  by neither, and its size inside the window is unestablished;
- the diagnostic build carries `bench-internals`, `alloc-decommit` and
  `WJ_PHASE_DIAG=1` (`P428:157`), and the debug counters are bench-internals
  diagnostics (#432).

Evidence against:

- the divert row is entered once per flush event, not once per free, so on a
  large free count its per-free contribution is inherently spread thin; this
  is what makes H3 a *candidate* and not the leading explanation.

Would confirm:

- a paired accounting ablation (experiment E3) that removes or isolates only
  the selected bookkeeping, keeps the route and the replay complete, and
  narrows the free-window difference inside a narrow interval.

Would refute:

- the same paired ablation leaving the free-window difference essentially
  unchanged while route and replay checks hold; or a narrowing so wide that it
  cannot exclude "no effect".

### H4 (lowest confidence) — metadata locality (TLB/cache) or payload-touch interaction

Claim: part of the residual is not instruction work at all in the relevant
sense — it is memory-system behavior: metadata working-set locality differing
between arms or between scenarios, or the cost of touching the payload byte
(and warming it) interacting with the free path.

Evidence for:

- the judged `Run::free` reads a payload byte before invoking the allocator
  (#432), so every free has a payload touch whose cache/TLB consequences are
  outside the instruction count;
- the two scenarios differ in class shape (shuffled/mixed vs ordered/single),
  which changes locality by construction.

Evidence against / limits:

- P433 carries the `Ir` event only and states that no cache-miss, TLB or
  memory-stall counter was recorded (`:46-53`), so the available tables cannot
  support this claim at all. This hypothesis rests on the plausibility of the
  mechanism, not on evidence in the cited material.

Would confirm:

- a symmetric judge payload-byte-read ablation (experiment E2) changing
  free-window behavior on the same route, or a hardware-counter run on a
  capable host showing a locality-sensitive difference at fixed instruction
  path.

Would refute:

- E2 showing no change on either arm, or hardware counters showing no
  locality-sensitive difference; either outcome removes the reason to spend
  further effort here.

## What the available evidence does not establish

- It does not show that any of the above hypotheses is the cause. P428 says the
  cause of the residual is not established, and P433 is a static
  instruction-count breakdown, not an experiment.
- It does not price any lookup. Lane rows mix lookup and accept/push work; the
  per-free column spreads all self Ir over all frees.
- It does not bound the frequency or cost of the canonical owner-hash
  fallback: P433 has no separately attributable `lane_miss`,
  `dealloc_routing`, `owned_block_of` or canonical owner-hash row in its ON
  profile, and its one hash row is the flush-scoped bank-probe-hit shim.
- It does not compare Sefer with `mi` at the instruction level: there is no
  `mi` Callgrind profile in the P428 archive.
- It does not order the hypotheses by measured magnitude; the ordering above
  is an argument from route structure and row presence/absence.

## Three proposed follow-up experiments (proposed only — none run)

Each is deliberately bounded: judge-side or bench-internals only, no
production hot-path change, no new default, and no claim that survives the
experiment's own failure conditions.

### E1 — what existing read-only `dbg_*` snapshots can and cannot separate

Idea: take a snapshot of the existing read-only `dbg_*` bench-internals
counters **before and after** the marker window (after the timer, as P428
already does for its replay figure at `P428:2126`, `:3439`) and differ them.
That differencing yields partial, cumulative context only — Tier-1 hits and
misses, lane second-chance accepts, bank activity, and the flush-scoped
`hash_find_after_bank_probe_hit` row where it can form — and it does **not**,
on its own, partition each timed free into memo / own_cache / bank /
canonical hash. The existing counters cannot supply that partition:
`dbg_segment_memo_holds` is a single-address state predicate (does the memo
currently hold this base), not a hit count (`table_diag.rs:193-195`,
`segment_table_impl.rs:788-792`); the Tier-1 hits/misses count every mutable
`canonical_base_of_mut` caller, and the fast lane also bumps them from its own
routes (`counters.rs:262-296`, `mem_impl.rs:141-173`), so they are not
free-only memo behaviour; `dbg_lane_second_chance_hits` counts an accepted
free after **either** the own_cache or the bank route
(`dealloc_fast.rs:117-145`, `:198-199`); and the existing lookup diagnostic is
method-wide — it hangs off read-only `canonical_base_of` and needs per-thread
activation — with no free-only memo-miss outcome partition
(`lookup_diag.rs:21-111`). No snapshot or table currently reports how many
timed frees took the successful memo fast lane, and P433 carries no
separately attributable canonical-fallback row. A robust four-outcome census
therefore needs a proposed new non-mutating shadow path or separate
instrumentation run **outside** the timed region, and every check
(activation/thread scope, no double counting, route and replay oracles) must
pass before the numbers are trusted.

Bound and caveats:

- Snapshots only before/after the marker; nothing inside the timed region.
- **Overlapping counters**: a single free can be counted in more than one
  place (memo attempt, then lane accept, then push). Tier shares are therefore
  not additive without a pre-declared partition rule, and E1 must state that
  rule before reading the numbers.
- P433 already *is* the offline per-function baseline for these runs. E1 cites
  it rather than proposing a rerun of P433; the instruction-count side of the
  question is considered answered by the existing table.
- E1 speaks to tier routing only. It cannot price a tier in time.

### E2 — symmetric judge payload-byte-read ablation on both arms

Idea: in the judge only, add and remove a payload-byte read symmetrically on
the Sefer and `mi` arms of the same build, holding the workload, the route and
the replay checks identical. Compare the paired free-window behavior across
the two read states.

Bound and caveats:

- Judge-side change only; no allocator code, no default.
- **Confound to state up front**: the ablation changes both *touch* (a load
  from the payload) and *prewarming* (the line is brought in earlier or not at
  all), so a difference cannot be attributed to either mechanism alone. The
  experiment bounds the total effect; it does not split it.
- The existing workload/route/replay oracles must stay green, otherwise the
  comparison is invalid, exactly as the P428 route oracle gates its own
  decision (`P428:166`, `:194-196`).
- This is the cheapest available probe relevant to H4 and is worth running
  mainly to decide whether H4 deserves further budget.

### E3 — paired diagnostic-accounting ablation

Idea: in the diagnostic build only, remove or isolate *selected* bookkeeping —
the divert record, the replay write, or a named counter family — one at a
time, while preserving an equivalent route and a complete replay. Pair each
accounting state with its control on the same host and compare the free-window
difference.

Bound and caveats:

- Diagnostic build only; production code and defaults untouched.
- Required invariants: the route stays unchanged in the same sense the P428
  route oracle checks, and the replay stays complete, so that a change is not
  obtained by silently deleting real work.
- Interpretation rule stated in advance: a **narrow** interval that excludes
  no-effect supports H3; a **wide** interval limits the claim to "not
  resolvable" and must not be reported as support. Either result is a bounded
  answer.

### Alternative if a more faithful instrument is wanted

A tightly scoped instruction/address-level analysis on a diagnostic CI binary
— for example decomposing the inlined body inside `Run::free`/`a_dealloc`
rather than adding ablations — would be more faithful to H2 than E3, because
it inspects the actual inlined path instead of perturbing it. Such an analysis
must carry the same disclaimer as P433: it yields instruction-level
attribution only, and **no nanosecond attribution may be claimed from Ir**.

## Citation index

| Reference | What it supports here |
|---|---|
| `docs/perf/P428_SYMMETRIC_WINDOW_RESULTS.md:170-177` | growmix F0 decision block; verdict line `:176` quoted above |
| `docs/perf/P428_SYMMETRIC_WINDOW_RESULTS.md:2355-2362` | grow64 F0 decision block; verdict line `:2361` |
| `docs/perf/P428_SYMMETRIC_WINDOW_RESULTS_summary.csv` | machine-readable form of the window and decision families |
| `docs/perf/P428_SYMMETRIC_WINDOW_RESULTS.md:109-126` | cause not established; per-host/per-job bounds |
| `docs/perf/P428_SYMMETRIC_WINDOW_RESULTS.md:50-57` | F0 is fold-OFF; fold helper not invoked in the marker body |
| `docs/perf/P428_SYMMETRIC_WINDOW_RESULTS.md:166`, `:194-196` | route-unchanged gate; diverted blocks returned post-window |
| `docs/perf/P428_SYMMETRIC_WINDOW_RESULTS.md:2126`, `:3439` | replay figures taken after the timer, outside the decision |
| `docs/perf/P433_P428_CALLGRIND_FUNCTION_TABLE.md:209-225` | `growmix sefer_on` rep1 rows (`Run::free`, lanes, `a_dealloc`, `divert`, magazine) |
| `docs/perf/P433_P428_CALLGRIND_FUNCTION_TABLE.md:272-287` | `growmix sefer_on` rep2 rows |
| `docs/perf/P433_P428_CALLGRIND_FUNCTION_TABLE.md:493-513` | `grow64 sefer_on` rep1 rows |
| `docs/perf/P433_P428_CALLGRIND_FUNCTION_TABLE.md:554-574` | `grow64 sefer_on` rep2 rows |
| `docs/perf/P433_P428_CALLGRIND_FUNCTION_TABLE.md:81-144`, `:337-414` | OFF-state blocks used for the state comparison (flush and hash rows) |
| `docs/perf/P433_P428_CALLGRIND_FUNCTION_TABLE.md:36-41`, `:46-62`, `:75-77` | per-free denominator rule; no cache/TLB attribution; no `mi` profile |
| `docs/perf/P433_P428_CALLGRIND_FUNCTION_TABLE_summary.csv` | machine-readable per-function rows (`incoming_calls`, `self_ir_per_free`, ...) |
| `docs/perf/P426_GROWMIX_FREE_INTERVAL_CALLGRIND_RESULTS.md:40-47` | different slot commit and binary features; diagnostic arm instrumented |
| `docs/perf/P426_GROWMIX_FREE_INTERVAL_CALLGRIND_RESULTS.md:69-101` | pre-ablation window content; `a_dealloc` inlining reading rule |
| `docs/perf/P426_GROWMIX_FREE_INTERVAL_CALLGRIND_RESULTS.md:102-112` | absence is not a fabricated zero |

## What remains unknown

- No nanosecond cost per function, per tier or per free. Ir is an instruction
  count; the cited material contains no per-function time at all.
- No pure lookup price for the memo, own_cache or bank probe. The lane rows mix
  probe and accept/push work, and the per-free column spreads self Ir over the
  whole free-call denominator.
- No hardware attribution: no TLB, cache-miss, cycle or stall counter exists in
  the P428/P433 material, so no locality claim is supported there.
- No cause of the P428 residual is proven. The P428 decision says whole-flush
  removal is insufficient for window parity; it does not say why the remainder
  remains.
- No `mi` Callgrind counterpart in P428. The table is Sefer OFF/ON only, and no
  Sefer-vs-`mi` instruction-count statement can be made from it.
- No generalization beyond the direct G1 judge. These are direct
  `SeferAlloc` calls through the existing judge paths, not a
  `#[global_allocator]` application, and the bounds are single-platform,
  one-host-per-job.
