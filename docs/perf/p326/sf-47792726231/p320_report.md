# P320 profiling slot — paired G1 judge, cpu-clock flamegraphs, Callgrind fallback

Derived only from the raw JSONL files and machine.txt plus the
supplied folded / perf-report artifacts (parsed here, not merely
linked). One child judge process per launch; the TIMED campaign is
the PLAIN build (no frame pointers), sha256
`94955c60370116c2e5fe5fbe1e8baddacff3ca291ce56a69f77161fe1bb3ffe2`; the PROFILED campaign is the FP
build (`RUSTFLAGS=-C force-frame-pointers=yes` + line tables),
sha256 `7d0f2e6d1b1aa0f77ef94455383eab6fb3b1d0f1a773b35fee294be2c6f13c33`, EVERY launch wrapped as
`perf record -F 1999 -e cpu-clock --call-graph fp` with its own
perf.data (16 per scenario x arm, then collapsed and SUMMED into
one folded file per cell before rendering).

HEAD `791b22a734b17d729251c36730e6a79fcc42d929`, rustc 1.100.1 (20ddd0171 2026-11-25), CPU: Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz (4 logical cores)
(host class: Intel, matched
case-insensitively), OS: Linux 7.0.0-1020-azure x86_64 GNU/Linux.
THP enabled (raw): always [madvise] never (active token `madvise` by the shared rule docs/perf/p318/thp_mode.py,
inlined in this reducer).

Schedule (both campaigns): 16 reps x 6 scenarios
x 2 paired arms = 192 records; scenario manifest order (grow64,
growmix, regrow, wild, phase, control grow1k) rotated by (rep-1)%6;
ABBA/BAAB arm order (odd reps sefer first, even reps mi first);
seed=1 scale=1; per-(rep, scenario) pair checksum equality enforced
in both campaigns.

TIMED campaign (plain build, bare judge — clean times, no profiler):

| scenario | arm | n | median ns/op | median ops | median maxrss KiB | median minflt | median majflt |
|---|---|---:|---:|---:|---:|---:|---:|
| grow64 | sefer | 16 | 23.363 | 3.35544e+07 | 1335102.0 | 36459.5 | 0 |
| grow64 | mi | 16 | 19.484 | 3.35544e+07 | 1189810.0 | 33427 | 0 |
| growmix | sefer | 16 | 157.117 | 2.92039e+06 | 1336176.0 | 9697.5 | 0 |
| growmix | mi | 16 | 139.834 | 2.92039e+06 | 1190256.0 | 6450 | 0 |
| regrow | sefer | 16 | 136.789 | 2.19153e+06 | 676704.0 | 8567 | 0 |
| regrow | mi | 16 | 120.965 | 2.19153e+06 | 602782.0 | 6154 | 0 |
| wild | sefer | 16 | 22.250 | 8.57346e+06 | 121914.0 | 9082 | 0 |
| wild | mi | 16 | 23.880 | 8.57346e+06 | 430848.0 | 739 | 0 |
| phase | sefer | 16 | 18.757 | 3.66267e+07 | 321358.0 | 7028 | 0 |
| phase | mi | 16 | 18.143 | 3.66267e+07 | 559832.0 | 806 | 0 |
| grow1k | sefer | 16 | 138.870 | 2.09715e+06 | 1146044.0 | 4396.5 | 0 |
| grow1k | mi | 16 | 134.987 | 2.09715e+06 | 1066922.0 | 2707 | 0 |

Paired TIMED ratio sefer/mi of ns/op: per-rep log ratios,
geometric mean with a 95% two-sided Student-t interval (df 15):

| scenario | gm ratio [95% CI] |
|---|---|
| grow64 | 1.1991 [1.1931; 1.2050] (n=16, df=15, t=2.131) |
| growmix | 1.1255 [1.1196; 1.1315] (n=16, df=15, t=2.131) |
| regrow | 1.1359 [1.1261; 1.1458] (n=16, df=15, t=2.131) |
| wild | 0.9313 [0.9244; 0.9382] (n=16, df=15, t=2.131) |
| phase | 1.0344 [1.0264; 1.0424] (n=16, df=15, t=2.131) |
| grow1k (control) | 1.0316 [1.0257; 1.0375] (n=16, df=15, t=2.131) |

PROFILED campaign (FP build under cpu-clock sampling —
these times INCLUDE the profiler overhead and are NOT
comparable with the TIMED table; they exist so every one of
the 16 per-cell launches carries its own perf.data whose
stacks are folded into the per-cell tables below):

| scenario | arm | median ns/op UNDER SAMPLING |
|---|---|---:|
| grow64 | sefer | 24.910 |
| grow64 | mi | 20.553 |
| growmix | sefer | 161.877 |
| growmix | mi | 144.593 |
| regrow | sefer | 141.715 |
| regrow | mi | 128.166 |
| wild | sefer | 23.093 |
| wild | mi | 24.524 |
| phase | sefer | 19.308 |
| phase | mi | 18.671 |
| grow1k | sefer | 143.471 |
| grow1k | mi | 143.515 |

Sampling:

- available: the workflow verified software cpu-clock recording (`perf list sw` and `perf stat -e cpu-clock` outputs are advisory evidence; the probe record is DEFINITIVE, and a failed sysctl counts as perf unavailable) with `perf_event_paranoid=-1` / `kptr_restrict=0` applied and saved) before profiling; flamegraphs and normalized diff graphs come from the installed Inferno commands (collapse-perf / fold / diff-folded / flamegraph), Callgrind ran on the PLAIN no-FP build with `--dump-instr=yes --cache-sim=yes --LL=33554432,16,64` at scale 0.25.

Per-cell profiles (folded = aggregate of that cell's 16
launches; symbol self time = leaf-frame count):

