# P320 profiling slot — paired G1 judge, cpu-clock flamegraphs, Callgrind fallback

Derived only from the raw JSONL files and machine.txt plus the
supplied folded / perf-report artifacts (parsed here, not merely
linked). One child judge process per launch; the TIMED campaign is
the PLAIN build (no frame pointers), sha256
`62064a2b62eaa4d6d090c3b49f08f6071ba45abc4bbd1ee3a7bf2cfa183b10af`; the PROFILED campaign is the FP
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
| grow64 | sefer | 16 | 11.636 | 3.35544e+07 | 1335148.0 | 36458.5 | 0 |
| grow64 | mi | 16 | 9.735 | 3.35544e+07 | 1189798.0 | 33426 | 0 |
| growmix | sefer | 16 | 71.648 | 2.92039e+06 | 1336232.0 | 9698 | 0 |
| growmix | mi | 16 | 60.801 | 2.92039e+06 | 1190274.0 | 6449 | 0 |
| regrow | sefer | 16 | 69.620 | 2.19153e+06 | 676686.0 | 8566 | 0 |
| regrow | mi | 16 | 61.094 | 2.19153e+06 | 602766.0 | 6152.5 | 0 |
| wild | sefer | 16 | 20.947 | 8.57346e+06 | 121926.0 | 9083 | 0 |
| wild | mi | 16 | 15.393 | 8.57346e+06 | 430794.0 | 737 | 0 |
| phase | sefer | 16 | 15.020 | 3.66267e+07 | 321348.0 | 7027 | 0 |
| phase | mi | 16 | 12.934 | 3.66267e+07 | 559834.0 | 804 | 0 |
| grow1k | sefer | 16 | 37.126 | 2.09715e+06 | 1146050.0 | 4395.5 | 0 |
| grow1k | mi | 16 | 36.233 | 2.09715e+06 | 1066884.0 | 2706 | 0 |

Paired TIMED ratio sefer/mi of ns/op: per-rep log ratios,
geometric mean with a 95% two-sided Student-t interval (df 15):

| scenario | gm ratio [95% CI] |
|---|---|
| grow64 | 1.1960 [1.1716; 1.2208] (n=16, df=15, t=2.131) |
| growmix | 1.1968 [1.1584; 1.2365] (n=16, df=15, t=2.131) |
| regrow | 1.1174 [1.0909; 1.1446] (n=16, df=15, t=2.131) |
| wild | 1.3574 [1.3449; 1.3700] (n=16, df=15, t=2.131) |
| phase | 1.1670 [1.1421; 1.1925] (n=16, df=15, t=2.131) |
| grow1k (control) | 1.0183 [1.0045; 1.0323] (n=16, df=15, t=2.131) |

PROFILED campaign (FP build under cpu-clock sampling —
these times INCLUDE the profiler overhead and are NOT
comparable with the TIMED table; they exist so every one of
the 16 per-cell launches carries its own perf.data whose
stacks are folded into the per-cell tables below):

| scenario | arm | median ns/op UNDER SAMPLING |
|---|---|---:|
| grow64 | sefer | 12.384 |
| grow64 | mi | 10.186 |
| growmix | sefer | 72.173 |
| growmix | mi | 62.275 |
| regrow | sefer | 73.556 |
| regrow | mi | 62.209 |
| wild | sefer | 21.725 |
| wild | mi | 15.769 |
| phase | sefer | 15.546 |
| phase | mi | 13.409 |
| grow1k | sefer | 38.107 |
| grow1k | mi | 36.430 |

Sampling:

- available: the workflow verified software cpu-clock recording (`perf list sw` and `perf stat -e cpu-clock` outputs are advisory evidence; the probe record is DEFINITIVE, and a failed sysctl counts as perf unavailable) with `perf_event_paranoid=-1` / `kptr_restrict=0` applied and saved) before profiling; flamegraphs and normalized diff graphs come from the installed Inferno commands (collapse-perf / fold / diff-folded / flamegraph), Callgrind ran on the PLAIN no-FP build with `--dump-instr=yes --cache-sim=yes --LL=33554432,16,64` at scale 0.25.

Per-cell profiles (folded = aggregate of that cell's 16
launches; symbol self time = leaf-frame count):

