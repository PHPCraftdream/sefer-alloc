# T671B — more than four threads and fragmentation: preregistration

Task #671 (continuation). The #671 coverage pass measured the G1 single-thread
scenarios, the two- and four-thread exchange cells, `small_handoff`,
`large_handoff`, `aligned_128`/`aligned_64k` and the realloc-x2 chains. Two
loads were left unmeasured and are preregistered here, before any run:
(a) the exchange load above four threads (8 and 16), (b) fragmentation — the
memory a mixed-lifetime, mixed-size load keeps. "Real programs" stays out of
scope. Sources: `docs/perf/T671_UNMEASURED_LOADS_PREREG.md` (items 1–5,
measured; item 6 deferred), `docs/perf/P651_PAIR_SLOT_USAGE.md`,
`.github/workflows/p651_pair.yml`, `docs/perf/p651/`. No shipping allocator
change, no `Cargo.toml` change, no new workflow. Nothing has been dispatched;
no data exists for these targets; the targets and bounds below were fixed
before any run. A ratio above a preregistered bound here is TRIAGE (an opt-in
target over 1.10), not proof of a genuine slowdown; every loss found later
gets its own separate task.

Slot note: the P651 judge drives the allocator through direct named statics
(judge arms `sefer_default`/`mi` for G1 scenarios, `sefer`/`mi` for the p321
exchange cells; harness allocations do NOT route through
`#[global_allocator]`). Scenario inputs are validated by `p651_tools.py`
`check_scenarios` against `ALLOWED_SCENARIOS`
(`docs/perf/p651/p651_tools.py:61-84`), which now carries `frag_mix` and the
four new cells `exchange_fixed64_t8`, `exchange_fixed64_t16`,
`exchange_mixed_t8`, `exchange_mixed_t16`, all opt-in only; the default
scenario list (the canonical seven) is unchanged, so every existing digest
stays byte-for-byte reproducible. Exchange dispatches must be all-exchange
(no mixing with G1 scenarios) and accept only the odd seeds 1..31.

Dispatch refs (all commands): GitHub `workflow_dispatch` `--ref` takes a
branch or TAG, not a raw SHA. The coordinator pushes an IMMUTABLE measurement
tag resolving EXACTLY to the full `<SHA>` and passes the full SHAs quoted:
`-f base_ref='<SHA>' -f head_ref='<SHA>'`. Both refs are the SAME pushed full
`<SHA>` here (a standing baseline against mimalloc, not a feature delta);
before the first dispatch, verify by hand that the tag resolves to the
intended pushed full SHA. Jobs on any other commit are void by the
first-job rule.

## Item 1 — exchange at 8 and 16 threads (`exchange_*_t8`, `exchange_*_t16`)

