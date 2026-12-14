# P428 Callgrind marker-window per-function table (task #433) — offline analysis of committed profiles; no code and no default changed

This report is a **strictly offline, read-only** per-function breakdown of the
already-committed raw Callgrind profiles from the P428 slot archive: the
script reads the committed raw profiles stored under
`docs/perf/p428/results/` for the scenarios growmix and grow64.
Nothing was measured, built or profiled to produce it: the generator imports
the strict P426 parser (`docs/perf/p426/p426_callgrind.py`) and its fail-closed
marker-window oracle, parses the committed profiles, and derives every figure
below from those bytes only.

**Ir is an instruction count, not time.** Callgrind counts executed
instructions (the instrumented diag build); an Ir share says nothing about
wall-clock ns, cycles, cache or TLB behavior, and Ir figures are never
compared against ns figures from the same or any other series.

**No mi arm exists for P428.** The P428 archive contains no Callgrind profiles
for the `mi` arm. The P426 mi profiles are a different run at a different slot
commit with different binaries; they are deliberately NOT substituted here,
and no OFF/ON-vs-mi Callgrind comparison is drawn from this table.

## Sourcing and provenance

- Archive: the committed P428 slot archive (growmix + grow64 scenario
  jobs); the exact archive run id, slot commit and the base `main` commit
  the raw profiles were recorded on are extracted by the script from the
  committed `docs/perf/p428/results/README.md`-accompanying per-scenario
  `manifest.sha256` headers and are stated in the generated block and the
  companion CSV below (this narrative carries no identifiers).
- The parser reads the **committed** profile files only; gzip pack containers
  in the archive are not needed for this table and none is unpacked.
- Rows cover the marker window only: the `callgrind_free_<scenario>_interval`
  toggle-collect window, whose containment (every positive-self-Ir function is
  the marker or reachable from it) is enforced fail-closed by the imported
  P426 oracle before any figure is produced.
- The per-free denominator is the number of **free calls under the marker**
  (explicit `calls=` records to the profiled free symbol
  `<g1_wild_judge::enabled::run::Run>::free` inside the window) — not root
  operations and not a wall-clock measurement. A cell without an explicit
  free `calls=` record would report `n/a`; each committed profile contains
  such an explicit free record.
- The invariant that the sum of per-function self Ir equals the total
  marker-window Ir is asserted per cell inside the generator (an error, not a
  warning); inclusive Ir is never summed.

## What is NOT established

- **No ns, cycles or wall-clock attribution per function.** Ir is not time;
  per-function ns (or per-free ns) is not measured here and cannot be derived
  from these profiles.
- **No TLB or cache attribution.** The profiles carry the `Ir` event only; no
  cache-miss, TLB or memory-stall counters were recorded, so no cache or TLB
  claim is possible from this table.
- **No separation of replay-buffer write cost from the real free route.** The
  window includes the diagnostics replay machinery; the table does not
  decompose replay-buffer recording cost from the underlying deallocation
  path, and no such split is claimed.
- **No portability claim.** The figures come from one hosted-runner
  architecture under an instrumented diag build; nothing here
  extends to the production build, a `global_allocator` deployment, a
  different host, or a different scale. (The build scale is stated in the
  generated block.)

All numbers — self Ir, shares, incoming calls, free calls, per-free figures —
live exclusively in the generated block between the markers below and in the
companion summary CSV `docs/perf/P433_P428_CALLGRIND_FUNCTION_TABLE_summary.csv`;
the narrative above carries none. Re-verify byte-exactness with:
`python -B -I docs/perf/p428/p428_callgrind_function_table.py --check-report docs/perf/P433_P428_CALLGRIND_FUNCTION_TABLE.md`.
<!-- BEGIN GENERATED P433 P428 CALLGRIND FUNCTION TABLE (docs/perf/p428/p428_callgrind_function_table.py, verbatim) -->

# P428 Callgrind marker-window per-function table (GENERATED — task #433)

Generator: `docs/perf/p428/p428_callgrind_function_table.py` (stdlib only, `python -B -I`, strictly offline). Verify byte-exactness with: `python -B -I docs/perf/p428/p428_callgrind_function_table.py --check-report docs/perf/P433_P428_CALLGRIND_FUNCTION_TABLE.md`.

Source: the 8 already-committed raw Callgrind profiles `docs/perf/p428/results/{growmix,grow64}/callgrind_<scenario>_<arm>_rep<r>.out` (OFF/ON, rep1/rep2), read directly by the IMPORTED P426 strict parser `docs/perf/p426/p426_callgrind.py`; every cell passed the imported fail-closed window oracle before any figure here was produced. No mi profile is parsed: the P428 archive contains NO Callgrind mi profiles, and the P426 mi profiles are a DIFFERENT run at a different commit and are never substituted. Units: **Ir = instruction count** (instrumented diag build at scale 0.125) — NEVER time, cycles, ns, cache or TLB behavior. Every table lists only functions inside the marker window (`callgrind_free_<scenario>_interval` toggle-collect window); the per-cell invariant sum of self Ir over ALL rows == total marker-window Ir is ASSERTED per cell (exact, tolerance 0). Inclusive Ir is never summed. Percentages and per-free figures always name their numerator and denominator.

Provenance (read from the committed `docs/perf/p428/results/README.md`-accompanying per-scenario `manifest.sha256` '#' headers, cross-checked to agree between the two scenario manifests, never hand-entered): archive run id 49182093981; slot commit `11afda263e62fec423c321baa439502cd996988d`; the raw profiles were recorded on base `main` `c2692099235a472a11ca536d1a1c9426fffb1230`. The parser reads the committed files; nothing is downloaded, measured or re-run. The `object` column shows the basename of the Callgrind object only: the full `ob=` strings in the raw artifacts embed generic CI build paths, which are preserved byte-exact in the raw artifacts but are not reproduced here. `incoming calls` counts EXPLICIT `calls=` records only; a function with none shows n/a rather than the format's implicit 1.

## Scenario growmix

#### growmix sefer_off rep1 — marker `g1_wild_judge::enabled::scenarios::callgrind_free_growmix_interval`

- total marker-window Ir (denominator of every share): 58691567
- marker self Ir: 5467587
- free-symbol function under the marker: <g1_wild_judge::enabled::run::Run>::free
- free calls under the marker (sum of explicit `calls=` records to `<g1_wild_judge::enabled::run::Run>::free` inside the window; denominator of the per-free figures — NOT root operations): 182251
- functions in the window (rows below): 53

