# documentation only: no runtime code and no default changed

This document is task #430's triage of the December 13 external review of
the repository. Every entry below is recorded as a documentation-only
disposition: this triage changes no runtime code, no test, and no default,
and makes no new measurement. Verdicts are drawn from already-committed
reports and index entries; where evidence is still pending (for example the
P428 run receipt), that is stated explicitly rather than filled in.

| # | Review item | Verdict | Outcome | Evidence |
|---|-------------|---------|---------|----------|
| 1 | P1-box Miri SB/TB protected-`Box` issue | accepted known defect | The issue remains an accepted known defect; the native miscompile risk is not established. Closure criteria and design cost stay in the existing residual record; nothing is re-decided here. | `docs/correctness-open-items/TRACKED_correctness_residuals.md` item 164; `docs/correctness-open-items/RESOLVED.md` §299 (same defect class, second manifestation) |
| 2 | P427 diagnostic asymmetry | partial | The P427 values/verdicts are not robustly confirmed, so no conclusion is drawn from them. The P428 harness (merged in PR 526) separates `shuffle_ns`, `sample_ns`, `free_only_ns`, `replay_ns`, changes the order oracle to stable logical block IDs, and takes `free_only_ns` as the primary metric; the slot run `49182093981` completed (the first dispatch, `49180968703`, failed before any measurement); its reduction and report are pending (task #431) and no result is claimed here. | `docs/perf/P427_FLUSH_ABLATION_RESULTS.md`; `docs/perf/P428_SYMMETRIC_WINDOW_DIAGNOSTIC_DESIGN.md` |
| 3 | P419 acceptance-criterion flaw | confirmed | The flaw in `docs/perf/P419_CARVE_FIRST_SLOT_RESULTS.md` was corrected; the PR 512 recheck is recorded in `docs/perf/P419_CARVE_FIRST_RECHECK_RESULTS.md` (PR 516). Carve-first remains opt-in; no default change. No raw figures are restated in this prose. | `docs/perf/P419_CARVE_FIRST_SLOT_RESULTS.md`; `docs/perf/P419_CARVE_FIRST_RECHECK_RESULTS.md` |
| 4 | Duplicate refill logic | confirmed | PR 526's shared `try_carve_batch` result and the `carve_first_outcome_tail` refactor address the duplicated outcome handling. No speedup is claimed. The `ghost-zero-cost` SKIP for the `fix(perf)` commit is recorded as a caveat, not as evidence. | PR 526 merge `49c8f0ef5`; `docs/perf/P420_CARVE_FIRST_IMPLEMENTATION_AMENDMENTS.md` |
| 5 | IdleRelease as an inactivity timer | not confirmed | The review's reading is not confirmed: IdleRelease is owner-event-driven, not a timer that releases during inactivity. P422 is an escalation record, not a GO. IdleRelease stays opt-in and off by default. The explicit `release_idle_current_thread()` proposal and its measurement slot remain low-priority follow-up #426. | `docs/perf/P416_LARGE_CACHE_GRADUAL_RELEASE_DESIGN.md`; `docs/perf/P422_IDLE_RELEASE_IMPLEMENTATION_NOTES.md`; `docs/perf/P422_IDLE_RELEASE_RESULTS.md` |
| 6 | Dense Large gap | confirmed | The gap is confirmed by the existing P353/P381 evidence, but no candidate closes it. The research considered `prefault_fresh_large` and `prefer_used_large_prefix` as unmeasured proposals and deferred `medium_large_arena`; implementation work #427 is in progress with no measurements and no default change. | `docs/perf/OPEN_ITEMS.md` item 162; `docs/perf/P353_G1_HUGE_PAGE_CONTROLS.md`; `docs/perf/P381_DENSE_LARGE_PARITY_RESULTS.md` |
| 7 | ShardedRegion evicted routes / repeated claims | confirmed | The hazard is real: evicted routes could cause repeated claims. PR 526 restores the own-claim path from `ErasedGuard`. No acceleration claim is made and no CI timing result exists. | PR 526 merge `49c8f0ef5` |
| 8 | Diagnostic inventory | confirmed, with a split | Per the p470 record there is no remaining "NO-GO without consumers" cluster. The small cleanup shipped in PR 517 (shared promotion-counter helper; removed the unused `dbg_find_segment_with_free_for_test`). The remaining collapse of the two cfg flush copies is follow-up #429, sequenced after P428. | PR 517; `docs/perf/OPEN_ITEMS.md`; `docs/perf/P428_SYMMETRIC_WINDOW_DIAGNOSTIC_DESIGN.md` |
| 9 | Small-free / flush analysis | partial | Follow-up #416 remains open to analyze `flush_run` distributions and repeated base searches after P428. Physical block sorting is not started. The P427 asymmetry caveat and the wait for the P428 result remain in force. | `docs/CORRECTNESS_OPEN_ITEMS.md`; `docs/perf/P427_FLUSH_ABLATION_RESULTS.md`; `docs/perf/P428_SYMMETRIC_WINDOW_DIAGNOSTIC_DESIGN.md` |
| 10 | Minor review items | confirmed | The `two_segments()` quadratic test helper was fixed in PR 519 (`tests/wild2_lane_second_chance.rs`). Cards 302 and 303 are closed with their receipts. | `tests/wild2_lane_second_chance.rs`; `docs/correctness-open-items/RESOLVED.md` §302, §303 |

## Open follow-ups

- **P428 report (task #431)** — the slot run `49182093981` completed (the
  first dispatch, `49180968703`, failed before any measurement); its
  reduction and report are pending, and no result is claimed anywhere in
  this triage. All flush-path conclusions wait on it.
- **#429** — collapse of the two cfg flush copies; explicitly sequenced
  after P428 (distinct from the cleanup already shipped in PR 517).
- **#416** — flush-run distribution and repeated base-search analysis,
  after P428; physical block sorting stays unstarted.
- **#426** — explicit owner-release API (`release_idle_current_thread()`)
  proposal and its measurement slot; low priority. IdleRelease and
  carve-first should stay opt-in; no speedup is claimed.
- **#364, #367** — low priority; no scheduling change proposed here.
- **#427** — Dense Large implementation work, in progress; unmeasured.

## Caveats

- The `ghost-zero-cost` SKIP for the `fix(perf)`-prefixed commit is SKIP by
  design of that gate, not evidence about the change's cost or history.
- A ShardedRegion benchmark exists, but there is no CI timing measurement
  for it; nothing in row 7 rests on a timing number.
- Carve-first remains opt-in; no default is changed by anything this triage
  records.
- No new measurements were made for this triage. Every verdict cites an
  already-committed report, index entry, or the exact PR/run IDs listed in
  the table above.
