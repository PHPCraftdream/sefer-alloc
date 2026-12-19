# P607 slot package — coverage lever (u256k) x cache budget / remaining knobs

Task #363 / #498 (card 162 `docs/perf/OPEN_ITEMS.md`); design
`docs/perf/P607_COVERAGE_CACHE_COMBINATIONS_DESIGN.md` (preregistered BEFORE
any data; hypotheses HA/HB/HC are derived, not measured). This package
implements the P607 arms and slot; it dispatches NOTHING — the slot is
manual-only (docs tree, never `.github/`).

## What was implemented (judge, `examples/g1_wild_judge/`)

- NEW `p607_stack.rs` — six arms, each EXACTLY a one-or-two-setter delta on
  the P606 winner `p606_stack::P606::U256K_CACHE_CONFIG` (design §7), all
  existing `LargeCacheConfig` user knobs, no runtime/default change:
  `p607_b1g` (`budget_bytes(1 GiB)`), `p607_b512m` (512 MiB), `p607_b256m`
  (256 MiB), `p607_h512m` (`headroom_bytes(512 MiB)`), `p607_thp_cap`
  (`huge_page_budget_bytes(1 GiB)` — resolved THP tuple `budget_bytes`
  0 -> 1 GiB), `p607_b1g_cap` (budget + THP cap). Decay/`release_after_idle`
  arms are DROPPED per design §6.4 (per-record windows < 1000 ms default
  decay interval -> empty by construction).
- Wiring: `arm.rs` (6 enum variants + fail-closed `P607_ARMS_AVAILABLE`
  gate + `select_arm` strings, exit 2 BEFORE the workload), `dispatch.rs`
  (alloc/dealloc/realloc routes to the six new statics), `thp.rs`
  (`#[path]` module wiring + the `thp_config` judge-internal verification
  block: requested tuple = u256k tuple (Always / 256 KiB / UsablePrefix /
  Both), THP-advised cap on the two cap arms; `thp_advice_gate` +
  `phase_advice_free` extended to the P607 arms per the P606 E7 fix),
  `p429_diag.rs` (arm_name labels). `p606_stack.rs` got ONLY a visibility
  widening of `U256K_CACHE_CONFIG` (private -> `pub(in super::super)`) so
  the P607 base is the SAME const object (single source of truth) — the
  value expression is unchanged.
- NOT touched: `enabled.rs` (frozen thp_config emission list; P607 arms
  therefore carry NO external `thp_config` readback — judge-internal
  verification, reducer rejects any PRESENT field), `scenarios.rs`, the
  measurement window, `src/**`, `crates/**`, `.github/**`, `Cargo.toml`
  (no new feature needed — `large-dense-levers` already covers the arms),
  and the frozen packages `docs/perf/p606/**`, `docs/perf/p608/**`,
  `docs/perf/p454/**`.

## Slot definition (design §9)

ONE slot re-using the P606 slot-1 machinery unchanged except arm lists:
`p607_slot.yml` (manual dispatch; one job per scenario, `large_dense`
primary + `large`/`wild`/`phase` guards, one host per scenario, never
pooled), 10 arms ABBA, n=20 clean + n=5 diag reps per scenario,
`sefer_control` anchor included from day one (E1). `p607_slot_tools.py`
imports the P601 machinery (`p601_slot_tools`) and the FROZEN P606 rule
functions (`p606_digest_rules`, reused via `p607_digest_rules`) — one
threshold implementation, zero duplication.

## Frozen decision rules (design §8, fixed before data)

- Time parity: upper bound of the paired 95% CI of arm/`mi` <= 1.10 on
  `large_dense`; dense-win upper <= 0.95 vs `sefer`; guards "price, remains
  flag" if guard upper vs `sefer` > 1.00; `sefer_control` window
  [0.98, 1.02]. Control failure is NOT accepted silently (§8(a)): re-dispatch
  the same slot definition up to two additional repeats before any verdict;
  if the control still fails, report UNKNOWN and let the memory rule decide.
- Memory violation: median peak-RSS ratio > 1.10 AND delta > 64 MiB — both
  conditions, bytes exact, MiB display only.
- Winner = time parity AND no memory violation on `large_dense` (§8(c));
  the §8(d) outcome table (PARITY / PARITY with guard price / partial /
  HA-refuted) is implemented verbatim in `p607_digest_rules.time_decision`,
  with the "no effect" outcome decided mechanically against the re-run
  `p606_u256k` parity interval from the SAME slot's data.
- §8(e) selftests pre-register threshold reachability: the committed
  `fixtures/` (pass / fail / void) and the synthetic reachability controls
  prove every threshold is reachable AND rejectable on both sides before
  dispatch. Fail-closed: a failing selftest blocks dispatch.

## Run

```
python -B -I docs/perf/p607/p607_slot_tools.py --selftest
python -B -I docs/perf/p607/p607_fixture.py --selftest
python -B -I docs/perf/p607/p607_slot_tools.py journal --out OUT --arms "sefer,sefer_control,p606_u256k,mi,p607_b1g,p607_b512m,p607_b256m,p607_h512m,p607_thp_cap,p607_b1g_cap" --clean-reps 20 --diag-reps 5
python -B -I docs/perf/p607/p607_slot_tools.py collect large_dense OUT
python -B -I docs/perf/p607/p607_slot_tools.py reduce --clean OUT/clean.jsonl --diag OUT/diag.jsonl --scenario large_dense --host-file OUT/host.txt
python -B -I docs/perf/p607/p607_slot_tools.py manifest OUT
```

Dispatching: copy `p607_slot.yml` to a disposable one-shot workflow branch
and run it manually (owner action). Stdlib-only Python; never executes the
judge; every deviation exits non-zero before any verdict is printed.
