# Research / audit only; no runtime code and no default changed.

## Finding and audit boundaries

**Do not remove any of the reviewed modules wholesale now.** P428 still has a downstream consumer of its measurement window. P419 has an active opt-in, contract tests, and a conditional-detector project. Stage 0 is allocator-state-on-failure correctness, not benchmark residue. Keep the ordinary and dense Large search implementations for now; add a differential test before considering extraction. Identical machine code is not guaranteed without checking it.

Two narrow reductions are candidates: remove write-only judge timer `T0`, and remove the string `env_parse` wrapper in favor of the actual OS-string parser while preserving non-Unicode cases. A separate, later reduction can unify the two `cfg` copies of real flush calls without removing interception or replay.

The audit report describes a clean `HEAD`/`origin/main` at `bc31f0ecca250dd653b1b21b1709513ad9acd6ca`. File sizes below mean physical lines (`wc -l`), including comments and blank lines, according to the audit report at commit `bc31f0ecca250dd653b1b21b1709513ad9acd6ca`. Search scope was `src/`, `crates/`, `examples/`, `tests/`, `scripts/`, `docs/`, and `.github/`. All performance findings are from previously recorded reports; there are no new measurements here. No source-report line references are carried forward.

## A. P461/P427 flush ablation and P428 symmetric window

P461 implements diagnostic intervention; P427 was the first measurement. P427 is not a robust result because free-path work was asymmetric. P428's symmetric F0 removal of flush from the window did not bring `free_only_ns` to parity in either `growmix` or `grow64`; the residual cause is not established. This does not show that further free-path diagnosis is useless.

| File | Physical lines (per cited audit report) | Observed consumer / disposition |
|---|---:|---|
| `src/global/exact_object/flush_ablate_diag.rs` | 163 | `SeferAlloc` facade used by judge and tests; retain, with possible parser-only reduction. |
| `crates/core/sefer-registry/src/registry/heap_core/diag/flush_ablate.rs` | 623 | TLS buffer, divert, real-flush accounting, owner check, and `end_window_and_replay`; retain as measurement instrumentation, not allocator policy. |
| `crates/core/sefer-registry/src/registry/heap_core/free/dealloc_own_base.rs` | 954 | Two interception points: resident-block eviction and half-magazine flush. Unify cfg copies of calls only; do not conflate these distinct cases. |
| `examples/g1_wild_judge/slow_path_diag.rs` | 999 | P371 whole-round counters, P426 free interval, P461/P428 arms, fold, replay, and report. Not one disposable experiment; retain. |
| `examples/g1_wild_judge/window_split.rs` / `p428_targeted.rs` / `examples/_shared/p428_fold_env.rs` | 157 / 113 / 30 | Shuffle/sample/free boundaries, logical ID order, `growmix` marker preparation/call, shared fold parsing. Retain. |
| `tests/p461_flush_ablation.rs` | 697 | OFF/no divert; ON/replay address-set equality; re-arm; exact/insufficient capacity; overflow without loss; fail-closed parsing. Retain while divert remains possible. |

There is no `examples/g1_wild_judge/flush_ablate.rs`; judge logic is in `slow_path_diag.rs`, `window_split.rs`, `p428_targeted.rs`, and callers in `enabled.rs`/`scenarios.rs`.

The `dbg_flush_ablation_*` hooks represent three groups: (1) judge inputs/state (`env_decision`, `take_state`, `buffer_bytes`, window begin/end/state, arm and end/replay); (2) the independent `arm_for_test` test path, including `HeapCore` replay on a captured lease versus the judge's `SeferAlloc` route; (3) parser/testing helpers. `buffer_bytes` is needed to validate and correct ON peak RSS. Replay is after timing; overflow falls back to a real flush rather than dropping a batch.

The tested `env_parse(Option<&str>)` and `classify_env` string wrapper can be removed in favor of `var_os` → `classify_env_os`, moving positive/negative cases to OS parsing and preserving non-Unicode handling. `flush_ablate_window::T0` has declaration and writes only; the start `Instant` is already passed to stop. Remove that cell/writes, not the measurement or `WINDOW_NS`.

