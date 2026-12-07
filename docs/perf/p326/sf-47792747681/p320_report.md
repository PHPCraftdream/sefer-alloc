# P320 profiling slot — paired G1 judge, cpu-clock flamegraphs, Callgrind fallback

Derived only from the raw JSONL files and machine.txt plus the
supplied folded / perf-report artifacts (parsed here, not merely
linked). One child judge process per launch; the TIMED campaign is
the PLAIN build (no frame pointers), sha256
`c1c20041a85620c1bff3ddf42181d4c0fe1cfd125a58604bf9eccdc9aaf58037`; the PROFILED campaign is the FP
build (`RUSTFLAGS=-C force-frame-pointers=yes` + line tables),
sha256 `f98d5672276d1abab658fb78d9533f126c96d9ea7552beff30ca3ae7f0e01473`, EVERY launch wrapped as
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
| grow64 | sefer | 16 | 15.133 | 3.35544e+07 | 1335142.0 | 36460 | 0 |
| grow64 | mi | 16 | 12.593 | 3.35544e+07 | 1189784.0 | 33427 | 0 |
| growmix | sefer | 16 | 85.389 | 2.92039e+06 | 1336202.0 | 9698.5 | 0 |
| growmix | mi | 16 | 73.630 | 2.92039e+06 | 1190284.0 | 6450.5 | 0 |
| regrow | sefer | 16 | 73.073 | 2.19153e+06 | 676710.0 | 8566.5 | 0 |
| regrow | mi | 16 | 67.079 | 2.19153e+06 | 602800.0 | 6153 | 0 |
| wild | sefer | 16 | 22.803 | 8.57346e+06 | 121918.0 | 9082 | 0 |
| wild | mi | 16 | 18.931 | 8.57346e+06 | 430908.0 | 739 | 0 |
| phase | sefer | 16 | 18.660 | 3.66267e+07 | 321356.0 | 7028.5 | 0 |
| phase | mi | 16 | 16.392 | 3.66267e+07 | 559916.0 | 805 | 0 |
| grow1k | sefer | 16 | 46.498 | 2.09715e+06 | 1146058.0 | 4396.5 | 0 |
| grow1k | mi | 16 | 46.225 | 2.09715e+06 | 1066946.0 | 2707 | 0 |

Paired TIMED ratio sefer/mi of ns/op: per-rep log ratios,
geometric mean with a 95% two-sided Student-t interval (df 15):

| scenario | gm ratio [95% CI] |
|---|---|
| grow64 | 1.1557 [1.0994; 1.2148] (n=16, df=15, t=2.131) |
| growmix | 1.1638 [1.1529; 1.1747] (n=16, df=15, t=2.131) |
| regrow | 1.0904 [1.0734; 1.1077] (n=16, df=15, t=2.131) |
| wild | 1.2064 [1.1839; 1.2294] (n=16, df=15, t=2.131) |
| phase | 1.1428 [1.1293; 1.1564] (n=16, df=15, t=2.131) |
| grow1k (control) | 1.0068 [0.9970; 1.0167] (n=16, df=15, t=2.131) |

PROFILED campaign (FP build under cpu-clock sampling —
these times INCLUDE the profiler overhead and are NOT
comparable with the TIMED table; they exist so every one of
the 16 per-cell launches carries its own perf.data whose
stacks are folded into the per-cell tables below):

| scenario | arm | median ns/op UNDER SAMPLING |
|---|---|---:|
| grow64 | sefer | 15.890 |
| grow64 | mi | 12.852 |
| growmix | sefer | 90.011 |
| growmix | mi | 75.209 |
| regrow | sefer | 78.284 |
| regrow | mi | 69.235 |
| wild | sefer | 24.145 |
| wild | mi | 19.648 |
| phase | sefer | 19.920 |
| phase | mi | 16.959 |
| grow1k | sefer | 47.961 |
| grow1k | mi | 47.032 |

Sampling:

- available: the workflow verified software cpu-clock recording (`perf list sw` and `perf stat -e cpu-clock` outputs are advisory evidence; the probe record is DEFINITIVE, and a failed sysctl counts as perf unavailable) with `perf_event_paranoid=-1` / `kptr_restrict=0` applied and saved) before profiling; flamegraphs and normalized diff graphs come from the installed Inferno commands (collapse-perf / fold / diff-folded / flamegraph), Callgrind ran on the PLAIN no-FP build with `--dump-instr=yes --cache-sim=yes --LL=33554432,16,64` at scale 0.25.

Per-cell profiles (folded = aggregate of that cell's 16
launches; symbol self time = leaf-frame count):

