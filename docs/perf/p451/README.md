# P451 manual slot: sharded-region recovery measurement

Package contents:

- `p451_slot.yml` — the manual measurement workflow (NOT installed under
  `.github/workflows`; dispatchable only by manual copy or local reduction).
- `p451_slot_tools.py` — strict reducer + budget validator (stdlib only).
- Design: `../P451_SHARDED_REGION_RECOVERY_COST_DESIGN.md` (see its
  "Amendment 2026-12-19" for the threshold semantics and preregistration rule).

The workflow captures a host identity passport (`p451-raw/passport.txt`:
lscpu model, kernel release, THP mode, rustc/cargo versions, libc) into the
raw artifact BEFORE any measurement, so a replicate on a second host can be
compared host-to-host (P610 `passport.txt` pattern). Facts only — no
cross-host comparison logic runs in the slot.

## Budget threshold `max_extra_ns_per_pair`

Maximum allowed extra latency, in ns per insert/remove pair, of the 9- and
16-region scenarios over the 8-region baseline of the same cycle; the reducer
compares the median of the per-cycle paired deltas against it.

- **Default: `50` ns/pair** (owner decision 2026-12-19; proposed value, not a
  measurement — chosen before any data, see the design amendment).
- Override: the `max_extra_ns_per_pair` workflow_dispatch input, or the
  `--max-extra-ns-per-pair` CLI flag locally.
- Validation is strict for both default and override: positive, finite,
  float-representable (`0`, negatives, `NaN`, `Infinity`, non-numbers fail).
- The value and its source (`source=default` or `source=override`) are written
  to the preregistration receipt `p451-budget-receipt.txt` BEFORE build/run and
  reduction. Never change the threshold after looking at the data.

## Dispatching a measurement

Run the workflow (e.g. via the repository's manual copy of `p451_slot.yml`),
entering a positive finite ns/pair decimal, or leave the default:

- default 50: leave the input empty (uses the `'50'` default);
- override, e.g. 80: set `max_extra_ns_per_pair` to `80`.

## Reducing a downloaded artifact locally

From the artifact bundle (`p451-raw/regions-{8,9,16}.jsonl`):

```
python -B -I docs/perf/p451/p451_slot_tools.py \
  p451-raw/regions-8.jsonl p451-raw/regions-9.jsonl p451-raw/regions-16.jsonl
```

(this uses the 50 ns/pair default; `max_extra_ns_per_pair_source` in the JSON
output reads `default`), or with an explicit override:

```
python -B -I docs/perf/p451/p451_slot_tools.py \
  --max-extra-ns-per-pair 80 \
  p451-raw/regions-8.jsonl p451-raw/regions-9.jsonl p451-raw/regions-16.jsonl
```

(source reads `override`). Other CLI modes: `--validate-budget VALUE`
(preflight-only strict validation), `--reduction-json FILE` (re-render), and
`--selftest` (synthetic 12-cycle fixture: default, override, invalid-value
rejections, and reducer invariants).