Active item 160 separates #436/P496 (four memo-miss outcomes), #416 (flush-run length distribution/repeated segment-base searches), then #429 (two cfg copies of actual flush). P434 is a design dependency for the later window experiment: F0 `window_split.free_only_ns`, same boundaries, separate real/diverted/replayed accounting, corrected RSS. It does not say the #436 shadow read itself replays. P461 `class_calls/class_blocks` are per-class sums per flush event, not per-segment flush-run sequence histograms, so they do not close #416. P371 has its own active consumer and test; P426 has its own slot. P427/P428 use manual slots, not standing workflows; P433 reads archived profiles. Preserve archives, generators, CSVs, and source SHAs even if runtime diagnostics are retired later.

## B. P419 carve-first and phase diagnostics

| File | Physical lines (per cited audit report) | Observed role / consumer |
|---|---:|---|
| `examples/g1_wild_judge/carve_first_diag.rs` | 331 | Requested/resolved readback and deltas; oracle gate requires enabled state and positive blocks before discovery; used by judge and P419 validator. |
| `examples/g1_wild_judge/phase_diag.rs` / `smaps.rs` | 574 / 198 | Real-boundary Linux `getrusage` phase deltas (minor/major faults and user/system time, not RSS) / residency investigation. P421, free-window judge, and P453 consume these. |
| `crates/core/sefer-registry/src/registry/carve_first_flag.rs` | 295 | First-config-wins three-state policy flag, distinct from six process-wide relaxed diagnostic counters; facade in `SeferAlloc`. |
| `crates/core/sefer-registry/src/registry/heap_core/alloc/carve_first.rs` / `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/alloc_core_small_carve_first.rs` | 539 / 249 | Executable opt-in refill path and Stage 0 attempt; not reporting-only code. |

Keep all six distinct counters: `CARVE_FIRST_ATTEMPTS`, `ISSUES`, `BLOCKS_BEFORE_FIRST_DISCOVERY`, `RESCUE_FALLBACKS`, `ROLLBACKS`, and `CONFIG_CONFLICTS`. They represent different events, are consumed by the P419 validator, and cannot be collapsed into flag publication. Keep requested/resolved readback and phase instrumentation. This remains opt-in, not policy derived from diagnostics.

P453 is an order-off conditional-detector diagnostic project, not a result: first record what a detector would choose under ordinary reuse-first, then compare to the next ordinary refill source. Criteria must be per phase: eligible/accepted/rejected, budget rejection, actual attempts/served, reuse availability, and current/peak segment credits. Separate `regrow`'s first fill from post-partial-free phase; a zero-service observation is meaningful only with proven checked failures. Judge labels, RSS, and global `CARVE_FIRST_*` counters are not policy inputs. Keep unconditional control and credit return only on confirmed segment release. If phase reconciliation does not locate the effect in Small, stop rather than implement a switch.

Item 164 distinguishes the open feature-off Sefer-vs-mimalloc RSS question and asks for conditional diagnosis with order off. Existing unconditional recheck does not establish RSS causality or whether the order change explains `wild`; it used a direct-call judge, not the installed global allocator. No conditional-detector result exists.

All P419 results/design, P427/P428 findings, and dependencies are cross-referenced in `docs/perf/P419_CARVE_FIRST_SLOT_RESULTS.md`, `docs/perf/P419_CARVE_FIRST_RECHECK_RESULTS.md`, `docs/perf/P427_FLUSH_ABLATION_RESULTS.md`, `docs/perf/P428_SYMMETRIC_WINDOW_RESULTS.md`, `docs/perf/P428_SYMMETRIC_WINDOW_DIAGNOSTIC_DESIGN.md`, `docs/perf/P434_FREE_ROUTE_LEVER_DESIGN.md`, `docs/perf/P453_CONDITIONAL_CARVE_FIRST_DESIGN.md`, and active item 160 / related item 164 in `docs/perf/OPEN_ITEMS.md`.


## C. Stage 0 prepared sidecar and rescue tests

All paths below are under `tests/`. These are correctness contracts; retain them, not just a `null` assertion. Sizes are according to the audit report at commit `bc31f0ecca250dd653b1b21b1709513ad9acd6ca`.