| object | function | self Ir | incoming calls | self Ir share of window | self Ir per free |
|---|---|---|---|---|---|
| g1_wild_judge | <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal | 24332999 | 22144 | 41.4591% (self Ir 24332999 / total window Ir 58691567) | 133.5137 Ir/free call (self Ir 24332999 / 182251 free calls) |
| g1_wild_judge | <g1_wild_judge::enabled::run::Run>::free | 8930299 | 182251 | 15.2156% (self Ir 8930299 / total window Ir 58691567) | 49.0000 Ir/free call (self Ir 8930299 / 182251 free calls) |
| g1_wild_judge | sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance | 6059740 | 177736 | 10.3247% (self Ir 6059740 / total window Ir 58691567) | 33.2494 Ir/free call (self Ir 6059740 / 182251 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::scenarios::callgrind_free_growmix_interval | 5467587 | n/a (no explicit `calls=` record) | 9.3158% (self Ir 5467587 / total window Ir 58691567) | 30.0003 Ir/free call (self Ir 5467587 / 182251 free calls) |
| g1_wild_judge | sefer_registry::registry::heap_core::free::dealloc_fast::lane_bank_chance | 4571220 | 60540 | 7.7885% (self Ir 4571220 / total window Ir 58691567) | 25.0820 Ir/free call (self Ir 4571220 / 182251 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::dispatch::a_dealloc | 3938481 | 182251 | 6.7105% (self Ir 3938481 / total window Ir 58691567) | 21.6102 Ir/free call (self Ir 3938481 / 182251 free calls) |
| g1_wild_judge | <sefer_segment::segment::segment_table::segment_table_impl::SegmentTable>::hash_find_after_bank_probe_hit | 1897896 | 57512 | 3.2337% (self Ir 1897896 / total window Ir 58691567) | 10.4136 Ir/free call (self Ir 1897896 / 182251 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_full | 1506585 | 22163 | 2.5670% (self Ir 1506585 / total window Ir 58691567) | 8.2665 Ir/free call (self Ir 1506585 / 182251 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::scenarios::free_all_body | 1275875 | 1 | 2.1739% (self Ir 1275875 / total window Ir 58691567) | 7.0006 Ir/free call (self Ir 1275875 / 182251 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_park | 516361 | 22449 | 0.8798% (self Ir 516361 / total window Ir 58691567) | 2.8332 Ir/free call (self Ir 516361 / 182251 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_full_fast | 179592 | 22449 | 0.3060% (self Ir 179592 / total window Ir 58691567) | 0.9854 Ir/free call (self Ir 179592 / 182251 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::park_overflow | 4944 | 37 | 0.0084% (self Ir 4944 / total window Ir 58691567) | 0.0271 Ir/free call (self Ir 4944 / 182251 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::metrics::anon_huge_bytes | 2698 | 2 | 0.0046% (self Ir 2698 / total window Ir 58691567) | 0.0148 Ir/free call (self Ir 2698 / 182251 free calls) |
| libc.so.6 | __strncmp_avx2 | 1320 | 150 | 0.0022% (self Ir 1320 / total window Ir 58691567) | 0.0072 Ir/free call (self Ir 1320 / 182251 free calls) |
| libc.so.6 | getenv | 1151 | 8 | 0.0020% (self Ir 1151 / total window Ir 58691567) | 0.0063 Ir/free call (self Ir 1151 / 182251 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::depot_park | 703 | 37 | 0.0012% (self Ir 703 / total window Ir 58691567) | 0.0039 Ir/free call (self Ir 703 / 182251 free calls) |
| g1_wild_judge | <core::str::iter::Split<core::str::IsWhitespace> as core::iter::traits::iterator::Iterator>::try_fold::<(), core::iter::traits::iterator::Iterator::find::check<&str, &mut core::str::IsNotEmpty>::{closure#0}, core::ops::control_flow::ControlFlow<&str>> | 511 | 6 | 0.0009% (self Ir 511 / total window Ir 58691567) | 0.0028 Ir/free call (self Ir 511 / 182251 free calls) |
| g1_wild_judge | alloc::io::read::default_read_to_end::<std::fs::File> | 495 | 4 | 0.0008% (self Ir 495 / total window Ir 58691567) | 0.0027 Ir/free call (self Ir 495 / 182251 free calls) |
| g1_wild_judge | core::str::converts::from_utf8 | 390 | 4 | 0.0007% (self Ir 390 / total window Ir 58691567) | 0.0021 Ir/free call (self Ir 390 / 182251 free calls) |
| libc.so.6 | realloc | 365 | 25 | 0.0006% (self Ir 365 / total window Ir 58691567) | 0.0020 Ir/free call (self Ir 365 / 182251 free calls) |
| libc.so.6 | _int_realloc | 282 | 168 | 0.0005% (self Ir 282 / total window Ir 58691567) | 0.0015 Ir/free call (self Ir 282 / 182251 free calls) |
| g1_wild_judge | <alloc::raw_vec::RawVecInner>::finish_grow | 271 | 30 | 0.0005% (self Ir 271 / total window Ir 58691567) | 0.0015 Ir/free call (self Ir 271 / 182251 free calls) |
| libc.so.6 | __syscall_cancel | 153 | 45 | 0.0003% (self Ir 153 / total window Ir 58691567) | 0.0008 Ir/free call (self Ir 153 / 182251 free calls) |
| g1_wild_judge | std::fs::read_to_string::inner | 147 | 3 | 0.0003% (self Ir 147 / total window Ir 58691567) | 0.0008 Ir/free call (self Ir 147 / 182251 free calls) |
| g1_wild_judge | <std::sys::pal::unix::time::Timespec>::sub_timespec | 144 | 5 | 0.0002% (self Ir 144 / total window Ir 58691567) | 0.0008 Ir/free call (self Ir 144 / 182251 free calls) |
| libc.so.6 | _int_malloc | 122 | 99 | 0.0002% (self Ir 122 / total window Ir 58691567) | 0.0007 Ir/free call (self Ir 122 / 182251 free calls) |
| g1_wild_judge | std::sys::fs::unix::try_statx | 114 | 4 | 0.0002% (self Ir 114 / total window Ir 58691567) | 0.0006 Ir/free call (self Ir 114 / 182251 free calls) |
| g1_wild_judge | <std::sys::pal::unix::time::Timespec>::now | 112 | 9 | 0.0002% (self Ir 112 / total window Ir 58691567) | 0.0006 Ir/free call (self Ir 112 / 182251 free calls) |
| ??? | 0x00000000050c25d0 | 94 | 150 | 0.0002% (self Ir 94 / total window Ir 58691567) | 0.0005 Ir/free call (self Ir 94 / 182251 free calls) |
| libc.so.6 | read | 84 | 35 | 0.0001% (self Ir 84 / total window Ir 58691567) | 0.0005 Ir/free call (self Ir 84 / 182251 free calls) |
| libc.so.6 | clock_gettime@@GLIBC_2.17 | 77 | 51 | 0.0001% (self Ir 77 / total window Ir 58691567) | 0.0004 Ir/free call (self Ir 77 / 182251 free calls) |
| libc.so.6 | _int_free_merge_chunk | 76 | 382 | 0.0001% (self Ir 76 / total window Ir 58691567) | 0.0004 Ir/free call (self Ir 76 / 182251 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::scenarios::sample_smaps | 68 | 1 | 0.0001% (self Ir 68 / total window Ir 58691567) | 0.0004 Ir/free call (self Ir 68 / 182251 free calls) |
| g1_wild_judge | <std::sys::fs::unix::File>::open_c | 63 | 4 | 0.0001% (self Ir 63 / total window Ir 58691567) | 0.0003 Ir/free call (self Ir 63 / 182251 free calls) |
| g1_wild_judge | alloc::io::read::default_read_to_end::small_probe_read::<std::fs::File> | 58 | 5 | 0.0001% (self Ir 58 / total window Ir 58691567) | 0.0003 Ir/free call (self Ir 58 / 182251 free calls) |
| libc.so.6 | free | 53 | 4 | 0.0001% (self Ir 53 / total window Ir 58691567) | 0.0003 Ir/free call (self Ir 53 / 182251 free calls) |
| g1_wild_judge | aligned_vmem::os::unix::reserve_aligned_raw | 50 | 1 | 0.0001% (self Ir 50 / total window Ir 58691567) | 0.0003 Ir/free call (self Ir 50 / 182251 free calls) |
| g1_wild_judge | <core::ffi::c_str::CStr>::from_bytes_with_nul | 48 | 2 | 0.0001% (self Ir 48 / total window Ir 58691567) | 0.0003 Ir/free call (self Ir 48 / 182251 free calls) |
| libc.so.6 | _int_free_chunk | 46 | 377 | 0.0001% (self Ir 46 / total window Ir 58691567) | 0.0003 Ir/free call (self Ir 46 / 182251 free calls) |
| g1_wild_judge | <alloc::raw_vec::RawVecInner<_>>::reserve::do_reserve_and_handle::<alloc::alloc::Global> | 35 | 5 | 0.0001% (self Ir 35 / total window Ir 58691567) | 0.0002 Ir/free call (self Ir 35 / 182251 free calls) |
| g1_wild_judge | std::sys::env::unix::getenv::{closure#0} | 35 | 2 | 0.0001% (self Ir 35 / total window Ir 58691567) | 0.0002 Ir/free call (self Ir 35 / 182251 free calls) |
| libc.so.6 | __memcpy_avx_unaligned_erms | 35 | 161 | 0.0001% (self Ir 35 / total window Ir 58691567) | 0.0002 Ir/free call (self Ir 35 / 182251 free calls) |
| libc.so.6 | malloc | 30 | 5 | 0.0001% (self Ir 30 / total window Ir 58691567) | 0.0002 Ir/free call (self Ir 30 / 182251 free calls) |
| libc.so.6 | munmap_chunk | 30 | 2 | 0.0001% (self Ir 30 / total window Ir 58691567) | 0.0002 Ir/free call (self Ir 30 / 182251 free calls) |
| libc.so.6 | open | 29 | 5 | 0.0000% (self Ir 29 / total window Ir 58691567) | 0.0002 Ir/free call (self Ir 29 / 182251 free calls) |
| libc.so.6 | mmap | 26 | 49 | 0.0000% (self Ir 26 / total window Ir 58691567) | 0.0001 Ir/free call (self Ir 26 / 182251 free calls) |
| libc.so.6 | _int_free_maybe_trim | 24 | 176 | 0.0000% (self Ir 24 / total window Ir 58691567) | 0.0001 Ir/free call (self Ir 24 / 182251 free calls) |
| libc.so.6 | __strlen_avx2 | 14 | 57 | 0.0000% (self Ir 14 / total window Ir 58691567) | 0.0001 Ir/free call (self Ir 14 / 182251 free calls) |
| libc.so.6 | close | 14 | 4 | 0.0000% (self Ir 14 / total window Ir 58691567) | 0.0001 Ir/free call (self Ir 14 / 182251 free calls) |
| libc.so.6 | statx | 11 | 5 | 0.0000% (self Ir 11 / total window Ir 58691567) | 0.0001 Ir/free call (self Ir 11 / 182251 free calls) |
| libc.so.6 | munmap | 6 | 2 | 0.0000% (self Ir 6 / total window Ir 58691567) | 0.0000 Ir/free call (self Ir 6 / 182251 free calls) |
| ??? | 0x00000000050c24e0 | 2 | 8 | 0.0000% (self Ir 2 / total window Ir 58691567) | 0.0000 Ir/free call (self Ir 2 / 182251 free calls) |
| ??? | 0x00000000050c2680 | 2 | 98 | 0.0000% (self Ir 2 / total window Ir 58691567) | 0.0000 Ir/free call (self Ir 2 / 182251 free calls) |

#### growmix sefer_off rep2 — marker `g1_wild_judge::enabled::scenarios::callgrind_free_growmix_interval`

- total marker-window Ir (denominator of every share): 57986368
- marker self Ir: 5467677
- free-symbol function under the marker: <g1_wild_judge::enabled::run::Run>::free
- free calls under the marker (sum of explicit `calls=` records to `<g1_wild_judge::enabled::run::Run>::free` inside the window; denominator of the per-free figures — NOT root operations): 182254
- functions in the window (rows below): 53

| object | function | self Ir | incoming calls | self Ir share of window | self Ir per free |
|---|---|---|---|---|---|
| g1_wild_judge | <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal | 23967810 | 22152 | 41.3335% (self Ir 23967810 / total window Ir 57986368) | 131.5077 Ir/free call (self Ir 23967810 / 182254 free calls) |
| g1_wild_judge | <g1_wild_judge::enabled::run::Run>::free | 8930446 | 182254 | 15.4009% (self Ir 8930446 / total window Ir 57986368) | 49.0000 Ir/free call (self Ir 8930446 / 182254 free calls) |
| g1_wild_judge | sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance | 6200542 | 177518 | 10.6931% (self Ir 6200542 / total window Ir 57986368) | 34.0214 Ir/free call (self Ir 6200542 / 182254 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::scenarios::callgrind_free_growmix_interval | 5467677 | n/a (no explicit `calls=` record) | 9.4292% (self Ir 5467677 / total window Ir 57986368) | 30.0003 Ir/free call (self Ir 5467677 / 182254 free calls) |
| g1_wild_judge | sefer_registry::registry::heap_core::free::dealloc_fast::lane_bank_chance | 4231828 | 56049 | 7.2980% (self Ir 4231828 / total window Ir 57986368) | 23.2194 Ir/free call (self Ir 4231828 / 182254 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::dispatch::a_dealloc | 3944012 | 182254 | 6.8016% (self Ir 3944012 / total window Ir 57986368) | 21.6402 Ir/free call (self Ir 3944012 / 182254 free calls) |
| g1_wild_judge | <sefer_segment::segment::segment_table::segment_table_impl::SegmentTable>::hash_find_after_bank_probe_hit | 1750353 | 53041 | 3.0186% (self Ir 1750353 / total window Ir 57986368) | 9.6039 Ir/free call (self Ir 1750353 / 182254 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_full | 1507092 | 22170 | 2.5990% (self Ir 1507092 / total window Ir 57986368) | 8.2692 Ir/free call (self Ir 1507092 / 182254 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::scenarios::free_all_body | 1275896 | 1 | 2.2003% (self Ir 1275896 / total window Ir 57986368) | 7.0006 Ir/free call (self Ir 1275896 / 182254 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_park | 516275 | 22453 | 0.8903% (self Ir 516275 / total window Ir 57986368) | 2.8327 Ir/free call (self Ir 516275 / 182254 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_full_fast | 179624 | 22453 | 0.3098% (self Ir 179624 / total window Ir 57986368) | 0.9856 Ir/free call (self Ir 179624 / 182254 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::park_overflow | 4844 | 36 | 0.0084% (self Ir 4844 / total window Ir 57986368) | 0.0266 Ir/free call (self Ir 4844 / 182254 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::metrics::anon_huge_bytes | 2698 | 2 | 0.0047% (self Ir 2698 / total window Ir 57986368) | 0.0148 Ir/free call (self Ir 2698 / 182254 free calls) |
| libc.so.6 | __strncmp_avx2 | 1320 | 150 | 0.0023% (self Ir 1320 / total window Ir 57986368) | 0.0072 Ir/free call (self Ir 1320 / 182254 free calls) |
| libc.so.6 | getenv | 1151 | 8 | 0.0020% (self Ir 1151 / total window Ir 57986368) | 0.0063 Ir/free call (self Ir 1151 / 182254 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::depot_park | 684 | 36 | 0.0012% (self Ir 684 / total window Ir 57986368) | 0.0038 Ir/free call (self Ir 684 / 182254 free calls) |
| g1_wild_judge | <core::str::iter::Split<core::str::IsWhitespace> as core::iter::traits::iterator::Iterator>::try_fold::<(), core::iter::traits::iterator::Iterator::find::check<&str, &mut core::str::IsNotEmpty>::{closure#0}, core::ops::control_flow::ControlFlow<&str>> | 511 | 6 | 0.0009% (self Ir 511 / total window Ir 57986368) | 0.0028 Ir/free call (self Ir 511 / 182254 free calls) |
| g1_wild_judge | alloc::io::read::default_read_to_end::<std::fs::File> | 495 | 4 | 0.0009% (self Ir 495 / total window Ir 57986368) | 0.0027 Ir/free call (self Ir 495 / 182254 free calls) |
| g1_wild_judge | core::str::converts::from_utf8 | 390 | 4 | 0.0007% (self Ir 390 / total window Ir 57986368) | 0.0021 Ir/free call (self Ir 390 / 182254 free calls) |
| libc.so.6 | realloc | 365 | 25 | 0.0006% (self Ir 365 / total window Ir 57986368) | 0.0020 Ir/free call (self Ir 365 / 182254 free calls) |
| libc.so.6 | _int_realloc | 282 | 168 | 0.0005% (self Ir 282 / total window Ir 57986368) | 0.0015 Ir/free call (self Ir 282 / 182254 free calls) |
| g1_wild_judge | <alloc::raw_vec::RawVecInner>::finish_grow | 271 | 30 | 0.0005% (self Ir 271 / total window Ir 57986368) | 0.0015 Ir/free call (self Ir 271 / 182254 free calls) |
| libc.so.6 | __syscall_cancel | 153 | 45 | 0.0003% (self Ir 153 / total window Ir 57986368) | 0.0008 Ir/free call (self Ir 153 / 182254 free calls) |
| g1_wild_judge | std::fs::read_to_string::inner | 147 | 3 | 0.0003% (self Ir 147 / total window Ir 57986368) | 0.0008 Ir/free call (self Ir 147 / 182254 free calls) |
| g1_wild_judge | <std::sys::pal::unix::time::Timespec>::sub_timespec | 144 | 5 | 0.0002% (self Ir 144 / total window Ir 57986368) | 0.0008 Ir/free call (self Ir 144 / 182254 free calls) |
| libc.so.6 | _int_malloc | 122 | 97 | 0.0002% (self Ir 122 / total window Ir 57986368) | 0.0007 Ir/free call (self Ir 122 / 182254 free calls) |
| g1_wild_judge | std::sys::fs::unix::try_statx | 114 | 4 | 0.0002% (self Ir 114 / total window Ir 57986368) | 0.0006 Ir/free call (self Ir 114 / 182254 free calls) |
| g1_wild_judge | <std::sys::pal::unix::time::Timespec>::now | 112 | 9 | 0.0002% (self Ir 112 / total window Ir 57986368) | 0.0006 Ir/free call (self Ir 112 / 182254 free calls) |
| ??? | 0x00000000050c25d0 | 94 | 150 | 0.0002% (self Ir 94 / total window Ir 57986368) | 0.0005 Ir/free call (self Ir 94 / 182254 free calls) |
| libc.so.6 | read | 84 | 35 | 0.0001% (self Ir 84 / total window Ir 57986368) | 0.0005 Ir/free call (self Ir 84 / 182254 free calls) |
| libc.so.6 | clock_gettime@@GLIBC_2.17 | 77 | 51 | 0.0001% (self Ir 77 / total window Ir 57986368) | 0.0004 Ir/free call (self Ir 77 / 182254 free calls) |
| libc.so.6 | _int_free_merge_chunk | 76 | 379 | 0.0001% (self Ir 76 / total window Ir 57986368) | 0.0004 Ir/free call (self Ir 76 / 182254 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::scenarios::sample_smaps | 68 | 1 | 0.0001% (self Ir 68 / total window Ir 57986368) | 0.0004 Ir/free call (self Ir 68 / 182254 free calls) |
| g1_wild_judge | <std::sys::fs::unix::File>::open_c | 63 | 4 | 0.0001% (self Ir 63 / total window Ir 57986368) | 0.0003 Ir/free call (self Ir 63 / 182254 free calls) |
| g1_wild_judge | alloc::io::read::default_read_to_end::small_probe_read::<std::fs::File> | 58 | 5 | 0.0001% (self Ir 58 / total window Ir 57986368) | 0.0003 Ir/free call (self Ir 58 / 182254 free calls) |
| libc.so.6 | free | 53 | 4 | 0.0001% (self Ir 53 / total window Ir 57986368) | 0.0003 Ir/free call (self Ir 53 / 182254 free calls) |
| g1_wild_judge | aligned_vmem::os::unix::reserve_aligned_raw | 50 | 1 | 0.0001% (self Ir 50 / total window Ir 57986368) | 0.0003 Ir/free call (self Ir 50 / 182254 free calls) |
| g1_wild_judge | <core::ffi::c_str::CStr>::from_bytes_with_nul | 48 | 2 | 0.0001% (self Ir 48 / total window Ir 57986368) | 0.0003 Ir/free call (self Ir 48 / 182254 free calls) |
| libc.so.6 | _int_free_chunk | 46 | 375 | 0.0001% (self Ir 46 / total window Ir 57986368) | 0.0003 Ir/free call (self Ir 46 / 182254 free calls) |
| g1_wild_judge | <alloc::raw_vec::RawVecInner<_>>::reserve::do_reserve_and_handle::<alloc::alloc::Global> | 35 | 5 | 0.0001% (self Ir 35 / total window Ir 57986368) | 0.0002 Ir/free call (self Ir 35 / 182254 free calls) |
| g1_wild_judge | std::sys::env::unix::getenv::{closure#0} | 35 | 2 | 0.0001% (self Ir 35 / total window Ir 57986368) | 0.0002 Ir/free call (self Ir 35 / 182254 free calls) |
| libc.so.6 | __memcpy_avx_unaligned_erms | 35 | 160 | 0.0001% (self Ir 35 / total window Ir 57986368) | 0.0002 Ir/free call (self Ir 35 / 182254 free calls) |
| libc.so.6 | malloc | 30 | 5 | 0.0001% (self Ir 30 / total window Ir 57986368) | 0.0002 Ir/free call (self Ir 30 / 182254 free calls) |
| libc.so.6 | munmap_chunk | 30 | 2 | 0.0001% (self Ir 30 / total window Ir 57986368) | 0.0002 Ir/free call (self Ir 30 / 182254 free calls) |
| libc.so.6 | open | 29 | 5 | 0.0001% (self Ir 29 / total window Ir 57986368) | 0.0002 Ir/free call (self Ir 29 / 182254 free calls) |
| libc.so.6 | mmap | 26 | 49 | 0.0000% (self Ir 26 / total window Ir 57986368) | 0.0001 Ir/free call (self Ir 26 / 182254 free calls) |
| libc.so.6 | _int_free_maybe_trim | 24 | 176 | 0.0000% (self Ir 24 / total window Ir 57986368) | 0.0001 Ir/free call (self Ir 24 / 182254 free calls) |
| libc.so.6 | __strlen_avx2 | 14 | 57 | 0.0000% (self Ir 14 / total window Ir 57986368) | 0.0001 Ir/free call (self Ir 14 / 182254 free calls) |
| libc.so.6 | close | 14 | 4 | 0.0000% (self Ir 14 / total window Ir 57986368) | 0.0001 Ir/free call (self Ir 14 / 182254 free calls) |
| libc.so.6 | statx | 11 | 5 | 0.0000% (self Ir 11 / total window Ir 57986368) | 0.0001 Ir/free call (self Ir 11 / 182254 free calls) |
| libc.so.6 | munmap | 6 | 2 | 0.0000% (self Ir 6 / total window Ir 57986368) | 0.0000 Ir/free call (self Ir 6 / 182254 free calls) |
| ??? | 0x00000000050c24e0 | 2 | 8 | 0.0000% (self Ir 2 / total window Ir 57986368) | 0.0000 Ir/free call (self Ir 2 / 182254 free calls) |
| ??? | 0x00000000050c2680 | 2 | 97 | 0.0000% (self Ir 2 / total window Ir 57986368) | 0.0000 Ir/free call (self Ir 2 / 182254 free calls) |

#### growmix sefer_on rep1 — marker `g1_wild_judge::enabled::scenarios::callgrind_free_growmix_interval`

- total marker-window Ir (denominator of every share): 34675071
- marker self Ir: 5467587
- free-symbol function under the marker: <g1_wild_judge::enabled::run::Run>::free
- free calls under the marker (sum of explicit `calls=` records to `<g1_wild_judge::enabled::run::Run>::free` inside the window; denominator of the per-free figures — NOT root operations): 182251
- functions in the window (rows below): 52

| object | function | self Ir | incoming calls | self Ir share of window | self Ir per free |
|---|---|---|---|---|---|
| g1_wild_judge | <g1_wild_judge::enabled::run::Run>::free | 8930299 | 182251 | 25.7542% (self Ir 8930299 / total window Ir 34675071) | 49.0000 Ir/free call (self Ir 8930299 / 182251 free calls) |
| g1_wild_judge | sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance | 6059740 | 177736 | 17.4758% (self Ir 6059740 / total window Ir 34675071) | 33.2494 Ir/free call (self Ir 6059740 / 182251 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::scenarios::callgrind_free_growmix_interval | 5467587 | n/a (no explicit `calls=` record) | 15.7681% (self Ir 5467587 / total window Ir 34675071) | 30.0003 Ir/free call (self Ir 5467587 / 182251 free calls) |
| g1_wild_judge | sefer_registry::registry::heap_core::free::dealloc_fast::lane_bank_chance | 4571220 | 60540 | 13.1830% (self Ir 4571220 / total window Ir 34675071) | 25.0820 Ir/free call (self Ir 4571220 / 182251 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::dispatch::a_dealloc | 3938481 | 182251 | 11.3582% (self Ir 3938481 / total window Ir 34675071) | 21.6102 Ir/free call (self Ir 3938481 / 182251 free calls) |
| g1_wild_judge | sefer_registry::registry::heap_core::diag::flush_ablate::divert | 2502271 | 22144 | 7.2163% (self Ir 2502271 / total window Ir 34675071) | 13.7298 Ir/free call (self Ir 2502271 / 182251 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::scenarios::free_all_body | 1275875 | 1 | 3.6795% (self Ir 1275875 / total window Ir 34675071) | 7.0006 Ir/free call (self Ir 1275875 / 182251 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_full | 1218713 | 22163 | 3.5147% (self Ir 1218713 / total window Ir 34675071) | 6.6870 Ir/free call (self Ir 1218713 / 182251 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_park | 516361 | 22449 | 1.4891% (self Ir 516361 / total window Ir 34675071) | 2.8332 Ir/free call (self Ir 516361 / 182251 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_full_fast | 179592 | 22449 | 0.5179% (self Ir 179592 / total window Ir 34675071) | 0.9854 Ir/free call (self Ir 179592 / 182251 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::park_overflow | 4944 | 37 | 0.0143% (self Ir 4944 / total window Ir 34675071) | 0.0271 Ir/free call (self Ir 4944 / 182251 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::metrics::anon_huge_bytes | 2698 | 2 | 0.0078% (self Ir 2698 / total window Ir 34675071) | 0.0148 Ir/free call (self Ir 2698 / 182251 free calls) |
| libc.so.6 | __strncmp_avx2 | 1320 | 150 | 0.0038% (self Ir 1320 / total window Ir 34675071) | 0.0072 Ir/free call (self Ir 1320 / 182251 free calls) |
| libc.so.6 | getenv | 1151 | 8 | 0.0033% (self Ir 1151 / total window Ir 34675071) | 0.0063 Ir/free call (self Ir 1151 / 182251 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::depot_park | 703 | 37 | 0.0020% (self Ir 703 / total window Ir 34675071) | 0.0039 Ir/free call (self Ir 703 / 182251 free calls) |
| g1_wild_judge | <core::str::iter::Split<core::str::IsWhitespace> as core::iter::traits::iterator::Iterator>::try_fold::<(), core::iter::traits::iterator::Iterator::find::check<&str, &mut core::str::IsNotEmpty>::{closure#0}, core::ops::control_flow::ControlFlow<&str>> | 511 | 6 | 0.0015% (self Ir 511 / total window Ir 34675071) | 0.0028 Ir/free call (self Ir 511 / 182251 free calls) |
| g1_wild_judge | alloc::io::read::default_read_to_end::<std::fs::File> | 495 | 4 | 0.0014% (self Ir 495 / total window Ir 34675071) | 0.0027 Ir/free call (self Ir 495 / 182251 free calls) |
| g1_wild_judge | core::str::converts::from_utf8 | 390 | 4 | 0.0011% (self Ir 390 / total window Ir 34675071) | 0.0021 Ir/free call (self Ir 390 / 182251 free calls) |
| libc.so.6 | realloc | 365 | 25 | 0.0011% (self Ir 365 / total window Ir 34675071) | 0.0020 Ir/free call (self Ir 365 / 182251 free calls) |
| libc.so.6 | _int_realloc | 282 | 168 | 0.0008% (self Ir 282 / total window Ir 34675071) | 0.0015 Ir/free call (self Ir 282 / 182251 free calls) |
| g1_wild_judge | <alloc::raw_vec::RawVecInner>::finish_grow | 271 | 30 | 0.0008% (self Ir 271 / total window Ir 34675071) | 0.0015 Ir/free call (self Ir 271 / 182251 free calls) |
| libc.so.6 | __syscall_cancel | 153 | 45 | 0.0004% (self Ir 153 / total window Ir 34675071) | 0.0008 Ir/free call (self Ir 153 / 182251 free calls) |
| g1_wild_judge | std::fs::read_to_string::inner | 147 | 3 | 0.0004% (self Ir 147 / total window Ir 34675071) | 0.0008 Ir/free call (self Ir 147 / 182251 free calls) |
| g1_wild_judge | <std::sys::pal::unix::time::Timespec>::sub_timespec | 144 | 5 | 0.0004% (self Ir 144 / total window Ir 34675071) | 0.0008 Ir/free call (self Ir 144 / 182251 free calls) |
| libc.so.6 | _int_malloc | 122 | 96 | 0.0004% (self Ir 122 / total window Ir 34675071) | 0.0007 Ir/free call (self Ir 122 / 182251 free calls) |
| g1_wild_judge | std::sys::fs::unix::try_statx | 114 | 4 | 0.0003% (self Ir 114 / total window Ir 34675071) | 0.0006 Ir/free call (self Ir 114 / 182251 free calls) |
| g1_wild_judge | <std::sys::pal::unix::time::Timespec>::now | 112 | 9 | 0.0003% (self Ir 112 / total window Ir 34675071) | 0.0006 Ir/free call (self Ir 112 / 182251 free calls) |
| ??? | 0x00000000050c25d0 | 94 | 150 | 0.0003% (self Ir 94 / total window Ir 34675071) | 0.0005 Ir/free call (self Ir 94 / 182251 free calls) |
| libc.so.6 | read | 84 | 35 | 0.0002% (self Ir 84 / total window Ir 34675071) | 0.0005 Ir/free call (self Ir 84 / 182251 free calls) |
| libc.so.6 | clock_gettime@@GLIBC_2.17 | 77 | 52 | 0.0002% (self Ir 77 / total window Ir 34675071) | 0.0004 Ir/free call (self Ir 77 / 182251 free calls) |
| libc.so.6 | _int_free_merge_chunk | 76 | 382 | 0.0002% (self Ir 76 / total window Ir 34675071) | 0.0004 Ir/free call (self Ir 76 / 182251 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::scenarios::sample_smaps | 68 | 1 | 0.0002% (self Ir 68 / total window Ir 34675071) | 0.0004 Ir/free call (self Ir 68 / 182251 free calls) |
| g1_wild_judge | <std::sys::fs::unix::File>::open_c | 63 | 4 | 0.0002% (self Ir 63 / total window Ir 34675071) | 0.0003 Ir/free call (self Ir 63 / 182251 free calls) |
| g1_wild_judge | alloc::io::read::default_read_to_end::small_probe_read::<std::fs::File> | 58 | 5 | 0.0002% (self Ir 58 / total window Ir 34675071) | 0.0003 Ir/free call (self Ir 58 / 182251 free calls) |
| libc.so.6 | free | 53 | 4 | 0.0002% (self Ir 53 / total window Ir 34675071) | 0.0003 Ir/free call (self Ir 53 / 182251 free calls) |
| g1_wild_judge | aligned_vmem::os::unix::reserve_aligned_raw | 50 | 1 | 0.0001% (self Ir 50 / total window Ir 34675071) | 0.0003 Ir/free call (self Ir 50 / 182251 free calls) |
| g1_wild_judge | <core::ffi::c_str::CStr>::from_bytes_with_nul | 48 | 2 | 0.0001% (self Ir 48 / total window Ir 34675071) | 0.0003 Ir/free call (self Ir 48 / 182251 free calls) |
| libc.so.6 | _int_free_chunk | 46 | 375 | 0.0001% (self Ir 46 / total window Ir 34675071) | 0.0003 Ir/free call (self Ir 46 / 182251 free calls) |
| g1_wild_judge | <alloc::raw_vec::RawVecInner<_>>::reserve::do_reserve_and_handle::<alloc::alloc::Global> | 35 | 5 | 0.0001% (self Ir 35 / total window Ir 34675071) | 0.0002 Ir/free call (self Ir 35 / 182251 free calls) |
| g1_wild_judge | std::sys::env::unix::getenv::{closure#0} | 35 | 2 | 0.0001% (self Ir 35 / total window Ir 34675071) | 0.0002 Ir/free call (self Ir 35 / 182251 free calls) |
| libc.so.6 | __memcpy_avx_unaligned_erms | 35 | 158 | 0.0001% (self Ir 35 / total window Ir 34675071) | 0.0002 Ir/free call (self Ir 35 / 182251 free calls) |
| libc.so.6 | malloc | 30 | 5 | 0.0001% (self Ir 30 / total window Ir 34675071) | 0.0002 Ir/free call (self Ir 30 / 182251 free calls) |
| libc.so.6 | munmap_chunk | 30 | 3 | 0.0001% (self Ir 30 / total window Ir 34675071) | 0.0002 Ir/free call (self Ir 30 / 182251 free calls) |
| libc.so.6 | open | 29 | 5 | 0.0001% (self Ir 29 / total window Ir 34675071) | 0.0002 Ir/free call (self Ir 29 / 182251 free calls) |
| libc.so.6 | mmap | 26 | 49 | 0.0001% (self Ir 26 / total window Ir 34675071) | 0.0001 Ir/free call (self Ir 26 / 182251 free calls) |
| libc.so.6 | _int_free_maybe_trim | 24 | 176 | 0.0001% (self Ir 24 / total window Ir 34675071) | 0.0001 Ir/free call (self Ir 24 / 182251 free calls) |
| libc.so.6 | __strlen_avx2 | 14 | 57 | 0.0000% (self Ir 14 / total window Ir 34675071) | 0.0001 Ir/free call (self Ir 14 / 182251 free calls) |
| libc.so.6 | close | 14 | 4 | 0.0000% (self Ir 14 / total window Ir 34675071) | 0.0001 Ir/free call (self Ir 14 / 182251 free calls) |
| libc.so.6 | statx | 11 | 5 | 0.0000% (self Ir 11 / total window Ir 34675071) | 0.0001 Ir/free call (self Ir 11 / 182251 free calls) |
| libc.so.6 | munmap | 6 | 3 | 0.0000% (self Ir 6 / total window Ir 34675071) | 0.0000 Ir/free call (self Ir 6 / 182251 free calls) |
| ??? | 0x00000000050c24e0 | 2 | 8 | 0.0000% (self Ir 2 / total window Ir 34675071) | 0.0000 Ir/free call (self Ir 2 / 182251 free calls) |
| ??? | 0x00000000050c2680 | 2 | 95 | 0.0000% (self Ir 2 / total window Ir 34675071) | 0.0000 Ir/free call (self Ir 2 / 182251 free calls) |

#### growmix sefer_on rep2 — marker `g1_wild_judge::enabled::scenarios::callgrind_free_growmix_interval`

- total marker-window Ir (denominator of every share): 34483404
- marker self Ir: 5467677
- free-symbol function under the marker: <g1_wild_judge::enabled::run::Run>::free
- free calls under the marker (sum of explicit `calls=` records to `<g1_wild_judge::enabled::run::Run>::free` inside the window; denominator of the per-free figures — NOT root operations): 182254
- functions in the window (rows below): 52

| object | function | self Ir | incoming calls | self Ir share of window | self Ir per free |
|---|---|---|---|---|---|
| g1_wild_judge | <g1_wild_judge::enabled::run::Run>::free | 8930446 | 182254 | 25.8978% (self Ir 8930446 / total window Ir 34483404) | 49.0000 Ir/free call (self Ir 8930446 / 182254 free calls) |
| g1_wild_judge | sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance | 6200542 | 177518 | 17.9812% (self Ir 6200542 / total window Ir 34483404) | 34.0214 Ir/free call (self Ir 6200542 / 182254 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::scenarios::callgrind_free_growmix_interval | 5467677 | n/a (no explicit `calls=` record) | 15.8560% (self Ir 5467677 / total window Ir 34483404) | 30.0003 Ir/free call (self Ir 5467677 / 182254 free calls) |
| g1_wild_judge | sefer_registry::registry::heap_core::free::dealloc_fast::lane_bank_chance | 4231828 | 56049 | 12.2721% (self Ir 4231828 / total window Ir 34483404) | 23.2194 Ir/free call (self Ir 4231828 / 182254 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::dispatch::a_dealloc | 3944012 | 182254 | 11.4374% (self Ir 3944012 / total window Ir 34483404) | 21.6402 Ir/free call (self Ir 3944012 / 182254 free calls) |
| g1_wild_judge | sefer_registry::registry::heap_core::diag::flush_ablate::divert | 2503175 | 22152 | 7.2591% (self Ir 2503175 / total window Ir 34483404) | 13.7345 Ir/free call (self Ir 2503175 / 182254 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::scenarios::free_all_body | 1275896 | 1 | 3.7000% (self Ir 1275896 / total window Ir 34483404) | 7.0006 Ir/free call (self Ir 1275896 / 182254 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_full | 1219116 | 22170 | 3.5354% (self Ir 1219116 / total window Ir 34483404) | 6.6891 Ir/free call (self Ir 1219116 / 182254 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_park | 516275 | 22453 | 1.4972% (self Ir 516275 / total window Ir 34483404) | 2.8327 Ir/free call (self Ir 516275 / 182254 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_full_fast | 179624 | 22453 | 0.5209% (self Ir 179624 / total window Ir 34483404) | 0.9856 Ir/free call (self Ir 179624 / 182254 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::park_overflow | 4844 | 36 | 0.0140% (self Ir 4844 / total window Ir 34483404) | 0.0266 Ir/free call (self Ir 4844 / 182254 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::metrics::anon_huge_bytes | 2698 | 2 | 0.0078% (self Ir 2698 / total window Ir 34483404) | 0.0148 Ir/free call (self Ir 2698 / 182254 free calls) |
| libc.so.6 | __strncmp_avx2 | 1320 | 150 | 0.0038% (self Ir 1320 / total window Ir 34483404) | 0.0072 Ir/free call (self Ir 1320 / 182254 free calls) |
| libc.so.6 | getenv | 1151 | 8 | 0.0033% (self Ir 1151 / total window Ir 34483404) | 0.0063 Ir/free call (self Ir 1151 / 182254 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::depot_park | 684 | 36 | 0.0020% (self Ir 684 / total window Ir 34483404) | 0.0038 Ir/free call (self Ir 684 / 182254 free calls) |
| g1_wild_judge | <core::str::iter::Split<core::str::IsWhitespace> as core::iter::traits::iterator::Iterator>::try_fold::<(), core::iter::traits::iterator::Iterator::find::check<&str, &mut core::str::IsNotEmpty>::{closure#0}, core::ops::control_flow::ControlFlow<&str>> | 511 | 6 | 0.0015% (self Ir 511 / total window Ir 34483404) | 0.0028 Ir/free call (self Ir 511 / 182254 free calls) |
| g1_wild_judge | alloc::io::read::default_read_to_end::<std::fs::File> | 495 | 4 | 0.0014% (self Ir 495 / total window Ir 34483404) | 0.0027 Ir/free call (self Ir 495 / 182254 free calls) |
| g1_wild_judge | core::str::converts::from_utf8 | 390 | 4 | 0.0011% (self Ir 390 / total window Ir 34483404) | 0.0021 Ir/free call (self Ir 390 / 182254 free calls) |
| libc.so.6 | realloc | 365 | 25 | 0.0011% (self Ir 365 / total window Ir 34483404) | 0.0020 Ir/free call (self Ir 365 / 182254 free calls) |
| libc.so.6 | _int_realloc | 282 | 168 | 0.0008% (self Ir 282 / total window Ir 34483404) | 0.0015 Ir/free call (self Ir 282 / 182254 free calls) |
| g1_wild_judge | <alloc::raw_vec::RawVecInner>::finish_grow | 271 | 30 | 0.0008% (self Ir 271 / total window Ir 34483404) | 0.0015 Ir/free call (self Ir 271 / 182254 free calls) |
| libc.so.6 | __syscall_cancel | 153 | 45 | 0.0004% (self Ir 153 / total window Ir 34483404) | 0.0008 Ir/free call (self Ir 153 / 182254 free calls) |
| g1_wild_judge | std::fs::read_to_string::inner | 147 | 3 | 0.0004% (self Ir 147 / total window Ir 34483404) | 0.0008 Ir/free call (self Ir 147 / 182254 free calls) |
| g1_wild_judge | <std::sys::pal::unix::time::Timespec>::sub_timespec | 144 | 5 | 0.0004% (self Ir 144 / total window Ir 34483404) | 0.0008 Ir/free call (self Ir 144 / 182254 free calls) |
| libc.so.6 | _int_malloc | 122 | 94 | 0.0004% (self Ir 122 / total window Ir 34483404) | 0.0007 Ir/free call (self Ir 122 / 182254 free calls) |
| g1_wild_judge | std::sys::fs::unix::try_statx | 114 | 4 | 0.0003% (self Ir 114 / total window Ir 34483404) | 0.0006 Ir/free call (self Ir 114 / 182254 free calls) |
| g1_wild_judge | <std::sys::pal::unix::time::Timespec>::now | 112 | 9 | 0.0003% (self Ir 112 / total window Ir 34483404) | 0.0006 Ir/free call (self Ir 112 / 182254 free calls) |
| ??? | 0x00000000050c25d0 | 94 | 150 | 0.0003% (self Ir 94 / total window Ir 34483404) | 0.0005 Ir/free call (self Ir 94 / 182254 free calls) |
| libc.so.6 | read | 84 | 35 | 0.0002% (self Ir 84 / total window Ir 34483404) | 0.0005 Ir/free call (self Ir 84 / 182254 free calls) |
| libc.so.6 | clock_gettime@@GLIBC_2.17 | 77 | 52 | 0.0002% (self Ir 77 / total window Ir 34483404) | 0.0004 Ir/free call (self Ir 77 / 182254 free calls) |
| libc.so.6 | _int_free_merge_chunk | 76 | 379 | 0.0002% (self Ir 76 / total window Ir 34483404) | 0.0004 Ir/free call (self Ir 76 / 182254 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::scenarios::sample_smaps | 68 | 1 | 0.0002% (self Ir 68 / total window Ir 34483404) | 0.0004 Ir/free call (self Ir 68 / 182254 free calls) |
| g1_wild_judge | <std::sys::fs::unix::File>::open_c | 63 | 4 | 0.0002% (self Ir 63 / total window Ir 34483404) | 0.0003 Ir/free call (self Ir 63 / 182254 free calls) |
| g1_wild_judge | alloc::io::read::default_read_to_end::small_probe_read::<std::fs::File> | 58 | 5 | 0.0002% (self Ir 58 / total window Ir 34483404) | 0.0003 Ir/free call (self Ir 58 / 182254 free calls) |
| libc.so.6 | free | 53 | 4 | 0.0002% (self Ir 53 / total window Ir 34483404) | 0.0003 Ir/free call (self Ir 53 / 182254 free calls) |
| g1_wild_judge | aligned_vmem::os::unix::reserve_aligned_raw | 50 | 1 | 0.0001% (self Ir 50 / total window Ir 34483404) | 0.0003 Ir/free call (self Ir 50 / 182254 free calls) |
| g1_wild_judge | <core::ffi::c_str::CStr>::from_bytes_with_nul | 48 | 2 | 0.0001% (self Ir 48 / total window Ir 34483404) | 0.0003 Ir/free call (self Ir 48 / 182254 free calls) |
| libc.so.6 | _int_free_chunk | 46 | 373 | 0.0001% (self Ir 46 / total window Ir 34483404) | 0.0003 Ir/free call (self Ir 46 / 182254 free calls) |
| g1_wild_judge | <alloc::raw_vec::RawVecInner<_>>::reserve::do_reserve_and_handle::<alloc::alloc::Global> | 35 | 5 | 0.0001% (self Ir 35 / total window Ir 34483404) | 0.0002 Ir/free call (self Ir 35 / 182254 free calls) |
| g1_wild_judge | std::sys::env::unix::getenv::{closure#0} | 35 | 2 | 0.0001% (self Ir 35 / total window Ir 34483404) | 0.0002 Ir/free call (self Ir 35 / 182254 free calls) |
| libc.so.6 | __memcpy_avx_unaligned_erms | 35 | 157 | 0.0001% (self Ir 35 / total window Ir 34483404) | 0.0002 Ir/free call (self Ir 35 / 182254 free calls) |
| libc.so.6 | malloc | 30 | 5 | 0.0001% (self Ir 30 / total window Ir 34483404) | 0.0002 Ir/free call (self Ir 30 / 182254 free calls) |
| libc.so.6 | munmap_chunk | 30 | 3 | 0.0001% (self Ir 30 / total window Ir 34483404) | 0.0002 Ir/free call (self Ir 30 / 182254 free calls) |
| libc.so.6 | open | 29 | 5 | 0.0001% (self Ir 29 / total window Ir 34483404) | 0.0002 Ir/free call (self Ir 29 / 182254 free calls) |
| libc.so.6 | mmap | 26 | 49 | 0.0001% (self Ir 26 / total window Ir 34483404) | 0.0001 Ir/free call (self Ir 26 / 182254 free calls) |
| libc.so.6 | _int_free_maybe_trim | 24 | 176 | 0.0001% (self Ir 24 / total window Ir 34483404) | 0.0001 Ir/free call (self Ir 24 / 182254 free calls) |
| libc.so.6 | __strlen_avx2 | 14 | 57 | 0.0000% (self Ir 14 / total window Ir 34483404) | 0.0001 Ir/free call (self Ir 14 / 182254 free calls) |
| libc.so.6 | close | 14 | 4 | 0.0000% (self Ir 14 / total window Ir 34483404) | 0.0001 Ir/free call (self Ir 14 / 182254 free calls) |
| libc.so.6 | statx | 11 | 5 | 0.0000% (self Ir 11 / total window Ir 34483404) | 0.0001 Ir/free call (self Ir 11 / 182254 free calls) |
| libc.so.6 | munmap | 6 | 3 | 0.0000% (self Ir 6 / total window Ir 34483404) | 0.0000 Ir/free call (self Ir 6 / 182254 free calls) |
| ??? | 0x00000000050c24e0 | 2 | 8 | 0.0000% (self Ir 2 / total window Ir 34483404) | 0.0000 Ir/free call (self Ir 2 / 182254 free calls) |
| ??? | 0x00000000050c2680 | 2 | 94 | 0.0000% (self Ir 2 / total window Ir 34483404) | 0.0000 Ir/free call (self Ir 2 / 182254 free calls) |

## Scenario grow64

#### grow64 sefer_off rep1 — marker `g1_wild_judge::enabled::scenarios::callgrind_free_grow64_interval`

- total marker-window Ir (denominator of every share): 297797695
- marker self Ir: 14680188
- free-symbol function under the marker: <g1_wild_judge::enabled::run::Run>::free
- free calls under the marker (sum of explicit `calls=` records to `<g1_wild_judge::enabled::run::Run>::free` inside the window; denominator of the per-free figures — NOT root operations): 2097152
- functions in the window (rows below): 67

| object | function | self Ir | incoming calls | self Ir share of window | self Ir per free |
|---|---|---|---|---|---|
| g1_wild_judge | <g1_wild_judge::enabled::run::Run>::free | 102760448 | 2097152 | 34.5068% (self Ir 102760448 / total window Ir 297797695) | 49.0000 Ir/free call (self Ir 102760448 / 2097152 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::dispatch::a_dealloc | 95684889 | 2097152 | 32.1308% (self Ir 95684889 / total window Ir 297797695) | 45.6261 Ir/free call (self Ir 95684889 / 2097152 free calls) |
| g1_wild_judge | <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal | 58259916 | 260078 | 19.5636% (self Ir 58259916 / total window Ir 297797695) | 27.7805 Ir/free call (self Ir 58259916 / 2097152 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_full | 17686599 | 260113 | 5.9391% (self Ir 17686599 / total window Ir 297797695) | 8.4336 Ir/free call (self Ir 17686599 / 2097152 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::scenarios::callgrind_free_grow64_interval | 14680188 | n/a (no explicit `calls=` record) | 4.9296% (self Ir 14680188 / total window Ir 297797695) | 7.0001 Ir/free call (self Ir 14680188 / 2097152 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_park | 6598564 | 261110 | 2.2158% (self Ir 6598564 / total window Ir 297797695) | 3.1464 Ir/free call (self Ir 6598564 / 2097152 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_full_fast | 2088880 | 261110 | 0.7014% (self Ir 2088880 / total window Ir 297797695) | 0.9961 Ir/free call (self Ir 2088880 / 2097152 free calls) |
| g1_wild_judge | <sefer_segment::segment::remote_bitmap::sidecar_bitmap::leaf_classes::ClassLeaves as core::ops::drop::Drop>::drop | 9139 | 34 | 0.0031% (self Ir 9139 / total window Ir 297797695) | 0.0044 Ir/free call (self Ir 9139 / 2097152 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::park_overflow | 6693 | 35 | 0.0022% (self Ir 6693 / total window Ir 297797695) | 0.0032 Ir/free call (self Ir 6693 / 2097152 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::metrics::anon_huge_bytes | 2698 | 2 | 0.0009% (self Ir 2698 / total window Ir 297797695) | 0.0013 Ir/free call (self Ir 2698 / 2097152 free calls) |
| g1_wild_judge | sefer_registry::registry::heap_core::free::dealloc_fast::lane_bank_chance | 2524 | 35 | 0.0008% (self Ir 2524 / total window Ir 297797695) | 0.0012 Ir/free call (self Ir 2524 / 2097152 free calls) |
| g1_wild_judge | <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::maybe_decay_small_pool | 2276 | 33 | 0.0008% (self Ir 2276 / total window Ir 297797695) | 0.0011 Ir/free call (self Ir 2276 / 2097152 free calls) |
| libc.so.6 | getenv | 2032 | 9 | 0.0007% (self Ir 2032 / total window Ir 297797695) | 0.0010 Ir/free call (self Ir 2032 / 2097152 free calls) |
| g1_wild_judge | <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::release_or_pool_empty_segment | 1681 | 33 | 0.0006% (self Ir 1681 / total window Ir 297797695) | 0.0008 Ir/free call (self Ir 1681 / 2097152 free calls) |
| libc.so.6 | __strncmp_avx2 | 1343 | 152 | 0.0005% (self Ir 1343 / total window Ir 297797695) | 0.0006 Ir/free call (self Ir 1343 / 2097152 free calls) |
| g1_wild_judge | <std::sys::pal::unix::time::Timespec>::sub_timespec | 1260 | 36 | 0.0004% (self Ir 1260 / total window Ir 297797695) | 0.0006 Ir/free call (self Ir 1260 / 2097152 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::depot_decay | 1150 | 2 | 0.0004% (self Ir 1150 / total window Ir 297797695) | 0.0005 Ir/free call (self Ir 1150 / 2097152 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::depot_park | 665 | 35 | 0.0002% (self Ir 665 / total window Ir 297797695) | 0.0003 Ir/free call (self Ir 665 / 2097152 free calls) |
| g1_wild_judge | <std::sys::pal::unix::time::Timespec>::now | 624 | 41 | 0.0002% (self Ir 624 / total window Ir 297797695) | 0.0003 Ir/free call (self Ir 624 / 2097152 free calls) |
| g1_wild_judge | <core::str::iter::Split<core::str::IsWhitespace> as core::iter::traits::iterator::Iterator>::try_fold::<(), core::iter::traits::iterator::Iterator::find::check<&str, &mut core::str::IsNotEmpty>::{closure#0}, core::ops::control_flow::ControlFlow<&str>> | 511 | 6 | 0.0002% (self Ir 511 / total window Ir 297797695) | 0.0002 Ir/free call (self Ir 511 / 2097152 free calls) |
| g1_wild_judge | alloc::io::read::default_read_to_end::<std::fs::File> | 495 | 4 | 0.0002% (self Ir 495 / total window Ir 297797695) | 0.0002 Ir/free call (self Ir 495 / 2097152 free calls) |
| libc.so.6 | clock_gettime@@GLIBC_2.17 | 429 | 46 | 0.0001% (self Ir 429 / total window Ir 297797695) | 0.0002 Ir/free call (self Ir 429 / 2097152 free calls) |
| g1_wild_judge | sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance | 420 | 35 | 0.0001% (self Ir 420 / total window Ir 297797695) | 0.0002 Ir/free call (self Ir 420 / 2097152 free calls) |
| g1_wild_judge | core::str::converts::from_utf8 | 390 | 4 | 0.0001% (self Ir 390 / total window Ir 297797695) | 0.0002 Ir/free call (self Ir 390 / 2097152 free calls) |
| libc.so.6 | _int_free_merge_chunk | 375 | 389 | 0.0001% (self Ir 375 / total window Ir 297797695) | 0.0002 Ir/free call (self Ir 375 / 2097152 free calls) |
| libc.so.6 | realloc | 365 | 25 | 0.0001% (self Ir 365 / total window Ir 297797695) | 0.0002 Ir/free call (self Ir 365 / 2097152 free calls) |
| libc.so.6 | _int_realloc | 282 | 155 | 0.0001% (self Ir 282 / total window Ir 297797695) | 0.0001 Ir/free call (self Ir 282 / 2097152 free calls) |
| g1_wild_judge | <alloc::raw_vec::RawVecInner>::finish_grow | 271 | 30 | 0.0001% (self Ir 271 / total window Ir 297797695) | 0.0001 Ir/free call (self Ir 271 / 2097152 free calls) |
| libc.so.6 | __syscall_cancel | 153 | 45 | 0.0001% (self Ir 153 / total window Ir 297797695) | 0.0001 Ir/free call (self Ir 153 / 2097152 free calls) |
| g1_wild_judge | <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::invalidate_class_cursor_for_slot | 148 | 1 | 0.0000% (self Ir 148 / total window Ir 297797695) | 0.0001 Ir/free call (self Ir 148 / 2097152 free calls) |
| g1_wild_judge | std::fs::read_to_string::inner | 147 | 3 | 0.0000% (self Ir 147 / total window Ir 297797695) | 0.0001 Ir/free call (self Ir 147 / 2097152 free calls) |
| libc.so.6 | free | 146 | 173 | 0.0000% (self Ir 146 / total window Ir 297797695) | 0.0001 Ir/free call (self Ir 146 / 2097152 free calls) |
| g1_wild_judge | <sefer_segment::segment::segment_table::segment_table_impl::SegmentTable>::recycle | 145 | 1 | 0.0000% (self Ir 145 / total window Ir 297797695) | 0.0001 Ir/free call (self Ir 145 / 2097152 free calls) |
| libc.so.6 | _int_malloc | 122 | 74 | 0.0000% (self Ir 122 / total window Ir 297797695) | 0.0001 Ir/free call (self Ir 122 / 2097152 free calls) |
| libc.so.6 | _int_free_maybe_trim | 120 | 386 | 0.0000% (self Ir 120 / total window Ir 297797695) | 0.0001 Ir/free call (self Ir 120 / 2097152 free calls) |
| g1_wild_judge | std::sys::fs::unix::try_statx | 114 | 4 | 0.0000% (self Ir 114 / total window Ir 297797695) | 0.0001 Ir/free call (self Ir 114 / 2097152 free calls) |
| g1_wild_judge | <core::ffi::c_str::CStr>::from_bytes_with_nul | 107 | 3 | 0.0000% (self Ir 107 / total window Ir 297797695) | 0.0001 Ir/free call (self Ir 107 / 2097152 free calls) |
| ??? | 0x00000000050c25d0 | 98 | 152 | 0.0000% (self Ir 98 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 98 / 2097152 free calls) |
| g1_wild_judge | <sefer_segment::segment::segment_route::directory::route_directory::EntryHandle>::free_sidecar | 96 | 34 | 0.0000% (self Ir 96 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 96 / 2097152 free calls) |
| g1_wild_judge | <sefer_segment::segment::segment_route::registration::RouteRegistration as core::ops::drop::Drop>::drop | 95 | 34 | 0.0000% (self Ir 95 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 95 / 2097152 free calls) |
| g1_wild_judge | <sefer_segment::segment::segment_route::directory::route_directory::Shard>::locate | 86 | 34 | 0.0000% (self Ir 86 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 86 / 2097152 free calls) |
| libc.so.6 | _int_free_chunk | 85 | 334 | 0.0000% (self Ir 85 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 85 / 2097152 free calls) |
| libc.so.6 | read | 84 | 35 | 0.0000% (self Ir 84 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 84 / 2097152 free calls) |
| g1_wild_judge | <sefer_segment::segment::segment_table::segment_table_impl::SegmentTable>::own_cache_clear | 78 | 34 | 0.0000% (self Ir 78 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 78 / 2097152 free calls) |
| g1_wild_judge | std::sys::env::unix::getenv::{closure#0} | 70 | 3 | 0.0000% (self Ir 70 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 70 / 2097152 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::scenarios::sample_smaps | 68 | 1 | 0.0000% (self Ir 68 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 68 / 2097152 free calls) |
| libc.so.6 | unlink_chunk.isra.0 | 66 | 173 | 0.0000% (self Ir 66 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 66 / 2097152 free calls) |
| g1_wild_judge | <std::sys::fs::unix::File>::open_c | 63 | 4 | 0.0000% (self Ir 63 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 63 / 2097152 free calls) |
| g1_wild_judge | <sefer_segment::segment::segment_directory::segment_directory_impl::SegmentDirectory>::clear_slot | 58 | 1 | 0.0000% (self Ir 58 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 58 / 2097152 free calls) |
| g1_wild_judge | alloc::io::read::default_read_to_end::small_probe_read::<std::fs::File> | 58 | 5 | 0.0000% (self Ir 58 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 58 / 2097152 free calls) |
| g1_wild_judge | aligned_vmem::os::unix::reserve_aligned_raw | 50 | 1 | 0.0000% (self Ir 50 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 50 / 2097152 free calls) |
| g1_wild_judge | <std::sys::sync::once::futex::Once>::call | 49 | 1 | 0.0000% (self Ir 49 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 49 / 2097152 free calls) |
| g1_wild_judge | <alloc::raw_vec::RawVecInner<_>>::reserve::do_reserve_and_handle::<alloc::alloc::Global> | 35 | 5 | 0.0000% (self Ir 35 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 35 / 2097152 free calls) |
| libc.so.6 | __memcpy_avx_unaligned_erms | 35 | 137 | 0.0000% (self Ir 35 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 35 / 2097152 free calls) |
| libc.so.6 | malloc | 30 | 5 | 0.0000% (self Ir 30 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 30 / 2097152 free calls) |
| libc.so.6 | open | 29 | 5 | 0.0000% (self Ir 29 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 29 / 2097152 free calls) |
| libc.so.6 | __strlen_avx2 | 28 | 58 | 0.0000% (self Ir 28 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 28 / 2097152 free calls) |
| libc.so.6 | mmap | 26 | 47 | 0.0000% (self Ir 26 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 26 / 2097152 free calls) |
| g1_wild_judge | aligned_vmem::os::unix::release_reservation | 25 | 34 | 0.0000% (self Ir 25 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 25 / 2097152 free calls) |
| g1_wild_judge | <std::sync::once_lock::OnceLock<std::time::Instant>>::initialize::<<std::sync::once_lock::OnceLock<std::time::Instant>>::get_or_init<<std::time::Instant>::now>::{closure#0}, !> | 19 | 1 | 0.0000% (self Ir 19 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 19 / 2097152 free calls) |
| libc.so.6 | close | 14 | 4 | 0.0000% (self Ir 14 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 14 / 2097152 free calls) |
| g1_wild_judge | <std::sync::once::Once>::call_once_force::<<std::sync::once_lock::OnceLock<std::time::Instant>>::initialize<<std::sync::once_lock::OnceLock<std::time::Instant>>::get_or_init<<std::time::Instant>::now>::{closure#0}, !>::{closure#0}>::{closure#0} | 12 | 1 | 0.0000% (self Ir 12 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 12 / 2097152 free calls) |
| libc.so.6 | statx | 11 | 5 | 0.0000% (self Ir 11 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 11 / 2097152 free calls) |
| libc.so.6 | madvise | 6 | 31 | 0.0000% (self Ir 6 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 6 / 2097152 free calls) |
| libc.so.6 | munmap | 6 | 38 | 0.0000% (self Ir 6 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 6 / 2097152 free calls) |
| ??? | 0x00000000050c24e0 | 4 | 9 | 0.0000% (self Ir 4 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 4 / 2097152 free calls) |
| ??? | 0x00000000050c2680 | 2 | 74 | 0.0000% (self Ir 2 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 2 / 2097152 free calls) |

#### grow64 sefer_off rep2 — marker `g1_wild_judge::enabled::scenarios::callgrind_free_grow64_interval`

- total marker-window Ir (denominator of every share): 297797695
- marker self Ir: 14680188
- free-symbol function under the marker: <g1_wild_judge::enabled::run::Run>::free
- free calls under the marker (sum of explicit `calls=` records to `<g1_wild_judge::enabled::run::Run>::free` inside the window; denominator of the per-free figures — NOT root operations): 2097152
- functions in the window (rows below): 67

| object | function | self Ir | incoming calls | self Ir share of window | self Ir per free |
|---|---|---|---|---|---|
| g1_wild_judge | <g1_wild_judge::enabled::run::Run>::free | 102760448 | 2097152 | 34.5068% (self Ir 102760448 / total window Ir 297797695) | 49.0000 Ir/free call (self Ir 102760448 / 2097152 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::dispatch::a_dealloc | 95684889 | 2097152 | 32.1308% (self Ir 95684889 / total window Ir 297797695) | 45.6261 Ir/free call (self Ir 95684889 / 2097152 free calls) |
| g1_wild_judge | <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal | 58259916 | 260078 | 19.5636% (self Ir 58259916 / total window Ir 297797695) | 27.7805 Ir/free call (self Ir 58259916 / 2097152 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_full | 17686599 | 260113 | 5.9391% (self Ir 17686599 / total window Ir 297797695) | 8.4336 Ir/free call (self Ir 17686599 / 2097152 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::scenarios::callgrind_free_grow64_interval | 14680188 | n/a (no explicit `calls=` record) | 4.9296% (self Ir 14680188 / total window Ir 297797695) | 7.0001 Ir/free call (self Ir 14680188 / 2097152 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_park | 6598564 | 261110 | 2.2158% (self Ir 6598564 / total window Ir 297797695) | 3.1464 Ir/free call (self Ir 6598564 / 2097152 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_full_fast | 2088880 | 261110 | 0.7014% (self Ir 2088880 / total window Ir 297797695) | 0.9961 Ir/free call (self Ir 2088880 / 2097152 free calls) |
| g1_wild_judge | <sefer_segment::segment::remote_bitmap::sidecar_bitmap::leaf_classes::ClassLeaves as core::ops::drop::Drop>::drop | 9139 | 34 | 0.0031% (self Ir 9139 / total window Ir 297797695) | 0.0044 Ir/free call (self Ir 9139 / 2097152 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::park_overflow | 6693 | 35 | 0.0022% (self Ir 6693 / total window Ir 297797695) | 0.0032 Ir/free call (self Ir 6693 / 2097152 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::metrics::anon_huge_bytes | 2698 | 2 | 0.0009% (self Ir 2698 / total window Ir 297797695) | 0.0013 Ir/free call (self Ir 2698 / 2097152 free calls) |
| g1_wild_judge | sefer_registry::registry::heap_core::free::dealloc_fast::lane_bank_chance | 2524 | 35 | 0.0008% (self Ir 2524 / total window Ir 297797695) | 0.0012 Ir/free call (self Ir 2524 / 2097152 free calls) |
| g1_wild_judge | <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::maybe_decay_small_pool | 2276 | 33 | 0.0008% (self Ir 2276 / total window Ir 297797695) | 0.0011 Ir/free call (self Ir 2276 / 2097152 free calls) |
| libc.so.6 | getenv | 2032 | 9 | 0.0007% (self Ir 2032 / total window Ir 297797695) | 0.0010 Ir/free call (self Ir 2032 / 2097152 free calls) |
| g1_wild_judge | <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::release_or_pool_empty_segment | 1681 | 33 | 0.0006% (self Ir 1681 / total window Ir 297797695) | 0.0008 Ir/free call (self Ir 1681 / 2097152 free calls) |
| libc.so.6 | __strncmp_avx2 | 1343 | 152 | 0.0005% (self Ir 1343 / total window Ir 297797695) | 0.0006 Ir/free call (self Ir 1343 / 2097152 free calls) |
| g1_wild_judge | <std::sys::pal::unix::time::Timespec>::sub_timespec | 1260 | 36 | 0.0004% (self Ir 1260 / total window Ir 297797695) | 0.0006 Ir/free call (self Ir 1260 / 2097152 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::depot_decay | 1150 | 2 | 0.0004% (self Ir 1150 / total window Ir 297797695) | 0.0005 Ir/free call (self Ir 1150 / 2097152 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::depot_park | 665 | 35 | 0.0002% (self Ir 665 / total window Ir 297797695) | 0.0003 Ir/free call (self Ir 665 / 2097152 free calls) |
| g1_wild_judge | <std::sys::pal::unix::time::Timespec>::now | 624 | 41 | 0.0002% (self Ir 624 / total window Ir 297797695) | 0.0003 Ir/free call (self Ir 624 / 2097152 free calls) |
| g1_wild_judge | <core::str::iter::Split<core::str::IsWhitespace> as core::iter::traits::iterator::Iterator>::try_fold::<(), core::iter::traits::iterator::Iterator::find::check<&str, &mut core::str::IsNotEmpty>::{closure#0}, core::ops::control_flow::ControlFlow<&str>> | 511 | 6 | 0.0002% (self Ir 511 / total window Ir 297797695) | 0.0002 Ir/free call (self Ir 511 / 2097152 free calls) |
| g1_wild_judge | alloc::io::read::default_read_to_end::<std::fs::File> | 495 | 4 | 0.0002% (self Ir 495 / total window Ir 297797695) | 0.0002 Ir/free call (self Ir 495 / 2097152 free calls) |
| libc.so.6 | clock_gettime@@GLIBC_2.17 | 429 | 46 | 0.0001% (self Ir 429 / total window Ir 297797695) | 0.0002 Ir/free call (self Ir 429 / 2097152 free calls) |
| g1_wild_judge | sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance | 420 | 35 | 0.0001% (self Ir 420 / total window Ir 297797695) | 0.0002 Ir/free call (self Ir 420 / 2097152 free calls) |
| g1_wild_judge | core::str::converts::from_utf8 | 390 | 4 | 0.0001% (self Ir 390 / total window Ir 297797695) | 0.0002 Ir/free call (self Ir 390 / 2097152 free calls) |
| libc.so.6 | _int_free_merge_chunk | 375 | 389 | 0.0001% (self Ir 375 / total window Ir 297797695) | 0.0002 Ir/free call (self Ir 375 / 2097152 free calls) |
| libc.so.6 | realloc | 365 | 25 | 0.0001% (self Ir 365 / total window Ir 297797695) | 0.0002 Ir/free call (self Ir 365 / 2097152 free calls) |
| libc.so.6 | _int_realloc | 282 | 155 | 0.0001% (self Ir 282 / total window Ir 297797695) | 0.0001 Ir/free call (self Ir 282 / 2097152 free calls) |
| g1_wild_judge | <alloc::raw_vec::RawVecInner>::finish_grow | 271 | 30 | 0.0001% (self Ir 271 / total window Ir 297797695) | 0.0001 Ir/free call (self Ir 271 / 2097152 free calls) |
| libc.so.6 | __syscall_cancel | 153 | 45 | 0.0001% (self Ir 153 / total window Ir 297797695) | 0.0001 Ir/free call (self Ir 153 / 2097152 free calls) |
| g1_wild_judge | <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::invalidate_class_cursor_for_slot | 148 | 1 | 0.0000% (self Ir 148 / total window Ir 297797695) | 0.0001 Ir/free call (self Ir 148 / 2097152 free calls) |
| g1_wild_judge | std::fs::read_to_string::inner | 147 | 3 | 0.0000% (self Ir 147 / total window Ir 297797695) | 0.0001 Ir/free call (self Ir 147 / 2097152 free calls) |
| libc.so.6 | free | 146 | 173 | 0.0000% (self Ir 146 / total window Ir 297797695) | 0.0001 Ir/free call (self Ir 146 / 2097152 free calls) |
| g1_wild_judge | <sefer_segment::segment::segment_table::segment_table_impl::SegmentTable>::recycle | 145 | 1 | 0.0000% (self Ir 145 / total window Ir 297797695) | 0.0001 Ir/free call (self Ir 145 / 2097152 free calls) |
| libc.so.6 | _int_malloc | 122 | 74 | 0.0000% (self Ir 122 / total window Ir 297797695) | 0.0001 Ir/free call (self Ir 122 / 2097152 free calls) |
| libc.so.6 | _int_free_maybe_trim | 120 | 386 | 0.0000% (self Ir 120 / total window Ir 297797695) | 0.0001 Ir/free call (self Ir 120 / 2097152 free calls) |
| g1_wild_judge | std::sys::fs::unix::try_statx | 114 | 4 | 0.0000% (self Ir 114 / total window Ir 297797695) | 0.0001 Ir/free call (self Ir 114 / 2097152 free calls) |
| g1_wild_judge | <core::ffi::c_str::CStr>::from_bytes_with_nul | 107 | 3 | 0.0000% (self Ir 107 / total window Ir 297797695) | 0.0001 Ir/free call (self Ir 107 / 2097152 free calls) |
| ??? | 0x00000000050c25d0 | 98 | 152 | 0.0000% (self Ir 98 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 98 / 2097152 free calls) |
| g1_wild_judge | <sefer_segment::segment::segment_route::directory::route_directory::EntryHandle>::free_sidecar | 96 | 34 | 0.0000% (self Ir 96 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 96 / 2097152 free calls) |
| g1_wild_judge | <sefer_segment::segment::segment_route::registration::RouteRegistration as core::ops::drop::Drop>::drop | 95 | 34 | 0.0000% (self Ir 95 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 95 / 2097152 free calls) |
| g1_wild_judge | <sefer_segment::segment::segment_route::directory::route_directory::Shard>::locate | 86 | 34 | 0.0000% (self Ir 86 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 86 / 2097152 free calls) |
| libc.so.6 | _int_free_chunk | 85 | 334 | 0.0000% (self Ir 85 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 85 / 2097152 free calls) |
| libc.so.6 | read | 84 | 35 | 0.0000% (self Ir 84 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 84 / 2097152 free calls) |
| g1_wild_judge | <sefer_segment::segment::segment_table::segment_table_impl::SegmentTable>::own_cache_clear | 78 | 34 | 0.0000% (self Ir 78 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 78 / 2097152 free calls) |
| g1_wild_judge | std::sys::env::unix::getenv::{closure#0} | 70 | 3 | 0.0000% (self Ir 70 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 70 / 2097152 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::scenarios::sample_smaps | 68 | 1 | 0.0000% (self Ir 68 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 68 / 2097152 free calls) |
| libc.so.6 | unlink_chunk.isra.0 | 66 | 173 | 0.0000% (self Ir 66 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 66 / 2097152 free calls) |
| g1_wild_judge | <std::sys::fs::unix::File>::open_c | 63 | 4 | 0.0000% (self Ir 63 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 63 / 2097152 free calls) |
| g1_wild_judge | <sefer_segment::segment::segment_directory::segment_directory_impl::SegmentDirectory>::clear_slot | 58 | 1 | 0.0000% (self Ir 58 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 58 / 2097152 free calls) |
| g1_wild_judge | alloc::io::read::default_read_to_end::small_probe_read::<std::fs::File> | 58 | 5 | 0.0000% (self Ir 58 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 58 / 2097152 free calls) |
| g1_wild_judge | aligned_vmem::os::unix::reserve_aligned_raw | 50 | 1 | 0.0000% (self Ir 50 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 50 / 2097152 free calls) |
| g1_wild_judge | <std::sys::sync::once::futex::Once>::call | 49 | 1 | 0.0000% (self Ir 49 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 49 / 2097152 free calls) |
| g1_wild_judge | <alloc::raw_vec::RawVecInner<_>>::reserve::do_reserve_and_handle::<alloc::alloc::Global> | 35 | 5 | 0.0000% (self Ir 35 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 35 / 2097152 free calls) |
| libc.so.6 | __memcpy_avx_unaligned_erms | 35 | 137 | 0.0000% (self Ir 35 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 35 / 2097152 free calls) |
| libc.so.6 | malloc | 30 | 5 | 0.0000% (self Ir 30 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 30 / 2097152 free calls) |
| libc.so.6 | open | 29 | 5 | 0.0000% (self Ir 29 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 29 / 2097152 free calls) |
| libc.so.6 | __strlen_avx2 | 28 | 58 | 0.0000% (self Ir 28 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 28 / 2097152 free calls) |
| libc.so.6 | mmap | 26 | 47 | 0.0000% (self Ir 26 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 26 / 2097152 free calls) |
| g1_wild_judge | aligned_vmem::os::unix::release_reservation | 25 | 34 | 0.0000% (self Ir 25 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 25 / 2097152 free calls) |
| g1_wild_judge | <std::sync::once_lock::OnceLock<std::time::Instant>>::initialize::<<std::sync::once_lock::OnceLock<std::time::Instant>>::get_or_init<<std::time::Instant>::now>::{closure#0}, !> | 19 | 1 | 0.0000% (self Ir 19 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 19 / 2097152 free calls) |
| libc.so.6 | close | 14 | 4 | 0.0000% (self Ir 14 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 14 / 2097152 free calls) |
| g1_wild_judge | <std::sync::once::Once>::call_once_force::<<std::sync::once_lock::OnceLock<std::time::Instant>>::initialize<<std::sync::once_lock::OnceLock<std::time::Instant>>::get_or_init<<std::time::Instant>::now>::{closure#0}, !>::{closure#0}>::{closure#0} | 12 | 1 | 0.0000% (self Ir 12 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 12 / 2097152 free calls) |
| libc.so.6 | statx | 11 | 5 | 0.0000% (self Ir 11 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 11 / 2097152 free calls) |
| libc.so.6 | madvise | 6 | 31 | 0.0000% (self Ir 6 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 6 / 2097152 free calls) |
| libc.so.6 | munmap | 6 | 38 | 0.0000% (self Ir 6 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 6 / 2097152 free calls) |
| ??? | 0x00000000050c24e0 | 4 | 9 | 0.0000% (self Ir 4 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 4 / 2097152 free calls) |
| ??? | 0x00000000050c2680 | 2 | 74 | 0.0000% (self Ir 2 / total window Ir 297797695) | 0.0000 Ir/free call (self Ir 2 / 2097152 free calls) |

#### grow64 sefer_on rep1 — marker `g1_wild_judge::enabled::scenarios::callgrind_free_grow64_interval`

- total marker-window Ir (denominator of every share): 265528974
- marker self Ir: 14680188
- free-symbol function under the marker: <g1_wild_judge::enabled::run::Run>::free
- free calls under the marker (sum of explicit `calls=` records to `<g1_wild_judge::enabled::run::Run>::free` inside the window; denominator of the per-free figures — NOT root operations): 2097152
- functions in the window (rows below): 50

| object | function | self Ir | incoming calls | self Ir share of window | self Ir per free |
|---|---|---|---|---|---|
| g1_wild_judge | <g1_wild_judge::enabled::run::Run>::free | 102760448 | 2097152 | 38.7003% (self Ir 102760448 / total window Ir 265528974) | 49.0000 Ir/free call (self Ir 102760448 / 2097152 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::dispatch::a_dealloc | 95684889 | 2097152 | 36.0356% (self Ir 95684889 / total window Ir 265528974) | 45.6261 Ir/free call (self Ir 95684889 / 2097152 free calls) |
| g1_wild_judge | sefer_registry::registry::heap_core::diag::flush_ablate::divert | 29388813 | 260078 | 11.0680% (self Ir 29388813 / total window Ir 265528974) | 14.0137 Ir/free call (self Ir 29388813 / 2097152 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::scenarios::callgrind_free_grow64_interval | 14680188 | n/a (no explicit `calls=` record) | 5.5287% (self Ir 14680188 / total window Ir 265528974) | 7.0001 Ir/free call (self Ir 14680188 / 2097152 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_full | 14305585 | 260113 | 5.3876% (self Ir 14305585 / total window Ir 265528974) | 6.8214 Ir/free call (self Ir 14305585 / 2097152 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_park | 6598564 | 261110 | 2.4851% (self Ir 6598564 / total window Ir 265528974) | 3.1464 Ir/free call (self Ir 6598564 / 2097152 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_full_fast | 2088880 | 261110 | 0.7867% (self Ir 2088880 / total window Ir 265528974) | 0.9961 Ir/free call (self Ir 2088880 / 2097152 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::park_overflow | 6693 | 35 | 0.0025% (self Ir 6693 / total window Ir 265528974) | 0.0032 Ir/free call (self Ir 6693 / 2097152 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::metrics::anon_huge_bytes | 2698 | 2 | 0.0010% (self Ir 2698 / total window Ir 265528974) | 0.0013 Ir/free call (self Ir 2698 / 2097152 free calls) |
| g1_wild_judge | sefer_registry::registry::heap_core::free::dealloc_fast::lane_bank_chance | 2524 | 35 | 0.0010% (self Ir 2524 / total window Ir 265528974) | 0.0012 Ir/free call (self Ir 2524 / 2097152 free calls) |
| libc.so.6 | getenv | 2032 | 9 | 0.0008% (self Ir 2032 / total window Ir 265528974) | 0.0010 Ir/free call (self Ir 2032 / 2097152 free calls) |
| libc.so.6 | __strncmp_avx2 | 1343 | 152 | 0.0005% (self Ir 1343 / total window Ir 265528974) | 0.0006 Ir/free call (self Ir 1343 / 2097152 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::depot_decay | 1150 | 2 | 0.0004% (self Ir 1150 / total window Ir 265528974) | 0.0005 Ir/free call (self Ir 1150 / 2097152 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::depot_park | 665 | 35 | 0.0003% (self Ir 665 / total window Ir 265528974) | 0.0003 Ir/free call (self Ir 665 / 2097152 free calls) |
| g1_wild_judge | <core::str::iter::Split<core::str::IsWhitespace> as core::iter::traits::iterator::Iterator>::try_fold::<(), core::iter::traits::iterator::Iterator::find::check<&str, &mut core::str::IsNotEmpty>::{closure#0}, core::ops::control_flow::ControlFlow<&str>> | 511 | 6 | 0.0002% (self Ir 511 / total window Ir 265528974) | 0.0002 Ir/free call (self Ir 511 / 2097152 free calls) |
| g1_wild_judge | alloc::io::read::default_read_to_end::<std::fs::File> | 495 | 4 | 0.0002% (self Ir 495 / total window Ir 265528974) | 0.0002 Ir/free call (self Ir 495 / 2097152 free calls) |
| g1_wild_judge | sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance | 420 | 35 | 0.0002% (self Ir 420 / total window Ir 265528974) | 0.0002 Ir/free call (self Ir 420 / 2097152 free calls) |
| g1_wild_judge | core::str::converts::from_utf8 | 390 | 4 | 0.0001% (self Ir 390 / total window Ir 265528974) | 0.0002 Ir/free call (self Ir 390 / 2097152 free calls) |
| libc.so.6 | realloc | 365 | 25 | 0.0001% (self Ir 365 / total window Ir 265528974) | 0.0002 Ir/free call (self Ir 365 / 2097152 free calls) |
| libc.so.6 | _int_realloc | 282 | 155 | 0.0001% (self Ir 282 / total window Ir 265528974) | 0.0001 Ir/free call (self Ir 282 / 2097152 free calls) |
| g1_wild_judge | <alloc::raw_vec::RawVecInner>::finish_grow | 271 | 30 | 0.0001% (self Ir 271 / total window Ir 265528974) | 0.0001 Ir/free call (self Ir 271 / 2097152 free calls) |
| libc.so.6 | __syscall_cancel | 153 | 45 | 0.0001% (self Ir 153 / total window Ir 265528974) | 0.0001 Ir/free call (self Ir 153 / 2097152 free calls) |
| g1_wild_judge | std::fs::read_to_string::inner | 147 | 3 | 0.0001% (self Ir 147 / total window Ir 265528974) | 0.0001 Ir/free call (self Ir 147 / 2097152 free calls) |
| libc.so.6 | _int_malloc | 122 | 77 | 0.0000% (self Ir 122 / total window Ir 265528974) | 0.0001 Ir/free call (self Ir 122 / 2097152 free calls) |
| g1_wild_judge | std::sys::fs::unix::try_statx | 114 | 4 | 0.0000% (self Ir 114 / total window Ir 265528974) | 0.0001 Ir/free call (self Ir 114 / 2097152 free calls) |
| g1_wild_judge | <std::sys::pal::unix::time::Timespec>::sub_timespec | 108 | 4 | 0.0000% (self Ir 108 / total window Ir 265528974) | 0.0001 Ir/free call (self Ir 108 / 2097152 free calls) |
| g1_wild_judge | <core::ffi::c_str::CStr>::from_bytes_with_nul | 107 | 3 | 0.0000% (self Ir 107 / total window Ir 265528974) | 0.0001 Ir/free call (self Ir 107 / 2097152 free calls) |
| ??? | 0x00000000050c25d0 | 98 | 152 | 0.0000% (self Ir 98 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 98 / 2097152 free calls) |
| g1_wild_judge | <std::sys::pal::unix::time::Timespec>::now | 96 | 8 | 0.0000% (self Ir 96 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 96 / 2097152 free calls) |
| libc.so.6 | read | 84 | 35 | 0.0000% (self Ir 84 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 84 / 2097152 free calls) |
| libc.so.6 | _int_free_merge_chunk | 76 | 343 | 0.0000% (self Ir 76 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 76 / 2097152 free calls) |
| g1_wild_judge | std::sys::env::unix::getenv::{closure#0} | 70 | 3 | 0.0000% (self Ir 70 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 70 / 2097152 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::scenarios::sample_smaps | 68 | 1 | 0.0000% (self Ir 68 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 68 / 2097152 free calls) |
| libc.so.6 | clock_gettime@@GLIBC_2.17 | 66 | 47 | 0.0000% (self Ir 66 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 66 / 2097152 free calls) |
| g1_wild_judge | <std::sys::fs::unix::File>::open_c | 63 | 4 | 0.0000% (self Ir 63 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 63 / 2097152 free calls) |
| g1_wild_judge | alloc::io::read::default_read_to_end::small_probe_read::<std::fs::File> | 58 | 5 | 0.0000% (self Ir 58 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 58 / 2097152 free calls) |
| g1_wild_judge | aligned_vmem::os::unix::reserve_aligned_raw | 50 | 1 | 0.0000% (self Ir 50 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 50 / 2097152 free calls) |
| g1_wild_judge | <alloc::raw_vec::RawVecInner<_>>::reserve::do_reserve_and_handle::<alloc::alloc::Global> | 35 | 5 | 0.0000% (self Ir 35 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 35 / 2097152 free calls) |
| libc.so.6 | __memcpy_avx_unaligned_erms | 35 | 140 | 0.0000% (self Ir 35 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 35 / 2097152 free calls) |
| libc.so.6 | free | 33 | 3 | 0.0000% (self Ir 33 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 33 / 2097152 free calls) |
| libc.so.6 | malloc | 30 | 5 | 0.0000% (self Ir 30 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 30 / 2097152 free calls) |
| libc.so.6 | open | 29 | 5 | 0.0000% (self Ir 29 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 29 / 2097152 free calls) |
| libc.so.6 | __strlen_avx2 | 28 | 58 | 0.0000% (self Ir 28 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 28 / 2097152 free calls) |
| libc.so.6 | mmap | 26 | 47 | 0.0000% (self Ir 26 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 26 / 2097152 free calls) |
| libc.so.6 | _int_free_maybe_trim | 24 | 176 | 0.0000% (self Ir 24 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 24 / 2097152 free calls) |
| libc.so.6 | _int_free_chunk | 17 | 77 | 0.0000% (self Ir 17 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 17 / 2097152 free calls) |
| libc.so.6 | close | 14 | 4 | 0.0000% (self Ir 14 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 14 / 2097152 free calls) |
| libc.so.6 | statx | 11 | 5 | 0.0000% (self Ir 11 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 11 / 2097152 free calls) |
| ??? | 0x00000000050c24e0 | 4 | 9 | 0.0000% (self Ir 4 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 4 / 2097152 free calls) |
| ??? | 0x00000000050c2680 | 2 | 77 | 0.0000% (self Ir 2 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 2 / 2097152 free calls) |

#### grow64 sefer_on rep2 — marker `g1_wild_judge::enabled::scenarios::callgrind_free_grow64_interval`

- total marker-window Ir (denominator of every share): 265528974
- marker self Ir: 14680188
- free-symbol function under the marker: <g1_wild_judge::enabled::run::Run>::free
- free calls under the marker (sum of explicit `calls=` records to `<g1_wild_judge::enabled::run::Run>::free` inside the window; denominator of the per-free figures — NOT root operations): 2097152
- functions in the window (rows below): 50

| object | function | self Ir | incoming calls | self Ir share of window | self Ir per free |
|---|---|---|---|---|---|
| g1_wild_judge | <g1_wild_judge::enabled::run::Run>::free | 102760448 | 2097152 | 38.7003% (self Ir 102760448 / total window Ir 265528974) | 49.0000 Ir/free call (self Ir 102760448 / 2097152 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::dispatch::a_dealloc | 95684889 | 2097152 | 36.0356% (self Ir 95684889 / total window Ir 265528974) | 45.6261 Ir/free call (self Ir 95684889 / 2097152 free calls) |
| g1_wild_judge | sefer_registry::registry::heap_core::diag::flush_ablate::divert | 29388813 | 260078 | 11.0680% (self Ir 29388813 / total window Ir 265528974) | 14.0137 Ir/free call (self Ir 29388813 / 2097152 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::scenarios::callgrind_free_grow64_interval | 14680188 | n/a (no explicit `calls=` record) | 5.5287% (self Ir 14680188 / total window Ir 265528974) | 7.0001 Ir/free call (self Ir 14680188 / 2097152 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_full | 14305585 | 260113 | 5.3876% (self Ir 14305585 / total window Ir 265528974) | 6.8214 Ir/free call (self Ir 14305585 / 2097152 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_park | 6598564 | 261110 | 2.4851% (self Ir 6598564 / total window Ir 265528974) | 3.1464 Ir/free call (self Ir 6598564 / 2097152 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_full_fast | 2088880 | 261110 | 0.7867% (self Ir 2088880 / total window Ir 265528974) | 0.9961 Ir/free call (self Ir 2088880 / 2097152 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::park_overflow | 6693 | 35 | 0.0025% (self Ir 6693 / total window Ir 265528974) | 0.0032 Ir/free call (self Ir 6693 / 2097152 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::metrics::anon_huge_bytes | 2698 | 2 | 0.0010% (self Ir 2698 / total window Ir 265528974) | 0.0013 Ir/free call (self Ir 2698 / 2097152 free calls) |
| g1_wild_judge | sefer_registry::registry::heap_core::free::dealloc_fast::lane_bank_chance | 2524 | 35 | 0.0010% (self Ir 2524 / total window Ir 265528974) | 0.0012 Ir/free call (self Ir 2524 / 2097152 free calls) |
| libc.so.6 | getenv | 2032 | 9 | 0.0008% (self Ir 2032 / total window Ir 265528974) | 0.0010 Ir/free call (self Ir 2032 / 2097152 free calls) |
| libc.so.6 | __strncmp_avx2 | 1343 | 152 | 0.0005% (self Ir 1343 / total window Ir 265528974) | 0.0006 Ir/free call (self Ir 1343 / 2097152 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::depot_decay | 1150 | 2 | 0.0004% (self Ir 1150 / total window Ir 265528974) | 0.0005 Ir/free call (self Ir 1150 / 2097152 free calls) |
| g1_wild_judge | <sefer_registry::registry::heap_core::core::HeapCore>::depot_park | 665 | 35 | 0.0003% (self Ir 665 / total window Ir 265528974) | 0.0003 Ir/free call (self Ir 665 / 2097152 free calls) |
| g1_wild_judge | <core::str::iter::Split<core::str::IsWhitespace> as core::iter::traits::iterator::Iterator>::try_fold::<(), core::iter::traits::iterator::Iterator::find::check<&str, &mut core::str::IsNotEmpty>::{closure#0}, core::ops::control_flow::ControlFlow<&str>> | 511 | 6 | 0.0002% (self Ir 511 / total window Ir 265528974) | 0.0002 Ir/free call (self Ir 511 / 2097152 free calls) |
| g1_wild_judge | alloc::io::read::default_read_to_end::<std::fs::File> | 495 | 4 | 0.0002% (self Ir 495 / total window Ir 265528974) | 0.0002 Ir/free call (self Ir 495 / 2097152 free calls) |
| g1_wild_judge | sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance | 420 | 35 | 0.0002% (self Ir 420 / total window Ir 265528974) | 0.0002 Ir/free call (self Ir 420 / 2097152 free calls) |
| g1_wild_judge | core::str::converts::from_utf8 | 390 | 4 | 0.0001% (self Ir 390 / total window Ir 265528974) | 0.0002 Ir/free call (self Ir 390 / 2097152 free calls) |
| libc.so.6 | realloc | 365 | 25 | 0.0001% (self Ir 365 / total window Ir 265528974) | 0.0002 Ir/free call (self Ir 365 / 2097152 free calls) |
| libc.so.6 | _int_realloc | 282 | 155 | 0.0001% (self Ir 282 / total window Ir 265528974) | 0.0001 Ir/free call (self Ir 282 / 2097152 free calls) |
| g1_wild_judge | <alloc::raw_vec::RawVecInner>::finish_grow | 271 | 30 | 0.0001% (self Ir 271 / total window Ir 265528974) | 0.0001 Ir/free call (self Ir 271 / 2097152 free calls) |
| libc.so.6 | __syscall_cancel | 153 | 45 | 0.0001% (self Ir 153 / total window Ir 265528974) | 0.0001 Ir/free call (self Ir 153 / 2097152 free calls) |
| g1_wild_judge | std::fs::read_to_string::inner | 147 | 3 | 0.0001% (self Ir 147 / total window Ir 265528974) | 0.0001 Ir/free call (self Ir 147 / 2097152 free calls) |
| libc.so.6 | _int_malloc | 122 | 77 | 0.0000% (self Ir 122 / total window Ir 265528974) | 0.0001 Ir/free call (self Ir 122 / 2097152 free calls) |
| g1_wild_judge | std::sys::fs::unix::try_statx | 114 | 4 | 0.0000% (self Ir 114 / total window Ir 265528974) | 0.0001 Ir/free call (self Ir 114 / 2097152 free calls) |
| g1_wild_judge | <std::sys::pal::unix::time::Timespec>::sub_timespec | 108 | 4 | 0.0000% (self Ir 108 / total window Ir 265528974) | 0.0001 Ir/free call (self Ir 108 / 2097152 free calls) |
| g1_wild_judge | <core::ffi::c_str::CStr>::from_bytes_with_nul | 107 | 3 | 0.0000% (self Ir 107 / total window Ir 265528974) | 0.0001 Ir/free call (self Ir 107 / 2097152 free calls) |
| ??? | 0x00000000050c25d0 | 98 | 152 | 0.0000% (self Ir 98 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 98 / 2097152 free calls) |
| g1_wild_judge | <std::sys::pal::unix::time::Timespec>::now | 96 | 8 | 0.0000% (self Ir 96 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 96 / 2097152 free calls) |
| libc.so.6 | read | 84 | 35 | 0.0000% (self Ir 84 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 84 / 2097152 free calls) |
| libc.so.6 | _int_free_merge_chunk | 76 | 343 | 0.0000% (self Ir 76 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 76 / 2097152 free calls) |
| g1_wild_judge | std::sys::env::unix::getenv::{closure#0} | 70 | 3 | 0.0000% (self Ir 70 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 70 / 2097152 free calls) |
| g1_wild_judge | g1_wild_judge::enabled::scenarios::sample_smaps | 68 | 1 | 0.0000% (self Ir 68 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 68 / 2097152 free calls) |
| libc.so.6 | clock_gettime@@GLIBC_2.17 | 66 | 47 | 0.0000% (self Ir 66 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 66 / 2097152 free calls) |
| g1_wild_judge | <std::sys::fs::unix::File>::open_c | 63 | 4 | 0.0000% (self Ir 63 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 63 / 2097152 free calls) |
| g1_wild_judge | alloc::io::read::default_read_to_end::small_probe_read::<std::fs::File> | 58 | 5 | 0.0000% (self Ir 58 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 58 / 2097152 free calls) |
| g1_wild_judge | aligned_vmem::os::unix::reserve_aligned_raw | 50 | 1 | 0.0000% (self Ir 50 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 50 / 2097152 free calls) |
| g1_wild_judge | <alloc::raw_vec::RawVecInner<_>>::reserve::do_reserve_and_handle::<alloc::alloc::Global> | 35 | 5 | 0.0000% (self Ir 35 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 35 / 2097152 free calls) |
| libc.so.6 | __memcpy_avx_unaligned_erms | 35 | 140 | 0.0000% (self Ir 35 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 35 / 2097152 free calls) |
| libc.so.6 | free | 33 | 3 | 0.0000% (self Ir 33 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 33 / 2097152 free calls) |
| libc.so.6 | malloc | 30 | 5 | 0.0000% (self Ir 30 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 30 / 2097152 free calls) |
| libc.so.6 | open | 29 | 5 | 0.0000% (self Ir 29 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 29 / 2097152 free calls) |
| libc.so.6 | __strlen_avx2 | 28 | 58 | 0.0000% (self Ir 28 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 28 / 2097152 free calls) |
| libc.so.6 | mmap | 26 | 47 | 0.0000% (self Ir 26 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 26 / 2097152 free calls) |
| libc.so.6 | _int_free_maybe_trim | 24 | 176 | 0.0000% (self Ir 24 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 24 / 2097152 free calls) |
| libc.so.6 | _int_free_chunk | 17 | 77 | 0.0000% (self Ir 17 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 17 / 2097152 free calls) |
| libc.so.6 | close | 14 | 4 | 0.0000% (self Ir 14 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 14 / 2097152 free calls) |
| libc.so.6 | statx | 11 | 5 | 0.0000% (self Ir 11 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 11 / 2097152 free calls) |
| ??? | 0x00000000050c24e0 | 4 | 9 | 0.0000% (self Ir 4 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 4 / 2097152 free calls) |
| ??? | 0x00000000050c2680 | 2 | 77 | 0.0000% (self Ir 2 / total window Ir 265528974) | 0.0000 Ir/free call (self Ir 2 / 2097152 free calls) |

<!-- END GENERATED P433 P428 CALLGRIND FUNCTION TABLE -->
