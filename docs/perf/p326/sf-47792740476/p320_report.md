# P320 profiling slot — paired G1 judge, cpu-clock flamegraphs, Callgrind fallback

Derived only from the raw JSONL files and machine.txt plus the
supplied folded / perf-report artifacts (parsed here, not merely
linked). One child judge process per launch; the TIMED campaign is
the PLAIN build (no frame pointers), sha256
`fdc195a69da06ddd8d0cc75531da8ec130971d461f0e756220d5db3d51a60ca2`; the PROFILED campaign is the FP
build (`RUSTFLAGS=-C force-frame-pointers=yes` + line tables),
sha256 `58a2737c17ddd7250bad85f2f0ea6e4d0cc47d93fa4ef9faad25db852ae410de`, EVERY launch wrapped as
`perf record -F 1999 -e cpu-clock --call-graph fp` with its own
perf.data (16 per scenario x arm, then collapsed and SUMMED into
one folded file per cell before rendering).

HEAD `791b22a734b17d729251c36730e6a79fcc42d929`, rustc 1.100.1 (20ddd0171 2026-11-25), CPU: AMD EPYC 7763 64-Core Processor (4 logical cores)
(host class: AMD, matched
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
| grow64 | sefer | 16 | 15.447 | 3.35544e+07 | 1335102.0 | 36461 | 0 |
| grow64 | mi | 16 | 12.837 | 3.35544e+07 | 1189808.0 | 33427 | 0 |
| growmix | sefer | 16 | 93.946 | 2.92039e+06 | 1336206.0 | 9698.5 | 0 |
| growmix | mi | 16 | 80.043 | 2.92039e+06 | 1190280.0 | 6450.5 | 0 |
| regrow | sefer | 16 | 82.380 | 2.19153e+06 | 676682.0 | 8567 | 0 |
| regrow | mi | 16 | 73.665 | 2.19153e+06 | 602778.0 | 6153 | 0 |
| wild | sefer | 16 | 23.011 | 8.57346e+06 | 121938.0 | 9082 | 0 |
| wild | mi | 16 | 19.482 | 8.57346e+06 | 430788.0 | 740 | 0 |
| phase | sefer | 16 | 18.983 | 3.66267e+07 | 321354.0 | 7029.5 | 0 |
| phase | mi | 16 | 16.677 | 3.66267e+07 | 559890.0 | 806 | 0 |
| grow1k | sefer | 16 | 51.536 | 2.09715e+06 | 1146044.0 | 4397 | 0 |
| grow1k | mi | 16 | 50.410 | 2.09715e+06 | 1066886.0 | 2707 | 0 |

Paired TIMED ratio sefer/mi of ns/op: per-rep log ratios,
geometric mean with a 95% two-sided Student-t interval (df 15):

| scenario | gm ratio [95% CI] |
|---|---|
| grow64 | 1.1643 [1.1261; 1.2038] (n=16, df=15, t=2.131) |
| growmix | 1.1690 [1.1560; 1.1822] (n=16, df=15, t=2.131) |
| regrow | 1.1233 [1.1079; 1.1390] (n=16, df=15, t=2.131) |
| wild | 1.1744 [1.1577; 1.1913] (n=16, df=15, t=2.131) |
| phase | 1.1349 [1.1234; 1.1466] (n=16, df=15, t=2.131) |
| grow1k (control) | 1.0138 [1.0019; 1.0258] (n=16, df=15, t=2.131) |

PROFILED campaign (FP build under cpu-clock sampling —
these times INCLUDE the profiler overhead and are NOT
comparable with the TIMED table; they exist so every one of
the 16 per-cell launches carries its own perf.data whose
stacks are folded into the per-cell tables below):

| scenario | arm | median ns/op UNDER SAMPLING |
|---|---|---:|
| grow64 | sefer | 16.291 |
| grow64 | mi | 13.163 |
| growmix | sefer | 97.791 |
| growmix | mi | 81.304 |
| regrow | sefer | 85.940 |
| regrow | mi | 75.124 |
| wild | sefer | 24.075 |
| wild | mi | 20.106 |
| phase | sefer | 20.013 |
| phase | mi | 17.395 |
| grow1k | sefer | 53.564 |
| grow1k | mi | 52.385 |

Sampling:

- available: the workflow verified software cpu-clock recording (`perf list sw` and `perf stat -e cpu-clock` outputs are advisory evidence; the probe record is DEFINITIVE, and a failed sysctl counts as perf unavailable) with `perf_event_paranoid=-1` / `kptr_restrict=0` applied and saved) before profiling; flamegraphs and normalized diff graphs come from the installed Inferno commands (collapse-perf / fold / diff-folded / flamegraph), Callgrind ran on the PLAIN no-FP build with `--dump-instr=yes --cache-sim=yes --LL=33554432,16,64` at scale 0.25.

Per-cell profiles (folded = aggregate of that cell's 16
launches; symbol self time = leaf-frame count):

