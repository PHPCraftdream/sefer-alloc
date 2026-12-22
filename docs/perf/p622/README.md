# P622 slot package (`docs/perf/p622/`)

Task #555 (parent card 164 in `docs/perf/OPEN_ITEMS.md`). This package
implements the CODE, TOOLING and WORKFLOW of the carve-first **D0
diagnostic slot** designed and preregistered in
`docs/perf/P622_CARVE_FIRST_D0_DIAGNOSTIC_SLOT_DESIGN.md` (sections 2-8).

**Status: NOT dispatched. NO measurement exists. NO default or runtime
change.** The judge capture (`p622_d0` record key, per-phase
smaps/census/conflict snapshots, per-phase fault capture) is gated by the
new build-time flag `WJ_P622_D0_DIAG` in addition to `WJ_PHASE_DIAG`,
`internals` and `bench-internals`; the workflow builds both binaries with
`WJ_PHASE_DIAG=1 WJ_P622_D0_DIAG=1`. Builds made with `WJ_PHASE_DIAG`
alone are byte-identical to before (no `p622_d0` key; `grow1k` stays
outside the phase-diag scenarios). Under the flag, an arm outside the D0
arm list (`sefer`, `sefer_carve0`, `sefer_carve1`, `sefer_carve_cond`)
fails closed in `begin` with a clear message. The workflow
`.github/workflows/p622_slot.yml` is manual-only
(`workflow_dispatch`, no push/pull_request/schedule trigger); the owner
dispatches it by hand AFTER the provisional predictor threshold
`L0 = 4` (`crates/core/sefer-registry/src/registry/heap_core/alloc/carve_cond_predictor.rs`,
constant `CARVE_COND_STREAK_L0`) receives owner sign-off. Nothing in this
package runs a binary, collects a number, or changes allocator behavior;
`production` and `Cargo.toml`/`crates/` are untouched by this task.

D0 answers four diagnostic questions on the S0 diagnostic-only binary
(observe-only Conditional mode), BEFORE any S1/S2 implementation:

- (a) which mechanism carries the carve-first-attributable `wild` peak-RSS
  movement (Small segment/refill path vs Large state, huge-page residency,
  page-fault/first-touch), via a per-phase attribution table;
- (b) detector prediction vs actual next-refill source: FP/FN fractions
  (accept/reject x reuse/carve) over the shared eligible-miss denominator;
- (c) does the detector separate `grow64` growth windows from mixed reuse
  (accept-rate margin between `grow64` growth-fill and `wild`/`phase`);
- (d) is an ordinary refill classifiable without extra hot-path work
  (source audit + cold-path Ir ratio <= 1.05 per eligible miss).

## Contents

