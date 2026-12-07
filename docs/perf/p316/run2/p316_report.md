# P316 THP min-cost — g1_wild_judge paired ratios (sefer / sefer_thp2 / sefer_thp4 / mi)

Derived only from the raw gzip JSONL + machine.txt of the P316 slot
(docs/perf/p316/p316_driver.py, 320 posix_spawn/wait4 launches =
2 sysfs modes x 5 scenarios x 8 reps x 4 arms, seed=1 scale=1, ONE
binary; slot_pos is global across both mode invocations; each mode block
below is reported per its ACTUAL active sysfs mode).
Ratio > 1 means the numerator is slower (ns_per_op).

Host: ip-10-0-136-86, Commit: `7d045cafa51878090d157002182a53a17576b769`, Compiler: rustc 1.100.1 (20ddd0171 2026-11-25), CPU: Intel(R) Xeon(R) 6975P-C,
binary sha256 `789aa9cdac218651f3a2a828b72b9374c294322eabd86b07822f51b97d3c3f85`.
THP sysfs (honest observations): madvise raw `always [madvise] never` (actual active
`madvise`); always raw `[always] madvise never` (actual active
`always`).
Rotation: per (mode, scenario, rep) group the 4 arms launch as one row of
the balanced Williams 4-row square (first row alternates low/high, each row
+1 mod 4); reps 1..4 of every cell use the first square's rows 0..3 in
order, reps 5..8 the SAME square with its ROWS permuted deterministically
from SEED=1 (one random.Random(SEED).shuffle, reused for every cell). Across
the 8 reps of every (mode, scenario) cell each row of each square is used
exactly once: zero positional bias, and every ordered within-row adjacency
(the row-design's adjacent arm positions) occurs exactly twice per cell.
Per-rep paired log ratios;
geometric mean with 95% two-sided Student-t interval (n=8, df=7, t=2.365).

| mode | scenario | pair | gm | 95% CI |
|---|---|---|---:|---:|

| madvise | wild | sefer_thp2/sefer | 1.019305 | [0.986811; 1.052870] |
| madvise | wild | sefer_thp4/sefer | 1.026146 | [0.935708; 1.125325] |
| madvise | wild | sefer_thp2/mi | 1.128448 | [1.109100; 1.148135] |
| madvise | wild | sefer_thp4/mi | 1.136022 | [1.033247; 1.249020] |
| madvise | phase | sefer_thp2/sefer | 0.981448 | [0.949087; 1.014911] |
| madvise | phase | sefer_thp4/sefer | 0.987500 | [0.953384; 1.022837] |
| madvise | phase | sefer_thp2/mi | 1.035130 | [1.019360; 1.051144] |
| madvise | phase | sefer_thp4/mi | 1.041513 | [1.027480; 1.055738] |
| madvise | large | sefer_thp2/sefer | 1.198563 | [1.184814; 1.212472] |
| madvise | large | sefer_thp4/sefer | 1.130891 | [1.108541; 1.153691] |
| madvise | large | sefer_thp2/mi | 0.700080 | [0.693685; 0.706535] |
| madvise | large | sefer_thp4/mi | 0.660553 | [0.647379; 0.673995] |
| madvise | grow64 | sefer_thp2/sefer | 1.000294 | [0.994141; 1.006484] |
| madvise | grow64 | sefer_thp4/sefer | 0.999594 | [0.991132; 1.008128] |
| madvise | grow64 | sefer_thp2/mi | 1.290787 | [1.284969; 1.296630] |
| madvise | grow64 | sefer_thp4/mi | 1.289883 | [1.284104; 1.295688] |
| madvise | growmix | sefer_thp2/sefer | 1.002662 | [0.994449; 1.010942] |
| madvise | growmix | sefer_thp4/sefer | 1.003922 | [0.991831; 1.016159] |
| madvise | growmix | sefer_thp2/mi | 1.127702 | [1.118384; 1.137098] |
| madvise | growmix | sefer_thp4/mi | 1.129120 | [1.118230; 1.140115] |
| always | wild | sefer_thp2/sefer | 1.642718 | [1.595433; 1.691404] |
| always | wild | sefer_thp4/sefer | 1.001232 | [0.990521; 1.012059] |
| always | wild | sefer_thp2/mi | 1.832130 | [1.807628; 1.856963] |
| always | wild | sefer_thp4/mi | 1.116678 | [1.075994; 1.158901] |
| always | phase | sefer_thp2/sefer | 1.324557 | [1.302586; 1.346898] |
| always | phase | sefer_thp4/sefer | 1.003991 | [0.992665; 1.015446] |
| always | phase | sefer_thp2/mi | 1.376905 | [1.360134; 1.393883] |
| always | phase | sefer_thp4/mi | 1.043670 | [1.025500; 1.062162] |
| always | large | sefer_thp2/sefer | 1.528352 | [1.516566; 1.540231] |
| always | large | sefer_thp4/sefer | 1.185442 | [1.163929; 1.207353] |
| always | large | sefer_thp2/mi | 1.191585 | [1.161950; 1.221975] |
| always | large | sefer_thp4/mi | 0.924234 | [0.909616; 0.939087] |
| always | grow64 | sefer_thp2/sefer | 1.000524 | [0.988976; 1.012207] |
| always | grow64 | sefer_thp4/sefer | 1.057455 | [0.925023; 1.208848] |
| always | grow64 | sefer_thp2/mi | 1.340616 | [1.315491; 1.366219] |
| always | grow64 | sefer_thp4/mi | 1.416898 | [1.234166; 1.626686] |
| always | growmix | sefer_thp2/sefer | 0.996379 | [0.988804; 1.004012] |
| always | growmix | sefer_thp4/sefer | 0.996627 | [0.981474; 1.012014] |
| always | growmix | sefer_thp2/mi | 1.123425 | [1.113885; 1.133046] |
| always | growmix | sefer_thp4/mi | 1.123704 | [1.109797; 1.137784] |

Medians across the 8 runs per (mode, scenario, arm): ns_per_op,
peak RSS, end RSS, AnonHugePages peak and end (bytes; end_rss and
anon_huge_* as reported by the binary from smaps_rollup).

| mode | scenario | arm | ns_per_op | peak_rss | end_rss | anon_huge_peak | anon_huge_end |
|---|---|---|---:|---:|---:|---:|---:|
| madvise | wild | sefer | 16.922500 | 125028352.000000 | 103239680.000000 | 92274688.000000 | 92274688.000000 |
| madvise | wild | sefer_thp2 | 17.562000 | 192608256.000000 | 123572224.000000 | 163577856.000000 | 113246208.000000 |
| madvise | wild | sefer_thp4 | 16.864000 | 125116416.000000 | 103286784.000000 | 92274688.000000 | 92274688.000000 |
| madvise | wild | mi | 15.563500 | 441235456.000000 | 440463360.000000 | 436207616.000000 | 436207616.000000 |
| madvise | phase | sefer | 12.486500 | 329312256.000000 | 325961728.000000 | 310378496.000000 | 310378496.000000 |
| madvise | phase | sefer_thp2 | 12.419500 | 329199616.000000 | 325918720.000000 | 310378496.000000 | 310378496.000000 |
| madvise | phase | sefer_thp4 | 12.509000 | 329261056.000000 | 325943296.000000 | 310378496.000000 | 310378496.000000 |
| madvise | phase | mi | 11.971000 | 573306880.000000 | 572585984.000000 | 568328192.000000 | 568328192.000000 |
| madvise | large | sefer | 7339.384500 | 553549824.000000 | 157632512.000000 | 534773760.000000 | 148897792.000000 |
| madvise | large | sefer_thp2 | 8762.028500 | 713877504.000000 | 206927872.000000 | 698351616.000000 | 199229440.000000 |
| madvise | large | sefer_thp4 | 8235.349000 | 657305600.000000 | 188715008.000000 | 639631360.000000 | 180355072.000000 |
| madvise | large | mi | 12484.503500 | 1287845888.000000 | 1287845888.000000 | 1283457024.000000 | 1283457024.000000 |
| madvise | grow64 | sefer | 15.098500 | 1367187456.000000 | 214882304.000000 | 1220542464.000000 | 201326592.000000 |
| madvise | grow64 | sefer_thp2 | 15.111500 | 1367130112.000000 | 214874112.000000 | 1220542464.000000 | 201326592.000000 |
| madvise | grow64 | sefer_thp4 | 15.122500 | 1367169024.000000 | 214902784.000000 | 1220542464.000000 | 201326592.000000 |
| madvise | grow64 | mi | 11.697500 | 1218349056.000000 | 1084209152.000000 | 1080033280.000000 | 1080033280.000000 |
| madvise | growmix | sefer | 89.097500 | 1368451072.000000 | 1345161216.000000 | 1331691520.000000 | 1331691520.000000 |
| madvise | growmix | sefer_thp2 | 89.258500 | 1368420352.000000 | 1345142784.000000 | 1331691520.000000 | 1331691520.000000 |
| madvise | growmix | sefer_thp4 | 89.268000 | 1368428544.000000 | 1345144832.000000 | 1331691520.000000 | 1331691520.000000 |
| madvise | growmix | mi | 79.137500 | 1218942976.000000 | 1195628544.000000 | 1191182336.000000 | 1191182336.000000 |
| always | wild | sefer | 17.196500 | 129548288.000000 | 107784192.000000 | 96468992.000000 | 96468992.000000 |
| always | wild | sefer_thp2 | 28.661000 | 1180971008.000000 | 349831168.000000 | 1159725056.000000 | 343932928.000000 |
| always | wild | sefer_thp4 | 17.186000 | 139188224.000000 | 107755520.000000 | 106954752.000000 | 96468992.000000 |
| always | wild | mi | 15.620000 | 441204736.000000 | 440502272.000000 | 436207616.000000 | 436207616.000000 |
| always | phase | sefer | 12.361500 | 331806720.000000 | 328435712.000000 | 314572800.000000 | 314572800.000000 |
| always | phase | sefer_thp2 | 16.464000 | 1065736192.000000 | 857401344.000000 | 1059061760.000000 | 851443712.000000 |
| always | phase | sefer_thp4 | 12.430500 | 331802624.000000 | 328493056.000000 | 314572800.000000 | 314572800.000000 |
| always | phase | mi | 11.902500 | 573380608.000000 | 572635136.000000 | 568328192.000000 | 568328192.000000 |
| always | large | sefer | 9684.737000 | 768174080.000000 | 217245696.000000 | 750780416.000000 | 207618048.000000 |
| always | large | sefer_thp2 | 14827.058000 | 1322467328.000000 | 399818752.000000 | 1317011456.000000 | 394264576.000000 |
| always | large | sefer_thp4 | 11379.569000 | 950491136.000000 | 268949504.000000 | 935329792.000000 | 260046848.000000 |
| always | large | mi | 12362.925000 | 1287868416.000000 | 1287868416.000000 | 1283457024.000000 | 1283457024.000000 |
| always | grow64 | sefer | 13.988500 | 1368850432.000000 | 216213504.000000 | 1356857344.000000 | 205520896.000000 |
| always | grow64 | sefer_thp2 | 13.939000 | 1368850432.000000 | 216225792.000000 | 1356857344.000000 | 205520896.000000 |
| always | grow64 | sefer_thp4 | 14.005500 | 1368829952.000000 | 216233984.000000 | 1356857344.000000 | 205520896.000000 |
| always | grow64 | mi | 10.440500 | 1218406400.000000 | 1084246016.000000 | 1212153856.000000 | 1080033280.000000 |
| always | growmix | sefer | 87.045000 | 1371670528.000000 | 1346641920.000000 | 1358954496.000000 | 1335885824.000000 |
| always | growmix | sefer_thp2 | 87.258000 | 1371705344.000000 | 1346678784.000000 | 1358954496.000000 | 1335885824.000000 |
| always | growmix | sefer_thp4 | 86.941000 | 1371725824.000000 | 1346695168.000000 | 1358954496.000000 | 1335885824.000000 |
| always | growmix | mi | 77.603500 | 1220249600.000000 | 1195593728.000000 | 1197473792.000000 | 1191182336.000000 |

Peak RSS THP/base table: ratio of medians (sefer_thp2/sefer,
sefer_thp4/sefer) per (mode, scenario).

| mode | scenario | pair | peak RSS median ratio |
|---|---|---|---:|
| madvise | wild | sefer_thp2/sefer | 1.540517 |
| madvise | wild | sefer_thp4/sefer | 1.000704 |
| madvise | phase | sefer_thp2/sefer | 0.999658 |
| madvise | phase | sefer_thp4/sefer | 0.999845 |
| madvise | large | sefer_thp2/sefer | 1.289635 |
| madvise | large | sefer_thp4/sefer | 1.187437 |
| madvise | grow64 | sefer_thp2/sefer | 0.999958 |
| madvise | grow64 | sefer_thp4/sefer | 0.999987 |
| madvise | growmix | sefer_thp2/sefer | 0.999978 |
| madvise | growmix | sefer_thp4/sefer | 0.999984 |
| always | wild | sefer_thp2/sefer | 9.116068 |
| always | wild | sefer_thp4/sefer | 1.074412 |
| always | phase | sefer_thp2/sefer | 3.211919 |
| always | phase | sefer_thp4/sefer | 0.999988 |
| always | large | sefer_thp2/sefer | 1.721572 |
| always | large | sefer_thp4/sefer | 1.237338 |
| always | grow64 | sefer_thp2/sefer | 1.000000 |
| always | grow64 | sefer_thp4/sefer | 0.999985 |
| always | growmix | sefer_thp2/sefer | 1.000025 |
| always | growmix | sefer_thp4/sefer | 1.000040 |

THP advised/charged byte medians per (mode, scenario, arm) (bytes;
0 for non-THP arms, which carry no thp_config).

| mode | scenario | arm | advised_bytes_delta | charged_bytes_delta |
|---|---|---|---:|---:|
| madvise | wild | sefer | 0.000000 | 0.000000 |
| madvise | wild | sefer_thp2 | 77594624.000000 | 0.000000 |
| madvise | wild | sefer_thp4 | 0.000000 | 0.000000 |
| madvise | wild | mi | 0.000000 | 0.000000 |
| madvise | phase | sefer | 0.000000 | 0.000000 |
| madvise | phase | sefer_thp2 | 0.000000 | 0.000000 |
| madvise | phase | sefer_thp4 | 0.000000 | 0.000000 |
| madvise | phase | mi | 0.000000 | 0.000000 |
| madvise | large | sefer | 0.000000 | 0.000000 |
| madvise | large | sefer_thp2 | 2053111808.000000 | 0.000000 |
| madvise | large | sefer_thp4 | 1986002944.000000 | 0.000000 |
| madvise | large | mi | 0.000000 | 0.000000 |
| madvise | grow64 | sefer | 0.000000 | 0.000000 |
| madvise | grow64 | sefer_thp2 | 0.000000 | 0.000000 |
| madvise | grow64 | sefer_thp4 | 0.000000 | 0.000000 |
| madvise | grow64 | mi | 0.000000 | 0.000000 |
| madvise | growmix | sefer | 0.000000 | 0.000000 |
| madvise | growmix | sefer_thp2 | 0.000000 | 0.000000 |
| madvise | growmix | sefer_thp4 | 0.000000 | 0.000000 |
| madvise | growmix | mi | 0.000000 | 0.000000 |
| always | wild | sefer | 0.000000 | 0.000000 |
| always | wild | sefer_thp2 | 77594624.000000 | 0.000000 |
| always | wild | sefer_thp4 | 0.000000 | 0.000000 |
| always | wild | mi | 0.000000 | 0.000000 |
| always | phase | sefer | 0.000000 | 0.000000 |
| always | phase | sefer_thp2 | 0.000000 | 0.000000 |
| always | phase | sefer_thp4 | 0.000000 | 0.000000 |
| always | phase | mi | 0.000000 | 0.000000 |
| always | large | sefer | 0.000000 | 0.000000 |
| always | large | sefer_thp2 | 2053111808.000000 | 0.000000 |
| always | large | sefer_thp4 | 1986002944.000000 | 0.000000 |
| always | large | mi | 0.000000 | 0.000000 |
| always | grow64 | sefer | 0.000000 | 0.000000 |
| always | grow64 | sefer_thp2 | 0.000000 | 0.000000 |
| always | grow64 | sefer_thp4 | 0.000000 | 0.000000 |
| always | grow64 | mi | 0.000000 | 0.000000 |
| always | growmix | sefer | 0.000000 | 0.000000 |
| always | growmix | sefer_thp2 | 0.000000 | 0.000000 |
| always | growmix | sefer_thp4 | 0.000000 | 0.000000 |
| always | growmix | mi | 0.000000 | 0.000000 |

Smaps snapshots (exactly ONE snapshot per (mode, scenario, arm),
from rep 1 of the wild/phase cells; SAMPLED point-in-time peak
captured by the binary at exit, NOT a continuous monitor; the
driver enforces snapshot-file freshness, and only actual,
mismatch-free sysfs modes can appear here; the Rust-side
smaps_errors counter is 0 on every REQUIRED snapshot cell (a
positive counter there rejects the run) and is reported as-is).

| mode | scenario | arm | anon_huge_pages_total_kib | rss_total_kib | vma_count | smaps_errors | top VMAs (start-end: Rss KiB, AnonHuge KiB) |
|---|---|---|---:|---:|---:|---:|---|
| madvise | wild | sefer | 90112 | 115892 | 336 | 0 | 75c5f0400000-75c5f0800000: Rss 4096, AnonHuge 4096; 75c5ecc00000-75c5ed000000: Rss 4096, AnonHuge 4096; 75c5df400000-75c5df800000: Rss 4096, AnonHuge 4096; 75c5d6400000-75c5d6800000: Rss 4096, AnonHuge 4096; 75c5cd800000-75c5cdc00000: Rss 4096, AnonHuge 4096; 75c5c5000000-75c5c5400000: Rss 4096, AnonHuge 4096; 75c5bd000000-75c5bd400000: Rss 4096, AnonHuge 4096; 75c5b0000000-75c5b0400000: Rss 4096, AnonHuge 4096 |
| madvise | wild | sefer_thp2 | 159744 | 182720 | 152 | 0 | 798e3a400000-798e3a800000: Rss 4096, AnonHuge 4096; 798e36c00000-798e37000000: Rss 4096, AnonHuge 4096; 798e29400000-798e29800000: Rss 4096, AnonHuge 4096; 798e20400000-798e20800000: Rss 4096, AnonHuge 4096; 798e17800000-798e17c00000: Rss 4096, AnonHuge 4096; 798e0f000000-798e0f400000: Rss 4096, AnonHuge 4096; 798e07000000-798e07400000: Rss 4096, AnonHuge 4096; 798dfa000000-798dfa400000: Rss 4096, AnonHuge 4096 |
| madvise | wild | sefer_thp4 | 90112 | 115876 | 336 | 0 | 7e745c000000-7e745c400000: Rss 4096, AnonHuge 4096; 7e7458800000-7e7458c00000: Rss 4096, AnonHuge 4096; 7e744b000000-7e744b400000: Rss 4096, AnonHuge 4096; 7e7442000000-7e7442400000: Rss 4096, AnonHuge 4096; 7e7439400000-7e7439800000: Rss 4096, AnonHuge 4096; 7e7430c00000-7e7431000000: Rss 4096, AnonHuge 4096; 7e7428c00000-7e7429000000: Rss 4096, AnonHuge 4096; 7e741bc00000-7e741c000000: Rss 4096, AnonHuge 4096 |
| madvise | wild | mi | 425984 | 430920 | 35 | 0 | 38ece400000-38f0e400000: Rss 425984, AnonHuge 425984; 7eb95da28000-7eb95dbc5000: Rss 1652, AnonHuge 0; 7eb95dd26000-7eb95ddec000: Rss 792, AnonHuge 0; 5d447c0b9000-5d447c13d000: Rss 528, AnonHuge 0; 7eb95ddfe000-7eb95de7f000: Rss 516, AnonHuge 0; 5d447c081000-5d447c0b9000: Rss 188, AnonHuge 0; 7eb95df11000-7eb95df3f000: Rss 184, AnonHuge 0; 7eb95dbc5000-7eb95dc13000: Rss 184, AnonHuge 0 |
| madvise | phase | sefer | 303104 | 322368 | 463 | 0 | 7f63e9c00000-7f63ea000000: Rss 4096, AnonHuge 4096; 7f63e9400000-7f63e9800000: Rss 4096, AnonHuge 4096; 7f63e8c00000-7f63e9000000: Rss 4096, AnonHuge 4096; 7f63e8400000-7f63e8800000: Rss 4096, AnonHuge 4096; 7f63e7800000-7f63e7c00000: Rss 4096, AnonHuge 4096; 7f63e7000000-7f63e7400000: Rss 4096, AnonHuge 4096; 7f63e6800000-7f63e6c00000: Rss 4096, AnonHuge 4096; 7f63e6000000-7f63e6400000: Rss 4096, AnonHuge 4096 |
| madvise | phase | sefer_thp2 | 303104 | 321984 | 192 | 0 | 78f4bd400000-78f4bd800000: Rss 4096, AnonHuge 4096; 78f4bcc00000-78f4bd000000: Rss 4096, AnonHuge 4096; 78f4bc400000-78f4bc800000: Rss 4096, AnonHuge 4096; 78f4bbc00000-78f4bc000000: Rss 4096, AnonHuge 4096; 78f4bb000000-78f4bb400000: Rss 4096, AnonHuge 4096; 78f4ba800000-78f4bac00000: Rss 4096, AnonHuge 4096; 78f4ba000000-78f4ba400000: Rss 4096, AnonHuge 4096; 78f4b9800000-78f4b9c00000: Rss 4096, AnonHuge 4096 |
| madvise | phase | sefer_thp4 | 303104 | 322196 | 463 | 0 | 7cdbdb000000-7cdbdb400000: Rss 4096, AnonHuge 4096; 7cdbda800000-7cdbdac00000: Rss 4096, AnonHuge 4096; 7cdbda000000-7cdbda400000: Rss 4096, AnonHuge 4096; 7cdbd9800000-7cdbd9c00000: Rss 4096, AnonHuge 4096; 7cdbd8c00000-7cdbd9000000: Rss 4096, AnonHuge 4096; 7cdbd8400000-7cdbd8800000: Rss 4096, AnonHuge 4096; 7cdbd7c00000-7cdbd8000000: Rss 4096, AnonHuge 4096; 7cdbd7400000-7cdbd7800000: Rss 4096, AnonHuge 4096 |
| madvise | phase | mi | 555008 | 559948 | 35 | 0 | 34d34c00000-34d74c00000: Rss 555008, AnonHuge 555008; 76333c228000-76333c3c5000: Rss 1652, AnonHuge 0; 76333c535000-76333c5fb000: Rss 792, AnonHuge 0; 6070d686a000-6070d68ee000: Rss 528, AnonHuge 0; 76333c60d000-76333c68e000: Rss 516, AnonHuge 0; 76333c720000-76333c74e000: Rss 184, AnonHuge 0; 76333c3c5000-76333c413000: Rss 184, AnonHuge 0; 6070d6832000-6070d686a000: Rss 184, AnonHuge 0 |
| always | wild | sefer | 94208 | 120312 | 336 | 0 | 7d8e78c7a000-7d8e79600000: Rss 4136, AnonHuge 4096; 7d8e74c00000-7d8e75000000: Rss 4096, AnonHuge 4096; 7d8e71400000-7d8e71800000: Rss 4096, AnonHuge 4096; 7d8e63c00000-7d8e64000000: Rss 4096, AnonHuge 4096; 7d8e5ac00000-7d8e5b000000: Rss 4096, AnonHuge 4096; 7d8e52000000-7d8e52400000: Rss 4096, AnonHuge 4096; 7d8e49800000-7d8e49c00000: Rss 4096, AnonHuge 4096; 7d8e41800000-7d8e41c00000: Rss 4096, AnonHuge 4096 |
| always | wild | sefer_thp2 | 1132544 | 1139140 | 152 | 0 | 755781c00000-75578a400000: Rss 65536, AnonHuge 65536; 7557b2200000-7557ba800000: Rss 61440, AnonHuge 61440; 75572fe00000-755736400000: Rss 47104, AnonHuge 47104; 75574fe00000-755755c00000: Rss 40960, AnonHuge 40960; 755763400000-755767c00000: Rss 36864, AnonHuge 36864; 755770800000-755774c00000: Rss 30720, AnonHuge 30720; 7557a7a00000-7557ac000000: Rss 28672, AnonHuge 28672; 7557be400000-7557c2000000: Rss 26624, AnonHuge 26624 |
| always | wild | sefer_thp4 | 104448 | 130556 | 336 | 0 | 7406a5400000-7406a6400000: Rss 6144, AnonHuge 6144; 74073c850000-74073d200000: Rss 4208, AnonHuge 4096; 740738800000-740738c00000: Rss 4096, AnonHuge 4096; 740735000000-740735400000: Rss 4096, AnonHuge 4096; 740727800000-740727c00000: Rss 4096, AnonHuge 4096; 74071e800000-74071ec00000: Rss 4096, AnonHuge 4096; 740715c00000-740716000000: Rss 4096, AnonHuge 4096; 74070d400000-74070d800000: Rss 4096, AnonHuge 4096 |
| always | wild | mi | 425984 | 431040 | 35 | 0 | 2cf37400000-2cf77400000: Rss 425984, AnonHuge 425984; 772ec9028000-772ec91c5000: Rss 1652, AnonHuge 0; 772ec92ee000-772ec93b4000: Rss 792, AnonHuge 0; 639f19221000-639f192a5000: Rss 528, AnonHuge 0; 772ec93c6000-772ec9447000: Rss 516, AnonHuge 0; 639f191e9000-639f19221000: Rss 220, AnonHuge 0; 772ec9447000-772ec9494000: Rss 192, AnonHuge 0; 772ec94d9000-772ec9507000: Rss 184, AnonHuge 0 |
| always | phase | sefer | 307200 | 324816 | 463 | 0 | 740a6fa7a000-740a70400000: Rss 4348, AnonHuge 4096; 740a6f000000-740a6f400000: Rss 4096, AnonHuge 4096; 740a6e800000-740a6ec00000: Rss 4096, AnonHuge 4096; 740a6e000000-740a6e400000: Rss 4096, AnonHuge 4096; 740a6d800000-740a6dc00000: Rss 4096, AnonHuge 4096; 740a6cc00000-740a6d000000: Rss 4096, AnonHuge 4096; 740a6c400000-740a6c800000: Rss 4096, AnonHuge 4096; 740a6bc00000-740a6c000000: Rss 4096, AnonHuge 4096 |
| always | phase | sefer_thp2 | 1034240 | 1040960 | 127 | 0 | 72fa4a800000-72fa5c400000: Rss 71680, AnonHuge 71680; 72fa6f000000-72fa80400000: Rss 69632, AnonHuge 69632; 72fac5800000-72fad3c00000: Rss 57344, AnonHuge 57344; 72faf6000000-72fb03400000: Rss 53248, AnonHuge 53248; 72faeb800000-72faf5c00000: Rss 40960, AnonHuge 40960; 72fabb000000-72fac5400000: Rss 40960, AnonHuge 40960; 72fab0800000-72fabac00000: Rss 40960, AnonHuge 40960; 72fa80800000-72fa8a400000: Rss 38912, AnonHuge 38912 |
| always | phase | sefer_thp4 | 307200 | 324812 | 463 | 0 | 79facc67a000-79facd000000: Rss 4348, AnonHuge 4096; 79facbc00000-79facc000000: Rss 4096, AnonHuge 4096; 79facb400000-79facb800000: Rss 4096, AnonHuge 4096; 79facac00000-79facb000000: Rss 4096, AnonHuge 4096; 79faca400000-79faca800000: Rss 4096, AnonHuge 4096; 79fac9800000-79fac9c00000: Rss 4096, AnonHuge 4096; 79fac9000000-79fac9400000: Rss 4096, AnonHuge 4096; 79fac8800000-79fac8c00000: Rss 4096, AnonHuge 4096 |
| always | phase | mi | 555008 | 560068 | 35 | 0 | 24ad2800000-24b12800000: Rss 555008, AnonHuge 555008; 7fd3cde28000-7fd3cdfc5000: Rss 1652, AnonHuge 0; 7fd3ce0bd000-7fd3ce183000: Rss 792, AnonHuge 0; 5c18dbb92000-5c18dbc16000: Rss 528, AnonHuge 0; 7fd3ce195000-7fd3ce216000: Rss 516, AnonHuge 0; 5c18dbb5a000-5c18dbb92000: Rss 216, AnonHuge 0; 7fd3ce216000-7fd3ce263000: Rss 192, AnonHuge 0; 7fd3ce2a8000-7fd3ce2d6000: Rss 184, AnonHuge 0 |

Activation oracle: advised_bytes_delta > 0 was required for both THP arms on
`large` (64 KiB..32 MiB log-uniform, 1 GiB live — crosses both thresholds)
and for `sefer_thp2` on `wild` (1% of 1e6 ops drawn log-uniform from
[1 MiB, 4 MiB) via r.log_size(1<<20, 4<<20): sizes are strictly < 4 MiB, so a
>= 4 MiB block never occurs and `sefer_thp4` is NOT asserted on `wild`;
[2 MiB, 4 MiB) blocks appear with very high probability, so the 2 MiB arm
must activate). `phase` (max 1 MiB), `grow64` (64 B) and `growmix`
(16 B..4 KiB) have no THP-eligible allocations. charged_bytes_delta is
non-negative (budget 0); advised bytes do not by themselves guarantee
residency — the anon_huge medians above are the residency evidence.

