# P448 small free with no in-window flush — offline Callgrind per-function Ir table

This report is a **strictly offline, read-only** per-function breakdown in the
P433 style. The generator `docs/perf/p448/p448_callgrind_function_table.py`
reads the archived raw Callgrind profiles under `docs/perf/p448/results/`
and imports the strict P426 raw parser
(`docs/perf/p426/p426_callgrind.py`). The task #448 slot was dispatched and
its archived profiles validate successfully; this report is regenerated from
those records. No new measurement, build, or profile was produced to generate
this report.

**Ir is an instruction count, not time.** Callgrind counts executed
instructions (the instrumented diag build); an Ir share says nothing about
wall-clock ns, cycles, cache or TLB behavior, and Ir figures are never compared
against ns figures from any series.

## Sourcing and provenance

- This run's profiles are archived under
  `docs/perf/p448/results/<scenario>/callgrind_<scenario>_<arm>_rep<r>.out`
  for `scenario ∈ {growmix, grow64}`, `arm ∈ {sefer, mi}`, `rep ∈ {1, 2}`,
  each paired IN THE SAME DIRECTORY with its archived judge record
  `judge_p448_cg_<scenario>_<arm>_rep<r>.json`. All expected profile/judge pairs
  pass the profile and judge identity checks; partial or mismatched archives
  fail closed.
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

- Profile rows are generated from the archived P448 run `49462230842`; all four cells per scenario validate their marker window and free-call oracle. For Sefer, `Run::free` is the largest self-Ir function, followed by `dispatch::a_dealloc`; these are marker-window self-Ir counts, not elapsed time. The scenario-level comparison appears in the main report and keeps units Ir.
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

## Scenario growmix

#### growmix sefer rep1 — marker `g1_wild_judge::enabled::p448_no_flush::callgrind_free_growmix_interval`

- total marker-window Ir (denominator of every share): 43341
- marker self Ir: 3758
- free-symbol function under the marker: <g1_wild_judge::enabled::run::Run>::free
- free calls under the marker (explicit calls= denominator; expected P448 free count): 416
- functions in the window (rows below): 5