| File | Role |
| --- | --- |
| `examples/g1_wild_judge/p622_d0_diag.rs` | judge per-phase D0 capture module (`p622_d0` JSON key) |
| `examples/g1_wild_judge/phase_diag.rs` | `grow1k` added to the phase-diagnostic scenarios (enabled only under `WJ_P622_D0_DIAG`); boundary hook call |
| `examples/g1_wild_judge/pre_timer_diag.rs` | `begin` hook: baseline snapshot before the timer |
| `examples/g1_wild_judge/record_tail.rs` | appends the `,"p622_d0":{...}` JSON fragment after `phase_deltas` |
| `examples/g1_wild_judge/enabled.rs` | module declaration (`#[path = "p622_d0_diag.rs"] mod p622_d0_diag;`) |
| `src/global/sefer_alloc/sefer_config.rs` | census accessor `SeferAlloc::dbg_current_segment_state_reconciliation()` (test-only `dbg_*` forwarder, `Option`, `None` off a bound heap) |
| `docs/perf/p622/p622_slot_tools.py` | stdlib validate/reduce/absorb/smoke/machine/source-audit + `--selftest` / `--emul` |
| `docs/perf/p622/p622_ir_check.py` | whole cold-refill path inclusive Ir per eligible miss over two callgrind profiles (`check` subcommand + `--selftest`) |
| `docs/perf/p622/p622_slot_fixtures.py` | deterministic SYNTHETIC fixture generator |
| `docs/perf/p622/fixtures/` | 19 synthetic case JSONs + README (NOT measured data) |
| `docs/perf/p622/p622_slot_shell_emul.py` | runs the REAL yml `run:` blocks against a cargo-free stub judge |
| `docs/perf/p622/p622_outcome_fold_check.py` | PRE-EXISTING frozen fold (task #543; imported, never re-implemented) |
| `.github/workflows/p622_slot.yml` | manual-only six-job slot workflow |

The analysis module imports frozen code only: the outcome fold
(`fold()` + row/route constants) from `p622_outcome_fold_check.py`, the
Student-t estimator (`tcrit_975`/`_ratio_ci`, n = 12, df = 11) from
`docs/perf/p454/p454_slot_tools.py`, and raw parsing (`parse_raw`,
`strict_json`, `Invalid`/`Void`/`WINPATH`) from `docs/perf/p610/p610_slot_tools.py`
(which imports the frozen P608 tools).

## Arm role mapping

Design section 2.1 roles to actual judge arm names (frozen in
`p622_slot_tools.py`; mode is process-wide first-config-wins, one process
per launch):

| design role | judge arm | build | mode |
| --- | --- | --- | --- |
| 1 `sefer[feature_off]` | `sefer` | feature-off | (no carve code) |
| 2 `sefer_control[feature_off]` | `sefer_control` | feature-off | (harness anchor, window [0.98, 1.02]) |
| 3 `sefer_carve0[feature_on]` | `sefer_carve0` | feature-on | `Off` (same-build denominator) |
| 4 `sefer_carve1[feature_on]` | `sefer_carve1` | feature-on | `Unconditional` |
| 5 `sefer_carve_cond_observe[feature_on]` | `sefer_carve_cond` | feature-on | `Conditional`, observe-only — THE D0 instrument |

`mi` and `sys` are NOT D0 arms: D0 decides no owner gate.

## Grid (design section 2.3)

Per scenario:

- **15 feature-on records** = 5 repetitions x fixed block order
  `sefer_carve0` -> `sefer_carve1` -> `sefer_carve_cond` (block positions
  1..3), one full pass of the block per repetition;
- **24 anchor records** = 12 paired passes of `sefer`/`sefer_control`
  with alternating order (odd reps `(sefer, sefer_control)`, even reps
  `(sefer_control, sefer)`, ABBA-style rotation inside the anchor queue,
  positions 1..2);

=> **39 records per scenario**, **234 total** over the six one-scenario
jobs `grow64`, `growmix`, `regrow`, `grow1k`, `wild`, `phase`. One Linux
host per job; hosts and jobs are NEVER pooled. No `mi`/`sys` arms; the
guards `large`/`vecgrow` are excluded.

Build features are exactly:

- on: `production internals bench-internals carve-first alloc-decommit`
- off: `production internals bench-internals alloc-decommit`

both judge binaries built with `WJ_PHASE_DIAG=1 WJ_P622_D0_DIAG=1`
(build-time activation of the phase and D0 captures; see the status
paragraph above). `CARGO_TARGET_DIR` lives under `$RUNNER_TEMP`,
outside `$OUT`.

### Cold-refill Ir profiles step (new; design addendum §11)

The workflow adds a step named exactly `Cold-refill Ir profiles (wild
job only; Callgrind on the same host, diagnostic build)`, placed between
the anchor-queue step and the validate step: in non-`wild` jobs it is a
no-op (exit 0); in the `wild` job it installs `valgrind` if missing,
records `valgrind --version` into `$OUT/valgrind_version.txt`, and runs
`valgrind --tool=callgrind --collect-atstart=yes --compress-pos=no
--callgrind-out-file="$OUT/callgrind-${SCENARIO}-${arm}.out"` under
`env -i PATH="$PATH" HOME="$HOME"` on the same feature-on diagnostic
binary `$OUT/bin/g1_wild_judge_on` (the default release profile keeps
ELF symbols: thin LTO, codegen units 1, no strip) for `sefer_carve0`
and `sefer_carve_cond`, seed `$SEED`, scale 1. It extracts the one JSON
record line to `$OUT/ir-record-${arm}.json` and runs
`p622_ir_check.py check` writing `$OUT/ir_check.json`. The outputs
(`callgrind-*.out`, `ir-record-*.json`, `ir_check.json`,
`valgrind_version.txt`, `ir-raw-*.out/.err`) are inside the uploaded
`$OUT` artifact. The combined verdict uses the collected `ir_check.json`
as `ir.json` via `reduce --dir ROOT --ir FILE`.

## Workflow (`.github/workflows/p622_slot.yml`)

- Manual-only `workflow_dispatch`; inputs `runner` (default
  `ubuntu-latest`) and `seed` (default `1`).
- FIRST step snapshots the machine class into
  `$RUNNER_TEMP/p622_machine_$SCENARIO.txt` BEFORE checkout. P624 lesson:
  `actions/checkout@v4` (clean) wipes `$OUT`, so the snapshot cannot live
  there; it is copied to `$OUT/machine.txt` after checkout. Fail-closed
  only when the raw CPU model is missing/empty.
- CPU class is RECORDED AS DATA (`machine.txt`), never filtered or
  compared across scenarios; no retry.
- `cargo tree --color never` recorded to `$OUT/cargo-tree.txt`.
- Every `run:` block starts with `set -euo pipefail` (pipefail discipline).
- Raw-file contract: each launch writes one raw file holding `RESULT
  key=value` preamble lines followed by EXACTLY ONE final JSON record,
  parsed fail-closed by `p610.parse_raw`; `order.txt` records
  `queue<TAB>rep<TAB>position<TAB>arm` per record.
- Artifact `retention-days: 30` (never above the 90-day GitHub cap).
- `machine.txt` identity lines include: scenario, `cpu_model:`, `cpu:`,
  `cpu_vcpus`, `cpu_flags`, `cpu_microcode`, kernel, THP enabled/defrag,
  NUMA, runner image, plus (after checkout) the feature-set lines, git
  HEAD, seed, rustc version and Cargo.lock SHA-256.

## Commands

All tool scripts are stdlib-only and run with `python3 -B -I -X utf8`:

- Selftest (synthetic fixture cases + boundaries + tampering negatives +
  yml contract; ends with `yml contract: PASS` and `p622 selftest OK`):

      python3 -B -I -X utf8 docs/perf/p622/p622_slot_tools.py --selftest

- Shell emulator (runs the real workflow `run:` blocks against a stub
  judge in a sandbox outside the repo):

      python3 -B -I -X utf8 docs/perf/p622/p622_slot_tools.py --emul
      python3 -B -I -X utf8 docs/perf/p622/p622_slot_shell_emul.py

- Ir-check selftest:

      python3 -B -I -X utf8 docs/perf/p622/p622_ir_check.py --selftest

- Subcommands of `p622_slot_tools.py`:

      p622_slot_tools.py machine FILE
      p622_slot_tools.py smoke FILE SCENARIO ARM
      p622_slot_tools.py absorb --raw RAW --scenario S --queue Q --rep R --position P
      p622_slot_tools.py validate --dir DIR --scenario S
      p622_slot_tools.py reduce --dir DIR [--scenario S] [--ir FILE] [--repeat DIR ...]
      p622_slot_tools.py source-audit [--repo]

- Ir check (consumed by `reduce`):

      p622_ir_check.py check --carve0-callgrind F --cond-callgrind F \
          --carve0-record F --cond-record F [--out OUT]

**Important:** single-scenario `reduce --scenario` (what the workflow
runs) prints per-scenario diagnostics ONLY — no verdict, no Ir
requirement. The combined verdict (VERDICT/FLAG/ROUTE) requires all six
scenario directories plus the Ir file: `reduce --dir ROOT --ir FILE`.

## Frozen outcome fold (`p622_outcome_fold_check.py`)

The pre-existing frozen script (task #543) machine-enumerates the design
section 4 folding rule over the 27-cell (a,b,c) cube of YES/NO/MIXED
answers. Verbatim from its constants: the base partition is
**27 = 19 STOP + 2 CONTINUE + 6 RETURN** (asserted: STOP (d) never occurs
inside the cube; STOP (a) 9, STOP (b) 6, STOP (c) 4; CONTINUE exactly
{YYY, MYY}; RETURN = (b)/(c) MIXED with no NO), plus 2 INVALID demos and
the route reroutes printed separately. Priority: **INVALID > (d) > (a) >
(b) > (c)**; any INVALID anywhere => `INVALID - RETURNED TO OWNER`; a
(d) failure => `STOP (d)`. The TIME-anchor axis
(`in_window` / `out_after_two_repeats`) NEVER changes a verdict: after
two out-of-window repeats it only sets the `TIME=UNKNOWN` flag (owner
advisory) on CONTINUE rows. The provisional-L0 route: a (b)-FIRST STOP row
with (a) not NO, (c) not NO, and the section 3.2 L-scan finding a
qualifying L reroutes to `RETURN TO OWNER` with route
`provisional L0 suspect`; otherwise the (b)-STOP stands; (a)-/ (c)-first
STOP rows are never rerouted. CONTINUE-branch sub-routes `L not found in
1..=64` and `cap reached` return to the owner pre-freeze. Row labels:
`STOP (d)` / `STOP (a)` / `STOP (b)` / `STOP (c)` / `CONTINUE` /
`RETURN TO OWNER` / `INVALID - RETURNED TO OWNER`.

## Cold-refill Ir symbol composition (derived from hot.rs)

- Entry: `HeapCore::refill_magazine_miss`
  (`#[cold] #[inline(never)]`, the only cold MAG-refill entry in the
  slot build: `virgin-zero-skip` and `batch-api` are off).
- Inlined `#[inline(always)]` helpers inside its frame:
  `refill_magazine_slow`, `refill_magazine_slow_ordinary`,
  `finish_magazine_refill`, `refill_magazine_slots`, `depot_may_reload`,
  `depot_may_tick`.
- Conditional-only outlined frame:
  `refill_magazine_slow_conditional_observe`.
- Unconditional-only frame: `refill_magazine_slow_carve_first` (not
  executed in either Ir arm).
- Outlined callees included through the call graph when executed:
  `refill_magazine_slots_after_rescue`,
  `drain_large_sidecar_ingress_hot_bounded` /
  `drain_large_sidecar_ingress_rescue`, depot helpers `depot_reload_tick`,
  `depot_reload`, `depot_segment_tick`, `reload_overflow_tick`,
  `DepotOverflow::reload_simple`, `Depot::depot_reload`, the substrate
  refill chain `AllocCore::refill_class_bump_state_internal` ->
  `refill_class_bump_state_tagged` -> `refill_class_bump_impl` and
  everything it calls, `carve_first_mode`, and the predictor cold
  symbols `cond_miss_begin`, `note_would_verdict`, `would_verdict`,
  `record_miss_reuse`, `record_miss_outcome`, `note_reset_if_conditional`,
  `note_reset`, `observe_served_refill`, `observe_refill_result`,
  `record_miss_unclassified`.
- Required symbols (presence + positive Ir; absent = fail-closed, never
  zero): `refill_magazine_miss` and `cond_miss_begin` in BOTH profiles;
  `note_would_verdict` and `refill_magazine_slow_conditional_observe`
  in the Conditional profile.
- The `p622-ir-check` JSON carries `scope:
  inclusive_cold_refill_path_ir_per_eligible_miss`, `cold_path_entry:
  refill_magazine_miss`, `required_symbols_carve0`/`required_symbols_cond`,
  `carve0_path_symbol`/`cond_path_symbol`, and descriptive-only
  `predictor_self_ir_carve0`/`predictor_self_ir_cond`/
  `predictor_self_ir_per_eligible_miss_carve0`/
  `predictor_self_ir_per_eligible_miss_cond`/`predictor_scope:
  self_ir_of_carve_cond_predictor_cold_symbols_descriptive_only`.

## Oracles implemented in `validate`

- schema + package phases: judge phase-label set per scenario; the phases
  `fill`/`release` must be ABSENT for `wild`/`phase`;
- R26-4: mode requested vs resolved per arm, and
  `carve_first_config_conflicts` deltas (decrease dies);
- R30-8: carve-cond counters/histogram closure (eligible_misses ==
  would_accept + would_reject == histogram row-sum total) and
  absolute == baseline + sum of per-phase checked deltas;
- census identity: `total == sum of the 7 accounts` (`primordial`,
  `small_pooled`, `small_active`, `small_empty_orphan`,
  `small_decommitted_retained`, `large_active`, `large_cached`) and
  `total.count + unknown_count + table_recycled_null_slots ==
  table_high_water + large_cached.count`;
- smaps parser (absolute `Rss` / `AnonHugePages` snapshots; positive RSS
  required at boundaries);
- feature-on/off determinism over the frozen deterministic-field list;
- section 2.5 reproducibility: one anchor pair per repetition; eligible
  totals within +/-7% of the per-arm median across the 5 feature-on
  repetitions; census deltas within +/-1% on the anchor pair;
- anchor interval `ratio_ci`: paired log-ratio Student-t, n = 12, df = 11,
  two-sided 95% window [0.98, 1.02] inclusive; counter reproduction
  across repeats is mandatory and fail-closed (an oracle failure makes a
  record INVALID, never MIXED).

`load_ir` in the tools requires the new `scope` and `cold_path_entry`
fields described above; a ratio above 1.05 is a VALID measurement and
yields STOP (d); a missing or failed profile, or a missing required
symbol, is INVALID. The judge-capture oracles (`p622_d0` key and its
snapshots) exist only in builds carrying the `WJ_P622_D0_DIAG` flag.

## Questions (a)-(d) and the L scan

- (a) RSS source: `S_small` (Small-attributable share of the
  carve1-minus-carve0 peak delta, from census/reconciliation accounts)
  must be >= 1/2;
- (b) FP threshold 5/100 in `wild`/`phase`, FN threshold 10/100 in
  `grow64` (fractions over the shared eligible-miss denominator);
- (c) margin: `grow64` growth-fill accept rate minus `wild` accept rate,
  must be >= 1/2; `grow64` growth-fill phases are
  `post_last_allocation`;
- (d) source audit (no added hot-path branch/write, no extra
  reusable-source scan) plus the cold-path Ir ratio <= 1.05 per eligible
  miss: the INCLUSIVE Ir of the whole cold refill path rooted at
  `refill_magazine_miss` (self + all callees via callgrind `cfn=`/
  `calls=` records), per eligible miss of its own arm taken from the
  same profile run's record; ratio <= 1.05 (exact-Fraction
  recomputation in `p622_ir_check.py`); the predictor's own self Ir is
  reported separately and is DESCRIPTIVE ONLY; a required symbol absent
  from a profile is INVALID (never treated as zero); measured in `wild`
  only, scale 1, slot seed, on the same feature-on diagnostic binary
  (design addendum §11);
- L scan over 1..=64 recomputed from the 3x66 `CARVE_COND_STREAK_HIST`
  (columns = pre-refill streak 0..=65, saturated at 65) with the
  sub-routes `L not found in 1..=64` and `cap reached`; the provisional
  `L0` is READ per record from `carve_cond_streak_l0` (cross-record
  consistency required; mismatch = INVALID) — never hardcoded in the
  analysis module.

## Known gaps (verbatim from `GAPS` in `p622_slot_tools.py`)

1. GAP 1: W event order absent - the 3x66 pre-refill streak histogram
   stores no event order, so W is not derivable exactly (no proxy
   substituted).
2. GAP 2: B would-be-window replay absent - the observe-only S0 has no
   replay, so B is reported as an observed bound, not the design-exact
   constant.
3. GAP 3: the "forced reuse-first opportunities" and "would-be window
   consumption" counters do not exist in the S0 code (design section
   2.4); not substituted.