### grow64
#### grow64/sefer
- 17239 samples over 1559 leaf symbols; unknown FRAME OCCURRENCES 50 of 390203 frames (0.01% frame share); unknown-LEAF samples 1 of 17239 samples (0.01% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 72.70%, kernel 27.30%; samples whose stack crosses the page-fault path: 3946 (22.89%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 2114 | 12.26% | 0.00% | 44.92% |
| 2 | `dealloc_fast+0x71` | 899 | 5.21% | 7.17% | 0.00% |
| 3 | `g1_wild_judge::enabled::a_alloc+0xb5` | 564 | 3.27% | 4.50% | 0.00% |
| 4 | `write<u8>+0x11c` | 368 | 2.13% | 2.94% | 0.00% |
| 5 | `_raw_spin_unlock_irqrestore+0x21` | 359 | 2.08% | 0.00% | 7.63% |
| 6 | `dealloc_fast+0xba` | 343 | 1.99% | 2.74% | 0.00% |
| 7 | `kind_at+0x50f` | 341 | 1.98% | 2.72% | 0.00% |
| 8 | `dealloc_fast+0x66` | 303 | 1.76% | 2.42% | 0.00% |
| 9 | `do_user_addr_fault+0xc8` | 299 | 1.73% | 0.00% | 6.35% |
| 10 | `write<u8>+0x122` | 260 | 1.51% | 2.07% | 0.00% |
| 11 | `dealloc_fast+0x99` | 221 | 1.28% | 1.76% | 0.00% |
| 12 | `dealloc_fast+0x4e` | 207 | 1.20% | 1.65% | 0.00% |
| 13 | `alloc_with_class+0x95` | 206 | 1.19% | 1.64% | 0.00% |
| 14 | `<g1_wild_judge::enabled::Run>::free+0x21` | 156 | 0.90% | 1.24% | 0.00% |
| 15 | `{closure#1}+0x18` | 147 | 0.85% | 1.17% | 0.00% |
| 16 | `2]>+0x95` | 144 | 0.84% | 1.15% | 0.00% |
| 17 | `push_mut<*mut u8, alloc::alloc::Global>+0x26ba` | 133 | 0.77% | 1.06% | 0.00% |
| 18 | `write<*mut u8>+0x2690` | 127 | 0.74% | 1.01% | 0.00% |
| 19 | `2]>+0x91` | 126 | 0.73% | 1.01% | 0.00% |
| 20 | `g1_wild_judge::enabled::a_dealloc+0x0` | 122 | 0.71% | 0.97% | 0.00% |
| 21 | `g1_wild_judge::enabled::a_alloc+0x18` | 118 | 0.68% | 0.94% | 0.00% |
| 22 | `<g1_wild_judge::enabled::Run>::alloc+0x1b0` | 111 | 0.64% | 0.89% | 0.00% |
| 23 | `<g1_wild_judge::enabled::Run>::alloc+0x88` | 111 | 0.64% | 0.89% | 0.00% |
| 24 | `alloc_with_class+0x98` | 110 | 0.64% | 0.88% | 0.00% |
| 25 | `<g1_wild_judge::enabled::Run>::alloc+0x1ca` | 108 | 0.63% | 0.86% | 0.00% |

Parsed `perf report` top rows (75 rows parsed, dso/symbol as reported):
- 18.38% `fp` `[.] g1_wild_judge::enabled::a_dealloc                                                                    -      -`
- 12.65% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                                 -      -`
- 11.46% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                    -      -`
- 11.19% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                      -      -`
- 8.37% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                  -      -`
- 5.91% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl  -      -`
- 4.91% `fp` `[.] g1_wild_judge::enabled::run_main                                                                     -      -`
- 3.64% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch              -      -`
- 2.82% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal         -      -`
- 2.18% `[kernel.kallsyms]` `[k] _raw_spin_unlock_irqrestore                                                                          -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 3/8 present, 5 missing.
  - slot 2: 123 instruction lines, top instruction 16.550 %
  - slot 3: 655 instruction lines, top instruction 13.040 %
  - slot 4: 99 instruction lines, top instruction 38.210 %
  - slot 1: missing (perf annotate produced nothing for 'dealloc_fast' on grow64-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow64-sefer.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'write<u8>' on grow64-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow64-sefer.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'alloc_with_class' on grow64-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow64-sefer.16.perf.data data has no samples!)
  - slot 7: missing (perf annotate produced nothing for ' 2]>' on grow64-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow64-sefer.16.perf.data data has no samples!)
  - slot 8: missing (perf annotate produced nothing for 'kind_at' on grow64-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow64-sefer.16.perf.data data has no samples!)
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
  - slot 1: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 226492416, 54 positions, hottest position Ir 4194304 at ('53350', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 188743680, 45 positions, hottest position Ir 4194304 at ('105439', '0')
  - slot 3: fn `g1_wild_judge::enabled::a_dealloc` in `???`: self Ir 178783927, 53 positions, hottest position Ir 4194304 at ('94160', '0')
  - slot 4: fn `g1_wild_judge::enabled::a_alloc` in `???`: self Ir 136839176, 45 positions, hottest position Ir 4194304 at ('59897', '0')
  - slot 5: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl` in `???`: self Ir 102312213, 198 positions, hottest position Ir 2013103 at ('99561', '0')
  - slot 6: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal` in `???`: self Ir 100070298, 138 positions, hottest position Ir 4194304 at ('101883', '0')
  - slot 7: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch` in `???`: self Ir 87886360, 282 positions, hottest position Ir 1048576 at ('64578', '0')
  - slot 8: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 79697201, 894 positions, hottest position Ir 4194304 at ('79965', '0')

#### grow64/mi
- 13992 samples over 1149 leaf symbols; unknown FRAME OCCURRENCES 196 of 305621 frames (0.06% frame share); unknown-LEAF samples 54 of 13992 samples (0.39% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 70.28%, kernel 29.72%; samples whose stack crosses the page-fault path: 3656 (26.13%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 1869 | 13.36% | 0.00% | 44.95% |
| 2 | `mi_free_ex+0x31` | 640 | 4.57% | 6.51% | 0.00% |
| 3 | `mi_block_set_nextx+0x40` | 487 | 3.48% | 4.95% | 0.00% |
| 4 | `mi_page_free_list_extend+0x39` | 470 | 3.36% | 4.78% | 0.00% |
| 5 | `mi_theap_malloc_zero_aligned_at+0x34` | 468 | 3.34% | 4.76% | 0.00% |
| 6 | `_raw_spin_unlock_irqrestore+0x21` | 331 | 2.37% | 0.00% | 7.96% |
| 7 | `mi_page_malloc_zero+0x10` | 321 | 2.29% | 3.26% | 0.00% |
| 8 | `do_user_addr_fault+0xc8` | 310 | 2.22% | 0.00% | 7.46% |
| 9 | `mi_free_ex+0x29` | 231 | 1.65% | 2.35% | 0.00% |
| 10 | `g1_wild_judge::enabled::a_alloc+0x18` | 202 | 1.44% | 2.05% | 0.00% |
| 11 | `mi_free_ex+0x3a` | 151 | 1.08% | 1.54% | 0.00% |
| 12 | `write<u8>+0x122` | 142 | 1.01% | 1.44% | 0.00% |
| 13 | `mi_page_malloc_zero+0xb` | 137 | 0.98% | 1.39% | 0.00% |
| 14 | `write<*mut u8>+0x2690` | 135 | 0.96% | 1.37% | 0.00% |
| 15 | `_mi_page_malloc_zero+0x24` | 127 | 0.91% | 1.29% | 0.00% |
| 16 | `mi_theap_malloc_zero_aligned_at+0x37` | 124 | 0.89% | 1.26% | 0.00% |
| 17 | `2]>+0x248` | 116 | 0.83% | 1.18% | 0.00% |
| 18 | `2]>+0x244` | 110 | 0.79% | 1.12% | 0.00% |
| 19 | `dealloc+0xc5` | 104 | 0.74% | 1.06% | 0.00% |
| 20 | `alloc+0xbc` | 103 | 0.74% | 1.05% | 0.00% |
| 21 | `g1_wild_judge::enabled::a_dealloc+0x16` | 102 | 0.73% | 1.04% | 0.00% |
| 22 | `<g1_wild_judge::enabled::Run>::free+0x39f` | 101 | 0.72% | 1.03% | 0.00% |
| 23 | `push_mut<*mut u8, alloc::alloc::Global>+0x26ba` | 101 | 0.72% | 1.03% | 0.00% |
| 24 | `zap_present_ptes.constprop.0+0x50` | 100 | 0.71% | 0.00% | 2.41% |
| 25 | `__rmqueue_pcplist+0x61` | 99 | 0.71% | 0.00% | 2.38% |

Parsed `perf report` top rows (91 rows parsed, dso/symbol as reported):
- 13.45% `[kernel.kallsyms]` `[k] kernel_init_pages                          -      -`
- 12.07% `fp` `[.] mi_free                                    -      -`
- 11.61% `fp` `[.] <g1_wild_judge::enabled::Run>::free        -      -`
- 11.15% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc       -      -`
- 7.01% `fp` `[.] mi_theap_malloc_aligned                    -      -`
- 6.32% `fp` `[.] _mi_page_malloc_zero                       -      -`
- 4.71% `fp` `[.] g1_wild_judge::enabled::run_main           -      -`
- 3.79% `fp` `[.] g1_wild_judge::enabled::a_alloc            -      -`
- 3.33% `fp` `[.] g1_wild_judge::enabled::a_dealloc          -      -`
- 2.99% `fp` `[.] mi_page_free_list_extend                   -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 2: 123 instruction lines, top instruction 10.310 %
  - slot 3: 655 instruction lines, top instruction 10.890 %
  - slot 6: 99 instruction lines, top instruction 39.390 %
  - slot 8: 22 instruction lines, top instruction 96.150 %
  - slot 1: missing (perf annotate produced nothing for 'mi_free_ex' on grow64-mi (inlined or munged name): The target/p320-slot/perf/runs/grow64-mi.16.perf.data data has no samples!)
  - slot 4: missing (perf annotate produced nothing for 'mi_theap_malloc_zero_aligned_at' on grow64-mi (inlined or munged name): The target/p320-slot/perf/runs/grow64-mi.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'mi_page_malloc_zero' on grow64-mi (inlined or munged name): The target/p320-slot/perf/runs/grow64-mi.16.perf.data data has no samples!)
  - slot 7: missing (perf annotate produced nothing for 'mi_block_set_nextx' on grow64-mi (inlined or munged name): The target/p320-slot/perf/runs/grow64-mi.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `None`, 0 instructions disassembled
  - slot 2: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 3: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 7: symbol `None`, 0 instructions disassembled
  - slot 8: symbol `mi_page_free_list_extend`, 22 instructions disassembled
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
- 8854 samples over 906 leaf symbols; unknown FRAME OCCURRENCES 360 of 211059 frames (0.17% frame share); unknown-LEAF samples 3 of 8854 samples (0.03% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 64.57%, kernel 35.43%; samples whose stack crosses the page-fault path: 2690 (30.38%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `<g1_wild_judge::enabled::Run>::free+0x21` | 2599 | 29.35% | 45.46% | 0.00% |
| 2 | `kernel_init_pages+0x3a` | 2118 | 23.92% | 0.00% | 67.52% |
| 3 | `copy<(*mut u8, usize)>+0x1f44` | 381 | 4.30% | 6.66% | 0.00% |
| 4 | `flush_run+0x207` | 237 | 2.68% | 4.15% | 0.00% |
| 5 | `write<u8>+0x11c` | 166 | 1.87% | 2.90% | 0.00% |
| 6 | `alloc_with_class+0x95` | 137 | 1.55% | 2.40% | 0.00% |
| 7 | `g1_wild_judge::enabled::a_alloc+0xb5` | 104 | 1.17% | 1.82% | 0.00% |
| 8 | `_raw_spin_unlock_irqrestore+0x21` | 94 | 1.06% | 0.00% | 3.00% |
| 9 | `do_user_addr_fault+0xc8` | 91 | 1.03% | 0.00% | 2.90% |
| 10 | `alloc_with_class+0x84` | 70 | 0.79% | 1.22% | 0.00% |
| 11 | `free_unref_folios+0x5bb` | 65 | 0.73% | 0.00% | 2.07% |
| 12 | `write<u8>+0x122` | 54 | 0.61% | 0.94% | 0.00% |
| 13 | `exp@@GLIBC_2.29+0xbf` | 43 | 0.49% | 0.75% | 0.00% |
| 14 | `log_size+0x1165` | 43 | 0.49% | 0.75% | 0.00% |
| 15 | `log_size+0x1171` | 43 | 0.49% | 0.75% | 0.00% |
| 16 | `alloc_with_class+0xad` | 37 | 0.42% | 0.65% | 0.00% |
| 17 | `log_size+0x1157` | 37 | 0.42% | 0.65% | 0.00% |
| 18 | `kind_at+0x50f` | 35 | 0.40% | 0.61% | 0.00% |
| 19 | `next+0x10f2` | 31 | 0.35% | 0.54% | 0.00% |
| 20 | `checked_sub+0x2c2` | 30 | 0.34% | 0.52% | 0.00% |
| 21 | `exp@@GLIBC_2.29+0x8e` | 27 | 0.30% | 0.47% | 0.00% |
| 22 | `__rmqueue_pcplist+0x61` | 26 | 0.29% | 0.00% | 0.83% |
| 23 | `exp@@GLIBC_2.29+0xb1` | 25 | 0.28% | 0.44% | 0.00% |
| 24 | `runtime+0xa21` | 25 | 0.28% | 0.44% | 0.00% |
| 25 | `log_size+0x1179` | 23 | 0.26% | 0.40% | 0.00% |

Parsed `perf report` top rows (64 rows parsed, dso/symbol as reported):
- 29.35% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                  -      -`
- 23.01% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                    -      -`
- 9.42% `fp` `[.] g1_wild_judge::enabled::run_main                                                                     -      -`
- 6.70% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal         -      -`
- 4.71% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                      -      -`
- 4.53% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                                 -      -`
- 1.81% `libm.so.6` `[.] exp@@GLIBC_2.29                                                                                      -      -`
- 1.63% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch              -      -`
- 1.45% `[kernel.kallsyms]` `[k] _raw_spin_unlock_irqrestore                                                                          -      -`
- 1.27% `[kernel.kallsyms]` `[k] do_user_addr_fault                                                                                   -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 3/8 present, 5 missing.
  - slot 1: 655 instruction lines, top instruction 96.910 %
  - slot 6: 100 instruction lines, top instruction 30.000 %
  - slot 8: 99 instruction lines, top instruction 26.920 %
  - slot 2: missing (perf annotate produced nothing for 'copy<(*mut u8, usize)>' on growmix-sefer (inlined or munged name): The target/p320-slot/perf/runs/growmix-sefer.16.perf.data data has no samples!)
  - slot 3: missing (perf annotate produced nothing for 'alloc_with_class' on growmix-sefer (inlined or munged name): The target/p320-slot/perf/runs/growmix-sefer.16.perf.data data has no samples!)
  - slot 4: missing (perf annotate produced nothing for 'flush_run' on growmix-sefer (inlined or munged name): The target/p320-slot/perf/runs/growmix-sefer.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'write<u8>' on growmix-sefer (inlined or munged name): The target/p320-slot/perf/runs/growmix-sefer.16.perf.data data has no samples!)
  - slot 7: missing (perf annotate produced nothing for 'log_size' on growmix-sefer (inlined or munged name): The target/p320-slot/perf/runs/growmix-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `None`, 0 instructions disassembled
  - slot 8: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal` in `???`: self Ir 34518521, 171 positions, hottest position Ir 681762 at ('74938', '0')
  - slot 2: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 32908829, 918 positions, hottest position Ir 365505 at ('51053', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 19737270, 54 positions, hottest position Ir 365505 at ('78429', '0')
  - slot 4: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 16447725, 45 positions, hottest position Ir 365505 at ('93659', '0')
  - slot 5: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 12792675, 35 positions, hottest position Ir 365505 at ('47313', '315')
  - slot 6: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch` in `???`: self Ir 12129536, 409 positions, hottest position Ir 88912 at ('92813', '0')
  - slot 7: fn `g1_wild_judge::enabled::a_alloc` in `???`: self Ir 11924555, 45 positions, hottest position Ir 365505 at ('87672', '0')
  - slot 8: fn `sefer_registry::registry::heap_core::free::dealloc_fast::lane_bank_chance` in `???`: self Ir 10646548, 54 positions, hottest position Ir 215062 at ('99904', '0')

#### growmix/mi
- 7199 samples over 743 leaf symbols; unknown FRAME OCCURRENCES 195 of 173635 frames (0.11% frame share); unknown-LEAF samples 43 of 7199 samples (0.60% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 64.77%, kernel 35.23%; samples whose stack crosses the page-fault path: 2293 (31.85%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 1866 | 25.92% | 0.00% | 73.58% |
| 2 | `<g1_wild_judge::enabled::Run>::free+0x21` | 1695 | 23.54% | 36.35% | 0.00% |
| 3 | `copy<(*mut u8, usize)>+0x1f44` | 362 | 5.03% | 7.76% | 0.00% |
| 4 | `mi_page_malloc_zero+0x10` | 159 | 2.21% | 3.41% | 0.00% |
| 5 | `mi_theap_malloc_zero_aligned_at+0x34` | 76 | 1.06% | 1.63% | 0.00% |
| 6 | `_raw_spin_unlock_irqrestore+0x21` | 72 | 1.00% | 0.00% | 2.84% |
| 7 | `do_user_addr_fault+0xc8` | 68 | 0.94% | 0.00% | 2.68% |
| 8 | `mi_page_free_list_extend+0x39` | 53 | 0.74% | 1.14% | 0.00% |
| 9 | `write<u8>+0x122` | 53 | 0.74% | 1.14% | 0.00% |
| 10 | `free_unref_folios+0x5bb` | 49 | 0.68% | 0.00% | 1.93% |
| 11 | `next+0x10f2` | 46 | 0.64% | 0.99% | 0.00% |
| 12 | `[unknown]` | 43 | 0.60% | 0.92% | 0.00% |
| 13 | `mi_free_ex+0x31` | 43 | 0.60% | 0.92% | 0.00% |
| 14 | `exp@@GLIBC_2.29+0xbf` | 39 | 0.54% | 0.84% | 0.00% |
| 15 | `_mi_bin_size+0x17` | 38 | 0.53% | 0.81% | 0.00% |
| 16 | `exp@@GLIBC_2.29+0x82` | 38 | 0.53% | 0.81% | 0.00% |
| 17 | `log_size+0x1157` | 37 | 0.51% | 0.79% | 0.00% |
| 18 | `mi_theap_malloc_zero_aligned_at+0x53` | 35 | 0.49% | 0.75% | 0.00% |
| 19 | `log_size+0x1165` | 34 | 0.47% | 0.73% | 0.00% |
| 20 | `write<(*mut u8, usize)>+0x10a4` | 34 | 0.47% | 0.73% | 0.00% |
| 21 | `mi_page_queue_find_free_ex+0x59` | 33 | 0.46% | 0.71% | 0.00% |
| 22 | `mi_rep_stosb+0x4d6` | 30 | 0.42% | 0.64% | 0.00% |
| 23 | `exp@@GLIBC_2.29+0xb1` | 29 | 0.40% | 0.62% | 0.00% |
| 24 | `log_size+0x1171` | 28 | 0.39% | 0.60% | 0.00% |
| 25 | `mi_theap_malloc_zero_aligned_at_generic+0x1` | 27 | 0.38% | 0.58% | 0.00% |

Parsed `perf report` top rows (52 rows parsed, dso/symbol as reported):
- 27.80% `[kernel.kallsyms]` `[k] kernel_init_pages                          -      -`
- 25.11% `fp` `[.] <g1_wild_judge::enabled::Run>::free        -      -`
- 9.64% `fp` `[.] g1_wild_judge::enabled::run_main           -      -`
- 3.59% `fp` `[.] _mi_page_malloc_zero                       -      -`
- 3.14% `libm.so.6` `[.] exp@@GLIBC_2.29                            -      -`
- 2.91% `fp` `[.] mi_theap_malloc_aligned                    -      -`
- 1.79% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc       -      -`
- 1.57% `[kernel.kallsyms]` `[k] do_user_addr_fault                         -      -`
- 1.57% `[kernel.kallsyms]` `[k] free_unref_folios                          -      -`
- 1.57% `fp` `[.] mi_find_page                               -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 1: 655 instruction lines, top instruction 95.540 %
  - slot 3: 100 instruction lines, top instruction 14.290 %
  - slot 7: 358 instruction lines, top instruction 66.670 %
  - slot 8: 123 instruction lines, top instruction 50.000 %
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
  - slot 1: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 32908835, 913 positions, hottest position Ir 365505 at ('81881', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 19737270, 54 positions, hottest position Ir 365505 at ('55321', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 16447725, 45 positions, hottest position Ir 365505 at ('58442', '0')
  - slot 4: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 12792675, 35 positions, hottest position Ir 365505 at ('46454', '289')
  - slot 5: fn `mi_page_queue_find_free_ex` in `???`: self Ir 11114322, 123 positions, hottest position Ir 253143 at ('67060', '0')
  - slot 6: fn `mi_free` in `???`: self Ir 7368126, 40 positions, hottest position Ir 365506 at ('52883', '0')
  - slot 7: fn `mi_theap_malloc_aligned` in `???`: self Ir 6721695, 25 positions, hottest position Ir 365505 at ('55560', '0')
  - slot 8: fn `_mi_malloc_generic` in `???`: self Ir 5509995, 69 positions, hottest position Ir 110168 at ('96599', '0')

### regrow
#### regrow/sefer
- 5564 samples over 748 leaf symbols; unknown FRAME OCCURRENCES 60 of 128739 frames (0.05% frame share); unknown-LEAF samples 0 of 5564 samples (0.00% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 67.85%, kernel 32.15%; samples whose stack crosses the page-fault path: 1535 (27.59%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `<g1_wild_judge::enabled::Run>::free+0x21` | 1339 | 24.07% | 35.47% | 0.00% |
| 2 | `kernel_init_pages+0x3a` | 1082 | 19.45% | 0.00% | 60.48% |
| 3 | `runtime+0xeb` | 727 | 13.07% | 19.26% | 0.00% |
| 4 | `write<u8>+0x122` | 127 | 2.28% | 3.36% | 0.00% |
| 5 | `write<u8>+0x11c` | 96 | 1.73% | 2.54% | 0.00% |
| 6 | `<g1_wild_judge::enabled::Run>::alloc+0x19b` | 94 | 1.69% | 2.49% | 0.00% |
| 7 | `do_user_addr_fault+0xc8` | 92 | 1.65% | 0.00% | 5.14% |
| 8 | `alloc_with_class+0x95` | 76 | 1.37% | 2.01% | 0.00% |
| 9 | `_raw_spin_unlock_irqrestore+0x21` | 67 | 1.20% | 0.00% | 3.75% |
| 10 | `g1_wild_judge::enabled::a_alloc+0xb5` | 61 | 1.10% | 1.62% | 0.00% |
| 11 | `alloc_with_class+0x84` | 32 | 0.58% | 0.85% | 0.00% |
| 12 | `exp@@GLIBC_2.29+0xbf` | 29 | 0.52% | 0.77% | 0.00% |
| 13 | `log_size+0xf6b` | 29 | 0.52% | 0.77% | 0.00% |
| 14 | `free_unref_folios+0x5bb` | 28 | 0.50% | 0.00% | 1.57% |
| 15 | `__rmqueue_pcplist+0x61` | 27 | 0.49% | 0.00% | 1.51% |
| 16 | `alloc_with_class+0xad` | 24 | 0.43% | 0.64% | 0.00% |
| 17 | `zap_present_ptes.constprop.0+0x50` | 18 | 0.32% | 0.00% | 1.01% |
| 18 | `next+0xef0` | 17 | 0.31% | 0.45% | 0.00% |
| 19 | `log_size+0xf73` | 16 | 0.29% | 0.42% | 0.00% |
| 20 | `log_size+0xf55` | 15 | 0.27% | 0.40% | 0.00% |
| 21 | `log_size+0xf5f` | 15 | 0.27% | 0.40% | 0.00% |
| 22 | `<g1_wild_judge::enabled::Run>::alloc+0x88` | 14 | 0.25% | 0.37% | 0.00% |
| 23 | `exp@@GLIBC_2.29+0xb1` | 14 | 0.25% | 0.37% | 0.00% |
| 24 | `g1_wild_judge::enabled::a_alloc+0xd` | 14 | 0.25% | 0.37% | 0.00% |
| 25 | `2]>+0x95` | 12 | 0.22% | 0.32% | 0.00% |

Parsed `perf report` top rows (46 rows parsed, dso/symbol as reported):
- 25.93% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                                -      -`
- 19.37% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                                  -      -`
- 11.97% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_drain_freelist_batch                   -      -`
- 8.55% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                                               -      -`
- 7.41% `fp` `[.] g1_wild_judge::enabled::run_main                                                                                   -      -`
- 3.99% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                                    -      -`
- 3.13% `libm.so.6` `[.] exp@@GLIBC_2.29                                                                                                    -      -`
- 2.28% `[kernel.kallsyms]` `[k] _raw_spin_unlock_irqrestore                                                                                        -      -`
- 1.71% `[kernel.kallsyms]` `[k] do_user_addr_fault                                                                                                 -      -`
- 1.71% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch                            -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 1: 655 instruction lines, top instruction 87.910 %
  - slot 5: 123 instruction lines, top instruction 63.330 %
  - slot 7: 100 instruction lines, top instruction 18.180 %
  - slot 8: 99 instruction lines, top instruction 42.860 %
  - slot 2: missing (perf annotate produced nothing for 'runtime' on regrow-sefer (inlined or munged name): The target/p320-slot/perf/runs/regrow-sefer.16.perf.data data has no samples!)
  - slot 3: missing (perf annotate produced nothing for 'write<u8>' on regrow-sefer (inlined or munged name): The target/p320-slot/perf/runs/regrow-sefer.16.perf.data data has no samples!)
  - slot 4: missing (perf annotate produced nothing for 'alloc_with_class' on regrow-sefer (inlined or munged name): The target/p320-slot/perf/runs/regrow-sefer.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'log_size' on regrow-sefer (inlined or munged name): The target/p320-slot/perf/runs/regrow-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `None`, 0 instructions disassembled
  - slot 8: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 19039603, 1021 positions, hottest position Ir 182510 at ('51192', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 14826402, 54 positions, hottest position Ir 274563 at ('66482', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 12355335, 45 positions, hottest position Ir 274563 at ('103729', '0')
  - slot 4: fn `g1_wild_judge::enabled::a_dealloc` in `???`: self Ir 10288070, 53 positions, hottest position Ir 274563 at ('88185', '0')
  - slot 5: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 9335142, 34 positions, hottest position Ir 274563 at ('47415', '15')
  - slot 6: fn `g1_wild_judge::enabled::a_alloc` in `???`: self Ir 8957591, 45 positions, hottest position Ir 274563 at ('75363', '0')
  - slot 7: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal` in `???`: self Ir 6780541, 171 positions, hottest position Ir 273804 at ('89311', '0')
  - slot 8: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl` in `???`: self Ir 6727250, 239 positions, hottest position Ir 146889 at ('110185', '0')

#### regrow/mi
- 4955 samples over 685 leaf symbols; unknown FRAME OCCURRENCES 110 of 110192 frames (0.10% frame share); unknown-LEAF samples 27 of 4955 samples (0.54% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 70.05%, kernel 29.95%; samples whose stack crosses the page-fault path: 1311 (26.46%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `<g1_wild_judge::enabled::Run>::free+0x21` | 1172 | 23.65% | 33.77% | 0.00% |
| 2 | `kernel_init_pages+0x3a` | 964 | 19.46% | 0.00% | 64.96% |
| 3 | `mi_page_malloc_zero+0x10` | 710 | 14.33% | 20.46% | 0.00% |
| 4 | `_raw_spin_unlock_irqrestore+0x21` | 56 | 1.13% | 0.00% | 3.77% |
| 5 | `do_user_addr_fault+0xc8` | 55 | 1.11% | 0.00% | 3.71% |
| 6 | `mi_theap_malloc_zero_aligned_at+0x34` | 44 | 0.89% | 1.27% | 0.00% |
| 7 | `write<u8>+0x122` | 36 | 0.73% | 1.04% | 0.00% |
| 8 | `mi_theap_page_collect+0x8e` | 34 | 0.69% | 0.98% | 0.00% |
| 9 | `mi_page_free_list_extend+0x39` | 29 | 0.59% | 0.84% | 0.00% |
| 10 | `[unknown]` | 27 | 0.54% | 0.78% | 0.00% |
| 11 | `exp@@GLIBC_2.29+0xbf` | 25 | 0.50% | 0.72% | 0.00% |
| 12 | `next+0xef0` | 25 | 0.50% | 0.72% | 0.00% |
| 13 | `free_unref_folios+0x5bb` | 24 | 0.48% | 0.00% | 1.62% |
| 14 | `mi_page_queue_find_free_ex+0x59` | 23 | 0.46% | 0.66% | 0.00% |
| 15 | `mi_theap_malloc_zero_aligned_at+0x53` | 23 | 0.46% | 0.66% | 0.00% |
| 16 | `exp@@GLIBC_2.29+0x72` | 21 | 0.42% | 0.61% | 0.00% |
| 17 | `__rmqueue_pcplist+0x61` | 20 | 0.40% | 0.00% | 1.35% |
| 18 | `exp@@GLIBC_2.29+0xa8` | 19 | 0.38% | 0.55% | 0.00% |
| 19 | `exp@@GLIBC_2.29+0xb1` | 19 | 0.38% | 0.55% | 0.00% |
| 20 | `g1_wild_judge::enabled::a_alloc+0xd` | 18 | 0.36% | 0.52% | 0.00% |
| 21 | `log_size+0xf5f` | 18 | 0.36% | 0.52% | 0.00% |
| 22 | `mi_theap_malloc_zero_aligned_at_generic+0x1` | 18 | 0.36% | 0.52% | 0.00% |
| 23 | `exp@@GLIBC_2.29+0x82` | 16 | 0.32% | 0.46% | 0.00% |
| 24 | `zap_present_ptes.constprop.0+0x50` | 16 | 0.32% | 0.00% | 1.08% |
| 25 | `mi_rep_stosb+0x4d6` | 15 | 0.30% | 0.43% | 0.00% |

Parsed `perf report` top rows (47 rows parsed, dso/symbol as reported):
- 23.93% `fp` `[.] <g1_wild_judge::enabled::Run>::free        -      -`
- 20.33% `[kernel.kallsyms]` `[k] kernel_init_pages                          -      -`
- 15.74% `fp` `[.] _mi_page_malloc_zero                       -      -`
- 5.90% `fp` `[.] g1_wild_judge::enabled::run_main           -      -`
- 4.26% `libm.so.6` `[.] exp@@GLIBC_2.29                            -      -`
- 2.62% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc       -      -`
- 2.30% `fp` `[.] mi_page_queue_find_free_ex                 -      -`
- 1.64% `fp` `[.] mi_theap_malloc_zero_aligned_at_generic    -      -`
- 1.31% `[kernel.kallsyms]` `[k] do_user_addr_fault                         -      -`
- 1.31% `fp` `[.] mi_find_page                               -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 1: 655 instruction lines, top instruction 90.410 %
  - slot 3: 100 instruction lines, top instruction 38.460 %
  - slot 5: 358 instruction lines, top instruction 42.860 %
  - slot 7: 123 instruction lines, top instruction 37.500 %
  - slot 2: missing (perf annotate produced nothing for 'mi_page_malloc_zero' on regrow-mi (inlined or munged name): The target/p320-slot/perf/runs/regrow-mi.16.perf.data data has no samples!)
  - slot 4: missing (perf annotate produced nothing for 'log_size' on regrow-mi (inlined or munged name): The target/p320-slot/perf/runs/regrow-mi.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'mi_theap_malloc_zero_aligned_at' on regrow-mi (inlined or munged name): The target/p320-slot/perf/runs/regrow-mi.16.perf.data data has no samples!)
  - slot 8: missing (perf annotate produced nothing for 'grow_mix' on regrow-mi (inlined or munged name): The target/p320-slot/perf/runs/regrow-mi.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `mi_page_queue_find_free_ex`, 358 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 8: symbol `None`, 0 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 19039609, 1016 positions, hottest position Ir 182510 at ('91729', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 14826402, 54 positions, hottest position Ir 274563 at ('54077', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 12355335, 45 positions, hottest position Ir 274563 at ('73624', '0')
  - slot 4: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 9335142, 34 positions, hottest position Ir 274563 at ('47358', '15')
  - slot 5: fn `mi_page_queue_find_free_ex` in `???`: self Ir 6182782, 252 positions, hottest position Ir 136444 at ('66802', '0')
  - slot 6: fn `mi_free` in `???`: self Ir 5543759, 40 positions, hottest position Ir 274564 at ('69424', '0')
  - slot 7: fn `mi_theap_malloc_aligned` in `???`: self Ir 5056631, 25 positions, hottest position Ir 274563 at ('54316', '0')
  - slot 8: fn `_mi_malloc_generic` in `???`: self Ir 3961741, 69 positions, hottest position Ir 79212 at ('95966', '0')

### wild
#### wild/sefer
- 6752 samples over 895 leaf symbols; unknown FRAME OCCURRENCES 64 of 131510 frames (0.05% frame share); unknown-LEAF samples 0 of 6752 samples (0.00% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 86.66%, kernel 13.34%; samples whose stack crosses the page-fault path: 626 (9.27%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `write<u8>+0x11c` | 572 | 8.47% | 9.78% | 0.00% |
| 2 | `alloc_with_class+0x95` | 306 | 4.53% | 5.23% | 0.00% |
| 3 | `g1_wild_judge::enabled::a_alloc+0xb5` | 271 | 4.01% | 4.63% | 0.00% |
| 4 | `kernel_init_pages+0x3a` | 174 | 2.58% | 0.00% | 19.31% |
| 5 | `alloc_with_class+0x84` | 169 | 2.50% | 2.89% | 0.00% |
| 6 | `lane_second_accept+0x7a` | 152 | 2.25% | 2.60% | 0.00% |
| 7 | `write<u8>+0x122` | 123 | 1.82% | 2.10% | 0.00% |
| 8 | `lane_second_accept+0x6f` | 114 | 1.69% | 1.95% | 0.00% |
| 9 | `<g1_wild_judge::enabled::Run>::free+0x21` | 108 | 1.60% | 1.85% | 0.00% |
| 10 | `do_user_addr_fault+0xc8` | 102 | 1.51% | 0.00% | 11.32% |
| 11 | `log_size+0x19e` | 101 | 1.50% | 1.73% | 0.00% |
| 12 | `log_size+0x192` | 97 | 1.44% | 1.66% | 0.00% |
| 13 | `exp@@GLIBC_2.29+0xbf` | 96 | 1.42% | 1.64% | 0.00% |
| 14 | `runtime+0x1407` | 94 | 1.39% | 1.61% | 0.00% |
| 15 | `alloc_with_class+0xad` | 90 | 1.33% | 1.54% | 0.00% |
| 16 | `log_size+0x1a6` | 90 | 1.33% | 1.54% | 0.00% |
| 17 | `log_size+0x188` | 69 | 1.02% | 1.18% | 0.00% |
| 18 | `exp@@GLIBC_2.29+0xb1` | 66 | 0.98% | 1.13% | 0.00% |
| 19 | `lane_second_accept+0xa0` | 66 | 0.98% | 1.13% | 0.00% |
| 20 | `_raw_spin_unlock_irqrestore+0x21` | 63 | 0.93% | 0.00% | 6.99% |
| 21 | `alloc_with_class+0x98` | 61 | 0.90% | 1.04% | 0.00% |
| 22 | `asuint64+0x4` | 59 | 0.87% | 1.01% | 0.00% |
| 23 | `lane_second_accept+0xab` | 57 | 0.84% | 0.97% | 0.00% |
| 24 | `log_size+0x1a9` | 51 | 0.76% | 0.87% | 0.00% |
| 25 | `exp@@GLIBC_2.29+0x0` | 50 | 0.74% | 0.85% | 0.00% |

Parsed `perf report` top rows (56 rows parsed, dso/symbol as reported):
- 17.86% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                          -      -`
- 16.67% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                                     -      -`
- 10.95% `fp` `[.] g1_wild_judge::enabled::burst                                                                            -      -`
- 8.33% `libm.so.6` `[.] exp@@GLIBC_2.29                                                                                          -      -`
- 7.14% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                      -      -`
- 6.90% `fp` `[.] sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance                              -      -`
- 5.24% `fp` `[.] g1_wild_judge::enabled::a_dealloc                                                                        -      -`
- 3.57% `fp` `[.] sefer_registry::registry::heap_core::free::dealloc_fast::lane_bank_chance                                -      -`
- 3.10% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                        -      -`
- 2.38% `fp` `[.] g1_wild_judge::enabled::run_main                                                                         -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 3: 100 instruction lines, top instruction 17.140 %
  - slot 6: 99 instruction lines, top instruction 26.670 %
  - slot 7: 655 instruction lines, top instruction 13.330 %
  - slot 8: 123 instruction lines, top instruction 57.140 %
  - slot 1: missing (perf annotate produced nothing for 'alloc_with_class' on wild-sefer (inlined or munged name): The target/p320-slot/perf/runs/wild-sefer.16.perf.data data has no samples!)
  - slot 2: missing (perf annotate produced nothing for 'write<u8>' on wild-sefer (inlined or munged name): The target/p320-slot/perf/runs/wild-sefer.16.perf.data data has no samples!)
  - slot 4: missing (perf annotate produced nothing for 'lane_second_accept' on wild-sefer (inlined or munged name): The target/p320-slot/perf/runs/wild-sefer.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'log_size' on wild-sefer (inlined or munged name): The target/p320-slot/perf/runs/wild-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `None`, 0 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 7: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 8: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `g1_wild_judge::enabled::burst` in `???`: self Ir 23963942, 140 positions, hottest position Ir 341286 at ('82632', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 18882288, 54 positions, hottest position Ir 349672 at ('105857', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 15735996, 50 positions, hottest position Ir 349672 at ('70936', '0')
  - slot 4: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 11889766, 34 positions, hottest position Ir 349699 at ('47474', '15')
  - slot 5: fn `g1_wild_judge::enabled::a_alloc` in `???`: self Ir 11402150, 50 positions, hottest position Ir 349672 at ('119803', '0')
  - slot 6: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 10393912, 1016 positions, hottest position Ir 250000 at ('100836', '0')
  - slot 7: fn `g1_wild_judge::enabled::a_dealloc` in `???`: self Ir 9899133, 57 positions, hottest position Ir 349672 at ('52700', '0')
  - slot 8: fn `sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance` in `???`: self Ir 9040408, 45 positions, hottest position Ir 222092 at ('125348', '0')

#### wild/mi
- 5485 samples over 501 leaf symbols; unknown FRAME OCCURRENCES 68 of 106538 frames (0.06% frame share); unknown-LEAF samples 8 of 5485 samples (0.15% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 84.70%, kernel 15.30%; samples whose stack crosses the page-fault path: 765 (13.95%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 674 | 12.29% | 0.00% | 80.33% |
| 2 | `mi_page_malloc_zero+0x10` | 571 | 10.41% | 12.29% | 0.00% |
| 3 | `mi_theap_malloc_zero_aligned_at+0x34` | 175 | 3.19% | 3.77% | 0.00% |
| 4 | `log_size+0x188` | 126 | 2.30% | 2.71% | 0.00% |
| 5 | `log_size+0x192` | 124 | 2.26% | 2.67% | 0.00% |
| 6 | `exp@@GLIBC_2.29+0xbf` | 112 | 2.04% | 2.41% | 0.00% |
| 7 | `mi_free_ex+0x31` | 105 | 1.91% | 2.26% | 0.00% |
| 8 | `log_size+0x19e` | 103 | 1.88% | 2.22% | 0.00% |
| 9 | `runtime+0x1407` | 101 | 1.84% | 2.17% | 0.00% |
| 10 | `log_size+0x1a6` | 92 | 1.68% | 1.98% | 0.00% |
| 11 | `_mi_page_malloc_zero+0x24` | 82 | 1.49% | 1.76% | 0.00% |
| 12 | `<g1_wild_judge::enabled::Run>::free+0x21` | 77 | 1.40% | 1.66% | 0.00% |
| 13 | `mi_free_ex+0x29` | 75 | 1.37% | 1.61% | 0.00% |
| 14 | `exp@@GLIBC_2.29+0xb1` | 74 | 1.35% | 1.59% | 0.00% |
| 15 | `write<u8>+0x11c` | 52 | 0.95% | 1.12% | 0.00% |
| 16 | `mi_page_malloc_zero+0x19` | 49 | 0.89% | 1.05% | 0.00% |
| 17 | `g1_wild_judge::enabled::a_dealloc+0x13` | 48 | 0.88% | 1.03% | 0.00% |
| 18 | `asuint64+0x4` | 43 | 0.78% | 0.93% | 0.00% |
| 19 | `exp@@GLIBC_2.29+0x66` | 43 | 0.78% | 0.93% | 0.00% |
| 20 | `mi_page_malloc_zero+0x8` | 43 | 0.78% | 0.93% | 0.00% |
| 21 | `exp@@GLIBC_2.29+0x0` | 42 | 0.77% | 0.90% | 0.00% |
| 22 | `log_size+0x166` | 42 | 0.77% | 0.90% | 0.00% |
| 23 | `mi_free_ex+0x3a` | 42 | 0.77% | 0.90% | 0.00% |
| 24 | `clamp+0x1c1` | 41 | 0.75% | 0.88% | 0.00% |
| 25 | `mi_page_malloc_zero+0xb` | 41 | 0.75% | 0.88% | 0.00% |

Parsed `perf report` top rows (26 rows parsed, dso/symbol as reported):
- 17.70% `fp` `[.] g1_wild_judge::enabled::burst         -      -`
- 15.34% `fp` `[.] _mi_page_malloc_zero                  -      -`
- 13.86% `[kernel.kallsyms]` `[k] kernel_init_pages                     -      -`
- 8.85% `fp` `[.] <g1_wild_judge::enabled::Run>::free   -      -`
- 8.55% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc  -      -`
- 7.37% `libm.so.6` `[.] exp@@GLIBC_2.29                       -      -`
- 6.78% `fp` `[.] mi_theap_malloc_aligned               -      -`
- 5.60% `fp` `[.] mi_free                               -      -`
- 4.72% `fp` `[.] g1_wild_judge::enabled::run_main      -      -`
- 2.95% `fp` `[.] g1_wild_judge::enabled::a_dealloc     -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 3: 100 instruction lines, top instruction 20.000 %
  - slot 4: 655 instruction lines, top instruction 13.330 %
  - slot 7: 123 instruction lines, top instruction 13.790 %
  - slot 8: 77 instruction lines, top instruction 30.000 %
  - slot 1: missing (perf annotate produced nothing for 'mi_page_malloc_zero' on wild-mi (inlined or munged name): The target/p320-slot/perf/runs/wild-mi.16.perf.data data has no samples!)
  - slot 2: missing (perf annotate produced nothing for 'log_size' on wild-mi (inlined or munged name): The target/p320-slot/perf/runs/wild-mi.16.perf.data data has no samples!)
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
  - slot 8: symbol `g1_wild_judge::enabled::a_dealloc`, 76 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `g1_wild_judge::enabled::burst` in `???`: self Ir 23963942, 140 positions, hottest position Ir 341286 at ('66506', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 18882288, 54 positions, hottest position Ir 349672 at ('87731', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 15735996, 50 positions, hottest position Ir 349672 at ('72626', '0')
  - slot 4: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 11889766, 34 positions, hottest position Ir 349699 at ('47353', '15')
  - slot 5: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 10393918, 1011 positions, hottest position Ir 250000 at ('78048', '0')
  - slot 6: fn `mi_theap_malloc_aligned` in `???`: self Ir 7315318, 25 positions, hottest position Ir 349672 at ('87970', '0')
  - slot 7: fn `mi_free` in `???`: self Ir 6997244, 40 positions, hottest position Ir 349699 at ('67106', '0')
  - slot 8: fn `_mi_page_malloc_zero` in `???`: self Ir 3837174, 11 positions, hottest position Ir 348834 at ('110479', '0')

### phase
#### phase/sefer
- 23802 samples over 1326 leaf symbols; unknown FRAME OCCURRENCES 170 of 447892 frames (0.04% frame share); unknown-LEAF samples 3 of 23802 samples (0.01% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 93.48%, kernel 6.52%; samples whose stack crosses the page-fault path: 958 (4.02%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `write<u8>+0x11c` | 2878 | 12.09% | 12.94% | 0.00% |
| 2 | `alloc_with_class+0x95` | 1172 | 4.92% | 5.27% | 0.00% |
| 3 | `<g1_wild_judge::enabled::Run>::free+0x21` | 1138 | 4.78% | 5.11% | 0.00% |
| 4 | `g1_wild_judge::enabled::a_alloc+0xb5` | 1021 | 4.29% | 4.59% | 0.00% |
| 5 | `alloc_with_class+0x84` | 691 | 2.90% | 3.11% | 0.00% |
| 6 | `dealloc_fast+0x71` | 659 | 2.77% | 2.96% | 0.00% |
| 7 | `kernel_init_pages+0x3a` | 548 | 2.30% | 0.00% | 35.29% |
| 8 | `exp@@GLIBC_2.29+0xbf` | 495 | 2.08% | 2.22% | 0.00% |
| 9 | `log_size+0x192` | 451 | 1.89% | 2.03% | 0.00% |
| 10 | `write<u8>+0x122` | 449 | 1.89% | 2.02% | 0.00% |
| 11 | `log_size+0x19e` | 362 | 1.52% | 1.63% | 0.00% |
| 12 | `log_size+0x1a6` | 320 | 1.34% | 1.44% | 0.00% |
| 13 | `alloc_with_class+0xad` | 311 | 1.31% | 1.40% | 0.00% |
| 14 | `exp@@GLIBC_2.29+0xb1` | 311 | 1.31% | 1.40% | 0.00% |
| 15 | `log_size+0x188` | 298 | 1.25% | 1.34% | 0.00% |
| 16 | `dealloc_fast+0xba` | 291 | 1.22% | 1.31% | 0.00% |
| 17 | `exp@@GLIBC_2.29+0x0` | 228 | 0.96% | 1.02% | 0.00% |
| 18 | `2]>+0x95` | 200 | 0.84% | 0.90% | 0.00% |
| 19 | `asuint64+0x4` | 198 | 0.83% | 0.89% | 0.00% |
| 20 | `alloc_with_class+0x89` | 192 | 0.81% | 0.86% | 0.00% |
| 21 | `dealloc_fast+0x4e` | 188 | 0.79% | 0.84% | 0.00% |
| 22 | `log_size+0x1a9` | 187 | 0.79% | 0.84% | 0.00% |
| 23 | `alloc_with_class+0x8d` | 186 | 0.78% | 0.84% | 0.00% |
| 24 | `runtime+0xeb` | 181 | 0.76% | 0.81% | 0.00% |
| 25 | `2]>+0x91` | 169 | 0.71% | 0.76% | 0.00% |

Parsed `perf report` top rows (70 rows parsed, dso/symbol as reported):
- 19.59% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                          -      -`
- 18.78% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                                     -      -`
- 15.71% `fp` `[.] g1_wild_judge::enabled::burst                                                                            -      -`
- 9.80% `libm.so.6` `[.] exp@@GLIBC_2.29                                                                                          -      -`
- 9.73% `fp` `[.] g1_wild_judge::enabled::a_dealloc                                                                        -      -`
- 9.25% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                      -      -`
- 3.47% `fp` `[.] g1_wild_judge::enabled::run_main                                                                         -      -`
- 2.31% `fp` `[.] <sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_park                                -      -`
- 2.24% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                        -      -`
- 1.77% `fp` `[.] <sefer_registry::registry::heap_core::core::HeapCore>::refill_magazine_miss                              -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 3: 100 instruction lines, top instruction 20.140 %
  - slot 4: 655 instruction lines, top instruction 48.530 %
  - slot 7: 99 instruction lines, top instruction 24.650 %
  - slot 8: 123 instruction lines, top instruction 62.680 %
  - slot 1: missing (perf annotate produced nothing for 'write<u8>' on phase-sefer (inlined or munged name): The target/p320-slot/perf/runs/phase-sefer.16.perf.data data has no samples!)
  - slot 2: missing (perf annotate produced nothing for 'alloc_with_class' on phase-sefer (inlined or munged name): The target/p320-slot/perf/runs/phase-sefer.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'log_size' on phase-sefer (inlined or munged name): The target/p320-slot/perf/runs/phase-sefer.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'dealloc_fast' on phase-sefer (inlined or munged name): The target/p320-slot/perf/runs/phase-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `None`, 0 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 8: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `g1_wild_judge::enabled::burst` in `???`: self Ir 262343348, 140 positions, hottest position Ir 3736224 at ('119355', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 206347122, 54 positions, hottest position Ir 3821243 at ('55738', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 171956105, 50 positions, hottest position Ir 3821243 at ('87600', '0')
  - slot 4: fn `g1_wild_judge::enabled::a_dealloc` in `???`: self Ir 162692125, 57 positions, hottest position Ir 3821243 at ('59732', '0')
  - slot 5: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 130153700, 34 positions, hottest position Ir 3828050 at ('47299', '223')
  - slot 6: fn `g1_wild_judge::enabled::a_alloc` in `???`: self Ir 124751985, 50 positions, hottest position Ir 3821243 at ('65180', '0')
  - slot 7: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 18764796, 1323 positions, hottest position Ir 250000 at ('78193', '0')
  - slot 8: fn `<sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_park` in `???`: self Ir 13935143, 127 positions, hottest position Ir 231703 at ('112314', '0')

#### phase/mi
- 20088 samples over 888 leaf symbols; unknown FRAME OCCURRENCES 160 of 359910 frames (0.04% frame share); unknown-LEAF samples 81 of 20088 samples (0.40% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 94.73%, kernel 5.27%; samples whose stack crosses the page-fault path: 957 (4.76%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `mi_page_malloc_zero+0x10` | 2796 | 13.92% | 14.69% | 0.00% |
| 2 | `kernel_init_pages+0x3a` | 864 | 4.30% | 0.00% | 81.66% |
| 3 | `mi_theap_malloc_zero_aligned_at+0x34` | 663 | 3.30% | 3.48% | 0.00% |
| 4 | `<g1_wild_judge::enabled::Run>::free+0x21` | 608 | 3.03% | 3.19% | 0.00% |
| 5 | `mi_free_ex+0x31` | 497 | 2.47% | 2.61% | 0.00% |
| 6 | `exp@@GLIBC_2.29+0xbf` | 473 | 2.35% | 2.49% | 0.00% |
| 7 | `log_size+0x192` | 464 | 2.31% | 2.44% | 0.00% |
| 8 | `_mi_page_malloc_zero+0x24` | 436 | 2.17% | 2.29% | 0.00% |
| 9 | `log_size+0x19e` | 417 | 2.08% | 2.19% | 0.00% |
| 10 | `log_size+0x1a6` | 331 | 1.65% | 1.74% | 0.00% |
| 11 | `log_size+0x188` | 315 | 1.57% | 1.66% | 0.00% |
| 12 | `mi_free_ex+0x29` | 285 | 1.42% | 1.50% | 0.00% |
| 13 | `exp@@GLIBC_2.29+0xb1` | 271 | 1.35% | 1.42% | 0.00% |
| 14 | `exp@@GLIBC_2.29+0x0` | 243 | 1.21% | 1.28% | 0.00% |
| 15 | `g1_wild_judge::enabled::a_dealloc+0x13` | 229 | 1.14% | 1.20% | 0.00% |
| 16 | `write<u8>+0x122` | 229 | 1.14% | 1.20% | 0.00% |
| 17 | `write<u8>+0x11c` | 223 | 1.11% | 1.17% | 0.00% |
| 18 | `asuint64+0x4` | 206 | 1.03% | 1.08% | 0.00% |
| 19 | `mi_page_malloc_zero+0xb` | 202 | 1.01% | 1.06% | 0.00% |
| 20 | `mi_page_malloc_zero+0x8` | 184 | 0.92% | 0.97% | 0.00% |
| 21 | `mi_free_ex+0x3a` | 177 | 0.88% | 0.93% | 0.00% |
| 22 | `clamp+0x1c1` | 152 | 0.76% | 0.80% | 0.00% |
| 23 | `exp@@GLIBC_2.29+0xa8` | 148 | 0.74% | 0.78% | 0.00% |
| 24 | `log_size+0x1a9` | 148 | 0.74% | 0.78% | 0.00% |
| 25 | `<g1_wild_judge::enabled::Run>::free+0x28` | 144 | 0.72% | 0.76% | 0.00% |

Parsed `perf report` top rows (58 rows parsed, dso/symbol as reported):
- 18.36% `fp` `[.] _mi_page_malloc_zero                       -      -`
- 15.78% `fp` `[.] g1_wild_judge::enabled::burst              -      -`
- 10.71% `fp` `[.] <g1_wild_judge::enabled::Run>::free        -      -`
- 10.55% `libm.so.6` `[.] exp@@GLIBC_2.29                            -      -`
- 9.26% `fp` `[.] mi_free                                    -      -`
- 8.86% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc       -      -`
- 6.12% `fp` `[.] mi_theap_malloc_aligned                    -      -`
- 4.19% `[kernel.kallsyms]` `[k] kernel_init_pages                          -      -`
- 3.70% `fp` `[.] g1_wild_judge::enabled::a_dealloc          -      -`
- 3.30% `fp` `[.] g1_wild_judge::enabled::run_main           -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 2: 100 instruction lines, top instruction 23.660 %
  - slot 4: 655 instruction lines, top instruction 27.070 %
  - slot 7: 123 instruction lines, top instruction 17.270 %
  - slot 8: 77 instruction lines, top instruction 28.260 %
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
  - slot 1: fn `g1_wild_judge::enabled::burst` in `???`: self Ir 262343348, 140 positions, hottest position Ir 3736224 at ('110377', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 206347122, 54 positions, hottest position Ir 3821243 at ('106718', '0')
  - slot 3: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 171956105, 50 positions, hottest position Ir 3821243 at ('89806', '0')
  - slot 4: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 133981750, 35 positions, hottest position Ir 3828050 at ('46980', '116')
  - slot 5: fn `mi_theap_malloc_aligned` in `???`: self Ir 79871439, 25 positions, hottest position Ir 3821243 at ('106957', '0')
  - slot 6: fn `mi_free` in `???`: self Ir 76716180, 40 positions, hottest position Ir 3826523 at ('83223', '0')
  - slot 7: fn `_mi_page_malloc_zero` in `???`: self Ir 41935751, 11 positions, hottest position Ir 3812341 at ('110102', '0')
  - slot 8: fn `g1_wild_judge::enabled::a_alloc` in `???`: self Ir 34391187, 9 positions, hottest position Ir 3821243 at ('57812', '0')

### grow1k (control)
#### grow1k/sefer
- 3306 samples over 611 leaf symbols; unknown FRAME OCCURRENCES 46 of 101947 frames (0.05% frame share); unknown-LEAF samples 0 of 3306 samples (0.00% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 27.28%, kernel 72.72%; samples whose stack crosses the page-fault path: 2089 (63.19%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 1771 | 53.57% | 0.00% | 73.67% |
| 2 | `<g1_wild_judge::enabled::Run>::free+0x21` | 53 | 1.60% | 5.88% | 0.00% |
| 3 | `dealloc_fast+0x71` | 50 | 1.51% | 5.54% | 0.00% |
| 4 | `_raw_spin_unlock_irqrestore+0x21` | 49 | 1.48% | 0.00% | 2.04% |
| 5 | `free_unref_folios+0x5bb` | 47 | 1.42% | 0.00% | 1.96% |
| 6 | `do_user_addr_fault+0xc8` | 43 | 1.30% | 0.00% | 1.79% |
| 7 | `write<u8>+0x11c` | 33 | 1.00% | 3.66% | 0.00% |
| 8 | `g1_wild_judge::enabled::a_alloc+0xb5` | 32 | 0.97% | 3.55% | 0.00% |
| 9 | `issue_tile+0x87c` | 25 | 0.76% | 2.77% | 0.00% |
| 10 | `kind_at+0x50f` | 20 | 0.60% | 2.22% | 0.00% |
| 11 | `__rmqueue_pcplist+0x61` | 18 | 0.54% | 0.00% | 0.75% |
| 12 | `__rmqueue_pcplist+0x110` | 17 | 0.51% | 0.00% | 0.71% |
| 13 | `dealloc_fast+0x4e` | 17 | 0.51% | 1.88% | 0.00% |
| 14 | `dealloc_fast+0x66` | 17 | 0.51% | 1.88% | 0.00% |
| 15 | `write<core::ptr::Unaligned<*mut u8>>+0x245` | 17 | 0.51% | 1.88% | 0.00% |
| 16 | `dealloc_fast+0xba` | 16 | 0.48% | 1.77% | 0.00% |
| 17 | `write<u8>+0x122` | 16 | 0.48% | 1.77% | 0.00% |
| 18 | `push_mut<*mut u8, alloc::alloc::Global>+0x26ba` | 14 | 0.42% | 1.55% | 0.00% |
| 19 | `alloc_with_class+0x95` | 11 | 0.33% | 1.22% | 0.00% |
| 20 | `dealloc_fast+0x99` | 11 | 0.33% | 1.22% | 0.00% |
| 21 | `<g1_wild_judge::enabled::Run>::alloc+0x1b0` | 10 | 0.30% | 1.11% | 0.00% |
| 22 | `free_unref_folios+0x5b7` | 10 | 0.30% | 0.00% | 0.42% |
| 23 | `<g1_wild_judge::enabled::Run>::free+0x391` | 9 | 0.27% | 1.00% | 0.00% |
| 24 | `class_for_small_align+0x75` | 9 | 0.27% | 1.00% | 0.00% |
| 25 | `g1_wild_judge::enabled::a_alloc+0x5` | 9 | 0.27% | 1.00% | 0.00% |

Parsed `perf report` top rows (44 rows parsed, dso/symbol as reported):
- 49.51% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                    -      -`
- 8.25% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                                 -      -`
- 3.88% `[kernel.kallsyms]` `[k] free_unref_folios                                                                                    -      -`
- 3.88% `fp` `[.] g1_wild_judge::enabled::a_dealloc                                                                    -      -`
- 3.40% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                  -      -`
- 2.91% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch              -      -`
- 1.94% `[kernel.kallsyms]` `[k] __rmqueue_pcplist                                                                                    -      -`
- 1.94% `[kernel.kallsyms]` `[k] _raw_spin_unlock_irqrestore                                                                          -      -`
- 1.94% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal         -      -`
- 1.94% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                      -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 2: 655 instruction lines, top instruction 42.860 %
  - slot 3: 123 instruction lines, top instruction 17.650 %
  - slot 4: 99 instruction lines, top instruction 50.000 %
  - slot 6: 758 instruction lines, top instruction 16.670 %
  - slot 1: missing (perf annotate produced nothing for 'dealloc_fast' on grow1k-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow1k-sefer.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'write<u8>' on grow1k-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow1k-sefer.16.perf.data data has no samples!)
  - slot 7: missing (perf annotate produced nothing for 'issue_tile' on grow1k-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow1k-sefer.16.perf.data data has no samples!)
  - slot 8: missing (perf annotate produced nothing for 'alloc_with_class' on grow1k-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow1k-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `None`, 0 instructions disassembled
  - slot 2: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 3: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 4: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch`, 755 instructions disassembled
  - slot 7: symbol `None`, 0 instructions disassembled
  - slot 8: symbol `None`, 0 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 14155776, 54 positions, hottest position Ir 262144 at ('63133', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 11796480, 45 positions, hottest position Ir 262144 at ('57447', '0')
  - slot 3: fn `g1_wild_judge::enabled::a_dealloc` in `???`: self Ir 11169785, 53 positions, hottest position Ir 262144 at ('116148', '0')
  - slot 4: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch` in `???`: self Ir 9760788, 205 positions, hottest position Ir 262144 at ('82039', '0')
  - slot 5: fn `g1_wild_judge::enabled::a_alloc` in `???`: self Ir 8552456, 45 positions, hottest position Ir 262144 at ('77486', '0')
  - slot 6: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl` in `???`: self Ir 6394733, 198 positions, hottest position Ir 125825 at ('107543', '0')
  - slot 7: fn `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal` in `???`: self Ir 6296035, 164 positions, hottest position Ir 262212 at ('52681', '0')
  - slot 8: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 4986155, 899 positions, hottest position Ir 262144 at ('87811', '0')

#### grow1k/mi
- 3348 samples over 627 leaf symbols; unknown FRAME OCCURRENCES 188 of 103241 frames (0.18% frame share); unknown-LEAF samples 51 of 3348 samples (1.52% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 35.69%, kernel 64.31%; samples whose stack crosses the page-fault path: 1977 (59.05%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 1706 | 50.96% | 0.00% | 79.24% |
| 2 | `<g1_wild_judge::enabled::Run>::free+0x21` | 61 | 1.82% | 5.10% | 0.00% |
| 3 | `free_unref_folios+0x5bb` | 56 | 1.67% | 0.00% | 2.60% |
| 4 | `[unknown]` | 51 | 1.52% | 4.27% | 0.00% |
| 5 | `mi_free_ex+0x31` | 44 | 1.31% | 3.68% | 0.00% |
| 6 | `_raw_spin_unlock_irqrestore+0x21` | 35 | 1.05% | 0.00% | 1.63% |
| 7 | `mi_theap_malloc_zero_aligned_at+0x34` | 30 | 0.90% | 2.51% | 0.00% |
| 8 | `mi_rep_stosb+0x4d6` | 27 | 0.81% | 2.26% | 0.00% |
| 9 | `do_user_addr_fault+0xc8` | 25 | 0.75% | 0.00% | 1.16% |
| 10 | `mi_page_malloc_zero+0x10` | 23 | 0.69% | 1.92% | 0.00% |
| 11 | `__rmqueue_pcplist+0x110` | 19 | 0.57% | 0.00% | 0.88% |
| 12 | `mi_block_set_nextx+0x40` | 18 | 0.54% | 1.51% | 0.00% |
| 13 | `g1_wild_judge::enabled::a_alloc+0x18` | 14 | 0.42% | 1.17% | 0.00% |
| 14 | `mi_page_extend_free.isra.0+0xf2` | 13 | 0.39% | 1.09% | 0.00% |
| 15 | `_mi_page_malloc_zero+0x24` | 12 | 0.36% | 1.00% | 0.00% |
| 16 | `hyperv_flush_tlb_multi+0x390` | 12 | 0.36% | 0.00% | 0.56% |
| 17 | `mi_page_free_quick_collect+0x61` | 12 | 0.36% | 1.00% | 0.00% |
| 18 | `__rmqueue_pcplist+0x61` | 11 | 0.33% | 0.00% | 0.51% |
| 19 | `mi_free_ex+0x29` | 11 | 0.33% | 0.92% | 0.00% |
| 20 | `write<*mut u8>+0x2690` | 11 | 0.33% | 0.92% | 0.00% |
| 21 | `as_mut<g1_wild_judge::enabled::Prof>+0x2f3` | 10 | 0.30% | 0.84% | 0.00% |
| 22 | `lt+0x269f` | 10 | 0.30% | 0.84% | 0.00% |
| 23 | `mi_theap_malloc_zero_aligned_at+0x30` | 10 | 0.30% | 0.84% | 0.00% |
| 24 | `zap_present_ptes.constprop.0+0x50` | 10 | 0.30% | 0.00% | 0.46% |
| 25 | `<g1_wild_judge::enabled::Run>::alloc+0x1ca` | 9 | 0.27% | 0.75% | 0.00% |

Parsed `perf report` top rows (51 rows parsed, dso/symbol as reported):
- 49.53% `[kernel.kallsyms]` `[k] kernel_init_pages                          -      -`
- 4.25% `fp` `[.] <g1_wild_judge::enabled::Run>::free        -      -`
- 3.77% `fp` `[.] mi_free                                    -      -`
- 3.30% `[kernel.kallsyms]` `[k] free_unref_folios                          -      -`
- 2.83% `fp` `[.] g1_wild_judge::enabled::run_main           -      -`
- 2.36% `[kernel.kallsyms]` `[k] _raw_spin_unlock_irqrestore                -      -`
- 2.36% `fp` `[.] mi_page_queue_find_free_ex                 -      -`
- 1.89% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc       -      -`
- 1.89% `fp` `[.] mi_theap_malloc_zero_aligned_at_generic    -      -`
- 1.42% `[kernel.kallsyms]` `[k] __rmqueue_pcplist                          -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 1: 655 instruction lines, top instruction 22.220 %
  - slot 2: 358 instruction lines, top instruction 20.000 %
  - slot 3: 123 instruction lines, top instruction 25.000 %
  - slot 8: 99 instruction lines, top instruction 50.000 %
  - slot 4: missing (perf annotate produced nothing for 'mi_free_ex' on grow1k-mi (inlined or munged name): The target/p320-slot/perf/runs/grow1k-mi.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for '[unknown]' on grow1k-mi (inlined or munged name): The target/p320-slot/perf/runs/grow1k-mi.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'mi_theap_malloc_zero_aligned_at' on grow1k-mi (inlined or munged name): The target/p320-slot/perf/runs/grow1k-mi.16.perf.data data has no samples!)
  - slot 7: missing (perf annotate produced nothing for 'mi_page_malloc_zero' on grow1k-mi (inlined or munged name): The target/p320-slot/perf/runs/grow1k-mi.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `mi_page_queue_find_free_ex`, 358 instructions disassembled
  - slot 3: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `None`, 0 instructions disassembled
  - slot 8: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `<g1_wild_judge::enabled::Run>::alloc` in `???`: self Ir 14155776, 54 positions, hottest position Ir 262144 at ('62995', '0')
  - slot 2: fn `<g1_wild_judge::enabled::Run>::free` in `???`: self Ir 11796480, 45 positions, hottest position Ir 262144 at ('76907', '0')
  - slot 3: fn `mi_page_queue_find_free_ex` in `???`: self Ir 8612615, 123 positions, hottest position Ir 196557 at ('59512', '0')
  - slot 4: fn `mi_theap_malloc_aligned` in `???`: self Ir 5373952, 25 positions, hottest position Ir 262144 at ('63234', '0')
  - slot 5: fn `mi_free` in `???`: self Ir 5296107, 40 positions, hottest position Ir 262145 at ('64778', '0')
  - slot 6: fn `g1_wild_judge::enabled::run_main` in `???`: self Ir 4986161, 894 positions, hottest position Ir 262144 at ('69894', '0')
  - slot 7: fn `_mi_malloc_generic` in `???`: self Ir 3277740, 69 positions, hottest position Ir 65536 at ('86538', '0')
  - slot 8: fn `mi_theap_malloc_zero_aligned_at_generic` in `???`: self Ir 3080192, 47 positions, hottest position Ir 65536 at ('86297', '0')

This slot is measurement-only: there is NO preregistered decision
rule and the ratios above are descriptive. The optimization-lever
decision protocol still applies to any lever extracted from the
profiles (docs/perf/ALLOCATOR_LEVER_DECISION_PROTOCOL.md); the
flamegraph-to-OPT method follows docs/PROFILE_FLAMEGRAPHS.md; the
second-pass analysis plan and the limitations of hosted-runner
software sampling are documented in
docs/research/320_profiling_plan.md.
