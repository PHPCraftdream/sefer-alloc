# P615 — preregistered fault-path slot design for `large_dense` (design-only: no measurement, no code, no dispatch, no default change)

Task #523 (parent card 162, task #363). Design-only document: it preregisters the fault-path slot P615 that the P614 readout (`docs/perf/P614_LARGE_DENSE_RESIDUAL_GAP_READOUT.md`, PR 622) escalated to (outcome X: kernel time dominates the `p606_u256k`-vs-`mi` residual). **No measurement is taken here, no code is written, no workflow is dispatched, no runtime behavior or default changes, `perf(runtime)` is not used; `Cargo.toml`, `docs/perf/p607/**`, `docs/perf/p610/**`, `docs/perf/p614/**` and the P607–P614 designs are untouched.** Every number quoted below is cited from P614/P607 documents, never recomputed.

## Allocator layer under test

Direct `GlobalAlloc` calls on static `SeferAlloc` instances at the G1 judge layer, the P615 arm statics built via `SeferAlloc::with_dense_config` (the P607/P614 layer; see section 1(a)) — NOT the installed `#[global_allocator]` chain; `mi` is direct mimalloc. A P615 verdict prices this layer only; behavior of a real application installing these configs as its own `#[global_allocator]` is NOT measured and NOT claimed (see section 6, first bullet).

## 1. Entry point and available evidence (answers with file:line)

### 1(a) Can the P615 judge be built in the SAME features as the P607 slot, without touching `Cargo.toml`?

**YES.** The P607 slot built the existing single example judge `g1_wild_judge` with exactly two feature sets (`docs/perf/p607/p607_slot.yml:74` and `:83`):

- clean build: `production internals large-dense-levers`;
- diag build: `production internals bench-internals alloc-decommit large-dense-levers`.

The P615 arms need NO new Cargo surface:

- The arms are new registration strings + `Arm` variants inside the EXISTING `g1_wild_judge` example — the same idiom P607/P610 used (`examples/g1_wild_judge/arm.rs:810-815` maps the `p607_*` strings; no new `[[example]]` entry is added, so the 8-line `Cargo.toml` evidence-registry feature block stays intact and the `evidence-registry` CI job stays green).
- The statics are `const` configs on top of the existing public `SeferAlloc::with_dense_config` + `SeferDenseConfig::prefault_fresh_large(...)` / `.prefer_used_large_prefix(...)` setters (`src/global/sefer_alloc/core.rs:543`; `src/global/sefer_alloc/sefer_config.rs:188,195`), both already gated on the `large-dense-levers` feature that BOTH P607 builds carry (`Cargo.toml:558`).
- New judge code lives in one new file `examples/g1_wild_judge/p615_stack.rs` wired by `#[path]` from an existing judge module (the `p607_stack.rs` idiom, `examples/g1_wild_judge/p607_stack.rs:30-31`), with a cfg stub so unavailable builds compile clean and `select_arm` exits 2 before any workload (fail-closed, P607 pattern `examples/g1_wild_judge/arm.rs:804-807`).
- Auto-detection with a cfg stub: the P615 availability conjunction is `all(large-dense-levers, internals, alloc-decommit, not(numa-aware))` — exactly the P607 arm gate (`examples/g1_wild_judge/p607_stack.rs:41-58`); the diag build additionally carries `bench-internals` for the activation counters (section 1(b)).

### 1(b) External readback (R26-4 requested/resolved) and activation counters (R30-8) for Handles A/B

**Both EXIST today; P614's "no P481 counters" statement is about the P607 diagnostic RECORD FORM, not about the allocator.** Verified in this worktree:

- R26-4 requested side: the requested values are the `SeferDenseConfig` constants the arm statics are built from (single source of truth, P610 pattern `examples/g1_wild_judge/p610_stack.rs:151-157`).
- R26-4 resolved side: `SeferAlloc::dbg_large_dense_publication()` — `(Option<bool>, Option<bool>)` settled publication, distinguishing requested/unpublished from resolved (`src/global/sefer_alloc/core.rs:728`, backed by `large_dense_flags::dense_readback`, `crates/core/sefer-alloc-core/src/alloc_core/large_dense_flags.rs:289-303`) — and `SeferAlloc::dbg_large_dense_readback()` — resolved `(bool, bool)` (`core.rs:714`, `dense_flags.rs:310-315`).
- R30-8 activation counters: `SeferAlloc::dbg_large_dense_counters()` returns `(prefault_attempts, prefault_activations, prefault_refusals, prefix_cache_hits, prefix_tie_deviations, dense_config_conflicts)` (`core.rs:744`), backed by the bench-internals atomics `P481_PREFAULT_ATTEMPTS/ACTIVATIONS/REFUSALS`, `P481_PREFIX_HITS/TIE_DEVIATIONS`, `P481_DENSE_CONFIG_CONFLICTS` (`large_dense_flags.rs:62-110`); Handle A increments on every eligible `MADV_POPULATE_WRITE` call (`note_prefault_attempt`, `:348`), Handle B counts cache hits and prefix tie-break deviations (`note_prefix_hit`, `:363`).
- Conflicts: `config_conflicts_total()` plus the dense-specific `P481_DENSE_CONFIG_CONFLICTS` (first-config-wins accounting, `large_dense_flags.rs:104-110`).

