# P320 profiling slot — paired G1 judge, cpu-clock flamegraphs, Callgrind fallback

Derived only from the raw JSONL files and machine.txt plus the
supplied folded / perf-report artifacts (parsed here, not merely
linked). One child judge process per launch; the TIMED campaign is
the PLAIN build (no frame pointers), sha256
`db5026112fbf064751e8e10029f221387c14c89bf9f6594d96defe009fa17135`; the PROFILED campaign is the FP
build (`RUSTFLAGS=-C force-frame-pointers=yes` + line tables),
sha256 `91a44d494f56cc63756b982e5c6756df97965ef3d87faf70f7281b6b01218335`, EVERY launch wrapped as
`perf record -F 1999 -e cpu-clock --call-graph fp` with its own
perf.data (16 per scenario x arm, then collapsed and SUMMED into
one folded file per cell before rendering).

HEAD `3397c5ab09a4cb4aee740821b8d52d3073b97e2d`, rustc 1.100.1 (20ddd0171 2026-11-25), CPU: AMD EPYC 9V74 80-Core Processor (4 logical cores)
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
| grow64 | sefer | 16 | 11.800 | 3.35544e+07 | 1335122.0 | 36459.5 | 0 |
| grow64 | mi | 16 | 9.569 | 3.35544e+07 | 1189790.0 | 33426 | 0 |
| growmix | sefer | 16 | 73.489 | 2.92039e+06 | 1336198.0 | 9697 | 0 |
| growmix | mi | 16 | 63.840 | 2.92039e+06 | 1190300.0 | 6450 | 0 |
| regrow | sefer | 16 | 74.088 | 2.19153e+06 | 676730.0 | 8566 | 0 |
| regrow | mi | 16 | 65.093 | 2.19153e+06 | 602748.0 | 6152 | 0 |
| wild | sefer | 16 | 22.020 | 8.57346e+06 | 121928.0 | 9082 | 0 |
| wild | mi | 16 | 14.632 | 8.57346e+06 | 430874.0 | 738 | 0 |
| phase | sefer | 16 | 15.504 | 3.66267e+07 | 321372.0 | 7028 | 0 |
| phase | mi | 16 | 13.236 | 3.66267e+07 | 559834.0 | 803.5 | 0 |
| grow1k | sefer | 16 | 37.870 | 2.09715e+06 | 1146076.0 | 4396.5 | 0 |
| grow1k | mi | 16 | 36.264 | 2.09715e+06 | 1066920.0 | 2705.5 | 0 |

Paired TIMED ratio sefer/mi of ns/op: per-rep log ratios,
geometric mean with a 95% two-sided Student-t interval (df 15):

| scenario | gm ratio [95% CI] |
|---|---|
| grow64 | 1.2236 [1.1985; 1.2493] (n=16, df=15, t=2.131) |
| growmix | 1.1559 [1.1069; 1.2072] (n=16, df=15, t=2.131) |
| regrow | 1.1358 [1.1202; 1.1517] (n=16, df=15, t=2.131) |
| wild | 1.5022 [1.4781; 1.5266] (n=16, df=15, t=2.131) |
| phase | 1.1657 [1.1436; 1.1882] (n=16, df=15, t=2.131) |
| grow1k (control) | 1.0447 [1.0355; 1.0541] (n=16, df=15, t=2.131) |

PROFILED campaign (FP build under cpu-clock sampling —
these times INCLUDE the profiler overhead and are NOT
comparable with the TIMED table; they exist so every one of
the 16 per-cell launches carries its own perf.data whose
stacks are folded into the per-cell tables below):

| scenario | arm | median ns/op UNDER SAMPLING |
|---|---|---:|
| grow64 | sefer | 12.465 |
| grow64 | mi | 10.216 |
| growmix | sefer | 74.124 |
| growmix | mi | 62.934 |
| regrow | sefer | 76.356 |
| regrow | mi | 64.614 |
| wild | sefer | 22.230 |
| wild | mi | 14.878 |
| phase | sefer | 15.828 |
| phase | mi | 13.491 |
| grow1k | sefer | 38.861 |
| grow1k | mi | 36.821 |

Sampling:

- available: the workflow verified software cpu-clock recording (`perf list sw` and `perf stat -e cpu-clock` outputs are advisory evidence; the probe record is DEFINITIVE, and a failed sysctl counts as perf unavailable) with `perf_event_paranoid=-1` / `kptr_restrict=0` applied and saved) before profiling; flamegraphs and normalized diff graphs come from the installed Inferno commands (collapse-perf / fold / diff-folded / flamegraph), Callgrind ran on the PLAIN no-FP build with `--dump-instr=yes --cache-sim=yes --LL=33554432,16,64` at scale 0.25.

Per-cell profiles (folded = aggregate of that cell's 16
launches; symbol self time = leaf-frame count):

