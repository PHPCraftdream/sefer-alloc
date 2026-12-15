# P590 — production Callgrind profile of grow64 / growmix / regrow, Sefer against mimalloc (measurement only)

## Result and scope

P590 is a completed measurement-only profiling run: GitHub Actions run `49584144241` of the manual slot `docs/perf/p590_callgrind/p590_slot.yml`. It records whole-run Callgrind instruction counts (Ir) of the G1 judge for `grow64`, `growmix` and `regrow`, for the `sefer` and `mi` arms, in a clean `--features production` build: no `bench-internals`, no diagnostic counters. Earlier function tables (P426, P433, P448) came from diagnostic or instrumented builds; this one does not. Ir counts instructions, not time: it does not show cache misses, branch mispredictions or page faults. P284 found that time per instruction, not the instruction count, separates Sefer from mimalloc in the RP2 owner phase. This report states no timing result, no cause and no code or default decision.

## Provenance and protocol

Slot commit `c152b5cd3dad518ddd3f9cf9f24b18ae22728e57` (tree `1c6c7c39d30aa5358681fe1c6a122cc8cf9cc83f`). It is the slot activation on top of `8dd50a137ba3a794a2c5c8db3d7b0f49c01a5e74`, which adds the slot template to `main` at `abac984f26bc37933d7c429bf96b0ca19e2791e0`; the activation was reverted on the working branch afterwards (`0d52daa32cb30de3b5eba2cd923274736e4c050f`). The build is `cargo build --release --example g1_wild_judge --features production` with `CARGO_PROFILE_RELEASE_DEBUG=line-tables-only`, which adds DWARF line tables and does not change codegen. Binary SHA-256 `fd4b85d2db0adf1bd45a2b45122acd9783e97265af8de7e6c19f195b7c139be5`.

- Host: `ubuntu-latest`, AMD EPYC 9V45 (4 CPUs as reported by `lscpu`), kernel 7.0.0-1020-azure, THP `always [madvise] never`.
- Toolchain and profiler: rustc 1.100.1, valgrind 3.26.0.
- Runs: each scenario and arm ran once under `valgrind --tool=callgrind` with default options (Ir only, no cache simulation), seed 1, scale 0.125, in a clean environment (`env -i PATH HOME`).

**Allocator layer under test:** the `GlobalAlloc` implementations, called directly by the judge's `a_alloc` / `a_dealloc` (`examples/g1_wild_judge/dispatch.rs`) with an 8-byte alignment.
  - `sefer` is `GlobalAlloc::alloc` / `dealloc` of a static `SeferAlloc` (`examples/g1_wild_judge/enabled.rs`). That is the same `SeferAlloc` → thread heap → `HeapCore` chain a `#[global_allocator]` uses, but the process's own global allocator is not replaced.
  - `mi` is `GlobalAlloc` of a static `mimalloc::MiMalloc`, which calls `mi_malloc_aligned` for every allocation; its numbers describe the arm as the judge drives it.

The `ns_per_op` values in the raw records were measured under Valgrind and are not used.

## Archive

`docs/perf/p590_callgrind/results/p590-49584144241.tar.gz` holds the artifact with three changes:

1. Machine path prefixes are rewritten in every member. `/home/runner/work/sefer-alloc/sefer-alloc/` is removed, `/home/runner/.cargo/registry/` becomes `CARGO_REGISTRY/`, and `/home/runner/.rustup/` becomes `RUSTUP/`.
2. The gzipped Callgrind outputs are stored decompressed inside the tar.gz.
3. The annotate texts (`incl-*`, `self-*`, `lines-*`) are not kept: they are derived from the archived `cg-*.out` with `callgrind_annotate`, and they tripled the archive size. The CI's own checksum file is kept as `ci-SHA256SUMS.txt`; it covers the original, un-normalised files.

The SHA-256 of the archive and of each normalised member is in `docs/perf/p590_callgrind/results/manifest.sha256.json`. The archive never contained the judge binary.

## Method

`docs/perf/p590_callgrind/p590_results_digest.py` (Python stdlib only) parses each raw `cg-*.out` and derives every number below; nothing is transcribed by hand.

- Inclusive Ir of a function: its self Ir plus the inclusive Ir of the calls it makes, without direct self-recursion. The parser checks that the self costs add up to the profile's `summary`.
- Calls: the number of incoming calls recorded for the function.
- Functions are matched by exact demangled name. Code that the compiler inlined into a caller is counted in that caller: for example, the free fast lane is part of `a_dealloc`.
- "Allocator layer" is `a_alloc` + `a_dealloc`, the judge's dispatch functions that wrap one allocator call each.
- Every percentage and per-call figure names its numerator and denominator.

<!-- P590-GENERATED-START -->

### Program totals (whole run, Ir)

