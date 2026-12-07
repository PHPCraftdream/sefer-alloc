# P316 THP min-cost — g1_wild_judge paired ratios (sefer / sefer_thp2 / sefer_thp4 / mi)

Derived only from the raw gzip JSONL + machine.txt of the P316 slot
(docs/perf/p316/p316_driver.py, 320 posix_spawn/wait4 launches =
2 sysfs modes x 5 scenarios x 8 reps x 4 arms, seed=1 scale=1, ONE
binary; slot_pos is global across both mode invocations; each mode block
below is reported per its ACTUAL active sysfs mode).
Ratio > 1 means the numerator is slower (ns_per_op).

Host: runnervm5g69j, Commit: `7d045cafa51878090d157002182a53a17576b769`, Compiler: rustc 1.100.1 (20ddd0171 2026-11-25), CPU: AMD EPYC 9V74 80-Core Processor,
binary sha256 `db8c5c2cdc9cfba636122cf492b57d1cadd66906229a36b8a8b9524bfd5bb349`.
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

| madvise | wild | sefer_thp2/sefer | 0.981681 | [0.949637; 1.014806] |
| madvise | wild | sefer_thp4/sefer | 1.000166 | [0.987142; 1.013363] |
| madvise | wild | sefer_thp2/mi | 1.510396 | [1.471702; 1.550107] |
| madvise | wild | sefer_thp4/mi | 1.538837 | [1.470635; 1.610203] |
| madvise | phase | sefer_thp2/sefer | 0.989195 | [0.965611; 1.013355] |
| madvise | phase | sefer_thp4/sefer | 0.991972 | [0.973818; 1.010464] |
| madvise | phase | sefer_thp2/mi | 1.169125 | [1.124121; 1.215931] |
| madvise | phase | sefer_thp4/mi | 1.172407 | [1.121886; 1.225204] |
| madvise | large | sefer_thp2/sefer | 1.025791 | [1.015951; 1.035726] |
| madvise | large | sefer_thp4/sefer | 1.038005 | [1.023892; 1.052313] |
| madvise | large | sefer_thp2/mi | 1.056154 | [1.038818; 1.073779] |
| madvise | large | sefer_thp4/mi | 1.068730 | [1.049525; 1.088286] |
| madvise | grow64 | sefer_thp2/sefer | 1.002739 | [0.981347; 1.024598] |
| madvise | grow64 | sefer_thp4/sefer | 0.995568 | [0.986142; 1.005083] |
| madvise | grow64 | sefer_thp2/mi | 1.256686 | [1.229853; 1.284105] |
| madvise | grow64 | sefer_thp4/mi | 1.247698 | [1.235659; 1.259855] |
| madvise | growmix | sefer_thp2/sefer | 0.996997 | [0.988076; 1.005998] |
| madvise | growmix | sefer_thp4/sefer | 1.008791 | [0.985783; 1.032335] |
| madvise | growmix | sefer_thp2/mi | 1.144289 | [1.121004; 1.168057] |
| madvise | growmix | sefer_thp4/mi | 1.157825 | [1.144796; 1.171003] |
| always | wild | sefer_thp2/sefer | 0.968399 | [0.934314; 1.003727] |
| always | wild | sefer_thp4/sefer | 0.992679 | [0.987521; 0.997864] |
| always | wild | sefer_thp2/mi | 1.466098 | [1.416587; 1.517339] |
| always | wild | sefer_thp4/mi | 1.502856 | [1.420631; 1.589840] |
| always | phase | sefer_thp2/sefer | 1.051098 | [1.038674; 1.063670] |
| always | phase | sefer_thp4/sefer | 1.031239 | [0.979765; 1.085416] |
| always | phase | sefer_thp2/mi | 1.257330 | [1.249296; 1.265416] |
| always | phase | sefer_thp4/mi | 1.233574 | [1.166387; 1.304632] |
| always | large | sefer_thp2/sefer | 1.098866 | [1.083512; 1.114438] |
| always | large | sefer_thp4/sefer | 1.049824 | [1.039442; 1.060311] |
| always | large | sefer_thp2/mi | 1.254478 | [1.245729; 1.263288] |
| always | large | sefer_thp4/mi | 1.198492 | [1.184754; 1.212388] |
| always | grow64 | sefer_thp2/sefer | 0.995222 | [0.976447; 1.014359] |
| always | grow64 | sefer_thp4/sefer | 0.995583 | [0.973771; 1.017884] |
| always | grow64 | sefer_thp2/mi | 1.299308 | [1.271247; 1.327987] |
| always | grow64 | sefer_thp4/mi | 1.299778 | [1.275167; 1.324864] |
| always | growmix | sefer_thp2/sefer | 1.008991 | [0.982269; 1.036440] |
| always | growmix | sefer_thp4/sefer | 0.995485 | [0.989167; 1.001843] |
| always | growmix | sefer_thp2/mi | 1.146776 | [1.115754; 1.178660] |
| always | growmix | sefer_thp4/mi | 1.131426 | [1.125736; 1.137144] |

