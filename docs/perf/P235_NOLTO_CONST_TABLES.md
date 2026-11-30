# Task #235 — the no-LTO hot path after `SIZE2TAG` / `FREE_PARK_CAP` became visible to the inlining crate

Taxonomy: this report is `bench` (measurement). The code change it measures is the `perf(runtime)` commit of PR #322
(`SIZE2TAG` as a const reference, `FREE_PARK_CAP` as a `const` array). Instruction counts only (Callgrind Ir through
`iai-callgrind`); no wall-clock run was made and the README wall-clock tables are unchanged.

## 1. Question

The production-only rows added by #316 (`benches/perf_gate_production_iai.rs`) compare SeferAlloc with mimalloc under two
codegen profiles: the workspace `[profile.bench]` (thin LTO, one codegen unit) and a user-default build
(`CARGO_PROFILE_BENCH_LTO=false`, 16 codegen units). Before this change SeferAlloc was ahead of mimalloc with LTO and well
behind it without LTO, on the same source. Where do the extra no-LTO instructions go, and does a source change remove them?

## 2. Identity of the measured data

- Baseline: `main` at `e432e0df3d5d92227d45e15dfdf30b7447e8dd69`, perf-gate run `46306160013`
  (`P235_perfgate_main_46306160013.log.gz`).
- Change: PR #322 perf commit, perf-gate run `46314547134`, checked-out head `9fd9a912`
  (`P235_perfgate_pr322_46314547134.log.gz`). The merged PR head is `62be095c`; it adds only EV-1 receipts.
- Line attribution before the change: runs `46306155578` (branch with line tables) for both rows. After the change:
  run `46310217685`, which measured the const-ARRAY form of `SIZE2TAG` (PR #320, closed; see section 5). Its totals equal
  the const-reference form's totals, which this report asserts in the generator. Both runs set
  `CARGO_PROFILE_BENCH_DEBUG=line-tables-only` in the perf-gate workflow so Callgrind can attribute lines; that workflow
  change is not part of any merged PR. It does not change SeferAlloc's Ir (equal to main's in both rows) but it changes
  mimalloc's, which is why mimalloc is only compared between the two logs above, which carry no such flag.
- Every table below and both CSVs are derived by `scripts/p235_nolto_report.mjs` from the committed `.gz` files. The script
  asserts the headline numbers, that Callgrind totals equal the logged Ir, and that the per-function delta equals the whole
  row delta. `node scripts/p235_nolto_report.mjs --check` fails when any committed output is stale.

## 3. Result

<!-- GENERATED:summary -->
| quantity | main | PR #322 |
|---|---:|---:|
| production no-LTO sefer cold_alloc_free_256x16b (Ir) | 34,295 | 30,580 |
| production thin-LTO sefer cold_alloc_free_256x16b (Ir) | 29,562 | 29,562 |
| mimalloc cold_alloc_free_256x16b, no-LTO / thin-LTO (Ir) | 29,997 / 29,996 | 29,997 / 29,996 |
| no-LTO sefer / mimalloc (Ir ratio, numerator 34,295 resp. 30,580, denominator 29,997) | 1.143 | 1.019 |
| no-LTO change of the production row (Ir, % of 34,295) | | -3,715 (-10.83%) |
| no-LTO minus thin-LTO, sefer production row (Ir) | 4,733 | 1,018 |
| gate row thin-LTO, 106 benches: lower / equal / higher | | 0 / 106 / 0 |
| gate row no-LTO, 106 benches: lower / equal / higher | | 47 / 58 / 1 (realloc_grow +22) |
<!-- /GENERATED:summary -->

## 4. Where the instructions were

<!-- GENERATED:lines -->
Exclusive Ir inside the bench function `gate::alloc_free` (256 alloc + 256 free), per source line, for the lines whose no-LTO count differs from thin-LTO.
Totals of that function: thin-LTO 10,029, no-LTO before 13,744 (+3,715), no-LTO after 10,029 (thin-LTO after 10,029).

| source line | thin-LTO | no-LTO before | delta | no-LTO after |
|---|---:|---:|---:|---:|
| `crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs:0` | 269 | 1,255 | +986 | 269 |
| `crates/core/sefer-registry/src/registry/heap_core/alloc/hot.rs:259` | 512 | 1,280 | +768 | 512 |
| `crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs:89` | 508 | 1,016 | +508 | 508 |
| `crates/core/sefer-registry/src/registry/heap_core/alloc/hot.rs:0` | 0 | 496 | +496 | 0 |
| `crates/core/sefer-segment/src/segment/bitmap/live_tag.rs:78` | 0 | 256 | +256 | 0 |
| `crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs:90` | 254 | 508 | +254 | 254 |
| `crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs:98` | 239 | 478 | +239 | 239 |
| `crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs:97` | 0 | 239 | +239 | 0 |
| `src/global/sefer_alloc/global_alloc.rs:103` | 3 | 4 | +1 | 3 |
| `benches/perf_gate_production_iai.rs:35` | 9 | 8 | -1 | 9 |
| `crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs:42` | 8 | 6 | -2 | 8 |
| `crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs:91` | 75 | 62 | -13 | 75 |
| `crates/core/sefer-registry/src/registry/heap_core/alloc/hot.rs:381` | 32 | 16 | -16 | 32 |
<!-- /GENERATED:lines -->

Reading: the alloc/free hot path is inlined into the bench function in both builds, so the no-LTO surplus was not extra
calls. It sat on a few lines that read the per-class magazine count, the park cap and the size-to-tag table. After the
change the function is instruction-for-instruction equal in both builds. Lines whose source text is
`self.tcache.classes[c].count`, `FREE_PARK_CAP[c]` and `SIZE2TAG[seed]` account for the surplus; two buckets without line
information (`:0`) are the remainder.

## 5. Mechanism: what is and is not established

- Established by the data: the whole thin-LTO / no-LTO difference of the hot path disappears when the two tables are
  compile-time visible at the use site, and nothing else in the hot path changes.
- Not established: the exact instruction-level reason (for example a bounds check kept because the table contents are
  opaque, or one extra load per access of a `static` from another crate). No assembly or relocation evidence was collected,
  so this report makes no such claim.
- A failed first attempt, kept as a lesson: `SIZE2TAG` as a plain `const` array measured the same Ir, but a large `const`
  array is copied into the stack frame of every function that indexes it in a build without optimization (the
  `clippy::large_const_arrays` warning, which that attempt had silenced with an `allow`). It overflowed the 64 KiB stack of
  `r1_04_alloc_core_drop_stack_pressure::drop_on_small_stack_with_many_segments` in the all-features suite, found by EV-1
  run `46311027879`. The perf-gate measures optimized code and cannot see this. The merged form is a const reference, which
  needs no lint allowance and no stack copy.

## 6. Residual and follow-up

The remaining no-LTO surplus in the production row (see the table in section 3) is one-time bootstrap work that moves
between functions (`bind_depot`, `park`, `new_with_config` and the like), not per-operation work, so it does not scale with
the number of allocations. It stays open as a note on `OPEN_ITEMS.md` item 158; it is small next to the cold-path
refill-miss gap that item already tracks.

## 7. Reproduction

1. Download the two logs' sources with `gh run view <id> --log`, or use the committed `.gz` files directly.
2. `node scripts/p235_nolto_report.mjs --check` re-derives everything from the committed files.
3. The Callgrind files are the `callgrind.sefer_cold_alloc_free_256x16b.out.base@*` members of the
   `perf-gate-production-iai` and `perf-gate-production-iai-nolto` artifacts of runs `46306155578` and `46310217685`.
