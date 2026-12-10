# P410 — Realloc-move THP minimum design (task #364 design; task #410 implementation)

Status: **software implemented (task #410), NOT measured**. The knob
`LargeCacheConfig::huge_page_realloc_min_bytes` exists in policy, config,
runtime and the advice call site; the judge `sefer_rmmin1` arm exists;
dedicated tests exist (`tests/p410_realloc_move_thp_min.rs`,
`tests/p410_realloc_move_thp_min_above_size.rs`). No performance
measurement, slot dispatch, or default change has been made. The slot draft
`docs/perf/p410/p410_slot.yml` is manual-dispatch only, not linked from
`.github/workflows`, and makes no measurements. Paths in this document are
repository-relative.

## 1. Objective and owner criteria

P353/P337/P405 established that:

- The Large-THP `MADV_HUGEPAGE` advice minimum (`huge_page_block_min_bytes`,
  default 8 MiB) applies to **every** eligible fresh Large mapping, including
  destinations born of a moving realloc (`ReservationOrigin::ReallocMove`).
  Lowering the global minimum to 2/4 MiB buys dense time but violates the
  owner RSS rule on sparse `large` (P353; item 162) — so the global minimum
  stays at 8 MiB.
- The x2 realloc chain moves 13 of 16 steps (2 Large ReallocMove moves) and
  the x1.25 chain moves 32 Small steps (P366 counters; deterministic on every
  merged record). The P405 slot (run `48442638932`) measured the allocator
  *without* any realloc-move advice change: warm x2 sefer/mi upper bound
  1.1399 (> 1.10, criterion NOT met); `sefer_rm1/sefer` warm 0.7534
  [0.7256; 0.7823] — flag-choice evidence only.
- The `rm1` hint activates on moving reallocs (exactly 1 advice attempt per
  x2 chain, P366/P405 oracle), but `rm1` also sets
  `ThpOrigins::ReallocMoveOnly`, i.e. it *switches origins off* for ordinary
  allocations at the same time as it lowers the minimum to 1 MiB. The two
  effects are confounded. No measured arm isolates a **realloc-move-only
  minimum** while fresh allocations keep the shipped 8 MiB / `Both` default.

P410 therefore adds, as a software lever whose adoption/enablement stays an
owner decision (task #410; unmeasured, OPEN on OPEN_ITEMS.md cards 161/162):

- **A dedicated minimum for `ReservationOrigin::ReallocMove` destinations**:
  `huge_page_realloc_min_bytes` (`Option<usize>`, default `None`),
  independent of `huge_page_block_min_bytes`. Candidate value: 1 MiB (the
  `rm1` value, what the judge's `sefer_rmmin1` arm sets);
  `None`/unset means "inherit `huge_page_block_min_bytes`" (= today's
  behavior, resolved at advice use); `Some(0)` is a valid zero minimum.
- **Zero behavior change when unset**: an unset knob is byte-identical to
  current main. There is no default change.

Owner criteria (numbers and flags only; the decision is the owner's, kept
OPEN on OPEN_ITEMS.md cards 161/162):

1. Timing: paired 95% interval **upper bound** of `sefer_rmmin1`/`sefer`
   <= 1.00 on `realloc_x2_warm` (no-regression; the 1.10 "parity with
   mimalloc" question of P405 is *not* re-asked by this design) — or, if the
   slot is run with an explicitly preregistered justification, <= 1.02 with
   that justification recorded in the slot YAML header (see §6).
2. Cross-allocator context (secondary, informational): `sefer_rmmin1`/`mi`
   on `realloc_x2_warm` — P405 already showed plain sefer misses the 1.10
   parity criterion warm (1.1399); this row records whether the rmmin lever
   moves Sefer toward mimalloc, it is not a GO gate.
3. Memory: the owner RSS rule, unchanged — breach iff median peak-RSS ratio
   vs `sefer` > 1.10 **AND** median delta > 64 MiB. A timing win with a
   breach is escalated, not a GO.
4. `sefer_rm1` stays separate row/flag-choice evidence, never a substitute
   (same rule as P405).

## 2. Observed repo mechanism this design builds on (implemented in task #410
on top of these invariants)

All of the following is verified behavior of current code/records; the design
reuses it, it does not redesign it:

- **Explicit origin threading** (`advise_fresh_large.rs`): the advice entry
  point receives the mapping origin as a `ReservationOrigin` parameter —
  `Alloc` for ordinary fresh allocations, `ReallocMove` for destinations of a
  realloc move (the allocator's own move leg, a foreign move leg, or a
  Small/medium→Large promotion). The origin is never inferred from size or
  pointer values. A P410 minimum knob hooks the *existing* origin value; it
  needs no new origin kind.
- **Origin filter runs before any branch that touches the mapping**:
  `ThpOrigins` filtering happens before the `Off` pin, the below-minimum
  `MADV_NOHUGEPAGE` pin and positive advice; a denied origin has no VMA, no
  ledger, no diagnostic and no budget effect. A P410 minimum must therefore be
  resolved *after* the origin filter but *before* the below-minimum pin
  decision, so a ReallocMove destination below the rmmin minimum keeps
  today's conditional-pin semantics (see first-wins below).
- **First-wins pin semantics (conditional, not unconditional)**: today a
  below-minimum mapping is pinned `MADV_NOHUGEPAGE` only when neither the
  smallest cache-eligible span nor the mapping's own reserved VA could serve
  the minimum (`can_serve_minimum` check, `advise_fresh_large.rs`); the `Off`
  mode pins unconditionally on Linux but not on Android (a later explicit
  positive publish must stay possible). Cache reuse and in-place growth never
  re-advise and never inherit a permanent no-THP VMA policy from these pins.
  P410 keeps exactly this asymmetry with the rmmin minimum substituted for
  ReallocMove-origin destinations. At the implemented call site
  (`advise_fresh_large.rs`, task #410) the effective minimum is resolved
  AFTER the origin filter and BEFORE the below-minimum pin decision as:
  `(ReallocMove, Some(min)) -> min`, everything else -> `tuple.min_bytes`
  — so `Alloc` destinations always keep the global minimum and an origin
  filter excluding `ReallocMove` makes the knob inert.
- **Write-once first-config tuple vs Stage B runtime policy (two-bank
  seqlock)**: the `LargeCacheConfig` THP knobs form a write-once tuple fixed
  by the first published config (`thp_tuple_conflicts` accounting separate);
  the Stage B runtime setter `SeferAlloc::set_huge_page_policy` publishes a
  whole versioned policy (mode, minimum, budget, gradient, extent, origins,
  and — task #410 — the realloc-move minimum) under a two-bank seqlock with
  monotonically increasing versions. The implemented knob travels BOTH ways:
  it is a first-config-tuple field (write-once, first wins) and a
  `HugePagePolicy` field (builder `.huge_page_realloc_min_bytes(N)`, accessor
  `.huge_page_realloc_min_bytes_value()`), so a runtime publication carries
  the value exactly like a first config does; whichever publishes first wins.
  The knob is encoded in the `ThpTuple` six-word format v2 (presence flag in
  word-0 bit 22, value in word 5 `w5`; a v1 five-word tuple decodes
  identically).
- **Per-origin advice-attempt counters** (bench-internals): `realloc_move`
  origin attempts are counted separately (P366/P405 records carry
  `realloc_advice_attempts` — exactly 1 on the rm1 x2 chains, exactly 0 on
  rm1 x1p25 where both Large destinations sit below 1 MiB
  (262,144 B < 1 MiB), `null` on ordinary sefer). P410's oracle reuses these
  counters unchanged: an activating rmmin arm must show the same
  attempt-oracle shape as `rm1` did (exactly 1 attempt per x2 chain; the
  262,144 B promotion destination returns before the attempt counter at the
  `advise_fresh_large` gate).
- **Deterministic realloc-counter oracle** (P366, held on all 360 merged
  P405 records): x2 chains — 16 calls, 3 in-place (steps 13–15 OPT-G grow
  in-span), 13 moves (11 Small + 2 Large ReallocMove), 2,359,232 B;
  x1.25 — 32 calls, 0 in-place, 32 Small moves, 384,352 B. The slot
  validator fails closed on any mismatch.

## 3. What is measured fact vs unknown

Measured (merged records only):
- P405 timing without the lever (warm x2 sefer/mi 1.1040 [1.0691; 1.1399];
  x1p25 0.2848 [0.2750; 0.2949]; cold informational 1.5506); no memory
  breach in any P405 scenario (largest mi ratio 3.93 with +15.6 MiB — fails
  the AND).
- P366/P405 move/advice counters and the exact per-origin attempt oracle.
- P353 threshold evidence (2/4 MiB global minima fail the owner RSS rule on
  sparse `large`), P353 `rm1` vecgrow-only activation.
- P337: ReallocMoveOnly @ 1 MiB made the measured x2 chains 0.50–0.58 of
  default sefer on P313 cells — narrow, no G1 workload, no RSS guard.

Unknown (this slot asks):
- Whether a realloc-move-only 1 MiB minimum, with ordinary allocations left
  at 8 MiB / `Both`, improves realloc-chain time **without** regressing the
  five G1 guard scenarios or tripping the RSS rule.
- Whether the effect (if any) differs from the confounded `rm1` arm.

## 4. Slot structure (see `docs/perf/p410/p410_slot.yml`)

Two slot kinds, both manual-dispatch only, one host per job, comparisons only
within a job:

1. **Realloc timing slot** — 3 jobs, one per scenario
   (`realloc_x2_cold`, `realloc_x2_warm`, `realloc_x1p25`), 40 paired
   repetitions × 4 arms (`sefer`, `sefer_rmmin1`, `sefer_rm1`, `mi`) on one
   bench-internals build per job; primary criterion pairs `rmmin1/sefer` and
   `rmmin1/mi`; `rm1` rows are flag-choice evidence only. One rotation order
   per rep over 4 arms, 160 measured records per job + 4 smokes.
2. **Guard matrix slot** — 5 jobs, exactly one per scenario (`large`,
   `large_dense`, `wild`, `phase`, `vecgrow`), 10 paired repetitions × 3 arms
   (`sefer`, `sefer_rmmin1`, `mi`; 30 records per job). No-regression
   criterion: `sefer_rmmin1`/`sefer` 95% interval upper <= 1.00 on every
   scenario; `large_dense` additionally reports `sefer_rmmin1`/`mi` (the
   item-162 gap context). If any scenario is preregistered with an
   <= 1.02 bound instead, the slot YAML header must carry the justification
   before dispatch (see §6). RSS rule in every job: ratio > 1.10 AND
   delta > 64 MiB (dual rule, both required).

The guard matrix requires judge arms/scenarios that already exist
(`large/large_dense/wild/phase/vecgrow`, `mi`, plain `sefer`) plus the now
implemented `sefer_rmmin1` arm; the timing slot reuses the P405 scenarios.
All of this is implemented but none of it has been dispatched or measured.

## 5. Capture pipeline (corrected; modeled on the committed records)

The P405 slot defect log fixes two prior defects, both corrected here:

- **Never pipe the jq verdict into the raw file** (run 1 defect). The
  capture step must `grep -a '^{'` the raw judge output, inject `rep` with
  `sed`, validate with `jq -e` writing the verdict **to /dev/null**, and
  append the **record itself** to `raw.jsonl`. Concretely
  (modeled on the saved fixture `docs/perf/p410/fixture/one.out`,
  derived from the committed P405 warm-x2 records):

  ```sh
  rec=$(grep -a '^{' "$OUT/one.out" | sed "s/^{/{\"rep\":$rep,/")
  # validate: verdict goes to /dev/null, NEVER into raw.jsonl
  printf '%s\n' "$rec" | jq -e '<schema checks>' >/dev/null
  printf '%s\n' "$rec" >> "$OUT/raw.jsonl"   # the record, not the verdict
  ```

  The run-1 failure mode was `jq -e -c '...' >> raw.jsonl`, which appended
  the verdict line `true`/`false` instead of the record. The fixture
  demonstration in `docs/perf/p410/fixture/README.md` shows both the correct
  append (a full JSON record) and the defective form (a bare `true`) on the
  same input.

- **Validate the real record keys, not invented ones** (run 2 defect: the
  validator required a nonexistent root `elapsed_ns` and all three jobs
  failed). Verified against the committed records
  (`docs/perf/p405/results/*/raw.jsonl.gz`, 120 records each; and
  `docs/perf/p381/results/*/raw.jsonl`, 50 records each): the root metric
  fields are **`ns_per_op`** and **`peak_rss`** (numbers, positive), the
  timed-region timer is **`realloc_counters.realloc_wall_ns`**
  (present for every arm, including `mi`, because the build is
  bench-internals-on; there is **no root `elapsed_ns` key on any committed
  record**). The P410 validator/reducer
  (`docs/perf/p410/p410_slot_validator.py`,
  `docs/perf/p410/p410_slot_reducer.py`) key on exactly
  `realloc_counters.realloc_wall_ns`, `ns_per_op` and `peak_rss`.

- **Paired statistics**: geometric mean of per-rep log ratios with a
  two-sided 95% Student-t interval — df 39, tcrit 2.022691 for n = 40 (the
  timing slot's ns/op is `realloc_wall_ns / ops` per record, the same
  primary metric P405 used); df 9, tcrit 2.262157 for n = 10 (the guard
  matrix, computing directly from the root `ns_per_op` like P381).
  Median peak RSS for the dual-rule guard.

## 6. <= 1.02 justification policy (transparent, preregistered)

The guard-matrix no-regression bound is 1.00 by default. A scenario may
instead be preregistered with an upper bound of 1.02 **only** when the slot
YAML header, before any dispatch, records: (a) which scenario, (b) the
prior measured dispersion on that scenario from committed records (e.g. the
P353/P405 interval widths for that cell), and (c) why 2% is within that
cell's noise. Absent that header, the validator enforces 1.00. Nothing is
retrofitted after a run.

## 7. Questions kept open for the owner (do NOT close #161/#162)

The knob is now implemented (config, tuple codec, `HugePagePolicy`, versioned
runtime setter, advice call site, judge arm, tests) — none of the questions
below is answered by code; they need owner choice and measured data:

1. Enable the rmmin lever at all (and via first-config tuple vs Stage B
   setter — both surfaces are implemented, the choice is the owner's)?
2. Minimum value (the shipped test/judge value is 1 MiB, mirroring `rm1`;
   other values unmeasured).
3. Whether a timing win with an RSS breach (if one occurs) is acceptable.
4. Whether `rm1` should remain in the judge as flag-choice evidence
   (implemented as evidence-only).
5. Whether the item-161 warm-x2 1.10-vs-mimalloc parity criterion is retired,
   replaced by the rmmin no-regression criterion, or re-asked after a P410
   measurement.

## 8. Scope guards

- No `.github` change; the slot YAML is `workflow_dispatch`-only draft,
  deliberately not linked.
- The knob and its tests ARE implemented (task #410: `LargeCacheConfig`,
  `ThpTuple` codec v2, `HugePagePolicy`, the versioned runtime setter, the
  `advise_fresh_large` call site, `tests/p410_realloc_move_thp_min.rs`,
  `tests/p410_realloc_move_thp_min_above_size.rs`, judge `sefer_rmmin1`).
  This chunk updates documentation only; no Rust or test file is edited here.
- No measurements, no binaries, no dispatches were performed. All numbers
  cited are from already-committed records; every rmmin performance claim
  remains unmeasured.
- No machine-specific paths anywhere in the documentation or the slot.