| Test file(s) | Physical lines | Contract family |
|---|---:|---|
| `p419_carve_config.rs`; `p388_carve_first_flag.rs` | 120; 93 | Default/readback and first-config-wins. |
| `p419_carve_free_before_bump.rs`; `p419_carve_result_contract.rs` | 219; 480 | Reuse-before-bump ordering; retain short `Served`; distinguish clean `CapacityMiss` from `PreparedCommitMiss`. |
| `p419_carve_sidecar_prepare_retry.rs` | 630 | Sidecar/deferred ingress consistency, commit miss without block issue, partial Stage 2 prepare without retry; includes the top-level Stage 0 test. |
| `p419_carve_sidecar_prepare_retry/stage0_prepared_sidecar.rs` | 566 | Nested test body, not a separate Cargo target; retained leaf after commit failure, no issuance, unchanged bump/live/head/frontier, retry from same range. |
| `p419_carve_outer_rescue_retry.rs`; `carve_state_obs.rs`; `commit_miss_children.rs` | 686; 76; 427 | Empty/failed rescue, recovery, real freed-address checks on fallback, negative repeated commit-failure control. |
| `p302_positive_rescue_retry.rs` | 526 | Separate positive rescue contract: bounded probe skips pending Large ingress in saturated table, full drain progresses, exactly one permitted retry returns block. |
| `p419_carve_virgin_zeroed.rs` | 756 | Only issued fresh prefix is virgin; miss has zero mask; dirty bytes do not escape `alloc_zeroed`, including MAG fallback. |

Stage 0's prepared-sidecar test first steers the cursor to the commit frontier using another tile-mode class without pre-preparing the target leaf. After failure it observes `leaf_prepared_for_test: false → true` without issuing a block, then verifies issue from the old bump. Starting with an already-prepared leaf would not protect this invariant. `PreparedCommitMiss` permits retained backing; it is not a clean miss or arbitrary-rescue permission.

Windows lazy fault injection is part of the oracle: the Windows composite runs the specific Stage-0 test and checks its full name plus `P419_CSP_OK`, along with Stage 2, outer rescue, and virgin-zeroed cases. Ordinary Linux does not replace this Windows-only failure. P302 has its own matrix row without Windows injection; its reviewed steering hook and state oracle remain relevant. Correctness item 302 is closed by that test's receipt, not by absence of need. Keep Stage 0 and P419 tests until the relevant contract is retired or an equivalent Windows oracle exists.

## D. Large cache: ordinary and dense best-fit

All listed sizes are according to the audit report at commit `bc31f0ecca250dd653b1b21b1709513ad9acd6ca`.

| File | Physical lines | Role |
|---|---:|---|
| `alloc_core_large_cache.rs` | 994 | Ordinary/dense selectors and cache behavior. |
| `alloc_core_large.rs` | 1000 | `alloc_large` selection dispatch, deviation accounting on completed hit, prefix-history recording. |
| `large_cache_extended.rs` | 284 | Base-plus-extension slot traversal. |
| `large_cache_adaptive.rs` | 356 | Adaptive selection and related accounting. |
| `alloc_core_large_cache_eviction.rs` | 589 | Eviction behavior. |
| `large_dense_flags.rs` | 368 | Dense feature flags/configuration. |
| Existing P481 tests: `p481_dense_defaults_off.rs`, `p481_prefer_used_large_prefix.rs`, `p481_dense_config_first_wins.rs`, `p481_prefault_fresh_large.rs` | 151 / 134 / 123 / 137 | Defaults, preference, config publication, and prefaulting; not a differential proof of both selectors. |

Both `large_cache_best_fit` and `large_cache_dense_best_fit` choose the smallest compatible `usable_size` in inclusive bounds (`usable ≤ slot.usable_size ≤ usable.saturating_mul(LARGE_CACHE_SIZE_FACTOR)`). OFF ties choose the first slot. ON ties among equal minimum candidates choose the maximum `payload_prefix`, then the first index. OFF may early-break on exact fit; ON may not, because a later equal-size candidate can have a better prefix. Traverse the active base plus extension correctly. Adaptive helper has the same eligibility/accounting consumer for an evicted span, not a third selection implementation. `production` includes adaptive and extended; it does not include `large-dense-levers`.