Medians across the 8 runs per (mode, scenario, arm): ns_per_op,
peak RSS, end RSS, AnonHugePages peak and end (bytes; end_rss and
anon_huge_* as reported by the binary from smaps_rollup).

| mode | scenario | arm | ns_per_op | peak_rss | end_rss | anon_huge_peak | anon_huge_end |
|---|---|---|---:|---:|---:|---:|---:|
| madvise | wild | sefer | 26.850500 | 124895232.000000 | 103059456.000000 | 92274688.000000 | 92274688.000000 |
| madvise | wild | sefer_thp2 | 26.573500 | 192428032.000000 | 123369472.000000 | 163577856.000000 | 113246208.000000 |
| madvise | wild | sefer_thp4 | 26.842500 | 124864512.000000 | 103057408.000000 | 92274688.000000 | 92274688.000000 |
| madvise | wild | mi | 17.842500 | 441194496.000000 | 440461312.000000 | 436207616.000000 | 436207616.000000 |
| madvise | phase | sefer | 18.951000 | 329107456.000000 | 325742592.000000 | 310378496.000000 | 310378496.000000 |
| madvise | phase | sefer_thp2 | 19.074500 | 329121792.000000 | 325765120.000000 | 310378496.000000 | 310378496.000000 |
| madvise | phase | sefer_thp4 | 18.920000 | 329111552.000000 | 325758976.000000 | 310378496.000000 | 310378496.000000 |
| madvise | phase | mi | 15.972500 | 573337600.000000 | 572569600.000000 | 568328192.000000 | 568328192.000000 |
| madvise | large | sefer | 5488.406500 | 553445376.000000 | 157460480.000000 | 534773760.000000 | 148897792.000000 |
| madvise | large | sefer_thp2 | 5604.124500 | 713791488.000000 | 206772224.000000 | 698351616.000000 | 199229440.000000 |
| madvise | large | sefer_thp4 | 5698.904000 | 657246208.000000 | 188649472.000000 | 639631360.000000 | 180355072.000000 |
| madvise | large | mi | 5291.833500 | 1287809024.000000 | 1287809024.000000 | 1283457024.000000 | 1283457024.000000 |
| madvise | grow64 | sefer | 14.356500 | 1367183360.000000 | 214892544.000000 | 1220542464.000000 | 201326592.000000 |
| madvise | grow64 | sefer_thp2 | 14.524000 | 1367201792.000000 | 214886400.000000 | 1220542464.000000 | 201326592.000000 |
| madvise | grow64 | sefer_thp4 | 14.397000 | 1367171072.000000 | 214872064.000000 | 1220542464.000000 | 201326592.000000 |
| madvise | grow64 | mi | 11.477000 | 1218355200.000000 | 1084221440.000000 | 1080033280.000000 | 1080033280.000000 |
| madvise | growmix | sefer | 79.000000 | 1368293376.000000 | 1345001472.000000 | 1331691520.000000 | 1331691520.000000 |
| madvise | growmix | sefer_thp2 | 78.921500 | 1368313856.000000 | 1344991232.000000 | 1331691520.000000 | 1331691520.000000 |
| madvise | growmix | sefer_thp4 | 79.282500 | 1368332288.000000 | 1345001472.000000 | 1331691520.000000 | 1331691520.000000 |
| madvise | growmix | mi | 68.810500 | 1218881536.000000 | 1195569152.000000 | 1191182336.000000 | 1191182336.000000 |
| always | wild | sefer | 26.921000 | 129302528.000000 | 107581440.000000 | 96468992.000000 | 96468992.000000 |
| always | wild | sefer_thp2 | 26.364500 | 1180884992.000000 | 349652992.000000 | 1159725056.000000 | 343932928.000000 |
| always | wild | sefer_thp4 | 26.658500 | 139008000.000000 | 107581440.000000 | 106954752.000000 | 96468992.000000 |
| always | wild | mi | 17.912000 | 441176064.000000 | 440449024.000000 | 436207616.000000 | 436207616.000000 |
| always | phase | sefer | 18.959000 | 331644928.000000 | 328273920.000000 | 314572800.000000 | 314572800.000000 |
| always | phase | sefer_thp2 | 20.009500 | 1065603072.000000 | 857253888.000000 | 1059061760.000000 | 851443712.000000 |
| always | phase | sefer_thp4 | 19.087500 | 331649024.000000 | 328316928.000000 | 314572800.000000 | 314572800.000000 |
| always | phase | mi | 15.934000 | 573345792.000000 | 572579840.000000 | 568328192.000000 | 568328192.000000 |
| always | large | sefer | 5999.760000 | 768063488.000000 | 217081856.000000 | 750780416.000000 | 207618048.000000 |
| always | large | sefer_thp2 | 6585.017000 | 1322369024.000000 | 399624192.000000 | 1317011456.000000 | 394264576.000000 |
| always | large | sefer_thp4 | 6305.537000 | 950263808.000000 | 268734464.000000 | 935329792.000000 | 260046848.000000 |
| always | large | mi | 5231.359000 | 1287827456.000000 | 1287827456.000000 | 1283457024.000000 | 1283457024.000000 |
| always | grow64 | sefer | 12.263000 | 1368825856.000000 | 216227840.000000 | 1356857344.000000 | 205520896.000000 |
| always | grow64 | sefer_thp2 | 12.111000 | 1368832000.000000 | 216205312.000000 | 1356857344.000000 | 205520896.000000 |
| always | grow64 | sefer_thp4 | 12.125500 | 1368844288.000000 | 216207360.000000 | 1356857344.000000 | 205520896.000000 |
| always | grow64 | mi | 9.425500 | 1218322432.000000 | 1084219392.000000 | 1212153856.000000 | 1080033280.000000 |
| always | growmix | sefer | 74.175000 | 1371516928.000000 | 1346510848.000000 | 1358954496.000000 | 1335885824.000000 |
| always | growmix | sefer_thp2 | 74.199500 | 1371516928.000000 | 1346496512.000000 | 1358954496.000000 | 1335885824.000000 |
| always | growmix | sefer_thp4 | 73.838000 | 1371523072.000000 | 1346480128.000000 | 1358954496.000000 | 1335885824.000000 |
| always | growmix | mi | 65.252500 | 1220202496.000000 | 1195587584.000000 | 1197473792.000000 | 1191182336.000000 |

