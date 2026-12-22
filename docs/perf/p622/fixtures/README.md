# P622 synthetic fixtures — NOT MEASURED DATA

**These fixtures are SYNTHETIC — NOT measured data. They are never cited as
results, and every file produced from them is tagged as synthetic.** They
exist only to exercise the fail-closed validation, the frozen §3/§4
computations and the outcome fold of `p622_slot_tools.py` before any D0
dispatch.

- Every case JSON under `cases/` carries `"synthetic": true` and
  `"not_measured_data": true`.
- Generated `machine.txt` files carry the extra line
  `synthetic_fixture: true`; generated `ir.json` files carry
  `"synthetic": true`; generated `cargo-production-line.txt` names a
  `synthetic-fixture-not-data` crate.
- Fixture provisional threshold L0 = 4 (`fixtures` constant; the ANALYSIS
  module never hardcodes it — it reads `carve_cond_streak_l0` from records).

## Layout

- `cases/<case>.json` — expected verdict/flag/route/per-question answers and
  compact params for the generator `docs/perf/p622/p622_slot_fixtures.py`
  (`load_case_params` / `build_case` / `build_scenario_dir` /
  `synthetic_record` / `build_stub_response`).
- `build_case(case_id, out_root)` materializes a root with six
  `p622_out_<scenario>` dirs plus `ir.json` (and `repeat_<n>` roots for
  anchor-repeat cases). Deterministic; no randomness; temp/out dirs only.

## Shape notes (per-repetition Conditional-arm histograms)

- default grow64 growth-fill: ALL_CARVE col0 = 19, cols 4..12 = 17 each,
  REUSE cols 0..3 = 6 each → eligible 196; f_ii passes ONLY at L = 1
  (17/19 < 0.90 for every other L); FN = 19/196 ≤ 0.10.
- default wild/phase: REUSE cols 0..3 + small UNCLASSIFIED → eligible 60 per
  phase, FP = 0, accept = 0, so f_i is vacuously 0 (denominator 0 — no
  ALL_CARVE observed in wild/phase; documented as vacuous in §3.2).
- Case-specific variants (`fp_high`, `fn_high`, `margin_low`, `cap`,
  `l_not_found`, `l0_suspect`, `low_den`) implement the boundary/STOP/route
  cases; see each case JSON's `note`.

## Known coupling (recorded deviation from the case list's intent)

The contributing per-phase cell sets of question (b) (wild/phase FP +
grow64 FN) and question (c) (grow64 growth-fill + wild accept rates)
COINCIDE on their shared scenarios: a degraded cell (< 100 denominator) in
`wild` or in the grow64 growth-fill phase necessarily degrades BOTH (b) and
(c) to MIXED. `return_b_mixed` / `return_c_mixed` therefore both expect
b=MIXED, c=MIXED with verdict RETURN TO OWNER; the per-question coupling is
inherent to the frozen cell definitions, not a tool bug.