P614 correctly reported (`P614_LARGE_DENSE_RESIDUAL_GAP_READOUT.md:92`) that the P607 judge's diagnostic form emits NO `p481_*` fields — the P607 judge build pre-dates recording them and its `enabled.rs` emission list is frozen. **Consequently the P615 code plan (section 5) adds no new allocator `dbg_*` hook at all**: it only records the EXISTING counters/readbacks into the p615 arm records from `p615_stack.rs` (safe passive reads, no raw pointers — the repository's benchmark-hook rule is satisfied trivially because nothing new is gated). Fail-closed oracles, mirroring `p610_stack.rs::finish`:

- every p615 arm record must carry `p481_requested` / `p481_publication` / `p481_resolved` / `p481_counters` with `dense_config_conflicts` delta == 0, else exit 2 before any further JSON;
- Handle A arms: `prefault_attempts > 0` required in `large_dense` (fresh Large reservations are the scenario's fault source; zero attempts means the handle never activated and the record is not evidence);
- Handle B arms: `prefix_cache_hits > 0` required in `large_dense` (the tie-break selector must have seen candidates); `prefix_tie_deviations` recorded, interpretation descriptive.

### 1(c) How the judge reads faults / kernel_ms today; can a finer source be obtained?

- The judge reads `(user_ms, kernel_ms, faults)` via `cpu_and_faults()` (`examples/g1_wild_judge/enabled.rs:667`, `examples/g1_wild_judge/metrics.rs:86-103`): Linux `/proc/self/stat` fields minflt / utime / stime. **The `faults` field IS an exact minor-fault counter (no quantization); `user_ms`/`kernel_ms` are 10 ms clock-tick quantized** (P614 Confounds, `:185`).
- `getrusage(2)` `ru_minflt`/`ru_majflt` are the SAME counters `/proc/self/stat`'s minflt exposes — switching sources buys nothing for faults. There is **no finer kernel-time source available outside per-syscall instrumentation** (no ftrace/perf in the slot's constraints); the 10 ms quantization of kernel_ms stays an admitted limit, and the fault counter (exact) carries the mechanism question, never the time verdict.
- Windowing: values are read at window end, outside `ns_per_op` (`enabled.rs:313,667-669`). P615 keeps this and adds the p481 counter deltas taken pre/post the same window (the `p610_stack.rs::begin/finish` pattern).

## 2. Arms, scenarios, rounds

Arms (exact preregistered order, one list per scenario job):

