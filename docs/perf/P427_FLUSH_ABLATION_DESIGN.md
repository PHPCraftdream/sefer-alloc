# P427 — Flush-Route Ablation of the Small Free Path (design; documentation half of task #410)

Status: **DESIGN + MANUAL-ONLY SLOT DRAFT — NOTHING MEASURED, NOTHING DISPATCHED.**
No threshold is reported as reached anywhere in this document; every number in
prior campaigns is historical context from committed docs. This file, the slot
draft `docs/perf/p427/p427_slot.yml`, and the reducer
`docs/perf/p427/p427_slot_tools.py` are the documentation/slot/tooling half of
task #410 in this worktree; the ablation code (landed P461 implementation) and
the review tables are owned separately and are NOT modified by this half.

Related: P425 free-path research (`docs/perf/P425_SMALL_FREE_PATH_RESEARCH.md`),
P426 one-window Callgrind confirmation
(`docs/perf/P426_GROWMIX_FREE_INTERVAL_CALLGRIND_DESIGN.md`, executed as task
#408 run `49034564215`), P421 phase diagnostic, P405/P410 owner work.
Upstream: task #410's continuation of item 160 (`docs/perf/OPEN_ITEMS.md`
card 160, Status preserved exactly — OPEN).

## 1. Question

P426 localized the growmix/grow64 free-interval instruction excess inside the
flush route of the small free path. P427 asks the causal question the
localization cannot answer alone: **is whole flush removal sufficient to reach
free-window parity with mimalloc?** The landed ablation (P461) diverts flushes
that fall inside the targeted marker window into a capped TLS-side buffer and
replays them after the timer, so the timed window measures the free path
without its flush route, and the route's work is paid outside the timer.

## 2. Disabled vs preserved path (what the flag changes, exactly)

The native free path (verified in this tree):

- entry `GlobalAlloc::dealloc` — `src/global/sefer_alloc/global_alloc.rs:122`;
- magazine overflow calls `flush_class` —
  `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_magazine.rs:429`;
- `flush_class_internal` — same file `:445`, which on the release leg reaches
  `release_or_pool_empty_segment` (call site `:727`);
- `flush_run` (per-block flush work) — same file `:570`;
- the empty-segment decision —
  `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/alloc_core_small_pool_impl.rs:204`
  (`release_or_pool_empty_segment`).

The judge base arms are ONLY `sefer` and `mi` (the arm parser is untouched).
The slot attaches a `slot_arm` LABEL as a NEW injected root key to repeated
records; the condition comes entirely from `WJ_FLUSH_ABLATE`:

- **Preserved path (`slot_arm: sefer_off`, `WJ_FLUSH_ABLATE=0`, or env
  absent)**: the shipped behavior; the real flush route runs inside the
  marker window. Judge fail-closed OFF oracle: `real_flush_calls > 0`,
  `diverted_calls == 0`, `replayed == 0`, `overflow == 0`,
  `replay_failed == 0`.
- **Disabled path (`slot_arm: sefer_on`, `WJ_FLUSH_ABLATE=1`)**: flushes
  falling inside the marker window are DIVERTED into an arm-time heap buffer
  (a `Vec<AblateEntry>` allocated ONLY when the window is armed, with a
  CALLER-PASSED capacity — the judge passes `v.len()` + a small fixed slack;
  only a small handle lives in TLS — see §4,
  `crates/core/sefer-registry/src/registry/heap_core/diag/flush_ablate.rs`)
  and REPLAYED on the same freeing thread after the caller's timer stops, so
  the timed window does not pay the route. Judge fail-closed ON oracle:
  `diverted_calls > 0`, `real_flush_calls == 0`, within-window
  `flush_lookup.flush_canonical_calls == 0`, `overflow == 0`,
  `replay_failed == 0`, `replayed == diverted_blocks`. This is a diagnostic
  ablation, NOT a shipping mode.
- **`slot_arm: sefer_off_control`**: the SAME OFF condition (env absent),
  run a second time each rep — a repeatability/control sample of the OFF
  condition. There is NO control env; OFF_control vs OFF is compared directly
  (its ratio interval SHOULD cover 1.0; no threshold).