### grow64
#### grow64/sefer
- 17619 samples over 1584 leaf symbols; unknown FRAME OCCURRENCES 58 of 403119 frames (0.01% frame share); unknown-LEAF samples 0 of 17619 samples (0.00% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 71.11%, kernel 28.89%; samples whose stack crosses the page-fault path: 4293 (24.37%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 2385 | 13.54% | 0.00% | 46.85% |
| 2 | `dealloc_fast+0x71` | 825 | 4.68% | 6.59% | 0.00% |
| 3 | `g1_wild_judge::enabled::a_alloc+0xb5` | 573 | 3.25% | 4.57% | 0.00% |
| 4 | `_raw_spin_unlock_irqrestore+0x21` | 399 | 2.26% | 0.00% | 7.84% |
| 5 | `write<u8>+0x11c` | 364 | 2.07% | 2.91% | 0.00% |
| 6 | `do_user_addr_fault+0xc8` | 339 | 1.92% | 0.00% | 6.66% |
| 7 | `dealloc_fast+0xba` | 324 | 1.84% | 2.59% | 0.00% |
| 8 | `kind_at+0x50f` | 323 | 1.83% | 2.58% | 0.00% |
| 9 | `dealloc_fast+0x66` | 301 | 1.71% | 2.40% | 0.00% |
| 10 | `write<u8>+0x122` | 283 | 1.61% | 2.26% | 0.00% |
| 11 | `dealloc_fast+0x99` | 209 | 1.19% | 1.67% | 0.00% |
| 12 | `alloc_with_class+0x95` | 188 | 1.07% | 1.50% | 0.00% |
| 13 | `dealloc_fast+0x4e` | 186 | 1.06% | 1.48% | 0.00% |
| 14 | `{closure#1}+0x18` | 150 | 0.85% | 1.20% | 0.00% |
| 15 | `<g1_wild_judge::enabled::Run>::free+0x21` | 145 | 0.82% | 1.16% | 0.00% |
| 16 | `2]>+0x91` | 141 | 0.80% | 1.13% | 0.00% |
| 17 | `g1_wild_judge::enabled::a_alloc+0x18` | 136 | 0.77% | 1.09% | 0.00% |
| 18 | `2]>+0x95` | 134 | 0.76% | 1.07% | 0.00% |
| 19 | `__rmqueue_pcplist+0x61` | 129 | 0.73% | 0.00% | 2.53% |
| 20 | `push_mut<*mut u8, alloc::alloc::Global>+0x26ba` | 127 | 0.72% | 1.01% | 0.00% |
| 21 | `write<*mut u8>+0x2690` | 118 | 0.67% | 0.94% | 0.00% |
| 22 | `g1_wild_judge::enabled::a_dealloc+0x0` | 113 | 0.64% | 0.90% | 0.00% |
| 23 | `grow_fixed+0x26ae` | 110 | 0.62% | 0.88% | 0.00% |
| 24 | `<g1_wild_judge::enabled::Run>::alloc+0x1a3` | 109 | 0.62% | 0.87% | 0.00% |
| 25 | `<g1_wild_judge::enabled::Run>::alloc+0x5d` | 104 | 0.59% | 0.83% | 0.00% |

Parsed `perf report` top rows (81 rows parsed, dso/symbol as reported):
- 15.04% `fp` `[.] g1_wild_judge::enabled::a_dealloc                                                                                                                                            -      -`
- 12.76% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                                                                                            -      -`
- 11.03% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                                                                                                         -      -`
- 9.75% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                                                                                              -      -`
- 7.38% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                                                                                          -      -`
- 7.38% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl                                                                          -      -`
- 6.11% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch                                                                                      -      -`
- 3.74% `fp` `[.] g1_wild_judge::enabled::run_main                                                                                                                                             -      -`
- 3.65% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal                                                                                 -      -`
- 2.19% `[kernel.kallsyms]` `[k] _raw_spin_unlock_irqrestore                                                                                                                                                  -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 3/8 present, 5 missing.
  - slot 2: 123 instruction lines, top instruction 15.700 %
  - slot 3: 655 instruction lines, top instruction 13.580 %
  - slot 4: 99 instruction lines, top instruction 23.360 %
  - slot 1: missing (perf annotate produced nothing for 'dealloc_fast' on grow64-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow64-sefer.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'write<u8>' on grow64-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow64-sefer.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for ' 2]>' on grow64-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow64-sefer.16.perf.data data has no samples!)
  - slot 7: missing (perf annotate produced nothing for 'alloc_with_class' on grow64-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow64-sefer.16.perf.data data has no samples!)
  - slot 8: missing (perf annotate produced nothing for 'grow_fixed' on grow64-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow64-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `None`, 0 instructions disassembled
  - slot 2: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 3: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 4: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `None`, 0 instructions disassembled
  - slot 8: symbol `None`, 0 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 226492416, 54 positions, hottest position Ir 4194304 at ('103158', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 188743680, 45 positions, hottest position Ir 4194304 at ('81968', '0')
  - slot 3: fn `g1_wild_judge::enabled::a_dealloc` in `???`: self Ir 178783927, 53 positions, hottest position Ir 4194304 at ('70547', '0')
  - slot 4: fn `g1_wild_judge::enabled::a_alloc` in `???`: self Ir 136839176, 45 positions, hottest position Ir 4194304 at ('109680', '0')
  - slot 5: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl` in `???`: self Ir 102312213, 198 positions, hottest position Ir 2013103 at ('76090', '0')
  - slot 6: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal` in `???`: self Ir 100070298, 138 positions, hottest position Ir 4194304 at ('78412', '0')
  - slot 7: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch` in `???`: self Ir 87886360, 282 positions, hottest position Ir 1048576 at ('114361', '0')
  - slot 8: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 79697201, 894 positions, hottest position Ir 4194304 at ('56494', '0')

#### grow64/mi
- 14347 samples over 1143 leaf symbols; unknown FRAME OCCURRENCES 208 of 316120 frames (0.07% frame share); unknown-LEAF samples 50 of 14347 samples (0.35% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 69.51%, kernel 30.49%; samples whose stack crosses the page-fault path: 3829 (26.69%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 2050 | 14.29% | 0.00% | 46.87% |
| 2 | `mi_free_ex+0x31` | 616 | 4.29% | 6.18% | 0.00% |
| 3 | `mi_page_free_list_extend+0x39` | 470 | 3.28% | 4.71% | 0.00% |
| 4 | `mi_theap_malloc_zero_aligned_at+0x34` | 470 | 3.28% | 4.71% | 0.00% |
| 5 | `mi_block_set_nextx+0x40` | 463 | 3.23% | 4.64% | 0.00% |
| 6 | `_raw_spin_unlock_irqrestore+0x21` | 337 | 2.35% | 0.00% | 7.70% |
| 7 | `mi_page_malloc_zero+0x10` | 325 | 2.27% | 3.26% | 0.00% |
| 8 | `do_user_addr_fault+0xc8` | 295 | 2.06% | 0.00% | 6.74% |
| 9 | `g1_wild_judge::enabled::a_alloc+0x18` | 246 | 1.71% | 2.47% | 0.00% |
| 10 | `mi_free_ex+0x29` | 193 | 1.35% | 1.94% | 0.00% |
| 11 | `mi_free_ex+0x3a` | 179 | 1.25% | 1.79% | 0.00% |
| 12 | `g1_wild_judge::enabled::a_dealloc+0x13` | 143 | 1.00% | 1.43% | 0.00% |
| 13 | `_mi_page_malloc_zero+0x24` | 133 | 0.93% | 1.33% | 0.00% |
| 14 | `mi_theap_malloc_zero_aligned_at+0x37` | 131 | 0.91% | 1.31% | 0.00% |
| 15 | `2]>+0x248` | 126 | 0.88% | 1.26% | 0.00% |
| 16 | `write<*mut u8>+0x2690` | 126 | 0.88% | 1.26% | 0.00% |
| 17 | `write<u8>+0x122` | 125 | 0.87% | 1.25% | 0.00% |
| 18 | `mi_page_malloc_zero+0xb` | 121 | 0.84% | 1.21% | 0.00% |
| 19 | `2]>+0x244` | 113 | 0.79% | 1.13% | 0.00% |
| 20 | `__rmqueue_pcplist+0x61` | 108 | 0.75% | 0.00% | 2.47% |
| 21 | `push_mut<*mut u8, alloc::alloc::Global>+0x2694` | 103 | 0.72% | 1.03% | 0.00% |
| 22 | `alloc+0xbc` | 102 | 0.71% | 1.02% | 0.00% |
| 23 | `mi_theap_malloc_zero_aligned_at+0x30` | 100 | 0.70% | 1.00% | 0.00% |
| 24 | `<g1_wild_judge::enabled::Run>::free+0x39f` | 94 | 0.66% | 0.94% | 0.00% |
| 25 | `zap_present_ptes.constprop.0+0x50` | 93 | 0.65% | 0.00% | 2.13% |

Parsed `perf report` top rows (75 rows parsed, dso/symbol as reported):
- 14.16% `[kernel.kallsyms]` `[k] kernel_init_pages                          -      -`
- 13.26% `fp` `[.] mi_free                                    -      -`
- 10.90% `fp` `[.] g1_wild_judge::enabled::a_alloc            -      -`
- 10.22% `fp` `[.] <g1_wild_judge::enabled::Run>::free        -      -`
- 9.78% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc       -      -`
- 5.17% `fp` `[.] g1_wild_judge::enabled::run_main           -      -`
- 3.93% `fp` `[.] g1_wild_judge::enabled::a_dealloc          -      -`
- 3.71% `fp` `[.] _mi_page_malloc_zero                       -      -`
- 3.48% `fp` `[.] mi_page_free_list_extend                   -      -`
- 3.26% `fp` `[.] mi_theap_malloc_aligned                    -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 1: 123 instruction lines, top instruction 10.340 %
  - slot 3: 655 instruction lines, top instruction 7.690 %
  - slot 5: 99 instruction lines, top instruction 55.670 %
  - slot 7: 22 instruction lines, top instruction 93.550 %
  - slot 2: missing (perf annotate produced nothing for 'mi_free_ex' on grow64-mi (inlined or munged name): The target/p320-slot/perf/runs/grow64-mi.16.perf.data data has no samples!)
  - slot 4: missing (perf annotate produced nothing for 'mi_theap_malloc_zero_aligned_at' on grow64-mi (inlined or munged name): The target/p320-slot/perf/runs/grow64-mi.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'mi_page_malloc_zero' on grow64-mi (inlined or munged name): The target/p320-slot/perf/runs/grow64-mi.16.perf.data data has no samples!)
  - slot 8: missing (perf annotate produced nothing for 'mi_block_set_nextx' on grow64-mi (inlined or munged name): The target/p320-slot/perf/runs/grow64-mi.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `mi_page_free_list_extend`, 22 instructions disassembled
  - slot 8: symbol `None`, 0 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 226492416, 54 positions, hottest position Ir 4194304 at ('59031', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 188743680, 45 positions, hottest position Ir 4194304 at ('100086', '0')
  - slot 3: fn `mi_theap_malloc_aligned` in `???`: self Ir 87949182, 25 positions, hottest position Ir 4194304 at ('59270', '0')
  - slot 4: fn `mi_free` in `???`: self Ir 83939372, 40 positions, hottest position Ir 4194305 at ('92937', '0')
  - slot 5: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 79697207, 889 positions, hottest position Ir 4194304 at ('70766', '0')
  - slot 6: fn `_mi_page_malloc_zero` in `???`: self Ir 46137344, 11 positions, hottest position Ir 4194304 at ('98776', '0')
  - slot 7: fn `g1_wild_judge::enabled::a_alloc` in `???`: self Ir 37748736, 9 positions, hottest position Ir 4194304 at ('65620', '0')
  - slot 8: fn `g1_wild_judge::enabled::a_dealloc` in `???`: self Ir 29360128, 7 positions, hottest position Ir 4194304 at ('88848', '0')

### growmix
#### growmix/sefer
- 9544 samples over 993 leaf symbols; unknown FRAME OCCURRENCES 369 of 226775 frames (0.16% frame share); unknown-LEAF samples 1 of 9544 samples (0.01% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 64.47%, kernel 35.53%; samples whose stack crosses the page-fault path: 2922 (30.62%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `<g1_wild_judge::enabled::Run>::free+0x21` | 2909 | 30.48% | 47.28% | 0.00% |
| 2 | `kernel_init_pages+0x3a` | 2353 | 24.65% | 0.00% | 69.39% |
| 3 | `copy<(*mut u8, usize)>+0x1f44` | 447 | 4.68% | 7.26% | 0.00% |
| 4 | `flush_run+0x207` | 247 | 2.59% | 4.01% | 0.00% |
| 5 | `write<u8>+0x11c` | 196 | 2.05% | 3.19% | 0.00% |
| 6 | `alloc_with_class+0x95` | 131 | 1.37% | 2.13% | 0.00% |
| 7 | `g1_wild_judge::enabled::a_alloc+0xb5` | 101 | 1.06% | 1.64% | 0.00% |
| 8 | `do_user_addr_fault+0xc8` | 82 | 0.86% | 0.00% | 2.42% |
| 9 | `_raw_spin_unlock_irqrestore+0x21` | 75 | 0.79% | 0.00% | 2.21% |
| 10 | `write<u8>+0x122` | 62 | 0.65% | 1.01% | 0.00% |
| 11 | `free_unref_folios+0x5bb` | 58 | 0.61% | 0.00% | 1.71% |
| 12 | `alloc_with_class+0x84` | 57 | 0.60% | 0.93% | 0.00% |
| 13 | `log_size+0x1171` | 55 | 0.58% | 0.89% | 0.00% |
| 14 | `exp@@GLIBC_2.29+0xbf` | 39 | 0.41% | 0.63% | 0.00% |
| 15 | `log_size+0x1165` | 37 | 0.39% | 0.60% | 0.00% |
| 16 | `__rmqueue_pcplist+0x61` | 36 | 0.38% | 0.00% | 1.06% |
| 17 | `checked_sub+0x2c2` | 34 | 0.36% | 0.55% | 0.00% |
| 18 | `next+0x10f2` | 34 | 0.36% | 0.55% | 0.00% |
| 19 | `alloc_with_class+0xad` | 33 | 0.35% | 0.54% | 0.00% |
| 20 | `exp@@GLIBC_2.29+0xb1` | 30 | 0.31% | 0.49% | 0.00% |
| 21 | `log_size+0x1157` | 30 | 0.31% | 0.49% | 0.00% |
| 22 | `log_size+0x1179` | 29 | 0.30% | 0.47% | 0.00% |
| 23 | `__rmqueue_pcplist+0x110` | 27 | 0.28% | 0.00% | 0.80% |
| 24 | `runtime+0xa21` | 27 | 0.28% | 0.44% | 0.00% |
| 25 | `<g1_wild_judge::enabled::Run>::alloc+0x11` | 24 | 0.25% | 0.39% | 0.00% |

Parsed `perf report` top rows (62 rows parsed, dso/symbol as reported):
- 31.20% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                                                                                          -      -`
- 27.32% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                                                                                            -      -`
- 8.60% `fp` `[.] g1_wild_judge::enabled::run_main                                                                                                                                             -      -`
- 5.73% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal                                                                                 -      -`
- 5.06% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                                                                                              -      -`
- 3.88% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                                                                                                         -      -`
- 1.85% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch                                                                                      -      -`
- 1.69% `libm.so.6` `[.] exp@@GLIBC_2.29                                                                                                                                                              -      -`
- 1.35% `[kernel.kallsyms]` `[k] free_unref_folios                                                                                                                                                            -      -`
- 1.18% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl                                                                          -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 3/8 present, 5 missing.
  - slot 1: 655 instruction lines, top instruction 98.380 %
  - slot 7: 100 instruction lines, top instruction 30.000 %
  - slot 8: 123 instruction lines, top instruction 52.170 %
  - slot 2: missing (perf annotate produced nothing for 'copy<(*mut u8, usize)>' on growmix-sefer (inlined or munged name): The target/p320-slot/perf/runs/growmix-sefer.16.perf.data data has no samples!)
  - slot 3: missing (perf annotate produced nothing for 'flush_run' on growmix-sefer (inlined or munged name): The target/p320-slot/perf/runs/growmix-sefer.16.perf.data data has no samples!)
  - slot 4: missing (perf annotate produced nothing for 'alloc_with_class' on growmix-sefer (inlined or munged name): The target/p320-slot/perf/runs/growmix-sefer.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'write<u8>' on growmix-sefer (inlined or munged name): The target/p320-slot/perf/runs/growmix-sefer.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'log_size' on growmix-sefer (inlined or munged name): The target/p320-slot/perf/runs/growmix-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `None`, 0 instructions disassembled
  - slot 8: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal` in `???`: self Ir 34518521, 171 positions, hottest position Ir 681762 at ('79514', '0')
  - slot 2: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 32908829, 918 positions, hottest position Ir 365505 at ('51111', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 19737270, 54 positions, hottest position Ir 365505 at ('86024', '0')
  - slot 4: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 16447725, 45 positions, hottest position Ir 365505 at ('100420', '0')
  - slot 5: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 12792675, 35 positions, hottest position Ir 365505 at ('47254', '304')
  - slot 6: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch` in `???`: self Ir 12129536, 409 positions, hottest position Ir 88912 at ('99574', '0')
  - slot 7: fn `g1_wild_judge::enabled::a_alloc` in `???`: self Ir 11924555, 45 positions, hottest position Ir 365505 at ('94433', '0')
  - slot 8: fn `sefer_registry::registry::heap_core::free::dealloc_fast::lane_bank_chance` in `???`: self Ir 10646548, 54 positions, hottest position Ir 215062 at ('105597', '0')

#### growmix/mi
- 7785 samples over 812 leaf symbols; unknown FRAME OCCURRENCES 207 of 186491 frames (0.11% frame share); unknown-LEAF samples 37 of 7785 samples (0.48% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 65.66%, kernel 34.34%; samples whose stack crosses the page-fault path: 2414 (31.01%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 1980 | 25.43% | 0.00% | 74.07% |
| 2 | `<g1_wild_judge::enabled::Run>::free+0x21` | 1939 | 24.91% | 37.93% | 0.00% |
| 3 | `copy<(*mut u8, usize)>+0x1f44` | 437 | 5.61% | 8.55% | 0.00% |
| 4 | `mi_page_malloc_zero+0x10` | 161 | 2.07% | 3.15% | 0.00% |
| 5 | `mi_theap_malloc_zero_aligned_at+0x34` | 72 | 0.92% | 1.41% | 0.00% |
| 6 | `do_user_addr_fault+0xc8` | 68 | 0.87% | 0.00% | 2.54% |
| 7 | `mi_free_ex+0x31` | 59 | 0.76% | 1.15% | 0.00% |
| 8 | `free_unref_folios+0x5bb` | 57 | 0.73% | 0.00% | 2.13% |
| 9 | `_raw_spin_unlock_irqrestore+0x21` | 53 | 0.68% | 0.00% | 1.98% |
| 10 | `mi_page_free_list_extend+0x39` | 53 | 0.68% | 1.04% | 0.00% |
| 11 | `write<u8>+0x122` | 53 | 0.68% | 1.04% | 0.00% |
| 12 | `exp@@GLIBC_2.29+0xbf` | 51 | 0.66% | 1.00% | 0.00% |
| 13 | `mi_theap_malloc_zero_aligned_at+0x53` | 49 | 0.63% | 0.96% | 0.00% |
| 14 | `log_size+0x1165` | 42 | 0.54% | 0.82% | 0.00% |
| 15 | `next+0x10f2` | 42 | 0.54% | 0.82% | 0.00% |
| 16 | `[unknown]` | 37 | 0.48% | 0.72% | 0.00% |
| 17 | `_mi_bin_size+0x17` | 33 | 0.42% | 0.65% | 0.00% |
| 18 | `log_size+0x1179` | 33 | 0.42% | 0.65% | 0.00% |
| 19 | `log_size+0x1171` | 31 | 0.40% | 0.61% | 0.00% |
| 20 | `mi_page_free_quick_collect+0x61` | 30 | 0.39% | 0.59% | 0.00% |
| 21 | `write<(*mut u8, usize)>+0x10a9` | 30 | 0.39% | 0.59% | 0.00% |
| 22 | `<g1_wild_judge::enabled::Run>::alloc+0x1` | 29 | 0.37% | 0.57% | 0.00% |
| 23 | `write<(*mut u8, usize)>+0x10a4` | 28 | 0.36% | 0.55% | 0.00% |
| 24 | `__rmqueue_pcplist+0x110` | 27 | 0.35% | 0.00% | 1.01% |
| 25 | `__rmqueue_pcplist+0x61` | 27 | 0.35% | 0.00% | 1.01% |

Parsed `perf report` top rows (54 rows parsed, dso/symbol as reported):
- 32.58% `[kernel.kallsyms]` `[k] kernel_init_pages                          -      -`
- 28.28% `fp` `[.] <g1_wild_judge::enabled::Run>::free        -      -`
- 10.66% `fp` `[.] g1_wild_judge::enabled::run_main           -      -`
- 2.87% `fp` `[.] _mi_page_malloc_zero                       -      -`
- 2.25% `libm.so.6` `[.] exp@@GLIBC_2.29                            -      -`
- 1.64% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc       -      -`
- 1.43% `fp` `[.] mi_page_free_list_extend                   -      -`
- 1.43% `fp` `[.] mi_page_queue_find_free_ex                 -      -`
- 1.23% `fp` `[.] mi_free                                    -      -`
- 1.23% `fp` `[.] mi_theap_malloc_aligned                    -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 1: 655 instruction lines, top instruction 98.550 %
  - slot 3: 100 instruction lines, top instruction 27.270 %
  - slot 7: 358 instruction lines, top instruction 14.290 %
  - slot 8: 123 instruction lines, top instruction 25.000 %
  - slot 2: missing (perf annotate produced nothing for 'copy<(*mut u8, usize)>' on growmix-mi (inlined or munged name): The target/p320-slot/perf/runs/growmix-mi.16.perf.data data has no samples!)
  - slot 4: missing (perf annotate produced nothing for 'mi_page_malloc_zero' on growmix-mi (inlined or munged name): The target/p320-slot/perf/runs/growmix-mi.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'log_size' on growmix-mi (inlined or munged name): The target/p320-slot/perf/runs/growmix-mi.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'mi_theap_malloc_zero_aligned_at' on growmix-mi (inlined or munged name): The target/p320-slot/perf/runs/growmix-mi.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `mi_page_queue_find_free_ex`, 358 instructions disassembled
  - slot 8: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 32908835, 913 positions, hottest position Ir 365505 at ('83830', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 19737270, 54 positions, hottest position Ir 365505 at ('55539', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 16447725, 45 positions, hottest position Ir 365505 at ('58660', '0')
  - slot 4: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 12792675, 35 positions, hottest position Ir 365505 at ('47135', '145')
  - slot 5: fn `mi_page_queue_find_free_ex` in `???`: self Ir 11114322, 123 positions, hottest position Ir 253143 at ('67533', '0')
  - slot 6: fn `mi_free` in `???`: self Ir 7368126, 40 positions, hottest position Ir 365506 at ('52942', '0')
  - slot 7: fn `mi_theap_malloc_aligned` in `???`: self Ir 6721695, 25 positions, hottest position Ir 365505 at ('55778', '0')
  - slot 8: fn `_mi_malloc_generic` in `???`: self Ir 5509995, 69 positions, hottest position Ir 110168 at ('100110', '0')

### regrow
#### regrow/sefer
- 6111 samples over 790 leaf symbols; unknown FRAME OCCURRENCES 61 of 141618 frames (0.04% frame share); unknown-LEAF samples 0 of 6111 samples (0.00% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 67.76%, kernel 32.24%; samples whose stack crosses the page-fault path: 1674 (27.39%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `<g1_wild_judge::enabled::Run>::free+0x21` | 1527 | 24.99% | 36.88% | 0.00% |
| 2 | `kernel_init_pages+0x3a` | 1188 | 19.44% | 0.00% | 60.30% |
| 3 | `runtime+0xeb` | 811 | 13.27% | 19.58% | 0.00% |
| 4 | `write<u8>+0x122` | 140 | 2.29% | 3.38% | 0.00% |
| 5 | `write<u8>+0x11c` | 121 | 1.98% | 2.92% | 0.00% |
| 6 | `<g1_wild_judge::enabled::Run>::alloc+0x19b` | 101 | 1.65% | 2.44% | 0.00% |
| 7 | `do_user_addr_fault+0xc8` | 85 | 1.39% | 0.00% | 4.31% |
| 8 | `alloc_with_class+0x95` | 72 | 1.18% | 1.74% | 0.00% |
| 9 | `g1_wild_judge::enabled::a_alloc+0xb5` | 65 | 1.06% | 1.57% | 0.00% |
| 10 | `_raw_spin_unlock_irqrestore+0x21` | 63 | 1.03% | 0.00% | 3.20% |
| 11 | `free_unref_folios+0x5bb` | 35 | 0.57% | 0.00% | 1.78% |
| 12 | `alloc_with_class+0x84` | 29 | 0.47% | 0.70% | 0.00% |
| 13 | `__rmqueue_pcplist+0x61` | 24 | 0.39% | 0.00% | 1.22% |
| 14 | `<g1_wild_judge::enabled::Run>::alloc+0x7c` | 22 | 0.36% | 0.53% | 0.00% |
| 15 | `log_size+0xf5f` | 21 | 0.34% | 0.51% | 0.00% |
| 16 | `next+0x2878` | 21 | 0.34% | 0.51% | 0.00% |
| 17 | `alloc_with_class+0xad` | 20 | 0.33% | 0.48% | 0.00% |
| 18 | `exp@@GLIBC_2.29+0xb1` | 19 | 0.31% | 0.46% | 0.00% |
| 19 | `next+0xef0` | 18 | 0.29% | 0.43% | 0.00% |
| 20 | `<g1_wild_judge::enabled::Run>::alloc+0x1b0` | 17 | 0.28% | 0.41% | 0.00% |
| 21 | `exp@@GLIBC_2.29+0xbf` | 17 | 0.28% | 0.41% | 0.00% |
| 22 | `<g1_wild_judge::enabled::Run>::alloc+0x1` | 15 | 0.25% | 0.36% | 0.00% |
| 23 | `exp@@GLIBC_2.29+0x0` | 15 | 0.25% | 0.36% | 0.00% |
| 24 | `grow_mix+0x2865` | 15 | 0.25% | 0.36% | 0.00% |
| 25 | `kind_at+0x50f` | 15 | 0.25% | 0.36% | 0.00% |

Parsed `perf report` top rows (57 rows parsed, dso/symbol as reported):
- 25.96% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                  -      -`
- 19.95% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                    -      -`
- 9.29% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                                 -      -`
- 9.29% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_drain_freelist_batch     -      -`
- 5.19% `fp` `[.] g1_wild_judge::enabled::run_main                                                                     -      -`
- 3.01% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                      -      -`
- 2.73% `libm.so.6` `[.] exp@@GLIBC_2.29                                                                                      -      -`
- 1.64% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl  -      -`
- 1.64% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal         -      -`
- 1.37% `[kernel.kallsyms]` `[k] do_user_addr_fault                                                                                   -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 3/8 present, 5 missing.
  - slot 1: 655 instruction lines, top instruction 96.840 %
  - slot 4: 123 instruction lines, top instruction 47.060 %
  - slot 6: 100 instruction lines, top instruction 30.000 %
  - slot 2: missing (perf annotate produced nothing for 'runtime' on regrow-sefer (inlined or munged name): The target/p320-slot/perf/runs/regrow-sefer.16.perf.data data has no samples!)
  - slot 3: missing (perf annotate produced nothing for 'write<u8>' on regrow-sefer (inlined or munged name): The target/p320-slot/perf/runs/regrow-sefer.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'alloc_with_class' on regrow-sefer (inlined or munged name): The target/p320-slot/perf/runs/regrow-sefer.16.perf.data data has no samples!)
  - slot 7: missing (perf annotate produced nothing for 'log_size' on regrow-sefer (inlined or munged name): The target/p320-slot/perf/runs/regrow-sefer.16.perf.data data has no samples!)
  - slot 8: missing (perf annotate produced nothing for 'grow_mix' on regrow-sefer (inlined or munged name): The target/p320-slot/perf/runs/regrow-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `None`, 0 instructions disassembled
  - slot 8: symbol `None`, 0 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 19039603, 1021 positions, hottest position Ir 182510 at ('117881', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 14826402, 54 positions, hottest position Ir 274563 at ('61882', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 12355335, 45 positions, hottest position Ir 274563 at ('96569', '0')
  - slot 4: fn `g1_wild_judge::enabled::a_dealloc` in `???`: self Ir 10288070, 53 positions, hottest position Ir 274563 at ('82052', '0')
  - slot 5: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 9335142, 34 positions, hottest position Ir 274563 at ('47375', '15')
  - slot 6: fn `g1_wild_judge::enabled::a_alloc` in `???`: self Ir 8957591, 45 positions, hottest position Ir 274563 at ('70382', '0')
  - slot 7: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal` in `???`: self Ir 6780541, 171 positions, hottest position Ir 273804 at ('83178', '0')
  - slot 8: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl` in `???`: self Ir 6727250, 239 positions, hottest position Ir 146889 at ('103090', '0')

#### regrow/mi
- 5361 samples over 683 leaf symbols; unknown FRAME OCCURRENCES 125 of 120446 frames (0.10% frame share); unknown-LEAF samples 42 of 5361 samples (0.78% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 69.43%, kernel 30.57%; samples whose stack crosses the page-fault path: 1471 (27.44%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `<g1_wild_judge::enabled::Run>::free+0x21` | 1299 | 24.23% | 34.90% | 0.00% |
| 2 | `kernel_init_pages+0x3a` | 1093 | 20.39% | 0.00% | 66.69% |
| 3 | `mi_page_malloc_zero+0x10` | 825 | 15.39% | 22.17% | 0.00% |
| 4 | `do_user_addr_fault+0xc8` | 64 | 1.19% | 0.00% | 3.90% |
| 5 | `_raw_spin_unlock_irqrestore+0x21` | 52 | 0.97% | 0.00% | 3.17% |
| 6 | `mi_theap_page_collect+0x8e` | 45 | 0.84% | 1.21% | 0.00% |
| 7 | `[unknown]` | 42 | 0.78% | 1.13% | 0.00% |
| 8 | `mi_theap_malloc_zero_aligned_at+0x34` | 33 | 0.62% | 0.89% | 0.00% |
| 9 | `<g1_wild_judge::enabled::Run>::alloc+0x1c0` | 31 | 0.58% | 0.83% | 0.00% |
| 10 | `write<u8>+0x122` | 31 | 0.58% | 0.83% | 0.00% |
| 11 | `mi_page_free_list_extend+0x39` | 30 | 0.56% | 0.81% | 0.00% |
| 12 | `exp@@GLIBC_2.29+0xbf` | 29 | 0.54% | 0.78% | 0.00% |
| 13 | `free_unref_folios+0x5bb` | 29 | 0.54% | 0.00% | 1.77% |
| 14 | `log_size+0xf5f` | 22 | 0.41% | 0.59% | 0.00% |
| 15 | `mi_page_free_quick_collect+0x61` | 20 | 0.37% | 0.54% | 0.00% |
| 16 | `mi_theap_malloc_zero_aligned_at+0x53` | 20 | 0.37% | 0.54% | 0.00% |
| 17 | `next+0xef0` | 20 | 0.37% | 0.54% | 0.00% |
| 18 | `log_size+0xf55` | 19 | 0.35% | 0.51% | 0.00% |
| 19 | `mi_malloc_aligned+0x15` | 19 | 0.35% | 0.51% | 0.00% |
| 20 | `mi_page_queue_find_free_ex+0x59` | 19 | 0.35% | 0.51% | 0.00% |
| 21 | `__rmqueue_pcplist+0x61` | 17 | 0.32% | 0.00% | 1.04% |
| 22 | `is_some<g1_wild_judge::enabled::Prof>+0x49` | 15 | 0.28% | 0.40% | 0.00% |
| 23 | `write<(*mut u8, usize)>+0xea7` | 15 | 0.28% | 0.40% | 0.00% |
| 24 | `__rmqueue_pcplist+0x110` | 14 | 0.26% | 0.00% | 0.85% |
| 25 | `_mi_bin_size+0x17` | 14 | 0.26% | 0.38% | 0.00% |

Parsed `perf report` top rows (52 rows parsed, dso/symbol as reported):
- 26.93% `[kernel.kallsyms]` `[k] kernel_init_pages                        -      -`
- 25.08% `fp` `[.] <g1_wild_judge::enabled::Run>::free      -      -`
- 12.07% `fp` `[.] _mi_page_malloc_zero                     -      -`
- 5.57% `fp` `[.] g1_wild_judge::enabled::run_main         -      -`
- 2.79% `libm.so.6` `[.] exp@@GLIBC_2.29                          -      -`
- 2.17% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc     -      -`
- 2.17% `fp` `[.] mi_page_queue_find_free_ex               -      -`
- 1.55% `fp` `[.] mi_find_page                             -      -`
- 1.55% `fp` `[.] mi_free                                  -      -`
- 1.55% `fp` `[.] mi_theap_malloc_aligned                  -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 1: 655 instruction lines, top instruction 93.830 %
  - slot 3: 100 instruction lines, top instruction 11.110 %
  - slot 4: 123 instruction lines, top instruction 42.860 %
  - slot 7: 358 instruction lines, top instruction 42.860 %
  - slot 2: missing (perf annotate produced nothing for 'mi_page_malloc_zero' on regrow-mi (inlined or munged name): The target/p320-slot/perf/runs/regrow-mi.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'log_size' on regrow-mi (inlined or munged name): The target/p320-slot/perf/runs/regrow-mi.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'mi_theap_malloc_zero_aligned_at' on regrow-mi (inlined or munged name): The target/p320-slot/perf/runs/regrow-mi.16.perf.data data has no samples!)
  - slot 8: missing (perf annotate produced nothing for 'grow_mix' on regrow-mi (inlined or munged name): The target/p320-slot/perf/runs/regrow-mi.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `mi_page_queue_find_free_ex`, 358 instructions disassembled
  - slot 8: symbol `None`, 0 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 19039609, 1016 positions, hottest position Ir 182510 at ('73394', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 14826402, 54 positions, hottest position Ir 274563 at ('94478', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 12355335, 45 positions, hottest position Ir 274563 at ('56677', '0')
  - slot 4: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 9609705, 35 positions, hottest position Ir 274563 at ('47369', '15')
  - slot 5: fn `mi_page_queue_find_free_ex` in `???`: self Ir 6182782, 252 positions, hottest position Ir 136444 at ('49497', '0')
  - slot 6: fn `mi_free` in `???`: self Ir 5543759, 40 positions, hottest position Ir 274564 at ('52119', '0')
  - slot 7: fn `mi_theap_malloc_aligned` in `???`: self Ir 5056631, 25 positions, hottest position Ir 274563 at ('94717', '0')
  - slot 8: fn `_mi_malloc_generic` in `???`: self Ir 3961741, 69 positions, hottest position Ir 79212 at ('77631', '0')

### wild
#### wild/sefer
- 6732 samples over 901 leaf symbols; unknown FRAME OCCURRENCES 63 of 132264 frames (0.05% frame share); unknown-LEAF samples 1 of 6732 samples (0.01% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 85.00%, kernel 15.00%; samples whose stack crosses the page-fault path: 713 (10.59%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `write<u8>+0x11c` | 555 | 8.24% | 9.70% | 0.00% |
| 2 | `alloc_with_class+0x95` | 258 | 3.83% | 4.51% | 0.00% |
| 3 | `kernel_init_pages+0x3a` | 233 | 3.46% | 0.00% | 23.07% |
| 4 | `g1_wild_judge::enabled::a_alloc+0xb5` | 217 | 3.22% | 3.79% | 0.00% |
| 5 | `lane_second_accept+0x7a` | 166 | 2.47% | 2.90% | 0.00% |
| 6 | `alloc_with_class+0x84` | 133 | 1.98% | 2.32% | 0.00% |
| 7 | `<g1_wild_judge::enabled::Run>::free+0x21` | 128 | 1.90% | 2.24% | 0.00% |
| 8 | `write<u8>+0x122` | 116 | 1.72% | 2.03% | 0.00% |
| 9 | `lane_second_accept+0x6f` | 107 | 1.59% | 1.87% | 0.00% |
| 10 | `exp@@GLIBC_2.29+0x0` | 104 | 1.54% | 1.82% | 0.00% |
| 11 | `log_size+0x192` | 100 | 1.49% | 1.75% | 0.00% |
| 12 | `runtime+0x1407` | 99 | 1.47% | 1.73% | 0.00% |
| 13 | `do_user_addr_fault+0xc8` | 93 | 1.38% | 0.00% | 9.21% |
| 14 | `exp@@GLIBC_2.29+0xbf` | 72 | 1.07% | 1.26% | 0.00% |
| 15 | `log_size+0x1a6` | 70 | 1.04% | 1.22% | 0.00% |
| 16 | `log_size+0x19e` | 68 | 1.01% | 1.19% | 0.00% |
| 17 | `asuint64+0x4` | 66 | 0.98% | 1.15% | 0.00% |
| 18 | `_raw_spin_unlock_irqrestore+0x21` | 63 | 0.94% | 0.00% | 6.24% |
| 19 | `push_mut<(*mut u8, usize), alloc::alloc::Global>+0xf0` | 61 | 0.91% | 1.07% | 0.00% |
| 20 | `sefer_registry::registry::heap_core::free::dealloc_fast::lane_bank_chance+0x4` | 60 | 0.89% | 1.05% | 0.00% |
| 21 | `alloc_with_class+0xad` | 57 | 0.85% | 1.00% | 0.00% |
| 22 | `log_size+0x188` | 57 | 0.85% | 1.00% | 0.00% |
| 23 | `dealloc_fast+0x4e` | 55 | 0.82% | 0.96% | 0.00% |
| 24 | `push_mut<(*mut u8, usize), alloc::alloc::Global>+0x1e5` | 54 | 0.80% | 0.94% | 0.00% |
| 25 | `exp@@GLIBC_2.29+0xb1` | 51 | 0.76% | 0.89% | 0.00% |

Parsed `perf report` top rows (49 rows parsed, dso/symbol as reported):
- 14.25% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                      -      -`
- 13.30% `fp` `[.] g1_wild_judge::enabled::burst                                                                        -      -`
- 11.88% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                                 -      -`
- 9.03% `libm.so.6` `[.] exp@@GLIBC_2.29                                                                                      -      -`
- 8.55% `fp` `[.] sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance                          -      -`
- 7.13% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                  -      -`
- 5.94% `fp` `[.] g1_wild_judge::enabled::run_main                                                                     -      -`
- 4.51% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                    -      -`
- 4.28% `fp` `[.] g1_wild_judge::enabled::a_dealloc                                                                    -      -`
- 2.85% `fp` `[.] sefer_registry::registry::heap_core::free::dealloc_fast::lane_bank_chance                            -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 4: 100 instruction lines, top instruction 15.790 %
  - slot 6: 655 instruction lines, top instruction 23.330 %
  - slot 7: 99 instruction lines, top instruction 20.000 %
  - slot 8: 123 instruction lines, top instruction 48.000 %
  - slot 1: missing (perf annotate produced nothing for 'write<u8>' on wild-sefer (inlined or munged name): The target/p320-slot/perf/runs/wild-sefer.16.perf.data data has no samples!)
  - slot 2: missing (perf annotate produced nothing for 'alloc_with_class' on wild-sefer (inlined or munged name): The target/p320-slot/perf/runs/wild-sefer.16.perf.data data has no samples!)
  - slot 3: missing (perf annotate produced nothing for 'lane_second_accept' on wild-sefer (inlined or munged name): The target/p320-slot/perf/runs/wild-sefer.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'log_size' on wild-sefer (inlined or munged name): The target/p320-slot/perf/runs/wild-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `None`, 0 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 7: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 8: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `g1_wild_judge::enabled::burst` in `???`: self Ir 23963942, 140 positions, hottest position Ir 341286 at ('64460', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 18882288, 54 positions, hottest position Ir 349672 at ('85547', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 15735996, 50 positions, hottest position Ir 349672 at ('51586', '0')
  - slot 4: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 11889766, 34 positions, hottest position Ir 349699 at ('448', '15')
  - slot 5: fn `g1_wild_judge::enabled::a_alloc` in `???`: self Ir 11402150, 50 positions, hottest position Ir 349672 at ('97476', '0')
  - slot 6: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 10393912, 1016 positions, hottest position Ir 250000 at ('80526', '0')
  - slot 7: fn `g1_wild_judge::enabled::a_dealloc` in `???`: self Ir 9899133, 57 positions, hottest position Ir 349672 at ('121236', '0')
  - slot 8: fn `sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance` in `???`: self Ir 9040408, 45 positions, hottest position Ir 222092 at ('103021', '0')

#### wild/mi
- 5620 samples over 547 leaf symbols; unknown FRAME OCCURRENCES 85 of 111505 frames (0.08% frame share); unknown-LEAF samples 13 of 5620 samples (0.23% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 82.65%, kernel 17.35%; samples whose stack crosses the page-fault path: 887 (15.78%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 800 | 14.23% | 0.00% | 82.05% |
| 2 | `mi_page_malloc_zero+0x10` | 581 | 10.34% | 12.51% | 0.00% |
| 3 | `mi_theap_malloc_zero_aligned_at+0x34` | 173 | 3.08% | 3.72% | 0.00% |
| 4 | `mi_free_ex+0x31` | 133 | 2.37% | 2.86% | 0.00% |
| 5 | `_mi_page_malloc_zero+0x24` | 124 | 2.21% | 2.67% | 0.00% |
| 6 | `exp@@GLIBC_2.29+0xbf` | 116 | 2.06% | 2.50% | 0.00% |
| 7 | `log_size+0x19e` | 107 | 1.90% | 2.30% | 0.00% |
| 8 | `runtime+0x1407` | 102 | 1.81% | 2.20% | 0.00% |
| 9 | `log_size+0x1a6` | 93 | 1.65% | 2.00% | 0.00% |
| 10 | `<g1_wild_judge::enabled::Run>::free+0x21` | 91 | 1.62% | 1.96% | 0.00% |
| 11 | `log_size+0x188` | 87 | 1.55% | 1.87% | 0.00% |
| 12 | `log_size+0x192` | 85 | 1.51% | 1.83% | 0.00% |
| 13 | `exp@@GLIBC_2.29+0xb1` | 80 | 1.42% | 1.72% | 0.00% |
| 14 | `exp@@GLIBC_2.29+0x0` | 57 | 1.01% | 1.23% | 0.00% |
| 15 | `g1_wild_judge::enabled::a_dealloc+0x13` | 54 | 0.96% | 1.16% | 0.00% |
| 16 | `asuint64+0x4` | 48 | 0.85% | 1.03% | 0.00% |
| 17 | `mi_free_ex+0x29` | 46 | 0.82% | 0.99% | 0.00% |
| 18 | `mi_free_ex+0x3a` | 44 | 0.78% | 0.95% | 0.00% |
| 19 | `mi_theap_malloc_zero_aligned_at+0x37` | 44 | 0.78% | 0.95% | 0.00% |
| 20 | `mi_page_malloc_zero+0xb` | 43 | 0.77% | 0.93% | 0.00% |
| 21 | `write<u8>+0x122` | 41 | 0.73% | 0.88% | 0.00% |
| 22 | `2]>+0x91` | 40 | 0.71% | 0.86% | 0.00% |
| 23 | `clamp+0x1c1` | 40 | 0.71% | 0.86% | 0.00% |
| 24 | `exp@@GLIBC_2.29+0xa8` | 40 | 0.71% | 0.86% | 0.00% |
| 25 | `write<u8>+0x11c` | 40 | 0.71% | 0.86% | 0.00% |

Parsed `perf report` top rows (32 rows parsed, dso/symbol as reported):
- 15.61% `[kernel.kallsyms]` `[k] kernel_init_pages                     -      -`
- 15.32% `fp` `[.] g1_wild_judge::enabled::burst         -      -`
- 10.98% `fp` `[.] _mi_page_malloc_zero                  -      -`
- 10.12% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc  -      -`
- 9.25% `libm.so.6` `[.] exp@@GLIBC_2.29                       -      -`
- 8.09% `fp` `[.] mi_free                               -      -`
- 7.23% `fp` `[.] <g1_wild_judge::enabled::Run>::free   -      -`
- 4.91% `fp` `[.] g1_wild_judge::enabled::run_main      -      -`
- 4.34% `fp` `[.] mi_theap_malloc_aligned               -      -`
- 3.76% `fp` `[.] g1_wild_judge::enabled::a_dealloc     -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 2: 100 instruction lines, top instruction 18.750 %
  - slot 4: 655 instruction lines, top instruction 16.000 %
  - slot 7: 123 instruction lines, top instruction 11.430 %
  - slot 8: 35 instruction lines, top instruction 78.950 %
  - slot 1: missing (perf annotate produced nothing for 'mi_page_malloc_zero' on wild-mi (inlined or munged name): The target/p320-slot/perf/runs/wild-mi.16.perf.data data has no samples!)
  - slot 3: missing (perf annotate produced nothing for 'log_size' on wild-mi (inlined or munged name): The target/p320-slot/perf/runs/wild-mi.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'mi_theap_malloc_zero_aligned_at' on wild-mi (inlined or munged name): The target/p320-slot/perf/runs/wild-mi.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'mi_free_ex' on wild-mi (inlined or munged name): The target/p320-slot/perf/runs/wild-mi.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `None`, 0 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 8: symbol `_mi_page_malloc_zero`, 34 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `g1_wild_judge::enabled::burst` in `???`: self Ir 23963942, 140 positions, hottest position Ir 341286 at ('64738', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 18882288, 54 positions, hottest position Ir 349672 at ('87961', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 15735996, 50 positions, hottest position Ir 349672 at ('71305', '0')
  - slot 4: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 11889766, 34 positions, hottest position Ir 349699 at ('47245', '15')
  - slot 5: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 10393918, 1011 positions, hottest position Ir 250000 at ('77031', '0')
  - slot 6: fn `mi_theap_malloc_aligned` in `???`: self Ir 7315318, 25 positions, hottest position Ir 349672 at ('88200', '0')
  - slot 7: fn `mi_free` in `???`: self Ir 6997244, 40 positions, hottest position Ir 349699 at ('65338', '0')
  - slot 8: fn `_mi_page_malloc_zero` in `???`: self Ir 3837174, 11 positions, hottest position Ir 348834 at ('110983', '0')

### phase
#### phase/sefer
- 23795 samples over 1329 leaf symbols; unknown FRAME OCCURRENCES 179 of 447743 frames (0.04% frame share); unknown-LEAF samples 3 of 23795 samples (0.01% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 93.54%, kernel 6.46%; samples whose stack crosses the page-fault path: 956 (4.02%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `write<u8>+0x11c` | 2773 | 11.65% | 12.46% | 0.00% |
| 2 | `<g1_wild_judge::enabled::Run>::free+0x21` | 1273 | 5.35% | 5.72% | 0.00% |
| 3 | `alloc_with_class+0x95` | 1200 | 5.04% | 5.39% | 0.00% |
| 4 | `g1_wild_judge::enabled::a_alloc+0xb5` | 969 | 4.07% | 4.35% | 0.00% |
| 5 | `alloc_with_class+0x84` | 629 | 2.64% | 2.83% | 0.00% |
| 6 | `dealloc_fast+0x71` | 603 | 2.53% | 2.71% | 0.00% |
| 7 | `kernel_init_pages+0x3a` | 589 | 2.48% | 0.00% | 38.32% |
| 8 | `exp@@GLIBC_2.29+0xbf` | 451 | 1.90% | 2.03% | 0.00% |
| 9 | `log_size+0x192` | 441 | 1.85% | 1.98% | 0.00% |
| 10 | `write<u8>+0x122` | 418 | 1.76% | 1.88% | 0.00% |
| 11 | `log_size+0x19e` | 346 | 1.45% | 1.55% | 0.00% |
| 12 | `alloc_with_class+0xad` | 303 | 1.27% | 1.36% | 0.00% |
| 13 | `log_size+0x1a6` | 297 | 1.25% | 1.33% | 0.00% |
| 14 | `dealloc_fast+0xba` | 296 | 1.24% | 1.33% | 0.00% |
| 15 | `log_size+0x188` | 291 | 1.22% | 1.31% | 0.00% |
| 16 | `exp@@GLIBC_2.29+0x0` | 289 | 1.21% | 1.30% | 0.00% |
| 17 | `exp@@GLIBC_2.29+0xb1` | 216 | 0.91% | 0.97% | 0.00% |
| 18 | `dealloc_fast+0x4e` | 202 | 0.85% | 0.91% | 0.00% |
| 19 | `asuint64+0x4` | 201 | 0.84% | 0.90% | 0.00% |
| 20 | `log_size+0x1a9` | 200 | 0.84% | 0.90% | 0.00% |
| 21 | `runtime+0xeb` | 182 | 0.76% | 0.82% | 0.00% |
| 22 | `exp@@GLIBC_2.29+0x66` | 181 | 0.76% | 0.81% | 0.00% |
| 23 | `alloc_with_class+0x89` | 179 | 0.75% | 0.80% | 0.00% |
| 24 | `{closure#1}+0x18` | 171 | 0.72% | 0.77% | 0.00% |
| 25 | `exp@@GLIBC_2.29+0x31` | 168 | 0.71% | 0.75% | 0.00% |

Parsed `perf report` top rows (61 rows parsed, dso/symbol as reported):
- 22.18% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                                 -      -`
- 19.73% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                      -      -`
- 14.88% `fp` `[.] g1_wild_judge::enabled::burst                                                                        -      -`
- 9.90% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                  -      -`
- 8.60% `fp` `[.] g1_wild_judge::enabled::a_dealloc                                                                    -      -`
- 8.40% `libm.so.6` `[.] exp@@GLIBC_2.29                                                                                      -      -`
- 3.48% `fp` `[.] g1_wild_judge::enabled::run_main                                                                     -      -`
- 2.73% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                    -      -`
- 1.64% `fp` `[.] <sefer_registry::registry::heap_core::core::HeapCore>::refill_magazine_miss                          -      -`
- 1.50% `fp` `[.] <sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_park                            -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 3: 655 instruction lines, top instruction 46.210 %
  - slot 4: 100 instruction lines, top instruction 19.510 %
  - slot 7: 99 instruction lines, top instruction 29.410 %
  - slot 8: 123 instruction lines, top instruction 57.230 %
  - slot 1: missing (perf annotate produced nothing for 'write<u8>' on phase-sefer (inlined or munged name): The target/p320-slot/perf/runs/phase-sefer.16.perf.data data has no samples!)
  - slot 2: missing (perf annotate produced nothing for 'alloc_with_class' on phase-sefer (inlined or munged name): The target/p320-slot/perf/runs/phase-sefer.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'log_size' on phase-sefer (inlined or munged name): The target/p320-slot/perf/runs/phase-sefer.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'dealloc_fast' on phase-sefer (inlined or munged name): The target/p320-slot/perf/runs/phase-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `None`, 0 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 8: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `g1_wild_judge::enabled::burst` in `???`: self Ir 262343348, 140 positions, hottest position Ir 3736224 at ('128065', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 206347122, 54 positions, hottest position Ir 3821243 at ('58761', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 171956105, 50 positions, hottest position Ir 3821243 at ('90165', '0')
  - slot 4: fn `g1_wild_judge::enabled::a_dealloc` in `???`: self Ir 162692125, 57 positions, hottest position Ir 3821243 at ('62755', '0')
  - slot 5: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 133981750, 35 positions, hottest position Ir 3828050 at ('46494', '230')
  - slot 6: fn `g1_wild_judge::enabled::a_alloc` in `???`: self Ir 124751985, 50 positions, hottest position Ir 3821243 at ('67877', '0')
  - slot 7: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 18764796, 1323 positions, hottest position Ir 250000 at ('80758', '0')
  - slot 8: fn `<sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_park` in `???`: self Ir 13935143, 127 positions, hottest position Ir 231703 at ('119547', '0')

#### phase/mi
- 20628 samples over 911 leaf symbols; unknown FRAME OCCURRENCES 165 of 370830 frames (0.04% frame share); unknown-LEAF samples 83 of 20628 samples (0.40% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 94.31%, kernel 5.69%; samples whose stack crosses the page-fault path: 1060 (5.14%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `mi_page_malloc_zero+0x10` | 2725 | 13.21% | 14.01% | 0.00% |
| 2 | `kernel_init_pages+0x3a` | 954 | 4.62% | 0.00% | 81.33% |
| 3 | `<g1_wild_judge::enabled::Run>::free+0x21` | 790 | 3.83% | 4.06% | 0.00% |
| 4 | `mi_theap_malloc_zero_aligned_at+0x34` | 731 | 3.54% | 3.76% | 0.00% |
| 5 | `mi_free_ex+0x31` | 567 | 2.75% | 2.91% | 0.00% |
| 6 | `_mi_page_malloc_zero+0x24` | 433 | 2.10% | 2.23% | 0.00% |
| 7 | `log_size+0x192` | 426 | 2.07% | 2.19% | 0.00% |
| 8 | `exp@@GLIBC_2.29+0xbf` | 425 | 2.06% | 2.18% | 0.00% |
| 9 | `log_size+0x19e` | 408 | 1.98% | 2.10% | 0.00% |
| 10 | `log_size+0x1a6` | 341 | 1.65% | 1.75% | 0.00% |
| 11 | `log_size+0x188` | 302 | 1.46% | 1.55% | 0.00% |
| 12 | `mi_free_ex+0x29` | 271 | 1.31% | 1.39% | 0.00% |
| 13 | `exp@@GLIBC_2.29+0x0` | 264 | 1.28% | 1.36% | 0.00% |
| 14 | `exp@@GLIBC_2.29+0xb1` | 263 | 1.27% | 1.35% | 0.00% |
| 15 | `write<u8>+0x122` | 232 | 1.12% | 1.19% | 0.00% |
| 16 | `g1_wild_judge::enabled::a_dealloc+0x13` | 210 | 1.02% | 1.08% | 0.00% |
| 17 | `write<u8>+0x11c` | 208 | 1.01% | 1.07% | 0.00% |
| 18 | `log_size+0x1a9` | 194 | 0.94% | 1.00% | 0.00% |
| 19 | `mi_theap_malloc_zero_aligned_at+0x37` | 194 | 0.94% | 1.00% | 0.00% |
| 20 | `asuint64+0x4` | 191 | 0.93% | 0.98% | 0.00% |
| 21 | `mi_page_malloc_zero+0xb` | 180 | 0.87% | 0.93% | 0.00% |
| 22 | `exp@@GLIBC_2.29+0xa8` | 171 | 0.83% | 0.88% | 0.00% |
| 23 | `<g1_wild_judge::enabled::Run>::free+0x28` | 161 | 0.78% | 0.83% | 0.00% |
| 24 | `mi_free_ex+0x3a` | 161 | 0.78% | 0.83% | 0.00% |
| 25 | `mi_page_malloc_zero+0x8` | 159 | 0.77% | 0.82% | 0.00% |

Parsed `perf report` top rows (46 rows parsed, dso/symbol as reported):
- 17.61% `fp` `[.] g1_wild_judge::enabled::burst              -      -`
- 17.15% `fp` `[.] _mi_page_malloc_zero                       -      -`
- 13.81% `libm.so.6` `[.] exp@@GLIBC_2.29                            -      -`
- 9.62% `fp` `[.] <g1_wild_judge::enabled::Run>::free        -      -`
- 9.62% `fp` `[.] mi_free                                    -      -`
- 8.07% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc       -      -`
- 5.51% `fp` `[.] mi_theap_malloc_aligned                    -      -`
- 4.81% `[kernel.kallsyms]` `[k] kernel_init_pages                          -      -`
- 3.18% `fp` `[.] g1_wild_judge::enabled::run_main           -      -`
- 2.95% `fp` `[.] g1_wild_judge::enabled::a_dealloc          -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 2: 100 instruction lines, top instruction 15.730 %
  - slot 4: 655 instruction lines, top instruction 36.290 %
  - slot 7: 123 instruction lines, top instruction 14.420 %
  - slot 8: 77 instruction lines, top instruction 21.050 %
  - slot 1: missing (perf annotate produced nothing for 'mi_page_malloc_zero' on phase-mi (inlined or munged name): The target/p320-slot/perf/runs/phase-mi.16.perf.data data has no samples!)
  - slot 3: missing (perf annotate produced nothing for 'log_size' on phase-mi (inlined or munged name): The target/p320-slot/perf/runs/phase-mi.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'mi_theap_malloc_zero_aligned_at' on phase-mi (inlined or munged name): The target/p320-slot/perf/runs/phase-mi.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'mi_free_ex' on phase-mi (inlined or munged name): The target/p320-slot/perf/runs/phase-mi.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `None`, 0 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 8: symbol `g1_wild_judge::enabled::a_dealloc`, 76 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `g1_wild_judge::enabled::burst` in `???`: self Ir 262343348, 140 positions, hottest position Ir 3736224 at ('93026', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 206347122, 54 positions, hottest position Ir 3821243 at ('89367', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 171956105, 50 positions, hottest position Ir 3821243 at ('72677', '0')
  - slot 4: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 133981750, 35 positions, hottest position Ir 3828050 at ('45883', '296')
  - slot 5: fn `mi_theap_malloc_aligned` in `???`: self Ir 79871439, 25 positions, hottest position Ir 3821243 at ('89606', '0')
  - slot 6: fn `mi_free` in `???`: self Ir 76716180, 40 positions, hottest position Ir 3826523 at ('66129', '0')
  - slot 7: fn `_mi_page_malloc_zero` in `???`: self Ir 41935751, 11 positions, hottest position Ir 3812341 at ('92751', '0')
  - slot 8: fn `g1_wild_judge::enabled::a_alloc` in `???`: self Ir 34391187, 9 positions, hottest position Ir 3821243 at ('106116', '0')

### grow1k (control)
#### grow1k/sefer
- 3677 samples over 625 leaf symbols; unknown FRAME OCCURRENCES 45 of 113905 frames (0.04% frame share); unknown-LEAF samples 2 of 3677 samples (0.05% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 26.49%, kernel 73.51%; samples whose stack crosses the page-fault path: 2357 (64.10%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 2007 | 54.58% | 0.00% | 74.25% |
| 2 | `<g1_wild_judge::enabled::Run>::free+0x21` | 99 | 2.69% | 10.16% | 0.00% |
| 3 | `_raw_spin_unlock_irqrestore+0x21` | 54 | 1.47% | 0.00% | 2.00% |
| 4 | `dealloc_fast+0x71` | 50 | 1.36% | 5.13% | 0.00% |
| 5 | `free_unref_folios+0x5bb` | 42 | 1.14% | 0.00% | 1.55% |
| 6 | `g1_wild_judge::enabled::a_alloc+0xb5` | 39 | 1.06% | 4.00% | 0.00% |
| 7 | `do_user_addr_fault+0xc8` | 36 | 0.98% | 0.00% | 1.33% |
| 8 | `write<u8>+0x11c` | 36 | 0.98% | 3.70% | 0.00% |
| 9 | `__rmqueue_pcplist+0x110` | 24 | 0.65% | 0.00% | 0.89% |
| 10 | `alloc_with_class+0x95` | 23 | 0.63% | 2.36% | 0.00% |
| 11 | `dealloc_fast+0xba` | 20 | 0.54% | 2.05% | 0.00% |
| 12 | `kind_at+0x50f` | 20 | 0.54% | 2.05% | 0.00% |
| 13 | `dealloc_fast+0x66` | 18 | 0.49% | 1.85% | 0.00% |
| 14 | `free_unref_folios+0x5b7` | 18 | 0.49% | 0.00% | 0.67% |
| 15 | `issue_tile+0x87c` | 18 | 0.49% | 1.85% | 0.00% |
| 16 | `write<core::ptr::Unaligned<*mut u8>>+0x245` | 17 | 0.46% | 1.75% | 0.00% |
| 17 | `dealloc_fast+0x4e` | 16 | 0.44% | 1.64% | 0.00% |
| 18 | `2]>+0x95` | 13 | 0.35% | 1.33% | 0.00% |
| 19 | `dealloc_fast+0x99` | 13 | 0.35% | 1.33% | 0.00% |
| 20 | `linear_scan+0x524` | 13 | 0.35% | 1.33% | 0.00% |
| 21 | `<g1_wild_judge::enabled::Run>::alloc+0x88` | 11 | 0.30% | 1.13% | 0.00% |
| 22 | `__rmqueue_pcplist+0x61` | 11 | 0.30% | 0.00% | 0.41% |
| 23 | `g1_wild_judge::enabled::a_alloc+0x18` | 11 | 0.30% | 1.13% | 0.00% |
| 24 | `kernel_init_pages+0x3c` | 11 | 0.30% | 0.00% | 0.41% |
| 25 | `write<u8>+0x122` | 11 | 0.30% | 1.13% | 0.00% |

Parsed `perf report` top rows (42 rows parsed, dso/symbol as reported):
- 48.90% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                    -      -`
- 6.61% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                  -      -`
- 5.29% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                      -      -`
- 4.41% `fp` `[.] g1_wild_judge::enabled::a_dealloc                                                                    -      -`
- 3.96% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch              -      -`
- 3.52% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                                 -      -`
- 3.52% `fp` `[.] g1_wild_judge::enabled::run_main                                                                     -      -`
- 2.64% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl  -      -`
- 1.76% `[kernel.kallsyms]` `[k] __rmqueue_pcplist                                                                                    -      -`
- 1.76% `[kernel.kallsyms]` `[k] _raw_spin_unlock_irqrestore                                                                          -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 1: 655 instruction lines, top instruction 33.330 %
  - slot 3: 99 instruction lines, top instruction 41.670 %
  - slot 4: 123 instruction lines, top instruction 25.000 %
  - slot 7: 758 instruction lines, top instruction 22.220 %
  - slot 2: missing (perf annotate produced nothing for 'dealloc_fast' on grow1k-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow1k-sefer.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'write<u8>' on grow1k-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow1k-sefer.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'alloc_with_class' on grow1k-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow1k-sefer.16.perf.data data has no samples!)
  - slot 8: missing (perf annotate produced nothing for ' 2]>' on grow1k-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow1k-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 4: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch`, 755 instructions disassembled
  - slot 8: symbol `None`, 0 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 14155776, 54 positions, hottest position Ir 262144 at ('72838', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 11796480, 45 positions, hottest position Ir 262144 at ('67639', '0')
  - slot 3: fn `g1_wild_judge::enabled::a_dealloc` in `???`: self Ir 11169785, 53 positions, hottest position Ir 262144 at ('57802', '0')
  - slot 4: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch` in `???`: self Ir 9760788, 205 positions, hottest position Ir 262144 at ('89854', '0')
  - slot 5: fn `g1_wild_judge::enabled::a_alloc` in `???`: self Ir 8552456, 45 positions, hottest position Ir 262144 at ('85301', '0')
  - slot 6: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl` in `???`: self Ir 6394733, 198 positions, hottest position Ir 125825 at ('49094', '0')
  - slot 7: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal` in `???`: self Ir 6296035, 164 positions, hottest position Ir 262212 at ('64661', '0')
  - slot 8: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 4986155, 899 positions, hottest position Ir 262144 at ('96154', '0')

#### grow1k/mi
- 3664 samples over 632 leaf symbols; unknown FRAME OCCURRENCES 184 of 112656 frames (0.16% frame share); unknown-LEAF samples 39 of 3664 samples (1.06% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 35.75%, kernel 64.25%; samples whose stack crosses the page-fault path: 2160 (58.95%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 1857 | 50.68% | 0.00% | 78.89% |
| 2 | `<g1_wild_judge::enabled::Run>::free+0x21` | 106 | 2.89% | 8.09% | 0.00% |
| 3 | `_raw_spin_unlock_irqrestore+0x21` | 50 | 1.36% | 0.00% | 2.12% |
| 4 | `free_unref_folios+0x5bb` | 49 | 1.34% | 0.00% | 2.08% |
| 5 | `[unknown]` | 39 | 1.06% | 2.98% | 0.00% |
| 6 | `do_user_addr_fault+0xc8` | 31 | 0.85% | 0.00% | 1.32% |
| 7 | `mi_theap_malloc_zero_aligned_at+0x34` | 31 | 0.85% | 2.37% | 0.00% |
| 8 | `mi_page_malloc_zero+0x10` | 30 | 0.82% | 2.29% | 0.00% |
| 9 | `__rmqueue_pcplist+0x110` | 27 | 0.74% | 0.00% | 1.15% |
| 10 | `mi_free_ex+0x31` | 25 | 0.68% | 1.91% | 0.00% |
| 11 | `g1_wild_judge::enabled::a_alloc+0x18` | 22 | 0.60% | 1.68% | 0.00% |
| 12 | `mi_rep_stosb+0x4d6` | 21 | 0.57% | 1.60% | 0.00% |
| 13 | `mi_free_ex+0x29` | 15 | 0.41% | 1.15% | 0.00% |
| 14 | `mi_page_extend_free.isra.0+0xf2` | 15 | 0.41% | 1.15% | 0.00% |
| 15 | `_mi_page_free_collect+0x47` | 14 | 0.38% | 1.07% | 0.00% |
| 16 | `kernel_init_pages+0x3c` | 14 | 0.38% | 0.00% | 0.59% |
| 17 | `mi_find_page+0x4a` | 13 | 0.35% | 0.99% | 0.00% |
| 18 | `push_mut<*mut u8, alloc::alloc::Global>+0x2694` | 13 | 0.35% | 0.99% | 0.00% |
| 19 | `push_mut<*mut u8, alloc::alloc::Global>+0x26ba` | 13 | 0.35% | 0.99% | 0.00% |
| 20 | `write<u8>+0x122` | 13 | 0.35% | 0.99% | 0.00% |
| 21 | `mi_block_set_nextx+0x40` | 12 | 0.33% | 0.92% | 0.00% |
| 22 | `write<*mut u8>+0x2690` | 12 | 0.33% | 0.92% | 0.00% |
| 23 | `<g1_wild_judge::enabled::Run>::free+0x28` | 10 | 0.27% | 0.76% | 0.00% |
| 24 | `free_unref_folios+0x5b7` | 10 | 0.27% | 0.00% | 0.42% |
| 25 | `mi_page_free_list_extend+0x39` | 10 | 0.27% | 0.76% | 0.00% |

Parsed `perf report` top rows (49 rows parsed, dso/symbol as reported):
- 49.57% `[kernel.kallsyms]` `[k] kernel_init_pages                        -      -`
- 5.60% `fp` `[.] <g1_wild_judge::enabled::Run>::free      -      -`
- 3.88% `fp` `[.] mi_theap_malloc_aligned                  -      -`
- 3.02% `[kernel.kallsyms]` `[k] free_unref_folios                        -      -`
- 3.02% `fp` `[.] mi_free                                  -      -`
- 2.59% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc     -      -`
- 2.59% `fp` `[.] g1_wild_judge::enabled::a_alloc          -      -`
- 2.16% `fp` `[.] mi_find_page                             -      -`
- 1.72% `[kernel.kallsyms]` `[k] __rmqueue_pcplist                        -      -`
- 1.29% `[vdso]` `[.] 0x0000000000000a09                       -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 1: 655 instruction lines, top instruction 76.920 %
  - slot 2: 123 instruction lines, top instruction 16.670 %
  - slot 3: 358 instruction lines, top instruction 33.330 %
  - slot 7: 99 instruction lines, top instruction 16.670 %
  - slot 4: missing (perf annotate produced nothing for 'mi_theap_malloc_zero_aligned_at' on grow1k-mi (inlined or munged name): The target/p320-slot/perf/runs/grow1k-mi.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'mi_page_malloc_zero' on grow1k-mi (inlined or munged name): The target/p320-slot/perf/runs/grow1k-mi.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'mi_free_ex' on grow1k-mi (inlined or munged name): The target/p320-slot/perf/runs/grow1k-mi.16.perf.data data has no samples!)
  - slot 8: missing (perf annotate produced nothing for '[unknown]' on grow1k-mi (inlined or munged name): The target/p320-slot/perf/runs/grow1k-mi.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 3: symbol `mi_page_queue_find_free_ex`, 358 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 8: symbol `None`, 0 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 14155776, 54 positions, hottest position Ir 262144 at ('103018', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 11796480, 45 positions, hottest position Ir 262144 at ('57878', '0')
  - slot 3: fn `mi_page_queue_find_free_ex` in `???`: self Ir 8612615, 123 positions, hottest position Ir 196557 at ('99557', '0')
  - slot 4: fn `mi_theap_malloc_aligned` in `???`: self Ir 5373952, 25 positions, hottest position Ir 262144 at ('103257', '0')
  - slot 5: fn `mi_free` in `???`: self Ir 5296107, 40 positions, hottest position Ir 262145 at ('104801', '0')
  - slot 6: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 4986161, 894 positions, hottest position Ir 262144 at ('50865', '0')
  - slot 7: fn `_mi_malloc_generic` in `???`: self Ir 3277740, 69 positions, hottest position Ir 65536 at ('68196', '0')
  - slot 8: fn `mi_theap_malloc_zero_aligned_at_generic` in `???`: self Ir 3080192, 47 positions, hottest position Ir 65536 at ('67955', '0')

This slot is measurement-only: there is NO preregistered decision
rule and the ratios above are descriptive. The optimization-lever
decision protocol still applies to any lever extracted from the
profiles (docs/perf/ALLOCATOR_LEVER_DECISION_PROTOCOL.md); the
flamegraph-to-OPT method follows docs/PROFILE_FLAMEGRAPHS.md; the
second-pass analysis plan and the limitations of hosted-runner
software sampling are documented in
docs/research/320_profiling_plan.md.
