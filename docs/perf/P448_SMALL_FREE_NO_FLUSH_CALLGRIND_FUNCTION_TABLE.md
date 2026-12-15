# P448 small free with no in-window flush — offline Callgrind per-function Ir table

This report is a **strictly offline, read-only** per-function breakdown in the
P433 style. Nothing was measured, built or profiled to produce it: the
generator `docs/perf/p448/p448_callgrind_function_table.py` reads only
already-committed raw Callgrind profiles under `docs/perf/p448/results/` (if
any exist) and imports the strict P426 raw parser
(`docs/perf/p426/p426_callgrind.py`). The slot is manual-only and task #448
did not dispatch it; the generated block below is therefore empty on purpose.

**Ir is an instruction count, not time.** Callgrind counts executed
instructions (the instrumented diag build); an Ir share says nothing about
wall-clock ns, cycles, cache or TLB behavior, and Ir figures are never compared
against ns figures from any series.

## Sourcing and provenance

- Profiles, when later recorded by the manual-only slot, live at
  `docs/perf/p448/results/<scenario>/callgrind_<scenario>_<arm>_rep<r>.out`
  for `scenario ∈ {growmix, grow64}`, `arm ∈ {sefer, mi}`, `rep ∈ {1, 2}`,
  each paired IN THE SAME DIRECTORY with its archived judge record
  `judge_p448_cg_<scenario>_<arm>_rep<r>.json`. `collect` requires ALL
  expected profiles AND matching judge JSON files (an empty archive yields the
  empty table; any partial archive fails closed).
- Profile arm identity is NOT inferred from the filename alone: the paired
  judge record's root `scenario`/`arm` (plus seed=1001, scale=1, P448 route
  fields and expected counts/checksum/ops) must match the cell label, and the
  raw profile header `cmd:` must carry a recognizable exact
  `g1_wild_judge[.exe]` executable token followed by the cell's scenario/arm
  arguments (tokenization preserves spaces and Windows path separators, and
  only arguments after the `g1_wild_judge[.exe]` token are inspected, never
  path substrings). A missing executable token, a `cmd:` with no scenario/arm
  arguments (e.g. executable only), ambiguous executable tokens, or wrong
  arguments all fail closed; there is no paired-JSON fallback when the
  profile `cmd:` does not identify the arm. The selftest includes synthetic
  swapped/relabelled-profile negatives (with valid marker/free counts,
  including a generic-binary `cmd:` with no arguments) that must fail.
- Rows cover the marker window only: the
  `callgrind_free_<scenario>_interval` toggle-collect window, whose
  containment (every positive-self-Ir function is the marker or reachable from
  it) is enforced fail-closed per cell before any figure is produced.
- The per-free denominator is the number of **explicit `calls=` records to the
  profiled free symbol `<g1_wild_judge::enabled::run::Run>::free`** inside the
  marker window; the generator also asserts it equals the P448 expected free
  count (16 for `grow64`, 416 for `growmix`). A cell without an explicit free
  record is rejected, never reported as an implicit 1.
- The invariant that the sum of per-function self Ir equals the total
  marker-window Ir is asserted per cell (an error, not a warning); inclusive Ir
  is never summed.

## What is NOT established

- No ns, cycles or wall-clock attribution per function. Ir is not time.
- No TLB or cache attribution: the profiles carry the Ir event only.
- No portability claim: the profiles come from one hosted-runner architecture
  under an instrumented diag build at scale 1; nothing extends to the
  production build, a `global_allocator` deployment, a different host, or a
  different workload.

Re-verify byte-exactness with:
`python -B -I docs/perf/p448/p448_callgrind_function_table.py --check-report docs/perf/P448_SMALL_FREE_NO_FLUSH_CALLGRIND_FUNCTION_TABLE.md`.

<!-- BEGIN GENERATED P448 SMALL-FREE-NO-FLUSH CALLGRIND FUNCTION TABLE (docs/perf/p448/p448_callgrind_function_table.py, verbatim) -->

# P448 small-free no-flush Callgrind marker-window per-function table (GENERATED — task #448)

Generator: `docs/perf/p448/p448_callgrind_function_table.py` (stdlib only, `python -B -I`, strictly offline). Verify byte-exactness with: `python -B -I docs/perf/p448/p448_callgrind_function_table.py --check-report docs/perf/P448_SMALL_FREE_NO_FLUSH_CALLGRIND_FUNCTION_TABLE.md`.

Units: **Ir = instruction count** (instrumented diag build at scale 1) — NEVER time, cycles, ns, cache or TLB behavior. Every table lists only functions inside the marker window (`callgrind_free_<scenario>_interval` toggle-collect window); the per-cell invariant sum of self Ir over ALL rows == total marker-window Ir is ASSERTED per cell (tolerance 0). Inclusive Ir is never summed. Percentages and per-free figures always name their numerator and denominator.

No committed P448 Callgrind profiles are present under `docs/perf/p448/results/` (the manual-only slot has not been dispatched; nothing was measured).

| scenario | arm | repeat | object | function | self Ir | incoming calls | self Ir share of window | self Ir per free |
|---|---|---:|---|---|---:|---|---|---|
| _no P448 Callgrind profiles_ | — | — | — | — | — | — | — | — |

<!-- END GENERATED P448 SMALL-FREE-NO-FLUSH CALLGRIND FUNCTION TABLE -->