Active item 162 / P429 Large concerns this feature and is separate from flush task #429. Current recommendation: leave both `large_cache_best_fit` and `large_cache_dense_best_fit` implementations in place and add a standalone differential test before any extraction. Run a deterministic fixture independently with feature absent, feature present/handle OFF, and feature present/handle ON. Compare selected slot/block, miss, and deviation completion effects. Include inclusive bounds, holes, equal sizes/prefixes, base/extension and active bounds, adaptive states, and exact-fit early-break cases. A common-core extraction belongs only in a separate PR after the differential guard and an exact base/head check on the same release `production` probe, `examples/ghost_zero_cost_probe.rs`: normalized `.text` disassembly must be identical across all functions and Callgrind Ir totals equal with `--require-ir`. `SKIP`, `declared-runtime`, or an Ir tolerance do not substitute for this proof. It compares normalized `.text`, not raw `.text` bytes. The probe source is taken from HEAD for both sides so the harness is identical; only allocator source differs. Do not assume identical machine code without that check; existing P481 tests do not establish equivalence.

## E. CI, inventories, and evidence scope

| Surface | Audit caution |
|---|---|
| Reviewed hooks | Four explicit reviewed observer rows and four mutator rows cover P461/P428. Remove only rows for methods actually removed. Full ablation retirement must also review `tests/std_lock_guard_source_scan.rs`. |
| Test classification / README / ARCH inventory | `classify-tests --check` checks both Markdown and CSV and hashes inputs, not only target counts. Root `tests/*.rs` removal changes README/ARCH test-target counts; removing a nested helper or judge module does not. P302 has a matrix row; P461 lacks a separately named row; P419/P481 have explicit targets. |
| Unsafe inventory | README inventory counts `allow(unsafe_code)` occurrences separately per file and tier (tier 1 / tier 2), not just files: one removed attribute can require a README count update even if the file set is unchanged. `verify-doc-inventories.mjs` scans lines and increments counts per path and tier. Recheck the affected entries for ablation retirement, cfg consolidation, carve, and Large changes. |
| Ghost inventory | Atomic ghost scopes are not docs-only: rules, fixtures, report, and scopes must be coordinated. Timer-only cleanup does not require a new scope. Avoid unrelated P395/P371/P388/P481 retirement. |
| EV-1 | Evidence scope is an exact path map, not receipts. Recalculate from the full diff, including deleted paths; do not move `scope_base` to force a pass. Flush, deallocation, Large, and related paths map to existing scopes. |

Existing CI tables need coordinated edits when targets, hooks, or inventories change. These cautions describe required maintenance, not changes made by this audit.

## F. Safe PR order and recommendations

1. Agree owners, protocol, and archive SHAs. Do not reopen PR 517; do not rewrite historic results.
2. Independent narrow PR for judge timer `T0` (write-only). Separately, narrow PR for `env_parse` string wrapper over OS parser, with parser tests preserving non-Unicode cases.
3. After #416, separate #429 PR only to unify real flush calls at the two points. Preserve `record_real_flush`, overflow fallback, ordering, and exactly-once replay. Check both cfg configurations, P461 and `b1_flush_run_accounting`, exact production comparison, and EV-1.
4. Independent Large differential-test PR before any extraction. Only a separate later extraction PR with zero-cost/codegen evidence.
5. Full ablation removal only after #436/P434 owner decision and no further ON/OFF protocol or an accepted replacement. Detach judge/validator first; then remove hook/facade/replay/tests together. Keep P419/Stage-0 tests until their contract is retired or an equivalent Windows oracle exists.

| Area | Recommendation now | Reconsider when |
|---|---|---|
| P461 interception, facade, replay, tests | Retain; narrow string-parser reduction only | No live ON/OFF protocol or accepted replacement. |
| P428 window/F0/F1/logical ordering; P371/P426 | Retain; remove only write-only `T0` | P434 changes metric and independent consumers are checked. |
| Two cfg copies of real flush | Consolidate narrowly, not diagnostics | #416 then #429; correctness and exact codegen evidence. |
| P419 readback, six counters, phases | Retain; never use as policy signal | Owner decision after P453 order-off diagnosis. |
| Stage 0, P302 and P419 correctness | Retain | Contract retired or equivalent executable oracle, including Windows. |
| Ordinary/dense Large best-fit | Retain both with explicit differential-test debt | Differential guard and exact `.text`/Ir evidence for any common core. |

## Not established

- The residual cause after P428 F0; robust P427 ratios.
- The causal source of P419 RSS, whether order change explains `wild`, or any conditional-detector result.
- Equality of Large code generation; raw `.text` was not assessed.
- Any new performance result. No runtime code or default changed.