### grow64
#### grow64/sefer
- 13606 samples over 1435 leaf symbols; unknown FRAME OCCURRENCES 46 of 312736 frames (0.01% frame share); unknown-LEAF samples 1 of 13606 samples (0.01% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 71.10%, kernel 28.90%; samples whose stack crosses the page-fault path: 3054 (22.45%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 1501 | 11.03% | 0.00% | 38.17% |
| 2 | `dealloc_fast+0x71` | 829 | 6.09% | 8.57% | 0.00% |
| 3 | `g1_wild_judge::enabled::a_alloc+0xb5` | 471 | 3.46% | 4.87% | 0.00% |
| 4 | `_raw_spin_unlock_irqrestore+0x21` | 366 | 2.69% | 0.00% | 9.31% |
| 5 | `write<u8>+0x11c` | 329 | 2.42% | 3.40% | 0.00% |
| 6 | `do_user_addr_fault+0xc8` | 305 | 2.24% | 0.00% | 7.76% |
| 7 | `kind_at+0x50f` | 254 | 1.87% | 2.63% | 0.00% |
| 8 | `write<u8>+0x122` | 223 | 1.64% | 2.31% | 0.00% |
| 9 | `dealloc_fast+0x66` | 211 | 1.55% | 2.18% | 0.00% |
| 10 | `2]>+0x91` | 201 | 1.48% | 2.08% | 0.00% |
| 11 | `alloc_with_class+0x95` | 179 | 1.32% | 1.85% | 0.00% |
| 12 | `dealloc_fast+0xba` | 178 | 1.31% | 1.84% | 0.00% |
| 13 | `push_mut<*mut u8, alloc::alloc::Global>+0x2644` | 152 | 1.12% | 1.57% | 0.00% |
| 14 | `dealloc_fast+0x4e` | 131 | 0.96% | 1.35% | 0.00% |
| 15 | `dealloc_fast+0xa0` | 129 | 0.95% | 1.33% | 0.00% |
| 16 | `__rmqueue_pcplist+0x61` | 127 | 0.93% | 0.00% | 3.23% |
| 17 | `<g1_wild_judge::enabled::Run>::alloc+0x0` | 123 | 0.90% | 1.27% | 0.00% |
| 18 | `zap_present_ptes.constprop.0+0x50` | 113 | 0.83% | 0.00% | 2.87% |
| 19 | `<g1_wild_judge::enabled::Run>::alloc+0xd` | 111 | 0.82% | 1.15% | 0.00% |
| 20 | `2]>+0x8b` | 108 | 0.79% | 1.12% | 0.00% |
| 21 | `{closure#1}+0x18` | 106 | 0.78% | 1.10% | 0.00% |
| 22 | `<g1_wild_judge::enabled::Run>::alloc+0x1ca` | 105 | 0.77% | 1.09% | 0.00% |
| 23 | `g1_wild_judge::enabled::a_alloc+0x14` | 100 | 0.73% | 1.03% | 0.00% |
| 24 | `g1_wild_judge::enabled::a_alloc+0x0` | 99 | 0.73% | 1.02% | 0.00% |
| 25 | `write<*mut u8>+0x2640` | 99 | 0.73% | 1.02% | 0.00% |

Parsed `perf report` top rows (87 rows parsed, dso/symbol as reported):
- 15.01% `fp` `[.] g1_wild_judge::enabled::a_dealloc                                                                                                                                            -      -`
- 12.85% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                                                                                                         -      -`
- 12.73% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                                                                                              -      -`
- 10.44% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                                                                                            -      -`
- 7.92% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                                                                                          -      -`
- 4.92% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl                                                                          -      -`
- 4.32% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch                                                                                      -      -`
- 3.60% `fp` `[.] g1_wild_judge::enabled::run_main                                                                                                                                             -      -`
- 3.36% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal                                                                                 -      -`
- 2.88% `[kernel.kallsyms]` `[k] _raw_spin_unlock_irqrestore                                                                                                                                                  -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 2: 123 instruction lines, top instruction 19.630 %
  - slot 3: 655 instruction lines, top instruction 16.670 %
  - slot 4: 99 instruction lines, top instruction 43.400 %
  - slot 8: 77 instruction lines, top instruction 36.800 %
  - slot 1: missing (perf annotate produced nothing for 'dealloc_fast' on grow64-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow64-sefer.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'write<u8>' on grow64-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow64-sefer.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'alloc_with_class' on grow64-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow64-sefer.16.perf.data data has no samples!)
  - slot 7: missing (perf annotate produced nothing for ' 2]>' on grow64-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow64-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `None`, 0 instructions disassembled
  - slot 2: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 3: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 4: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `None`, 0 instructions disassembled
  - slot 8: symbol `g1_wild_judge::enabled::a_dealloc`, 76 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `0x0000000000023dc0` in `???`: self Ir 1259393580, 22 positions, hottest position Ir 1259112504 at ('3914', '0')
  - slot 2: fn `(below main)` in `./csu/../sysdeps/nptl/libc_start_call_main.h`: self Ir 1258689596, 25 positions, hottest position Ir 1256396012 at ('61512', '3003')
  - slot 3: fn `main` in `None`: self Ir 1256396010, 10 positions, hottest position Ir 1256396001 at ('37621', '0')
  - slot 4: fn `std::rt::lang_start::<()>::{closure#0}` in `None`: self Ir 1256279483, 5 positions, hottest position Ir 1256279479 at ('31982', '0')
  - slot 5: fn `std::sys::backtrace::__rust_begin_short_backtrace::<fn(), ()>` in `None`: self Ir 1256279477, 3 positions, hottest position Ir 1256279475 at ('26424', '0')
  - slot 6: fn `g1_wild_judge::enabled::run_main` in `None`: self Ir 1256279460, 867 positions, hottest position Ir 650722090 at ('44359', '0')
  - slot 7: fn `<g1_wild_judge::enabled::Run>::alloc` in `None`: self Ir 633944874, 54 positions, hottest position Ir 411646762 at ('26546', '0')
  - slot 8: fn `<g1_wild_judge::enabled::Run>::free` in `None`: self Ir 513200212, 45 positions, hottest position Ir 328650836 at ('24552', '0')

#### grow64/mi
- 11194 samples over 980 leaf symbols; unknown FRAME OCCURRENCES 171 of 245772 frames (0.07% frame share); unknown-LEAF samples 44 of 11194 samples (0.39% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 69.73%, kernel 30.27%; samples whose stack crosses the page-fault path: 2823 (25.22%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 1364 | 12.19% | 0.00% | 40.26% |
| 2 | `mi_free_ex+0x31` | 483 | 4.31% | 6.19% | 0.00% |
| 3 | `mi_theap_malloc_zero_aligned_at+0x34` | 466 | 4.16% | 5.97% | 0.00% |
| 4 | `mi_page_malloc_zero+0x10` | 416 | 3.72% | 5.33% | 0.00% |
| 5 | `mi_page_free_list_extend+0x39` | 357 | 3.19% | 4.57% | 0.00% |
| 6 | `_raw_spin_unlock_irqrestore+0x21` | 303 | 2.71% | 0.00% | 8.94% |
| 7 | `do_user_addr_fault+0xc8` | 242 | 2.16% | 0.00% | 7.14% |
| 8 | `mi_free_ex+0x29` | 237 | 2.12% | 3.04% | 0.00% |
| 9 | `mi_block_set_nextx+0x40` | 200 | 1.79% | 2.56% | 0.00% |
| 10 | `push_mut<*mut u8, alloc::alloc::Global>+0x2644` | 143 | 1.28% | 1.83% | 0.00% |
| 11 | `zap_present_ptes.constprop.0+0x50` | 134 | 1.20% | 0.00% | 3.96% |
| 12 | `__rmqueue_pcplist+0x61` | 130 | 1.16% | 0.00% | 3.84% |
| 13 | `mi_free_ex+0x3a` | 122 | 1.09% | 1.56% | 0.00% |
| 14 | `alloc+0xca` | 113 | 1.01% | 1.45% | 0.00% |
| 15 | `write<*mut u8>+0x2640` | 110 | 0.98% | 1.41% | 0.00% |
| 16 | `dealloc+0xc5` | 107 | 0.96% | 1.37% | 0.00% |
| 17 | `mi_free_block_local+0x48` | 105 | 0.94% | 1.35% | 0.00% |
| 18 | `g1_wild_judge::enabled::a_alloc+0x18` | 102 | 0.91% | 1.31% | 0.00% |
| 19 | `mi_page_malloc_zero+0x8` | 102 | 0.91% | 1.31% | 0.00% |
| 20 | `g1_wild_judge::enabled::a_dealloc+0x13` | 100 | 0.89% | 1.28% | 0.00% |
| 21 | `2]>+0x244` | 97 | 0.87% | 1.24% | 0.00% |
| 22 | `_mi_page_malloc_zero+0x24` | 95 | 0.85% | 1.22% | 0.00% |
| 23 | `alloc+0xbc` | 93 | 0.83% | 1.19% | 0.00% |
| 24 | `write<u8>+0x122` | 90 | 0.80% | 1.15% | 0.00% |
| 25 | `mi_free+0x4e` | 88 | 0.79% | 1.13% | 0.00% |

Parsed `perf report` top rows (71 rows parsed, dso/symbol as reported):
- 14.08% `fp` `[.] mi_free                                    -      -`
- 13.35% `[kernel.kallsyms]` `[k] kernel_init_pages                          -      -`
- 11.03% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc       -      -`
- 7.55% `fp` `[.] <g1_wild_judge::enabled::Run>::free        -      -`
- 6.10% `fp` `[.] _mi_page_malloc_zero                       -      -`
- 6.10% `fp` `[.] g1_wild_judge::enabled::run_main           -      -`
- 5.08% `fp` `[.] mi_theap_malloc_aligned                    -      -`
- 4.64% `fp` `[.] g1_wild_judge::enabled::a_alloc            -      -`
- 3.77% `fp` `[.] g1_wild_judge::enabled::a_dealloc          -      -`
- 3.48% `[kernel.kallsyms]` `[k] do_user_addr_fault                         -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 1: 123 instruction lines, top instruction 13.160 %
  - slot 3: 655 instruction lines, top instruction 9.620 %
  - slot 6: 99 instruction lines, top instruction 21.880 %
  - slot 7: 22 instruction lines, top instruction 90.480 %
  - slot 2: missing (perf annotate produced nothing for 'mi_free_ex' on grow64-mi (inlined or munged name): The target/p320-slot/perf/runs/grow64-mi.16.perf.data data has no samples!)
  - slot 4: missing (perf annotate produced nothing for 'mi_theap_malloc_zero_aligned_at' on grow64-mi (inlined or munged name): The target/p320-slot/perf/runs/grow64-mi.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'mi_page_malloc_zero' on grow64-mi (inlined or munged name): The target/p320-slot/perf/runs/grow64-mi.16.perf.data data has no samples!)
  - slot 8: missing (perf annotate produced nothing for 'alloc' on grow64-mi (inlined or munged name): The target/p320-slot/perf/runs/grow64-mi.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 7: symbol `mi_page_free_list_extend`, 22 instructions disassembled
  - slot 8: symbol `None`, 0 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `0x0000000000023dc0` in `???`: self Ir 925352505, 22 positions, hottest position Ir 925071418 at ('2277', '0')
  - slot 2: fn `(below main)` in `./csu/../sysdeps/nptl/libc_start_call_main.h`: self Ir 924648510, 25 positions, hottest position Ir 924630315 at ('50438', '3003')
  - slot 3: fn `main` in `None`: self Ir 924630313, 10 positions, hottest position Ir 924630304 at ('22168', '0')
  - slot 4: fn `std::sys::backtrace::__rust_begin_short_backtrace::<fn(), ()>` in `None`: self Ir 924513780, 3 positions, hottest position Ir 924513778 at ('44764', '0')
  - slot 5: fn `g1_wild_judge::main` in `None`: self Ir 924513776, 1 positions, hottest position Ir 924513776 at ('34851', '0')
  - slot 6: fn `g1_wild_judge::enabled::run_main` in `None`: self Ir 924513763, 862 positions, hottest position Ir 512738209 at ('28580', '0')
  - slot 7: fn `g1_wild_judge::enabled::a_alloc` in `None`: self Ir 261079969, 9 positions, hottest position Ir 227525537 at ('22206', '0')
  - slot 8: fn `g1_wild_judge::enabled::a_dealloc` in `None`: self Ir 122293893, 7 positions, hottest position Ir 97128069 at ('42188', '0')

### growmix
#### growmix/sefer
- 7370 samples over 871 leaf symbols; unknown FRAME OCCURRENCES 326 of 173549 frames (0.19% frame share); unknown-LEAF samples 1 of 7370 samples (0.01% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 66.61%, kernel 33.39%; samples whose stack crosses the page-fault path: 2005 (27.20%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `<g1_wild_judge::enabled::Run>::free+0x21` | 2461 | 33.39% | 50.13% | 0.00% |
| 2 | `kernel_init_pages+0x3a` | 1489 | 20.20% | 0.00% | 60.50% |
| 3 | `copy<(*mut u8, usize)>+0x1f04` | 392 | 5.32% | 7.99% | 0.00% |
| 4 | `write<u8>+0x11c` | 176 | 2.39% | 3.59% | 0.00% |
| 5 | `flush_run+0x207` | 160 | 2.17% | 3.26% | 0.00% |
| 6 | `_raw_spin_unlock_irqrestore+0x21` | 100 | 1.36% | 0.00% | 4.06% |
| 7 | `do_user_addr_fault+0xc8` | 100 | 1.36% | 0.00% | 4.06% |
| 8 | `runtime+0xa21` | 70 | 0.95% | 1.43% | 0.00% |
| 9 | `g1_wild_judge::enabled::a_alloc+0xb5` | 63 | 0.85% | 1.28% | 0.00% |
| 10 | `write<u8>+0x122` | 58 | 0.79% | 1.18% | 0.00% |
| 11 | `alloc_with_class+0x95` | 55 | 0.75% | 1.12% | 0.00% |
| 12 | `__rmqueue_pcplist+0x61` | 35 | 0.47% | 0.00% | 1.42% |
| 13 | `kind_at+0x50f` | 35 | 0.47% | 0.71% | 0.00% |
| 14 | `free_unref_folios+0x5bb` | 32 | 0.43% | 0.00% | 1.30% |
| 15 | `smaps_account+0x24` | 32 | 0.43% | 0.00% | 1.30% |
| 16 | `write_bytes<core::sync::atomic::Atomic<u8>>+0x1ee` | 27 | 0.37% | 0.55% | 0.00% |
| 17 | `zap_present_ptes.constprop.0+0x50` | 27 | 0.37% | 0.00% | 1.10% |
| 18 | `__rmqueue_pcplist+0x110` | 25 | 0.34% | 0.00% | 1.02% |
| 19 | `write<(*mut u8, usize)>+0x1084` | 24 | 0.33% | 0.49% | 0.00% |
| 20 | `2]>+0x91` | 23 | 0.31% | 0.47% | 0.00% |
| 21 | `alloc_with_class+0xad` | 23 | 0.31% | 0.47% | 0.00% |
| 22 | `exp@@GLIBC_2.29+0x72` | 21 | 0.28% | 0.43% | 0.00% |
| 23 | `free_unref_folios+0x5b7` | 21 | 0.28% | 0.00% | 0.85% |
| 24 | `alloc_with_class+0x84` | 18 | 0.24% | 0.37% | 0.00% |
| 25 | `<g1_wild_judge::enabled::Run>::free+0x28` | 17 | 0.23% | 0.35% | 0.00% |

Parsed `perf report` top rows (56 rows parsed, dso/symbol as reported):
- 34.87% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                  -      -`
- 17.11% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                    -      -`
- 8.55% `fp` `[.] g1_wild_judge::enabled::run_main                                                                     -      -`
- 4.82% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                      -      -`
- 4.39% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                                 -      -`
- 3.73% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal         -      -`
- 3.51% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch              -      -`
- 2.19% `[kernel.kallsyms]` `[k] _raw_spin_unlock_irqrestore                                                                          -      -`
- 1.97% `[kernel.kallsyms]` `[k] do_user_addr_fault                                                                                   -      -`
- 1.75% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl  -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 1: 655 instruction lines, top instruction 94.970 %
  - slot 6: 100 instruction lines, top instruction 25.000 %
  - slot 7: 99 instruction lines, top instruction 31.820 %
  - slot 8: 123 instruction lines, top instruction 35.000 %
  - slot 2: missing (perf annotate produced nothing for 'copy<(*mut u8, usize)>' on growmix-sefer (inlined or munged name): The target/p320-slot/perf/runs/growmix-sefer.16.perf.data data has no samples!)
  - slot 3: missing (perf annotate produced nothing for 'write<u8>' on growmix-sefer (inlined or munged name): The target/p320-slot/perf/runs/growmix-sefer.16.perf.data data has no samples!)
  - slot 4: missing (perf annotate produced nothing for 'flush_run' on growmix-sefer (inlined or munged name): The target/p320-slot/perf/runs/growmix-sefer.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'alloc_with_class' on growmix-sefer (inlined or munged name): The target/p320-slot/perf/runs/growmix-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 8: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `0x0000000000023dc0` in `???`: self Ir 198083338, 22 positions, hottest position Ir 197802251 at ('1624', '0')
  - slot 2: fn `(below main)` in `./csu/../sysdeps/nptl/libc_start_call_main.h`: self Ir 197379343, 25 positions, hottest position Ir 192660888 at ('58294', '3003')
  - slot 3: fn `main` in `None`: self Ir 192660886, 10 positions, hottest position Ir 192660877 at ('53196', '0')
  - slot 4: fn `std::rt::lang_start_internal` in `None`: self Ir 192660873, 204 positions, hottest position Ir 192544361 at ('41837', '0')
  - slot 5: fn `std::sys::backtrace::__rust_begin_short_backtrace::<fn(), ()>` in `None`: self Ir 192544353, 3 positions, hottest position Ir 192544351 at ('51333', '0')
  - slot 6: fn `g1_wild_judge::main` in `None`: self Ir 192544349, 1 positions, hottest position Ir 192544349 at ('31061', '0')
  - slot 7: fn `g1_wild_judge::enabled::run_main` in `None`: self Ir 192544337, 891 positions, hottest position Ir 85198838 at ('25731', '0')
  - slot 8: fn `g1_wild_judge::enabled::a_dealloc` in `None`: self Ir 64356228, 53 positions, hottest position Ir 56791974 at ('50286', '0')

#### growmix/mi
- 6080 samples over 684 leaf symbols; unknown FRAME OCCURRENCES 186 of 140680 frames (0.13% frame share); unknown-LEAF samples 47 of 6080 samples (0.77% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 69.16%, kernel 30.84%; samples whose stack crosses the page-fault path: 1623 (26.69%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `<g1_wild_judge::enabled::Run>::free+0x21` | 1717 | 28.24% | 40.83% | 0.00% |
| 2 | `kernel_init_pages+0x3a` | 1242 | 20.43% | 0.00% | 66.24% |
| 3 | `copy<(*mut u8, usize)>+0x1f04` | 373 | 6.13% | 8.87% | 0.00% |
| 4 | `mi_page_malloc_zero+0x10` | 162 | 2.66% | 3.85% | 0.00% |
| 5 | `do_user_addr_fault+0xc8` | 68 | 1.12% | 0.00% | 3.63% |
| 6 | `mi_theap_malloc_zero_aligned_at+0x34` | 65 | 1.07% | 1.55% | 0.00% |
| 7 | `_raw_spin_unlock_irqrestore+0x21` | 51 | 0.84% | 0.00% | 2.72% |
| 8 | `[unknown]` | 47 | 0.77% | 1.12% | 0.00% |
| 9 | `write<u8>+0x122` | 44 | 0.72% | 1.05% | 0.00% |
| 10 | `_mi_bin_size+0x17` | 39 | 0.64% | 0.93% | 0.00% |
| 11 | `free_unref_folios+0x5bb` | 39 | 0.64% | 0.00% | 2.08% |
| 12 | `mi_page_free_list_extend+0x39` | 39 | 0.64% | 0.93% | 0.00% |
| 13 | `exp@@GLIBC_2.29+0xbf` | 35 | 0.58% | 0.83% | 0.00% |
| 14 | `mi_free_ex+0x31` | 35 | 0.58% | 0.83% | 0.00% |
| 15 | `mi_page_queue_find_free_ex+0x59` | 35 | 0.58% | 0.83% | 0.00% |
| 16 | `__rmqueue_pcplist+0x61` | 34 | 0.56% | 0.00% | 1.81% |
| 17 | `log_size+0x1159` | 33 | 0.54% | 0.78% | 0.00% |
| 18 | `copy_nonoverlapping<(*mut u8, usize)>+0x1f08` | 31 | 0.51% | 0.74% | 0.00% |
| 19 | `log_size+0x1145` | 27 | 0.44% | 0.64% | 0.00% |
| 20 | `write<(*mut u8, usize)>+0x1084` | 26 | 0.43% | 0.62% | 0.00% |
| 21 | `exp@@GLIBC_2.29+0xb1` | 24 | 0.39% | 0.57% | 0.00% |
| 22 | `log_size+0x114d` | 24 | 0.39% | 0.57% | 0.00% |
| 23 | `mi_bin+0x5a` | 24 | 0.39% | 0.57% | 0.00% |
| 24 | `exp@@GLIBC_2.29+0x82` | 22 | 0.36% | 0.52% | 0.00% |
| 25 | `mi_find_page+0x4a` | 22 | 0.36% | 0.52% | 0.00% |

Parsed `perf report` top rows (48 rows parsed, dso/symbol as reported):
- 30.26% `fp` `[.] <g1_wild_judge::enabled::Run>::free      -      -`
- 19.74% `[kernel.kallsyms]` `[k] kernel_init_pages                        -      -`
- 11.84% `fp` `[.] g1_wild_judge::enabled::run_main         -      -`
- 4.21% `libm.so.6` `[.] exp@@GLIBC_2.29                          -      -`
- 3.16% `fp` `[.] mi_theap_malloc_aligned                  -      -`
- 2.89% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc     -      -`
- 2.37% `fp` `[.] _mi_page_malloc_zero                     -      -`
- 2.11% `fp` `[.] mi_find_page                             -      -`
- 1.84% `[kernel.kallsyms]` `[k] __rmqueue_pcplist                        -      -`
- 1.84% `fp` `[.] mi_page_queue_find_free_ex               -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 1: 655 instruction lines, top instruction 95.650 %
  - slot 4: 100 instruction lines, top instruction 18.750 %
  - slot 7: 358 instruction lines, top instruction 14.290 %
  - slot 8: 123 instruction lines, top instruction 18.180 %
  - slot 2: missing (perf annotate produced nothing for 'copy<(*mut u8, usize)>' on growmix-mi (inlined or munged name): The target/p320-slot/perf/runs/growmix-mi.16.perf.data data has no samples!)
  - slot 3: missing (perf annotate produced nothing for 'mi_page_malloc_zero' on growmix-mi (inlined or munged name): The target/p320-slot/perf/runs/growmix-mi.16.perf.data data has no samples!)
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
  - slot 1: fn `0x0000000000023dc0` in `???`: self Ir 174048875, 22 positions, hottest position Ir 173767788 at ('1620', '0')
  - slot 2: fn `(below main)` in `./csu/../sysdeps/nptl/libc_start_call_main.h`: self Ir 173344880, 25 positions, hottest position Ir 173262819 at ('49737', '3003')
  - slot 3: fn `main` in `None`: self Ir 173262817, 10 positions, hottest position Ir 173262808 at ('44497', '0')
  - slot 4: fn `std::rt::lang_start_internal` in `None`: self Ir 173262804, 204 positions, hottest position Ir 173146292 at ('36523', '0')
  - slot 5: fn `std::sys::backtrace::__rust_begin_short_backtrace::<fn(), ()>` in `None`: self Ir 173146284, 3 positions, hottest position Ir 173146282 at ('41628', '0')
  - slot 6: fn `g1_wild_judge::main` in `None`: self Ir 173146280, 1 positions, hottest position Ir 173146280 at ('22522', '0')
  - slot 7: fn `<g1_wild_judge::enabled::Run>::alloc` in `None`: self Ir 89246330, 54 positions, hottest position Ir 69874565 at ('38809', '0')
  - slot 8: fn `mi_malloc_aligned` in `None`: self Ir 65123000, 5 positions, hottest position Ir 63660980 at ('27420', '0')

### regrow
#### regrow/sefer
- 5494 samples over 679 leaf symbols; unknown FRAME OCCURRENCES 55 of 124104 frames (0.04% frame share); unknown-LEAF samples 0 of 5494 samples (0.00% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 73.81%, kernel 26.19%; samples whose stack crosses the page-fault path: 1170 (21.30%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `<g1_wild_judge::enabled::Run>::free+0x21` | 1516 | 27.59% | 37.39% | 0.00% |
| 2 | `runtime+0xeb` | 1124 | 20.46% | 27.72% | 0.00% |
| 3 | `kernel_init_pages+0x3a` | 745 | 13.56% | 0.00% | 51.77% |
| 4 | `write<u8>+0x11c` | 115 | 2.09% | 2.84% | 0.00% |
| 5 | `<g1_wild_judge::enabled::Run>::alloc+0x28` | 111 | 2.02% | 2.74% | 0.00% |
| 6 | `do_user_addr_fault+0xc8` | 110 | 2.00% | 0.00% | 7.64% |
| 7 | `is_some<g1_wild_judge::enabled::Prof>+0x4d` | 85 | 1.55% | 2.10% | 0.00% |
| 8 | `_raw_spin_unlock_irqrestore+0x21` | 64 | 1.16% | 0.00% | 4.45% |
| 9 | `write<u8>+0x122` | 50 | 0.91% | 1.23% | 0.00% |
| 10 | `alloc_with_class+0x95` | 43 | 0.78% | 1.06% | 0.00% |
| 11 | `g1_wild_judge::enabled::a_alloc+0xb5` | 41 | 0.75% | 1.01% | 0.00% |
| 12 | `runtime+0xa21` | 35 | 0.64% | 0.86% | 0.00% |
| 13 | `__rmqueue_pcplist+0x61` | 32 | 0.58% | 0.00% | 2.22% |
| 14 | `zap_present_ptes.constprop.0+0x50` | 27 | 0.49% | 0.00% | 1.88% |
| 15 | `free_unref_folios+0x5bb` | 26 | 0.47% | 0.00% | 1.81% |
| 16 | `exp@@GLIBC_2.29+0x72` | 22 | 0.40% | 0.54% | 0.00% |
| 17 | `exp@@GLIBC_2.29+0xbf` | 18 | 0.33% | 0.44% | 0.00% |
| 18 | `smaps_account+0x24` | 18 | 0.33% | 0.00% | 1.25% |
| 19 | `write<(*mut u8, usize)>+0xe93` | 15 | 0.27% | 0.37% | 0.00% |
| 20 | `alloc_with_class+0x84` | 14 | 0.25% | 0.35% | 0.00% |
| 21 | `alloc_with_class+0xad` | 14 | 0.25% | 0.35% | 0.00% |
| 22 | `write_bytes<core::sync::atomic::Atomic<u8>>+0x1ee` | 13 | 0.24% | 0.32% | 0.00% |
| 23 | `<g1_wild_judge::enabled::Run>::alloc+0x1b0` | 12 | 0.22% | 0.30% | 0.00% |
| 24 | `<sefer_registry::registry::heap_core::core::HeapCore>::refill_with_large_rescue::<<sefer_registry::registry::heap_core::core::HeapCore>::refill_magazine_slow::{closure#0}>+0x0` | 12 | 0.22% | 0.30% | 0.00% |
| 25 | `exp@@GLIBC_2.29+0x82` | 12 | 0.22% | 0.30% | 0.00% |

Parsed `perf report` top rows (38 rows parsed, dso/symbol as reported):
- 27.57% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                                                                                          -      -`
- 21.11% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_drain_freelist_batch                                                                             -      -`
- 20.82% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                                                                                            -      -`
- 6.74% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                                                                                                         -      -`
- 2.64% `libm.so.6` `[.] exp@@GLIBC_2.29                                                                                                                                                              -      -`
- 2.35% `[kernel.kallsyms]` `[k] do_user_addr_fault                                                                                                                                                           -      -`
- 2.35% `[kernel.kallsyms]` `[k] free_unref_folios                                                                                                                                                            -      -`
- 2.05% `fp` `[.] g1_wild_judge::enabled::run_main                                                                                                                                             -      -`
- 1.47% `[kernel.kallsyms]` `[k] __rmqueue_pcplist                                                                                                                                                            -      -`
- 1.47% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                                                                                              -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 3/8 present, 5 missing.
  - slot 1: 655 instruction lines, top instruction 94.680 %
  - slot 3: 123 instruction lines, top instruction 47.830 %
  - slot 5: 100 instruction lines, top instruction 33.330 %
  - slot 2: missing (perf annotate produced nothing for 'runtime' on regrow-sefer (inlined or munged name): The target/p320-slot/perf/runs/regrow-sefer.16.perf.data data has no samples!)
  - slot 4: missing (perf annotate produced nothing for 'write<u8>' on regrow-sefer (inlined or munged name): The target/p320-slot/perf/runs/regrow-sefer.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'alloc_with_class' on regrow-sefer (inlined or munged name): The target/p320-slot/perf/runs/regrow-sefer.16.perf.data data has no samples!)
  - slot 7: missing (perf annotate produced nothing for 'is_some<g1_wild_judge::enabled::Prof>' on regrow-sefer (inlined or munged name): The target/p320-slot/perf/runs/regrow-sefer.16.perf.data data has no samples!)
  - slot 8: missing (perf annotate produced nothing for 'log_size' on regrow-sefer (inlined or munged name): The target/p320-slot/perf/runs/regrow-sefer.16.perf.data data has no samples!)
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
  - slot 1: fn `0x0000000000023dc0` in `???`: self Ir 114468633, 22 positions, hottest position Ir 114187557 at ('19316', '0')
  - slot 2: fn `(below main)` in `./csu/../sysdeps/nptl/libc_start_call_main.h`: self Ir 113764649, 25 positions, hottest position Ir 111497784 at ('63291', '3003')
  - slot 3: fn `main` in `None`: self Ir 111497782, 10 positions, hottest position Ir 111497773 at ('49771', '0')
  - slot 4: fn `std::rt::lang_start_internal` in `None`: self Ir 111497769, 204 positions, hottest position Ir 111381257 at ('38122', '0')
  - slot 5: fn `std::sys::backtrace::__rust_begin_short_backtrace::<fn(), ()>` in `None`: self Ir 111381249, 3 positions, hottest position Ir 111381247 at ('45967', '0')
  - slot 6: fn `g1_wild_judge::enabled::run_main` in `None`: self Ir 111381232, 994 positions, hottest position Ir 33280408 at ('54672', '0')
  - slot 7: fn `<g1_wild_judge::enabled::Run>::alloc` in `None`: self Ir 44369526, 54 positions, hottest position Ir 29817687 at ('22216', '0')
  - slot 8: fn `g1_wild_judge::enabled::free_all` in `None`: self Ir 25608098, 48 positions, hottest position Ir 24499427 at ('27288', '0')

#### regrow/mi
- 4626 samples over 626 leaf symbols; unknown FRAME OCCURRENCES 88 of 98398 frames (0.09% frame share); unknown-LEAF samples 19 of 4626 samples (0.41% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 74.66%, kernel 25.34%; samples whose stack crosses the page-fault path: 1003 (21.68%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `<g1_wild_judge::enabled::Run>::free+0x21` | 1289 | 27.86% | 37.32% | 0.00% |
| 2 | `mi_page_malloc_zero+0x10` | 922 | 19.93% | 26.69% | 0.00% |
| 3 | `kernel_init_pages+0x3a` | 694 | 15.00% | 0.00% | 59.22% |
| 4 | `mi_theap_page_collect+0x8e` | 62 | 1.34% | 1.80% | 0.00% |
| 5 | `do_user_addr_fault+0xc8` | 59 | 1.28% | 0.00% | 5.03% |
| 6 | `_raw_spin_unlock_irqrestore+0x21` | 45 | 0.97% | 0.00% | 3.84% |
| 7 | `mi_theap_malloc_zero_aligned_at+0x34` | 41 | 0.89% | 1.19% | 0.00% |
| 8 | `zap_present_ptes.constprop.0+0x50` | 27 | 0.58% | 0.00% | 2.30% |
| 9 | `free_unref_folios+0x5bb` | 25 | 0.54% | 0.00% | 2.13% |
| 10 | `write<u8>+0x122` | 21 | 0.45% | 0.61% | 0.00% |
| 11 | `mi_page_free_list_extend+0x39` | 20 | 0.43% | 0.58% | 0.00% |
| 12 | `[unknown]` | 19 | 0.41% | 0.55% | 0.00% |
| 13 | `exp@@GLIBC_2.29+0x72` | 19 | 0.41% | 0.55% | 0.00% |
| 14 | `__rmqueue_pcplist+0x61` | 17 | 0.37% | 0.00% | 1.45% |
| 15 | `log_size+0xf4f` | 17 | 0.37% | 0.49% | 0.00% |
| 16 | `_mi_align_down+0x53` | 15 | 0.32% | 0.43% | 0.00% |
| 17 | `exp@@GLIBC_2.29+0xa8` | 15 | 0.32% | 0.43% | 0.00% |
| 18 | `exp@@GLIBC_2.29+0xbf` | 14 | 0.30% | 0.41% | 0.00% |
| 19 | `mi_page_queue_find_free_ex+0x59` | 14 | 0.30% | 0.41% | 0.00% |
| 20 | `mi_theap_malloc_zero_aligned_at+0x53` | 14 | 0.30% | 0.41% | 0.00% |
| 21 | `<g1_wild_judge::enabled::Run>::alloc+0x1` | 13 | 0.28% | 0.38% | 0.00% |
| 22 | `exp@@GLIBC_2.29+0x8e` | 13 | 0.28% | 0.38% | 0.00% |
| 23 | `exp@@GLIBC_2.29+0xb1` | 13 | 0.28% | 0.38% | 0.00% |
| 24 | `g1_wild_judge::enabled::a_alloc+0x1` | 13 | 0.28% | 0.38% | 0.00% |
| 25 | `g1_wild_judge::enabled::a_alloc+0x1b` | 13 | 0.28% | 0.38% | 0.00% |

Parsed `perf report` top rows (49 rows parsed, dso/symbol as reported):
- 27.30% `fp` `[.] <g1_wild_judge::enabled::Run>::free        -      -`
- 20.82% `fp` `[.] _mi_page_malloc_zero                       -      -`
- 16.72% `[kernel.kallsyms]` `[k] kernel_init_pages                          -      -`
- 4.44% `fp` `[.] g1_wild_judge::enabled::run_main           -      -`
- 1.71% `fp` `[.] mi_theap_malloc_aligned                    -      -`
- 1.37% `[kernel.kallsyms]` `[k] __rmqueue_pcplist                          -      -`
- 1.37% `[kernel.kallsyms]` `[k] _raw_spin_unlock_irqrestore                -      -`
- 1.37% `[kernel.kallsyms]` `[k] do_user_addr_fault                         -      -`
- 1.37% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc       -      -`
- 1.37% `libm.so.6` `[.] exp@@GLIBC_2.29                            -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 1: 655 instruction lines, top instruction 90.000 %
  - slot 3: 100 instruction lines, top instruction 25.000 %
  - slot 5: 123 instruction lines, top instruction 25.000 %
  - slot 8: 358 instruction lines, top instruction 33.330 %
  - slot 2: missing (perf annotate produced nothing for 'mi_page_malloc_zero' on regrow-mi (inlined or munged name): The target/p320-slot/perf/runs/regrow-mi.16.perf.data data has no samples!)
  - slot 4: missing (perf annotate produced nothing for 'log_size' on regrow-mi (inlined or munged name): The target/p320-slot/perf/runs/regrow-mi.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'mi_theap_malloc_zero_aligned_at' on regrow-mi (inlined or munged name): The target/p320-slot/perf/runs/regrow-mi.16.perf.data data has no samples!)
  - slot 7: missing (perf annotate produced nothing for 'mi_theap_page_collect' on regrow-mi (inlined or munged name): The target/p320-slot/perf/runs/regrow-mi.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `None`, 0 instructions disassembled
  - slot 8: symbol `mi_page_queue_find_free_ex`, 358 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `0x0000000000023dc0` in `???`: self Ir 117245578, 22 positions, hottest position Ir 116964491 at ('21596', '0')
  - slot 2: fn `(below main)` in `./csu/../sysdeps/nptl/libc_start_call_main.h`: self Ir 116541583, 25 positions, hottest position Ir 116484438 at ('54649', '3003')
  - slot 3: fn `main` in `None`: self Ir 116484436, 10 positions, hottest position Ir 116484427 at ('37624', '0')
  - slot 4: fn `std::rt::lang_start::<()>::{closure#0}` in `None`: self Ir 116367909, 5 positions, hottest position Ir 116367905 at ('34524', '0')
  - slot 5: fn `std::sys::backtrace::__rust_begin_short_backtrace::<fn(), ()>` in `None`: self Ir 116367903, 3 positions, hottest position Ir 116367901 at ('30993', '0')
  - slot 6: fn `g1_wild_judge::enabled::run_main` in `None`: self Ir 116367886, 989 positions, hottest position Ir 45302805 at ('42003', '0')
  - slot 7: fn `mi_malloc_aligned` in `None`: self Ir 42111899, 5 positions, hottest position Ir 41013647 at ('45774', '0')
  - slot 8: fn `mi_theap_malloc_zero_aligned_at_generic` in `None`: self Ir 32996434, 55 positions, hottest position Ir 22067701 at ('31047', '0')

### wild
#### wild/sefer
- 6253 samples over 854 leaf symbols; unknown FRAME OCCURRENCES 56 of 149964 frames (0.04% frame share); unknown-LEAF samples 1 of 6253 samples (0.02% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 72.65%, kernel 27.35%; samples whose stack crosses the page-fault path: 602 (9.63%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `write<u8>+0x11c` | 479 | 7.66% | 10.54% | 0.00% |
| 2 | `smaps_pte_range+0xd7` | 275 | 4.40% | 0.00% | 16.08% |
| 3 | `g1_wild_judge::enabled::a_alloc+0xb5` | 192 | 3.07% | 4.23% | 0.00% |
| 4 | `kernel_init_pages+0x3a` | 181 | 2.89% | 0.00% | 10.58% |
| 5 | `alloc_with_class+0x95` | 166 | 2.65% | 3.65% | 0.00% |
| 6 | `<g1_wild_judge::enabled::Run>::free+0x21` | 149 | 2.38% | 3.28% | 0.00% |
| 7 | `lane_second_accept+0x7a` | 135 | 2.16% | 2.97% | 0.00% |
| 8 | `runtime+0x13e1` | 119 | 1.90% | 2.62% | 0.00% |
| 9 | `do_user_addr_fault+0xc8` | 117 | 1.87% | 0.00% | 6.84% |
| 10 | `write<u8>+0x122` | 108 | 1.73% | 2.38% | 0.00% |
| 11 | `lane_second_accept+0x6f` | 105 | 1.68% | 2.31% | 0.00% |
| 12 | `alloc_with_class+0x84` | 87 | 1.39% | 1.92% | 0.00% |
| 13 | `smaps_account+0x24` | 83 | 1.33% | 0.00% | 4.85% |
| 14 | `smaps_pte_entry+0x0` | 83 | 1.33% | 0.00% | 4.85% |
| 15 | `smaps_pte_entry+0x32` | 83 | 1.33% | 0.00% | 4.85% |
| 16 | `smaps_pte_entry+0x151` | 80 | 1.28% | 0.00% | 4.68% |
| 17 | `2]>+0x91` | 76 | 1.22% | 1.67% | 0.00% |
| 18 | `_raw_spin_unlock_irqrestore+0x21` | 63 | 1.01% | 0.00% | 3.68% |
| 19 | `smaps_pte_range+0xce` | 63 | 1.01% | 0.00% | 3.68% |
| 20 | `log_size+0x19e` | 59 | 0.94% | 1.30% | 0.00% |
| 21 | `alloc_with_class+0xad` | 56 | 0.90% | 1.23% | 0.00% |
| 22 | `lane_second_accept+0xa0` | 56 | 0.90% | 1.23% | 0.00% |
| 23 | `exp@@GLIBC_2.29+0xbf` | 55 | 0.88% | 1.21% | 0.00% |
| 24 | `log_size+0x192` | 53 | 0.85% | 1.17% | 0.00% |
| 25 | `log_size+0x1a6` | 51 | 0.82% | 1.12% | 0.00% |

Parsed `perf report` top rows (49 rows parsed, dso/symbol as reported):
- 15.72% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                              -      -`
- 11.34% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                   -      -`
- 8.25% `fp` `[.] sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance                       -      -`
- 6.70% `fp` `[.] g1_wild_judge::enabled::burst                                                                     -      -`
- 6.44% `[kernel.kallsyms]` `[k] smaps_pte_range                                                                                   -      -`
- 6.19% `[kernel.kallsyms]` `[k] smaps_pte_entry                                                                                   -      -`
- 5.93% `libm.so.6` `[.] exp@@GLIBC_2.29                                                                                   -      -`
- 5.41% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                               -      -`
- 4.90% `fp` `[.] g1_wild_judge::enabled::a_dealloc                                                                 -      -`
- 4.38% `fp` `[.] g1_wild_judge::enabled::run_main                                                                  -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 4: 100 instruction lines, top instruction 17.390 %
  - slot 5: 655 instruction lines, top instruction 19.050 %
  - slot 7: 99 instruction lines, top instruction 27.270 %
  - slot 8: 123 instruction lines, top instruction 62.300 %
  - slot 1: missing (perf annotate produced nothing for 'write<u8>' on wild-sefer (inlined or munged name): The target/p320-slot/perf/runs/wild-sefer.16.perf.data data has no samples!)
  - slot 2: missing (perf annotate produced nothing for 'alloc_with_class' on wild-sefer (inlined or munged name): The target/p320-slot/perf/runs/wild-sefer.16.perf.data data has no samples!)
  - slot 3: missing (perf annotate produced nothing for 'lane_second_accept' on wild-sefer (inlined or munged name): The target/p320-slot/perf/runs/wild-sefer.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'log_size' on wild-sefer (inlined or munged name): The target/p320-slot/perf/runs/wild-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `None`, 0 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 8: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `0x0000000000023dc0` in `???`: self Ir 121762108, 22 positions, hottest position Ir 121481021 at ('1778', '0')
  - slot 2: fn `(below main)` in `./csu/../sysdeps/nptl/libc_start_call_main.h`: self Ir 121058113, 25 positions, hottest position Ir 120423224 at ('60812', '3003')
  - slot 3: fn `main` in `None`: self Ir 120423222, 10 positions, hottest position Ir 120423213 at ('39665', '0')
  - slot 4: fn `std::rt::lang_start::<()>::{closure#0}` in `None`: self Ir 120306695, 5 positions, hottest position Ir 120306691 at ('38416', '0')
  - slot 5: fn `std::sys::backtrace::__rust_begin_short_backtrace::<fn(), ()>` in `None`: self Ir 120306689, 3 positions, hottest position Ir 120306687 at ('35534', '0')
  - slot 6: fn `g1_wild_judge::enabled::run_main` in `None`: self Ir 120292840, 989 positions, hottest position Ir 106088448 at ('45991', '0')
  - slot 7: fn `<g1_wild_judge::enabled::Run>::free` in `None`: self Ir 37211093, 50 positions, hottest position Ir 21824769 at ('38895', '0')
  - slot 8: fn `g1_wild_judge::enabled::a_dealloc` in `None`: self Ir 21125425, 57 positions, hottest position Ir 10656801 at ('27912', '0')

#### wild/mi
- 4200 samples over 454 leaf symbols; unknown FRAME OCCURRENCES 62 of 83447 frames (0.07% frame share); unknown-LEAF samples 5 of 4200 samples (0.12% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 83.76%, kernel 16.24%; samples whose stack crosses the page-fault path: 565 (13.45%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 503 | 11.98% | 0.00% | 73.75% |
| 2 | `mi_page_malloc_zero+0x10` | 500 | 11.90% | 14.21% | 0.00% |
| 3 | `mi_theap_malloc_zero_aligned_at+0x34` | 192 | 4.57% | 5.46% | 0.00% |
| 4 | `runtime+0x13e1` | 127 | 3.02% | 3.61% | 0.00% |
| 5 | `<g1_wild_judge::enabled::Run>::free+0x21` | 125 | 2.98% | 3.55% | 0.00% |
| 6 | `mi_free_ex+0x31` | 101 | 2.40% | 2.87% | 0.00% |
| 7 | `log_size+0x1a6` | 81 | 1.93% | 2.30% | 0.00% |
| 8 | `_mi_page_malloc_zero+0x24` | 73 | 1.74% | 2.08% | 0.00% |
| 9 | `log_size+0x19e` | 66 | 1.57% | 1.88% | 0.00% |
| 10 | `exp@@GLIBC_2.29+0x72` | 64 | 1.52% | 1.82% | 0.00% |
| 11 | `g1_wild_judge::enabled::a_dealloc+0x13` | 55 | 1.31% | 1.56% | 0.00% |
| 12 | `log_size+0x188` | 50 | 1.19% | 1.42% | 0.00% |
| 13 | `exp@@GLIBC_2.29+0xac` | 48 | 1.14% | 1.36% | 0.00% |
| 14 | `exp@@GLIBC_2.29+0xbf` | 46 | 1.10% | 1.31% | 0.00% |
| 15 | `log_size+0x192` | 46 | 1.10% | 1.31% | 0.00% |
| 16 | `mi_theap_malloc_zero_aligned_at+0x30` | 39 | 0.93% | 1.11% | 0.00% |
| 17 | `mi_page_malloc_zero+0x8` | 36 | 0.86% | 1.02% | 0.00% |
| 18 | `exp@@GLIBC_2.29+0x0` | 33 | 0.79% | 0.94% | 0.00% |
| 19 | `log_size+0x166` | 33 | 0.79% | 0.94% | 0.00% |
| 20 | `mi_free_block_local+0x48` | 33 | 0.79% | 0.94% | 0.00% |
| 21 | `pop<(*mut u8, usize), alloc::alloc::Global>+0x288` | 33 | 0.79% | 0.94% | 0.00% |
| 22 | `clamp+0x1bd` | 32 | 0.76% | 0.91% | 0.00% |
| 23 | `mi_free_ex+0x29` | 31 | 0.74% | 0.88% | 0.00% |
| 24 | `asuint64+0x4` | 30 | 0.71% | 0.85% | 0.00% |
| 25 | `exp@@GLIBC_2.29+0x3a` | 30 | 0.71% | 0.85% | 0.00% |

Parsed `perf report` top rows (29 rows parsed, dso/symbol as reported):
- 15.27% `fp` `[.] _mi_page_malloc_zero                  -      -`
- 12.98% `fp` `[.] g1_wild_judge::enabled::burst         -      -`
- 11.45% `[kernel.kallsyms]` `[k] kernel_init_pages                     -      -`
- 11.45% `libm.so.6` `[.] exp@@GLIBC_2.29                       -      -`
- 7.25% `fp` `[.] <g1_wild_judge::enabled::Run>::free   -      -`
- 6.87% `fp` `[.] mi_theap_malloc_aligned               -      -`
- 6.11% `fp` `[.] mi_free                               -      -`
- 5.73% `fp` `[.] g1_wild_judge::enabled::run_main      -      -`
- 5.34% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc  -      -`
- 4.20% `fp` `[.] g1_wild_judge::enabled::a_dealloc     -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 3/8 present, 5 missing.
  - slot 3: 100 instruction lines, top instruction 26.670 %
  - slot 4: 655 instruction lines, top instruction 31.580 %
  - slot 6: 123 instruction lines, top instruction 21.430 %
  - slot 1: missing (perf annotate produced nothing for 'mi_page_malloc_zero' on wild-mi (inlined or munged name): The target/p320-slot/perf/runs/wild-mi.16.perf.data data has no samples!)
  - slot 2: missing (perf annotate produced nothing for 'log_size' on wild-mi (inlined or munged name): The target/p320-slot/perf/runs/wild-mi.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'mi_theap_malloc_zero_aligned_at' on wild-mi (inlined or munged name): The target/p320-slot/perf/runs/wild-mi.16.perf.data data has no samples!)
  - slot 7: missing (perf annotate produced nothing for 'mi_free_ex' on wild-mi (inlined or munged name): The target/p320-slot/perf/runs/wild-mi.16.perf.data data has no samples!)
  - slot 8: missing (perf annotate produced nothing for 'runtime' on wild-mi (inlined or munged name): The target/p320-slot/perf/runs/wild-mi.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `None`, 0 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 7: symbol `None`, 0 instructions disassembled
  - slot 8: symbol `None`, 0 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `0x0000000000023dc0` in `???`: self Ir 116193485, 22 positions, hottest position Ir 115912398 at ('20561', '0')
  - slot 2: fn `(below main)` in `./csu/../sysdeps/nptl/libc_start_call_main.h`: self Ir 115489490, 25 positions, hottest position Ir 115392966 at ('60660', '3003')
  - slot 3: fn `main` in `None`: self Ir 115392964, 10 positions, hottest position Ir 115392955 at ('39514', '0')
  - slot 4: fn `std::rt::lang_start::<()>::{closure#0}` in `None`: self Ir 115276437, 5 positions, hottest position Ir 115276433 at ('35425', '0')
  - slot 5: fn `std::sys::backtrace::__rust_begin_short_backtrace::<fn(), ()>` in `None`: self Ir 115276431, 3 positions, hottest position Ir 115276429 at ('27672', '0')
  - slot 6: fn `g1_wild_judge::enabled::run_main` in `None`: self Ir 115262582, 984 positions, hottest position Ir 100876243 at ('46055', '0')
  - slot 7: fn `mi_malloc_aligned` in `None`: self Ir 15541970, 5 positions, hottest position Ir 14143282 at ('49448', '0')
  - slot 8: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 12239465, 35 positions, hottest position Ir 349699 at ('21222', '103')

### phase
#### phase/sefer
- 19039 samples over 1219 leaf symbols; unknown FRAME OCCURRENCES 155 of 374435 frames (0.04% frame share); unknown-LEAF samples 3 of 19039 samples (0.02% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 90.47%, kernel 9.53%; samples whose stack crosses the page-fault path: 764 (4.01%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `write<u8>+0x11c` | 2409 | 12.65% | 13.99% | 0.00% |
| 2 | `<g1_wild_judge::enabled::Run>::free+0x21` | 1163 | 6.11% | 6.75% | 0.00% |
| 3 | `g1_wild_judge::enabled::a_alloc+0xb5` | 711 | 3.73% | 4.13% | 0.00% |
| 4 | `alloc_with_class+0x95` | 631 | 3.31% | 3.66% | 0.00% |
| 5 | `dealloc_fast+0x71` | 441 | 2.32% | 2.56% | 0.00% |
| 6 | `kernel_init_pages+0x3a` | 394 | 2.07% | 0.00% | 21.71% |
| 7 | `write<u8>+0x122` | 383 | 2.01% | 2.22% | 0.00% |
| 8 | `alloc_with_class+0x84` | 341 | 1.79% | 1.98% | 0.00% |
| 9 | `runtime+0xeb` | 282 | 1.48% | 1.64% | 0.00% |
| 10 | `2]>+0x91` | 274 | 1.44% | 1.59% | 0.00% |
| 11 | `log_size+0x1a6` | 224 | 1.18% | 1.30% | 0.00% |
| 12 | `alloc_with_class+0xad` | 219 | 1.15% | 1.27% | 0.00% |
| 13 | `exp@@GLIBC_2.29+0x72` | 213 | 1.12% | 1.24% | 0.00% |
| 14 | `dealloc_fast+0xba` | 208 | 1.09% | 1.21% | 0.00% |
| 15 | `log_size+0x19e` | 195 | 1.02% | 1.13% | 0.00% |
| 16 | `exp@@GLIBC_2.29+0x0` | 182 | 0.96% | 1.06% | 0.00% |
| 17 | `exp@@GLIBC_2.29+0xbf` | 180 | 0.95% | 1.05% | 0.00% |
| 18 | `log_size+0x192` | 171 | 0.90% | 0.99% | 0.00% |
| 19 | `asuint64+0x4` | 158 | 0.83% | 0.92% | 0.00% |
| 20 | `log_size+0x188` | 150 | 0.79% | 0.87% | 0.00% |
| 21 | `exp@@GLIBC_2.29+0xac` | 146 | 0.77% | 0.85% | 0.00% |
| 22 | `exp@@GLIBC_2.29+0x3a` | 142 | 0.75% | 0.82% | 0.00% |
| 23 | `exp@@GLIBC_2.29+0xb1` | 138 | 0.72% | 0.80% | 0.00% |
| 24 | `smaps_pte_range+0xd7` | 136 | 0.71% | 0.00% | 7.49% |
| 25 | `wild+0x1465` | 132 | 0.69% | 0.77% | 0.00% |

Parsed `perf report` top rows (79 rows parsed, dso/symbol as reported):
- 20.27% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                                 -      -`
- 15.33% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                      -      -`
- 13.12% `fp` `[.] g1_wild_judge::enabled::burst                                                                        -      -`
- 10.48% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                  -      -`
- 9.88% `fp` `[.] g1_wild_judge::enabled::a_dealloc                                                                    -      -`
- 8.01% `libm.so.6` `[.] exp@@GLIBC_2.29                                                                                      -      -`
- 3.92% `fp` `[.] g1_wild_judge::enabled::run_main                                                                     -      -`
- 2.64% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                    -      -`
- 2.13% `fp` `[.] <sefer_registry::registry::heap_core::core::HeapCore>::refill_magazine_miss                          -      -`
- 1.70% `fp` `[.] <sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_park                            -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 2: 655 instruction lines, top instruction 52.850 %
  - slot 4: 100 instruction lines, top instruction 15.960 %
  - slot 7: 123 instruction lines, top instruction 57.560 %
  - slot 8: 99 instruction lines, top instruction 27.220 %
  - slot 1: missing (perf annotate produced nothing for 'write<u8>' on phase-sefer (inlined or munged name): The target/p320-slot/perf/runs/phase-sefer.16.perf.data data has no samples!)
  - slot 3: missing (perf annotate produced nothing for 'alloc_with_class' on phase-sefer (inlined or munged name): The target/p320-slot/perf/runs/phase-sefer.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'log_size' on phase-sefer (inlined or munged name): The target/p320-slot/perf/runs/phase-sefer.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'dealloc_fast' on phase-sefer (inlined or munged name): The target/p320-slot/perf/runs/phase-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `None`, 0 instructions disassembled
  - slot 2: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 8: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `0x0000000000023dc0` in `???`: self Ir 1162540539, 22 positions, hottest position Ir 1162259452 at ('3914', '0')
  - slot 2: fn `(below main)` in `./csu/../sysdeps/nptl/libc_start_call_main.h`: self Ir 1161836544, 25 positions, hottest position Ir 1159656218 at ('73966', '3003')
  - slot 3: fn `main` in `None`: self Ir 1159656216, 10 positions, hottest position Ir 1159656207 at ('46277', '0')
  - slot 4: fn `std::rt::lang_start_internal` in `None`: self Ir 1159656203, 204 positions, hottest position Ir 1159539691 at ('30381', '0')
  - slot 5: fn `std::sys::backtrace::__rust_begin_short_backtrace::<fn(), ()>` in `None`: self Ir 1159539683, 3 positions, hottest position Ir 1159539681 at ('37980', '0')
  - slot 6: fn `g1_wild_judge::enabled::run_main` in `None`: self Ir 1159532861, 1296 positions, hottest position Ir 1114116256 at ('52286', '0')
  - slot 7: fn `g1_wild_judge::enabled::burst` in `None`: self Ir 1114094014, 140 positions, hottest position Ir 366443484 at ('39304', '0')
  - slot 8: fn `g1_wild_judge::enabled::a_dealloc` in `None`: self Ir 182493155, 57 positions, hottest position Ir 16359168 at ('57443', '0')

#### phase/mi
- 16008 samples over 795 leaf symbols; unknown FRAME OCCURRENCES 134 of 287893 frames (0.05% frame share); unknown-LEAF samples 66 of 16008 samples (0.41% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 94.80%, kernel 5.20%; samples whose stack crosses the page-fault path: 674 (4.21%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `mi_page_malloc_zero+0x10` | 2409 | 15.05% | 15.87% | 0.00% |
| 2 | `<g1_wild_judge::enabled::Run>::free+0x21` | 884 | 5.52% | 5.82% | 0.00% |
| 3 | `mi_theap_malloc_zero_aligned_at+0x34` | 768 | 4.80% | 5.06% | 0.00% |
| 4 | `kernel_init_pages+0x3a` | 598 | 3.74% | 0.00% | 71.88% |
| 5 | `_mi_page_malloc_zero+0x24` | 341 | 2.13% | 2.25% | 0.00% |
| 6 | `mi_free_ex+0x31` | 319 | 1.99% | 2.10% | 0.00% |
| 7 | `log_size+0x1a6` | 285 | 1.78% | 1.88% | 0.00% |
| 8 | `log_size+0x19e` | 240 | 1.50% | 1.58% | 0.00% |
| 9 | `g1_wild_judge::enabled::a_dealloc+0x13` | 225 | 1.41% | 1.48% | 0.00% |
| 10 | `exp@@GLIBC_2.29+0x72` | 223 | 1.39% | 1.47% | 0.00% |
| 11 | `log_size+0x192` | 205 | 1.28% | 1.35% | 0.00% |
| 12 | `write<u8>+0x122` | 184 | 1.15% | 1.21% | 0.00% |
| 13 | `mi_free_block_local+0x48` | 176 | 1.10% | 1.16% | 0.00% |
| 14 | `exp@@GLIBC_2.29+0xbf` | 163 | 1.02% | 1.07% | 0.00% |
| 15 | `log_size+0x188` | 163 | 1.02% | 1.07% | 0.00% |
| 16 | `exp@@GLIBC_2.29+0x0` | 162 | 1.01% | 1.07% | 0.00% |
| 17 | `wild+0x1465` | 153 | 0.96% | 1.01% | 0.00% |
| 18 | `<g1_wild_judge::enabled::Run>::alloc+0x112` | 145 | 0.91% | 0.96% | 0.00% |
| 19 | `asuint64+0x4` | 137 | 0.86% | 0.90% | 0.00% |
| 20 | `mi_page_malloc_zero+0x8` | 134 | 0.84% | 0.88% | 0.00% |
| 21 | `exp@@GLIBC_2.29+0x3a` | 131 | 0.82% | 0.86% | 0.00% |
| 22 | `mi_theap_malloc_zero_aligned_at+0x30` | 131 | 0.82% | 0.86% | 0.00% |
| 23 | `exp@@GLIBC_2.29+0xac` | 129 | 0.81% | 0.85% | 0.00% |
| 24 | `exp@@GLIBC_2.29+0xb1` | 122 | 0.76% | 0.80% | 0.00% |
| 25 | `2]>+0x244` | 121 | 0.76% | 0.80% | 0.00% |

Parsed `perf report` top rows (51 rows parsed, dso/symbol as reported):
- 17.74% `fp` `[.] _mi_page_malloc_zero                       -      -`
- 13.66% `fp` `[.] g1_wild_judge::enabled::burst              -      -`
- 12.81% `fp` `[.] <g1_wild_judge::enabled::Run>::free        -      -`
- 10.44% `fp` `[.] mi_theap_malloc_aligned                    -      -`
- 9.68% `libm.so.6` `[.] exp@@GLIBC_2.29                            -      -`
- 7.40% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc       -      -`
- 7.21% `fp` `[.] mi_free                                    -      -`
- 4.93% `fp` `[.] g1_wild_judge::enabled::run_main           -      -`
- 3.61% `fp` `[.] g1_wild_judge::enabled::a_dealloc          -      -`
- 3.51% `[kernel.kallsyms]` `[k] kernel_init_pages                          -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 2: 655 instruction lines, top instruction 46.670 %
  - slot 4: 100 instruction lines, top instruction 16.670 %
  - slot 5: 123 instruction lines, top instruction 12.820 %
  - slot 8: 77 instruction lines, top instruction 39.470 %
  - slot 1: missing (perf annotate produced nothing for 'mi_page_malloc_zero' on phase-mi (inlined or munged name): The target/p320-slot/perf/runs/phase-mi.16.perf.data data has no samples!)
  - slot 3: missing (perf annotate produced nothing for 'log_size' on phase-mi (inlined or munged name): The target/p320-slot/perf/runs/phase-mi.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'mi_theap_malloc_zero_aligned_at' on phase-mi (inlined or munged name): The target/p320-slot/perf/runs/phase-mi.16.perf.data data has no samples!)
  - slot 7: missing (perf annotate produced nothing for 'mi_free_ex' on phase-mi (inlined or munged name): The target/p320-slot/perf/runs/phase-mi.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `None`, 0 instructions disassembled
  - slot 2: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `None`, 0 instructions disassembled
  - slot 8: symbol `g1_wild_judge::enabled::a_dealloc`, 76 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `0x0000000000023dc0` in `???`: self Ir 1171283095, 22 positions, hottest position Ir 1171002019 at ('22949', '0')
  - slot 2: fn `(below main)` in `./csu/../sysdeps/nptl/libc_start_call_main.h`: self Ir 1170579111, 25 positions, hottest position Ir 1170505007 at ('66240', '3003')
  - slot 3: fn `main` in `None`: self Ir 1170505005, 10 positions, hottest position Ir 1170504996 at ('28963', '0')
  - slot 4: fn `std::rt::lang_start::<()>::{closure#0}` in `None`: self Ir 1170388478, 5 positions, hottest position Ir 1170388474 at ('24595', '0')
  - slot 5: fn `g1_wild_judge::main` in `None`: self Ir 1170388468, 1 positions, hottest position Ir 1170388468 at ('47559', '0')
  - slot 6: fn `g1_wild_judge::enabled::run_main` in `None`: self Ir 1170381650, 1291 positions, hottest position Ir 1111893897 at ('40157', '0')
  - slot 7: fn `<g1_wild_judge::enabled::Run>::free` in `None`: self Ir 292496542, 50 positions, hottest position Ir 124361680 at ('25584', '0')
  - slot 8: fn `mi_malloc_aligned` in `None`: self Ir 175274770, 5 positions, hottest position Ir 159989798 at ('24624', '0')

### grow1k (control)
#### grow1k/sefer
- 2682 samples over 557 leaf symbols; unknown FRAME OCCURRENCES 36 of 80409 frames (0.04% frame share); unknown-LEAF samples 0 of 2682 samples (0.00% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 32.07%, kernel 67.93%; samples whose stack crosses the page-fault path: 1496 (55.78%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 1224 | 45.64% | 0.00% | 67.18% |
| 2 | `<g1_wild_judge::enabled::Run>::free+0x21` | 194 | 7.23% | 22.56% | 0.00% |
| 3 | `_raw_spin_unlock_irqrestore+0x21` | 44 | 1.64% | 0.00% | 2.41% |
| 4 | `do_user_addr_fault+0xc8` | 44 | 1.64% | 0.00% | 2.41% |
| 5 | `free_unref_folios+0x5bb` | 43 | 1.60% | 0.00% | 2.36% |
| 6 | `write<u8>+0x11c` | 34 | 1.27% | 3.95% | 0.00% |
| 7 | `dealloc_fast+0x71` | 29 | 1.08% | 3.37% | 0.00% |
| 8 | `g1_wild_judge::enabled::a_alloc+0xb5` | 21 | 0.78% | 2.44% | 0.00% |
| 9 | `__rmqueue_pcplist+0x61` | 18 | 0.67% | 0.00% | 0.99% |
| 10 | `kind_at+0x50f` | 18 | 0.67% | 2.09% | 0.00% |
| 11 | `__rmqueue_pcplist+0x110` | 17 | 0.63% | 0.00% | 0.93% |
| 12 | `free_unref_folios+0x5b7` | 17 | 0.63% | 0.00% | 0.93% |
| 13 | `dealloc_fast+0xba` | 15 | 0.56% | 1.74% | 0.00% |
| 14 | `write<u8>+0x122` | 14 | 0.52% | 1.63% | 0.00% |
| 15 | `<g1_wild_judge::enabled::Run>::alloc+0x1a3` | 12 | 0.45% | 1.40% | 0.00% |
| 16 | `alloc_with_class+0x95` | 12 | 0.45% | 1.40% | 0.00% |
| 17 | `issue_tile+0x87c` | 10 | 0.37% | 1.16% | 0.00% |
| 18 | `push_mut<*mut u8, alloc::alloc::Global>+0x2644` | 10 | 0.37% | 1.16% | 0.00% |
| 19 | `smaps_account+0x24` | 10 | 0.37% | 0.00% | 0.55% |
| 20 | `2], std::time::Instant, g1_wild_judge::enabled::{impl#1}::alloc::{closure_env#0}>+0x2e` | 9 | 0.34% | 1.05% | 0.00% |
| 21 | `2]>+0x8b` | 8 | 0.30% | 0.93% | 0.00% |
| 22 | `dealloc_fast+0xa0` | 8 | 0.30% | 0.93% | 0.00% |
| 23 | `free_unref_folios+0x5c4` | 8 | 0.30% | 0.00% | 0.44% |
| 24 | `write<core::ptr::Unaligned<*mut u8>>+0x245` | 8 | 0.30% | 0.93% | 0.00% |
| 25 | `2]>+0x91` | 7 | 0.26% | 0.81% | 0.00% |

Parsed `perf report` top rows (36 rows parsed, dso/symbol as reported):
- 47.02% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                    -      -`
- 10.12% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                  -      -`
- 5.36% `[kernel.kallsyms]` `[k] free_unref_folios                                                                                    -      -`
- 4.76% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                      -      -`
- 3.57% `[kernel.kallsyms]` `[k] _raw_spin_unlock_irqrestore                                                                          -      -`
- 3.57% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                                 -      -`
- 2.38% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch              -      -`
- 2.38% `fp` `[.] g1_wild_judge::enabled::a_dealloc                                                                    -      -`
- 2.38% `fp` `[.] g1_wild_judge::enabled::run_main                                                                     -      -`
- 1.19% `[kernel.kallsyms]` `[k] __memcg_slab_post_alloc_hook                                                                         -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 5/8 present, 3 missing.
  - slot 1: 655 instruction lines, top instruction 76.470 %
  - slot 3: 123 instruction lines, top instruction 50.000 %
  - slot 5: 99 instruction lines, top instruction 25.000 %
  - slot 7: 758 instruction lines, top instruction 25.000 %
  - slot 8: 77 instruction lines, top instruction 25.000 %
  - slot 2: missing (perf annotate produced nothing for 'dealloc_fast' on grow1k-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow1k-sefer.16.perf.data data has no samples!)
  - slot 4: missing (perf annotate produced nothing for 'write<u8>' on grow1k-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow1k-sefer.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'alloc_with_class' on grow1k-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow1k-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch`, 755 instructions disassembled
  - slot 8: symbol `g1_wild_judge::enabled::a_dealloc`, 76 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `0x0000000000023dc0` in `???`: self Ir 85373102, 22 positions, hottest position Ir 85092026 at ('1624', '0')
  - slot 2: fn `(below main)` in `./csu/../sysdeps/nptl/libc_start_call_main.h`: self Ir 84669118, 25 positions, hottest position Ir 82918598 at ('53430', '3003')
  - slot 3: fn `main` in `None`: self Ir 82918596, 10 positions, hottest position Ir 82918587 at ('22298', '0')
  - slot 4: fn `std::sys::backtrace::__rust_begin_short_backtrace::<fn(), ()>` in `None`: self Ir 82802063, 3 positions, hottest position Ir 82802061 at ('48860', '0')
  - slot 5: fn `g1_wild_judge::main` in `None`: self Ir 82802059, 1 positions, hottest position Ir 82802059 at ('38851', '0')
  - slot 6: fn `g1_wild_judge::enabled::run_main` in `None`: self Ir 82802047, 872 positions, hottest position Ir 44834916 at ('32604', '0')
  - slot 7: fn `<g1_wild_judge::enabled::Run>::free` in `None`: self Ir 32121421, 45 positions, hottest position Ir 20587085 at ('27422', '0')
  - slot 8: fn `g1_wild_judge::enabled::a_alloc` in `None`: self Ir 29352036, 45 positions, hottest position Ir 20810840 at ('22488', '0')

#### grow1k/mi
- 2644 samples over 526 leaf symbols; unknown FRAME OCCURRENCES 160 of 79156 frames (0.20% frame share); unknown-LEAF samples 39 of 2644 samples (1.48% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 39.26%, kernel 60.74%; samples whose stack crosses the page-fault path: 1430 (54.08%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 1214 | 45.92% | 0.00% | 75.59% |
| 2 | `<g1_wild_judge::enabled::Run>::free+0x21` | 202 | 7.64% | 19.46% | 0.00% |
| 3 | `[unknown]` | 39 | 1.48% | 3.76% | 0.00% |
| 4 | `free_unref_folios+0x5bb` | 33 | 1.25% | 0.00% | 2.05% |
| 5 | `mi_page_malloc_zero+0x10` | 32 | 1.21% | 3.08% | 0.00% |
| 6 | `mi_theap_malloc_zero_aligned_at+0x34` | 32 | 1.21% | 3.08% | 0.00% |
| 7 | `do_user_addr_fault+0xc8` | 31 | 1.17% | 0.00% | 1.93% |
| 8 | `_raw_spin_unlock_irqrestore+0x21` | 28 | 1.06% | 0.00% | 1.74% |
| 9 | `mi_free_ex+0x31` | 18 | 0.68% | 1.73% | 0.00% |
| 10 | `write<u8>+0x122` | 15 | 0.57% | 1.45% | 0.00% |
| 11 | `mi_page_free_list_extend+0x39` | 14 | 0.53% | 1.35% | 0.00% |
| 12 | `__rmqueue_pcplist+0x110` | 12 | 0.45% | 0.00% | 0.75% |
| 13 | `__rmqueue_pcplist+0x61` | 12 | 0.45% | 0.00% | 0.75% |
| 14 | `free_unref_folios+0x5b7` | 12 | 0.45% | 0.00% | 0.75% |
| 15 | `<g1_wild_judge::enabled::Run>::alloc+0x1ce` | 10 | 0.38% | 0.96% | 0.00% |
| 16 | `mi_block_set_nextx+0x40` | 10 | 0.38% | 0.96% | 0.00% |
| 17 | `mi_find_page+0x4a` | 10 | 0.38% | 0.96% | 0.00% |
| 18 | `push_mut<*mut u8, alloc::alloc::Global>+0x2644` | 9 | 0.34% | 0.87% | 0.00% |
| 19 | `_mi_page_map_index+0x1c` | 8 | 0.30% | 0.77% | 0.00% |
| 20 | `alloc+0xbc` | 8 | 0.30% | 0.77% | 0.00% |
| 21 | `as_mut<g1_wild_judge::enabled::metrics::SegModel>+0xa7` | 8 | 0.30% | 0.77% | 0.00% |
| 22 | `free_unref_folios+0x5c4` | 8 | 0.30% | 0.00% | 0.50% |
| 23 | `<g1_wild_judge::enabled::Run>::alloc+0x1a8` | 7 | 0.26% | 0.67% | 0.00% |
| 24 | `_mi_bin_size+0x17` | 7 | 0.26% | 0.67% | 0.00% |
| 25 | `_mi_page_free_collect+0x47` | 7 | 0.26% | 0.67% | 0.00% |

Parsed `perf report` top rows (41 rows parsed, dso/symbol as reported):
- 45.96% `[kernel.kallsyms]` `[k] kernel_init_pages                        -      -`
- 7.45% `fp` `[.] <g1_wild_judge::enabled::Run>::free      -      -`
- 4.35% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc     -      -`
- 3.73% `fp` `[.] mi_free                                  -      -`
- 3.11% `[kernel.kallsyms]` `[k] free_unref_folios                        -      -`
- 3.11% `fp` `[.] _mi_page_malloc_zero                     -      -`
- 2.48% `[vdso]` `[.] 0x0000000000000a09                       -      -`
- 2.48% `fp` `[.] mi_page_queue_find_free_ex               -      -`
- 1.86% `fp` `[.] mi_theap_malloc_zero_aligned_at_generic  -      -`
- 1.24% `[kernel.kallsyms]` `[k] __rmqueue_pcplist                        -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 1: 655 instruction lines, top instruction 66.670 %
  - slot 2: 123 instruction lines, top instruction 14.290 %
  - slot 3: 358 instruction lines, top instruction 50.000 %
  - slot 7: 99 instruction lines, top instruction 50.000 %
  - slot 4: missing (perf annotate produced nothing for 'mi_page_malloc_zero' on grow1k-mi (inlined or munged name): The target/p320-slot/perf/runs/grow1k-mi.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'mi_theap_malloc_zero_aligned_at' on grow1k-mi (inlined or munged name): The target/p320-slot/perf/runs/grow1k-mi.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for '[unknown]' on grow1k-mi (inlined or munged name): The target/p320-slot/perf/runs/grow1k-mi.16.perf.data data has no samples!)
  - slot 8: missing (perf annotate produced nothing for 'mi_free_ex' on grow1k-mi (inlined or munged name): The target/p320-slot/perf/runs/grow1k-mi.16.perf.data data has no samples!)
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
  - slot 1: fn `0x0000000000023dc0` in `???`: self Ir 96254336, 22 positions, hottest position Ir 95973249 at ('2277', '0')
  - slot 2: fn `(below main)` in `./csu/../sysdeps/nptl/libc_start_call_main.h`: self Ir 95550341, 25 positions, hottest position Ir 95498757 at ('51676', '3003')
  - slot 3: fn `main` in `None`: self Ir 95498755, 10 positions, hottest position Ir 95498746 at ('35148', '0')
  - slot 4: fn `std::rt::lang_start::<()>::{closure#0}` in `None`: self Ir 95382228, 5 positions, hottest position Ir 95382224 at ('32008', '0')
  - slot 5: fn `std::sys::backtrace::__rust_begin_short_backtrace::<fn(), ()>` in `None`: self Ir 95382222, 3 positions, hottest position Ir 95382220 at ('28959', '0')
  - slot 6: fn `g1_wild_judge::enabled::run_main` in `None`: self Ir 95382206, 867 positions, hottest position Ir 65160946 at ('40101', '0')
  - slot 7: fn `<g1_wild_judge::enabled::Run>::alloc` in `None`: self Ir 64112370, 54 positions, hottest position Ir 50218738 at ('35274', '0')
  - slot 8: fn `mi_malloc_aligned` in `None`: self Ir 46810866, 5 positions, hottest position Ir 45762290 at ('23442', '0')

This slot is measurement-only: there is NO preregistered decision
rule and the ratios above are descriptive. The optimization-lever
decision protocol still applies to any lever extracted from the
profiles (docs/perf/ALLOCATOR_LEVER_DECISION_PROTOCOL.md); the
flamegraph-to-OPT method follows docs/PROFILE_FLAMEGRAPHS.md; the
second-pass analysis plan and the limitations of hosted-runner
software sampling are documented in
docs/research/320_profiling_plan.md.
