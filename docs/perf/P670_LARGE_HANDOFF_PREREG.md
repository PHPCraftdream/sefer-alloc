# P670 — production-fast vs production after #618 (P673 repeat): P651 slot preregistration

Task #670. Repeats the P673 anomaly (task #618, `docs/perf/P673_LARGE_HANDOFF.md`:
`production-fast` slower than `production` on both OS). Amended 2026-12-26:
runs on the EXISTING seeded P651 pair slot (`docs/perf/P651_PAIR_SLOT_USAGE.md`,
`.github/workflows/p651_pair.yml`, `docs/perf/p651/p651_tools.py`) — no bespoke
harness; this file replaces the earlier bespoke-harness draft entirely. Written
before any dispatch; no data taken. No shipping allocator change. The P651
slot is reused because it already provides everything this decision needs:
paired arms with a base_again control on the same VM, the seeded (round, seed)
paired analysis with per-seed anchor gates, and untimed `internals
bench-internals` diag builds carrying the activation counters.

## Series identity

- Seeded prereg: `kind: "opt-in"`, `target: ["large_handoff"]`,
  `target_ratio: "head/base"`, `target_bound: 1.05`, `memory: "reported"`
  (listed, no threshold, no NO-GO), `max_runs: 1`, hosts `10`.
- Scenario `large_handoff` ONLY — opt-in slot scenario (`p651_tools.py:58-60`;
  never a default; judge arm asserted to `sefer_default`/`mi`; `sefer_default`
  installs `CachedPayloadDecommit::Keep`, like `examples/p673_large_handoff.rs:13-15`).
- Judge seeds `1,3,5,7,9,11,13,15` (distinct under `Rng(seed | 1)`,
  `enabled.rs:277`).
- Known layout delta, stated up front: the judge scenario allocates through
  the `ArmAlloc` face at **alignment 8** (`scenarios.rs`, `A::alloc(1 << 20)`),
  where the P673 harness used **layout alignment 16** — and harness
  allocations do NOT route through the `#[global_allocator]` — so these
  numbers are NOT comparable to P673's, only to the same-commit production
  pair judged here.
- All series (main pair and every exclusion) use base `production`; the
  mimalloc arm is a printed reference only and no decision rests on it.
- Refs: `base_ref` = `head_ref` = the FIRST integrated #670 commit — earliest
  integrated commit containing the `large_handoff` scenario + slot opt-in +
  this amendment (feature-set decision like P657/P658; `plan` records
  `same: true`). Not an old SHA; the earlier pinned `cc702f9e…` is void.
- **`prereg.json` takes NO SHA fields.** The frozen full SHA is recorded in
  every dispatch (`base_ref`/`head_ref`) and verified by hand against the
  job's `spec.json`; jobs on any other commit are void by the slot's rule.
- Fixed `cpu_classes`, verbatim from prior preregs/digests (normalized
  `cpu_model`, case preserved). Linux (`t659/prereg.json`,
  `P686_LINUX_DIGEST.md:72,176`): `"AMD EPYC 7763 64-Core Processor"`,
  `"AMD EPYC 9V74 80-Core Processor"`. Windows (`P679_WINDOWS_DIGEST.md:72,124`):
  `"AMD EPYC 7763 64-Core Processor"`, `"AMD EPYC 9V45 96-Core Processor"`.

## Scenario contract (implemented in the judge)

- P673 workload: owner holds 1000 live 1 MiB page-touched blocks; each of
  20,000×`scale` steps hands a judge-RNG-selected block to a consumer thread
  over `mpsc::sync_channel(64)` and allocates a replacement. Fill untimed.
- Timer covers ONLY the replacement loop (`arm_entry::timed` classifies the
  override as NOT-idle); channel drop, join, exit are outside. 1 op per
  replacement → `ns_per_op` == P673 `ns_per_step`. Sub-window metric
  (CLAUDE.md R14-3): the exact axis P673 published, NOT comparable to any
  full-round judge figure.
- Work identity: equal `ops`/`checksum` per (scenario, seed) across arms;
  the scenario asserts the joined consumer free count equals the step count.
- RSS: no asserted or recorded RSS in the scenario — the in-loop every-100
  sample is latched and black-boxed only; reported `peak_rss`/`end_rss` are
  the slot runner's own samples (`p651_tools.py:60-64`).

## Arms (one series = one counted run, per system)

