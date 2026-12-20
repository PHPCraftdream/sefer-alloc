# P615 — large-dense fault-path slot package (docs-tree only)

Task #525 (parent card 162). Implements the preregistered fault-path slot
P615 of `docs/perf/P615_LARGE_DENSE_FAULT_PATH_SLOT_DESIGN.md` (design-only
PR 624 / merged; task #523). NOTHING here is dispatched, measured or
wired into `.github/`; `Cargo.toml`, the allocator, the defaults and the
frozen slot packages (`p454`, `p606`, `p607`, `p608`, `p609`, `p610`,
`p613`, `p614`) are untouched.

## Files

- `p615_slot.yml` — the manual-only disposable slot (one job per scenario:
  `large_dense` primary + `large`/`wild`/`phase` guards; one host per job;
  two builds per design §1(a); clean=20 paired reps + diag=15 repeats; ABBA
  cyclic order; RESULT-preamble raw-file contract; block-local order.txt).
  An owner copies this exact file to a disposable workflow path on a
  one-shot branch and dispatches it manually. Never merge the copy.
- `p615_slot_tools.py` — validator / collector / reducer / selftest /
  fixture generator / emulator launcher. The estimator (paired GM of
  per-rep log ratios, Student-t df=19), the ABBA machinery and the strict
  series validation are IMPORTED from the frozen `p607_slot_tools` /
  `p601_slot_tools`; the dual memory rule and control window from the
  frozen `p606_digest_rules` (via `p607_digest_rules`); the raw-file
  contract (`parse_raw`: zero or more `RESULT key=value` preamble lines +
  exactly ONE final JSON record, fail-closed) from the frozen
  `p610_slot_tools`. Nothing is copied.
- `p615_slot_shell_emul.py` — emulator of the REAL yml collection blocks
  against a synthetic stub judge (no cargo): all four scenarios, collect
  fail-closed positives + negatives (P610 first-dispatch defects are not
  repeated).
- `fixtures/` — deterministic committed synthetic fixtures (NOT data, NOT
  measurements): one directory per outcome case, each holding the
  post-collect `clean.jsonl`/`diag.jsonl` pair. See `fixtures/README.md`.

## Arms (design §2, frozen order)

`sefer`, `sefer_control` (`sefer` relabelled, the control anchor),
`p606_u256k` (the comparison base, re-run in-slot), `p615_a` (u256k +
`prefault_fresh_large(true)`, Handle A / CAND-1), `p615_b` (u256k +
`prefer_used_large_prefix(true)`, Handle B / CAND-2), `p615_ab` (both),
`mi`. The P607 THP-cap/budget-narrowing arms are NOT repeated (P614: do
not repeat). Judge-side: new registration strings + `Arm` variants + the
new `examples/g1_wild_judge/p615_stack.rs` inside the EXISTING
`g1_wild_judge` example — no new `[[example]]`, no `Cargo.toml` change
(the 8-line evidence-registry block stays intact).

## Builds (design §1(a))

- clean: `production internals large-dense-levers` — carries the R26-4
  config half of the `p615_stack` oracle (requested/publication/resolved +
  `config_conflicts_delta == 0`), the P601 clean-record precedent;
- diag: `production internals bench-internals alloc-decommit
  large-dense-levers` — adds the P481 activation counters (R30-8).

## Oracles (design §1(b), judge-internal, fail-closed before any JSON)

- R26-4: `p615_stack.requested == publication == resolved` (the arm's own
  `SeferDenseConfig` pair; `dbg_large_dense_publication`/`_readback`);
  `config_conflicts_delta == 0`;
- R30-8 (diag only, `dbg_large_dense_counters` deltas over
  `[timer start, timer stop)`): Handle A arms (`p615_a`, `p615_ab`) require
  `prefault_attempts > 0` in `large_dense` ONLY; Handle B arms (`p615_b`,
  `p615_ab`) require `prefix_cache_hits > 0` in `large_dense` ONLY. The
  guards record the counters WITHOUT gating them (the P610 precedent).
  Counters are MECHANISM evidence, never time evidence.

## Frozen criteria (design §3)

- SUBSTANTIAL on `large_dense` vs the in-slot `p606_u256k`: paired 95%
  interval UPPER of the time ratio <= 0.90, OR the memory reverse rule
  (median peak-RSS ratio <= 0.90 AND median delta <= −32 MiB).
- INDICATIVE: point estimate (GM) <= 0.90 but upper > 0.90 — below the
  preregistered bar; NO flag is ordered; reported as-is; re-dispatching
  the slot is forbidden.
- Parity with `mi` (upper <= 1.10) is a SEPARATE reported column.
- Guards: time-ratio upper > 1.10 vs u256k, or a memory breach vs `mi`
  (ratio > 1.10 AND delta > 64 MiB, the frozen dual rule) -> "under a
  flag". Defaults never change.
- Control anchor `sefer_control` in [0.98, 1.02]; otherwise re-dispatch
  THIS SAME slot definition up to two additional repeats, then UNKNOWN
  (P607 §8(a) verbatim); every timing verdict becomes UNKNOWN.
- Letter D: the in-slot `p606_u256k`/`mi` parity interval is checked
  against the P607 published upper 1.1209; if 1.1209 falls OUTSIDE the
  interval (beyond estimator noise), the contradiction is recorded, the
  in-run verdicts still stand (all comparisons are within-job), and the
  owner re-scopes before any flag decision.

## Results

EMPTY until the owner dispatches. Do not run anything until then.