- **`mi`**: base arm `mi`, `flush_ablation` null, `free_window_ns` reported.

## 3. Env flag scope and startup cost

`WJ_FLUSH_ABLATE` is read ONCE at judge startup, under the diagnostic gate,
strictly BEFORE the first workload allocation — never lazily at marker entry
(`examples/g1_wild_judge/enabled.rs`, the P461 startup block;
`flush_ablate.rs` `classify_env(std::env::var("WJ_FLUSH_ABLATE"))` with
process-once readback `env_decision_readback()`): `0`/absent = OFF (real
route), `1` = ON (diverted route, replayed post-timer), any other value =
INVALID — the judge fails closed (exit 2) BEFORE any JSON, so an invalid run
produces no record at all. Scope: the flag affects ONLY the diagnostic judge
process that consumes it; the clean production build does not read it. Startup
cost is one `std::env::var` read plus a branch, resolved once per process.

## 4. Buffers, risk of falsity, and what this does NOT mean for the product

### 4.1 ON-buffer capacity (evidence-backed, task #410 second pass)

The ON buffer is a `Vec<AblateEntry>` ALLOCATED ONLY AT ARM TIME with a
CALLER-PASSED capacity, page-touched BEFORE the window opens
(`with_capacity` + `resize(cap, entry)` + `clear`), and kept in the TLS
state as a small handle — there is NO static TLS entry array. Inside the
window only non-growing `push`/`extend` into the reserved capacity run; a
write above the arm-time capacity fails closed (the CURRENT batch really
flushes in place, the overflow is counted, diversion stays off for the rest
of the window; the ON oracle then fails the run — never a silent drop or
double flush). Re-arming with any capacity while a window is live is a
safe no-op (buffer/capacity/content preserved).

**Why the old fixed cap would have overflowed.** The retired
`FLUSH_ABLATE_CAP = 1 << 19` (524,288 entries) was sized against a
mis-modeled worst case: at P426 scale 1 the grow64 free window can divert
up to ~16.6 M entries (below), i.e. the fixed cap would have overflowed
almost immediately and made every ON run invalid (fail-closed, but no
measurement). Hence the caller-derived capacity.

**Confirmed P426 numbers** (read directly from `docs/perf/p426/results`,
untouched):

- growmix rep1 (`judge_growmix_sefer_rep1.json`, scale 0.125): root `ops =
  365,020`; `free_interval_counters.flush_lookup.flush_canonical_calls =
  173,247`. Callgrind edge in `callgrind_growmix_sefer_rep1.out`:
  `HeapCore::free_magazine_full` → `AllocCore::flush_class_internal`,
  `calls = 22,168`.
- grow64 rep1 (`judge_grow64_sefer_rep1.json`, scale 0.125): root `ops =
  4,194,304`; `flush_lookup.flush_canonical_calls = 260,078`. Callgrind
  edge in `callgrind_grow64_sefer_rep1.out`:
  `HeapCore::free_magazine_full` → `AllocCore::flush_class_internal`,
  `calls = 260,078`.

**Entry-demand bound.** With no realloc inside the free window and
alloc/free pairing, the number of marker frees equals `v.len()` = `ops/2`
(scale 0.125 → scale 1 ×8): growmix 182,510 → 1,460,080; grow64 2,097,152
→ 16,777,216. Each freed block can enter a flush AT MOST ONCE (once
flushed, a block is in the substrate and cannot be flushed again without a
re-alloc), so the diverted-entry demand is bounded by `v.len()` plus
evictions of blocks already magazine-resident at window open. That
starting population is bounded: at most `SMALL_CLASS_COUNT * TCACHE_CAP
<= 55 * 16 = 880` entries (feature-dependent class count 49/55,
`TCACHE_CAP = 16`), so the fixed 1024 slack covers every pre-window
resident block that can be evicted/diverted. The judge therefore passes
`v.len() + FLUSH_ABLATE_CAP_SLACK` (fixed slack
1024 entries, documented in
`examples/g1_wild_judge/slow_path_diag.rs`); capacity below the real
demand is fail-closed, never lossy.

