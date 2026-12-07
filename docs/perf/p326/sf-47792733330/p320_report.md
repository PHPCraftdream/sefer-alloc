# P320 profiling slot — paired G1 judge, cpu-clock flamegraphs, Callgrind fallback

Derived only from the raw JSONL files and machine.txt plus the
supplied folded / perf-report artifacts (parsed here, not merely
linked). One child judge process per launch; the TIMED campaign is
the PLAIN build (no frame pointers), sha256
`d74cbcb41800685950c438570c68d517aaea78a341a447a77fbad69bbd2afdfa`; the PROFILED campaign is the FP
build (`RUSTFLAGS=-C force-frame-pointers=yes` + line tables),
sha256 `58a2737c17ddd7250bad85f2f0ea6e4d0cc47d93fa4ef9faad25db852ae410de`, EVERY launch wrapped as
`perf record -F 1999 -e cpu-clock --call-graph fp` with its own
perf.data (16 per scenario x arm, then collapsed and SUMMED into
one folded file per cell before rendering).

HEAD `791b22a734b17d729251c36730e6a79fcc42d929`, rustc 1.100.1 (20ddd0171 2026-11-25), CPU: AMD EPYC 9V45 96-Core Processor (4 logical cores)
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
| grow64 | sefer | 16 | 9.686 | 3.35544e+07 | 1335110.0 | 36459.5 | 0 |
| grow64 | mi | 16 | 7.835 | 3.35544e+07 | 1189810.0 | 33427.5 | 0 |
| growmix | sefer | 16 | 68.279 | 2.92039e+06 | 1336218.0 | 9698 | 0 |
| growmix | mi | 16 | 53.998 | 2.92039e+06 | 1190284.0 | 6450.5 | 0 |
| regrow | sefer | 16 | 67.221 | 2.19153e+06 | 676728.0 | 8566 | 0 |
| regrow | mi | 16 | 51.222 | 2.19153e+06 | 602810.0 | 6153.5 | 0 |
| wild | sefer | 16 | 13.826 | 8.57346e+06 | 121924.0 | 9082.5 | 0 |
| wild | mi | 16 | 11.105 | 8.57346e+06 | 430858.0 | 738 | 0 |
| phase | sefer | 16 | 10.575 | 3.66267e+07 | 321372.0 | 7030 | 0 |
| phase | mi | 16 | 9.662 | 3.66267e+07 | 559920.0 | 806 | 0 |
| grow1k | sefer | 16 | 38.477 | 2.09715e+06 | 1146088.0 | 4397 | 0 |
| grow1k | mi | 16 | 35.901 | 2.09715e+06 | 1066942.0 | 2708 | 0 |

Paired TIMED ratio sefer/mi of ns/op: per-rep log ratios,
geometric mean with a 95% two-sided Student-t interval (df 15):

| scenario | gm ratio [95% CI] |
|---|---|
| grow64 | 1.2574 [1.2223; 1.2935] (n=16, df=15, t=2.131) |
| growmix | 1.2651 [1.2467; 1.2837] (n=16, df=15, t=2.131) |
| regrow | 1.3135 [1.2471; 1.3834] (n=16, df=15, t=2.131) |
| wild | 1.2107 [1.1631; 1.2603] (n=16, df=15, t=2.131) |
| phase | 1.1148 [1.0866; 1.1437] (n=16, df=15, t=2.131) |
| grow1k (control) | 1.0482 [1.0007; 1.0980] (n=16, df=15, t=2.131) |

PROFILED campaign (FP build under cpu-clock sampling —
these times INCLUDE the profiler overhead and are NOT
comparable with the TIMED table; they exist so every one of
the 16 per-cell launches carries its own perf.data whose
stacks are folded into the per-cell tables below):

| scenario | arm | median ns/op UNDER SAMPLING |
|---|---|---:|
| grow64 | sefer | 10.098 |
| grow64 | mi | 8.066 |
| growmix | sefer | 68.499 |
| growmix | mi | 56.906 |
| regrow | sefer | 66.604 |
| regrow | mi | 54.958 |
| wild | sefer | 13.965 |
| wild | mi | 11.284 |
| phase | sefer | 10.936 |
| phase | mi | 9.799 |
| grow1k | sefer | 38.953 |
| grow1k | mi | 36.043 |

Sampling:

- available: the workflow verified software cpu-clock recording (`perf list sw` and `perf stat -e cpu-clock` outputs are advisory evidence; the probe record is DEFINITIVE, and a failed sysctl counts as perf unavailable) with `perf_event_paranoid=-1` / `kptr_restrict=0` applied and saved) before profiling; flamegraphs and normalized diff graphs come from the installed Inferno commands (collapse-perf / fold / diff-folded / flamegraph), Callgrind ran on the PLAIN no-FP build with `--dump-instr=yes --cache-sim=yes --LL=33554432,16,64` at scale 0.25.

Per-cell profiles (folded = aggregate of that cell's 16
launches; symbol self time = leaf-frame count):