| Scenario | Sefer Ir | mi Ir | Sefer / mi | Sefer allocator layer Ir (a_alloc + a_dealloc) | mi allocator layer Ir (a_alloc + a_dealloc) | Sefer − mi (allocator layer Ir) | Sefer / mi (allocator layer) |
|---|---:|---:|---:|---:|---:|---:|---:|
| grow64 | 662128571 | 461400428 | 1.4350 (662128571 / 461400428) | 399181786 | 200825318 | +198356468 | 1.9877 (399181786 / 200825318) |
| growmix | 99308328 | 88623066 | 1.1206 (99308328 / 88623066) | 52336016 | 44126574 | +8209442 | 1.1860 (52336016 / 44126574) |
| regrow | 56471906 | 59579075 | 0.9478 (56471906 / 59579075) | 24977923 | 29193628 | -4215705 | 0.8556 (24977923 / 29193628) |

### grow64, arm `sefer` (program total 662128571 Ir, 4194304 ops, peak RSS 211378176 bytes)

| Function | Inclusive Ir | Share of program total | Calls | Ir per call |
|---|---:|---:|---:|---:|
| `Run::alloc` | 356874557 | 53.90% (356874557 / 662128571) | 2097152 | 170.2 (356874557 / 2097152) |
| `Run::free` | 264605341 | 39.96% (264605341 / 662128571) | 2097152 | 126.2 (264605341 / 2097152) |
| `a_alloc` | 237336893 | 35.84% (237336893 / 662128571) | 2097152 | 113.2 (237336893 / 2097152) |
| `a_dealloc` | 161844893 | 24.44% (161844893 / 662128571) | 2097152 | 77.2 (161844893 / 2097152) |
| `refill_magazine_miss` | 166683925 | 25.17% (166683925 / 662128571) | 131072 | 1271.7 (166683925 / 131072) |
| `refill_magazine_slow` | 163800341 | 24.74% (163800341 / 662128571) | 131072 | 1249.7 (163800341 / 131072) |
| `find_segment_with_free_impl` | 91199310 | 13.77% (91199310 / 662128571) | 131072 | 695.8 (91199310 / 131072) |
| `try_carve_batch` | 46595839 | 7.04% (46595839 / 662128571) | 131106 | 355.4 (46595839 / 131106) |
| `drain_large_sidecar_ingress_hot_bounded` | 6953600 | 1.05% (6953600 / 662128571) | 131200 | 53.0 (6953600 / 131200) |
| `free_magazine_full_fast` | 70352169 | 10.63% (70352169 / 662128571) | 261110 | 269.4 (70352169 / 261110) |
| `flush_class_internal` | 50534708 | 7.63% (50534708 / 662128571) | 261111 | 193.5 (50534708 / 261111) |

### grow64, arm `mi` (program total 461400428 Ir, 4194304 ops, peak RSS 191328256 bytes)

| Function | Inclusive Ir | Share of program total | Calls | Ir per call |
|---|---:|---:|---:|---:|
| `Run::alloc` | 255014131 | 55.27% (255014131 / 461400428) | 2097152 | 121.6 (255014131 / 2097152) |
| `Run::free` | 168109299 | 36.43% (168109299 / 461400428) | 2097152 | 80.2 (168109299 / 2097152) |
| `a_alloc` | 135476467 | 29.36% (135476467 / 461400428) | 2097152 | 64.6 (135476467 / 2097152) |
| `a_dealloc` | 65348851 | 14.16% (65348851 / 461400428) | 2097152 | 31.2 (65348851 / 2097152) |
| `mi_malloc_aligned` | 112407795 | 24.36% (112407795 / 461400428) | 2097152 | 53.6 (112407795 / 2097152) |
| `_mi_malloc_generic` | 26127242 | 5.66% (26127242 / 461400428) | 32801 | 796.5 (26127242 / 32801) |
| `mi_find_page` | 23918212 | 5.18% (23918212 / 461400428) | 32801 | 729.2 (23918212 / 32801) |
| `mi_page_extend_free` | 11521000 | 2.50% (11521000 / 461400428) | 30750 | 374.7 (11521000 / 30750) |
| `mi_free` | 46474496 | 10.07% (46474496 / 461400428) | 2097153 | 22.2 (46474496 / 2097153) |

### growmix, arm `sefer` (program total 99308328 Ir, 365020 ops, peak RSS 206962688 bytes)