Prior art: P647/P668 measured the xmalloc remote cells at T2/T4 only
(`docs/perf/p647/p647_tools.py` grid; `docs/perf/t668/*/digest.md`); the
p321_mt_judge workload is already thread-count general (producers
`T/2`, consumers `T - T/2`, `BATCHES=1024` distributed by `b % p_count`,
bounded forward lanes per consumer, fixed work plan of 262144 payloads with
262144 remote frees, seed permuting IDs and byte patterns but never sizes;
`examples/p321_mt_judge/xmalloc.rs`), so the extension is exactly the
`--threads 1|2|4|8|16` gate (`examples/p321_mt_judge/enabled.rs`, task #671)
plus the four scenario registrations. Every launch's record identity
(case/variant/shape/T/cell_id/arm/seed/mode), the untimed oracle evidence per
(build, judge arm) pair, and the checksum/trace equality between the timed
and oracle launches are enforced fail-closed by `p651_tools.py` (`run`,
`collect_dir`, `load_rows`, `check_oracle_rows`), unchanged. Standard CI
runners are 4-vCPU, so T8/T16 measure oversubscribed handoff on the same
machine class as T2/T4 — a scaled-contention measurement, not a scaling law.

- Decision dirs: `docs/perf/t671b/exchange_linux/prereg.json`,
  `docs/perf/t671b/exchange_windows/prereg.json` (validated).
- `kind: "opt-in"`, targets = the four new cells, `target_ratio: "head/mi"`,
  `target_bound: 1.1`, `memory: "reported"`, `max_runs: 1`, hosts 10, seeds
  `1,3,5,7,9,11,13,15`, classes EPYC 7763 + EPYC 9V74 (Linux) / 7763 + 9V45
  (Windows), as T659/T668/T671.

```sh
gh workflow run p651_pair.yml --ref '<MEASUREMENT_TAG>' \
  -f note="t671b exchange 8 and 16 threads production vs mimalloc, linux" \
  -f base_ref='<SHA>' -f head_ref='<SHA>' \
  -f base_features=production -f head_features=production \
  -f scenarios="exchange_fixed64_t8 exchange_fixed64_t16 exchange_mixed_t8 exchange_mixed_t16" \
  -f seeds="1,3,5,7,9,11,13,15" -f os=linux -f hosts=10
```

```sh
gh workflow run p651_pair.yml --ref '<MEASUREMENT_TAG>' \
  -f note="t671b exchange 8 and 16 threads production vs mimalloc, windows" \
  -f base_ref='<SHA>' -f head_ref='<SHA>' \
  -f base_features=production -f head_features=production \
  -f scenarios="exchange_fixed64_t8 exchange_fixed64_t16 exchange_mixed_t8 exchange_mixed_t16" \
  -f seeds="1,3,5,7,9,11,13,15" -f os=windows -f hosts=10
```

## Item 2 — fragmentation (`frag_mix`)

Prior art: only the PH3C fragmentation stand (`examples/ph3c_frag_stand.rs`,
`docs/perf/PH3C_FRAG_STAND.md`) — old sefer vs an experimental branch, no
mimalloc, no end-of-load retention figure — T671 item 6 deferred this gap.
`frag_mix` (`examples/g1_wild_judge/frag_mix.rs`) fills 4096 slots with a
fixed 16-entry size list spanning 16 B..64 KiB (the seed permutes the
assignment, never the list, exactly the p321 `MIXED_SIZES` convention), then
runs 8 churn rounds at scale 1 in which every non-long slot is freed and
refilled in place when the seeded coin says so while every 4th slot stays
live for the whole load (geometric mixed lifetimes; freed and kept blocks
interleave), and finally drains everything. Blocks are touched one byte per
4 KiB page through the existing `touch_pages` helper (the `large_dense`
idiom), so the resident set is page-populated; the whole load runs inside the
judge's timed region. The report figure is the pair the G1 record always
carries for EVERY arm — `peak_rss` (kernel high-water mark of the load) and
`end_rss` (read after the drain) — so end and peak resident memory are
reported for both allocators (one process per arm; `p651_tools.py` keeps both
fields in `KEEP`, medians them per arm in `MEDIANS`, bounds them in
`load_rows`, and `render_job` prints the paired head/base peak). The
preregistered decision is the TIME ratio `head/mi` on the seeded series; the
memory fields are the measured quantity and are reported, not guarded
(`memory: "reported"`), because a retention difference after the drain is the
finding this scenario exists to measure, not a cost. Contract test:
`tests/t671b_judge_contract.rs` (frozen work, mixed lifetimes, mixed sizes,
same-thread frees, drain to zero, unused face untouched);
`tests/t671b_p651_contract.test.mjs` (registrations, routing, thread gate,
report fields).

- Decision dirs: `docs/perf/t671b/frag_linux/prereg.json`,
  `docs/perf/t671b/frag_windows/prereg.json` (validated).
- `kind: "opt-in"`, `target: ["frag_mix"]`, `head/mi`, `1.1`, memory
  reported, `max_runs: 1`, hosts 10, seeds/classes as above.

```sh
gh workflow run p651_pair.yml --ref '<MEASUREMENT_TAG>' \
  -f note="t671b frag mix production vs mimalloc, linux" \
  -f base_ref='<SHA>' -f head_ref='<SHA>' \
  -f base_features=production -f head_features=production \
  -f scenarios="frag_mix" -f seeds="1,3,5,7,9,11,13,15" \
  -f os=linux -f hosts=10
```

```sh
gh workflow run p651_pair.yml --ref '<MEASUREMENT_TAG>' \
  -f note="t671b frag mix production vs mimalloc, windows" \
  -f base_ref='<SHA>' -f head_ref='<SHA>' \
  -f base_features=production -f head_features=production \
  -f scenarios="frag_mix" -f seeds="1,3,5,7,9,11,13,15" \
  -f os=windows -f hosts=10
```

## Activation evidence

No allocator change is preregistered here: base and head are the SAME pushed
full `<SHA>` with the same features, so there is no activation to evidence.
The evidence that the arms are comparable is the slot's own fail-closed work
identity: identical `ops`/`checksum` per (scenario, seed) across arms (a
difference voids the job), and for the exchange cells additionally the
untimed oracle rows proving 262144 remote frees per launch per (build, judge
arm) with checksum/trace equal to the timed record. If a later change is
measured THROUGH these scenarios, that change names its own activation
evidence in its own prereg per `P651_PAIR_SLOT_USAGE.md`.

## Validation performed (load only)

`python -B -I -X utf8` + `p651_report.load_prereg` with `p651_tools` on each
of the four `docs/perf/t671b/*/prereg.json`: all four load OK (seeded shape,
`max_runs` 1, `seeded_control: job-geomean`), and every target is inside
`ALLOWED_SCENARIOS`. `python docs/perf/p651/p651_tools.py selftest`: PASS
(2183 checks) with the new registrations, the t8/t16 argv/cell-id checks and
an all-exchange mock job of 768 launches over the eight cells. Node:
`node --test tests/t671b_p651_contract.test.mjs` PASS (6 tests);
`node scripts/verify-structure-limits.mjs` PASS. No bench or dispatch was
run; the Rust contract test compiles and runs on CI (docs-consistency
`rustc --test` loop) and was only `cargo check`-ed locally.

## Void and verdict rules

Slot rules verbatim (`P651_PAIR_SLOT_USAGE.md`, `p651_report.py`): void on
attempt/trial/another-note/beyond-`max_runs`, any `spec.json` series key
(`note, os, base_sha, head_sha, base_features, head_features, scenarios,
lock_a, lock_b, rustc`) or seed differing from the first valid job, arms
doing different work (`ops`/`checksum`, and trace identity for exchange), a
missing file, two equal link orders, or a job that did not finish. Seeded
series: one run; per-seed control gate superseded by
`seeded_control: job-geomean` — the job base_again/base geometric mean over
all seeds and rounds must lie in [0.985, 1.015] inclusive; per-seed values
print and decide nothing. Verdict per preregistered CPU class: NO-GO on a
point above 1.1, UNDECIDED below 3 anchor-valid jobs or a CI above 1.1, else
GO; any class NO-GO → NO-GO, else any UNDECIDED → UNDECIDED; memory
reported only (no breach rule). A target point above 1.1 is a triage
outcome that nominates its own follow-up task; it is not, by itself, a
genuine-slowdown finding.

## Requested changes, tests, revert

| change | test | to revert |
|---|---|---|
| `examples/p321_mt_judge/enabled.rs`: `--threads` accepts 8 and 16 (gate, refusal text, CLI doc line) | `tests/t671b_p651_contract.test.mjs` (thread gate); `docs/perf/p651/p651_selftest.py` argv/cell checks; the judge's own fixed-work plan asserts in oracle mode | narrow the gate back to `1 \| 2 \| 4` |
| `docs/perf/p651/p651_tools.py`: `frag_mix` + 4 exchange cells in `ALLOWED_SCENARIOS`/`EXCHANGE_CELLS` | `tests/t671b_p651_contract.test.mjs` (frozen lists); `p651_selftest.py` `inputs`/`exchange_inputs` | remove the four names / one name |
| `examples/g1_wild_judge/frag_mix.rs` (new), routing in `enabled.rs`/`workloads.rs` | `tests/t671b_judge_contract.rs` (frozen counts, interleave, histogram, drain); routing asserted by `tests/t671b_p651_contract.test.mjs` | delete the file and the routing entries |
| `docs/perf/p651/p651_selftest.py`: opt-in and exchange checks for the new names | the selftest the docs-consistency action invokes once (`.github/actions/ci-docs-consistency/action.yml:80`) | drop the added checks |
| `tests/t671b_judge_contract.rs` (new), wired into the docs-consistency `rustc --test` loop | itself, on CI | delete the file and the loop entry |

All tool/judge changes are covered by the always-on docs-consistency wiring.
Runtime behaviour of the new scenarios has not been exercised by this chunk
(no local build or run); no test success is claimed for runs not observed
here.