| object | function | self Ir | incoming calls | self Ir share of window | self Ir per free |
|---|---|---|---|---|---|
| g1_wild_judge | <g1_wild_judge::enabled::run::Run>::free | 20384 | 416 | 47.0317% (self Ir 20384 / total window Ir 43341) | 49.0000 Ir/free call (self Ir 20384 / 416 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::dispatch::a_dealloc | 19111 | 416 | 44.0945% (self Ir 19111 / total window Ir 43341) | 45.9399 Ir/free call (self Ir 19111 / 416 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::p448_no_flush::callgrind_free_growmix_interval | 3758 | n/a (no explicit calls= record) | 8.6708% (self Ir 3758 / total window Ir 43341) | 9.0337 Ir/free call (self Ir 3758 / 416 free calls) |
| g1_wild_judge | sefer_registry::registry::heap_core::free::dealloc_fast::lane_bank_chance | 76 | 1 | 0.1754% (self Ir 76 / total window Ir 43341) | 0.1827 Ir/free call (self Ir 76 / 416 free calls) |
| g1_wild_judge | sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance | 12 | 1 | 0.0277% (self Ir 12 / total window Ir 43341) | 0.0288 Ir/free call (self Ir 12 / 416 free calls) |

#### growmix sefer rep2 — marker `g1_wild_judge::enabled::p448_no_flush::callgrind_free_growmix_interval`

- total marker-window Ir (denominator of every share): 43341
- marker self Ir: 3758
- free-symbol function under the marker: <g1_wild_judge::enabled::run::Run>::free
- free calls under the marker (explicit calls= denominator; expected P448 free count): 416
- functions in the window (rows below): 5

| object | function | self Ir | incoming calls | self Ir share of window | self Ir per free |
|---|---|---|---|---|---|
| g1_wild_judge | <g1_wild_judge::enabled::run::Run>::free | 20384 | 416 | 47.0317% (self Ir 20384 / total window Ir 43341) | 49.0000 Ir/free call (self Ir 20384 / 416 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::dispatch::a_dealloc | 19111 | 416 | 44.0945% (self Ir 19111 / total window Ir 43341) | 45.9399 Ir/free call (self Ir 19111 / 416 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::p448_no_flush::callgrind_free_growmix_interval | 3758 | n/a (no explicit calls= record) | 8.6708% (self Ir 3758 / total window Ir 43341) | 9.0337 Ir/free call (self Ir 3758 / 416 free calls) |
| g1_wild_judge | sefer_registry::registry::heap_core::free::dealloc_fast::lane_bank_chance | 76 | 1 | 0.1754% (self Ir 76 / total window Ir 43341) | 0.1827 Ir/free call (self Ir 76 / 416 free calls) |
| g1_wild_judge | sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance | 12 | 1 | 0.0277% (self Ir 12 / total window Ir 43341) | 0.0288 Ir/free call (self Ir 12 / 416 free calls) |

#### growmix mi rep1 — marker `g1_wild_judge::enabled::p448_no_flush::callgrind_free_growmix_interval`

- total marker-window Ir (denominator of every share): 38631
- marker self Ir: 3758
- free-symbol function under the marker: <g1_wild_judge::enabled::run::Run>::free
- free calls under the marker (explicit calls= denominator; expected P448 free count): 416
- functions in the window (rows below): 26

| object | function | self Ir | incoming calls | self Ir share of window | self Ir per free |
|---|---|---|---|---|---|
| g1_wild_judge | <g1_wild_judge::enabled::run::Run>::free | 20384 | 416 | 52.7659% (self Ir 20384 / total window Ir 38631) | 49.0000 Ir/free call (self Ir 20384 / 416 free calls) |
| g1_wild_judge | mi_free | 8778 | 416 | 22.7227% (self Ir 8778 / total window Ir 38631) | 21.1010 Ir/free call (self Ir 8778 / 416 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::p448_no_flush::callgrind_free_growmix_interval | 3758 | n/a (no explicit calls= record) | 9.7279% (self Ir 3758 / total window Ir 38631) | 9.0337 Ir/free call (self Ir 3758 / 416 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::dispatch::a_dealloc | 3744 | 416 | 9.6917% (self Ir 3744 / total window Ir 38631) | 9.0000 Ir/free call (self Ir 3744 / 416 free calls) |
| g1_wild_judge | _mi_page_retire | 861 | 21 | 2.2288% (self Ir 861 / total window Ir 38631) | 2.0697 Ir/free call (self Ir 861 / 416 free calls) |
| g1_wild_judge | mi_bin | 337 | 63 | 0.8724% (self Ir 337 / total window Ir 38631) | 0.8101 Ir/free call (self Ir 337 / 416 free calls) |
| g1_wild_judge | mi_option_get | 116 | 86 | 0.3003% (self Ir 116 / total window Ir 38631) | 0.2788 Ir/free call (self Ir 116 / 416 free calls) |
| g1_wild_judge | _mi_arenas_free | 82 | 21 | 0.2123% (self Ir 82 / total window Ir 38631) | 0.1971 Ir/free call (self Ir 82 / 416 free calls) |
| g1_wild_judge | mi_bitmap_setN | 78 | 1 | 0.2019% (self Ir 78 / total window Ir 38631) | 0.1875 Ir/free call (self Ir 78 / 416 free calls) |
| g1_wild_judge | mi_bbitmap_setN | 70 | 21 | 0.1812% (self Ir 70 / total window Ir 38631) | 0.1683 Ir/free call (self Ir 70 / 416 free calls) |
| g1_wild_judge | mi_bitmap_clearN | 66 | 21 | 0.1708% (self Ir 66 / total window Ir 38631) | 0.1587 Ir/free call (self Ir 66 / 416 free calls) |
| g1_wild_judge | _mi_arenas_page_free | 59 | 21 | 0.1527% (self Ir 59 / total window Ir 38631) | 0.1418 Ir/free call (self Ir 59 / 416 free calls) |
| g1_wild_judge | _mi_page_free | 55 | 1 | 0.1424% (self Ir 55 / total window Ir 38631) | 0.1322 Ir/free call (self Ir 55 / 416 free calls) |
| g1_wild_judge | _mi_arenas_collect | 49 | 21 | 0.1268% (self Ir 49 / total window Ir 38631) | 0.1178 Ir/free call (self Ir 49 / 416 free calls) |
| g1_wild_judge | mi_page_map_set_range_prim | 45 | 21 | 0.1165% (self Ir 45 / total window Ir 38631) | 0.1082 Ir/free call (self Ir 45 / 416 free calls) |
| g1_wild_judge | _mi_prim_clock_now | 42 | 46 | 0.1087% (self Ir 42 / total window Ir 38631) | 0.1010 Ir/free call (self Ir 42 / 416 free calls) |
| g1_wild_judge | _mi_page_map_unregister | 25 | 21 | 0.0647% (self Ir 25 / total window Ir 38631) | 0.0601 Ir/free call (self Ir 25 / 416 free calls) |
| g1_wild_judge | __mi_stat_decrease | 22 | 42 | 0.0569% (self Ir 22 / total window Ir 38631) | 0.0529 Ir/free call (self Ir 22 / 416 free calls) |
| libc.so.6 | clock_gettime@@GLIBC_2.17 | 22 | 46 | 0.0569% (self Ir 22 / total window Ir 38631) | 0.0529 Ir/free call (self Ir 22 / 416 free calls) |
| g1_wild_judge | _mi_subproc | 8 | 23 | 0.0207% (self Ir 8 / total window Ir 38631) | 0.0192 Ir/free call (self Ir 8 / 416 free calls) |
| g1_wild_judge | _mi_page_stats_bin | 6 | 21 | 0.0155% (self Ir 6 / total window Ir 38631) | 0.0144 Ir/free call (self Ir 6 / 416 free calls) |
| g1_wild_judge | _mi_preloading | 6 | 43 | 0.0155% (self Ir 6 / total window Ir 38631) | 0.0144 Ir/free call (self Ir 6 / 416 free calls) |
| g1_wild_judge | mi_heap_main | 6 | 21 | 0.0155% (self Ir 6 / total window Ir 38631) | 0.0144 Ir/free call (self Ir 6 / 416 free calls) |
| g1_wild_judge | _mi_subproc_heap_main | 5 | 23 | 0.0129% (self Ir 5 / total window Ir 38631) | 0.0120 Ir/free call (self Ir 5 / 416 free calls) |
| g1_wild_judge | _mi_clock_now | 4 | 43 | 0.0104% (self Ir 4 / total window Ir 38631) | 0.0096 Ir/free call (self Ir 4 / 416 free calls) |
| g1_wild_judge | mi_bitmap_clear | 3 | 21 | 0.0078% (self Ir 3 / total window Ir 38631) | 0.0072 Ir/free call (self Ir 3 / 416 free calls) |

#### growmix mi rep2 — marker `g1_wild_judge::enabled::p448_no_flush::callgrind_free_growmix_interval`

- total marker-window Ir (denominator of every share): 38631
- marker self Ir: 3758
- free-symbol function under the marker: <g1_wild_judge::enabled::run::Run>::free
- free calls under the marker (explicit calls= denominator; expected P448 free count): 416
- functions in the window (rows below): 26

| object | function | self Ir | incoming calls | self Ir share of window | self Ir per free |
|---|---|---|---|---|---|
| g1_wild_judge | <g1_wild_judge::enabled::run::Run>::free | 20384 | 416 | 52.7659% (self Ir 20384 / total window Ir 38631) | 49.0000 Ir/free call (self Ir 20384 / 416 free calls) |
| g1_wild_judge | mi_free | 8778 | 416 | 22.7227% (self Ir 8778 / total window Ir 38631) | 21.1010 Ir/free call (self Ir 8778 / 416 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::p448_no_flush::callgrind_free_growmix_interval | 3758 | n/a (no explicit calls= record) | 9.7279% (self Ir 3758 / total window Ir 38631) | 9.0337 Ir/free call (self Ir 3758 / 416 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::dispatch::a_dealloc | 3744 | 416 | 9.6917% (self Ir 3744 / total window Ir 38631) | 9.0000 Ir/free call (self Ir 3744 / 416 free calls) |
| g1_wild_judge | _mi_page_retire | 861 | 21 | 2.2288% (self Ir 861 / total window Ir 38631) | 2.0697 Ir/free call (self Ir 861 / 416 free calls) |
| g1_wild_judge | mi_bin | 337 | 63 | 0.8724% (self Ir 337 / total window Ir 38631) | 0.8101 Ir/free call (self Ir 337 / 416 free calls) |
| g1_wild_judge | mi_option_get | 116 | 86 | 0.3003% (self Ir 116 / total window Ir 38631) | 0.2788 Ir/free call (self Ir 116 / 416 free calls) |
| g1_wild_judge | _mi_arenas_free | 82 | 21 | 0.2123% (self Ir 82 / total window Ir 38631) | 0.1971 Ir/free call (self Ir 82 / 416 free calls) |
| g1_wild_judge | mi_bitmap_setN | 78 | 1 | 0.2019% (self Ir 78 / total window Ir 38631) | 0.1875 Ir/free call (self Ir 78 / 416 free calls) |
| g1_wild_judge | mi_bbitmap_setN | 70 | 21 | 0.1812% (self Ir 70 / total window Ir 38631) | 0.1683 Ir/free call (self Ir 70 / 416 free calls) |
| g1_wild_judge | mi_bitmap_clearN | 66 | 21 | 0.1708% (self Ir 66 / total window Ir 38631) | 0.1587 Ir/free call (self Ir 66 / 416 free calls) |
| g1_wild_judge | _mi_arenas_page_free | 59 | 21 | 0.1527% (self Ir 59 / total window Ir 38631) | 0.1418 Ir/free call (self Ir 59 / 416 free calls) |
| g1_wild_judge | _mi_page_free | 55 | 1 | 0.1424% (self Ir 55 / total window Ir 38631) | 0.1322 Ir/free call (self Ir 55 / 416 free calls) |
| g1_wild_judge | _mi_arenas_collect | 49 | 21 | 0.1268% (self Ir 49 / total window Ir 38631) | 0.1178 Ir/free call (self Ir 49 / 416 free calls) |
| g1_wild_judge | mi_page_map_set_range_prim | 45 | 21 | 0.1165% (self Ir 45 / total window Ir 38631) | 0.1082 Ir/free call (self Ir 45 / 416 free calls) |
| g1_wild_judge | _mi_prim_clock_now | 42 | 46 | 0.1087% (self Ir 42 / total window Ir 38631) | 0.1010 Ir/free call (self Ir 42 / 416 free calls) |
| g1_wild_judge | _mi_page_map_unregister | 25 | 21 | 0.0647% (self Ir 25 / total window Ir 38631) | 0.0601 Ir/free call (self Ir 25 / 416 free calls) |
| g1_wild_judge | __mi_stat_decrease | 22 | 42 | 0.0569% (self Ir 22 / total window Ir 38631) | 0.0529 Ir/free call (self Ir 22 / 416 free calls) |
| libc.so.6 | clock_gettime@@GLIBC_2.17 | 22 | 46 | 0.0569% (self Ir 22 / total window Ir 38631) | 0.0529 Ir/free call (self Ir 22 / 416 free calls) |
| g1_wild_judge | _mi_subproc | 8 | 23 | 0.0207% (self Ir 8 / total window Ir 38631) | 0.0192 Ir/free call (self Ir 8 / 416 free calls) |
| g1_wild_judge | _mi_page_stats_bin | 6 | 21 | 0.0155% (self Ir 6 / total window Ir 38631) | 0.0144 Ir/free call (self Ir 6 / 416 free calls) |
| g1_wild_judge | _mi_preloading | 6 | 43 | 0.0155% (self Ir 6 / total window Ir 38631) | 0.0144 Ir/free call (self Ir 6 / 416 free calls) |
| g1_wild_judge | mi_heap_main | 6 | 21 | 0.0155% (self Ir 6 / total window Ir 38631) | 0.0144 Ir/free call (self Ir 6 / 416 free calls) |
| g1_wild_judge | _mi_subproc_heap_main | 5 | 23 | 0.0129% (self Ir 5 / total window Ir 38631) | 0.0120 Ir/free call (self Ir 5 / 416 free calls) |
| g1_wild_judge | _mi_clock_now | 4 | 43 | 0.0104% (self Ir 4 / total window Ir 38631) | 0.0096 Ir/free call (self Ir 4 / 416 free calls) |
| g1_wild_judge | mi_bitmap_clear | 3 | 21 | 0.0078% (self Ir 3 / total window Ir 38631) | 0.0072 Ir/free call (self Ir 3 / 416 free calls) |

## Scenario grow64

#### grow64 sefer rep1 — marker `g1_wild_judge::enabled::p448_no_flush::callgrind_free_grow64_interval`

- total marker-window Ir (denominator of every share): 1654
- marker self Ir: 71
- free-symbol function under the marker: <g1_wild_judge::enabled::run::Run>::free
- free calls under the marker (explicit calls= denominator; expected P448 free count): 16
- functions in the window (rows below): 5

| object | function | self Ir | incoming calls | self Ir share of window | self Ir per free |
|---|---|---|---|---|---|
| g1_wild_judge | <g1_wild_judge::enabled::run::Run>::free | 784 | 16 | 47.4002% (self Ir 784 / total window Ir 1654) | 49.0000 Ir/free call (self Ir 784 / 16 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::dispatch::a_dealloc | 711 | 16 | 42.9867% (self Ir 711 / total window Ir 1654) | 44.4375 Ir/free call (self Ir 711 / 16 free calls) |
| g1_wild_judge | sefer_registry::registry::heap_core::free::dealloc_fast::lane_bank_chance | 76 | 1 | 4.5949% (self Ir 76 / total window Ir 1654) | 4.7500 Ir/free call (self Ir 76 / 16 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::p448_no_flush::callgrind_free_grow64_interval | 71 | n/a (no explicit calls= record) | 4.2926% (self Ir 71 / total window Ir 1654) | 4.4375 Ir/free call (self Ir 71 / 16 free calls) |
| g1_wild_judge | sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance | 12 | 1 | 0.7255% (self Ir 12 / total window Ir 1654) | 0.7500 Ir/free call (self Ir 12 / 16 free calls) |

#### grow64 sefer rep2 — marker `g1_wild_judge::enabled::p448_no_flush::callgrind_free_grow64_interval`

- total marker-window Ir (denominator of every share): 1654
- marker self Ir: 71
- free-symbol function under the marker: <g1_wild_judge::enabled::run::Run>::free
- free calls under the marker (explicit calls= denominator; expected P448 free count): 16
- functions in the window (rows below): 5

| object | function | self Ir | incoming calls | self Ir share of window | self Ir per free |
|---|---|---|---|---|---|
| g1_wild_judge | <g1_wild_judge::enabled::run::Run>::free | 784 | 16 | 47.4002% (self Ir 784 / total window Ir 1654) | 49.0000 Ir/free call (self Ir 784 / 16 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::dispatch::a_dealloc | 711 | 16 | 42.9867% (self Ir 711 / total window Ir 1654) | 44.4375 Ir/free call (self Ir 711 / 16 free calls) |
| g1_wild_judge | sefer_registry::registry::heap_core::free::dealloc_fast::lane_bank_chance | 76 | 1 | 4.5949% (self Ir 76 / total window Ir 1654) | 4.7500 Ir/free call (self Ir 76 / 16 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::p448_no_flush::callgrind_free_grow64_interval | 71 | n/a (no explicit calls= record) | 4.2926% (self Ir 71 / total window Ir 1654) | 4.4375 Ir/free call (self Ir 71 / 16 free calls) |
| g1_wild_judge | sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance | 12 | 1 | 0.7255% (self Ir 12 / total window Ir 1654) | 0.7500 Ir/free call (self Ir 12 / 16 free calls) |

#### grow64 mi rep1 — marker `g1_wild_judge::enabled::p448_no_flush::callgrind_free_grow64_interval`

- total marker-window Ir (denominator of every share): 1391
- marker self Ir: 71
- free-symbol function under the marker: <g1_wild_judge::enabled::run::Run>::free
- free calls under the marker (explicit calls= denominator; expected P448 free count): 16
- functions in the window (rows below): 6

| object | function | self Ir | incoming calls | self Ir share of window | self Ir per free |
|---|---|---|---|---|---|
| g1_wild_judge | <g1_wild_judge::enabled::run::Run>::free | 784 | 16 | 56.3623% (self Ir 784 / total window Ir 1391) | 49.0000 Ir/free call (self Ir 784 / 16 free calls) |
| g1_wild_judge | mi_free | 338 | 16 | 24.2991% (self Ir 338 / total window Ir 1391) | 21.1250 Ir/free call (self Ir 338 / 16 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::dispatch::a_dealloc | 144 | 16 | 10.3523% (self Ir 144 / total window Ir 1391) | 9.0000 Ir/free call (self Ir 144 / 16 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::p448_no_flush::callgrind_free_grow64_interval | 71 | n/a (no explicit calls= record) | 5.1042% (self Ir 71 / total window Ir 1391) | 4.4375 Ir/free call (self Ir 71 / 16 free calls) |
| g1_wild_judge | _mi_page_retire | 43 | 1 | 3.0913% (self Ir 43 / total window Ir 1391) | 2.6875 Ir/free call (self Ir 43 / 16 free calls) |
| g1_wild_judge | mi_bin | 11 | 1 | 0.7908% (self Ir 11 / total window Ir 1391) | 0.6875 Ir/free call (self Ir 11 / 16 free calls) |

#### grow64 mi rep2 — marker `g1_wild_judge::enabled::p448_no_flush::callgrind_free_grow64_interval`

- total marker-window Ir (denominator of every share): 1391
- marker self Ir: 71
- free-symbol function under the marker: <g1_wild_judge::enabled::run::Run>::free
- free calls under the marker (explicit calls= denominator; expected P448 free count): 16
- functions in the window (rows below): 6

| object | function | self Ir | incoming calls | self Ir share of window | self Ir per free |
|---|---|---|---|---|---|
| g1_wild_judge | <g1_wild_judge::enabled::run::Run>::free | 784 | 16 | 56.3623% (self Ir 784 / total window Ir 1391) | 49.0000 Ir/free call (self Ir 784 / 16 free calls) |
| g1_wild_judge | mi_free | 338 | 16 | 24.2991% (self Ir 338 / total window Ir 1391) | 21.1250 Ir/free call (self Ir 338 / 16 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::dispatch::a_dealloc | 144 | 16 | 10.3523% (self Ir 144 / total window Ir 1391) | 9.0000 Ir/free call (self Ir 144 / 16 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::p448_no_flush::callgrind_free_grow64_interval | 71 | n/a (no explicit calls= record) | 5.1042% (self Ir 71 / total window Ir 1391) | 4.4375 Ir/free call (self Ir 71 / 16 free calls) |
| g1_wild_judge | _mi_page_retire | 43 | 1 | 3.0913% (self Ir 43 / total window Ir 1391) | 2.6875 Ir/free call (self Ir 43 / 16 free calls) |
| g1_wild_judge | mi_bin | 11 | 1 | 0.7908% (self Ir 11 / total window Ir 1391) | 0.6875 Ir/free call (self Ir 11 / 16 free calls) |

<!-- END GENERATED P448 SMALL-FREE-NO-FLUSH CALLGRIND FUNCTION TABLE -->
