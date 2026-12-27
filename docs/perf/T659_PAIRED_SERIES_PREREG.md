# T659 paired series preregistration: `production` vs `production-fast`, seeded, Linux

Task #659 (finding O-8/O-9). PREREGISTERED, NOT RUN. Written before any
dispatch; the results directory will be `docs/perf/t659/`.

## Question

Is the build with the `production-fast` feature set faster than `production`
on the same commit, judged per preregistered CPU class over an eight-seed
workload series, on the wild scenario and the new deterministic holdout
`realloc_x1p25`?

## Series identity

- base and head: the SAME commit `8cfd5940ffcaf01be3c39591166d1b85696178c3`
  (feature-set decision, like P657/P658; `p651_tools.plan` accepts
  `base_sha == head_sha` and records `same: true`).
- base features `production`, head features `production-fast`.
- os `linux`, hosts `10`, one run only (`max_runs: 1` — a seeded prereg
  counts exactly one run; `max_runs: 2` is refused by `load_prereg`).
- scenarios `wild realloc_x1p25`; seeds `1,3,5,7,9,11,13,15` (8 odd seeds:
  the judge folds its seed through `Rng(seed | 1)`,
  `examples/g1_wild_judge/enabled.rs:277`, so odd seeds are pairwise
  distinct workloads; seeds whose s | 1 collide — e.g. 2 and 3 — are
  refused in both input and spec form, while noncolliding evens remain
  allowed).
- Holdout `realloc_x1p25`: judge support verified at the entry point —
  `examples/g1_wild_judge/workloads.rs:124` dispatches it to
  `scenarios::realloc_chain_x1p25`
  (`examples/g1_wild_judge/scenarios.rs:842-852`), a fixed chain of 32
  realloc steps, 64 B → 96,256 B (P337 `realloc-x1p25-1mib-copied`
  geometry). The judge ignores the seed argument for this scenario, so it
  has NO seed variation by construction: every seed carries identical work
  (same ops and checksum — an identity check, not a timing claim); the
  per-seed TIMINGS may still vary. The odd seeds give wild EIGHT DISTINCT
  RNG STATES (one judge stream per seed); for the deterministic holdout
  they are NOT eight distinct workloads — its geometry is fixed, so every
  seed runs the same chain, and the series exists there to widen the
  timing sample, not to vary the work.

## Exact workflow inputs

```sh
gh workflow run p651_pair.yml -f note="t659 prod vs prod-fast seeds, linux" \
  -f base_ref=8cfd5940ffcaf01be3c39591166d1b85696178c3 \
  -f head_ref=8cfd5940ffcaf01be3c39591166d1b85696178c3 \
  -f base_features=production -f head_features=production-fast \
  -f scenarios="wild realloc_x1p25" -f seeds="1,3,5,7,9,11,13,15" \
  -f os=linux -f hosts=10
```

## Exact `docs/perf/t659/prereg.json`

```json
{"note": "t659 prod vs prod-fast seeds, linux", "os": "linux",
 "kind": "runtime", "target": ["wild"], "max_runs": 1,
 "seeds": [1, 3, 5, 7, 9, 11, 13, 15],
 "cpu_classes": ["AMD EPYC 7763 64-Core Processor",
                 "AMD EPYC 9V74 80-Core Processor"]}
```

`cpu_classes` are the exact O5r class keys (normalized `cpu_model`, case
preserved; `p624_slot_core.parse_machine_class` / `normalize_cpu`), taken
from the two AMD class tables of `docs/perf/P686_LINUX_DIGEST.md`
(lines 72, 176).

## Verdict rule (preregistered, `seed_verdict`)

- Bounds: wild CI upper at most 1.000 (target); `realloc_x1p25` CI upper
  at most 1.015 (others bound; it is the only non-target scenario run).
  Aggregation: the geometric mean of the within-round (round, seed) cell
  ratios across seeds, then a 95 % t interval over the 12 per-round
  values.
- Runtime point NO-GO threshold is 1.015 in BOTH scenarios, evaluated only
  after a class has at least 3 valid jobs for the scenario.