4. GAP 4: CARVE_COND_SERVES does not exist in the observe-only S0 binary,
   so the conditional serve ratio is NOT available; the unconditional
   CARVE_FIRST_ISSUES / same eligible-miss denominator diagnostic is
   computed from the sefer_carve1 records instead.

None of these is substituted with a proxy; each is reported as an
explicit gap.

None of GAP 1..GAP 4 enters the stop rule (a)-(d) or the fold verdict.
W and B are derived per design section 3.2 and are frozen ONLY on the
CONTINUE branch (design section 4 rule 2; owner sign-off section 8 item
2); the stop rule uses S_small, FP/FN, margin, source audit and Ir only
— it never reads a W or B value. GAP 1 and GAP 2 therefore do not block
or alter the verdict; on CONTINUE the tool prints the W derivation
status `gap_no_event_order` with the minimal design amendment and B as
the observed bound `B_observed` with the minimal amendment. GAP 3 and
GAP 4 also do not enter the stop rule: the two section 2.4 counters and
`CARVE_COND_SERVES` are not used by any stop-rule number; the
unconditional `CARVE_FIRST_ISSUES` / eligible-miss diagnostic is printed
from the `sefer_carve1` records (see `reduce_combined` /
`unconditional_ratio_diagnostic` in `p622_slot_tools.py`).