### grow64
#### grow64/sefer
- 13495 samples over 1460 leaf symbols; unknown FRAME OCCURRENCES 51 of 312828 frames (0.02% frame share); unknown-LEAF samples 2 of 13495 samples (0.01% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 70.01%, kernel 29.99%; samples whose stack crosses the page-fault path: 3167 (23.47%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 1571 | 11.64% | 0.00% | 38.82% |
| 2 | `dealloc_fast+0x71` | 773 | 5.73% | 8.18% | 0.00% |
| 3 | `g1_wild_judge::enabled::a_alloc+0xb5` | 462 | 3.42% | 4.89% | 0.00% |
| 4 | `_raw_spin_unlock_irqrestore+0x21` | 361 | 2.68% | 0.00% | 8.92% |
| 5 | `do_user_addr_fault+0xc8` | 307 | 2.27% | 0.00% | 7.59% |
| 6 | `kind_at+0x50f` | 300 | 2.22% | 3.18% | 0.00% |
| 7 | `write<u8>+0x11c` | 246 | 1.82% | 2.60% | 0.00% |
| 8 | `write<u8>+0x122` | 205 | 1.52% | 2.17% | 0.00% |
| 9 | `dealloc_fast+0x66` | 203 | 1.50% | 2.15% | 0.00% |
| 10 | `2]>+0x91` | 202 | 1.50% | 2.14% | 0.00% |
| 11 | `alloc_with_class+0x95` | 177 | 1.31% | 1.87% | 0.00% |
| 12 | `dealloc_fast+0xba` | 159 | 1.18% | 1.68% | 0.00% |
| 13 | `push_mut<*mut u8, alloc::alloc::Global>+0x2644` | 150 | 1.11% | 1.59% | 0.00% |
| 14 | `dealloc_fast+0xa0` | 140 | 1.04% | 1.48% | 0.00% |
| 15 | `{closure#1}+0x18` | 122 | 0.90% | 1.29% | 0.00% |
| 16 | `g1_wild_judge::enabled::a_alloc+0x0` | 118 | 0.87% | 1.25% | 0.00% |
| 17 | `<g1_wild_judge::enabled::Run>::alloc+0x1ca` | 115 | 0.85% | 1.22% | 0.00% |
| 18 | `__rmqueue_pcplist+0x61` | 114 | 0.84% | 0.00% | 2.82% |
| 19 | `<g1_wild_judge::enabled::Run>::alloc+0x1b0` | 109 | 0.81% | 1.15% | 0.00% |
| 20 | `<g1_wild_judge::enabled::Run>::alloc+0x0` | 106 | 0.79% | 1.12% | 0.00% |
| 21 | `max+0x69` | 106 | 0.79% | 1.12% | 0.00% |
| 22 | `write<*mut u8>+0x2640` | 105 | 0.78% | 1.11% | 0.00% |
| 23 | `<g1_wild_judge::enabled::Run>::free+0x65` | 103 | 0.76% | 1.09% | 0.00% |
| 24 | `<g1_wild_judge::enabled::Run>::free+0x8` | 103 | 0.76% | 1.09% | 0.00% |
| 25 | `alloc_with_class+0x8d` | 98 | 0.73% | 1.04% | 0.00% |

Parsed `perf report` top rows (87 rows parsed, dso/symbol as reported):
- 15.83% `fp` `[.] g1_wild_judge::enabled::a_dealloc                                                                                  -      -`
- 13.55% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                                               -      -`
- 11.51% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                                  -      -`
- 10.55% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                                    -      -`
- 6.59% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                                -      -`
- 5.88% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl                -      -`
- 3.72% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch                            -      -`
- 3.60% `fp` `[.] g1_wild_judge::enabled::run_main                                                                                   -      -`
- 2.52% `[kernel.kallsyms]` `[k] do_user_addr_fault                                                                                                 -      -`
- 2.52% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal                       -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 2: 655 instruction lines, top instruction 12.730 %
  - slot 3: 99 instruction lines, top instruction 35.230 %
  - slot 4: 123 instruction lines, top instruction 18.580 %
  - slot 8: 77 instruction lines, top instruction 41.670 %
  - slot 1: missing (perf annotate produced nothing for 'dealloc_fast' on grow64-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow64-sefer.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'write<u8>' on grow64-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow64-sefer.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'alloc_with_class' on grow64-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow64-sefer.16.perf.data data has no samples!)
  - slot 7: missing (perf annotate produced nothing for ' 2]>' on grow64-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow64-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `None`, 0 instructions disassembled
  - slot 2: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 3: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 4: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `None`, 0 instructions disassembled
  - slot 8: symbol `g1_wild_judge::enabled::a_dealloc`, 76 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `0x0000000000023dc0` in `???`: self Ir 1259391894, 22 positions, hottest position Ir 1259110818 at ('10614', '0')
  - slot 2: fn `(below main)` in `./csu/../sysdeps/nptl/libc_start_call_main.h`: self Ir 1258687910, 25 positions, hottest position Ir 1256394326 at ('57582', '3003')
  - slot 3: fn `main` in `None`: self Ir 1256394324, 10 positions, hottest position Ir 1256394315 at ('41545', '0')
  - slot 4: fn `std::rt::lang_start_internal` in `None`: self Ir 1256394311, 204 positions, hottest position Ir 1256277799 at ('21877', '0')
  - slot 5: fn `std::sys::backtrace::__rust_begin_short_backtrace::<fn(), ()>` in `None`: self Ir 1256277791, 3 positions, hottest position Ir 1256277789 at ('30260', '0')
  - slot 6: fn `g1_wild_judge::enabled::run_main` in `None`: self Ir 1256277774, 867 positions, hottest position Ir 650722090 at ('47289', '0')
  - slot 7: fn `<g1_wild_judge::enabled::Run>::alloc` in `None`: self Ir 633944874, 54 positions, hottest position Ir 411646762 at ('30382', '0')
  - slot 8: fn `<g1_wild_judge::enabled::Run>::free` in `None`: self Ir 513200212, 45 positions, hottest position Ir 328650836 at ('28744', '0')

#### grow64/mi
- 11133 samples over 1002 leaf symbols; unknown FRAME OCCURRENCES 153 of 243173 frames (0.06% frame share); unknown-LEAF samples 27 of 11133 samples (0.24% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 69.95%, kernel 30.05%; samples whose stack crosses the page-fault path: 2797 (25.12%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 1341 | 12.05% | 0.00% | 40.09% |
| 2 | `mi_theap_malloc_zero_aligned_at+0x34` | 476 | 4.28% | 6.11% | 0.00% |
| 3 | `mi_free_ex+0x31` | 471 | 4.23% | 6.05% | 0.00% |
| 4 | `mi_page_malloc_zero+0x10` | 414 | 3.72% | 5.32% | 0.00% |
| 5 | `mi_page_free_list_extend+0x39` | 382 | 3.43% | 4.90% | 0.00% |
| 6 | `_raw_spin_unlock_irqrestore+0x21` | 290 | 2.60% | 0.00% | 8.67% |
| 7 | `do_user_addr_fault+0xc8` | 277 | 2.49% | 0.00% | 8.28% |
| 8 | `mi_free_ex+0x29` | 256 | 2.30% | 3.29% | 0.00% |
| 9 | `mi_block_set_nextx+0x40` | 187 | 1.68% | 2.40% | 0.00% |
| 10 | `push_mut<*mut u8, alloc::alloc::Global>+0x2644` | 147 | 1.32% | 1.89% | 0.00% |
| 11 | `mi_free_ex+0x3a` | 116 | 1.04% | 1.49% | 0.00% |
| 12 | `zap_present_ptes.constprop.0+0x50` | 116 | 1.04% | 0.00% | 3.47% |
| 13 | `2]>+0x244` | 109 | 0.98% | 1.40% | 0.00% |
| 14 | `g1_wild_judge::enabled::a_alloc+0x18` | 109 | 0.98% | 1.40% | 0.00% |
| 15 | `mi_free_block_local+0x48` | 109 | 0.98% | 1.40% | 0.00% |
| 16 | `alloc+0xca` | 104 | 0.93% | 1.34% | 0.00% |
| 17 | `__rmqueue_pcplist+0x61` | 102 | 0.92% | 0.00% | 3.05% |
| 18 | `alloc+0xbc` | 102 | 0.92% | 1.31% | 0.00% |
| 19 | `write<*mut u8>+0x2640` | 96 | 0.86% | 1.23% | 0.00% |
| 20 | `g1_wild_judge::enabled::a_dealloc+0x13` | 93 | 0.84% | 1.19% | 0.00% |
| 21 | `mi_page_malloc_zero+0x8` | 93 | 0.84% | 1.19% | 0.00% |
| 22 | `<g1_wild_judge::enabled::Run>::free+0x227` | 91 | 0.82% | 1.17% | 0.00% |
| 23 | `dealloc+0xc5` | 89 | 0.80% | 1.14% | 0.00% |
| 24 | `write<u8>+0x122` | 87 | 0.78% | 1.12% | 0.00% |
| 25 | `<g1_wild_judge::enabled::Run>::free+0x21` | 84 | 0.75% | 1.08% | 0.00% |

Parsed `perf report` top rows (73 rows parsed, dso/symbol as reported):
- 12.95% `[kernel.kallsyms]` `[k] kernel_init_pages                              -      -`
- 12.37% `fp` `[.] mi_free                                        -      -`
- 11.94% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc           -      -`
- 8.59% `fp` `[.] <g1_wild_judge::enabled::Run>::free            -      -`
- 7.42% `fp` `[.] g1_wild_judge::enabled::run_main               -      -`
- 6.26% `fp` `[.] mi_theap_malloc_aligned                        -      -`
- 5.24% `fp` `[.] g1_wild_judge::enabled::a_dealloc              -      -`
- 4.66% `fp` `[.] g1_wild_judge::enabled::a_alloc                -      -`
- 4.22% `fp` `[.] _mi_page_malloc_zero                           -      -`
- 3.78% `[kernel.kallsyms]` `[k] do_user_addr_fault                             -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 1: 123 instruction lines, top instruction 8.540 %
  - slot 3: 655 instruction lines, top instruction 10.170 %
  - slot 6: 22 instruction lines, top instruction 100.000 %
  - slot 7: 99 instruction lines, top instruction 21.880 %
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
  - slot 6: symbol `mi_page_free_list_extend`, 22 instructions disassembled
  - slot 7: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 8: symbol `None`, 0 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `0x0000000000023dc0` in `???`: self Ir 925351371, 22 positions, hottest position Ir 925070284 at ('22935', '0')
  - slot 2: fn `(below main)` in `./csu/../sysdeps/nptl/libc_start_call_main.h`: self Ir 924647376, 25 positions, hottest position Ir 924629181 at ('54294', '3003')
  - slot 3: fn `main` in `None`: self Ir 924629179, 10 positions, hottest position Ir 924629170 at ('27889', '0')
  - slot 4: fn `std::rt::lang_start::<()>::{closure#0}` in `None`: self Ir 924512652, 5 positions, hottest position Ir 924512648 at ('23729', '0')
  - slot 5: fn `g1_wild_judge::main` in `None`: self Ir 924512642, 1 positions, hottest position Ir 924512642 at ('40514', '0')
  - slot 6: fn `g1_wild_judge::enabled::run_main` in `None`: self Ir 924512629, 862 positions, hottest position Ir 512738209 at ('34439', '0')
  - slot 7: fn `<g1_wild_judge::enabled::Run>::alloc` in `None`: self Ir 495960993, 54 positions, hottest position Ir 273662881 at ('23856', '0')
  - slot 8: fn `mi_theap_malloc_aligned` in `None`: self Ir 193971105, 25 positions, hottest position Ir 56543088 at ('24061', '0')

### growmix
#### growmix/sefer
- 7161 samples over 852 leaf symbols; unknown FRAME OCCURRENCES 323 of 168275 frames (0.19% frame share); unknown-LEAF samples 2 of 7161 samples (0.03% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 66.67%, kernel 33.33%; samples whose stack crosses the page-fault path: 1965 (27.44%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `<g1_wild_judge::enabled::Run>::free+0x21` | 2394 | 33.43% | 50.15% | 0.00% |
| 2 | `kernel_init_pages+0x3a` | 1432 | 20.00% | 0.00% | 59.99% |
| 3 | `copy<(*mut u8, usize)>+0x1f04` | 354 | 4.94% | 7.42% | 0.00% |
| 4 | `flush_run+0x207` | 172 | 2.40% | 3.60% | 0.00% |
| 5 | `write<u8>+0x11c` | 148 | 2.07% | 3.10% | 0.00% |
| 6 | `do_user_addr_fault+0xc8` | 105 | 1.47% | 0.00% | 4.40% |
| 7 | `_raw_spin_unlock_irqrestore+0x21` | 92 | 1.28% | 0.00% | 3.85% |
| 8 | `g1_wild_judge::enabled::a_alloc+0xb5` | 69 | 0.96% | 1.45% | 0.00% |
| 9 | `alloc_with_class+0x95` | 62 | 0.87% | 1.30% | 0.00% |
| 10 | `runtime+0xa21` | 62 | 0.87% | 1.30% | 0.00% |
| 11 | `write<u8>+0x122` | 51 | 0.71% | 1.07% | 0.00% |
| 12 | `free_unref_folios+0x5bb` | 40 | 0.56% | 0.00% | 1.68% |
| 13 | `__rmqueue_pcplist+0x61` | 31 | 0.43% | 0.00% | 1.30% |
| 14 | `kind_at+0x50f` | 30 | 0.42% | 0.63% | 0.00% |
| 15 | `alloc_with_class+0x84` | 29 | 0.40% | 0.61% | 0.00% |
| 16 | `__rmqueue_pcplist+0x110` | 27 | 0.38% | 0.00% | 1.13% |
| 17 | `alloc_with_class+0xad` | 27 | 0.38% | 0.57% | 0.00% |
| 18 | `log_size+0x114d` | 24 | 0.34% | 0.50% | 0.00% |
| 19 | `free_unref_folios+0x5b7` | 22 | 0.31% | 0.00% | 0.92% |
| 20 | `log_size+0x1145` | 22 | 0.31% | 0.46% | 0.00% |
| 21 | `2]>+0x91` | 21 | 0.29% | 0.44% | 0.00% |
| 22 | `smaps_account+0x24` | 21 | 0.29% | 0.00% | 0.88% |
| 23 | `copy_nonoverlapping<(*mut u8, usize)>+0x1f08` | 20 | 0.28% | 0.42% | 0.00% |
| 24 | `exp@@GLIBC_2.29+0xbf` | 20 | 0.28% | 0.42% | 0.00% |
| 25 | `g1_wild_judge::enabled::a_alloc+0x1b` | 20 | 0.28% | 0.42% | 0.00% |

Parsed `perf report` top rows (51 rows parsed, dso/symbol as reported):
- 34.62% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                  -      -`
- 21.27% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                    -      -`
- 8.37% `fp` `[.] g1_wild_judge::enabled::run_main                                                                     -      -`
- 4.75% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch              -      -`
- 4.07% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::flush_class_internal         -      -`
- 3.62% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                                 -      -`
- 3.17% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                      -      -`
- 2.04% `libm.so.6` `[.] exp@@GLIBC_2.29                                                                                      -      -`
- 1.81% `[kernel.kallsyms]` `[k] do_user_addr_fault                                                                                   -      -`
- 1.58% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl  -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 3/8 present, 5 missing.
  - slot 1: 655 instruction lines, top instruction 97.390 %
  - slot 6: 100 instruction lines, top instruction 33.330 %
  - slot 7: 99 instruction lines, top instruction 28.570 %
  - slot 2: missing (perf annotate produced nothing for 'copy<(*mut u8, usize)>' on growmix-sefer (inlined or munged name): The target/p320-slot/perf/runs/growmix-sefer.16.perf.data data has no samples!)
  - slot 3: missing (perf annotate produced nothing for 'write<u8>' on growmix-sefer (inlined or munged name): The target/p320-slot/perf/runs/growmix-sefer.16.perf.data data has no samples!)
  - slot 4: missing (perf annotate produced nothing for 'flush_run' on growmix-sefer (inlined or munged name): The target/p320-slot/perf/runs/growmix-sefer.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'alloc_with_class' on growmix-sefer (inlined or munged name): The target/p320-slot/perf/runs/growmix-sefer.16.perf.data data has no samples!)
  - slot 8: missing (perf annotate produced nothing for 'log_size' on growmix-sefer (inlined or munged name): The target/p320-slot/perf/runs/growmix-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 8: symbol `None`, 0 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `0x0000000000023dc0` in `???`: self Ir 198083299, 22 positions, hottest position Ir 197802212 at ('1624', '0')
  - slot 2: fn `(below main)` in `./csu/../sysdeps/nptl/libc_start_call_main.h`: self Ir 197379304, 25 positions, hottest position Ir 192660849 at ('65429', '3003')
  - slot 3: fn `main` in `None`: self Ir 192660847, 10 positions, hottest position Ir 192660838 at ('47131', '0')
  - slot 4: fn `std::rt::lang_start_internal` in `None`: self Ir 192660834, 204 positions, hottest position Ir 192544322 at ('23713', '0')
  - slot 5: fn `std::sys::backtrace::__rust_begin_short_backtrace::<fn(), ()>` in `None`: self Ir 192544314, 3 positions, hottest position Ir 192544312 at ('40261', '0')
  - slot 6: fn `g1_wild_judge::enabled::run_main` in `None`: self Ir 192544298, 891 positions, hottest position Ir 85198838 at ('51495', '0')
  - slot 7: fn `<g1_wild_judge::enabled::Run>::free` in `None`: self Ir 81169458, 45 positions, hottest position Ir 65087238 at ('44781', '0')
  - slot 8: fn `g1_wild_judge::enabled::a_dealloc` in `None`: self Ir 64356228, 53 positions, hottest position Ir 56791974 at ('37498', '0')

#### growmix/mi
- 6023 samples over 665 leaf symbols; unknown FRAME OCCURRENCES 191 of 140221 frames (0.14% frame share); unknown-LEAF samples 47 of 6023 samples (0.78% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 68.74%, kernel 31.26%; samples whose stack crosses the page-fault path: 1620 (26.90%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `<g1_wild_judge::enabled::Run>::free+0x21` | 1710 | 28.39% | 41.30% | 0.00% |
| 2 | `kernel_init_pages+0x3a` | 1257 | 20.87% | 0.00% | 66.76% |
| 3 | `copy<(*mut u8, usize)>+0x1f04` | 349 | 5.79% | 8.43% | 0.00% |
| 4 | `mi_page_malloc_zero+0x10` | 171 | 2.84% | 4.13% | 0.00% |
| 5 | `_raw_spin_unlock_irqrestore+0x21` | 67 | 1.11% | 0.00% | 3.56% |
| 6 | `do_user_addr_fault+0xc8` | 62 | 1.03% | 0.00% | 3.29% |
| 7 | `mi_theap_malloc_zero_aligned_at+0x34` | 56 | 0.93% | 1.35% | 0.00% |
| 8 | `[unknown]` | 47 | 0.78% | 1.14% | 0.00% |
| 9 | `mi_page_free_list_extend+0x39` | 45 | 0.75% | 1.09% | 0.00% |
| 10 | `write<u8>+0x122` | 42 | 0.70% | 1.01% | 0.00% |
| 11 | `log_size+0x1137` | 32 | 0.53% | 0.77% | 0.00% |
| 12 | `log_size+0x1159` | 32 | 0.53% | 0.77% | 0.00% |
| 13 | `mi_page_queue_find_free_ex+0x59` | 32 | 0.53% | 0.77% | 0.00% |
| 14 | `free_unref_folios+0x5bb` | 31 | 0.51% | 0.00% | 1.65% |
| 15 | `log_size+0x114d` | 30 | 0.50% | 0.72% | 0.00% |
| 16 | `exp@@GLIBC_2.29+0x72` | 29 | 0.48% | 0.70% | 0.00% |
| 17 | `exp@@GLIBC_2.29+0xb1` | 28 | 0.46% | 0.68% | 0.00% |
| 18 | `__rmqueue_pcplist+0x110` | 27 | 0.45% | 0.00% | 1.43% |
| 19 | `__rmqueue_pcplist+0x61` | 27 | 0.45% | 0.00% | 1.43% |
| 20 | `exp@@GLIBC_2.29+0xbf` | 27 | 0.45% | 0.65% | 0.00% |
| 21 | `log_size+0x1145` | 27 | 0.45% | 0.65% | 0.00% |
| 22 | `mi_free_ex+0x31` | 26 | 0.43% | 0.63% | 0.00% |
| 23 | `exp@@GLIBC_2.29+0x8e` | 25 | 0.42% | 0.60% | 0.00% |
| 24 | `mi_theap_malloc_zero_aligned_at+0x53` | 25 | 0.42% | 0.60% | 0.00% |
| 25 | `<g1_wild_judge::enabled::Run>::free+0x28` | 23 | 0.38% | 0.56% | 0.00% |

Parsed `perf report` top rows (53 rows parsed, dso/symbol as reported):
- 29.03% `fp` `[.] <g1_wild_judge::enabled::Run>::free        -      -`
- 19.89% `[kernel.kallsyms]` `[k] kernel_init_pages                          -      -`
- 9.95% `fp` `[.] g1_wild_judge::enabled::run_main           -      -`
- 3.49% `fp` `[.] _mi_page_malloc_zero                       -      -`
- 3.23% `fp` `[.] mi_find_page                               -      -`
- 3.23% `libm.so.6` `[.] exp@@GLIBC_2.29                            -      -`
- 2.96% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc       -      -`
- 2.96% `fp` `[.] mi_page_queue_find_free_ex                 -      -`
- 1.88% `fp` `[.] mi_free                                    -      -`
- 1.88% `fp` `[.] mi_theap_malloc_aligned                    -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 1: 655 instruction lines, top instruction 94.440 %
  - slot 3: 100 instruction lines, top instruction 25.000 %
  - slot 6: 358 instruction lines, top instruction 36.360 %
  - slot 8: 123 instruction lines, top instruction 27.270 %
  - slot 2: missing (perf annotate produced nothing for 'copy<(*mut u8, usize)>' on growmix-mi (inlined or munged name): The target/p320-slot/perf/runs/growmix-mi.16.perf.data data has no samples!)
  - slot 4: missing (perf annotate produced nothing for 'mi_page_malloc_zero' on growmix-mi (inlined or munged name): The target/p320-slot/perf/runs/growmix-mi.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'log_size' on growmix-mi (inlined or munged name): The target/p320-slot/perf/runs/growmix-mi.16.perf.data data has no samples!)
  - slot 7: missing (perf annotate produced nothing for 'mi_theap_malloc_zero_aligned_at' on growmix-mi (inlined or munged name): The target/p320-slot/perf/runs/growmix-mi.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `mi_page_queue_find_free_ex`, 358 instructions disassembled
  - slot 7: symbol `None`, 0 instructions disassembled
  - slot 8: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `0x0000000000023dc0` in `???`: self Ir 174048536, 22 positions, hottest position Ir 173767449 at ('4162', '0')
  - slot 2: fn `(below main)` in `./csu/../sysdeps/nptl/libc_start_call_main.h`: self Ir 173344541, 25 positions, hottest position Ir 173262480 at ('55069', '3003')
  - slot 3: fn `main` in `None`: self Ir 173262478, 10 positions, hottest position Ir 173262469 at ('38610', '0')
  - slot 4: fn `std::rt::lang_start::<()>::{closure#0}` in `None`: self Ir 173145951, 5 positions, hottest position Ir 173145947 at ('35106', '0')
  - slot 5: fn `std::sys::backtrace::__rust_begin_short_backtrace::<fn(), ()>` in `None`: self Ir 173145945, 3 positions, hottest position Ir 173145943 at ('32383', '0')
  - slot 6: fn `g1_wild_judge::enabled::run_main` in `None`: self Ir 173145929, 886 positions, hottest position Ir 90707972 at ('44008', '0')
  - slot 7: fn `<g1_wild_judge::enabled::Run>::alloc` in `None`: self Ir 89245952, 54 positions, hottest position Ir 69874187 at ('24765', '0')
  - slot 8: fn `mi_theap_malloc_aligned` in `None`: self Ir 62929592, 25 positions, hottest position Ir 53278604 at ('24970', '0')

### regrow
#### regrow/sefer
- 5289 samples over 705 leaf symbols; unknown FRAME OCCURRENCES 54 of 119648 frames (0.05% frame share); unknown-LEAF samples 0 of 5289 samples (0.00% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 73.59%, kernel 26.41%; samples whose stack crosses the page-fault path: 1130 (21.37%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `<g1_wild_judge::enabled::Run>::free+0x21` | 1463 | 27.66% | 37.59% | 0.00% |
| 2 | `runtime+0xeb` | 963 | 18.21% | 24.74% | 0.00% |
| 3 | `kernel_init_pages+0x3a` | 743 | 14.05% | 0.00% | 53.19% |
| 4 | `is_some<g1_wild_judge::enabled::Prof>+0x4d` | 115 | 2.17% | 2.95% | 0.00% |
| 5 | `write<u8>+0x11c` | 112 | 2.12% | 2.88% | 0.00% |
| 6 | `<g1_wild_judge::enabled::Run>::alloc+0x28` | 87 | 1.64% | 2.24% | 0.00% |
| 7 | `do_user_addr_fault+0xc8` | 83 | 1.57% | 0.00% | 5.94% |
| 8 | `<g1_wild_judge::enabled::Run>::alloc+0x1c0` | 59 | 1.12% | 1.52% | 0.00% |
| 9 | `_raw_spin_unlock_irqrestore+0x21` | 48 | 0.91% | 0.00% | 3.44% |
| 10 | `g1_wild_judge::enabled::a_alloc+0xb5` | 46 | 0.87% | 1.18% | 0.00% |
| 11 | `write<u8>+0x122` | 42 | 0.79% | 1.08% | 0.00% |
| 12 | `alloc_with_class+0x95` | 39 | 0.74% | 1.00% | 0.00% |
| 13 | `free_unref_folios+0x5bb` | 33 | 0.62% | 0.00% | 2.36% |
| 14 | `__rmqueue_pcplist+0x61` | 29 | 0.55% | 0.00% | 2.08% |
| 15 | `runtime+0xa21` | 25 | 0.47% | 0.64% | 0.00% |
| 16 | `alloc_with_class+0x84` | 24 | 0.45% | 0.62% | 0.00% |
| 17 | `zap_present_ptes.constprop.0+0x50` | 21 | 0.40% | 0.00% | 1.50% |
| 18 | `alloc_with_class+0xad` | 16 | 0.30% | 0.41% | 0.00% |
| 19 | `exp@@GLIBC_2.29+0x72` | 16 | 0.30% | 0.41% | 0.00% |
| 20 | `smaps_account+0x24` | 15 | 0.28% | 0.00% | 1.07% |
| 21 | `write<(*mut u8, usize)>+0xe93` | 15 | 0.28% | 0.39% | 0.00% |
| 22 | `class_for_small_align+0x75` | 13 | 0.25% | 0.33% | 0.00% |
| 23 | `exp@@GLIBC_2.29+0xbf` | 13 | 0.25% | 0.33% | 0.00% |
| 24 | `log_size+0xf5b` | 13 | 0.25% | 0.33% | 0.00% |
| 25 | `exp@@GLIBC_2.29+0x3a` | 12 | 0.23% | 0.31% | 0.00% |

Parsed `perf report` top rows (40 rows parsed, dso/symbol as reported):
- 29.70% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                                -      -`
- 19.09% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_drain_freelist_batch                   -      -`
- 11.82% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                                  -      -`
- 6.67% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                                               -      -`
- 5.15% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                                    -      -`
- 4.55% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch                            -      -`
- 4.24% `fp` `[.] g1_wild_judge::enabled::run_main                                                                                   -      -`
- 2.12% `[kernel.kallsyms]` `[k] do_user_addr_fault                                                                                                 -      -`
- 1.52% `[kernel.kallsyms]` `[k] _raw_spin_unlock_irqrestore                                                                                        -      -`
- 1.52% `fp` `[.] g1_wild_judge::enabled::a_dealloc                                                                                  -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 1: 655 instruction lines, top instruction 95.920 %
  - slot 3: 123 instruction lines, top instruction 40.910 %
  - slot 7: 100 instruction lines, top instruction 40.000 %
  - slot 8: 99 instruction lines, top instruction 35.290 %
  - slot 2: missing (perf annotate produced nothing for 'runtime' on regrow-sefer (inlined or munged name): The target/p320-slot/perf/runs/regrow-sefer.16.perf.data data has no samples!)
  - slot 4: missing (perf annotate produced nothing for 'write<u8>' on regrow-sefer (inlined or munged name): The target/p320-slot/perf/runs/regrow-sefer.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'is_some<g1_wild_judge::enabled::Prof>' on regrow-sefer (inlined or munged name): The target/p320-slot/perf/runs/regrow-sefer.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'alloc_with_class' on regrow-sefer (inlined or munged name): The target/p320-slot/perf/runs/regrow-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `None`, 0 instructions disassembled
  - slot 8: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `0x0000000000023dc0` in `???`: self Ir 114468672, 22 positions, hottest position Ir 114187596 at ('24227', '0')
  - slot 2: fn `(below main)` in `./csu/../sysdeps/nptl/libc_start_call_main.h`: self Ir 113764688, 25 positions, hottest position Ir 111497823 at ('65268', '3003')
  - slot 3: fn `main` in `None`: self Ir 111497821, 10 positions, hottest position Ir 111497812 at ('30014', '0')
  - slot 4: fn `std::rt::lang_start::<()>::{closure#0}` in `None`: self Ir 111381294, 5 positions, hottest position Ir 111381290 at ('25206', '0')
  - slot 5: fn `g1_wild_judge::main` in `None`: self Ir 111381284, 1 positions, hottest position Ir 111381284 at ('46879', '0')
  - slot 6: fn `g1_wild_judge::enabled::run_main` in `None`: self Ir 111381271, 994 positions, hottest position Ir 33280408 at ('37106', '0')
  - slot 7: fn `g1_wild_judge::enabled::a_dealloc` in `None`: self Ir 22107120, 53 positions, hottest position Ir 7030770 at ('60694', '0')
  - slot 8: fn `<sefer_registry::registry::heap_core::core::HeapCore>::refill_magazine_miss` in `None`: self Ir 20271514, 117 positions, hottest position Ir 19968129 at ('51385', '0')

#### regrow/mi
- 4501 samples over 615 leaf symbols; unknown FRAME OCCURRENCES 92 of 95949 frames (0.10% frame share); unknown-LEAF samples 18 of 4501 samples (0.40% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 74.67%, kernel 25.33%; samples whose stack crosses the page-fault path: 974 (21.64%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `<g1_wild_judge::enabled::Run>::free+0x21` | 1256 | 27.90% | 37.37% | 0.00% |
| 2 | `mi_page_malloc_zero+0x10` | 837 | 18.60% | 24.90% | 0.00% |
| 3 | `kernel_init_pages+0x3a` | 677 | 15.04% | 0.00% | 59.39% |
| 4 | `do_user_addr_fault+0xc8` | 64 | 1.42% | 0.00% | 5.61% |
| 5 | `_raw_spin_unlock_irqrestore+0x21` | 55 | 1.22% | 0.00% | 4.82% |
| 6 | `mi_theap_page_collect+0x8e` | 51 | 1.13% | 1.52% | 0.00% |
| 7 | `mi_theap_malloc_zero_aligned_at+0x34` | 42 | 0.93% | 1.25% | 0.00% |
| 8 | `write<u8>+0x122` | 22 | 0.49% | 0.65% | 0.00% |
| 9 | `__rmqueue_pcplist+0x61` | 21 | 0.47% | 0.00% | 1.84% |
| 10 | `_mi_bin_size+0x17` | 20 | 0.44% | 0.60% | 0.00% |
| 11 | `mi_page_queue_find_free_ex+0x59` | 20 | 0.44% | 0.60% | 0.00% |
| 12 | `mi_theap_malloc_zero_aligned_at+0x53` | 19 | 0.42% | 0.57% | 0.00% |
| 13 | `zap_present_ptes.constprop.0+0x50` | 19 | 0.42% | 0.00% | 1.67% |
| 14 | `[unknown]` | 18 | 0.40% | 0.54% | 0.00% |
| 15 | `exp@@GLIBC_2.29+0x72` | 18 | 0.40% | 0.54% | 0.00% |
| 16 | `mi_page_free_list_extend+0x39` | 18 | 0.40% | 0.54% | 0.00% |
| 17 | `_mi_page_malloc_zero+0x24` | 16 | 0.36% | 0.48% | 0.00% |
| 18 | `free_unref_folios+0x5bb` | 16 | 0.36% | 0.00% | 1.40% |
| 19 | `asuint64+0x4` | 15 | 0.33% | 0.45% | 0.00% |
| 20 | `log_size+0xf63` | 15 | 0.33% | 0.45% | 0.00% |
| 21 | `clamp+0xf9a` | 14 | 0.31% | 0.42% | 0.00% |
| 22 | `g1_wild_judge::enabled::a_alloc+0x1b` | 14 | 0.31% | 0.42% | 0.00% |
| 23 | `mi_theap_malloc_zero_aligned_at_generic+0x1` | 14 | 0.31% | 0.42% | 0.00% |
| 24 | `<g1_wild_judge::enabled::Run>::alloc+0x11` | 13 | 0.29% | 0.39% | 0.00% |
| 25 | `exp@@GLIBC_2.29+0xbf` | 13 | 0.29% | 0.39% | 0.00% |

Parsed `perf report` top rows (47 rows parsed, dso/symbol as reported):
- 28.83% `fp` `[.] <g1_wild_judge::enabled::Run>::free        -      -`
- 19.71% `fp` `[.] _mi_page_malloc_zero                       -      -`
- 13.50% `[kernel.kallsyms]` `[k] kernel_init_pages                          -      -`
- 6.57% `fp` `[.] g1_wild_judge::enabled::run_main           -      -`
- 2.92% `libm.so.6` `[.] exp@@GLIBC_2.29                            -      -`
- 2.55% `fp` `[.] mi_theap_malloc_aligned                    -      -`
- 2.19% `fp` `[.] mi_page_queue_find_free_ex                 -      -`
- 1.82% `fp` `[.] mi_find_page                               -      -`
- 1.46% `[kernel.kallsyms]` `[k] _raw_spin_unlock_irqrestore                -      -`
- 1.46% `[kernel.kallsyms]` `[k] do_user_addr_fault                         -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 1: 655 instruction lines, top instruction 97.470 %
  - slot 3: 100 instruction lines, top instruction 25.000 %
  - slot 6: 123 instruction lines, top instruction 25.000 %
  - slot 7: 358 instruction lines, top instruction 50.000 %
  - slot 2: missing (perf annotate produced nothing for 'mi_page_malloc_zero' on regrow-mi (inlined or munged name): The target/p320-slot/perf/runs/regrow-mi.16.perf.data data has no samples!)
  - slot 4: missing (perf annotate produced nothing for 'mi_theap_malloc_zero_aligned_at' on regrow-mi (inlined or munged name): The target/p320-slot/perf/runs/regrow-mi.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for 'log_size' on regrow-mi (inlined or munged name): The target/p320-slot/perf/runs/regrow-mi.16.perf.data data has no samples!)
  - slot 8: missing (perf annotate produced nothing for 'mi_theap_page_collect' on regrow-mi (inlined or munged name): The target/p320-slot/perf/runs/regrow-mi.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `None`, 0 instructions disassembled
  - slot 5: symbol `None`, 0 instructions disassembled
  - slot 6: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 7: symbol `mi_page_queue_find_free_ex`, 358 instructions disassembled
  - slot 8: symbol `None`, 0 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `0x0000000000023dc0` in `???`: self Ir 117245599, 22 positions, hottest position Ir 116964512 at ('1620', '0')
  - slot 2: fn `(below main)` in `./csu/../sysdeps/nptl/libc_start_call_main.h`: self Ir 116541604, 25 positions, hottest position Ir 116484459 at ('55668', '3003')
  - slot 3: fn `main` in `None`: self Ir 116484457, 10 positions, hottest position Ir 116484448 at ('32548', '0')
  - slot 4: fn `std::rt::lang_start::<()>::{closure#0}` in `None`: self Ir 116367930, 5 positions, hottest position Ir 116367926 at ('28245', '0')
  - slot 5: fn `std::sys::backtrace::__rust_begin_short_backtrace::<fn(), ()>` in `None`: self Ir 116367924, 3 positions, hottest position Ir 116367922 at ('22731', '0')
  - slot 6: fn `g1_wild_judge::enabled::run_main` in `None`: self Ir 116367907, 989 positions, hottest position Ir 45302805 at ('37244', '0')
  - slot 7: fn `mi_malloc_aligned` in `None`: self Ir 42111899, 5 positions, hottest position Ir 41013647 at ('41015', '0')
  - slot 8: fn `mi_theap_malloc_zero_aligned_at_generic` in `None`: self Ir 32996434, 55 positions, hottest position Ir 22067701 at ('22785', '0')

### wild
#### wild/sefer
- 6113 samples over 832 leaf symbols; unknown FRAME OCCURRENCES 58 of 144558 frames (0.04% frame share); unknown-LEAF samples 3 of 6113 samples (0.05% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 74.10%, kernel 25.90%; samples whose stack crosses the page-fault path: 562 (9.19%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `write<u8>+0x11c` | 525 | 8.59% | 11.59% | 0.00% |
| 2 | `smaps_pte_range+0xd7` | 249 | 4.07% | 0.00% | 15.73% |
| 3 | `g1_wild_judge::enabled::a_alloc+0xb5` | 178 | 2.91% | 3.93% | 0.00% |
| 4 | `alloc_with_class+0x95` | 171 | 2.80% | 3.77% | 0.00% |
| 5 | `lane_second_accept+0x7a` | 157 | 2.57% | 3.47% | 0.00% |
| 6 | `kernel_init_pages+0x3a` | 132 | 2.16% | 0.00% | 8.34% |
| 7 | `do_user_addr_fault+0xc8` | 129 | 2.11% | 0.00% | 8.15% |
| 8 | `<g1_wild_judge::enabled::Run>::free+0x21` | 123 | 2.01% | 2.72% | 0.00% |
| 9 | `runtime+0x13e1` | 117 | 1.91% | 2.58% | 0.00% |
| 10 | `write<u8>+0x122` | 113 | 1.85% | 2.49% | 0.00% |
| 11 | `smaps_pte_entry+0x0` | 87 | 1.42% | 0.00% | 5.50% |
| 12 | `smaps_pte_entry+0x151` | 86 | 1.41% | 0.00% | 5.43% |
| 13 | `lane_second_accept+0x6f` | 83 | 1.36% | 1.83% | 0.00% |
| 14 | `alloc_with_class+0x84` | 82 | 1.34% | 1.81% | 0.00% |
| 15 | `smaps_pte_entry+0x32` | 80 | 1.31% | 0.00% | 5.05% |
| 16 | `2]>+0x91` | 74 | 1.21% | 1.63% | 0.00% |
| 17 | `alloc_with_class+0xad` | 72 | 1.18% | 1.59% | 0.00% |
| 18 | `lane_second_accept+0xa0` | 58 | 0.95% | 1.28% | 0.00% |
| 19 | `log_size+0x1a6` | 57 | 0.93% | 1.26% | 0.00% |
| 20 | `smaps_pte_range+0xce` | 57 | 0.93% | 0.00% | 3.60% |
| 21 | `log_size+0x19e` | 56 | 0.92% | 1.24% | 0.00% |
| 22 | `exp@@GLIBC_2.29+0x72` | 53 | 0.87% | 1.17% | 0.00% |
| 23 | `exp@@GLIBC_2.29+0xbf` | 53 | 0.87% | 1.17% | 0.00% |
| 24 | `_raw_spin_unlock_irqrestore+0x21` | 50 | 0.82% | 0.00% | 3.16% |
| 25 | `log_size+0x192` | 48 | 0.79% | 1.06% | 0.00% |

Parsed `perf report` top rows (49 rows parsed, dso/symbol as reported):
- 15.62% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                              -      -`
- 13.02% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                   -      -`
- 9.38% `fp` `[.] g1_wild_judge::enabled::burst                                                                     -      -`
- 8.85% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                               -      -`
- 7.55% `fp` `[.] sefer_registry::registry::heap_core::free::dealloc_fast::lane_second_chance                       -      -`
- 7.29% `[kernel.kallsyms]` `[k] smaps_pte_entry                                                                                   -      -`
- 4.95% `fp` `[.] sefer_registry::registry::heap_core::free::dealloc_fast::lane_bank_chance                         -      -`
- 4.69% `libm.so.6` `[.] exp@@GLIBC_2.29                                                                                   -      -`
- 4.43% `[kernel.kallsyms]` `[k] smaps_pte_range                                                                                   -      -`
- 3.91% `fp` `[.] g1_wild_judge::enabled::a_dealloc                                                                 -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 4: 100 instruction lines, top instruction 16.670 %
  - slot 5: 655 instruction lines, top instruction 29.410 %
  - slot 7: 99 instruction lines, top instruction 28.000 %
  - slot 8: 123 instruction lines, top instruction 50.000 %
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
  - slot 1: fn `0x0000000000023dc0` in `???`: self Ir 121762069, 22 positions, hottest position Ir 121480982 at ('24262', '0')
  - slot 2: fn `(below main)` in `./csu/../sysdeps/nptl/libc_start_call_main.h`: self Ir 121058074, 25 positions, hottest position Ir 120423185 at ('63944', '3003')
  - slot 3: fn `main` in `None`: self Ir 120423183, 10 positions, hottest position Ir 120423174 at ('43303', '0')
  - slot 4: fn `std::rt::lang_start::<()>::{closure#0}` in `None`: self Ir 120306656, 5 positions, hottest position Ir 120306652 at ('41593', '0')
  - slot 5: fn `std::sys::backtrace::__rust_begin_short_backtrace::<fn(), ()>` in `None`: self Ir 120306650, 3 positions, hottest position Ir 120306648 at ('37548', '0')
  - slot 6: fn `g1_wild_judge::enabled::run_main` in `None`: self Ir 120292801, 989 positions, hottest position Ir 106088448 at ('49854', '0')
  - slot 7: fn `<g1_wild_judge::enabled::Run>::free` in `None`: self Ir 37211093, 50 positions, hottest position Ir 21824769 at ('42072', '0')
  - slot 8: fn `g1_wild_judge::enabled::a_dealloc` in `None`: self Ir 21125425, 57 positions, hottest position Ir 10656801 at ('30456', '0')

#### wild/mi
- 4486 samples over 485 leaf symbols; unknown FRAME OCCURRENCES 64 of 88454 frames (0.07% frame share); unknown-LEAF samples 7 of 4486 samples (0.16% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 84.15%, kernel 15.85%; samples whose stack crosses the page-fault path: 579 (12.91%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 523 | 11.66% | 0.00% | 73.56% |
| 2 | `mi_page_malloc_zero+0x10` | 481 | 10.72% | 12.74% | 0.00% |
| 3 | `mi_theap_malloc_zero_aligned_at+0x34` | 192 | 4.28% | 5.09% | 0.00% |
| 4 | `<g1_wild_judge::enabled::Run>::free+0x21` | 141 | 3.14% | 3.74% | 0.00% |
| 5 | `runtime+0x13e1` | 121 | 2.70% | 3.21% | 0.00% |
| 6 | `log_size+0x1a6` | 96 | 2.14% | 2.54% | 0.00% |
| 7 | `log_size+0x192` | 70 | 1.56% | 1.85% | 0.00% |
| 8 | `log_size+0x19e` | 70 | 1.56% | 1.85% | 0.00% |
| 9 | `_mi_page_malloc_zero+0x24` | 68 | 1.52% | 1.80% | 0.00% |
| 10 | `exp@@GLIBC_2.29+0x72` | 64 | 1.43% | 1.70% | 0.00% |
| 11 | `mi_free_ex+0x31` | 64 | 1.43% | 1.70% | 0.00% |
| 12 | `log_size+0x188` | 59 | 1.32% | 1.56% | 0.00% |
| 13 | `mi_page_malloc_zero+0x8` | 59 | 1.32% | 1.56% | 0.00% |
| 14 | `write<u8>+0x11c` | 56 | 1.25% | 1.48% | 0.00% |
| 15 | `exp@@GLIBC_2.29+0xbf` | 53 | 1.18% | 1.40% | 0.00% |
| 16 | `mi_page_malloc_zero+0x19` | 44 | 0.98% | 1.17% | 0.00% |
| 17 | `g1_wild_judge::enabled::a_dealloc+0x13` | 43 | 0.96% | 1.14% | 0.00% |
| 18 | `exp@@GLIBC_2.29+0x0` | 42 | 0.94% | 1.11% | 0.00% |
| 19 | `asuint64+0x4` | 39 | 0.87% | 1.03% | 0.00% |
| 20 | `exp@@GLIBC_2.29+0xac` | 38 | 0.85% | 1.01% | 0.00% |
| 21 | `write<u8>+0x122` | 38 | 0.85% | 1.01% | 0.00% |
| 22 | `<g1_wild_judge::enabled::Run>::free+0x28` | 36 | 0.80% | 0.95% | 0.00% |
| 23 | `exp@@GLIBC_2.29+0xb1` | 35 | 0.78% | 0.93% | 0.00% |
| 24 | `mi_theap_malloc_zero_aligned_at+0x30` | 34 | 0.76% | 0.90% | 0.00% |
| 25 | `log_size+0x166` | 31 | 0.69% | 0.82% | 0.00% |

Parsed `perf report` top rows (39 rows parsed, dso/symbol as reported):
- 17.44% `fp` `[.] g1_wild_judge::enabled::burst            -      -`
- 13.17% `fp` `[.] _mi_page_malloc_zero                     -      -`
- 11.03% `libm.so.6` `[.] exp@@GLIBC_2.29                          -      -`
- 9.96% `[kernel.kallsyms]` `[k] kernel_init_pages                        -      -`
- 9.96% `fp` `[.] <g1_wild_judge::enabled::Run>::free      -      -`
- 5.34% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc     -      -`
- 4.98% `fp` `[.] g1_wild_judge::enabled::run_main         -      -`
- 4.63% `fp` `[.] mi_free                                  -      -`
- 3.91% `fp` `[.] mi_theap_malloc_aligned                  -      -`
- 3.20% `fp` `[.] g1_wild_judge::enabled::a_dealloc        -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 3/8 present, 5 missing.
  - slot 3: 100 instruction lines, top instruction 12.900 %
  - slot 4: 655 instruction lines, top instruction 50.000 %
  - slot 5: 123 instruction lines, top instruction 26.670 %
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
  - slot 1: fn `0x0000000000023dc0` in `???`: self Ir 116192316, 22 positions, hottest position Ir 115911229 at ('20561', '0')
  - slot 2: fn `(below main)` in `./csu/../sysdeps/nptl/libc_start_call_main.h`: self Ir 115488321, 25 positions, hottest position Ir 115391146 at ('60660', '3003')
  - slot 3: fn `main` in `None`: self Ir 115391144, 10 positions, hottest position Ir 115391135 at ('39514', '0')
  - slot 4: fn `std::rt::lang_start::<()>::{closure#0}` in `None`: self Ir 115274617, 5 positions, hottest position Ir 115274613 at ('35425', '0')
  - slot 5: fn `std::sys::backtrace::__rust_begin_short_backtrace::<fn(), ()>` in `None`: self Ir 115274611, 3 positions, hottest position Ir 115274609 at ('27672', '0')
  - slot 6: fn `g1_wild_judge::enabled::run_main` in `None`: self Ir 115260762, 984 positions, hottest position Ir 100876243 at ('46055', '0')
  - slot 7: fn `mi_malloc_aligned` in `None`: self Ir 15540150, 5 positions, hottest position Ir 14141462 at ('49448', '0')
  - slot 8: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 12239465, 35 positions, hottest position Ir 349699 at ('21222', '103')

### phase
#### phase/sefer
- 18751 samples over 1253 leaf symbols; unknown FRAME OCCURRENCES 153 of 368275 frames (0.04% frame share); unknown-LEAF samples 5 of 18751 samples (0.03% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 90.93%, kernel 9.07%; samples whose stack crosses the page-fault path: 742 (3.96%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `write<u8>+0x11c` | 2409 | 12.85% | 14.13% | 0.00% |
| 2 | `<g1_wild_judge::enabled::Run>::free+0x21` | 1068 | 5.70% | 6.26% | 0.00% |
| 3 | `g1_wild_judge::enabled::a_alloc+0xb5` | 692 | 3.69% | 4.06% | 0.00% |
| 4 | `alloc_with_class+0x95` | 676 | 3.61% | 3.96% | 0.00% |
| 5 | `dealloc_fast+0x71` | 473 | 2.52% | 2.77% | 0.00% |
| 6 | `write<u8>+0x122` | 382 | 2.04% | 2.24% | 0.00% |
| 7 | `kernel_init_pages+0x3a` | 367 | 1.96% | 0.00% | 21.58% |
| 8 | `alloc_with_class+0x84` | 341 | 1.82% | 2.00% | 0.00% |
| 9 | `2]>+0x91` | 284 | 1.51% | 1.67% | 0.00% |
| 10 | `alloc_with_class+0xad` | 247 | 1.32% | 1.45% | 0.00% |
| 11 | `runtime+0xeb` | 233 | 1.24% | 1.37% | 0.00% |
| 12 | `dealloc_fast+0xba` | 222 | 1.18% | 1.30% | 0.00% |
| 13 | `exp@@GLIBC_2.29+0x72` | 218 | 1.16% | 1.28% | 0.00% |
| 14 | `log_size+0x1a6` | 217 | 1.16% | 1.27% | 0.00% |
| 15 | `log_size+0x19e` | 202 | 1.08% | 1.18% | 0.00% |
| 16 | `exp@@GLIBC_2.29+0x0` | 193 | 1.03% | 1.13% | 0.00% |
| 17 | `log_size+0x192` | 163 | 0.87% | 0.96% | 0.00% |
| 18 | `exp@@GLIBC_2.29+0xbf` | 162 | 0.86% | 0.95% | 0.00% |
| 19 | `2]>+0x8b` | 148 | 0.79% | 0.87% | 0.00% |
| 20 | `log_size+0x188` | 148 | 0.79% | 0.87% | 0.00% |
| 21 | `exp@@GLIBC_2.29+0x3a` | 146 | 0.78% | 0.86% | 0.00% |
| 22 | `asuint64+0x4` | 140 | 0.75% | 0.82% | 0.00% |
| 23 | `smaps_pte_range+0xd7` | 140 | 0.75% | 0.00% | 8.23% |
| 24 | `exp@@GLIBC_2.29+0xac` | 127 | 0.68% | 0.74% | 0.00% |
| 25 | `exp@@GLIBC_2.29+0xb1` | 121 | 0.65% | 0.71% | 0.00% |

Parsed `perf report` top rows (75 rows parsed, dso/symbol as reported):
- 24.06% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                                     -      -`
- 14.61% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                          -      -`
- 11.81% `fp` `[.] g1_wild_judge::enabled::burst                                                                            -      -`
- 10.76% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                      -      -`
- 8.84% `fp` `[.] g1_wild_judge::enabled::a_dealloc                                                                        -      -`
- 8.22% `libm.so.6` `[.] exp@@GLIBC_2.29                                                                                          -      -`
- 2.97% `fp` `[.] <sefer_registry::registry::heap_core::core::HeapCore>::refill_magazine_miss                              -      -`
- 2.80% `fp` `[.] g1_wild_judge::enabled::run_main                                                                         -      -`
- 1.84% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                        -      -`
- 1.75% `fp` `[.] <sefer_registry::registry::heap_core::core::HeapCore>::free_magazine_park                                -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 2: 655 instruction lines, top instruction 52.850 %
  - slot 5: 100 instruction lines, top instruction 25.530 %
  - slot 7: 123 instruction lines, top instruction 53.450 %
  - slot 8: 99 instruction lines, top instruction 26.950 %
  - slot 1: missing (perf annotate produced nothing for 'write<u8>' on phase-sefer (inlined or munged name): The target/p320-slot/perf/runs/phase-sefer.16.perf.data data has no samples!)
  - slot 3: missing (perf annotate produced nothing for 'alloc_with_class' on phase-sefer (inlined or munged name): The target/p320-slot/perf/runs/phase-sefer.16.perf.data data has no samples!)
  - slot 4: missing (perf annotate produced nothing for 'dealloc_fast' on phase-sefer (inlined or munged name): The target/p320-slot/perf/runs/phase-sefer.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'log_size' on phase-sefer (inlined or munged name): The target/p320-slot/perf/runs/phase-sefer.16.perf.data data has no samples!)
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
  - slot 1: fn `0x0000000000023dc0` in `???`: self Ir 1162540493, 22 positions, hottest position Ir 1162259406 at ('21320', '0')
  - slot 2: fn `(below main)` in `./csu/../sysdeps/nptl/libc_start_call_main.h`: self Ir 1161836498, 25 positions, hottest position Ir 1159656172 at ('73265', '3003')
  - slot 3: fn `main` in `None`: self Ir 1159656170, 10 positions, hottest position Ir 1159656161 at ('48401', '0')
  - slot 4: fn `std::rt::lang_start_internal` in `None`: self Ir 1159656157, 204 positions, hottest position Ir 1159539645 at ('34518', '0')
  - slot 5: fn `std::sys::backtrace::__rust_begin_short_backtrace::<fn(), ()>` in `None`: self Ir 1159539637, 3 positions, hottest position Ir 1159539635 at ('42939', '0')
  - slot 6: fn `g1_wild_judge::enabled::run_main` in `None`: self Ir 1159532815, 1296 positions, hottest position Ir 1114116256 at ('55345', '0')
  - slot 7: fn `g1_wild_judge::enabled::burst` in `None`: self Ir 1114094014, 140 positions, hottest position Ir 366443484 at ('44263', '0')
  - slot 8: fn `g1_wild_judge::enabled::a_dealloc` in `None`: self Ir 182493155, 57 positions, hottest position Ir 16359168 at ('60502', '0')

#### phase/mi
- 15814 samples over 804 leaf symbols; unknown FRAME OCCURRENCES 129 of 283785 frames (0.05% frame share); unknown-LEAF samples 59 of 15814 samples (0.37% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 94.87%, kernel 5.13%; samples whose stack crosses the page-fault path: 662 (4.19%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `mi_page_malloc_zero+0x10` | 2283 | 14.44% | 15.22% | 0.00% |
| 2 | `<g1_wild_judge::enabled::Run>::free+0x21` | 782 | 4.94% | 5.21% | 0.00% |
| 3 | `mi_theap_malloc_zero_aligned_at+0x34` | 729 | 4.61% | 4.86% | 0.00% |
| 4 | `kernel_init_pages+0x3a` | 581 | 3.67% | 0.00% | 71.55% |
| 5 | `_mi_page_malloc_zero+0x24` | 353 | 2.23% | 2.35% | 0.00% |
| 6 | `log_size+0x1a6` | 334 | 2.11% | 2.23% | 0.00% |
| 7 | `mi_free_ex+0x31` | 319 | 2.02% | 2.13% | 0.00% |
| 8 | `log_size+0x19e` | 279 | 1.76% | 1.86% | 0.00% |
| 9 | `exp@@GLIBC_2.29+0x72` | 232 | 1.47% | 1.55% | 0.00% |
| 10 | `log_size+0x192` | 221 | 1.40% | 1.47% | 0.00% |
| 11 | `g1_wild_judge::enabled::a_dealloc+0x13` | 215 | 1.36% | 1.43% | 0.00% |
| 12 | `log_size+0x188` | 198 | 1.25% | 1.32% | 0.00% |
| 13 | `write<u8>+0x122` | 195 | 1.23% | 1.30% | 0.00% |
| 14 | `exp@@GLIBC_2.29+0xac` | 182 | 1.15% | 1.21% | 0.00% |
| 15 | `exp@@GLIBC_2.29+0x0` | 169 | 1.07% | 1.13% | 0.00% |
| 16 | `mi_free_block_local+0x48` | 155 | 0.98% | 1.03% | 0.00% |
| 17 | `mi_page_malloc_zero+0x8` | 153 | 0.97% | 1.02% | 0.00% |
| 18 | `<g1_wild_judge::enabled::Run>::alloc+0x112` | 150 | 0.95% | 1.00% | 0.00% |
| 19 | `exp@@GLIBC_2.29+0x3a` | 147 | 0.93% | 0.98% | 0.00% |
| 20 | `exp@@GLIBC_2.29+0xbf` | 146 | 0.92% | 0.97% | 0.00% |
| 21 | `log_size+0x166` | 133 | 0.84% | 0.89% | 0.00% |
| 22 | `asuint64+0x4` | 132 | 0.83% | 0.88% | 0.00% |
| 23 | `mi_theap_malloc_zero_aligned_at+0x30` | 132 | 0.83% | 0.88% | 0.00% |
| 24 | `wild+0x1465` | 124 | 0.78% | 0.83% | 0.00% |
| 25 | `clamp+0x1bd` | 117 | 0.74% | 0.78% | 0.00% |

Parsed `perf report` top rows (47 rows parsed, dso/symbol as reported):
- 18.64% `fp` `[.] g1_wild_judge::enabled::burst              -      -`
- 17.73% `fp` `[.] _mi_page_malloc_zero                       -      -`
- 12.06% `fp` `[.] <g1_wild_judge::enabled::Run>::free        -      -`
- 8.11% `libm.so.6` `[.] exp@@GLIBC_2.29                            -      -`
- 7.60% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc       -      -`
- 7.09% `fp` `[.] mi_theap_malloc_aligned                    -      -`
- 5.98% `fp` `[.] mi_free                                    -      -`
- 4.46% `fp` `[.] g1_wild_judge::enabled::a_dealloc          -      -`
- 3.95% `[kernel.kallsyms]` `[k] kernel_init_pages                          -      -`
- 2.94% `fp` `[.] g1_wild_judge::enabled::run_main           -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 2: 655 instruction lines, top instruction 38.660 %
  - slot 4: 100 instruction lines, top instruction 16.250 %
  - slot 5: 123 instruction lines, top instruction 18.670 %
  - slot 8: 77 instruction lines, top instruction 36.360 %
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
  - slot 1: fn `0x0000000000023dc0` in `???`: self Ir 1171283096, 22 positions, hottest position Ir 1171002020 at ('24538', '0')
  - slot 2: fn `main` in `None`: self Ir 1170505006, 10 positions, hottest position Ir 1170504997 at ('40436', '0')
  - slot 3: fn `std::rt::lang_start::<()>::{closure#0}` in `None`: self Ir 1170388479, 5 positions, hottest position Ir 1170388475 at ('37380', '0')
  - slot 4: fn `std::sys::backtrace::__rust_begin_short_backtrace::<fn(), ()>` in `None`: self Ir 1170388473, 3 positions, hottest position Ir 1170388471 at ('33075', '0')
  - slot 5: fn `g1_wild_judge::enabled::run_main` in `None`: self Ir 1170381651, 1291 positions, hottest position Ir 1111893897 at ('47818', '0')
  - slot 6: fn `<g1_wild_judge::enabled::Run>::free` in `None`: self Ir 292496542, 50 positions, hottest position Ir 124361680 at ('38032', '0')
  - slot 7: fn `mi_malloc_aligned` in `None`: self Ir 175274770, 5 positions, hottest position Ir 159989798 at ('37409', '0')
  - slot 8: fn `exp@@GLIBC_2.29` in `./math/../sysdeps/ieee754/dbl-64/e_exp.c`: self Ir 133981750, 35 positions, hottest position Ir 3828050 at ('24582', '15')

### grow1k (control)
#### grow1k/sefer
- 2647 samples over 547 leaf symbols; unknown FRAME OCCURRENCES 39 of 79993 frames (0.05% frame share); unknown-LEAF samples 0 of 2647 samples (0.00% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 31.13%, kernel 68.87%; samples whose stack crosses the page-fault path: 1498 (56.59%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 1206 | 45.56% | 0.00% | 66.15% |
| 2 | `<g1_wild_judge::enabled::Run>::free+0x21` | 186 | 7.03% | 22.57% | 0.00% |
| 3 | `_raw_spin_unlock_irqrestore+0x21` | 43 | 1.62% | 0.00% | 2.36% |
| 4 | `free_unref_folios+0x5bb` | 43 | 1.62% | 0.00% | 2.36% |
| 5 | `do_user_addr_fault+0xc8` | 41 | 1.55% | 0.00% | 2.25% |
| 6 | `write<u8>+0x11c` | 34 | 1.28% | 4.13% | 0.00% |
| 7 | `dealloc_fast+0x71` | 32 | 1.21% | 3.88% | 0.00% |
| 8 | `g1_wild_judge::enabled::a_alloc+0xb5` | 30 | 1.13% | 3.64% | 0.00% |
| 9 | `write<u8>+0x122` | 21 | 0.79% | 2.55% | 0.00% |
| 10 | `__rmqueue_pcplist+0x110` | 20 | 0.76% | 0.00% | 1.10% |
| 11 | `__rmqueue_pcplist+0x61` | 18 | 0.68% | 0.00% | 0.99% |
| 12 | `write<core::ptr::Unaligned<*mut u8>>+0x245` | 17 | 0.64% | 2.06% | 0.00% |
| 13 | `kind_at+0x50f` | 16 | 0.60% | 1.94% | 0.00% |
| 14 | `2]>+0x91` | 15 | 0.57% | 1.82% | 0.00% |
| 15 | `free_unref_folios+0x5b7` | 14 | 0.53% | 0.00% | 0.77% |
| 16 | `smaps_account+0x24` | 13 | 0.49% | 0.00% | 0.71% |
| 17 | `alloc_with_class+0x95` | 11 | 0.42% | 1.33% | 0.00% |
| 18 | `2]>+0x8b` | 10 | 0.38% | 1.21% | 0.00% |
| 19 | `issue_tile+0x87c` | 10 | 0.38% | 1.21% | 0.00% |
| 20 | `<g1_wild_judge::enabled::Run>::alloc+0x1b0` | 9 | 0.34% | 1.09% | 0.00% |
| 21 | `write<*mut u8>+0x2640` | 9 | 0.34% | 1.09% | 0.00% |
| 22 | `do_syscall_64+0x50` | 8 | 0.30% | 0.00% | 0.44% |
| 23 | `free_unref_folios+0x5c4` | 8 | 0.30% | 0.00% | 0.44% |
| 24 | `kernel_init_pages+0x3c` | 8 | 0.30% | 0.00% | 0.44% |
| 25 | `linear_scan+0x524` | 8 | 0.30% | 0.97% | 0.00% |

Parsed `perf report` top rows (36 rows parsed, dso/symbol as reported):
- 48.15% `[kernel.kallsyms]` `[k] kernel_init_pages                                                                                                                                                            -      -`
- 9.88% `fp` `[.] <g1_wild_judge::enabled::Run>::free                                                                                                                                          -      -`
- 5.56% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc                                                                                                                                         -      -`
- 4.94% `fp` `[.] g1_wild_judge::enabled::a_dealloc                                                                                                                                            -      -`
- 3.09% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::find_segment_with_free_impl                                                                          -      -`
- 2.47% `[kernel.kallsyms]` `[k] _raw_spin_unlock_irqrestore                                                                                                                                                  -      -`
- 2.47% `fp` `[.] g1_wild_judge::enabled::a_alloc                                                                                                                                              -      -`
- 1.85% `[kernel.kallsyms]` `[k] __rmqueue_pcplist                                                                                                                                                            -      -`
- 1.85% `[kernel.kallsyms]` `[k] free_unref_folios                                                                                                                                                            -      -`
- 1.85% `fp` `[.] <sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch                                                                                      -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 1: 655 instruction lines, top instruction 75.000 %
  - slot 4: 123 instruction lines, top instruction 22.220 %
  - slot 5: 99 instruction lines, top instruction 25.000 %
  - slot 8: 758 instruction lines, top instruction 33.330 %
  - slot 2: missing (perf annotate produced nothing for 'write<u8>' on grow1k-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow1k-sefer.16.perf.data data has no samples!)
  - slot 3: missing (perf annotate produced nothing for 'dealloc_fast' on grow1k-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow1k-sefer.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for ' 2]>' on grow1k-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow1k-sefer.16.perf.data data has no samples!)
  - slot 7: missing (perf annotate produced nothing for 'alloc_with_class' on grow1k-sefer (inlined or munged name): The target/p320-slot/perf/runs/grow1k-sefer.16.perf.data data has no samples!)
- objdump top-8 (plain no-FP build): 8/8 present, 0 missing.
  - slot 1: symbol `<g1_wild_judge::enabled::Run>::free`, 640 instructions disassembled
  - slot 2: symbol `None`, 0 instructions disassembled
  - slot 3: symbol `None`, 0 instructions disassembled
  - slot 4: symbol `<g1_wild_judge::enabled::Run>::alloc`, 121 instructions disassembled
  - slot 5: symbol `g1_wild_judge::enabled::a_alloc`, 87 instructions disassembled
  - slot 6: symbol `None`, 0 instructions disassembled
  - slot 7: symbol `None`, 0 instructions disassembled
  - slot 8: symbol `<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::try_carve_batch`, 755 instructions disassembled
- Callgrind top-8 self-Ir annotations (plain build, scale 0.25; raw callgrind.out via p320_cg_extract — exact per-function self Ir and per-position cost, NOT file-scoped): 8/8 present, 0 missing.
  - slot 1: fn `0x0000000000023dc0` in `???`: self Ir 85373091, 22 positions, hottest position Ir 85092015 at ('1624', '0')
  - slot 2: fn `(below main)` in `./csu/../sysdeps/nptl/libc_start_call_main.h`: self Ir 84669107, 25 positions, hottest position Ir 82918587 at ('57851', '3003')
  - slot 3: fn `main` in `None`: self Ir 82918585, 10 positions, hottest position Ir 82918576 at ('29995', '0')
  - slot 4: fn `std::rt::lang_start::<()>::{closure#0}` in `None`: self Ir 82802058, 5 positions, hottest position Ir 82802054 at ('22677', '0')
  - slot 5: fn `g1_wild_judge::main` in `None`: self Ir 82802048, 1 positions, hottest position Ir 82802048 at ('46201', '0')
  - slot 6: fn `g1_wild_judge::enabled::run_main` in `None`: self Ir 82802036, 872 positions, hottest position Ir 44834916 at ('39420', '0')
  - slot 7: fn `<g1_wild_judge::enabled::Run>::alloc` in `None`: self Ir 43786340, 54 positions, hottest position Ir 29892708 at ('22804', '0')
  - slot 8: fn `<g1_wild_judge::enabled::Run>::free` in `None`: self Ir 32121421, 45 positions, hottest position Ir 20587085 at ('34576', '0')

#### grow1k/mi
- 2626 samples over 541 leaf symbols; unknown FRAME OCCURRENCES 163 of 78409 frames (0.21% frame share); unknown-LEAF samples 41 of 2626 samples (1.56% leaf-sample share) — the two fractions are reported SEPARATELY; leaf-position share: user 39.49%, kernel 60.51%; samples whose stack crosses the page-fault path: 1419 (54.04%).

| # | symbol (leaf) | self samples | % all | % user (of user leaf samples) | % kernel (of kernel leaf samples) |
|---:|---|---:|---:|---:|---:|
| 1 | `kernel_init_pages+0x3a` | 1179 | 44.90% | 0.00% | 74.20% |
| 2 | `<g1_wild_judge::enabled::Run>::free+0x21` | 219 | 8.34% | 21.12% | 0.00% |
| 3 | `[unknown]` | 41 | 1.56% | 3.95% | 0.00% |
| 4 | `free_unref_folios+0x5bb` | 35 | 1.33% | 0.00% | 2.20% |
| 5 | `_raw_spin_unlock_irqrestore+0x21` | 32 | 1.22% | 0.00% | 2.01% |
| 6 | `mi_theap_malloc_zero_aligned_at+0x34` | 32 | 1.22% | 3.09% | 0.00% |
| 7 | `do_user_addr_fault+0xc8` | 27 | 1.03% | 0.00% | 1.70% |
| 8 | `__rmqueue_pcplist+0x110` | 19 | 0.72% | 0.00% | 1.20% |
| 9 | `mi_page_malloc_zero+0x10` | 19 | 0.72% | 1.83% | 0.00% |
| 10 | `g1_wild_judge::enabled::a_alloc+0x18` | 15 | 0.57% | 1.45% | 0.00% |
| 11 | `mi_free_ex+0x31` | 14 | 0.53% | 1.35% | 0.00% |
| 12 | `free_unref_folios+0x5b7` | 12 | 0.46% | 0.00% | 0.76% |
| 13 | `mi_page_malloc_zero+0x21` | 12 | 0.46% | 1.16% | 0.00% |
| 14 | `write<*mut u8>+0x2640` | 12 | 0.46% | 1.16% | 0.00% |
| 15 | `mi_page_free_list_extend+0x39` | 11 | 0.42% | 1.06% | 0.00% |
| 16 | `__rmqueue_pcplist+0x61` | 10 | 0.38% | 0.00% | 0.63% |
| 17 | `mi_free_block_local+0x4c` | 10 | 0.38% | 0.96% | 0.00% |
| 18 | `mi_page_free_quick_collect+0x61` | 10 | 0.38% | 0.96% | 0.00% |
| 19 | `_mi_page_malloc_zero+0x24` | 9 | 0.34% | 0.87% | 0.00% |
| 20 | `prep_compound_page+0x54` | 9 | 0.34% | 0.00% | 0.57% |
| 21 | `_mi_page_free_collect+0x47` | 8 | 0.30% | 0.77% | 0.00% |
| 22 | `flush_tlb_mm_range+0x26f` | 8 | 0.30% | 0.00% | 0.50% |
| 23 | `mi_block_set_nextx+0x40` | 8 | 0.30% | 0.77% | 0.00% |
| 24 | `mi_theap_malloc_zero_aligned_at+0x19` | 8 | 0.30% | 0.77% | 0.00% |
| 25 | `<g1_wild_judge::enabled::Run>::free+0x2ea` | 7 | 0.27% | 0.68% | 0.00% |

Parsed `perf report` top rows (42 rows parsed, dso/symbol as reported):
- 46.91% `[kernel.kallsyms]` `[k] kernel_init_pages                     -      -`
- 10.49% `fp` `[.] <g1_wild_judge::enabled::Run>::free   -      -`
- 3.09% `[vdso]` `[.] 0x0000000000000a09                    -      -`
- 2.47% `[kernel.kallsyms]` `[k] free_unref_folios                     -      -`
- 2.47% `fp` `[.] <g1_wild_judge::enabled::Run>::alloc  -      -`
- 1.85% `[kernel.kallsyms]` `[k] __rmqueue_pcplist                     -      -`
- 1.85% `fp` `[.] g1_wild_judge::enabled::run_main      -      -`
- 1.85% `fp` `[.] mi_page_extend_free.isra.0            -      -`
- 1.85% `fp` `[.] mi_page_free_list_extend              -      -`
- 1.85% `fp` `[.] mi_theap_malloc_aligned               -      -`
- perf annotate top-8 (fp build, representative rep-15 perf.data): 4/8 present, 4 missing.
  - slot 1: 655 instruction lines, top instruction 58.820 %
  - slot 2: 123 instruction lines, top instruction 25.000 %
  - slot 3: 358 instruction lines, top instruction 100.000 %
  - slot 7: 99 instruction lines, top instruction 100.000 %
  - slot 4: missing (perf annotate produced nothing for 'mi_theap_malloc_zero_aligned_at' on grow1k-mi (inlined or munged name): The target/p320-slot/perf/runs/grow1k-mi.16.perf.data data has no samples!)
  - slot 5: missing (perf annotate produced nothing for '[unknown]' on grow1k-mi (inlined or munged name): The target/p320-slot/perf/runs/grow1k-mi.16.perf.data data has no samples!)
  - slot 6: missing (perf annotate produced nothing for 'mi_page_malloc_zero' on grow1k-mi (inlined or munged name): The target/p320-slot/perf/runs/grow1k-mi.16.perf.data data has no samples!)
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