### grow64
#### grow64/sefer
- 11083 samples over 1194 leaf symbols; unknown FRAME OCCURRENCES 46 of 260609 frames (0.02% frame share); unknown-LEAF samples 0 of 11083 samples (0.00% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 66.26%, kernel 33.74%; samples whose stack crosses the page-fault path: 3084 (27.83%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 1438 | 12.97% | 0.00% | 38.46% |
| 2 | `_raw_spin_unlock_irqrestore+0x21` | 363 | 3.28% | 0.00% | 9.71% |
| 3 | `write<u8>+0x11c` | 221 | 1.99% | 3.01% | 0.00% |
| 4 | `do_user_addr_fault+0xc8` | 219 | 1.98% | 0.00% | 5.86% |
| 5 | `dealloc_fast+0xba` | 210 | 1.89% | 2.86% | 0.00% |
| 6 | `g1_wild_judge::enabled::a_alloc+0xb5` | 200 | 1.80% | 2.72% | 0.00% |
| 7 | `kind_at+0x50f` | 175 | 1.58% | 2.38% | 0.00% |
| 8 | `dealloc_fast+0x6d` | 152 | 1.37% | 2.07% | 0.00% |
| 9 | `grow_fixed+0x26ab` | 133 | 1.20% | 1.81% | 0.00% |
| 10 | `__rmqueue_pcplist+0x61` | 132 | 1.19% | 0.00% | 3.53% |
| 11 | `dealloc_fast+0x71` | 125 | 1.13% | 1.70% | 0.00% |
| 12 | `<g1_wild_judge::enabled::Run>::alloc+0x21` | 118 | 1.06% | 1.61% | 0.00% |
| 13 | `zap_present_ptes.constprop.0+0x50` | 118 | 1.06% | 0.00% | 3.16% |
| 14 | `<g1_wild_judge::enabled::Run>::alloc+0x1c7` | 113 | 1.02% | 1.54% | 0.00% |
| 15 | `2]>+0x91` | 110 | 0.99% | 1.50% | 0.00% |
| 16 | `dealloc_fast+0x38` | 110 | 0.99% | 1.50% | 0.00% |
| 17 | `alloc_with_class+0x134` | 109 | 0.98% | 1.48% | 0.00% |
| 18 | `class_for_small_align+0x75` | 108 | 0.97% | 1.47% | 0.00% |
| 19 | `is_some<g1_wild_judge::enabled::Prof>+0x5a` | 108 | 0.97% | 1.47% | 0.00% |
| 20 | `<g1_wild_judge::enabled::Run>::alloc+0x1a8` | 103 | 0.93% | 1.40% | 0.00% |
| 21 | `<g1_wild_judge::enabled::Run>::free+0x21` | 100 | 0.90% | 1.36% | 0.00% |
| 22 | `<g1_wild_judge::enabled::Run>::alloc+0xa` | 99 | 0.89% | 1.35% | 0.00% |
| 23 | `push_mut<*mut u8, alloc::alloc::Global>+0x26b6` | 96 | 0.87% | 1.31% | 0.00% |
| 24 | `{closure#1}+0x1d` | 96 | 0.87% | 1.31% | 0.00% |
| 25 | `write<*mut u8>+0x2690` | 94 | 0.85% | 1.28% | 0.00% |

Parsed `perf report` top rows (65 rows parsed, dso/symbol as reported):
- 14.06% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                                                                                            -      -`
- 11.71% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                                                                                                         -      -`
- 10.83% `fp` `[.] g1_wild_judge::enabled::a_dealloc                                                                                                                                            -      -`
- 10.40% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                                                                                          -      -`
- 8.05% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                                                                                              -      -`
- 6.15% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl                                                                          -      -`
- 5.27% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch                                                                                      -      -`
- 3.81% `fp` `[.] g1_wild_judge::enabled::run_main                                                                                                                                             -      -`
- 2.93% `[kernel.kallsyms]` `[k] _raw_spin_unlock_irqrestore                                                                                                                                                  -      -`
- 2.64% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal                                                                                 -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 3/8 present, 5 missing.
  - slot 2: 655 instruction lines, top instruction 12.680 %
  - slot 3: 123 instruction lines, top instruction 13.750 %
  - slot 4: 99 instruction lines, top instruction 18.180 %
  - slot 1: missing (perf annotate produced nothing for 'dealloc_fast' on grow64-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow64-sefer.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'write<u8>' on grow64-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow64-sefer.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for ' 2]>' on grow64-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow64-sefer.16.perf.data data has no samples!)
  - slot 7: missing (perf annotate produced nothing for 'alloc_with_class' on grow64-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow64-sefer.16.perf.data data has no samples!)
  - slot 8: missing (perf annotate produced nothing for 'grow_fixed' on grow64-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow64-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `None`, 0 instructions disassembled
  - slot 2: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 3: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 4: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `None`, 0 instructions disassembled
  - slot 8: symbol `None`, 0 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 226492416, 54 positions, hottest position Ir 4194304 at ('51503', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 188743680, 45 positions, hottest position Ir 4194304 at ('103686', '0')
  - slot 3: fn `g1_wild_judge::enabled::a_dealloc` in `???`: self Ir 178783927, 53 positions, hottest position Ir 4194304 at ('93059', '0')
  - slot 4: fn `g1_wild_judge::enabled::a_alloc` in `???`: self Ir 136839176, 45 positions, hottest position Ir 4194304 at ('58621', '0')
  - slot 5: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl` in `???`: self Ir 102312213, 198 positions, hottest position Ir 2013103 at ('97489', '0')
  - slot 6: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal` in `???`: self Ir 100070298, 138 positions, hottest position Ir 4194304 at ('99811', '0')
  - slot 7: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch` in `???`: self Ir 87886360, 282 positions, hottest position Ir 1048576 at ('63302', '0')
  - slot 8: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 79697190, 894 positions, hottest position Ir 4194304 at ('77975', '0')

#### grow64/mi
- 9010 samples over 877 leaf symbols; unknown FRAME OCCURRENCES 161 of 208490 frames (0.08% frame share); unknown-LEAF samples 30 of 9010 samples (0.33% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 61.79%, kernel 38.21%; samples whose stack crosses the page-fault path: 2976 (33.03%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 1416 | 15.72% | 0.00% | 41.13% |
| 2 | `_raw_spin_unlock_irqrestore+0x21` | 325 | 3.61% | 0.00% | 9.44% |
| 3 | `mi_free_ex+0x31` | 271 | 3.01% | 4.87% | 0.00% |
| 4 | `do_user_addr_fault+0xc8` | 222 | 2.46% | 0.00% | 6.45% |
| 5 | `<g1_wild_judge::enabled::Run>::free+0x21` | 183 | 2.03% | 3.29% | 0.00% |
| 6 | `<g1_wild_judge::enabled::Run>::alloc+0x1c0` | 169 | 1.88% | 3.04% | 0.00% |
| 7 | `mi_theap_malloc_zero_aligned_at+0x41` | 150 | 1.66% | 2.69% | 0.00% |
| 8 | `_mi_page_map_index+0x11` | 145 | 1.61% | 2.60% | 0.00% |
| 9 | `__rmqueue_pcplist+0x61` | 137 | 1.52% | 0.00% | 3.98% |
| 10 | `zap_present_ptes.constprop.0+0x50` | 132 | 1.47% | 0.00% | 3.83% |
| 11 | `mi_page_malloc_zero+0x10` | 112 | 1.24% | 2.01% | 0.00% |
| 12 | `mi_page_free_list_extend+0x39` | 107 | 1.19% | 1.92% | 0.00% |
| 13 | `write<*mut u8>+0x2690` | 99 | 1.10% | 1.78% | 0.00% |
| 14 | `mi_block_set_nextx+0x40` | 83 | 0.92% | 1.49% | 0.00% |
| 15 | `g1_wild_judge::enabled::a_alloc+0x6` | 78 | 0.87% | 1.40% | 0.00% |
| 16 | `<g1_wild_judge::enabled::Run>::alloc+0x5f` | 75 | 0.83% | 1.35% | 0.00% |
| 17 | `mi_free_block_local+0x48` | 74 | 0.82% | 1.33% | 0.00% |
| 18 | `<g1_wild_judge::enabled::Run>::alloc+0xd` | 70 | 0.78% | 1.26% | 0.00% |
| 19 | `g1_wild_judge::enabled::a_alloc+0x18` | 68 | 0.75% | 1.22% | 0.00% |
| 20 | `push_mut<*mut u8, alloc::alloc::Global>+0x2694` | 67 | 0.74% | 1.20% | 0.00% |
| 21 | `mi_malloc_aligned+0xe` | 66 | 0.73% | 1.19% | 0.00% |
| 22 | `mi_theap_malloc_zero_aligned_at+0x19` | 66 | 0.73% | 1.19% | 0.00% |
| 23 | `2], std::time::Instant, g1_wild_judge::enabled::{impl#1}::alloc::{closure_env#0}>+0x2e` | 65 | 0.72% | 1.17% | 0.00% |
| 24 | `<g1_wild_judge::enabled::Run>::alloc+0x0` | 63 | 0.70% | 1.13% | 0.00% |
| 25 | `_mi_page_map_at+0x15` | 63 | 0.70% | 1.13% | 0.00% |

Parsed `perf report` top rows (68 rows parsed, dso/symbol as reported):
- 15.48% `[kernel.kallsyms]` `[k] kernel_init_pages                        -      -`
- 12.10% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc     -      -`
- 11.57% `fp` `[.] mi_free                                  -      -`
- 10.14% `fp` `[.] <g1_wild_judge::enabled::Run>::free      -      -`
- 7.30% `fp` `[.] mi_theap_malloc_aligned                  -      -`
- 3.91% `fp` `[.] g1_wild_judge::enabled::run_main         -      -`
- 3.74% `fp` `[.] g1_wild_judge::enabled::a_alloc          -      -`
- 3.20% `fp` `[.] _mi_page_malloc_zero                     -      -`
- 3.02% `[kernel.kallsyms]` `[k] do_user_addr_fault                       -      -`
- 2.85% `[kernel.kallsyms]` `[k] _raw_spin_unlock_irqrestore              -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 1: 123 instruction lines, top instruction 11.760 %
  - slot 2: 655 instruction lines, top instruction 24.560 %
  - slot 5: 99 instruction lines, top instruction 33.330 %
  - slot 8: 77 instruction lines, top instruction 35.710 %
  - slot 3: missing (perf annotate produced nothing for 'mi_theap_malloc_zero_aligned_at' on grow64-mi (inlined or munged name): The target/p320-slot/perf/runs/grow64-mi.16.perf.data data has no samples!)
  - slot 4: missing (perf annotate produced nothing for 'mi_free_ex' on grow64-mi (inlined or munged name): The target/p320-slot/perf/runs/grow64-mi.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'mi_page_malloc_zero' on grow64-mi (inlined or munged name): The target/p320-slot/perf/runs/grow64-mi.16.perf.data data has no samples!)
  - slot 7: missing (perf annotate produced nothing for '_mi_page_map_index' on grow64-mi (inlined or munged name): The target/p320-slot/perf/runs/grow64-mi.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 2: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `None`, 0 instructions disassembled
  - slot 8: symbol `g1_wild_judge::enabled::a_dealloc`, 76 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 226492416, 54 positions, hottest position Ir 4194304 at ('53993', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 188743680, 45 positions, hottest position Ir 4194304 at ('94514', '0')
  - slot 3: fn `mi_theap_malloc_aligned` in `???`: self Ir 87949182, 25 positions, hottest position Ir 4194304 at ('54232', '0')
  - slot 4: fn `mi_free` in `???`: self Ir 83939372, 40 positions, hottest position Ir 4194305 at ('88172', '0')
  - slot 5: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 79697196, 889 positions, hottest position Ir 4194304 at ('66493', '0')
  - slot 6: fn `_mi_page_malloc_zero` in `???`: self Ir 46137344, 11 positions, hottest position Ir 4194304 at ('93204', '0')
  - slot 7: fn `g1_wild_judge::enabled::a_alloc` in `???`: self Ir 37748736, 9 positions, hottest position Ir 4194304 at ('59734', '0')
  - slot 8: fn `g1_wild_judge::enabled::a_dealloc` in `???`: self Ir 29360128, 7 positions, hottest position Ir 4194304 at ('82779', '0')

### growmix
#### growmix/sefer
- 6784 samples over 766 leaf symbols; unknown FRAME OCCURRENCES 297 of 163563 frames (0.18% frame share); unknown-LEAF samples 0 of 6784 samples (0.00% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 62.32%, kernel 37.68%; samples whose stack crosses the page-fault path: 2179 (32.12%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `<g1_wild_judge::enabled::Run>::free+0x21` | 2489 | 36.69% | 58.87% | 0.00% |
| 2 | `kernel_init_pages+0x3a` | 1617 | 23.84% | 0.00% | 63.26% |
| 3 | `copy<(*mut u8, usize)>+0x1f44` | 332 | 4.89% | 7.85% | 0.00% |
| 4 | `_raw_spin_unlock_irqrestore+0x21` | 96 | 1.42% | 0.00% | 3.76% |
| 5 | `do_user_addr_fault+0xc8` | 74 | 1.09% | 0.00% | 2.90% |
| 6 | `flush_run+0x207` | 67 | 0.99% | 1.58% | 0.00% |
| 7 | `g1_wild_judge::enabled::a_alloc+0xb5` | 63 | 0.93% | 1.49% | 0.00% |
| 8 | `free_unref_folios+0x5bb` | 54 | 0.80% | 0.00% | 2.11% |
| 9 | `alloc_with_class+0x95` | 45 | 0.66% | 1.06% | 0.00% |
| 10 | `runtime+0xa21` | 42 | 0.62% | 0.99% | 0.00% |
| 11 | `write<u8>+0x11c` | 41 | 0.60% | 0.97% | 0.00% |
| 12 | `__rmqueue_pcplist+0x61` | 38 | 0.56% | 0.00% | 1.49% |
| 13 | `atomic_or<u64, u64>+0x270` | 31 | 0.46% | 0.73% | 0.00% |
| 14 | `class_for_small_align+0x5f` | 24 | 0.35% | 0.57% | 0.00% |
| 15 | `__rmqueue_pcplist+0x110` | 22 | 0.32% | 0.00% | 0.86% |
| 16 | `kernel_init_pages+0x26` | 22 | 0.32% | 0.00% | 0.86% |
| 17 | `zap_present_ptes.constprop.0+0x50` | 22 | 0.32% | 0.00% | 0.86% |
| 18 | `free_unref_folios+0x5b7` | 20 | 0.29% | 0.00% | 0.78% |
| 19 | `g1_wild_judge::enabled::a_dealloc+0x0` | 20 | 0.29% | 0.47% | 0.00% |
| 20 | `log_size+0x116a` | 20 | 0.29% | 0.47% | 0.00% |
| 21 | `kind_at+0x50f` | 19 | 0.28% | 0.45% | 0.00% |
| 22 | `alloc_with_class+0xad` | 18 | 0.27% | 0.43% | 0.00% |
| 23 | `exp@@GLIBC_2.29+0x69` | 17 | 0.25% | 0.40% | 0.00% |
| 24 | `is_some<g1_wild_judge::enabled::Prof>+0x49` | 17 | 0.25% | 0.40% | 0.00% |
| 25 | `dealloc_fast+0xf6` | 15 | 0.22% | 0.35% | 0.00% |

Parsed `perf report` top rows (58 rows parsed, dso/symbol as reported):
- 36.32% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                                -      -`
- 24.29% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                                  -      -`
- 7.08% `fp` `[.] g1_wild_judge::enabled::run_main                                                                                   -      -`
- 3.54% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal                       -      -`
- 3.30% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                                    -      -`
- 2.12% `[kernel.kallsyms]` `[k] free_unref_folios                                                                                                  -      -`
- 2.12% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch                            -      -`
- 1.89% `libm.so.6` `[.] exp@@GLIBC_2.29                                                                                                    -      -`
- 1.65% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                                               -      -`
- 1.18% `[kernel.kallsyms]` `[k] _raw_spin_unlock_irqrestore                                                                                        -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 1: 655 instruction lines, top instruction 96.100 %
  - slot 5: 99 instruction lines, top instruction 28.570 %
  - slot 7: 100 instruction lines, top instruction 50.000 %
  - slot 8: 123 instruction lines, top instruction 14.290 %
  - slot 2: missing (perf annotate produced nothing for 'copy<(*mut u8, usize)>' on growmix-sefer (inlined or munged name): The target/p320-slot/perf/runs/growmix-sefer.16.perf.data data has no samples!)
  - slot 3: missing (perf annotate produced nothing for 'alloc_with_class' on growmix-sefer (inlined or munged name): The target/p320-slot/perf/runs/growmix-sefer.16.perf.data data has no samples!)
  - slot 4: missing (perf annotate produced nothing for 'flush_run' on growmix-sefer (inlined or munged name): The target/p320-slot/perf/runs/growmix-sefer.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'log_size' on growmix-sefer (inlined or munged name): The target/p320-slot/perf/runs/growmix-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `None`, 0 instructions disassembled
  - slot 8: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal` in `???`: self Ir 34518521, 171 positions, hottest position Ir 681762 at ('120182', '0')
  - slot 2: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 32908829, 918 positions, hottest position Ir 365505 at ('96297', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 19737270, 54 positions, hottest position Ir 365505 at ('49811', '0')
  - slot 4: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 16447725, 45 positions, hottest position Ir 365505 at ('65344', '0')
  - slot 5: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 12792675, 35 positions, hottest position Ir 365505 at ('120923', '15')
  - slot 6: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch` in `???`: self Ir 12129536, 409 positions, hottest position Ir 88912 at ('64498', '0')
  - slot 7: fn `g1_wild_judge::enabled::a_alloc` in `???`: self Ir 11924555, 45 positions, hottest position Ir 365505 at ('59357', '0')
  - slot 8: fn `sefer_registry::registry::heap_core::free::dealloc_fast::lane_bank_chance` in `???`: self Ir 10646548, 54 positions, hottest position Ir 215062 at ('71589', '0')

#### growmix/mi
- 5614 samples over 655 leaf symbols; unknown FRAME OCCURRENCES 180 of 136290 frames (0.13% frame share); unknown-LEAF samples 35 of 5614 samples (0.62% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 64.04%, kernel 35.96%; samples whose stack crosses the page-fault path: 1787 (31.83%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `<g1_wild_judge::enabled::Run>::free+0x21` | 1513 | 26.95% | 42.09% | 0.00% |
| 2 | `kernel_init_pages+0x3a` | 1403 | 24.99% | 0.00% | 69.49% |
| 3 | `copy<(*mut u8, usize)>+0x1f44` | 333 | 5.93% | 9.26% | 0.00% |
| 4 | `mi_page_malloc_zero+0x10` | 118 | 2.10% | 3.28% | 0.00% |
| 5 | `free_unref_folios+0x5bb` | 56 | 1.00% | 0.00% | 2.77% |
| 6 | `_raw_spin_unlock_irqrestore+0x21` | 53 | 0.94% | 0.00% | 2.63% |
| 7 | `do_user_addr_fault+0xc8` | 50 | 0.89% | 0.00% | 2.48% |
| 8 | `__rmqueue_pcplist+0x61` | 38 | 0.68% | 0.00% | 1.88% |
| 9 | `_mi_wsize_from_size+0x24` | 37 | 0.66% | 1.03% | 0.00% |
| 10 | `log_size+0x1165` | 37 | 0.66% | 1.03% | 0.00% |
| 11 | `mi_theap_malloc_zero_aligned_at_generic+0x1` | 36 | 0.64% | 1.00% | 0.00% |
| 12 | `[unknown]` | 35 | 0.62% | 0.97% | 0.00% |
| 13 | `mi_theap_malloc_zero_aligned_at+0x53` | 27 | 0.48% | 0.75% | 0.00% |
| 14 | `asuint64+0x4` | 23 | 0.41% | 0.64% | 0.00% |
| 15 | `mi_find_page+0x67` | 23 | 0.41% | 0.64% | 0.00% |
| 16 | `_mi_bin_size+0x17` | 20 | 0.36% | 0.56% | 0.00% |
| 17 | `is_some<g1_wild_judge::enabled::Prof>+0x49` | 20 | 0.36% | 0.56% | 0.00% |
| 18 | `write<(*mut u8, usize)>+0x10a4` | 20 | 0.36% | 0.56% | 0.00% |
| 19 | `zap_present_ptes.constprop.0+0x50` | 20 | 0.36% | 0.00% | 0.99% |
| 20 | `<g1_wild_judge::enabled::Run>::alloc+0x1` | 19 | 0.34% | 0.53% | 0.00% |
| 21 | `exp@@GLIBC_2.29+0xa8` | 19 | 0.34% | 0.53% | 0.00% |
| 22 | `mi_find_page+0x4a` | 19 | 0.34% | 0.53% | 0.00% |
| 23 | `exp@@GLIBC_2.29+0x82` | 18 | 0.32% | 0.50% | 0.00% |
| 24 | `mi_page_queue_find_free_ex+0x59` | 18 | 0.32% | 0.50% | 0.00% |
| 25 | `<g1_wild_judge::enabled::Run>::free+0x0` | 17 | 0.30% | 0.47% | 0.00% |

Parsed `perf report` top rows (50 rows parsed, dso/symbol as reported):
- 28.53% `fp` `[.] <g1_wild_judge::enabled::Run>::free        -      -`
- 24.21% `[kernel.kallsyms]` `[k] kernel_init_pages                          -      -`
- 10.09% `fp` `[.] g1_wild_judge::enabled::run_main           -      -`
- 4.03% `libm.so.6` `[.] exp@@GLIBC_2.29                            -      -`
- 2.59% `fp` `[.] _mi_page_malloc_zero                       -      -`
- 2.31% `fp` `[.] mi_page_queue_find_free_ex                 -      -`
- 1.73% `fp` `[.] mi_page_free_list_extend                   -      -`
- 1.73% `fp` `[.] mi_theap_malloc_aligned                    -      -`
- 1.73% `fp` `[.] mi_theap_malloc_zero_aligned_at_generic    -      -`
- 1.44% `[kernel.kallsyms]` `[k] _raw_spin_unlock_irqrestore                -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 5/8 present, 3 missing.
  - slot 1: 655 instruction lines, top instruction 92.930 %
  - slot 3: 100 instruction lines, top instruction 21.430 %
  - slot 6: 123 instruction lines, top instruction 66.670 %
  - slot 7: 358 instruction lines, top instruction 12.500 %
  - slot 8: 82 instruction lines, top instruction 60.000 %
  - slot 2: missing (perf annotate produced nothing for 'copy<(*mut u8, usize)>' on growmix-mi (inlined or munged name): The target/p320-slot/perf/runs/growmix-mi.16.perf.data data has no samples!)
  - slot 4: missing (perf annotate produced nothing for 'mi_page_malloc_zero' on growmix-mi (inlined or munged name): The target/p320-slot/perf/runs/growmix-mi.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'log_size' on growmix-mi (inlined or munged name): The target/p320-slot/perf/runs/growmix-mi.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 7: symbol `mi_page_queue_find_free_ex`, 358 instructions disassembled
  - slot 8: symbol `mi_find_page`, 77 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 32908835, 913 positions, hottest position Ir 365505 at ('50496', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 19737270, 54 positions, hottest position Ir 365505 at ('82240', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 16447725, 45 positions, hottest position Ir 365505 at ('85361', '0')
  - slot 4: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 12792675, 35 positions, hottest position Ir 365505 at ('104445', '15')
  - slot 5: fn `mi_page_queue_find_free_ex` in `???`: self Ir 11114322, 123 positions, hottest position Ir 253143 at ('94234', '0')
  - slot 6: fn `mi_free` in `???`: self Ir 7368126, 40 positions, hottest position Ir 365506 at ('79785', '0')
  - slot 7: fn `mi_theap_malloc_aligned` in `???`: self Ir 6721695, 25 positions, hottest position Ir 365505 at ('82479', '0')
  - slot 8: fn `_mi_malloc_generic` in `???`: self Ir 5509995, 69 positions, hottest position Ir 110168 at ('66751', '0')

### regrow
#### regrow/sefer
- 4916 samples over 613 leaf symbols; unknown FRAME OCCURRENCES 48 of 115125 frames (0.04% frame share); unknown-LEAF samples 0 of 4916 samples (0.00% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 69.28%, kernel 30.72%; samples whose stack crosses the page-fault path: 1258 (25.59%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `<g1_wild_judge::enabled::Run>::free+0x21` | 1378 | 28.03% | 40.46% | 0.00% |
| 2 | `runtime+0xeb` | 1016 | 20.67% | 29.83% | 0.00% |
| 3 | `kernel_init_pages+0x3a` | 834 | 16.97% | 0.00% | 55.23% |
| 4 | `exp@@GLIBC_2.29+0x0` | 146 | 2.97% | 4.29% | 0.00% |
| 5 | `_raw_spin_unlock_irqrestore+0x21` | 64 | 1.30% | 0.00% | 4.24% |
| 6 | `g1_wild_judge::enabled::a_alloc+0xb5` | 64 | 1.30% | 1.88% | 0.00% |
| 7 | `do_user_addr_fault+0xc8` | 61 | 1.24% | 0.00% | 4.04% |
| 8 | `free_unref_folios+0x5bb` | 43 | 0.87% | 0.00% | 2.85% |
| 9 | `__rmqueue_pcplist+0x61` | 37 | 0.75% | 0.00% | 2.45% |
| 10 | `alloc_with_class+0x95` | 35 | 0.71% | 1.03% | 0.00% |
| 11 | `write<u8>+0x11c` | 33 | 0.67% | 0.97% | 0.00% |
| 12 | `class_for_small_align+0x5f` | 22 | 0.45% | 0.65% | 0.00% |
| 13 | `zap_present_ptes.constprop.0+0x50` | 19 | 0.39% | 0.00% | 1.26% |
| 14 | `__rmqueue_pcplist+0x110` | 14 | 0.28% | 0.00% | 0.93% |
| 15 | `alloc_with_class+0xad` | 12 | 0.24% | 0.35% | 0.00% |
| 16 | `atomic_or<u64, u64>+0x270` | 12 | 0.24% | 0.35% | 0.00% |
| 17 | `g1_wild_judge::enabled::a_dealloc+0x0` | 12 | 0.24% | 0.35% | 0.00% |
| 18 | `kernel_init_pages+0x26` | 12 | 0.24% | 0.00% | 0.79% |
| 19 | `write<(*mut u8, usize)>+0x238b` | 12 | 0.24% | 0.35% | 0.00% |
| 20 | `2]>+0x8b` | 11 | 0.22% | 0.32% | 0.00% |
| 21 | `<g1_wild_judge::enabled::Run>::alloc+0x7c` | 11 | 0.22% | 0.32% | 0.00% |
| 22 | `asuint64+0x4` | 11 | 0.22% | 0.32% | 0.00% |
| 23 | `exp@@GLIBC_2.29+0x69` | 10 | 0.20% | 0.29% | 0.00% |
| 24 | `kind_at+0x50f` | 10 | 0.20% | 0.29% | 0.00% |
| 25 | `log_size+0xf2b` | 10 | 0.20% | 0.29% | 0.00% |

Parsed `perf report` top rows (36 rows parsed, dso/symbol as reported):
- 30.30% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                 -      -`
- 20.20% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_drain_freelist_batch    -      -`
- 17.85% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                   -      -`
- 4.38% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                     -      -`
- 4.04% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                                -      -`
- 4.04% `libm.so.6` `[.] exp@@GLIBC_2.29                                                                                     -      -`
- 3.03% `fp` `[.] g1_wild_judge::enabled::run_main                                                                    -      -`
- 2.02% `[kernel.kallsyms]` `[k] _raw_spin_unlock_irqrestore                                                                         -      -`
- 1.68% `[kernel.kallsyms]` `[k] free_unref_folios                                                                                   -      -`
- 1.35% `[kernel.kallsyms]` `[k] __rmqueue_pcplist                                                                                   -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 1: 655 instruction lines, top instruction 98.890 %
  - slot 3: 100 instruction lines, top instruction 58.330 %
  - slot 4: 99 instruction lines, top instruction 23.080 %
  - slot 6: 123 instruction lines, top instruction 50.000 %
  - slot 2: missing (perf annotate produced nothing for 'runtime' on regrow-sefer (inlined or munged name): The target/p320-slot/perf/runs/regrow-sefer.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'alloc_with_class' on regrow-sefer (inlined or munged name): The target/p320-slot/perf/runs/regrow-sefer.16.perf.data data has no samples!)
  - slot 7: missing (perf annotate produced nothing for 'log_size' on regrow-sefer (inlined or munged name): The target/p320-slot/perf/runs/regrow-sefer.16.perf.data data has no samples!)
  - slot 8: missing (perf annotate produced nothing for 'write<u8>' on regrow-sefer (inlined or munged name): The target/p320-slot/perf/runs/regrow-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 7: symbol `None`, 0 instructions disassembled
  - slot 8: symbol `None`, 0 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 19039603, 1021 positions, hottest position Ir 182510 at ('100886', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 14826402, 54 positions, hottest position Ir 274563 at ('115903', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 12355335, 45 positions, hottest position Ir 274563 at ('76567', '0')
  - slot 4: fn `g1_wild_judge::enabled::a_dealloc` in `???`: self Ir 10288070, 53 positions, hottest position Ir 274563 at ('60740', '0')
  - slot 5: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 9609705, 35 positions, hottest position Ir 274563 at ('124639', '15')
  - slot 6: fn `g1_wild_judge::enabled::a_alloc` in `???`: self Ir 8957591, 45 positions, hottest position Ir 274563 at ('48028', '0')
  - slot 7: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal` in `???`: self Ir 6780541, 171 positions, hottest position Ir 273804 at ('61866', '0')
  - slot 8: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl` in `???`: self Ir 6727250, 239 positions, hottest position Ir 146889 at ('82186', '0')

#### regrow/mi
- 4147 samples over 589 leaf symbols; unknown FRAME OCCURRENCES 114 of 92482 frames (0.12% frame share); unknown-LEAF samples 36 of 4147 samples (0.87% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 70.39%, kernel 29.61%; samples whose stack crosses the page-fault path: 1072 (25.85%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `<g1_wild_judge::enabled::Run>::free+0x21` | 1080 | 26.04% | 37.00% | 0.00% |
| 2 | `kernel_init_pages+0x3a` | 742 | 17.89% | 0.00% | 60.42% |
| 3 | `mi_page_malloc_zero+0x10` | 699 | 16.86% | 23.95% | 0.00% |
| 4 | `_raw_spin_unlock_irqrestore+0x21` | 53 | 1.28% | 0.00% | 4.32% |
| 5 | `do_user_addr_fault+0xc8` | 40 | 0.96% | 0.00% | 3.26% |
| 6 | `[unknown]` | 36 | 0.87% | 1.23% | 0.00% |
| 7 | `mi_theap_page_collect+0x8e` | 34 | 0.82% | 1.16% | 0.00% |
| 8 | `__rmqueue_pcplist+0x61` | 29 | 0.70% | 0.00% | 2.36% |
| 9 | `__rmqueue_pcplist+0x110` | 24 | 0.58% | 0.00% | 1.95% |
| 10 | `free_unref_folios+0x5bb` | 23 | 0.55% | 0.00% | 1.87% |
| 11 | `_mi_wsize_from_size+0x24` | 21 | 0.51% | 0.72% | 0.00% |
| 12 | `mi_page_set_in_full+0x5d` | 21 | 0.51% | 0.72% | 0.00% |
| 13 | `zap_present_ptes.constprop.0+0x50` | 21 | 0.51% | 0.00% | 1.71% |
| 14 | `exp@@GLIBC_2.29+0xbf` | 20 | 0.48% | 0.69% | 0.00% |
| 15 | `mi_theap_malloc_zero_aligned_at_generic+0x1` | 20 | 0.48% | 0.69% | 0.00% |
| 16 | `mi_theap_malloc_zero_aligned_at+0x53` | 18 | 0.43% | 0.62% | 0.00% |
| 17 | `exp@@GLIBC_2.29+0x82` | 17 | 0.41% | 0.58% | 0.00% |
| 18 | `exp@@GLIBC_2.29+0x9a` | 17 | 0.41% | 0.58% | 0.00% |
| 19 | `log_size+0xf5f` | 17 | 0.41% | 0.58% | 0.00% |
| 20 | `asuint64+0x4` | 14 | 0.34% | 0.48% | 0.00% |
| 21 | `<g1_wild_judge::enabled::Run>::alloc+0x11` | 11 | 0.27% | 0.38% | 0.00% |
| 22 | `free_tail_page_prepare+0x1c` | 11 | 0.27% | 0.00% | 0.90% |
| 23 | `g1_wild_judge::enabled::a_alloc+0xd` | 11 | 0.27% | 0.38% | 0.00% |
| 24 | `mi_find_page+0x67` | 11 | 0.27% | 0.38% | 0.00% |
| 25 | `_mi_page_map_at+0x15` | 10 | 0.24% | 0.34% | 0.00% |

Parsed `perf report` top rows (49 rows parsed, dso/symbol as reported):
- 28.28% `fp` `[.] <g1_wild_judge::enabled::Run>::free        -      -`
- 20.49% `[kernel.kallsyms]` `[k] kernel_init_pages                          -      -`
- 14.34% `fp` `[.] _mi_page_malloc_zero                       -      -`
- 3.28% `fp` `[.] g1_wild_judge::enabled::run_main           -      -`
- 2.87% `libm.so.6` `[.] exp@@GLIBC_2.29                            -      -`
- 2.05% `[kernel.kallsyms]` `[k] __rmqueue_pcplist                          -      -`
- 2.05% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc       -      -`
- 1.64% `fp` `[.] mi_page_free_list_extend                   -      -`
- 1.23% `[kernel.kallsyms]` `[k] free_unref_folios                          -      -`
- 1.23% `[vdso]` `[.] 0x0000000000000a09                         -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 1: 655 instruction lines, top instruction 97.100 %
  - slot 3: 100 instruction lines, top instruction 28.570 %
  - slot 5: 123 instruction lines, top instruction 40.000 %
  - slot 6: 358 instruction lines, top instruction 33.330 %
  - slot 2: missing (perf annotate produced nothing for 'mi_page_malloc_zero' on regrow-mi (inlined or munged name): The target/p320-slot/perf/runs/regrow-mi.16.perf.data data has no samples!)
  - slot 4: missing (perf annotate produced nothing for 'log_size' on regrow-mi (inlined or munged name): The target/p320-slot/perf/runs/regrow-mi.16.perf.data data has no samples!)
  - slot 7: missing (perf annotate produced nothing for 'mi_theap_malloc_zero_aligned_at' on regrow-mi (inlined or munged name): The target/p320-slot/perf/runs/regrow-mi.16.perf.data data has no samples!)
  - slot 8: missing (perf annotate produced nothing for '[unknown]' on regrow-mi (inlined or munged name): The target/p320-slot/perf/runs/regrow-mi.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 6: symbol `mi_page_queue_find_free_ex`, 358 instructions disassembled
  - slot 7: symbol `None`, 0 instructions disassembled
  - slot 8: symbol `None`, 0 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 19039609, 1016 positions, hottest position Ir 182510 at ('99855', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 14826402, 54 positions, hottest position Ir 274563 at ('62170', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 12355335, 45 positions, hottest position Ir 274563 at ('82996', '0')
  - slot 4: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 9609705, 35 positions, hottest position Ir 274563 at ('109096', '15')
  - slot 5: fn `mi_page_queue_find_free_ex` in `???`: self Ir 6182782, 252 positions, hottest position Ir 136444 at ('75816', '0')
  - slot 6: fn `mi_free` in `???`: self Ir 5543759, 40 positions, hottest position Ir 274564 at ('78438', '0')
  - slot 7: fn `mi_theap_malloc_aligned` in `???`: self Ir 5056631, 25 positions, hottest position Ir 274563 at ('62409', '0')
  - slot 8: fn `_mi_malloc_generic` in `???`: self Ir 3961741, 69 positions, hottest position Ir 79212 at ('104092', '0')

### wild
#### wild/sefer
- 3946 samples over 731 leaf symbols; unknown FRAME OCCURRENCES 54 of 79567 frames (0.07% frame share); unknown-LEAF samples 2 of 3946 samples (0.05% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 81.35%, kernel 18.65%; samples whose stack crosses the page-fault path: 495 (12.54%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `g1_wild_judge::enabled::a_alloc+0xb5` | 178 | 4.51% | 5.55% | 0.00% |
| 2 | `write<u8>+0x11c` | 138 | 3.50% | 4.30% | 0.00% |
| 3 | `alloc_with_class+0x95` | 133 | 3.37% | 4.14% | 0.00% |
| 4 | `kernel_init_pages+0x3a` | 107 | 2.71% | 0.00% | 14.54% |
| 5 | `of_seed+0x79` | 83 | 2.10% | 2.59% | 0.00% |
| 6 | `<g1_wild_judge::enabled::Run>::free+0x21` | 76 | 1.93% | 2.37% | 0.00% |
| 7 | `lane_second_accept+0x6f` | 74 | 1.88% | 2.31% | 0.00% |
| 8 | `do_user_addr_fault+0xc8` | 71 | 1.80% | 0.00% | 9.65% |
| 9 | `_raw_spin_unlock_irqrestore+0x21` | 66 | 1.67% | 0.00% | 8.97% |
| 10 | `log_size+0x197` | 61 | 1.55% | 1.90% | 0.00% |
| 11 | `sefer_registry::registry::heap_core::free::dealloc_fast::lane_bank_chance+0x4` | 51 | 1.29% | 1.59% | 0.00% |
| 12 | `runtime+0x1407` | 48 | 1.22% | 1.50% | 0.00% |
| 13 | `alloc_with_class+0x134` | 42 | 1.06% | 1.31% | 0.00% |
| 14 | `asuint64+0x4` | 41 | 1.04% | 1.28% | 0.00% |
| 15 | `alloc_with_class+0xad` | 40 | 1.01% | 1.25% | 0.00% |
| 16 | `lane_second_accept+0x7a` | 39 | 0.99% | 1.21% | 0.00% |
| 17 | `<g1_wild_judge::enabled::Run>::alloc+0x1a8` | 38 | 0.96% | 1.18% | 0.00% |
| 18 | `exp@@GLIBC_2.29+0x3a` | 38 | 0.96% | 1.18% | 0.00% |
| 19 | `exp@@GLIBC_2.29+0x0` | 36 | 0.91% | 1.12% | 0.00% |
| 20 | `next+0x11c` | 35 | 0.89% | 1.09% | 0.00% |
| 21 | `exp@@GLIBC_2.29+0x9a` | 34 | 0.86% | 1.06% | 0.00% |
| 22 | `log_size+0x1b1` | 34 | 0.86% | 1.06% | 0.00% |
| 23 | `wrapping_sub+0x5b` | 34 | 0.86% | 1.06% | 0.00% |
| 24 | `write<u8>+0x122` | 34 | 0.86% | 1.06% | 0.00% |
| 25 | `lane_second_accept+0xa0` | 33 | 0.84% | 1.03% | 0.00% |

Parsed `perf report` top rows (41 rows parsed, dso/symbol as reported):
- 20.16% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                -      -`
- 10.70% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                           -      -`
- 9.88% `fp` `[.] g1_wild_judge::enabled::burst                                                                  -      -`
- 8.23% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                            -      -`
- 7.00% `fp` `[.] sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance                    -      -`
- 7.00% `libm.so.6` `[.] exp@@GLIBC_2.29                                                                                -      -`
- 4.94% `fp` `[.] g1_wild_judge::enabled::a_dealloc                                                              -      -`
- 4.12% `[kernel.kallsyms]` `[k] do_user_addr_fault                                                                             -      -`
- 3.70% `fp` `[.] sefer_registry::registry::heap_core::free::dealloc_fast::lane_bank_chance                      -      -`
- 2.47% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                              -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 2: 100 instruction lines, top instruction 23.530 %
  - slot 5: 99 instruction lines, top instruction 20.410 %
  - slot 6: 655 instruction lines, top instruction 20.000 %
  - slot 8: 123 instruction lines, top instruction 38.460 %
  - slot 1: missing (perf annotate produced nothing for 'alloc_with_class' on wild-sefer (inlined or munged name): The target/p320-slot/perf/runs/wild-sefer.16.perf.data data has no samples!)
  - slot 3: missing (perf annotate produced nothing for 'lane_second_accept' on wild-sefer (inlined or munged name): The target/p320-slot/perf/runs/wild-sefer.16.perf.data data has no samples!)
  - slot 4: missing (perf annotate produced nothing for 'log_size' on wild-sefer (inlined or munged name): The target/p320-slot/perf/runs/wild-sefer.16.perf.data data has no samples!)
  - slot 7: missing (perf annotate produced nothing for 'write<u8>' on wild-sefer (inlined or munged name): The target/p320-slot/perf/runs/wild-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `None`, 0 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 6: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 7: symbol `None`, 0 instructions disassembled
  - slot 8: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `g1_wild_judge::enabled::burst` in `???`: self Ir 23963942, 140 positions, hottest position Ir 341286 at ('57993', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 18882288, 54 positions, hottest position Ir 349672 at ('76944', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 15735996, 50 positions, hottest position Ir 349672 at ('130794', '0')
  - slot 4: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 12239465, 35 positions, hottest position Ir 349699 at ('134479', '15')
  - slot 5: fn `g1_wild_judge::enabled::a_alloc` in `???`: self Ir 11402150, 50 positions, hottest position Ir 349672 at ('89542', '0')
  - slot 6: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 10393901, 1016 positions, hottest position Ir 250000 at ('71923', '0')
  - slot 7: fn `g1_wild_judge::enabled::a_dealloc` in `???`: self Ir 9899133, 57 positions, hottest position Ir 349672 at ('113230', '0')
  - slot 8: fn `sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance` in `???`: self Ir 9040408, 45 positions, hottest position Ir 222092 at ('95087', '0')

#### wild/mi
- 3238 samples over 419 leaf symbols; unknown FRAME OCCURRENCES 62 of 66232 frames (0.09% frame share); unknown-LEAF samples 3 of 3238 samples (0.09% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 79.15%, kernel 20.85%; samples whose stack crosses the page-fault path: 598 (18.47%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 539 | 16.65% | 0.00% | 79.85% |
| 2 | `mi_page_malloc_zero+0x10` | 414 | 12.79% | 16.15% | 0.00% |
| 3 | `mi_theap_malloc_zero_aligned_at+0x10` | 84 | 2.59% | 3.28% | 0.00% |
| 4 | `log_size+0x197` | 63 | 1.95% | 2.46% | 0.00% |
| 5 | `runtime+0x1407` | 62 | 1.91% | 2.42% | 0.00% |
| 6 | `g1_wild_judge::enabled::a_dealloc+0x13` | 61 | 1.88% | 2.38% | 0.00% |
| 7 | `<g1_wild_judge::enabled::Run>::free+0x21` | 57 | 1.76% | 2.22% | 0.00% |
| 8 | `asuint64+0x4` | 46 | 1.42% | 1.79% | 0.00% |
| 9 | `log_size+0x17c` | 43 | 1.33% | 1.68% | 0.00% |
| 10 | `mi_theap_malloc_zero_aligned_at+0x34` | 41 | 1.27% | 1.60% | 0.00% |
| 11 | `exp@@GLIBC_2.29+0x3a` | 39 | 1.20% | 1.52% | 0.00% |
| 12 | `exp@@GLIBC_2.29+0x9a` | 39 | 1.20% | 1.52% | 0.00% |
| 13 | `mi_malloc_aligned+0xb` | 34 | 1.05% | 1.33% | 0.00% |
| 14 | `<g1_wild_judge::enabled::Run>::alloc+0x1ca` | 33 | 1.02% | 1.29% | 0.00% |
| 15 | `<g1_wild_judge::enabled::Run>::alloc+0x88` | 33 | 1.02% | 1.29% | 0.00% |
| 16 | `write<u8>+0x126` | 32 | 0.99% | 1.25% | 0.00% |
| 17 | `<g1_wild_judge::enabled::Run>::alloc+0x1b0` | 31 | 0.96% | 1.21% | 0.00% |
| 18 | `exp@@GLIBC_2.29+0x0` | 31 | 0.96% | 1.21% | 0.00% |
| 19 | `mi_free_ex+0x31` | 31 | 0.96% | 1.21% | 0.00% |
| 20 | `exp@@GLIBC_2.29+0x69` | 30 | 0.93% | 1.17% | 0.00% |
| 21 | `log_size+0x192` | 29 | 0.90% | 1.13% | 0.00% |
| 22 | `<g1_wild_judge::enabled::Run>::alloc+0x28` | 28 | 0.86% | 1.09% | 0.00% |
| 23 | `_mi_page_map_at+0x15` | 28 | 0.86% | 1.09% | 0.00% |
| 24 | `g1_wild_judge::enabled::burst+0xe3` | 26 | 0.80% | 1.01% | 0.00% |
| 25 | `g1_wild_judge::enabled::a_alloc+0x5` | 24 | 0.74% | 0.94% | 0.00% |

Parsed `perf report` top rows (32 rows parsed, dso/symbol as reported):
- 16.00% `[kernel.kallsyms]` `[k] kernel_init_pages                     -      -`
- 14.00% `fp` `[.] _mi_page_malloc_zero                  -      -`
- 14.00% `fp` `[.] g1_wild_judge::enabled::burst         -      -`
- 8.50% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc  -      -`
- 7.50% `fp` `[.] <g1_wild_judge::enabled::Run>::free   -      -`
- 7.00% `libm.so.6` `[.] exp@@GLIBC_2.29                       -      -`
- 6.00% `fp` `[.] g1_wild_judge::enabled::run_main      -      -`
- 6.00% `fp` `[.] mi_theap_malloc_aligned               -      -`
- 4.50% `fp` `[.] mi_free                               -      -`
- 2.00% `fp` `[.] g1_wild_judge::enabled::a_alloc       -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 3: 100 instruction lines, top instruction 21.430 %
  - slot 4: 123 instruction lines, top instruction 23.530 %
  - slot 5: 655 instruction lines, top instruction 20.000 %
  - slot 7: 77 instruction lines, top instruction 75.000 %
  - slot 1: missing (perf annotate produced nothing for 'mi_page_malloc_zero' on wild-mi (inlined or munged name): The target/p320-slot/perf/runs/wild-mi.16.perf.data data has no samples!)
  - slot 2: missing (perf annotate produced nothing for 'log_size' on wild-mi (inlined or munged name): The target/p320-slot/perf/runs/wild-mi.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'mi_theap_malloc_zero_aligned_at' on wild-mi (inlined or munged name): The target/p320-slot/perf/runs/wild-mi.16.perf.data data has no samples!)
  - slot 8: missing (perf annotate produced nothing for 'wild' on wild-mi (inlined or munged name): The target/p320-slot/perf/runs/wild-mi.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `None`, 0 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 5: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `g1_wild_judge::enabled::a_dealloc`, 76 instructions disassembled
  - slot 8: symbol `None`, 0 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `g1_wild_judge::enabled::burst` in `???`: self Ir 23963942, 140 positions, hottest position Ir 341286 at ('61069', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 18882288, 54 positions, hottest position Ir 349672 at ('85471', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 15735996, 50 positions, hottest position Ir 349672 at ('67488', '0')
  - slot 4: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 12239465, 35 positions, hottest position Ir 349699 at ('114265', '15')
  - slot 5: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 10393918, 1011 positions, hottest position Ir 250000 at ('74838', '0')
  - slot 6: fn `mi_theap_malloc_aligned` in `???`: self Ir 7315318, 25 positions, hottest position Ir 349672 at ('85710', '0')
  - slot 7: fn `mi_free` in `???`: self Ir 6997244, 40 positions, hottest position Ir 349699 at ('61669', '0')
  - slot 8: fn `_mi_page_malloc_zero` in `???`: self Ir 3837174, 11 positions, hottest position Ir 348834 at ('111231', '0')

### phase
#### phase/sefer
- 13115 samples over 1039 leaf symbols; unknown FRAME OCCURRENCES 152 of 251942 frames (0.06% frame share); unknown-LEAF samples 7 of 13115 samples (0.05% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 91.08%, kernel 8.92%; samples whose stack crosses the page-fault path: 699 (5.33%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `write<u8>+0x11c` | 1032 | 7.87% | 8.64% | 0.00% |
| 2 | `g1_wild_judge::enabled::a_alloc+0xb5` | 730 | 5.57% | 6.11% | 0.00% |
| 3 | `<g1_wild_judge::enabled::Run>::free+0x21` | 692 | 5.28% | 5.79% | 0.00% |
| 4 | `kernel_init_pages+0x3a` | 398 | 3.03% | 0.00% | 34.02% |
| 5 | `of_seed+0x79` | 385 | 2.94% | 3.22% | 0.00% |
| 6 | `alloc_with_class+0x95` | 333 | 2.54% | 2.79% | 0.00% |
| 7 | `dealloc_fast+0x6d` | 198 | 1.51% | 1.66% | 0.00% |
| 8 | `dealloc_fast+0xba` | 197 | 1.50% | 1.65% | 0.00% |
| 9 | `runtime+0xeb` | 187 | 1.43% | 1.57% | 0.00% |
| 10 | `log_size+0x197` | 170 | 1.30% | 1.42% | 0.00% |
| 11 | `exp@@GLIBC_2.29+0x69` | 162 | 1.24% | 1.36% | 0.00% |
| 12 | `asuint64+0x4` | 158 | 1.20% | 1.32% | 0.00% |
| 13 | `2]>+0x91` | 155 | 1.18% | 1.30% | 0.00% |
| 14 | `log_size+0x17c` | 155 | 1.18% | 1.30% | 0.00% |
| 15 | `alloc_with_class+0xad` | 151 | 1.15% | 1.26% | 0.00% |
| 16 | `write<u8>+0x122` | 151 | 1.15% | 1.26% | 0.00% |
| 17 | `alloc_with_class+0x134` | 150 | 1.14% | 1.26% | 0.00% |
| 18 | `exp@@GLIBC_2.29+0x9a` | 145 | 1.11% | 1.21% | 0.00% |
| 19 | `log_size+0x1b1` | 145 | 1.11% | 1.21% | 0.00% |
| 20 | `log_size+0x148` | 142 | 1.08% | 1.19% | 0.00% |
| 21 | `exp@@GLIBC_2.29+0x3a` | 141 | 1.08% | 1.18% | 0.00% |
| 22 | `lt+0xfc` | 141 | 1.08% | 1.18% | 0.00% |
| 23 | `<g1_wild_judge::enabled::Run>::alloc+0x1a8` | 134 | 1.02% | 1.12% | 0.00% |
| 24 | `exp@@GLIBC_2.29+0x0` | 131 | 1.00% | 1.10% | 0.00% |
| 25 | `log_size+0x16e` | 131 | 1.00% | 1.10% | 0.00% |

Parsed `perf report` top rows (59 rows parsed, dso/symbol as reported):
- 18.82% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                          -      -`
- 17.67% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                                     -      -`
- 15.13% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                      -      -`
- 11.66% `fp` `[.] g1_wild_judge::enabled::burst                                                                            -      -`
- 8.43% `libm.so.6` `[.] exp@@GLIBC_2.29                                                                                          -      -`
- 7.97% `fp` `[.] g1_wild_judge::enabled::a_dealloc                                                                        -      -`
- 3.93% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                        -      -`
- 2.54% `fp` `[.] g1_wild_judge::enabled::run_main                                                                         -      -`
- 1.96% `fp` `[.] <sefer_registry::registry::heap_core::core::HeapCore>::refill_magazine_miss                              -      -`
- 1.73% `fp` `[.] <sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_park                                -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 1: 655 instruction lines, top instruction 44.270 %
  - slot 4: 99 instruction lines, top instruction 41.100 %
  - slot 5: 100 instruction lines, top instruction 19.180 %
  - slot 7: 123 instruction lines, top instruction 39.220 %
  - slot 2: missing (perf annotate produced nothing for 'write<u8>' on phase-sefer (inlined or munged name): The target/p320-slot/perf/runs/phase-sefer.16.perf.data data has no samples!)
  - slot 3: missing (perf annotate produced nothing for 'log_size' on phase-sefer (inlined or munged name): The target/p320-slot/perf/runs/phase-sefer.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'dealloc_fast' on phase-sefer (inlined or munged name): The target/p320-slot/perf/runs/phase-sefer.16.perf.data data has no samples!)
  - slot 8: missing (perf annotate produced nothing for 'alloc_with_class' on phase-sefer (inlined or munged name): The target/p320-slot/perf/runs/phase-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 8: symbol `None`, 0 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `g1_wild_judge::enabled::burst` in `???`: self Ir 262343348, 140 positions, hottest position Ir 3736224 at ('130702', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 206347122, 54 positions, hottest position Ir 3821243 at ('60118', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 171956105, 50 positions, hottest position Ir 3821243 at ('93226', '0')
  - slot 4: fn `g1_wild_judge::enabled::a_dealloc` in `???`: self Ir 162692125, 57 positions, hottest position Ir 3821243 at ('64112', '0')
  - slot 5: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 133981750, 35 positions, hottest position Ir 3828050 at ('135801', '15')
  - slot 6: fn `g1_wild_judge::enabled::a_alloc` in `???`: self Ir 124751985, 50 positions, hottest position Ir 3821243 at ('70408', '0')
  - slot 7: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 18764785, 1323 positions, hottest position Ir 250000 at ('83819', '0')
  - slot 8: fn `<sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_park` in `???`: self Ir 13935143, 127 positions, hottest position Ir 231703 at ('121906', '0')

#### phase/mi
- 11699 samples over 711 leaf symbols; unknown FRAME OCCURRENCES 134 of 213918 frames (0.06% frame share); unknown-LEAF samples 65 of 11699 samples (0.56% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 92.86%, kernel 7.14%; samples whose stack crosses the page-fault path: 747 (6.39%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `mi_page_malloc_zero+0x10` | 1900 | 16.24% | 17.49% | 0.00% |
| 2 | `kernel_init_pages+0x3a` | 662 | 5.66% | 0.00% | 79.28% |
| 3 | `<g1_wild_judge::enabled::Run>::free+0x21` | 533 | 4.56% | 4.91% | 0.00% |
| 4 | `mi_theap_malloc_zero_aligned_at+0x10` | 326 | 2.79% | 3.00% | 0.00% |
| 5 | `g1_wild_judge::enabled::a_dealloc+0x13` | 255 | 2.18% | 2.35% | 0.00% |
| 6 | `log_size+0x17c` | 255 | 2.18% | 2.35% | 0.00% |
| 7 | `log_size+0x197` | 244 | 2.09% | 2.25% | 0.00% |
| 8 | `asuint64+0x4` | 174 | 1.49% | 1.60% | 0.00% |
| 9 | `exp@@GLIBC_2.29+0x9a` | 171 | 1.46% | 1.57% | 0.00% |
| 10 | `mi_theap_malloc_zero_aligned_at+0x34` | 165 | 1.41% | 1.52% | 0.00% |
| 11 | `<g1_wild_judge::enabled::Run>::alloc+0x1ca` | 142 | 1.21% | 1.31% | 0.00% |
| 12 | `exp@@GLIBC_2.29+0x69` | 141 | 1.21% | 1.30% | 0.00% |
| 13 | `exp@@GLIBC_2.29+0x0` | 139 | 1.19% | 1.28% | 0.00% |
| 14 | `<g1_wild_judge::enabled::Run>::alloc+0x88` | 138 | 1.18% | 1.27% | 0.00% |
| 15 | `log_size+0x14f` | 136 | 1.16% | 1.25% | 0.00% |
| 16 | `g1_wild_judge::enabled::burst+0xe3` | 130 | 1.11% | 1.20% | 0.00% |
| 17 | `log_size+0x1b1` | 130 | 1.11% | 1.20% | 0.00% |
| 18 | `lt+0xff` | 129 | 1.10% | 1.19% | 0.00% |
| 19 | `mi_free_ex+0x31` | 126 | 1.08% | 1.16% | 0.00% |
| 20 | `exp@@GLIBC_2.29+0x3a` | 123 | 1.05% | 1.13% | 0.00% |
| 21 | `<g1_wild_judge::enabled::Run>::alloc+0x5d` | 119 | 1.02% | 1.10% | 0.00% |
| 22 | `<g1_wild_judge::enabled::Run>::alloc+0xc` | 119 | 1.02% | 1.10% | 0.00% |
| 23 | `<g1_wild_judge::enabled::Run>::alloc+0x1b0` | 116 | 0.99% | 1.07% | 0.00% |
| 24 | `log_size+0x192` | 116 | 0.99% | 1.07% | 0.00% |
| 25 | `next+0x126` | 114 | 0.97% | 1.05% | 0.00% |

Parsed `perf report` top rows (40 rows parsed, dso/symbol as reported):
- 18.17% `fp` `[.] _mi_page_malloc_zero                     -      -`
- 15.53% `fp` `[.] g1_wild_judge::enabled::burst            -      -`
- 11.79% `fp` `[.] <g1_wild_judge::enabled::Run>::free      -      -`
- 9.71% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc     -      -`
- 9.43% `libm.so.6` `[.] exp@@GLIBC_2.29                          -      -`
- 6.10% `[kernel.kallsyms]` `[k] kernel_init_pages                        -      -`
- 5.83% `fp` `[.] mi_theap_malloc_aligned                  -      -`
- 4.16% `fp` `[.] g1_wild_judge::enabled::a_dealloc        -      -`
- 4.02% `fp` `[.] mi_free                                  -      -`
- 3.61% `fp` `[.] g1_wild_judge::enabled::run_main         -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 5/8 present, 3 missing.
  - slot 2: 655 instruction lines, top instruction 38.820 %
  - slot 4: 123 instruction lines, top instruction 17.140 %
  - slot 5: 100 instruction lines, top instruction 22.060 %
  - slot 7: 77 instruction lines, top instruction 33.330 %
  - slot 8: 222 instruction lines, top instruction 12.500 %
  - slot 1: missing (perf annotate produced nothing for 'mi_page_malloc_zero' on phase-mi (inlined or munged name): The target/p320-slot/perf/runs/phase-mi.16.perf.data data has no samples!)
  - slot 3: missing (perf annotate produced nothing for 'log_size' on phase-mi (inlined or munged name): The target/p320-slot/perf/runs/phase-mi.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'mi_theap_malloc_zero_aligned_at' on phase-mi (inlined or munged name): The target/p320-slot/perf/runs/phase-mi.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `None`, 0 instructions disassembled
  - slot 2: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `g1_wild_judge::enabled::a_dealloc`, 76 instructions disassembled
  - slot 8: symbol `g1_wild_judge::enabled::burst`, 219 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `g1_wild_judge::enabled::burst` in `???`: self Ir 262343348, 140 positions, hottest position Ir 3736224 at ('95892', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 206347122, 54 positions, hottest position Ir 3821243 at ('92233', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 171956105, 50 positions, hottest position Ir 3821243 at ('76461', '0')
  - slot 4: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 133981750, 35 positions, hottest position Ir 3828050 at ('112900', '15')
  - slot 5: fn `mi_theap_malloc_aligned` in `???`: self Ir 79871439, 25 positions, hottest position Ir 3821243 at ('92472', '0')
  - slot 6: fn `mi_free` in `???`: self Ir 76716180, 40 positions, hottest position Ir 3826523 at ('71450', '0')
  - slot 7: fn `_mi_page_malloc_zero` in `???`: self Ir 41935751, 11 positions, hottest position Ir 3812341 at ('95617', '0')
  - slot 8: fn `g1_wild_judge::enabled::a_alloc` in `???`: self Ir 34391187, 9 positions, hottest position Ir 3821243 at ('109931', '0')

### grow1k (control)
#### grow1k/sefer
- 2669 samples over 485 leaf symbols; unknown FRAME OCCURRENCES 45 of 81981 frames (0.05% frame share); unknown-LEAF samples 1 of 2669 samples (0.04% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 26.45%, kernel 73.55%; samples whose stack crosses the page-fault path: 1673 (62.68%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 1373 | 51.44% | 0.00% | 69.94% |
| 2 | `<g1_wild_judge::enabled::Run>::free+0x21` | 222 | 8.32% | 31.44% | 0.00% |
| 3 | `free_unref_folios+0x5bb` | 56 | 2.10% | 0.00% | 2.85% |
| 4 | `_raw_spin_unlock_irqrestore+0x21` | 46 | 1.72% | 0.00% | 2.34% |
| 5 | `do_user_addr_fault+0xc8` | 30 | 1.12% | 0.00% | 1.53% |
| 6 | `__rmqueue_pcplist+0x110` | 29 | 1.09% | 0.00% | 1.48% |
| 7 | `__rmqueue_pcplist+0x61` | 20 | 0.75% | 0.00% | 1.02% |
| 8 | `free_unref_folios+0x5b7` | 17 | 0.64% | 0.00% | 0.87% |
| 9 | `write<u8>+0x11c` | 17 | 0.64% | 2.41% | 0.00% |
| 10 | `g1_wild_judge::enabled::a_alloc+0xb5` | 14 | 0.52% | 1.98% | 0.00% |
| 11 | `wrapping_sub+0x5b` | 14 | 0.52% | 1.98% | 0.00% |
| 12 | `kernel_init_pages+0x26` | 13 | 0.49% | 0.00% | 0.66% |
| 13 | `grow_fixed+0x26ab` | 11 | 0.41% | 1.56% | 0.00% |
| 14 | `kind_at+0x50f` | 11 | 0.41% | 1.56% | 0.00% |
| 15 | `zap_present_ptes.constprop.0+0x50` | 11 | 0.41% | 0.00% | 0.56% |
| 16 | `<g1_wild_judge::enabled::Run>::alloc+0x1c7` | 10 | 0.37% | 1.42% | 0.00% |
| 17 | `free_tail_page_prepare+0x1c` | 10 | 0.37% | 0.00% | 0.51% |
| 18 | `alloc_with_class+0xa1` | 9 | 0.34% | 1.27% | 0.00% |
| 19 | `2]>+0x91` | 8 | 0.30% | 1.13% | 0.00% |
| 20 | `free_unref_folios+0x5c4` | 8 | 0.30% | 0.00% | 0.41% |
| 21 | `push_mut<*mut u8, alloc::alloc::Global>+0x2694` | 8 | 0.30% | 1.13% | 0.00% |
| 22 | `push_mut<*mut u8, alloc::alloc::Global>+0x26b6` | 8 | 0.30% | 1.13% | 0.00% |
| 23 | `{closure#1}+0x1d` | 8 | 0.30% | 1.13% | 0.00% |
| 24 | `<g1_wild_judge::enabled::Run>::alloc+0xa` | 7 | 0.26% | 0.99% | 0.00% |
| 25 | `alloc_with_class+0x134` | 7 | 0.26% | 0.99% | 0.00% |

Parsed `perf report` top rows (42 rows parsed, dso/symbol as reported):
- 51.19% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                    -      -`
- 8.33% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                  -      -`
- 4.76% `[kernel.kallsyms]` `[k] free_unref_folios                                                                                    -      -`
- 2.98% `fp` `[.] g1_wild_judge::enabled::run_main                                                                     -      -`
- 2.38% `[kernel.kallsyms]` `[k] __rmqueue_pcplist                                                                                    -      -`
- 2.38% `[kernel.kallsyms]` `[k] _raw_spin_unlock_irqrestore                                                                          -      -`
- 2.38% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                      -      -`
- 1.79% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl  -      -`
- 1.79% `fp` `[.] g1_wild_judge::enabled::a_dealloc                                                                    -      -`
- 1.19% `[kernel.kallsyms]` `[k] alloc_anon_folio                                                                                     -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 1: 655 instruction lines, top instruction 85.710 %
  - slot 2: 123 instruction lines, top instruction 50.000 %
  - slot 4: 99 instruction lines, top instruction 25.000 %
  - slot 5: 758 instruction lines, top instruction 50.000 %
  - slot 3: missing (perf annotate produced nothing for 'dealloc_fast' on grow1k-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow1k-sefer.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'write<u8>' on grow1k-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow1k-sefer.16.perf.data data has no samples!)
  - slot 7: missing (perf annotate produced nothing for 'alloc_with_class' on grow1k-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow1k-sefer.16.perf.data data has no samples!)
  - slot 8: missing (perf annotate produced nothing for 'grow_fixed' on grow1k-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow1k-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 5: symbol `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch`, 755 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `None`, 0 instructions disassembled
  - slot 8: symbol `None`, 0 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 14155776, 54 positions, hottest position Ir 262144 at ('90316', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 11796480, 45 positions, hottest position Ir 262144 at ('85199', '0')
  - slot 3: fn `g1_wild_judge::enabled::a_dealloc` in `???`: self Ir 11169785, 53 positions, hottest position Ir 262144 at ('75028', '0')
  - slot 4: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch` in `???`: self Ir 9760788, 205 positions, hottest position Ir 262144 at ('101805', '0')
  - slot 5: fn `g1_wild_judge::enabled::a_alloc` in `???`: self Ir 8552456, 45 positions, hottest position Ir 262144 at ('97252', '0')
  - slot 6: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl` in `???`: self Ir 6394733, 198 positions, hottest position Ir 125825 at ('66294', '0')
  - slot 7: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal` in `???`: self Ir 6296035, 164 positions, hottest position Ir 262212 at ('82298', '0')
  - slot 8: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 4986144, 899 positions, hottest position Ir 262144 at ('108924', '0')

#### grow1k/mi
- 2621 samples over 500 leaf symbols; unknown FRAME OCCURRENCES 164 of 81408 frames (0.20% frame share); unknown-LEAF samples 34 of 2621 samples (1.30% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 33.73%, kernel 66.27%; samples whose stack crosses the page-fault path: 1571 (59.94%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 1341 | 51.16% | 0.00% | 77.20% |
| 2 | `<g1_wild_judge::enabled::Run>::free+0x21` | 202 | 7.71% | 22.85% | 0.00% |
| 3 | `free_unref_folios+0x5bb` | 45 | 1.72% | 0.00% | 2.59% |
| 4 | `[unknown]` | 34 | 1.30% | 3.85% | 0.00% |
| 5 | `_raw_spin_unlock_irqrestore+0x21` | 31 | 1.18% | 0.00% | 1.78% |
| 6 | `do_user_addr_fault+0xc8` | 24 | 0.92% | 0.00% | 1.38% |
| 7 | `kernel_init_pages+0x26` | 16 | 0.61% | 0.00% | 0.92% |
| 8 | `__rmqueue_pcplist+0x110` | 14 | 0.53% | 0.00% | 0.81% |
| 9 | `free_unref_folios+0x5b7` | 14 | 0.53% | 0.00% | 0.81% |
| 10 | `mi_page_malloc_zero+0x10` | 14 | 0.53% | 1.58% | 0.00% |
| 11 | `mi_bfield_atomic_set+0x206` | 13 | 0.50% | 1.47% | 0.00% |
| 12 | `free_unref_folios+0x5eb` | 10 | 0.38% | 0.00% | 0.58% |
| 13 | `mi_bitmap_setN+0x14c` | 10 | 0.38% | 1.13% | 0.00% |
| 14 | `zap_present_ptes.constprop.0+0x50` | 10 | 0.38% | 0.00% | 0.58% |
| 15 | `free_tail_page_prepare+0x1c` | 8 | 0.31% | 0.00% | 0.46% |
| 16 | `mi_free_ex+0x31` | 8 | 0.31% | 0.90% | 0.00% |
| 17 | `<g1_wild_judge::enabled::Run>::free+0x0` | 7 | 0.27% | 0.79% | 0.00% |
| 18 | `<g1_wild_judge::enabled::Run>::free+0x38a` | 7 | 0.27% | 0.79% | 0.00% |
| 19 | `mi_page_block_at+0x13` | 7 | 0.27% | 0.79% | 0.00% |
| 20 | `mi_page_extend_free.isra.0+0xf2` | 7 | 0.27% | 0.79% | 0.00% |
| 21 | `write<*mut u8>+0x2690` | 7 | 0.27% | 0.79% | 0.00% |
| 22 | `<g1_wild_judge::enabled::Run>::alloc+0x0` | 6 | 0.23% | 0.68% | 0.00% |
| 23 | `<g1_wild_judge::enabled::Run>::alloc+0x1c7` | 6 | 0.23% | 0.68% | 0.00% |
| 24 | `__rmqueue_pcplist+0x61` | 6 | 0.23% | 0.00% | 0.35% |
| 25 | `_mi_page_free_collect+0x4` | 6 | 0.23% | 0.68% | 0.00% |

Parsed `perf report` top rows (39 rows parsed, dso/symbol as reported):
- 51.57% `[kernel.kallsyms]` `[k] kernel_init_pages                        -      -`
- 9.43% `fp` `[.] <g1_wild_judge::enabled::Run>::free      -      -`
- 2.52% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc     -      -`
- 2.52% `fp` `[.] _mi_page_free_collect                    -      -`
- 2.52% `fp` `[.] mi_page_queue_find_free_ex               -      -`
- 1.89% `[kernel.kallsyms]` `[k] free_tail_page_prepare                   -      -`
- 1.89% `[kernel.kallsyms]` `[k] free_unref_folios                        -      -`
- 1.89% `[vdso]` `[.] 0x0000000000000a09                       -      -`
- 1.89% `fp` `[.] _mi_malloc_generic                       -      -`
- 1.89% `fp` `[.] mi_theap_malloc_aligned                  -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 1: 655 instruction lines, top instruction 86.670 %
  - slot 2: 358 instruction lines, top instruction 50.000 %
  - slot 3: 123 instruction lines, top instruction 25.000 %
  - slot 7: 99 instruction lines, top instruction 100.000 %
  - slot 4: missing (perf annotate produced nothing for '[unknown]' on grow1k-mi (inlined or munged name): The target/p320-slot/perf/runs/grow1k-mi.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'mi_theap_malloc_zero_aligned_at' on grow1k-mi (inlined or munged name): The target/p320-slot/perf/runs/grow1k-mi.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'mi_page_malloc_zero' on grow1k-mi (inlined or munged name): The target/p320-slot/perf/runs/grow1k-mi.16.perf.data data has no samples!)
  - slot 8: missing (perf annotate produced nothing for 'mi_page_extend_free.isra.0' on grow1k-mi (inlined or munged name): The target/p320-slot/perf/runs/grow1k-mi.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `mi_page_queue_find_free_ex`, 358 instructions disassembled
  - slot 3: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 8: symbol `mi_page_extend_free.isra.0`, 77 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 14155776, 54 positions, hottest position Ir 262144 at ('51470', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 11796480, 45 positions, hottest position Ir 262144 at ('65429', '0')
  - slot 3: fn `mi_page_queue_find_free_ex` in `???`: self Ir 8612615, 123 positions, hottest position Ir 196557 at ('48075', '0')
  - slot 4: fn `mi_theap_malloc_aligned` in `???`: self Ir 5373952, 25 positions, hottest position Ir 262144 at ('51709', '0')
  - slot 5: fn `mi_free` in `???`: self Ir 5296107, 40 positions, hottest position Ir 262145 at ('53253', '0')
  - slot 6: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 4986150, 894 positions, hottest position Ir 262144 at ('58416', '0')
  - slot 7: fn `_mi_malloc_generic` in `???`: self Ir 3277740, 69 positions, hottest position Ir 65536 at ('74795', '0')
  - slot 8: fn `mi_theap_malloc_zero_aligned_at_generic` in `???`: self Ir 3080192, 47 positions, hottest position Ir 65536 at ('74554', '0')

This slot is measurement-only: there is NO preregistered decision
rule and the ratios above are descriptive. The optimization-lever
decision protocol still applies to any lever extracted from the
profiles (docs/perf/ALLOCATOR_LEVER_DECISION_PROTOCOL.md); the
flamegraph-to-OPT method follows docs/PROFILE_FLAMEGRAPHS.md; the
second-pass analysis plan and the limitations of hosted-runner
software sampling are documented in
docs/research/320_profiling_plan.md.