### grow64
#### grow64/sefer
- 26959 samples over 1367 leaf symbols; unknown FRAME OCCURRENCES 56 of 641059 frames (0.01% frame share); unknown-LEAF samples 2 of 26959 samples (0.01% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 66.59%, kernel 33.41%; samples whose stack crosses the page-fault path: 8343 (30.95%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 6179 | 22.92% | 0.00% | 68.60% |
| 2 | `<g1_wild_judge::enabled::Run>::free+0x21` | 2679 | 9.94% | 14.92% | 0.00% |
| 3 | `<g1_wild_judge::enabled::Run>::alloc+0xc` | 1425 | 5.29% | 7.94% | 0.00% |
| 4 | `<g1_wild_judge::enabled::Run>::alloc+0x8` | 840 | 3.12% | 4.68% | 0.00% |
| 5 | `atomic_or<u64, u64>+0x270` | 663 | 2.46% | 3.69% | 0.00% |
| 6 | `kind_at+0x50f` | 438 | 1.62% | 2.44% | 0.00% |
| 7 | `g1_wild_judge::enabled::a_alloc+0xb5` | 419 | 1.55% | 2.33% | 0.00% |
| 8 | `do_user_addr_fault+0xc8` | 399 | 1.48% | 0.00% | 4.43% |
| 9 | `g1_wild_judge::enabled::a_dealloc+0xc0` | 369 | 1.37% | 2.06% | 0.00% |
| 10 | `dealloc_fast+0x73` | 352 | 1.31% | 1.96% | 0.00% |
| 11 | `g1_wild_judge::enabled::a_alloc+0x0` | 321 | 1.19% | 1.79% | 0.00% |
| 12 | `dealloc_fast+0xba` | 315 | 1.17% | 1.75% | 0.00% |
| 13 | `linear_scan+0x524` | 285 | 1.06% | 1.59% | 0.00% |
| 14 | `<g1_wild_judge::enabled::Run>::free+0x28` | 272 | 1.01% | 1.52% | 0.00% |
| 15 | `write<u8>+0x11c` | 270 | 1.00% | 1.50% | 0.00% |
| 16 | `_raw_spin_unlock_irqrestore+0x21` | 256 | 0.95% | 0.00% | 2.84% |
| 17 | `alloc_with_class+0x95` | 250 | 0.93% | 1.39% | 0.00% |
| 18 | `g1_wild_judge::enabled::a_dealloc+0x0` | 203 | 0.75% | 1.13% | 0.00% |
| 19 | `write<*mut u8>+0x2690` | 185 | 0.69% | 1.03% | 0.00% |
| 20 | `<g1_wild_judge::enabled::Run>::free+0xd` | 181 | 0.67% | 1.01% | 0.00% |
| 21 | `<g1_wild_judge::enabled::Run>::alloc+0x0` | 176 | 0.65% | 0.98% | 0.00% |
| 22 | `g1_wild_judge::enabled::a_alloc+0x14` | 169 | 0.63% | 0.94% | 0.00% |
| 23 | `<g1_wild_judge::enabled::Run>::free+0x0` | 167 | 0.62% | 0.93% | 0.00% |
| 24 | `as_mut<g1_wild_judge::enabled::metrics::SegModel>+0x9f` | 165 | 0.61% | 0.92% | 0.00% |
| 25 | `alloc_with_class+0xad` | 164 | 0.61% | 0.91% | 0.00% |

Parsed `perf report` top rows (85 rows parsed, dso/symbol as reported):
- 22.73% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                                                                                            -      -`
- 15.97% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                                                                                                         -      -`
- 13.93% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                                                                                          -      -`
- 8.39% `fp` `[.] g1_wild_judge::enabled::a_dealloc                                                                                                                                            -      -`
- 8.22% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                                                                                              -      -`
- 5.07% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl                                                                          -      -`
- 3.38% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch                                                                                      -      -`
- 3.09% `fp` `[.] g1_wild_judge::enabled::run_main                                                                                                                                             -      -`
- 2.51% `fp` `[.] <sefer_segment::segment::remote_bitmap::sidecar_bitmap::leaf_classes::ClassLeaves>::promote                                                                                  -      -`
- 1.52% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal                                                                                 -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 1: 655 instruction lines, top instruction 60.670 %
  - slot 2: 123 instruction lines, top instruction 28.470 %
  - slot 4: 99 instruction lines, top instruction 16.310 %
  - slot 7: 77 instruction lines, top instruction 20.140 %
  - slot 3: missing (perf annotate produced nothing for 'dealloc_fast' on grow64-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow64-sefer.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'alloc_with_class' on grow64-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow64-sefer.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'atomic_or<u64, u64>' on grow64-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow64-sefer.16.perf.data data has no samples!)
  - slot 8: missing (perf annotate produced nothing for 'kind_at' on grow64-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow64-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `g1_wild_judge::enabled::a_dealloc`, 76 instructions disassembled
  - slot 8: symbol `None`, 0 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 226492416, 54 positions, hottest position Ir 4194304 at ('58400', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 188743680, 45 positions, hottest position Ir 4194304 at ('109475', '0')
  - slot 3: fn `g1_wild_judge::enabled::a_dealloc` in `???`: self Ir 178783927, 53 positions, hottest position Ir 4194304 at ('99515', '0')
  - slot 4: fn `g1_wild_judge::enabled::a_alloc` in `???`: self Ir 136839176, 45 positions, hottest position Ir 4194304 at ('65990', '0')
  - slot 5: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl` in `???`: self Ir 102312213, 198 positions, hottest position Ir 2013103 at ('104772', '0')
  - slot 6: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal` in `???`: self Ir 100070298, 138 positions, hottest position Ir 4194304 at ('107094', '0')
  - slot 7: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch` in `???`: self Ir 87886360, 282 positions, hottest position Ir 1048576 at ('70671', '0')
  - slot 8: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 79697206, 894 positions, hottest position Ir 4194304 at ('84471', '0')

#### grow64/mi
- 22220 samples over 881 leaf symbols; unknown FRAME OCCURRENCES 127 of 525197 frames (0.02% frame share); unknown-LEAF samples 36 of 22220 samples (0.16% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 64.44%, kernel 35.56%; samples whose stack crosses the page-fault path: 7569 (34.06%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 5638 | 25.37% | 0.00% | 71.36% |
| 2 | `<g1_wild_judge::enabled::Run>::free+0x21` | 2829 | 12.73% | 19.76% | 0.00% |
| 3 | `g1_wild_judge::enabled::a_alloc+0x0` | 858 | 3.86% | 5.99% | 0.00% |
| 4 | `mi_theap_malloc_zero_aligned_at+0x34` | 560 | 2.52% | 3.91% | 0.00% |
| 5 | `g1_wild_judge::enabled::a_alloc+0x4` | 431 | 1.94% | 3.01% | 0.00% |
| 6 | `do_user_addr_fault+0xc8` | 414 | 1.86% | 0.00% | 5.24% |
| 7 | `mi_free_ex+0x31` | 401 | 1.80% | 2.80% | 0.00% |
| 8 | `mi_page_malloc_zero+0x10` | 332 | 1.49% | 2.32% | 0.00% |
| 9 | `mi_page_malloc_zero+0x15` | 313 | 1.41% | 2.19% | 0.00% |
| 10 | `<g1_wild_judge::enabled::Run>::free+0x28` | 306 | 1.38% | 2.14% | 0.00% |
| 11 | `<g1_wild_judge::enabled::Run>::alloc+0x0` | 233 | 1.05% | 1.63% | 0.00% |
| 12 | `write<*mut u8>+0x2690` | 228 | 1.03% | 1.59% | 0.00% |
| 13 | `_raw_spin_unlock_irqrestore+0x21` | 213 | 0.96% | 0.00% | 2.70% |
| 14 | `<g1_wild_judge::enabled::Run>::alloc+0xd` | 202 | 0.91% | 1.41% | 0.00% |
| 15 | `as_mut<g1_wild_judge::enabled::metrics::SegModel>+0x9f` | 188 | 0.85% | 1.31% | 0.00% |
| 16 | `mi_page_malloc_zero+0x19` | 188 | 0.85% | 1.31% | 0.00% |
| 17 | `dealloc+0xc1` | 179 | 0.81% | 1.25% | 0.00% |
| 18 | `<g1_wild_judge::enabled::Run>::free+0x0` | 177 | 0.80% | 1.24% | 0.00% |
| 19 | `mi_page_flags_set+0x6c` | 175 | 0.79% | 1.22% | 0.00% |
| 20 | `g1_wild_judge::enabled::a_dealloc+0x0` | 170 | 0.77% | 1.19% | 0.00% |
| 21 | `<g1_wild_judge::enabled::Run>::alloc+0x5f` | 169 | 0.76% | 1.18% | 0.00% |
| 22 | `_mi_page_map_index+0x11` | 163 | 0.73% | 1.14% | 0.00% |
| 23 | `2], std::time::Instant, g1_wild_judge::enabled::{impl#1}::alloc::{closure_env#0}>+0x2e` | 157 | 0.71% | 1.10% | 0.00% |
| 24 | `mi_free_block_local+0x43` | 156 | 0.70% | 1.09% | 0.00% |
| 25 | `<g1_wild_judge::enabled::Run>::free+0xd` | 148 | 0.67% | 1.03% | 0.00% |

Parsed `perf report` top rows (69 rows parsed, dso/symbol as reported):
- 26.40% `[kernel.kallsyms]` `[k] kernel_init_pages                          -      -`
- 19.29% `fp` `[.] <g1_wild_judge::enabled::Run>::free        -      -`
- 10.37% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc       -      -`
- 8.48% `fp` `[.] g1_wild_judge::enabled::a_alloc            -      -`
- 5.80% `fp` `[.] mi_free                                    -      -`
- 4.71% `fp` `[.] _mi_page_malloc_zero                       -      -`
- 4.71% `fp` `[.] g1_wild_judge::enabled::run_main           -      -`
- 4.64% `fp` `[.] mi_theap_malloc_aligned                    -      -`
- 1.96% `fp` `[.] g1_wild_judge::enabled::a_dealloc          -      -`
- 1.74% `[kernel.kallsyms]` `[k] do_user_addr_fault                         -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 3/8 present, 5 missing.
  - slot 1: 655 instruction lines, top instruction 68.050 %
  - slot 2: 123 instruction lines, top instruction 10.490 %
  - slot 3: 99 instruction lines, top instruction 52.140 %
  - slot 4: missing (perf annotate produced nothing for 'mi_page_malloc_zero' on grow64-mi (inlined or munged name): The target/p320-slot/perf/runs/grow64-mi.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'mi_theap_malloc_zero_aligned_at' on grow64-mi (inlined or munged name): The target/p320-slot/perf/runs/grow64-mi.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'mi_free_ex' on grow64-mi (inlined or munged name): The target/p320-slot/perf/runs/grow64-mi.16.perf.data data has no samples!)
  - slot 7: missing (perf annotate produced nothing for 'grow_fixed' on grow64-mi (inlined or munged name): The target/p320-slot/perf/runs/grow64-mi.16.perf.data data has no samples!)
  - slot 8: missing (perf annotate produced nothing for ' 2]>' on grow64-mi (inlined or munged name): The target/p320-slot/perf/runs/grow64-mi.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 3: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `None`, 0 instructions disassembled
  - slot 8: symbol `None`, 0 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 226492416, 54 positions, hottest position Ir 4194304 at ('47992', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 188743680, 45 positions, hottest position Ir 4194304 at ('91423', '0')
  - slot 3: fn `mi_theap_malloc_aligned` in `???`: self Ir 87949182, 25 positions, hottest position Ir 4194304 at ('48231', '0')
  - slot 4: fn `mi_free` in `???`: self Ir 83939372, 40 positions, hottest position Ir 4194305 at ('84587', '0')
  - slot 5: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 79697212, 889 positions, hottest position Ir 4194304 at ('59451', '0')
  - slot 6: fn `_mi_page_malloc_zero` in `???`: self Ir 46137344, 11 positions, hottest position Ir 4194304 at ('90113', '0')
  - slot 7: fn `g1_wild_judge::enabled::a_alloc` in `???`: self Ir 37748736, 9 positions, hottest position Ir 4194304 at ('54109', '0')
  - slot 8: fn `g1_wild_judge::enabled::a_dealloc` in `???`: self Ir 29360128, 7 positions, hottest position Ir 4194304 at ('80195', '0')

### growmix
#### growmix/sefer
- 15507 samples over 956 leaf symbols; unknown FRAME OCCURRENCES 373 of 419703 frames (0.09% frame share); unknown-LEAF samples 3 of 15507 samples (0.02% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 48.26%, kernel 51.74%; samples whose stack crosses the page-fault path: 7605 (49.04%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 6663 | 42.97% | 0.00% | 83.05% |
| 2 | `<g1_wild_judge::enabled::Run>::free+0x21` | 2821 | 18.19% | 37.69% | 0.00% |
| 3 | `flush_run+0x207` | 530 | 3.42% | 7.08% | 0.00% |
| 4 | `copy<(*mut u8, usize)>+0x1f44` | 445 | 2.87% | 5.95% | 0.00% |
| 5 | `<g1_wild_judge::enabled::Run>::alloc+0x19b` | 319 | 2.06% | 4.26% | 0.00% |
| 6 | `write<u8>+0x12a` | 168 | 1.08% | 2.24% | 0.00% |
| 7 | `checked_sub+0x2c2` | 164 | 1.06% | 2.19% | 0.00% |
| 8 | `do_user_addr_fault+0xc8` | 141 | 0.91% | 0.00% | 1.76% |
| 9 | `atomic_or<u64, u64>+0x270` | 131 | 0.84% | 1.75% | 0.00% |
| 10 | `__rmqueue_pcplist+0x110` | 107 | 0.69% | 0.00% | 1.33% |
| 11 | `kernel_init_pages+0x3c` | 105 | 0.68% | 0.00% | 1.31% |
| 12 | `alloc_with_class+0x95` | 86 | 0.55% | 1.15% | 0.00% |
| 13 | `kind_at+0x50f` | 76 | 0.49% | 1.02% | 0.00% |
| 14 | `lane_second_accept+0xa0` | 75 | 0.48% | 1.00% | 0.00% |
| 15 | `_raw_spin_unlock_irqrestore+0x21` | 74 | 0.48% | 0.00% | 0.92% |
| 16 | `kernel_init_pages+0x26` | 53 | 0.34% | 0.00% | 0.66% |
| 17 | `g1_wild_judge::enabled::a_alloc+0xb5` | 50 | 0.32% | 0.67% | 0.00% |
| 18 | `free_tail_page_prepare+0x9f` | 42 | 0.27% | 0.00% | 0.52% |
| 19 | `<g1_wild_judge::enabled::Run>::alloc+0x194` | 41 | 0.26% | 0.55% | 0.00% |
| 20 | `write<u8>+0x11c` | 39 | 0.25% | 0.52% | 0.00% |
| 21 | `runtime+0x10f` | 37 | 0.24% | 0.49% | 0.00% |
| 22 | `exp@@GLIBC_2.29+0xa8` | 36 | 0.23% | 0.48% | 0.00% |
| 23 | `get_mem_cgroup_from_mm+0x71` | 36 | 0.23% | 0.00% | 0.45% |
| 24 | `exp@@GLIBC_2.29+0x63` | 35 | 0.23% | 0.47% | 0.00% |
| 25 | `next_cut+0x2aa` | 35 | 0.23% | 0.47% | 0.00% |

Parsed `perf report` top rows (69 rows parsed, dso/symbol as reported):
- 42.55% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                                  -      -`
- 18.53% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                                -      -`
- 6.31% `fp` `[.] g1_wild_judge::enabled::run_main                                                                                   -      -`
- 6.00% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                                               -      -`
- 5.38% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal                       -      -`
- 2.38% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                                    -      -`
- 1.35% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl                -      -`
- 1.24% `libm.so.6` `[.] exp@@GLIBC_2.29                                                                                                    -      -`
- 1.14% `[kernel.kallsyms]` `[k] do_user_addr_fault                                                                                                 -      -`
- 1.14% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch                            -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 3/8 present, 5 missing.
  - slot 1: 655 instruction lines, top instruction 94.970 %
  - slot 3: 123 instruction lines, top instruction 46.550 %
  - slot 5: 100 instruction lines, top instruction 41.670 %
  - slot 2: missing (perf annotate produced nothing for 'flush_run' on growmix-sefer (inlined or munged name): The target/p320-slot/perf/runs/growmix-sefer.16.perf.data data has no samples!)
  - slot 4: missing (perf annotate produced nothing for 'copy<(*mut u8, usize)>' on growmix-sefer (inlined or munged name): The target/p320-slot/perf/runs/growmix-sefer.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'write<u8>' on growmix-sefer (inlined or munged name): The target/p320-slot/perf/runs/growmix-sefer.16.perf.data data has no samples!)
  - slot 7: missing (perf annotate produced nothing for 'alloc_with_class' on growmix-sefer (inlined or munged name): The target/p320-slot/perf/runs/growmix-sefer.16.perf.data data has no samples!)
  - slot 8: missing (perf annotate produced nothing for 'log_size' on growmix-sefer (inlined or munged name): The target/p320-slot/perf/runs/growmix-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `None`, 0 instructions disassembled
  - slot 8: symbol `None`, 0 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal` in `???`: self Ir 34518521, 171 positions, hottest position Ir 681762 at ('74581', '0')
  - slot 2: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 32908829, 918 positions, hottest position Ir 365505 at ('50696', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 19737270, 54 positions, hottest position Ir 365505 at ('78072', '0')
  - slot 4: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 16447725, 45 positions, hottest position Ir 365505 at ('93302', '0')
  - slot 5: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 12792675, 35 positions, hottest position Ir 365505 at ('120923', '15')
  - slot 6: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch` in `???`: self Ir 12129536, 409 positions, hottest position Ir 88912 at ('92456', '0')
  - slot 7: fn `g1_wild_judge::enabled::a_alloc` in `???`: self Ir 11924555, 45 positions, hottest position Ir 365505 at ('87315', '0')
  - slot 8: fn `sefer_registry::registry::heap_core::free::dealloc_fast::lane_bank_chance` in `???`: self Ir 10646548, 54 positions, hottest position Ir 215062 at ('99547', '0')

#### growmix/mi
- 13684 samples over 803 leaf symbols; unknown FRAME OCCURRENCES 130 of 376269 frames (0.03% frame share); unknown-LEAF samples 33 of 13684 samples (0.24% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 50.70%, kernel 49.30%; samples whose stack crosses the page-fault path: 6582 (48.10%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 5934 | 43.36% | 0.00% | 87.96% |
| 2 | `<g1_wild_judge::enabled::Run>::free+0x21` | 2107 | 15.40% | 30.37% | 0.00% |
| 3 | `copy<(*mut u8, usize)>+0x1f44` | 455 | 3.33% | 6.56% | 0.00% |
| 4 | `g1_wild_judge::enabled::a_alloc+0x4` | 268 | 1.96% | 3.86% | 0.00% |
| 5 | `mi_page_malloc_zero+0x10` | 202 | 1.48% | 2.91% | 0.00% |
| 6 | `<g1_wild_judge::enabled::Run>::alloc+0x4` | 100 | 0.73% | 1.44% | 0.00% |
| 7 | `kernel_init_pages+0x3c` | 99 | 0.72% | 0.00% | 1.47% |
| 8 | `mi_find_page+0x4` | 98 | 0.72% | 1.41% | 0.00% |
| 9 | `<g1_wild_judge::enabled::Run>::alloc+0x1a3` | 96 | 0.70% | 1.38% | 0.00% |
| 10 | `<g1_wild_judge::enabled::Run>::alloc+0x0` | 94 | 0.69% | 1.35% | 0.00% |
| 11 | `do_user_addr_fault+0xc8` | 80 | 0.58% | 0.00% | 1.19% |
| 12 | `_mi_page_free_collect+0x0` | 71 | 0.52% | 1.02% | 0.00% |
| 13 | `mi_page_queue_find_free_ex+0x55d` | 62 | 0.45% | 0.89% | 0.00% |
| 14 | `_mi_page_free_collect+0x4` | 52 | 0.38% | 0.75% | 0.00% |
| 15 | `mi_theap_malloc_zero_aligned_at+0x34` | 50 | 0.37% | 0.72% | 0.00% |
| 16 | `log_size+0x1157` | 49 | 0.36% | 0.71% | 0.00% |
| 17 | `exp@@GLIBC_2.29+0x72` | 47 | 0.34% | 0.68% | 0.00% |
| 18 | `<g1_wild_judge::enabled::Run>::alloc+0x1` | 44 | 0.32% | 0.63% | 0.00% |
| 19 | `exp@@GLIBC_2.29+0x63` | 44 | 0.32% | 0.63% | 0.00% |
| 20 | `g1_wild_judge::enabled::a_alloc+0x6` | 44 | 0.32% | 0.63% | 0.00% |
| 21 | `kernel_init_pages+0x26` | 44 | 0.32% | 0.00% | 0.65% |
| 22 | `log_size+0x113d` | 44 | 0.32% | 0.63% | 0.00% |
| 23 | `mi_page_queue_find_free_ex+0xe8` | 44 | 0.32% | 0.63% | 0.00% |
| 24 | `_raw_spin_unlock_irqrestore+0x21` | 43 | 0.31% | 0.00% | 0.64% |
| 25 | `mi_page_queue_find_free_ex+0x59` | 43 | 0.31% | 0.62% | 0.00% |

Parsed `perf report` top rows (60 rows parsed, dso/symbol as reported):
- 45.13% `[kernel.kallsyms]` `[k] kernel_init_pages                          -      -`
- 16.36% `fp` `[.] <g1_wild_judge::enabled::Run>::free        -      -`
- 7.66% `fp` `[.] g1_wild_judge::enabled::run_main           -      -`
- 4.52% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc       -      -`
- 4.06% `fp` `[.] g1_wild_judge::enabled::a_alloc            -      -`
- 2.44% `fp` `[.] mi_page_queue_find_free_ex                 -      -`
- 1.51% `fp` `[.] _mi_page_malloc_zero                       -      -`
- 1.51% `fp` `[.] mi_find_page                               -      -`
- 1.51% `fp` `[.] mi_theap_malloc_aligned                    -      -`
- 1.51% `libm.so.6` `[.] exp@@GLIBC_2.29                            -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 5/8 present, 3 missing.
  - slot 1: 655 instruction lines, top instruction 95.740 %
  - slot 2: 123 instruction lines, top instruction 17.950 %
  - slot 4: 99 instruction lines, top instruction 68.570 %
  - slot 5: 100 instruction lines, top instruction 23.080 %
  - slot 6: 358 instruction lines, top instruction 19.050 %
  - slot 3: missing (perf annotate produced nothing for 'copy<(*mut u8, usize)>' on growmix-mi (inlined or munged name): The target/p320-slot/perf/runs/growmix-mi.16.perf.data data has no samples!)
  - slot 7: missing (perf annotate produced nothing for 'mi_page_malloc_zero' on growmix-mi (inlined or munged name): The target/p320-slot/perf/runs/growmix-mi.16.perf.data data has no samples!)
  - slot 8: missing (perf annotate produced nothing for 'log_size' on growmix-mi (inlined or munged name): The target/p320-slot/perf/runs/growmix-mi.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `mi_page_queue_find_free_ex`, 358 instructions disassembled
  - slot 7: symbol `None`, 0 instructions disassembled
  - slot 8: symbol `None`, 0 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 32908835, 913 positions, hottest position Ir 365505 at ('98791', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 19737270, 54 positions, hottest position Ir 365505 at ('73571', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 16447725, 45 positions, hottest position Ir 365505 at ('76692', '0')
  - slot 4: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 12792675, 35 positions, hottest position Ir 365505 at ('107502', '15')
  - slot 5: fn `mi_page_queue_find_free_ex` in `???`: self Ir 11114322, 123 positions, hottest position Ir 253143 at ('85707', '0')
  - slot 6: fn `mi_free` in `???`: self Ir 7368126, 40 positions, hottest position Ir 365506 at ('71116', '0')
  - slot 7: fn `mi_theap_malloc_aligned` in `???`: self Ir 6721695, 25 positions, hottest position Ir 365505 at ('73810', '0')
  - slot 8: fn `_mi_malloc_generic` in `???`: self Ir 5509995, 69 positions, hottest position Ir 110168 at ('57652', '0')

### regrow
#### regrow/sefer
- 10065 samples over 777 leaf symbols; unknown FRAME OCCURRENCES 59 of 258866 frames (0.02% frame share); unknown-LEAF samples 1 of 10065 samples (0.01% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 57.18%, kernel 42.82%; samples whose stack crosses the page-fault path: 4082 (40.56%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 3448 | 34.26% | 0.00% | 80.00% |
| 2 | `<g1_wild_judge::enabled::Run>::free+0x21` | 1989 | 19.76% | 34.56% | 0.00% |
| 3 | `runtime+0xeb` | 1448 | 14.39% | 25.16% | 0.00% |
| 4 | `write<u8>+0x12a` | 355 | 3.53% | 6.17% | 0.00% |
| 5 | `<g1_wild_judge::enabled::Run>::alloc+0x19b` | 164 | 1.63% | 2.85% | 0.00% |
| 6 | `do_user_addr_fault+0xc8` | 113 | 1.12% | 0.00% | 2.62% |
| 7 | `atomic_or<u64, u64>+0x270` | 63 | 0.63% | 1.09% | 0.00% |
| 8 | `<g1_wild_judge::enabled::Run>::alloc+0x1a3` | 60 | 0.60% | 1.04% | 0.00% |
| 9 | `alloc_with_class+0x95` | 57 | 0.57% | 0.99% | 0.00% |
| 10 | `_raw_spin_unlock_irqrestore+0x21` | 55 | 0.55% | 0.00% | 1.28% |
| 11 | `kernel_init_pages+0x3c` | 49 | 0.49% | 0.00% | 1.14% |
| 12 | `g1_wild_judge::enabled::a_alloc+0xb5` | 44 | 0.44% | 0.76% | 0.00% |
| 13 | `<sefer_registry::registry::heap_core::core::HeapCore>::refill_magazine_slow::{closure#0}+0x1` | 40 | 0.40% | 0.70% | 0.00% |
| 14 | `get_mem_cgroup_from_mm+0x71` | 40 | 0.40% | 0.00% | 0.93% |
| 15 | `exp@@GLIBC_2.29+0xbf` | 36 | 0.36% | 0.63% | 0.00% |
| 16 | `write<u8>+0x11c` | 33 | 0.33% | 0.57% | 0.00% |
| 17 | `runtime+0x10f` | 30 | 0.30% | 0.52% | 0.00% |
| 18 | `kind_at+0x50f` | 29 | 0.29% | 0.50% | 0.00% |
| 19 | `pte_offset_map_lock+0x12` | 28 | 0.28% | 0.00% | 0.65% |
| 20 | `<g1_wild_judge::enabled::Run>::alloc+0x194` | 27 | 0.27% | 0.47% | 0.00% |
| 21 | `__rmqueue_pcplist+0x110` | 25 | 0.25% | 0.00% | 0.58% |
| 22 | `__rmqueue_pcplist+0x67` | 25 | 0.25% | 0.00% | 0.58% |
| 23 | `g1_wild_judge::enabled::a_alloc+0x0` | 25 | 0.25% | 0.43% | 0.00% |
| 24 | `g1_wild_judge::enabled::a_dealloc+0x0` | 25 | 0.25% | 0.43% | 0.00% |
| 25 | `exp@@GLIBC_2.29+0x82` | 23 | 0.23% | 0.40% | 0.00% |

Parsed `perf report` top rows (51 rows parsed, dso/symbol as reported):
- 36.99% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                                  -      -`
- 21.00% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                                -      -`
- 15.52% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_drain_freelist_batch                   -      -`
- 7.21% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                                               -      -`
- 2.51% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                                    -      -`
- 1.41% `[kernel.kallsyms]` `[k] _raw_spin_unlock_irqrestore                                                                                        -      -`
- 1.25% `fp` `[.] <sefer_registry::registry::heap_core::core::HeapCore>::refill_magazine_slow::{closure#0}                           -      -`
- 1.25% `fp` `[.] g1_wild_judge::enabled::run_main                                                                                   -      -`
- 0.94% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl                -      -`
- 0.94% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch                            -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 1: 655 instruction lines, top instruction 94.780 %
  - slot 4: 123 instruction lines, top instruction 60.870 %
  - slot 5: 100 instruction lines, top instruction 16.670 %
  - slot 8: 99 instruction lines, top instruction 31.250 %
  - slot 2: missing (perf annotate produced nothing for 'runtime' on regrow-sefer (inlined or munged name): The target/p320-slot/perf/runs/regrow-sefer.16.perf.data data has no samples!)
  - slot 3: missing (perf annotate produced nothing for 'write<u8>' on regrow-sefer (inlined or munged name): The target/p320-slot/perf/runs/regrow-sefer.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'alloc_with_class' on regrow-sefer (inlined or munged name): The target/p320-slot/perf/runs/regrow-sefer.16.perf.data data has no samples!)
  - slot 7: missing (perf annotate produced nothing for 'log_size' on regrow-sefer (inlined or munged name): The target/p320-slot/perf/runs/regrow-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `None`, 0 instructions disassembled
  - slot 8: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 19039603, 1021 positions, hottest position Ir 182510 at ('76829', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 14826402, 54 positions, hottest position Ir 274563 at ('93722', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 12355335, 45 positions, hottest position Ir 274563 at ('57725', '0')
  - slot 4: fn `g1_wild_judge::enabled::a_dealloc` in `???`: self Ir 10288070, 53 positions, hottest position Ir 274563 at ('114324', '0')
  - slot 5: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 9609705, 35 positions, hottest position Ir 274563 at ('124750', '15')
  - slot 6: fn `g1_wild_judge::enabled::a_alloc` in `???`: self Ir 8957591, 45 positions, hottest position Ir 274563 at ('102375', '0')
  - slot 7: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal` in `???`: self Ir 6780541, 171 positions, hottest position Ir 273804 at ('115450', '0')
  - slot 8: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl` in `???`: self Ir 6727250, 239 positions, hottest position Ir 146889 at ('63413', '0')

#### regrow/mi
- 9059 samples over 695 leaf symbols; unknown FRAME OCCURRENCES 75 of 226322 frames (0.03% frame share); unknown-LEAF samples 23 of 9059 samples (0.25% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 60.37%, kernel 39.63%; samples whose stack crosses the page-fault path: 3476 (38.37%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 2997 | 33.08% | 0.00% | 83.48% |
| 2 | `<g1_wild_judge::enabled::Run>::free+0x21` | 1633 | 18.03% | 29.86% | 0.00% |
| 3 | `mi_page_malloc_zero+0x10` | 1176 | 12.98% | 21.50% | 0.00% |
| 4 | `g1_wild_judge::enabled::a_alloc+0x6` | 189 | 2.09% | 3.46% | 0.00% |
| 5 | `mi_find_page+0x4` | 86 | 0.95% | 1.57% | 0.00% |
| 6 | `do_user_addr_fault+0xc8` | 74 | 0.82% | 0.00% | 2.06% |
| 7 | `mi_theap_page_collect+0x8e` | 62 | 0.68% | 1.13% | 0.00% |
| 8 | `<g1_wild_judge::enabled::Run>::alloc+0x8` | 53 | 0.59% | 0.97% | 0.00% |
| 9 | `kernel_init_pages+0x3c` | 52 | 0.57% | 0.00% | 1.45% |
| 10 | `_mi_page_free_collect+0x0` | 46 | 0.51% | 0.84% | 0.00% |
| 11 | `mi_theap_malloc_zero_aligned_at+0x34` | 42 | 0.46% | 0.77% | 0.00% |
| 12 | `<g1_wild_judge::enabled::Run>::alloc+0x0` | 41 | 0.45% | 0.75% | 0.00% |
| 13 | `_raw_spin_unlock_irqrestore+0x21` | 38 | 0.42% | 0.00% | 1.06% |
| 14 | `mi_page_queue_find_free_ex+0x55d` | 31 | 0.34% | 0.57% | 0.00% |
| 15 | `<g1_wild_judge::enabled::Run>::alloc+0x1a3` | 28 | 0.31% | 0.51% | 0.00% |
| 16 | `exp@@GLIBC_2.29+0x0` | 28 | 0.31% | 0.51% | 0.00% |
| 17 | `__rmqueue_pcplist+0x110` | 27 | 0.30% | 0.00% | 0.75% |
| 18 | `mi_page_queue_find_free_ex+0x59` | 26 | 0.29% | 0.48% | 0.00% |
| 19 | `<g1_wild_judge::enabled::Run>::alloc+0x21` | 24 | 0.26% | 0.44% | 0.00% |
| 20 | `<g1_wild_judge::enabled::Run>::free+0x28` | 23 | 0.25% | 0.42% | 0.00% |
| 21 | `[unknown]` | 23 | 0.25% | 0.42% | 0.00% |
| 22 | `_mi_malloc_generic+0x0` | 23 | 0.25% | 0.42% | 0.00% |
| 23 | `g1_wild_judge::enabled::a_alloc+0x4` | 23 | 0.25% | 0.42% | 0.00% |
| 24 | `mi_page_queue_find_free_ex+0xe8` | 23 | 0.25% | 0.42% | 0.00% |
| 25 | `mi_page_set_in_full+0x76` | 23 | 0.25% | 0.42% | 0.00% |

Parsed `perf report` top rows (55 rows parsed, dso/symbol as reported):
- 32.92% `[kernel.kallsyms]` `[k] kernel_init_pages                          -      -`
- 19.93% `fp` `[.] <g1_wild_judge::enabled::Run>::free        -      -`
- 13.52% `fp` `[.] _mi_page_malloc_zero                       -      -`
- 4.09% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc       -      -`
- 2.85% `libm.so.6` `[.] exp@@GLIBC_2.29                            -      -`
- 2.67% `fp` `[.] g1_wild_judge::enabled::run_main           -      -`
- 2.31% `fp` `[.] mi_theap_malloc_aligned                    -      -`
- 2.14% `fp` `[.] g1_wild_judge::enabled::a_alloc            -      -`
- 1.96% `fp` `[.] mi_find_page                               -      -`
- 1.42% `fp` `[.] _mi_malloc_generic                         -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 6/8 present, 2 missing.
  - slot 1: 655 instruction lines, top instruction 93.750 %
  - slot 3: 123 instruction lines, top instruction 34.780 %
  - slot 4: 99 instruction lines, top instruction 91.670 %
  - slot 5: 100 instruction lines, top instruction 25.000 %
  - slot 6: 358 instruction lines, top instruction 50.000 %
  - slot 7: 82 instruction lines, top instruction 45.450 %
  - slot 2: missing (perf annotate produced nothing for 'mi_page_malloc_zero' on regrow-mi (inlined or munged name): The target/p320-slot/perf/runs/regrow-mi.16.perf.data data has no samples!)
  - slot 8: missing (perf annotate produced nothing for 'log_size' on regrow-mi (inlined or munged name): The target/p320-slot/perf/runs/regrow-mi.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 4: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `mi_page_queue_find_free_ex`, 358 instructions disassembled
  - slot 7: symbol `mi_find_page`, 77 instructions disassembled
  - slot 8: symbol `None`, 0 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 19039609, 1016 positions, hottest position Ir 182510 at ('55333', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 14826402, 54 positions, hottest position Ir 274563 at ('76417', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 12355335, 45 positions, hottest position Ir 274563 at ('97116', '0')
  - slot 4: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 9609705, 35 positions, hottest position Ir 274563 at ('105917', '15')
  - slot 5: fn `mi_page_queue_find_free_ex` in `???`: self Ir 6182782, 252 positions, hottest position Ir 136444 at ('89936', '0')
  - slot 6: fn `mi_free` in `???`: self Ir 5543759, 40 positions, hottest position Ir 274564 at ('92558', '0')
  - slot 7: fn `mi_theap_malloc_aligned` in `???`: self Ir 5056631, 25 positions, hottest position Ir 274563 at ('76656', '0')
  - slot 8: fn `_mi_malloc_generic` in `???`: self Ir 3961741, 69 positions, hottest position Ir 79212 at ('59570', '0')

### wild
#### wild/sefer
- 6447 samples over 810 leaf symbols; unknown FRAME OCCURRENCES 54 of 129908 frames (0.04% frame share); unknown-LEAF samples 1 of 6447 samples (0.02% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 81.43%, kernel 18.57%; samples whose stack crosses the page-fault path: 979 (15.19%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 465 | 7.21% | 0.00% | 38.85% |
| 2 | `write<u8>+0x11c` | 257 | 3.99% | 4.90% | 0.00% |
| 3 | `alloc_with_class+0x95` | 183 | 2.84% | 3.49% | 0.00% |
| 4 | `<g1_wild_judge::enabled::Run>::free+0x21` | 174 | 2.70% | 3.31% | 0.00% |
| 5 | `write<u8>+0x122` | 170 | 2.64% | 3.24% | 0.00% |
| 6 | `g1_wild_judge::enabled::a_alloc+0xb5` | 162 | 2.51% | 3.09% | 0.00% |
| 7 | `do_user_addr_fault+0xc8` | 139 | 2.16% | 0.00% | 11.61% |
| 8 | `runtime+0x1407` | 132 | 2.05% | 2.51% | 0.00% |
| 9 | `sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance+0x7c` | 105 | 1.63% | 2.00% | 0.00% |
| 10 | `exp@@GLIBC_2.29+0x0` | 85 | 1.32% | 1.62% | 0.00% |
| 11 | `log_size+0x1a3` | 84 | 1.30% | 1.60% | 0.00% |
| 12 | `g1_wild_judge::enabled::a_alloc+0x0` | 79 | 1.23% | 1.50% | 0.00% |
| 13 | `alloc_with_class+0xad` | 77 | 1.19% | 1.47% | 0.00% |
| 14 | `<g1_wild_judge::enabled::Run>::free+0x28` | 72 | 1.12% | 1.37% | 0.00% |
| 15 | `lane_second_accept+0x6f` | 71 | 1.10% | 1.35% | 0.00% |
| 16 | `of_seed+0xb` | 67 | 1.04% | 1.28% | 0.00% |
| 17 | `lane_second_accept+0xa0` | 61 | 0.95% | 1.16% | 0.00% |
| 18 | `log_size+0x188` | 60 | 0.93% | 1.14% | 0.00% |
| 19 | `<g1_wild_judge::enabled::Run>::alloc+0x0` | 56 | 0.87% | 1.07% | 0.00% |
| 20 | `get_mem_cgroup_from_mm+0x71` | 56 | 0.87% | 0.00% | 4.68% |
| 21 | `probe_arm+0x30` | 52 | 0.81% | 0.99% | 0.00% |
| 22 | `<g1_wild_judge::enabled::Run>::free+0xd` | 49 | 0.76% | 0.93% | 0.00% |
| 23 | `<g1_wild_judge::enabled::Run>::free+0x0` | 48 | 0.74% | 0.91% | 0.00% |
| 24 | `exp@@GLIBC_2.29+0xbf` | 48 | 0.74% | 0.91% | 0.00% |
| 25 | `_raw_spin_unlock_irqrestore+0x21` | 46 | 0.71% | 0.00% | 3.84% |

Parsed `perf report` top rows (50 rows parsed, dso/symbol as reported):
- 15.00% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                      -      -`
- 13.00% `fp` `[.] g1_wild_judge::enabled::burst                                                                        -      -`
- 12.50% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                                 -      -`
- 10.75% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                  -      -`
- 8.75% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                    -      -`
- 7.25% `libm.so.6` `[.] exp@@GLIBC_2.29                                                                                      -      -`
- 4.75% `fp` `[.] sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance                          -      -`
- 4.50% `fp` `[.] g1_wild_judge::enabled::run_main                                                                     -      -`
- 3.75% `fp` `[.] sefer_registry::registry::heap_core::free::dealloc_fast::lane_bank_chance                            -      -`
- 2.75% `fp` `[.] g1_wild_judge::enabled::a_dealloc                                                                    -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 1: 655 instruction lines, top instruction 23.260 %
  - slot 4: 100 instruction lines, top instruction 17.240 %
  - slot 6: 123 instruction lines, top instruction 28.000 %
  - slot 7: 99 instruction lines, top instruction 28.330 %
  - slot 2: missing (perf annotate produced nothing for 'alloc_with_class' on wild-sefer (inlined or munged name): The target/p320-slot/perf/runs/wild-sefer.16.perf.data data has no samples!)
  - slot 3: missing (perf annotate produced nothing for 'write<u8>' on wild-sefer (inlined or munged name): The target/p320-slot/perf/runs/wild-sefer.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'log_size' on wild-sefer (inlined or munged name): The target/p320-slot/perf/runs/wild-sefer.16.perf.data data has no samples!)
  - slot 8: missing (perf annotate produced nothing for 'lane_second_accept' on wild-sefer (inlined or munged name): The target/p320-slot/perf/runs/wild-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 7: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 8: symbol `None`, 0 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `g1_wild_judge::enabled::burst` in `???`: self Ir 23963942, 140 positions, hottest position Ir 341286 at ('130156', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 18882288, 54 positions, hottest position Ir 349672 at ('62216', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 15735996, 50 positions, hottest position Ir 349672 at ('116066', '0')
  - slot 4: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 12239465, 35 positions, hottest position Ir 349699 at ('134255', '15')
  - slot 5: fn `g1_wild_judge::enabled::a_alloc` in `???`: self Ir 11402150, 50 positions, hottest position Ir 349672 at ('75408', '0')
  - slot 6: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 10393912, 1016 positions, hottest position Ir 250000 at ('57195', '0')
  - slot 7: fn `g1_wild_judge::enabled::a_dealloc` in `???`: self Ir 9899133, 57 positions, hottest position Ir 349672 at ('98502', '0')
  - slot 8: fn `sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance` in `???`: self Ir 9040408, 45 positions, hottest position Ir 222092 at ('80953', '0')

#### wild/mi
- 6793 samples over 500 leaf symbols; unknown FRAME OCCURRENCES 48 of 154621 frames (0.03% frame share); unknown-LEAF samples 6 of 6793 samples (0.09% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 64.43%, kernel 35.57%; samples whose stack crosses the page-fault path: 2365 (34.82%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 2216 | 32.62% | 0.00% | 91.72% |
| 2 | `mi_page_malloc_zero+0x10` | 528 | 7.77% | 12.06% | 0.00% |
| 3 | `runtime+0x1407` | 150 | 2.21% | 3.43% | 0.00% |
| 4 | `mi_theap_malloc_zero_aligned_at+0x34` | 126 | 1.85% | 2.88% | 0.00% |
| 5 | `log_size+0x1a3` | 125 | 1.84% | 2.86% | 0.00% |
| 6 | `mi_free_ex+0x31` | 125 | 1.84% | 2.86% | 0.00% |
| 7 | `log_size+0x188` | 124 | 1.83% | 2.83% | 0.00% |
| 8 | `<g1_wild_judge::enabled::Run>::free+0x21` | 101 | 1.49% | 2.31% | 0.00% |
| 9 | `exp@@GLIBC_2.29+0xbf` | 85 | 1.25% | 1.94% | 0.00% |
| 10 | `exp@@GLIBC_2.29+0x0` | 82 | 1.21% | 1.87% | 0.00% |
| 11 | `g1_wild_judge::enabled::a_alloc+0x0` | 69 | 1.02% | 1.58% | 0.00% |
| 12 | `mi_page_malloc_zero+0x19` | 63 | 0.93% | 1.44% | 0.00% |
| 13 | `exp@@GLIBC_2.29+0x63` | 61 | 0.90% | 1.39% | 0.00% |
| 14 | `<g1_wild_judge::enabled::Run>::free+0x28` | 59 | 0.87% | 1.35% | 0.00% |
| 15 | `exp@@GLIBC_2.29+0xb1` | 54 | 0.79% | 1.23% | 0.00% |
| 16 | `g1_wild_judge::enabled::a_dealloc+0x0` | 52 | 0.77% | 1.19% | 0.00% |
| 17 | `alloc+0xc9` | 51 | 0.75% | 1.17% | 0.00% |
| 18 | `mi_theap_malloc_zero_aligned_at+0x39` | 50 | 0.74% | 1.14% | 0.00% |
| 19 | `2]>+0x8e` | 49 | 0.72% | 1.12% | 0.00% |
| 20 | `<g1_wild_judge::enabled::Run>::alloc+0xd` | 49 | 0.72% | 1.12% | 0.00% |
| 21 | `<g1_wild_judge::enabled::Run>::alloc+0x0` | 48 | 0.71% | 1.10% | 0.00% |
| 22 | `<g1_wild_judge::enabled::Run>::alloc+0x5f` | 47 | 0.69% | 1.07% | 0.00% |
| 23 | `mi_free_block_local+0x43` | 47 | 0.69% | 1.07% | 0.00% |
| 24 | `as_mut<g1_wild_judge::enabled::Prof>+0x12d` | 46 | 0.68% | 1.05% | 0.00% |
| 25 | `exp@@GLIBC_2.29+0xa8` | 46 | 0.68% | 1.05% | 0.00% |

Parsed `perf report` top rows (29 rows parsed, dso/symbol as reported):
- 34.92% `[kernel.kallsyms]` `[k] kernel_init_pages                        -      -`
- 11.64% `fp` `[.] g1_wild_judge::enabled::burst            -      -`
- 10.21% `fp` `[.] _mi_page_malloc_zero                     -      -`
- 9.74% `libm.so.6` `[.] exp@@GLIBC_2.29                          -      -`
- 5.70% `fp` `[.] <g1_wild_judge::enabled::Run>::free      -      -`
- 4.99% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc     -      -`
- 4.51% `fp` `[.] mi_theap_malloc_aligned                  -      -`
- 4.04% `fp` `[.] g1_wild_judge::enabled::run_main         -      -`
- 2.85% `fp` `[.] g1_wild_judge::enabled::a_alloc          -      -`
- 2.85% `fp` `[.] mi_free                                  -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 3/8 present, 5 missing.
  - slot 3: 100 instruction lines, top instruction 24.390 %
  - slot 4: 655 instruction lines, top instruction 25.000 %
  - slot 5: 123 instruction lines, top instruction 23.810 %
  - slot 1: missing (perf annotate produced nothing for 'mi_page_malloc_zero' on wild-mi (inlined or munged name): The target/p320-slot/perf/runs/wild-mi.16.perf.data data has no samples!)
  - slot 2: missing (perf annotate produced nothing for 'log_size' on wild-mi (inlined or munged name): The target/p320-slot/perf/runs/wild-mi.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'mi_theap_malloc_zero_aligned_at' on wild-mi (inlined or munged name): The target/p320-slot/perf/runs/wild-mi.16.perf.data data has no samples!)
  - slot 7: missing (perf annotate produced nothing for 'runtime' on wild-mi (inlined or munged name): The target/p320-slot/perf/runs/wild-mi.16.perf.data data has no samples!)
  - slot 8: missing (perf annotate produced nothing for 'mi_free_ex' on wild-mi (inlined or munged name): The target/p320-slot/perf/runs/wild-mi.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `None`, 0 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 5: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `None`, 0 instructions disassembled
  - slot 8: symbol `None`, 0 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `g1_wild_judge::enabled::burst` in `???`: self Ir 23963942, 140 positions, hottest position Ir 341286 at ('58094', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 18882288, 54 positions, hottest position Ir 349672 at ('84698', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 15735996, 50 positions, hottest position Ir 349672 at ('64386', '0')
  - slot 4: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 12239465, 35 positions, hottest position Ir 349699 at ('114968', '15')
  - slot 5: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 10393918, 1011 positions, hottest position Ir 250000 at ('71506', '0')
  - slot 6: fn `mi_theap_malloc_aligned` in `???`: self Ir 7315318, 25 positions, hottest position Ir 349672 at ('84937', '0')
  - slot 7: fn `mi_free` in `???`: self Ir 6997244, 40 positions, hottest position Ir 349699 at ('58694', '0')
  - slot 8: fn `_mi_page_malloc_zero` in `???`: self Ir 3837174, 11 positions, hottest position Ir 348834 at ('107748', '0')

### phase
#### phase/sefer
- 22887 samples over 1224 leaf symbols; unknown FRAME OCCURRENCES 157 of 447401 frames (0.04% frame share); unknown-LEAF samples 3 of 22887 samples (0.01% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 88.86%, kernel 11.14%; samples whose stack crosses the page-fault path: 2095 (9.15%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 1599 | 6.99% | 0.00% | 62.73% |
| 2 | `write<u8>+0x11c` | 1232 | 5.38% | 6.06% | 0.00% |
| 3 | `<g1_wild_judge::enabled::Run>::free+0x21` | 1158 | 5.06% | 5.69% | 0.00% |
| 4 | `alloc_with_class+0x95` | 743 | 3.25% | 3.65% | 0.00% |
| 5 | `write<u8>+0x122` | 709 | 3.10% | 3.49% | 0.00% |
| 6 | `g1_wild_judge::enabled::a_alloc+0xb5` | 628 | 2.74% | 3.09% | 0.00% |
| 7 | `dealloc_fast+0x73` | 458 | 2.00% | 2.25% | 0.00% |
| 8 | `runtime+0xeb` | 328 | 1.43% | 1.61% | 0.00% |
| 9 | `log_size+0x1a3` | 319 | 1.39% | 1.57% | 0.00% |
| 10 | `g1_wild_judge::enabled::a_alloc+0x0` | 315 | 1.38% | 1.55% | 0.00% |
| 11 | `dealloc_fast+0xba` | 310 | 1.35% | 1.52% | 0.00% |
| 12 | `g1_wild_judge::enabled::a_dealloc+0xc0` | 309 | 1.35% | 1.52% | 0.00% |
| 13 | `alloc_with_class+0xad` | 307 | 1.34% | 1.51% | 0.00% |
| 14 | `<g1_wild_judge::enabled::Run>::free+0x28` | 302 | 1.32% | 1.48% | 0.00% |
| 15 | `exp@@GLIBC_2.29+0x0` | 299 | 1.31% | 1.47% | 0.00% |
| 16 | `exp@@GLIBC_2.29+0x63` | 229 | 1.00% | 1.13% | 0.00% |
| 17 | `log_size+0x188` | 229 | 1.00% | 1.13% | 0.00% |
| 18 | `<g1_wild_judge::enabled::Run>::alloc+0x0` | 225 | 0.98% | 1.11% | 0.00% |
| 19 | `wild+0x1495` | 217 | 0.95% | 1.07% | 0.00% |
| 20 | `alloc_with_class+0x9e` | 212 | 0.93% | 1.04% | 0.00% |
| 21 | `exp@@GLIBC_2.29+0xbf` | 206 | 0.90% | 1.01% | 0.00% |
| 22 | `<g1_wild_judge::enabled::Run>::free+0x0` | 205 | 0.90% | 1.01% | 0.00% |
| 23 | `<g1_wild_judge::enabled::Run>::alloc+0x1a3` | 196 | 0.86% | 0.96% | 0.00% |
| 24 | `2], std::time::Instant, g1_wild_judge::enabled::{impl#1}::alloc::{closure_env#0}>+0x2e` | 188 | 0.82% | 0.92% | 0.00% |
| 25 | `dealloc_fast+0x54` | 187 | 0.82% | 0.92% | 0.00% |

Parsed `perf report` top rows (72 rows parsed, dso/symbol as reported):
- 17.97% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                   -      -`
- 16.86% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                              -      -`
- 13.06% `fp` `[.] g1_wild_judge::enabled::burst                                                                     -      -`
- 10.30% `fp` `[.] g1_wild_judge::enabled::a_dealloc                                                                 -      -`
- 9.81% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                               -      -`
- 8.78% `libm.so.6` `[.] exp@@GLIBC_2.29                                                                                   -      -`
- 7.39% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                 -      -`
- 4.42% `fp` `[.] g1_wild_judge::enabled::run_main                                                                  -      -`
- 1.52% `fp` `[.] <sefer_registry::registry::heap_core::core::HeapCore>::refill_magazine_miss                       -      -`
- 1.17% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_drain_freelist_batch  -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 1: 655 instruction lines, top instruction 45.070 %
  - slot 6: 100 instruction lines, top instruction 18.900 %
  - slot 7: 123 instruction lines, top instruction 28.690 %
  - slot 8: 99 instruction lines, top instruction 20.770 %
  - slot 2: missing (perf annotate produced nothing for 'alloc_with_class' on phase-sefer (inlined or munged name): The target/p320-slot/perf/runs/phase-sefer.16.perf.data data has no samples!)
  - slot 3: missing (perf annotate produced nothing for 'write<u8>' on phase-sefer (inlined or munged name): The target/p320-slot/perf/runs/phase-sefer.16.perf.data data has no samples!)
  - slot 4: missing (perf annotate produced nothing for 'log_size' on phase-sefer (inlined or munged name): The target/p320-slot/perf/runs/phase-sefer.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'dealloc_fast' on phase-sefer (inlined or munged name): The target/p320-slot/perf/runs/phase-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 8: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `g1_wild_judge::enabled::burst` in `???`: self Ir 262343348, 140 positions, hottest position Ir 3736224 at ('126829', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 206347122, 54 positions, hottest position Ir 3821243 at ('63806', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 171956105, 50 positions, hottest position Ir 3821243 at ('95668', '0')
  - slot 4: fn `g1_wild_judge::enabled::a_dealloc` in `???`: self Ir 162692125, 57 positions, hottest position Ir 3821243 at ('67800', '0')
  - slot 5: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 133981750, 35 positions, hottest position Ir 3828050 at ('132396', '15')
  - slot 6: fn `g1_wild_judge::enabled::a_alloc` in `???`: self Ir 124751985, 50 positions, hottest position Ir 3821243 at ('73248', '0')
  - slot 7: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 18764796, 1323 positions, hottest position Ir 250000 at ('86261', '0')
  - slot 8: fn `<sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_park` in `???`: self Ir 13935143, 127 positions, hottest position Ir 231703 at ('119788', '0')

#### phase/mi
- 22155 samples over 911 leaf symbols; unknown FRAME OCCURRENCES 95 of 434045 frames (0.02% frame share); unknown-LEAF samples 40 of 22155 samples (0.18% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 85.41%, kernel 14.59%; samples whose stack crosses the page-fault path: 3156 (14.25%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 2958 | 13.35% | 0.00% | 91.49% |
| 2 | `mi_page_malloc_zero+0x10` | 2175 | 9.82% | 11.49% | 0.00% |
| 3 | `<g1_wild_judge::enabled::Run>::free+0x21` | 959 | 4.33% | 5.07% | 0.00% |
| 4 | `log_size+0x1a3` | 554 | 2.50% | 2.93% | 0.00% |
| 5 | `mi_free_ex+0x31` | 479 | 2.16% | 2.53% | 0.00% |
| 6 | `mi_theap_malloc_zero_aligned_at+0x34` | 471 | 2.13% | 2.49% | 0.00% |
| 7 | `log_size+0x188` | 409 | 1.85% | 2.16% | 0.00% |
| 8 | `g1_wild_judge::enabled::a_alloc+0x0` | 335 | 1.51% | 1.77% | 0.00% |
| 9 | `mi_page_malloc_zero+0x19` | 324 | 1.46% | 1.71% | 0.00% |
| 10 | `exp@@GLIBC_2.29+0xbf` | 319 | 1.44% | 1.69% | 0.00% |
| 11 | `exp@@GLIBC_2.29+0x0` | 315 | 1.42% | 1.66% | 0.00% |
| 12 | `<g1_wild_judge::enabled::Run>::free+0x28` | 264 | 1.19% | 1.40% | 0.00% |
| 13 | `mi_free_block_local+0x43` | 257 | 1.16% | 1.36% | 0.00% |
| 14 | `wild+0x1495` | 238 | 1.07% | 1.26% | 0.00% |
| 15 | `exp@@GLIBC_2.29+0x63` | 237 | 1.07% | 1.25% | 0.00% |
| 16 | `exp@@GLIBC_2.29+0xb1` | 237 | 1.07% | 1.25% | 0.00% |
| 17 | `<g1_wild_judge::enabled::Run>::alloc+0x0` | 218 | 0.98% | 1.15% | 0.00% |
| 18 | `<g1_wild_judge::enabled::Run>::free+0x0` | 214 | 0.97% | 1.13% | 0.00% |
| 19 | `alloc+0xc9` | 214 | 0.97% | 1.13% | 0.00% |
| 20 | `mi_theap_malloc_zero_aligned_at+0x39` | 210 | 0.95% | 1.11% | 0.00% |
| 21 | `g1_wild_judge::enabled::a_dealloc+0x0` | 196 | 0.88% | 1.04% | 0.00% |
| 22 | `dealloc+0xc1` | 190 | 0.86% | 1.00% | 0.00% |
| 23 | `write<(*mut u8, usize)>+0xeb` | 186 | 0.84% | 0.98% | 0.00% |
| 24 | `exp@@GLIBC_2.29+0x8e` | 179 | 0.81% | 0.95% | 0.00% |
| 25 | `runtime+0x1407` | 179 | 0.81% | 0.95% | 0.00% |

Parsed `perf report` top rows (58 rows parsed, dso/symbol as reported):
- 14.88% `fp` `[.] g1_wild_judge::enabled::burst              -      -`
- 13.49% `[kernel.kallsyms]` `[k] kernel_init_pages                          -      -`
- 12.47% `fp` `[.] _mi_page_malloc_zero                       -      -`
- 12.11% `fp` `[.] <g1_wild_judge::enabled::Run>::free        -      -`
- 9.12% `libm.so.6` `[.] exp@@GLIBC_2.29                            -      -`
- 8.32% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc       -      -`
- 5.11% `fp` `[.] mi_free                                    -      -`
- 4.81% `fp` `[.] mi_theap_malloc_aligned                    -      -`
- 4.30% `fp` `[.] g1_wild_judge::enabled::run_main           -      -`
- 3.94% `fp` `[.] g1_wild_judge::enabled::a_dealloc          -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 3: 655 instruction lines, top instruction 40.960 %
  - slot 4: 100 instruction lines, top instruction 16.800 %
  - slot 5: 123 instruction lines, top instruction 20.180 %
  - slot 8: 99 instruction lines, top instruction 45.450 %
  - slot 1: missing (perf annotate produced nothing for 'mi_page_malloc_zero' on phase-mi (inlined or munged name): The target/p320-slot/perf/runs/phase-mi.16.perf.data data has no samples!)
  - slot 2: missing (perf annotate produced nothing for 'log_size' on phase-mi (inlined or munged name): The target/p320-slot/perf/runs/phase-mi.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'mi_theap_malloc_zero_aligned_at' on phase-mi (inlined or munged name): The target/p320-slot/perf/runs/phase-mi.16.perf.data data has no samples!)
  - slot 7: missing (perf annotate produced nothing for 'mi_free_ex' on phase-mi (inlined or munged name): The target/p320-slot/perf/runs/phase-mi.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `None`, 0 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `None`, 0 instructions disassembled
  - slot 8: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `g1_wild_judge::enabled::burst` in `???`: self Ir 262343348, 140 positions, hottest position Ir 3736224 at ('57564', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 206347122, 54 positions, hottest position Ir 3821243 at ('53905', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 171956105, 50 positions, hottest position Ir 3821243 at ('102084', '0')
  - slot 4: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 133981750, 35 positions, hottest position Ir 3828050 at ('112789', '15')
  - slot 5: fn `mi_theap_malloc_aligned` in `???`: self Ir 79871439, 25 positions, hottest position Ir 3821243 at ('54144', '0')
  - slot 6: fn `mi_free` in `???`: self Ir 76716180, 40 positions, hottest position Ir 3826523 at ('96079', '0')
  - slot 7: fn `_mi_page_malloc_zero` in `???`: self Ir 41935751, 11 positions, hottest position Ir 3812341 at ('57289', '0')
  - slot 8: fn `g1_wild_judge::enabled::a_alloc` in `???`: self Ir 34391187, 9 positions, hottest position Ir 3821243 at ('71002', '0')

### grow1k (control)
#### grow1k/sefer
- 9720 samples over 527 leaf symbols; unknown FRAME OCCURRENCES 39 of 296190 frames (0.01% frame share); unknown-LEAF samples 0 of 9720 samples (0.00% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 28.81%, kernel 71.19%; samples whose stack crosses the page-fault path: 6672 (68.64%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 6157 | 63.34% | 0.00% | 88.97% |
| 2 | `<g1_wild_judge::enabled::Run>::free+0x21` | 1269 | 13.06% | 45.32% | 0.00% |
| 3 | `<g1_wild_judge::enabled::Run>::alloc+0xc` | 261 | 2.69% | 9.32% | 0.00% |
| 4 | `<g1_wild_judge::enabled::Run>::alloc+0x8` | 210 | 2.16% | 7.50% | 0.00% |
| 5 | `kernel_init_pages+0x3c` | 75 | 0.77% | 0.00% | 1.08% |
| 6 | `<g1_wild_judge::enabled::Run>::alloc+0x4` | 56 | 0.58% | 2.00% | 0.00% |
| 7 | `do_user_addr_fault+0xc8` | 53 | 0.55% | 0.00% | 0.77% |
| 8 | `<g1_wild_judge::enabled::Run>::alloc+0xa` | 46 | 0.47% | 1.64% | 0.00% |
| 9 | `__rmqueue_pcplist+0x110` | 45 | 0.46% | 0.00% | 0.65% |
| 10 | `kernel_init_pages+0x26` | 40 | 0.41% | 0.00% | 0.58% |
| 11 | `free_tail_page_prepare+0x9f` | 39 | 0.40% | 0.00% | 0.56% |
| 12 | `_raw_spin_unlock_irqrestore+0x21` | 37 | 0.38% | 0.00% | 0.53% |
| 13 | `kind_at+0x50f` | 35 | 0.36% | 1.25% | 0.00% |
| 14 | `g1_wild_judge::enabled::a_alloc+0xb5` | 31 | 0.32% | 1.11% | 0.00% |
| 15 | `write<u8>+0x122` | 31 | 0.32% | 1.11% | 0.00% |
| 16 | `write<u8>+0x12a` | 31 | 0.32% | 1.11% | 0.00% |
| 17 | `<g1_wild_judge::enabled::Run>::free+0x28` | 30 | 0.31% | 1.07% | 0.00% |
| 18 | `prep_compound_page+0x54` | 25 | 0.26% | 0.00% | 0.36% |
| 19 | `alloc_with_class+0x95` | 24 | 0.25% | 0.86% | 0.00% |
| 20 | `runtime+0x10f` | 23 | 0.24% | 0.82% | 0.00% |
| 21 | `write<u8>+0x11c` | 23 | 0.24% | 0.82% | 0.00% |
| 22 | `g1_wild_judge::enabled::a_dealloc+0x0` | 21 | 0.22% | 0.75% | 0.00% |
| 23 | `issue_tile+0x87c` | 18 | 0.19% | 0.64% | 0.00% |
| 24 | `pte_offset_map_lock+0x12` | 18 | 0.19% | 0.00% | 0.26% |
| 25 | `dealloc_fast+0xbd` | 16 | 0.16% | 0.57% | 0.00% |

Parsed `perf report` top rows (36 rows parsed, dso/symbol as reported):
- 65.26% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                    -      -`
- 14.45% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                  -      -`
- 8.44% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                                 -      -`
- 1.79% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                      -      -`
- 1.14% `[kernel.kallsyms]` `[k] free_tail_page_prepare                                                                               -      -`
- 1.14% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl  -      -`
- 0.97% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch              -      -`
- 0.65% `[kernel.kallsyms]` `[k] free_unref_folios                                                                                    -      -`
- 0.49% `[kernel.kallsyms]` `[k] do_user_addr_fault                                                                                   -      -`
- 0.49% `[kernel.kallsyms]` `[k] get_mem_cgroup_from_mm                                                                               -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 3/8 present, 5 missing.
  - slot 1: 655 instruction lines, top instruction 89.890 %
  - slot 2: 123 instruction lines, top instruction 34.620 %
  - slot 5: 99 instruction lines, top instruction 27.270 %
  - slot 3: missing (perf annotate produced nothing for 'write<u8>' on grow1k-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow1k-sefer.16.perf.data data has no samples!)
  - slot 4: missing (perf annotate produced nothing for 'alloc_with_class' on grow1k-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow1k-sefer.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'dealloc_fast' on grow1k-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow1k-sefer.16.perf.data data has no samples!)
  - slot 7: missing (perf annotate produced nothing for 'kind_at' on grow1k-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow1k-sefer.16.perf.data data has no samples!)
  - slot 8: missing (perf annotate produced nothing for 'issue_tile' on grow1k-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow1k-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `None`, 0 instructions disassembled
  - slot 8: symbol `None`, 0 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 14155776, 54 positions, hottest position Ir 262144 at ('60644', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 11796480, 45 positions, hottest position Ir 262144 at ('55584', '0')
  - slot 3: fn `g1_wild_judge::enabled::a_dealloc` in `???`: self Ir 11169785, 53 positions, hottest position Ir 262144 at ('117137', '0')
  - slot 4: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch` in `???`: self Ir 9760788, 205 positions, hottest position Ir 262144 at ('75000', '0')
  - slot 5: fn `g1_wild_judge::enabled::a_alloc` in `???`: self Ir 8552456, 45 positions, hottest position Ir 262144 at ('70447', '0')
  - slot 6: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl` in `???`: self Ir 6394733, 198 positions, hottest position Ir 125825 at ('108571', '0')
  - slot 7: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal` in `???`: self Ir 6296035, 164 positions, hottest position Ir 262212 at ('52464', '0')
  - slot 8: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 4986155, 899 positions, hottest position Ir 262144 at ('81550', '0')

#### grow1k/mi
- 9754 samples over 528 leaf symbols; unknown FRAME OCCURRENCES 133 of 312635 frames (0.04% frame share); unknown-LEAF samples 27 of 9754 samples (0.28% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 31.15%, kernel 68.85%; samples whose stack crosses the page-fault path: 6583 (67.49%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 6152 | 63.07% | 0.00% | 91.60% |
| 2 | `<g1_wild_judge::enabled::Run>::free+0x21` | 1196 | 12.26% | 39.37% | 0.00% |
| 3 | `g1_wild_judge::enabled::a_alloc+0x0` | 167 | 1.71% | 5.50% | 0.00% |
| 4 | `<g1_wild_judge::enabled::Run>::alloc+0x11` | 110 | 1.13% | 3.62% | 0.00% |
| 5 | `kernel_init_pages+0x3c` | 89 | 0.91% | 0.00% | 1.33% |
| 6 | `write<*mut u8>+0x2690` | 69 | 0.71% | 2.27% | 0.00% |
| 7 | `is_some<g1_wild_judge::enabled::Prof>+0x4d` | 56 | 0.57% | 1.84% | 0.00% |
| 8 | `push_mut<*mut u8, alloc::alloc::Global>+0x26b6` | 53 | 0.54% | 1.74% | 0.00% |
| 9 | `mi_good_size+0x0` | 49 | 0.50% | 1.61% | 0.00% |
| 10 | `kernel_init_pages+0x26` | 48 | 0.49% | 0.00% | 0.71% |
| 11 | `mi_page_flags_set+0x6c` | 48 | 0.49% | 1.58% | 0.00% |
| 12 | `__rmqueue_pcplist+0x110` | 44 | 0.45% | 0.00% | 0.66% |
| 13 | `mi_good_size+0x5` | 43 | 0.44% | 1.42% | 0.00% |
| 14 | `_raw_spin_unlock_irqrestore+0x21` | 36 | 0.37% | 0.00% | 0.54% |
| 15 | `do_user_addr_fault+0xc8` | 29 | 0.30% | 0.00% | 0.43% |
| 16 | `push_mut<*mut u8, alloc::alloc::Global>+0x2694` | 29 | 0.30% | 0.95% | 0.00% |
| 17 | `free_tail_page_prepare+0x9f` | 28 | 0.29% | 0.00% | 0.42% |
| 18 | `grow_fixed+0x2697` | 28 | 0.29% | 0.92% | 0.00% |
| 19 | `[unknown]` | 27 | 0.28% | 0.89% | 0.00% |
| 20 | `mi_page_extend_free.isra.0+0xf2` | 27 | 0.28% | 0.89% | 0.00% |
| 21 | `mi_page_queue_find_free_ex+0x410` | 27 | 0.28% | 0.89% | 0.00% |
| 22 | `<g1_wild_judge::enabled::Run>::alloc+0x21` | 25 | 0.26% | 0.82% | 0.00% |
| 23 | `<g1_wild_judge::enabled::Run>::free+0x28` | 24 | 0.25% | 0.79% | 0.00% |
| 24 | `mi_page_queue_find_free_ex+0x41f` | 24 | 0.25% | 0.79% | 0.00% |
| 25 | `<g1_wild_judge::enabled::Run>::alloc+0x5f` | 22 | 0.23% | 0.72% | 0.00% |

Parsed `perf report` top rows (46 rows parsed, dso/symbol as reported):
- 66.61% `[kernel.kallsyms]` `[k] kernel_init_pages                        -      -`
- 13.19% `fp` `[.] <g1_wild_judge::enabled::Run>::free      -      -`
- 2.61% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc     -      -`
- 2.44% `fp` `[.] g1_wild_judge::enabled::run_main         -      -`
- 2.12% `fp` `[.] g1_wild_judge::enabled::a_alloc          -      -`
- 1.30% `fp` `[.] mi_page_queue_find_free_ex               -      -`
- 0.98% `fp` `[.] mi_good_size                             -      -`
- 0.81% `[kernel.kallsyms]` `[k] _raw_spin_unlock_irqrestore              -      -`
- 0.81% `[kernel.kallsyms]` `[k] hyperv_flush_tlb_multi                   -      -`
- 0.65% `[kernel.kallsyms]` `[k] prep_compound_page                       -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 5/8 present, 3 missing.
  - slot 1: 655 instruction lines, top instruction 95.060 %
  - slot 2: 123 instruction lines, top instruction 31.250 %
  - slot 3: 99 instruction lines, top instruction 76.920 %
  - slot 4: 358 instruction lines, top instruction 25.000 %
  - slot 5: 38 instruction lines, top instruction 50.000 %
  - slot 6: missing (perf annotate produced nothing for 'push_mut<*mut u8, alloc::alloc::Global>' on grow1k-mi (inlined or munged name): The target/p320-slot/perf/runs/grow1k-mi.16.perf.data data has no samples!)
  - slot 7: missing (perf annotate produced nothing for 'is_some<g1_wild_judge::enabled::Prof>' on grow1k-mi (inlined or munged name): The target/p320-slot/perf/runs/grow1k-mi.16.perf.data data has no samples!)
  - slot 8: missing (perf annotate produced nothing for 'write<*mut u8>' on grow1k-mi (inlined or munged name): The target/p320-slot/perf/runs/grow1k-mi.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 3: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 4: symbol `mi_page_queue_find_free_ex`, 358 instructions disassembled
  - slot 5: symbol `mi_good_size`, 36 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `None`, 0 instructions disassembled
  - slot 8: symbol `None`, 0 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 14155776, 54 positions, hottest position Ir 262144 at ('51453', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 11796480, 45 positions, hottest position Ir 262144 at ('65651', '0')
  - slot 3: fn `mi_page_queue_find_free_ex` in `???`: self Ir 8612615, 123 positions, hottest position Ir 196557 at ('48075', '0')
  - slot 4: fn `mi_theap_malloc_aligned` in `???`: self Ir 5373952, 25 positions, hottest position Ir 262144 at ('51692', '0')
  - slot 5: fn `mi_free` in `???`: self Ir 5296107, 40 positions, hottest position Ir 262145 at ('53236', '0')
  - slot 6: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 4986161, 894 positions, hottest position Ir 262144 at ('58638', '0')
  - slot 7: fn `_mi_malloc_generic` in `???`: self Ir 3277740, 69 positions, hottest position Ir 65536 at ('74923', '0')
  - slot 8: fn `mi_theap_malloc_zero_aligned_at_generic` in `???`: self Ir 3080192, 47 positions, hottest position Ir 65536 at ('74682', '0')

This slot is measurement-only: there is NO preregistered decision
rule and the ratios above are descriptive. The optimization-lever
decision protocol still applies to any lever extracted from the
profiles (docs/perf/ALLOCATOR_LEVER_DECISION_PROTOCOL.md); the
flamegraph-to-OPT method follows docs/PROFILE_FLAMEGRAPHS.md; the
second-pass analysis plan and the limitations of hosted-runner
software sampling are documented in
docs/research/320_profiling_plan.md.