| Function | Inclusive Ir | Share of program total | Calls | Ir per call |
|---|---:|---:|---:|---:|
| `Run::alloc` | 33097926 | 33.33% (33097926 / 99308328) | 182510 | 181.3 (33097926 / 182510) |
| `Run::free` | 38584150 | 38.85% (38584150 / 99308328) | 182510 | 211.4 (38584150 / 182510) |
| `a_alloc` | 22694856 | 22.85% (22694856 / 99308328) | 182510 | 124.3 (22694856 / 182510) |
| `a_dealloc` | 29641160 | 29.85% (29641160 / 99308328) | 182510 | 162.4 (29641160 / 182510) |
| `refill_magazine_miss` | 16541456 | 16.66% (16541456 / 99308328) | 11420 | 1448.5 (16541456 / 11420) |
| `refill_magazine_slow` | 16327383 | 16.44% (16327383 / 99308328) | 11420 | 1429.7 (16327383 / 11420) |
| `find_segment_with_free_impl` | 7225032 | 7.28% (7225032 / 99308328) | 11420 | 632.7 (7225032 / 11420) |
| `try_carve_batch` | 6779428 | 6.83% (6779428 / 99308328) | 11493 | 589.9 (6779428 / 11493) |
| `drain_large_sidecar_ingress_hot_bounded` | 606797 | 0.61% (606797 / 99308328) | 11449 | 53.0 (606797 / 11449) |
| `free_magazine_full_fast` | 17150665 | 17.27% (17150665 / 99308328) | 22478 | 763.0 (17150665 / 22478) |
| `flush_class_internal` | 15952057 | 16.06% (15952057 / 99308328) | 22504 | 708.9 (15952057 / 22504) |

### growmix, arm `mi` (program total 88623066 Ir, 365020 ops, peak RSS 192479232 bytes)

| Function | Inclusive Ir | Share of program total | Calls | Ir per call |
|---|---:|---:|---:|---:|
| `Run::alloc` | 46398803 | 52.36% (46398803 / 88623066) | 182510 | 254.2 (46398803 / 182510) |
| `Run::free` | 17073831 | 19.27% (17073831 / 88623066) | 182510 | 93.6 (17073831 / 182510) |
| `a_alloc` | 35995733 | 40.62% (35995733 / 88623066) | 182510 | 197.2 (35995733 / 182510) |
| `a_dealloc` | 8130841 | 9.17% (8130841 / 88623066) | 182510 | 44.6 (8130841 / 182510) |
| `mi_malloc_aligned` | 33988123 | 38.35% (33988123 / 88623066) | 182510 | 186.2 (33988123 / 182510) |
| `_mi_malloc_generic` | 21961549 | 24.78% (21961549 / 88623066) | 55135 | 398.3 (21961549 / 55135) |
| `mi_find_page` | 18238568 | 20.58% (18238568 / 88623066) | 55135 | 330.8 (18238568 / 55135) |
| `mi_page_extend_free` | 3050791 | 3.44% (3050791 / 88623066) | 40170 | 75.9 (3050791 / 40170) |
| `mi_free` | 6488264 | 7.32% (6488264 / 88623066) | 182511 | 35.5 (6488264 / 182511) |

### regrow, arm `sefer` (program total 56471906 Ir, 274218 ops, peak RSS 123039744 bytes)

| Function | Inclusive Ir | Share of program total | Calls | Ir per call |
|---|---:|---:|---:|---:|
| `Run::alloc` | 21909578 | 38.80% (21909578 / 56471906) | 137109 | 159.8 (21909578 / 137109) |
| `Run::free` | 17601899 | 31.17% (17601899 / 56471906) | 137109 | 128.4 (17601899 / 137109) |
| `a_alloc` | 14094365 | 24.96% (14094365 / 56471906) | 137109 | 102.8 (14094365 / 137109) |
| `a_dealloc` | 10883558 | 19.27% (10883558 / 56471906) | 137109 | 79.4 (10883558 / 137109) |
| `refill_magazine_miss` | 9470374 | 16.77% (9470374 / 56471906) | 8575 | 1104.4 (9470374 / 8575) |
| `refill_magazine_slow` | 9293536 | 16.46% (9293536 / 56471906) | 8293 | 1120.6 (9293536 / 8293) |
| `find_segment_with_free_impl` | 3113148 | 5.51% (3113148 / 56471906) | 6211 | 501.2 (3113148 / 6211) |
| `try_carve_batch` | 3414689 | 6.05% (3414689 / 56471906) | 5794 | 589.3 (3414689 / 5794) |
| `drain_large_sidecar_ingress_hot_bounded` | 440854 | 0.78% (440854 / 56471906) | 8318 | 53.0 (440854 / 8318) |
| `free_magazine_full_fast` | 4462158 | 7.90% (4462158 / 56471906) | 16469 | 270.9 (4462158 / 16469) |
| `flush_class_internal` | 3340171 | 5.91% (3340171 / 56471906) | 16179 | 206.5 (3340171 / 16179) |

### regrow, arm `mi` (program total 59579075 Ir, 274218 ops, peak RSS 116019200 bytes)