Extras of `production-fast` over `production` (`Cargo.toml:555`): `small-lane-batch`,
`peak-retention`, `dense-large-huge`, `windows-64k-pages`, `class-run-records`,
`large-region`, `windows-large-spans`, `windows-large-64k-pages`. Exclusion
heads are `production` + ALL extras EXCEPT the named one, dependencies
included; the umbrella is never re-enabled as a list.

1. Main pair: base `production`, head `production-fast` — Linux and Windows.
2. Linux: head F-minus-`large-region`.
3. Windows, two independent exclusions, both KEEPING `large-region`:
   F-minus-`windows-large-spans` and F-minus-`windows-large-64k-pages`;
   decided independently, a split result is the expected discriminator.

## Verdict rule (slot seeded opt-in, verbatim)

- Per job, take the geometric mean of the eight (round, seed) cell ratios
  in each round and a 95 % t interval over the twelve round ratios. Per
  class, take the geometric mean and 95 % t interval over the anchor-valid
  job points.
- Per preregistered class, over its ANCHOR-VALID jobs: FIRST the floor —
  fewer than 3 anchor-valid jobs → UNDECIDED (no valid job → UNDECIDED);
  THEN the class CI: point above 1.05 → NO-GO, CI upper above 1.05 →
  UNDECIDED, else GO. Memory only reported.
- Anchor: per-seed `base_again/base` in [0.985, 1.015] inclusive; a
  scenario's anchor holds only when every seed's gate passes.
- Overall: any class NO-GO → NO-GO; else any UNDECIDED → UNDECIDED; GO only
  when every preregistered class passes. All class outcomes printed; the
  all-classes pool is descriptive; non-preregistered classes are descriptive
  TIMING only, still in the memory listing.
- An exclusion NOMINATES its feature only if, in the SAME preregistered
  class, the main pair is NO-GO (point above 1.05) and the ablated head is
  GO (point ≤ 1.05, CI within bound); an UNDECIDED outcome in either series
  never nominates. Dependency closure names the GROUP, not the single flag;
  nomination, not proof.

## Activation evidence (slot diag builds; absence blocks attribution, not the verdict)

From the RAW untimed `internals bench-internals` diag records of BOTH builds
on ALL hosts, per (build, seed):

- Linux: `large_region.in_force.runs_carved` (`region_always.rs:40-45`)
  positive with the region config resolved (`mode: Auto`) in the FULL head
  only (absent in `production` and F-minus-`large-region`) — WHOLE-RUN
  counters, no per-loop attribution.
- Windows: `win64k_large_reservations` (`enabled.rs:557-559`) positive and
  higher in the full head for the F-minus-`windows-large-64k-pages`
  contrast — WHOLE-RUN count only; NO proof about reused blocks from the
  initial fill; no per-step span-size record exists, so per-mechanism
  attribution inside the loop is NOT claimed.

## Limitations

- NO causal claim; exclusions nominate feature groups only. One run per
  series; loop-only timer; only today-vs-today ratios within a series —
  no cross-SHA comparison to P673 or anything else. VM physical independence
  unknown, not claimed. A class below the 3-anchor-valid-job floor is
  UNDECIDED, not negative.

## Results directories and dispatch (added before any dispatch)

One decision directory per series under `docs/perf/t670/`, each with its own
`prereg.json`. `<SHA>` is the frozen commit of the Refs rule above; every series
uses it as both `base_ref` and `head_ref`, with `base_features=production`,
`scenarios=large_handoff`, `seeds=1,3,5,7,9,11,13,15`, `hosts=10`.

`ALL` below means `production,small-lane-batch,peak-retention,dense-large-huge,windows-64k-pages,class-run-records,large-region,windows-large-spans,windows-large-64k-pages`.

| directory | `note` | `os` | `head_features` |
|---|---|---|---|
| `linux` | `t670 large handoff, linux` | linux | `production-fast` |
| `windows` | `t670 large handoff, windows` | windows | `production-fast` |
| `linux_no_region` | `t670 large handoff, linux no region` | linux | `ALL` without `large-region` |
| `windows_no_spans` | `t670 large handoff, windows no spans` | windows | `ALL` without `windows-large-spans` |
| `windows_no_64k` | `t670 large handoff, windows no 64k` | windows | `ALL` without `windows-large-64k-pages` |

```sh
gh workflow run p651_pair.yml -f note="<note>" -f os=<os> -f hosts=10 \
  -f base_ref=<SHA> -f head_ref=<SHA> \
  -f base_features=production -f head_features=<head_features> \
  -f scenarios=large_handoff -f seeds="1,3,5,7,9,11,13,15"
```