- The legacy rule (pooled over all valid jobs of all classes) is applied
  per preregistered class with memory only REPORTED there: NO-GO if a
  class's point is above 1.015, UNDECIDED if a class has fewer than 3
  anchor-valid jobs for a scenario or a CI upper bound above the bound,
  else GO for that class. The decision interval is the 95 % t interval on
  log job ratios within each class, back-transformed, not the within-job
  interval. Non-preregistered classes are descriptive
  TIMING only and are still included in the memory guard.
- The memory guard (P608: median peak of head over base above 1.10 and by
  more than 64 MiB in any valid job) is applied ONCE across ALL classes; a
  breach is an immediate NO-GO.
- Overall: any class NO-GO → NO-GO; else any class UNDECIDED (including a
  preregistered class with no valid job) → UNDECIDED; GO only when every
  preregistered class passes. All class outcomes are printed in every case;
  the all-classes pool is descriptive only.
- Per-seed control: a seed whose base_again/base point is outside
  [0.985, 1.015] (tighter than the legacy job window 0.94..1.06) fails its
  own anchor gate; with seeds, a scenario's job anchor holds only when every
  seed's gate passes.

## Activation evidence (required; absent → WITHHOLD the decision)

- Per Sefer build, per seed, per host: one untimed `internals
  bench-internals` diag run is required, recorded as a (build, scenario,
  seed) cell. Activation is judged from the RAW diag records of BOTH
  builds on ALL hosts, not
  from the digest (which prints only the first valid job's differing
  counters). The harness validates equal work across arms per (scenario,
  seed) — identical ops and checksum; a work-identity check, not a timing
  claim.
- Evidence that must appear in the raw diag, else the decision is
  WITHHELD:
  - `wild`: `mag_parks` and `refill_events` both positive, and
  - `wild`: `large_region.resolved` — `mode: Auto` present in the head
    build, absent on base
    (`docs/perf/P668_LINUX_DIGEST.md:539-542`);
  - `realloc_x1p25`: the chain runs to completion in BOTH diag builds
    (32 steps, 64 B → 96,256 B; below the rm1 advice minimum, so a zero
    advice count is expected and is not evidence either way,
    `scenarios.rs:842-846`).

## Decision scope and harness facts

- The whole `production-fast` bundle is compared against `production` only;
  no per-feature attribution is made.
- Judge support was verified at the entry point
  (`examples/g1_wild_judge/workloads.rs:124`); every timed launch is one
  fresh judge process; no Criterion harness is involved.
- The report owes checked raw-derived tables plus a summary CSV and the
  cited raw logs (CLAUDE.md R22-14/R34-24 tiers); it must measure the
  committed tree — the full SHAs above — and the immutable workflow
  identity (the `p651_pair.yml` file SHA at dispatch time) is recorded
  before dispatching.

## Historical anchors (only these; nothing invented)

- Two-run series: `docs/perf/P662_WINDOWS_DIGEST.md:3` counted BOTH runs,
  51403963805 and 51415450352; under the current seeded one-run rule only
  the first would count and the second would be void ("beyond the
  preregistered number of runs").
- Class shortage: `docs/perf/P686_LINUX_DIGEST.md:72-74` — class `AMD EPYC
  7763 64-Core Processor` had only 2 valid jobs and cannot clear the
  3-anchor-valid-job floor (a per-class UNDECIDED now); hence classes are
  preregistered up front.
- Seed sensitivity: `docs/perf/P690_LARGE_DENSE_LINUX.md:10-12` — the
  earlier series' single stream was the worst of five, 1.0516
  [1.0410; 1.0623], the other four 0.977 to 0.988; one workload stream is
  not a decision basis, which is what the 8-seed series fixes. A concrete
  implication of the tighter per-seed gate: `P679_WINDOWS_DIGEST.md:124-132`
  records growmix base_again/base pooled 0.9799 — inside the legacy job
  window 0.94..1.06 but below the seeded 0.985 LOWER bound — so at least
  one previously accepted control anchor would FAIL the seeded gate. This
  prereg adopts that stricter gate knowingly; no earlier verdict is
  revised (P679 stands as written).

## No revised verdicts

Prior digests (P638..P690) stand as written. This is a NEW series under a
new `t659` note, judged only by the rule above; dispatching is a separate
explicit action and has NOT happened.