| Function | Inclusive Ir | Share of program total | Calls | Ir per call |
|---|---:|---:|---:|---:|
| `Run::alloc` | 31247348 | 52.45% (31247348 / 59579075) | 137109 | 227.9 (31247348 / 137109) |
| `Run::free` | 12479834 | 20.95% (12479834 / 59579075) | 137109 | 91.0 (12479834 / 137109) |
| `a_alloc` | 23432135 | 39.33% (23432135 / 59579075) | 137109 | 170.9 (23432135 / 137109) |
| `a_dealloc` | 5761493 | 9.67% (5761493 / 59579075) | 137109 | 42.0 (5761493 / 137109) |
| `mi_malloc_aligned` | 21923936 | 36.80% (21923936 / 59579075) | 137109 | 159.9 (21923936 / 137109) |
| `_mi_malloc_generic` | 13082017 | 21.96% (13082017 / 59579075) | 39588 | 330.5 (13082017 / 39588) |
| `mi_find_page` | 10385891 | 17.43% (10385891 / 59579075) | 39588 | 262.3 (10385891 / 39588) |
| `mi_page_extend_free` | 1538529 | 2.58% (1538529 / 59579075) | 20196 | 76.2 (1538529 / 20196) |
| `mi_free` | 4527525 | 7.60% (4527525 / 59579075) | 137110 | 33.0 (4527525 / 137110) |

<!-- P590-GENERATED-END -->

## Observations (measured, from the tables above)

1. `grow64`: Sefer executes 1.4350× mimalloc's program Ir and 1.9877× its allocator-layer Ir. Per call, `a_alloc` costs 113.2 Ir against 64.6 and `a_dealloc` 77.2 Ir against 31.2.
2. `grow64` refill:
   - Sefer refills its magazine 131,072 times (2,097,152 allocations / 16) at 1,271.7 Ir per refill. That is 166,683,925 of `a_alloc`'s 237,336,893 Ir.
   - Within a refill, `find_segment_with_free_impl` takes 695.8 Ir per call and `try_carve_batch` 355.4.
   - mimalloc's slow path `_mi_malloc_generic` runs 32,801 times at 796.5 Ir per call.
3. `grow64` free: `free_magazine_full_fast` runs 261,110 times at 269.4 Ir per call. That is 70,352,169 of `a_dealloc`'s 161,844,893 Ir.
4. `growmix`: Sefer executes 1.1206× mimalloc's program Ir and 1.1860× its allocator-layer Ir.
   - Free: the gap is on the free side. `a_dealloc` costs 162.4 Ir per call against 44.6, and the flush is far more expensive than in `grow64`: `flush_class_internal` takes 708.9 Ir per call (22,504 calls) against 193.5 in `grow64`.
   - Allocation: `a_alloc` is cheaper for Sefer (124.3 Ir per call against 197.2).
5. `regrow`: Sefer is below mimalloc in Ir: 0.9478× program and 0.8556× allocator layer.
6. The allocator-layer delta (Sefer − mi) is +198356468 Ir in `grow64`, +8209442 Ir in `growmix` and -4215705 Ir in `regrow`.

## Not established

- **Scale.** The profile is at scale 0.125, not the scale 1 used by the G1 timing judges. At this scale `grow64` fills about 128 MiB, about 32 Small segments, which is near the segment directory's materialisation threshold (`DIRECTORY_MATERIALIZE_THRESHOLD` = 32). That `find_segment_with_free_impl` therefore runs mostly as a linear scan here is a code-reading hypothesis, not a measured fact, and the per-call cost may differ at scale 1.
- **Time.** Ir does not establish time: cache behaviour and faults are not recorded.
- **Generality.** One run per arm on one host does not establish generality across hosts.
- **Causes.** The cause of the expensive `growmix` flush is not established.

## Reproduction and verification

```text
python -B -I docs/perf/p590_callgrind/p590_results_digest.py --selftest
python -B -I docs/perf/p590_callgrind/p590_results_digest.py --check-report docs/perf/P590_PRODUCTION_CALLGRIND_PROFILE_RESULTS.md
python -B -I docs/perf/p590_callgrind/p590_results_digest.py --print
python -B -I docs/perf/p590_callgrind/p590_results_digest.py --write
python -B -I docs/perf/p590_callgrind/p590_results_digest.py --pack <downloaded artifact directory>
```

`--selftest` checks:
- the parser, on a small fixed profile;
- that archive corruption, a changed member, a missing member, a machine path and an unsafe archive path are all rejected;
- that the archive is byte-for-byte reproducible from its own members.

`--pack` rebuilds the archive and manifest from the downloaded CI artifact (while GitHub keeps it).

Summary CSV: `docs/perf/P590_PRODUCTION_CALLGRIND_PROFILE_RESULTS_summary.csv`.