Peak RSS THP/base table: ratio of medians (sefer_thp2/sefer,
sefer_thp4/sefer) per (mode, scenario).

| mode | scenario | pair | peak RSS median ratio |
|---|---|---|---:|
| madvise | wild | sefer_thp2/sefer | 1.540716 |
| madvise | wild | sefer_thp4/sefer | 0.999754 |
| madvise | phase | sefer_thp2/sefer | 1.000044 |
| madvise | phase | sefer_thp4/sefer | 1.000012 |
| madvise | large | sefer_thp2/sefer | 1.289723 |
| madvise | large | sefer_thp4/sefer | 1.187554 |
| madvise | grow64 | sefer_thp2/sefer | 1.000013 |
| madvise | grow64 | sefer_thp4/sefer | 0.999991 |
| madvise | growmix | sefer_thp2/sefer | 1.000015 |
| madvise | growmix | sefer_thp4/sefer | 1.000028 |
| always | wild | sefer_thp2/sefer | 9.132729 |
| always | wild | sefer_thp4/sefer | 1.075060 |
| always | phase | sefer_thp2/sefer | 3.213084 |
| always | phase | sefer_thp4/sefer | 1.000012 |
| always | large | sefer_thp2/sefer | 1.721692 |
| always | large | sefer_thp4/sefer | 1.237220 |
| always | grow64 | sefer_thp2/sefer | 1.000004 |
| always | grow64 | sefer_thp4/sefer | 1.000013 |
| always | growmix | sefer_thp2/sefer | 1.000000 |
| always | growmix | sefer_thp4/sefer | 1.000004 |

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
| madvise | wild | sefer | 90112 | 115672 | 336 | 0 | 783b85c00000-783b86000000: Rss 4096, AnonHuge 4096; 783b82400000-783b82800000: Rss 4096, AnonHuge 4096; 783b74c00000-783b75000000: Rss 4096, AnonHuge 4096; 783b6bc00000-783b6c000000: Rss 4096, AnonHuge 4096; 783b63000000-783b63400000: Rss 4096, AnonHuge 4096; 783b5a800000-783b5ac00000: Rss 4096, AnonHuge 4096; 783b52800000-783b52c00000: Rss 4096, AnonHuge 4096; 783b45800000-783b45c00000: Rss 4096, AnonHuge 4096 |
| madvise | wild | sefer_thp2 | 159744 | 182452 | 152 | 0 | 74a03ec00000-74a03f000000: Rss 4096, AnonHuge 4096; 74a03b400000-74a03b800000: Rss 4096, AnonHuge 4096; 74a02dc00000-74a02e000000: Rss 4096, AnonHuge 4096; 74a024c00000-74a025000000: Rss 4096, AnonHuge 4096; 74a01c000000-74a01c400000: Rss 4096, AnonHuge 4096; 74a013800000-74a013c00000: Rss 4096, AnonHuge 4096; 74a00b800000-74a00bc00000: Rss 4096, AnonHuge 4096; 749ffe800000-749ffec00000: Rss 4096, AnonHuge 4096 |
| madvise | wild | sefer_thp4 | 90112 | 115668 | 336 | 0 | 7409ed800000-7409edc00000: Rss 4096, AnonHuge 4096; 7409ea000000-7409ea400000: Rss 4096, AnonHuge 4096; 7409dc800000-7409dcc00000: Rss 4096, AnonHuge 4096; 7409d3800000-7409d3c00000: Rss 4096, AnonHuge 4096; 7409cac00000-7409cb000000: Rss 4096, AnonHuge 4096; 7409c2400000-7409c2800000: Rss 4096, AnonHuge 4096; 7409ba400000-7409ba800000: Rss 4096, AnonHuge 4096; 7409ad400000-7409ad800000: Rss 4096, AnonHuge 4096 |
| madvise | wild | mi | 425984 | 430912 | 34 | 0 | 31126400000-31166400000: Rss 425984, AnonHuge 425984; 7b89a7828000-7b89a79c5000: Rss 1652, AnonHuge 0; 7b89a7a33000-7b89a7af9000: Rss 792, AnonHuge 0; 588a71fc9000-588a7204d000: Rss 528, AnonHuge 0; 7b89a7b0b000-7b89a7b8c000: Rss 516, AnonHuge 0; 588a71f91000-588a71fc9000: Rss 188, AnonHuge 0; 7b89a7c1e000-7b89a7c4c000: Rss 184, AnonHuge 0; 7b89a79c5000-7b89a7a13000: Rss 184, AnonHuge 0 |
| madvise | phase | sefer | 303104 | 322212 | 463 | 0 | 7ccf3c800000-7ccf3cc00000: Rss 4096, AnonHuge 4096; 7ccf3c000000-7ccf3c400000: Rss 4096, AnonHuge 4096; 7ccf3b800000-7ccf3bc00000: Rss 4096, AnonHuge 4096; 7ccf3b000000-7ccf3b400000: Rss 4096, AnonHuge 4096; 7ccf3a400000-7ccf3a800000: Rss 4096, AnonHuge 4096; 7ccf39c00000-7ccf3a000000: Rss 4096, AnonHuge 4096; 7ccf39400000-7ccf39800000: Rss 4096, AnonHuge 4096; 7ccf38c00000-7ccf39000000: Rss 4096, AnonHuge 4096 |
| madvise | phase | sefer_thp2 | 303104 | 321676 | 192 | 0 | 7c9785c00000-7c9786000000: Rss 4096, AnonHuge 4096; 7c9785400000-7c9785800000: Rss 4096, AnonHuge 4096; 7c9784c00000-7c9785000000: Rss 4096, AnonHuge 4096; 7c9784400000-7c9784800000: Rss 4096, AnonHuge 4096; 7c9783800000-7c9783c00000: Rss 4096, AnonHuge 4096; 7c9783000000-7c9783400000: Rss 4096, AnonHuge 4096; 7c9782800000-7c9782c00000: Rss 4096, AnonHuge 4096; 7c9782000000-7c9782400000: Rss 4096, AnonHuge 4096 |
| madvise | phase | sefer_thp4 | 303104 | 322160 | 463 | 0 | 7f7a7a000000-7f7a7a400000: Rss 4096, AnonHuge 4096; 7f7a79800000-7f7a79c00000: Rss 4096, AnonHuge 4096; 7f7a79000000-7f7a79400000: Rss 4096, AnonHuge 4096; 7f7a78800000-7f7a78c00000: Rss 4096, AnonHuge 4096; 7f7a77c00000-7f7a78000000: Rss 4096, AnonHuge 4096; 7f7a77400000-7f7a77800000: Rss 4096, AnonHuge 4096; 7f7a76c00000-7f7a77000000: Rss 4096, AnonHuge 4096; 7f7a76400000-7f7a76800000: Rss 4096, AnonHuge 4096 |
| madvise | phase | mi | 555008 | 559984 | 35 | 0 | 3b20a400000-3b24a400000: Rss 555008, AnonHuge 555008; 76de69c28000-76de69dc5000: Rss 1652, AnonHuge 0; 76de69f47000-76de6a00d000: Rss 792, AnonHuge 0; 5cd35a285000-5cd35a309000: Rss 528, AnonHuge 0; 76de6a01f000-76de6a0a0000: Rss 516, AnonHuge 0; 5cd35a24d000-5cd35a285000: Rss 204, AnonHuge 0; 76de6a132000-76de6a160000: Rss 184, AnonHuge 0; 76de69dc5000-76de69e13000: Rss 184, AnonHuge 0 |
| always | wild | sefer | 94208 | 120124 | 336 | 0 | 71f879c7a000-71f87a600000: Rss 4136, AnonHuge 4096; 71f875c00000-71f876000000: Rss 4096, AnonHuge 4096; 71f872400000-71f872800000: Rss 4096, AnonHuge 4096; 71f864c00000-71f865000000: Rss 4096, AnonHuge 4096; 71f85bc00000-71f85c000000: Rss 4096, AnonHuge 4096; 71f853000000-71f853400000: Rss 4096, AnonHuge 4096; 71f84a800000-71f84ac00000: Rss 4096, AnonHuge 4096; 71f842800000-71f842c00000: Rss 4096, AnonHuge 4096 |
| always | wild | sefer_thp2 | 1132544 | 1139012 | 152 | 0 | 795119600000-795121e00000: Rss 65536, AnonHuge 65536; 795149e00000-795152400000: Rss 61440, AnonHuge 61440; 7950c7a00000-7950ce000000: Rss 47104, AnonHuge 47104; 7950e7a00000-7950ed800000: Rss 40960, AnonHuge 40960; 7950fae00000-7950ff800000: Rss 36864, AnonHuge 36864; 795108400000-79510c600000: Rss 30720, AnonHuge 30720; 79513f600000-795143c00000: Rss 28672, AnonHuge 28672; 795156000000-795159a00000: Rss 26624, AnonHuge 26624 |
| always | wild | sefer_thp4 | 104448 | 130320 | 336 | 0 | 7a7058400000-7a7059400000: Rss 6144, AnonHuge 6144; 7a70ef67a000-7a70f0000000: Rss 4136, AnonHuge 4096; 7a70eb800000-7a70ebc00000: Rss 4096, AnonHuge 4096; 7a70e8000000-7a70e8400000: Rss 4096, AnonHuge 4096; 7a70da800000-7a70dac00000: Rss 4096, AnonHuge 4096; 7a70d1800000-7a70d1c00000: Rss 4096, AnonHuge 4096; 7a70c8c00000-7a70c9000000: Rss 4096, AnonHuge 4096; 7a70c0400000-7a70c0800000: Rss 4096, AnonHuge 4096 |
| always | wild | mi | 425984 | 430912 | 36 | 0 | 5bb4f800000-5bb8f800000: Rss 425984, AnonHuge 425984; 790af8228000-790af83c5000: Rss 1652, AnonHuge 0; 790af7efc000-790af7fc0000: Rss 784, AnonHuge 0; 567cef0c3000-567cef147000: Rss 528, AnonHuge 0; 790af8494000-790af8515000: Rss 516, AnonHuge 0; 567cef08b000-567cef0c3000: Rss 212, AnonHuge 0; 790af85a7000-790af85d5000: Rss 184, AnonHuge 0; 790af83c5000-790af8413000: Rss 184, AnonHuge 0 |
| always | phase | sefer | 307200 | 324620 | 463 | 0 | 77bf7687a000-77bf77200000: Rss 4348, AnonHuge 4096; 77bf75c00000-77bf76000000: Rss 4096, AnonHuge 4096; 77bf75400000-77bf75800000: Rss 4096, AnonHuge 4096; 77bf74c00000-77bf75000000: Rss 4096, AnonHuge 4096; 77bf74400000-77bf74800000: Rss 4096, AnonHuge 4096; 77bf73800000-77bf73c00000: Rss 4096, AnonHuge 4096; 77bf73000000-77bf73400000: Rss 4096, AnonHuge 4096; 77bf72800000-77bf72c00000: Rss 4096, AnonHuge 4096 |
| always | phase | sefer_thp2 | 1036288 | 1042816 | 128 | 0 | 7d8417000000-7d8428c00000: Rss 71680, AnonHuge 71680; 7d843b800000-7d844cc00000: Rss 69632, AnonHuge 69632; 7d8492000000-7d84a0400000: Rss 57344, AnonHuge 57344; 7d84c2800000-7d84cfc00000: Rss 53248, AnonHuge 53248; 7d84b8000000-7d84c2400000: Rss 40960, AnonHuge 40960; 7d8487800000-7d8491c00000: Rss 40960, AnonHuge 40960; 7d847d000000-7d8487400000: Rss 40960, AnonHuge 40960; 7d844d000000-7d8456c00000: Rss 38912, AnonHuge 38912 |
| always | phase | sefer_thp4 | 307200 | 324636 | 463 | 0 | 75c1d827a000-75c1d8c00000: Rss 4348, AnonHuge 4096; 75c1d7800000-75c1d7c00000: Rss 4096, AnonHuge 4096; 75c1d7000000-75c1d7400000: Rss 4096, AnonHuge 4096; 75c1d6800000-75c1d6c00000: Rss 4096, AnonHuge 4096; 75c1d6000000-75c1d6400000: Rss 4096, AnonHuge 4096; 75c1d5400000-75c1d5800000: Rss 4096, AnonHuge 4096; 75c1d4c00000-75c1d5000000: Rss 4096, AnonHuge 4096; 75c1d4400000-75c1d4800000: Rss 4096, AnonHuge 4096 |
| always | phase | mi | 555008 | 559920 | 36 | 0 | 5cb70000000-5cbb0000000: Rss 555008, AnonHuge 555008; 77d674a28000-77d674bc5000: Rss 1652, AnonHuge 0; 77d6746fc000-77d6747c0000: Rss 784, AnonHuge 0; 5caee0d06000-5caee0d8a000: Rss 528, AnonHuge 0; 77d674cb6000-77d674d37000: Rss 516, AnonHuge 0; 5caee0cce000-5caee0d06000: Rss 192, AnonHuge 0; 77d674dc9000-77d674df7000: Rss 184, AnonHuge 0; 77d674bc5000-77d674c13000: Rss 184, AnonHuge 0 |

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