## Linkage (verbatim from `LINKAGE` in `p622_slot_tools.py`)

| name | what | source |
| --- | --- | --- |
| S_small | census/reconciliation accounts | `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/segment_state_reconciliation.rs` + `decomp_hooks.rs` (small_active + small_pooled committed_bytes) |
| FP/FN/margin | CARVE_COND_* counters + 3x66 CARVE_COND_STREAK_HIST | `crates/core/sefer-registry/src/registry/heap_core/alloc/carve_cond_predictor.rs` (CARVE_COND_STREAK_L0, rows REUSE/ALL_CARVE/UNCLASSIFIED, columns = pre-refill streak 0..=65) |
| Ir | whole cold refill path inclusive Ir of `refill_magazine_miss` per eligible miss | `docs/perf/p622/p622_ir_check.py` over callgrind profiles of the cold refill path rooted at `refill_magazine_miss` (inclusive of callees) |
| L | CARVE_COND_STREAK_HIST aggregation | `carve_cond_predictor.rs` hist rows/columns |
| W | reuse gap histogram (ABSENT - gap) | `carve_cond_predictor.rs` (would need CARVE_COND_REUSE_GAP_HIST) |
| B | census charged Small segments | `segment_state_reconciliation.rs` + `decomp_hooks.rs` |