The allocation itself is ONE heap block taken in the host slot at arm
time — NOT a static TLS array (the TLS holds only the `Vec` handle).
**Peak-RSS risk of the ON arm** is handled by the reducer's
DIRECTION-AGNOSTIC dual rule (`max(OFF,ON)/min(OFF,ON) > 1.10 AND
|OFF-ON| > 64 MiB` flags RISK reps, feeding the UNKNOWN branch, §6) —
it is reported, never a threshold rejection. The direction-agnostic
form is REQUIRED: at grow64 scale 1 the ON arm allocates and touches an
arm-time `Vec<AblateEntry>` of about 16,778,240 entries × 16 bytes ≈
256.02 MiB, so ON legitimately peaks HIGHER than OFF; the previous
OFF-over-ON-directional guard (`ratio = OFF/ON`, `delta = OFF-ON`) was
blind to exactly that ON>OFF risk direction.

### 4.2 Risk of falsity and what this does NOT mean for the product

- **Buffers**: ON-mode diverted flushes are held in the ARM-TIME heap buffer
  (§4.1: `Vec<AblateEntry>`, caller-passed capacity, small TLS handle) and
  replayed post-timer; nothing
  changes block layout, `HeapCore` size pins, or the P395 §6
  literal-compatibility constraints. The ablation adds no buffer that is
  permanent at the PRODUCT level — it introduces no product-default or
  long-lived allocator buffer, and it REMOVES route work from the window
  and DEFERS it outside the timer. The buffer exists only between arming and
  the end of the window: after replay the handle is replaced by an empty
  `Vec` (the TLS slot holds it in `ManuallyDrop`, so no thread-local
  destructor is ever registered on the allocator's free path) and the ~256
  MiB allocation is freed. The buffer still counts in the peak RSS of the
  ON arm, which the direction-agnostic reducer (it does not assume
  OFF≥ON) reports as a risk rather than dismissing it as transient. A cap
  overflow (`overflow > 0`) is a FAILED run by the judge's own
  contract (exit before JSON); the reducer re-checks it from the raw record.
- **Risk of falsity**: the judge's per-window activation/equivalence oracles
  and the reducer's independent re-validation make a silently wrong arm
  impossible; the replay digest (below) ties OFF and ON to the same logical
  work. If the window interval does not appear in the whole-scenario CLEAN
  comparator, the window effect is not a whole-scenario effect.
- **What it does NOT mean for the product**: even a passing upper bound is
  HEADROOM ONLY — the diverted blocks must be (and are) returned after the
  window, so the route's work still exists; only its placement relative to
  the timed interval changed. No default, no knob, no shipping decision is on
  the table in P427.

## 5. Oracles (fail closed; actual JSON)

The reducer (`docs/perf/p427/p427_slot_tools.py`) requires, per job:

1. **Exact record sets**: 80 diagnostic window records (20 reps × labels
   OFF/OFF_CONTROL/ON/mi), 40 clean full-scenario records, 4 Callgrind `.out`
   + 4 judge JSON cells (labels sefer_off/sefer_on × reps 1/2), plus
   `machine.txt`, `bin.sha256` (clean + diagnostic binary SHA-256),
   `win_order.txt`, `diag_order.txt`. Extras/missing fail.
2. **Workload identity per rep**: judge `checksum`, root `seed` and root
   `ops` equal across ALL FOUR labels of every rep; clean sefer/mi pairs
   agree on checksum and seed.
3. **Actual JSON schema** (verified against the landed judge emission,
   `examples/g1_wild_judge/slow_path_diag.rs flush_ablation_json` and the
   `enabled.rs` root JSON):
   - root `free_window_ns`: positive INTEGER, marker-body-only duration,
     reported for sefer AND mi (null only outside a targeted marker window;
     growmix/grow64 only);
   - root `flush_ablation`: null for mi; otherwise an object with EXACTLY
     `env_decision` (0 OFF / 1 ON for the label; invalid exits before any
     JSON), `ablate_mode` (`'off'`/`'on'`), `window_armed` (bool),
     `diverted_calls`, `diverted_blocks`, `real_flush_calls`,
     `real_flush_blocks`, `flush_calls_by_class` and `flush_blocks_by_class`
     (equal-length non-negative-integer arrays; SMALL_CLASS_COUNT is
     feature-dependent — 49 or 55 — so never hardcoded; each array's sum must
     equal the mode's call/block totals),
     `flush_event_fingerprint` and `free_order_fingerprint` (0x-prefixed
     16-hex-digit strings), `flush_events`, `free_op_count`, `replayed`,
     `overflow`, `replay_failed`, `counter_scope` ==
     `'per_marker_window'`;
   - diagnostic records carry the `phase_deltas` object (the judge's own
     diagnostic-build marker; there is NO root `phase_diag` key) for the
     slot's scenario and the P426 nested
     `free_interval_counters` (exact 13 P371 `slow_path` keys, exact 7
     `flush_lookup` keys, exact scope) and the exact P421 `phase_deltas`
     label sequence — validated by the IMPORTED P426 validator;
   - clean records carry NO `phase_deltas` and NO `flush_ablation`.
4. **ON/OFF activation + equivalence oracles, re-validated from raw JSON**
   (the judge already enforces them per window with exit 2 before JSON; the
   reducer re-checks as defense in depth): ON — `diverted_calls > 0`,
   `real_flush_calls == 0`, `flush_lookup.flush_canonical_calls == 0`,
   `overflow == 0`, `replay_failed == 0`, `replayed == diverted_blocks`, and
   class-array sums equal the diverted totals; OFF (both OFF labels) —
   `real_flush_calls > 0`, `diverted_calls == 0`, `replayed == 0`,
   `overflow == 0`, `replay_failed == 0`, class-array sums equal the
   real-flush totals.
5. **OFF vs ON logical-free identity (fail closed) and route-change
   accounting (reported, NOT rejected)**: equal `free_op_count` and
   `free_order_fingerprint` (the judge-side FNV-1a digest of the ORDERED
   REQUESTED FREE SIZES — the same number and logical order of frees in
   both windows) is REQUIRED; a divergence fails the record. The route
   fields — `flush_event_fingerprint`, `flush_events` and both per-class
   call/block vectors — are compared OFF vs ON per rep but are NOT
   required to be equal: a divergence is recorded as a per-rep
   `route_changed` flag with the raw differences (per-class values and
   labels, including fingerprint and event-count mismatches) printed,
   aggregated as `route_changed_reps`, and fed into the preregistered
   decision rule: any materially changed route (including an exact batch
   flush-event-fingerprint difference) makes the ON/mi and OFF/mi verdict
   **UNKNOWN**, even when the CI would otherwise be decisive. This
   implements the owner's preregistered distinction: activation/identity
   oracles invalid => FAIL (record discarded); oracles valid but
   routes/RSS materially changed => UNKNOWN (measurements kept, not
   discarded). Per-mode class-array sum validation and the OFF_control/OFF
   `free_op_count`/`free_order_fingerprint` equality stay fail closed.
6. **P426 marker/window identities (reused by import)**: every Callgrind cell
   passes the imported strict parser + independent window oracle — marker
   `callgrind_free_<scenario>_interval` found exactly once with aggregated
   EXPLICIT `calls=1`, positive-self reachability from the marker, self-Ir
   sum == `summary:`/`totals:`, marker inclusive == total, sanity Ir bound —
   the imported `load_judge` validator on the cell's base arm (`sefer`),
   and the **P395 §5.1.1 same-window identity**
   `slow_find_segment_calls + slow_find_impl_forced_rescue_calls == cg_impl_calls`
   (absence maps to zero; zero case passes).

No schema assumption remains open: the JSON above is read from the landed
P461 source, and the slot injects only NEW keys (`rep`, `slot_arm`), keeping
every existing judge key stable.

## 6. Measurements and statistics (all computed from raw data by ONE script)

Per scenario job, on ONE host, never pooled:

- **Diagnostic native window series** (diag build, scale 1): 20 rotated
  reps × labels OFF/OFF_CONTROL/ON/mi; metric per record `free_window_ns`.
  Families, each a per-rep PAIRED ratio printed with its numerator and
  denominator, then geometric mean and a two-sided Student t 95% CI on the
  log ratios (df = 19, tcrit(0.975, 19) = 2.093024… computed from scratch via
  the regularized incomplete beta — no external table trusted): `ON/mi`,
  `OFF/mi`, `OFF_control/OFF`.
- **Clean full-scenario comparator** (clean production build, scale 1): 20
  rotated sefer/mi pairs of full-scenario `ns_per_op`; same geomean/t-CI
  machinery; **the owner judges this comparison SEPARATELY** — no threshold
  is applied here.
- **Callgrind OFF/ON** (diag build, scale 0.125, 2 reps/label): per-rep
  window-Ir ratio OFF/ON, UNITLESS, median reported, INFORMATIONAL only.
- **Route-change accounting + RSS/fault risks**: per-rep OFF vs ON
  `route_changed` flag from `flush_event_fingerprint`/`flush_events`/class
  vectors (§5.5), plus per-rep OFF vs ON diagnostic `peak_rss` ratio and
  delta in MiB; DIRECTION-AGNOSTIC dual memory rule
  (max(OFF,ON)/min(OFF,ON) > 1.10 AND |OFF-ON| > 64 MiB) flags
  RISK reps (both ON>OFF and OFF>ON directions — the ON arm's ~256 MiB
  arm-time Vec makes ON>OFF a real direction, §4.1); per-label raw sums of the root aggregate `faults`
  counter plus DERIVED phase `minflt`/`majflt` (sum of NON-NULL
  `phase_deltas.phases[].deltas` values; explicit diagnostic-build scope,
  never compared to root `faults`); the ON arm's
  `diverted_blocks` raw sum (all replayed post-window). Route changes and
  risks feed the UNKNOWN branch; they are never closures or rejections.

### Preregistered decision rule (diagnostic window ns, ON/mi ONLY)

The rule applies to the **ON/mi** family only. **OFF/mi is reported as a
geomean/CI ratio with NO threshold and NO preregistered verdict**
(it is an observation, not a decision input).

- **lower 95% CI bound > 1.10** (with valid oracles): whole flush removal is
  **INSUFFICIENT for window parity**;
- **CI crosses 1.10**, or **routes/RSS materially changed** (any rep
  tripping the DIRECTION-AGNOSTIC dual RSS rule OFF vs ON
  (max/min > 1.10 AND |delta| > 64 MiB), or any rep whose OFF/ON route
  fields — `flush_event_fingerprint`, `flush_events` or a per-class
  vector — diverge, per the §5.5 route-change accounting): **UNKNOWN**;
- **upper 95% CI bound ≤ 1.10**: **headroom ONLY — NOT a product win**,
  because the diverted blocks must be (and are) returned after the window.

`OFF_control/OFF` is a repeatability control (its interval SHOULD cover 1.0;
no threshold). The whole-scenario clean `sefer/mi` comparison is judged
SEPARATELY by the owner. Every percentage printed by the tool carries its
numerator and denominator.

## 7. Validity risks

- The diagnostic window series is an instrumented build: its absolute times
  include instrumentation; only PAIRED ratios within one family are used.
- Rotation: each of the four labels leads exactly 5 of 20 interleaved
  launches; the leader map is validated.
- One host per job; the two scenario jobs are never pooled; the clean
  whole-scenario comparator is a different build from the window series and is
  never bridged to it.
- Callgrind repeats may be identical (deterministic); 2 reps are exact
  repeats, NOT inferential; Ir is instructions, not time.
- ON defers the flush work outside the timer: the window interval excludes a
  cost the product still pays — hence the headroom-only rule and the required
  separate clean whole-scenario judgment.
- The OFF/ON `free_op_count`/`free_order_fingerprint` identity oracle and
  every activation/replay oracle are strict by design and fail closed; the
  route fields (flush-event fingerprint/count, per-class vectors) are
  deliberately NOT equality oracles — a divergence is reported per rep and
  drives the UNKNOWN branch instead of discarding valid measurements (§5.5).
- WJ_PHASE_DIAG=1 at build time gates the P426 markers; symbol identity under
  thin LTO is the P426 §2.1 caveat, discharged the same way (symbol audit +
  parser smoke before the series; fail closed).

## 8. Rejected paths (with the standing evidence)

- **Lookup alone (P218 §5)**: removing 1.45 M flush lookups changed no time —
  a lookup-centric ablation cannot answer the route question; P427 ablates
  the route, not the lookup.
- **Coloring / prefetch (P300, P327)**: coloring removed simulated misses
  with no CPU change; flush prefetch was a measured NO-GO (four paired CI
  runs, every timed cell at its noise floor, grow64 +1.8–2.4 % on three
  hosts).
- **`FLUSH_N` retune (R25-3)**: full 4/8/12/16 sweep NO-GO, all gates;
  `FLUSH_N=16` regressed Ir 2.42× and refills 20×.
- **Carve-first as a default or as part of this task (P336/P419/P420)**:
  NO-GO as a default (`wild` peak RSS ×1.72); unrelated to the flush-route
  question; kept strictly independent.

## 9. Scope of the decision

The preregistered rule is evaluated on the diagnostic window family ON/mi
only, per scenario, per host. OFF/mi is reported (geomean and CI) but
carries no threshold and no insufficiency verdict. The whole-scenario clean `sefer/mi`
comparison is judged SEPARATELY by the owner and carries no threshold here.
Route-change and RSS findings are risks feeding UNKNOWN, never closures — a
materially changed route (OFF/ON fingerprint/class-vector divergence) keeps
the measurements and yields UNKNOWN, it does not discard them. Nothing
generalizes across jobs, hosts, or to product behavior.

## 10. Reproducible activation/dispatch (owner only)

The slot `docs/perf/p427/p427_slot.yml` is a docs-tree file NEVER referenced
by `.github/`. Exact manual dispatch:

```sh
git checkout -b p427-slot-<date>            # one-shot branch, never merged
cp docs/perf/p427/p427_slot.yml .github/workflows/g1-leafpool-paired.yml
gh workflow run g1-leafpool-paired.yml \
  -f runner=<selected-linux-runner-label>   # one host per matrix job
```

On GitHub: Actions → g1-leafpool-paired → Run workflow → `runner` input = the
selected Linux host label. Never merge the one-shot branch; delete after
archiving artifacts to `docs/perf/p427/results/` with hash audit (the P426
provenance pattern).

## 11. Links

- P425: `docs/perf/P425_SMALL_FREE_PATH_RESEARCH.md` (free-path map).
- P426: `docs/perf/P426_GROWMIX_FREE_INTERVAL_CALLGRIND_DESIGN.md`;
  executed results `docs/perf/P426_GROWMIX_FREE_INTERVAL_CALLGRIND_RESULTS.md`
  (task #408, run `49034564215`).
- P461 ablation implementation (read, not modified by this half):
  `crates/core/sefer-registry/src/registry/heap_core/diag/flush_ablate.rs`,
  `src/global/exact_object/flush_ablate_diag.rs` (safe `SeferAlloc` facade
  hooks: `dbg_flush_ablation_env_decision` / `_env_parse` / `_arm(capacity)` /
  `_arm_for_test(capacity)` / `_diag_window_begin` / `_diag_window_state` /
  `_diag_window_end` / `_take_state` / `_end_and_replay`),
  `examples/g1_wild_judge/slow_path_diag.rs` (`flush_ablation_json`,
  free-order digest), `examples/g1_wild_judge/enabled.rs` (startup gate,
  root JSON).
- P421 diagnostic: `examples/g1_wild_judge/phase_diag.rs:142` (build-time
  gate `WJ_PHASE_DIAG`), markers `examples/g1_wild_judge/scenarios.rs:108/:201`,
  gate `scenarios.rs:143`.
- P395 §5.1.1 identity and P218 §5 / P300 / P327 / R25-3 refuters:
  `docs/perf/OPEN_ITEMS.md` cards (statuses preserved there).
- Slot: `docs/perf/p427/p427_slot.yml`; reducer+selftest:
  `docs/perf/p427/p427_slot_tools.py` (run
  `python -B -I docs/perf/p427/p427_slot_tools.py selftest`).
