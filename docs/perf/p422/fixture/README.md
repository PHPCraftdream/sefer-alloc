# P422 fixture: synthetic idle-protocol records

`idle_synthetic.jsonl` — 70 hand-generated records (10 reps x 7 arms:
`sefer`, `sefer_idle1`, `sefer_cache1g`, `sefer_cache1g_idle1`,
`sefer_cache2g`, `sefer_cache2g_idle1`, `mi` — the cache1g/cache2g arms are
the paired Lazy profile controls of the same-profile IdleRelease treatments)
for the scenario `large_dense_idle1`, exercising the full `idle_protocol`
schema of `examples/g1_wild_judge/idle_diag.rs`. SYNTHETIC ONLY: no judge
was ever built or run for P422; nothing here is a measurement.

Used only for offline, read-only testing of `../p422_slot_validator.py`
(kind `idle`) and `../p422_slot_reducer.py` (kind `idle`), e.g.:

    python3 -B -I docs/perf/p422/p422_slot_validator.py \
        docs/perf/p422/fixture/idle_synthetic.jsonl large_dense_idle1 idle 10
    python3 -B -I docs/perf/p422/p422_slot_reducer.py \
        docs/perf/p422/fixture/idle_synthetic.jsonl OUT.md large_dense_idle1 idle

`idle_synthetic_invalid_window2.jsonl` — one synthetic treatment record
(`rep=1`, arm `sefer_idle1`) whose `release_oracle` carries
`idle_events_single_op_window = 2` (with matching list/total), violating the
validator's at-most-one-release-span-per-qualifying-owner-event policy for
the single-op window. Used only as an INVALID control of the validator
self-test; it must be rejected.

`idle_synthetic_invalid_confirm2.jsonl` — the same synthetic treatment
record (`rep=1`, arm `sefer_idle1`) but with
`idle_events_single_op_window = 1` and `idle_confirmed_single_op_window
= 2` (whole-run `idle_confirmed = 2`, attempted delta / tagged events 1,
matching list/total arrays): ONE attempted idle event behind TWO
captured confirmations, violating the validator's
at-most-one-confirmed-release-in-the-single-op-window policy
(`EventRecord::confirmed_release` is a per-event boolean flag; each
release attempt yields at most one captured RELEASED event). Second
INVALID control of the validator self-test; it must be rejected.

The validator has a built-in self-test mode that runs all three controls
(valid fixture accepted, both invalid fixtures rejected by their specific
rejection tokens):

    python3 -B -I docs/perf/p422/p422_slot_validator.py selftest

The base-root-schema subset was additionally validated (kind `base`, read
only) against the REAL committed P381 records
(`docs/perf/p381/results/*/raw.jsonl`) and P410 records
(`docs/perf/p410/results/*/raw.jsonl`), which predate the idle keys; see
`../p422_slot_validator.py` docstring.

The validator's idle kind also accepts the no-pause control scenario
`large_dense_idle1_nopause` (same 7 arms, 10 reps): there the judge oracle
requires ZERO idle events over the WHOLE control run (not only the op
window); the fixture above covers only `large_dense_idle1` (pause 1500 ms).