| # | arm | config | purpose |
|---|-----|--------|---------|
| 1 | `sefer` | production default chain | base judge |
| 2 | `sefer_control` | `sefer`, relabelled (P607 control-anchor idiom, `p607_slot.yml:95`) | in-run control anchor, §8(a) window [0.98, 1.02] |
| 3 | `p606_u256k` | EXACT P606 winner, re-run in-slot via `P606::CONFIG_U2...`/`U256K_CACHE_CONFIG` (`p606_stack.rs:154,199`) | THE comparison base (owner's "substantial" denominator) and the P607 anchor re-measured inside THIS job |
| 4 | `p615_a` | u256k + `prefault_fresh_large(true)` (Handle A) | candidate CAND-1 |
| 5 | `p615_b` | u256k + `prefer_used_large_prefix(true)` (Handle B) | candidate CAND-2 |
| 6 | `p615_ab` | u256k + A + B | interaction / composition |
| 7 | `mi` | direct mimalloc | parity target |

Composition decision: the THP-cap and budget-narrowing arms of P607 are NOT repeated (P607/P614 data is against: cap arms pay 3× parity uppers with ~250k faults, `P614:117-118,164` — "Do not repeat"). No extra P607 anchor arms are carried: `p606_u256k` re-run in-slot IS the anchor; hosts and runs are never mixed (no P607 archive number is ever compared against a P615 number).

Scenarios: `large_dense` (primary, the escalated question) + guards `large`, `wild`, `phase` — the same guard set P607 ran (`p607_slot.yml:49`). All three guards are kept, each with a reason: `large` (sparse Large — Handle B's best-fit deviation has a known unfavourable sparse price, P612; Handle A adds populate cost on fresh reservations), `wild` (mixed classes; flag must not regress the general allocator), `phase` (cache-quiet phase behavior; the p481 activation oracles are deliberately NOT gated there, mirroring the P610 precedent `p610_stack.rs:415-421`).

Rounds: n=20 paired clean reps (same as P607) + **n=15 diagnostic repeats** (raised from P607's 5). Justification: P614 explicitly flags n=5 without intervals as low power (`P614:185`); 15 repeats give a coarse [min..max] with real spread information and enough fault-counter mass to judge activation stability, at the cost of ~3× the diag-launch wall time of P607 per scenario — bounded by the slot's `timeout-minutes: 600` and one scenario per job; the clean timing series (the only timing evidence) is unchanged at 20. One job per scenario, one host per job, hosts never pooled; ABBA pairing and block structure, RESULT-preamble raw-file contract, block-local positions 1..4, and `order.txt` per block carried over per the P610 fixes (section 5).

## 3. Preregistered criteria (frozen BEFORE any data)

- **Substantial difference (owner's word "10% — уже хорошая разница")**: a p615 arm is SUBSTANTIAL on `large_dense` iff, versus the in-slot `p606_u256k` arm, the paired 95% interval of the time ratio satisfies **UPPER bound <= 0.90** (a win is claimed conservatively on the UPPER bound — the arm must beat the base by >= 10% even at the interval's pessimistic edge; the lower bound is the OPTIMISTIC edge and would let a wide interval pass a small or absent real effect — the same upper-bound improvement rule the P607 slot uses, OUTCOME 3 "upper <= 0.95 vs sefer"), OR the memory axis satisfies the frozen dual rule IN REVERSE: median peak-RSS ratio vs u256k <= 0.90 AND median delta <= −32 MiB. Formulation rationale: the upper bound is the conservative side for a "should we build the flag" decision (noise can only suppress a borderline win under it, never create one); the 10%-ratio form matches the owner's percentage wording. Intermediary case, preregistered in advance: if the POINT estimate (the GM of the ratio) is <= 0.90 but the upper bound is > 0.90, the result is "indicative, below the preregistered bar" — NO flag is ordered by default, the result is reported to the owner as-is (re-dispatching the slot is forbidden; what happens next is the owner's decision).
- **Absolute noise protection**: memory win additionally requires median delta <= −32 MiB (≈1.6% of the ~2 GiB `large_dense` peaks, `P614:111`; well above the sub-MiB arm-to-arm scatter of the P607 diagnostic medians, e.g. `p606_u256k` 2022.102 vs `p607_b1g` 2022.004 MiB, `P614:111,113`); time claims additionally require the `sefer_control` anchor window PASS ([0.98, 1.02], up to two re-dispatches of the SAME slot definition, then UNKNOWN — P607 §8(a) verbatim).
- **Parity with `mi`** (upper of the arm/`mi` interval <= 1.10) is a SEPARATE reported column, computed by the slot estimator (GM, Student-t df as in P607/P610) — NOT the owner's pairwise wording; the owner decides the trade-off.
- **Guards**: a lever that wins substantially on `large_dense` but LOSES on a guard (guard time-ratio upper > 1.10 vs u256k, or a guard memory breach vs `mi` under the frozen dual rule ratio > 1.10 AND delta > 64 MiB) goes under a flag; defaults never change.
- **Fault metrics are MECHANISM evidence, not time evidence**: exact `faults`/`p481` counters explain WHY an arm moved; they never substitute for the clean-series interval in any letter.

Outcome letters (frozen):

- **A** — an arm (or composition) is substantial (>= 10% by the upper-bound time rule, or the memory reverse rule) AND parity upper <= 1.10 → order a flag-implementation task with the full Documentation plan (section 4) for the winning candidate(s); CAND-1 and CAND-2 are separate flags unless only `p615_ab` wins (then the pair is documented as interacting flags, both shipped, both default-off).
- **B** — substantial on one axis with a price on the other axis or on a guard → flag under a narrow documented regime (opt-in only; the guard-loss numbers go into the rustdoc trade-off section verbatim).
- **C** — no substantial effect in any Handle arm → close both candidates as fault-path non-levers at this resolution; the residual is NOT in Handles A/B; the next class (e.g. the kernel's own fault handling cost or THP=`always` on a different host class) is a NEW question for the owner, not a P615 rerun.
- **D** — in-run contradiction with P607: the in-slot `p606_u256k` parity upper differs from P607's 1.1209 beyond estimator noise (host-class change is the prime suspect) → the P615 arm verdicts are still computed in-run (all comparisons are within-job), but the report records the contradiction and the owner re-scopes before any flag decision.

## 4. Documentation plan (required for EACH candidate flag; verbatim owner decision 2026-12-20: "Все флаги должны иметь подробную документацию")

Candidates: **CAND-1 `fresh_large_prefault`** (Handle A `prefault_fresh_large`, currently behind feature `large-dense-levers`, default `false`, `large_dense_flags.rs:50`; `MADV_POPULATE_WRITE` on fresh ordinary Large reservations after THP advice, `core.rs:497-509`) and **CAND-2 `prefer_used_large_prefix`** (Handle B, same gating, default `false`, `large_dense_flags.rs:52`; equal-best-fit tie-break preferring the THP-usable cached payload prefix, `core.rs:510-516`; P612 recommends keeping it opt-in, `OPEN_ITEMS.md` Update 2026-12-19 task #520). For EACH, before any promotion lands:

- **rustdoc on the public API field/setter**: mechanism name and OS call; units (bool); accepted range (no clamps — boolean); exact default = today's behavior (`false`); when to enable (dense Large workloads with a measured kernel_ms-dominated residual); the measured trade-off with numbers quoted from P615's GENERATED blocks and P614's (84.6% kernel share, 848-fault residual, ~11.8 µs/fault) marked as one-host evidence; interactions (`budget_bytes`, `huge_page_*`, the other handle for CAND-1/CAND-2 composition); first-config-wins semantics and `config_conflicts_total()` / `P481_DENSE_CONFIG_CONFLICTS` accounting.
- **README**: settings-table row + a "when to use" paragraph per flag.
- **CHANGELOG**: entry under the current month block when the flag lands.
- **Tests in `tests/`**: default behavior unchanged; boundary values (false/true); config-conflict test asserting the conflict counter on a second differing publication (counterfactual: without the second publication the counter must stay 0).
- **Acceptance checklist** ("flag documentation is ready"): rustdoc names units+range+default+trade-off with cited measured numbers; README row; CHANGELOG entry; the three tests green on CI; no default change; first-config-wins documented; a row in `docs/USER_FLAGS_AUDIT.md`.
- **Opt-in ONLY**: `production` and every default composition unchanged.

## 5. Code plan (a SEPARATE task; NOT this PR)

- Registration lines in `examples/g1_wild_judge/`: `arm.rs` (variants + `select_arm` strings + availability gate), `dispatch.rs` (allocator routing), `enabled.rs` (record emission), `p429_diag.rs` (oracle wiring), plus the new `p615_stack.rs` modeled on `p610_stack.rs` (single namespace export, fail-closed R26-4 readback + R30-8 activation oracles, begin/finish counter deltas; <= 1000 lines).
- Package `docs/perf/p615/` modeled on `docs/perf/p610/`: `p615_slot.yml` (docs-tree only, manual dispatch, one job per scenario, features exactly the P607 pair from section 1(a)), `p615_slot_tools.py` importing the FROZEN P607/P601 estimators, fixtures, README, and a collection emulator `p615_slot_shell_emul.py` (the P610 pattern): raw files carry the RESULT-preamble then exactly one final JSON line; block-local positions 1..4; `order.txt` with the arm order per block — the three P610 first-dispatch defects are not repeated.
- No `Cargo.toml` edit, no new `[[example]]`, no allocator code change, no default change.

## 6. Risks and limits

- **Entry point**: the judge drives direct `GlobalAlloc` calls on static `SeferAlloc` instances built via `with_dense_config` (the P607/P614 layer, `P614:11`) — NOT an installed `#[global_allocator]`. A P615 verdict prices the direct-GlobalAlloc layer; applicability to a user's installed global allocator is NOT measured and NOT claimed. Say it plainly in the results report.
- One host per job; hosts and runs are never pooled or mixed; THP on the host is `madvise` and is recorded per job.
- mimalloc internals are unobservable from these records; the `mi` split is measured from outside the allocator.
- Diagnostic records (including `p481_*` counters) are NOT timing evidence; the clean paired series is the only time source; `user_ms`/`kernel_ms` remain 10 ms-quantized; `faults` and `p481` counters are exact.
- **Do not repeat**: no P607 rerun for the mechanism question; no arms added after dispatch; no host mixing; the slot is dispatched once per scenario with the frozen arm list, with only the §8(a)-style control re-dispatch allowed.
- **Revisit trigger**: a host-class change, a changed diagnostic record form, or an owner decision to re-scope the candidate set re-opens interpretation, not the measurement.

## 7. Cost of promoting the flags out of `large-dense-levers` (EV-1 price), and the split

Promoting Handle A/B from the bench feature into documented public `SeferDenseConfig`-published flags is a LIBRARY + `Cargo.toml` (feature-set) change: the feature registry evidence rows that pin today's feature composition go stale and the `evidence-registry` CI job goes red until one heavy EV-1 re-verification cycle re-baselines them (the same cycle every `Cargo.toml` feature edit costs). Therefore SPLIT: **the P615 slot measures the handles WITHOUT touching `Cargo.toml`** (section 1(a)); **flag promotion is a separate task ordered only by outcome A/B** (section 3), and it, not this slot, pays the EV-1 price.
