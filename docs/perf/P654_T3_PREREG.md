# P654 T3 preregistration: does `large-region` join `production-fast`?

Written 2026-12-23, task #589, before any counted data. Design:
`docs/perf/P654_LARGE_REGION_PRODUCT_DESIGN.md`, section 3.

## Amendment: T1 and T2 are not run

- **T1** (`docs/perf/P654_T1_PREREG.md`) asks whether the product keeps the speed of the throwaway emulator. It
  guarded the decision to go on building. The product is built, and nothing ships from the emulator.
- **T2** asks for the same against mimalloc that T3 asks, without comparing to today's `production-fast`.
  T3 keeps T2's bounds (upper bound over mimalloc 1.00, peak 1.10, no region in the other scenarios).
- **What was known when this was written:** the tooling trials 51348750731 and 51359988078 (never evidence).
  In the second one `large_dense` with mode `Auto` was at 0.965 to 0.976 of mimalloc on three AMD hosts, peak
  1636 against 1858 MiB. They used the old judge, whose ratios to mimalloc are off by up to about 10 %
  (`docs/perf/P657_JUDGE_SHIFT_RESULTS.md`), so the outcome here is open.

## What is measured

- **Builds:** both at `db706b5051c799b8b2792dec8669fb7b3676a2f0`; base `production-fast`, head
  `production-fast large-region` (default mode `Auto`, default sizes). Pair tool `docs/perf/P651_PAIR_SLOT_USAGE.md`.
- **Entry point:** `sefer_default`, `GlobalAlloc` of a static `SeferAlloc::new(Keep)`, with the per-arm judge
  (record field `dispatch` = `per_arm`; see the correction at the end).
- **Linux:** two dispatches of six hosts, **both counted, whatever the first shows**, because the tool does not
  choose hosts; eight scenarios (`large_dense` and the seven G1 ones).
- **Windows:** one dispatch of six hosts, seven G1 scenarios. The feature does nothing there; the run guards the
  added compares.
- **Condition:** dispatched only after the judge passed `docs/perf/P658_JUDGE_ISOLATION_PREREG.md`. If the judge
  has to change, the commit above changes with a dated line here, before data.

## Rules (Linux, `docs/perf/p654/t3_linux/prereg.json`)

- **GO** needs all of: `large_dense` head/mi with an upper bound of at most 1.00; the seven G1 scenarios with an
  upper bound of head/base of at most 1.015; no memory breach over base; the median peak of `large_dense` in
  every job at most 1.10 of mimalloc's.
- **NO-GO:** the point of `large_dense` head/mi above 1.00, a G1 point above 1.015, a memory breach, or a peak
  above 1.10. Otherwise undecided: the feature stays a separate switch.
- **Windows:** a G1 point above 1.015 stops the promotion until it is explained.

## Activation evidence

Diagnostic build of the head, per host, one launch per scenario: `large_region.in_force` resolves to `Auto`; in
`large_dense` the gate opens and regions and runs are above zero; in the other seven `regions_created` is 0 and
`gate_open` false. Timed launches: `anon_huge_peak` over `peak_rss` of the head in `large_dense` at least 95 %. A host that misses this
does not count, and the reason is reported.

> **Correction, 2026-12-23, before any result was read.** The pair tool keeps only selected fields of a timed
> record, so `dispatch` is visible in the diagnostic records only (one per scenario, build and host). The
> choice depends on the arm name alone and both builds come from the same judge source.

## Second series, T3b (written 2026-12-23, before its runs)

- **Why:** T3 ended undecided (`docs/perf/P654_T3_RESULTS.md`): `large_dense` 0.9970 [0.9899; 1.0042], and `wild` and `phase` lost on
  Intel with no region created. The code changed: the feature no longer moves any field of the heap, and the
  inlined Large paths only test and skip. The routing, the sizes and the rules of the feature are the same.
- **Builds:** both at `b76b73f6ce9acf1e243486b7e98ebc7288bb1f5b`; features, tool, scenarios, entry point as in T3.
- **Runs:** Linux only, two dispatches of six hosts, **both counted**, note `p654 t3b large-region without heap growth, linux`,
  records `docs/perf/p654/t3b_linux/`. The hosts of T3 do not count. Windows is not repeated: the feature is inert
  there and no point was above 1.0054.
- **Rules and activation evidence:** those of T3, unchanged. GO: the feature joins `production-fast`. Still
  undecided or NO-GO: it stays separate, and an exception is up to the owner. A further series only for a
  further change of the code, stated here before its data.
- **Known before writing this:** all of T3, including the split by processor.