## Synthetic fixtures — NOT MEASURED DATA

Everything under `docs/perf/p622/fixtures/` (19 case JSONs under
`cases/` + `README.md`) is SYNTHETIC, produced deterministically by
`p622_slot_fixtures.py` for the selftest and the shell emulator. NO value
there is measured data; none may ever be cited as a result. The
`L0 = 4` appearing in fixtures is a FIXTURE CONSTANT ONLY, never a
default: the analysis module reads L0 from the records
(`carve_cond_streak_l0`) and treats a cross-record mismatch as INVALID.
Every case file is tagged `"synthetic": true` /
`"not_measured_data": true`; generated `machine.txt` files carry
`synthetic_fixture: true`.

## Do not repeat / owner questions

Design section 8 of
`docs/perf/P622_CARVE_FIRST_D0_DIAGNOSTIC_SLOT_DESIGN.md` remains
authoritative: do not re-run P419/P428/P608/P610/P613/P615/P619/P617; do
not add arms after dispatch; do not pool hosts; do not run D0 before S0
merges and L0 sign-off; do not derive L/W/B from confirming-slot repeats.
Missing data is never substituted (the four GAPS above are reported, not
papered over); the owner questions (threshold approval, L/W/B sign-off
duty, repetition counts, `mi`/`sys` exclusion, RETURN routes) are listed
there and are not re-opened here.
