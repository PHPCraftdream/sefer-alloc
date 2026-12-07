# P316 THP min-cost — g1_wild_judge paired ratios (sefer / sefer_thp2 / sefer_thp4 / mi)

Derived only from the raw gzip JSONL + machine.txt of the P316 slot
(docs/perf/p316/p316_driver.py, 320 posix_spawn/wait4 launches =
2 sysfs modes x 5 scenarios x 8 reps x 4 arms, seed=1 scale=1, ONE
binary; slot_pos is global across both mode invocations; each mode block
below is reported per its ACTUAL active sysfs mode).
Ratio > 1 means the numerator is slower (ns_per_op).

Host: runnervm5g69j, Commit: `7d045cafa51878090d157002182a53a17576b769`, Compiler: rustc 1.100.1 (20ddd0171 2026-11-25), CPU: Intel(R) Xeon(R) Platinum 8370C CPU @ 2.80GHz,
binary sha256 `6632af8e5edfc794d973610f5aa68a036426bb74ba9bb4f55f893eb229b3fdcc`.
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

| madvise | wild | sefer_thp2/sefer | 1.027394 | [0.978282; 1.078972] |
| madvise | wild | sefer_thp4/sefer | 0.998260 | [0.981081; 1.015740] |
| madvise | wild | sefer_thp2/mi | 1.107824 | [1.081204; 1.135099] |
| madvise | wild | sefer_thp4/mi | 1.076409 | [1.037832; 1.116421] |
| madvise | phase | sefer_thp2/sefer | 0.990455 | [0.973914; 1.007277] |
| madvise | phase | sefer_thp4/sefer | 1.002703 | [0.990260; 1.015303] |
| madvise | phase | sefer_thp2/mi | 1.041735 | [1.033222; 1.050318] |
| madvise | phase | sefer_thp4/mi | 1.054617 | [1.041082; 1.068328] |
| madvise | large | sefer_thp2/sefer | 1.197035 | [1.179612; 1.214716] |
| madvise | large | sefer_thp4/sefer | 1.123237 | [1.105427; 1.141334] |
| madvise | large | sefer_thp2/mi | 0.710626 | [0.699858; 0.721561] |
| madvise | large | sefer_thp4/mi | 0.666816 | [0.658493; 0.675244] |
| madvise | grow64 | sefer_thp2/sefer | 0.993792 | [0.966114; 1.022262] |
| madvise | grow64 | sefer_thp4/sefer | 0.982350 | [0.962918; 1.002174] |
| madvise | grow64 | sefer_thp2/mi | 1.217611 | [1.193199; 1.242523] |
| madvise | grow64 | sefer_thp4/mi | 1.203593 | [1.189767; 1.217580] |
| madvise | growmix | sefer_thp2/sefer | 0.990844 | [0.975989; 1.005926] |
| madvise | growmix | sefer_thp4/sefer | 0.993811 | [0.980137; 1.007676] |
| madvise | growmix | sefer_thp2/mi | 1.102468 | [1.080044; 1.125357] |
| madvise | growmix | sefer_thp4/mi | 1.105769 | [1.084955; 1.126981] |
| always | wild | sefer_thp2/sefer | 1.611630 | [1.536915; 1.689976] |
| always | wild | sefer_thp4/sefer | 1.007121 | [0.986743; 1.027920] |
| always | wild | sefer_thp2/mi | 1.725176 | [1.689168; 1.761952] |
| always | wild | sefer_thp4/mi | 1.078077 | [1.041779; 1.115640] |
| always | phase | sefer_thp2/sefer | 1.301438 | [1.273943; 1.329526] |
| always | phase | sefer_thp4/sefer | 1.002891 | [0.992554; 1.013335] |
| always | phase | sefer_thp2/mi | 1.361128 | [1.344092; 1.378380] |
| always | phase | sefer_thp4/mi | 1.048888 | [1.034165; 1.063821] |
| always | large | sefer_thp2/sefer | 1.531310 | [1.509061; 1.553887] |
| always | large | sefer_thp4/sefer | 1.177616 | [1.152723; 1.203047] |
| always | large | sefer_thp2/mi | 1.197910 | [1.176090; 1.220135] |
| always | large | sefer_thp4/mi | 0.921223 | [0.895520; 0.947664] |
| always | grow64 | sefer_thp2/sefer | 1.005948 | [0.995041; 1.016974] |
| always | grow64 | sefer_thp4/sefer | 0.998341 | [0.986215; 1.010616] |
| always | grow64 | sefer_thp2/mi | 1.268114 | [1.250638; 1.285835] |
| always | grow64 | sefer_thp4/mi | 1.258525 | [1.242260; 1.275002] |
| always | growmix | sefer_thp2/sefer | 1.001749 | [0.996982; 1.006539] |
| always | growmix | sefer_thp4/sefer | 0.999146 | [0.992666; 1.005668] |
| always | growmix | sefer_thp2/mi | 1.097489 | [1.085906; 1.109197] |
| always | growmix | sefer_thp4/mi | 1.094638 | [1.086704; 1.102629] |

Medians across the 8 runs per (mode, scenario, arm): ns_per_op,
peak RSS, end RSS, AnonHugePages peak and end (bytes; end_rss and
anon_huge_* as reported by the binary from smaps_rollup).

| mode | scenario | arm | ns_per_op | peak_rss | end_rss | anon_huge_peak | anon_huge_end |
|---|---|---|---:|---:|---:|---:|---:|
| madvise | wild | sefer | 23.099500 | 124876800.000000 | 103038976.000000 | 92274688.000000 | 92274688.000000 |
| madvise | wild | sefer_thp2 | 23.936500 | 192389120.000000 | 123385856.000000 | 163577856.000000 | 113246208.000000 |
| madvise | wild | sefer_thp4 | 23.318000 | 124850176.000000 | 103065600.000000 | 92274688.000000 | 92274688.000000 |
| madvise | wild | mi | 21.812000 | 441186304.000000 | 440446976.000000 | 436207616.000000 | 436207616.000000 |
| madvise | phase | sefer | 17.692000 | 329064448.000000 | 325769216.000000 | 310378496.000000 | 310378496.000000 |
| madvise | phase | sefer_thp2 | 17.628000 | 329132032.000000 | 325763072.000000 | 310378496.000000 | 310378496.000000 |
| madvise | phase | sefer_thp4 | 17.837000 | 329052160.000000 | 325763072.000000 | 310378496.000000 | 310378496.000000 |
| madvise | phase | mi | 17.009500 | 573282304.000000 | 572590080.000000 | 568328192.000000 | 568328192.000000 |
| madvise | large | sefer | 9471.109000 | 553383936.000000 | 157460480.000000 | 534773760.000000 | 148897792.000000 |
| madvise | large | sefer_thp2 | 11354.219000 | 713744384.000000 | 206770176.000000 | 698351616.000000 | 199229440.000000 |
| madvise | large | sefer_thp4 | 10680.034500 | 657211392.000000 | 188635136.000000 | 639631360.000000 | 180355072.000000 |
| madvise | large | mi | 16004.828000 | 1287821312.000000 | 1287821312.000000 | 1283457024.000000 | 1283457024.000000 |
| madvise | grow64 | sefer | 19.834500 | 1367150592.000000 | 214892544.000000 | 1220542464.000000 | 201326592.000000 |
| madvise | grow64 | sefer_thp2 | 19.780000 | 1367130112.000000 | 214888448.000000 | 1220542464.000000 | 201326592.000000 |
| madvise | grow64 | sefer_thp4 | 19.673000 | 1367117824.000000 | 214880256.000000 | 1220542464.000000 | 201326592.000000 |
| madvise | grow64 | mi | 16.306000 | 1218217984.000000 | 1084213248.000000 | 1080033280.000000 | 1080033280.000000 |
| madvise | growmix | sefer | 117.851500 | 1368272896.000000 | 1344989184.000000 | 1331691520.000000 | 1331691520.000000 |
| madvise | growmix | sefer_thp2 | 117.341000 | 1368231936.000000 | 1344978944.000000 | 1331691520.000000 | 1331691520.000000 |
| madvise | growmix | sefer_thp4 | 117.389000 | 1368254464.000000 | 1344991232.000000 | 1331691520.000000 | 1331691520.000000 |
| madvise | growmix | mi | 106.355500 | 1218852864.000000 | 1195569152.000000 | 1191182336.000000 | 1191182336.000000 |
| always | wild | sefer | 22.617000 | 129312768.000000 | 107573248.000000 | 96468992.000000 | 96468992.000000 |
| always | wild | sefer_thp2 | 37.234500 | 1180852224.000000 | 349677568.000000 | 1159725056.000000 | 343932928.000000 |
| always | wild | sefer_thp4 | 22.892500 | 138944512.000000 | 107579392.000000 | 106954752.000000 | 96468992.000000 |
| always | wild | mi | 21.672000 | 441145344.000000 | 440432640.000000 | 436207616.000000 | 436207616.000000 |
| always | phase | sefer | 17.559500 | 331603968.000000 | 328288256.000000 | 314572800.000000 | 314572800.000000 |
| always | phase | sefer_thp2 | 22.779500 | 1065549824.000000 | 857262080.000000 | 1059061760.000000 | 851443712.000000 |
| always | phase | sefer_thp4 | 17.582000 | 331585536.000000 | 328282112.000000 | 314572800.000000 | 314572800.000000 |
| always | phase | mi | 16.815500 | 573296640.000000 | 572575744.000000 | 568328192.000000 | 568328192.000000 |
| always | large | sefer | 12763.096500 | 768006144.000000 | 217096192.000000 | 750780416.000000 | 207618048.000000 |
| always | large | sefer_thp2 | 19676.601000 | 1322328064.000000 | 399636480.000000 | 1317011456.000000 | 394264576.000000 |
| always | large | sefer_thp4 | 15037.116000 | 950233088.000000 | 268744704.000000 | 935329792.000000 | 260046848.000000 |
| always | large | mi | 16281.919000 | 1287827456.000000 | 1287827456.000000 | 1283457024.000000 | 1283457024.000000 |
| always | grow64 | sefer | 19.492000 | 1368819712.000000 | 216207360.000000 | 1356857344.000000 | 205520896.000000 |
| always | grow64 | sefer_thp2 | 19.682500 | 1368786944.000000 | 216236032.000000 | 1356857344.000000 | 205520896.000000 |
| always | grow64 | sefer_thp4 | 19.554500 | 1368803328.000000 | 216225792.000000 | 1356857344.000000 | 205520896.000000 |
| always | grow64 | mi | 15.414000 | 1218295808.000000 | 1084231680.000000 | 1212153856.000000 | 1080033280.000000 |
| always | growmix | sefer | 116.186000 | 1371475968.000000 | 1346480128.000000 | 1358954496.000000 | 1335885824.000000 |
| always | growmix | sefer_thp2 | 116.431000 | 1371473920.000000 | 1346490368.000000 | 1358954496.000000 | 1335885824.000000 |
| always | growmix | sefer_thp4 | 115.817000 | 1371467776.000000 | 1346476032.000000 | 1358954496.000000 | 1335885824.000000 |
| always | growmix | mi | 105.628000 | 1220139008.000000 | 1195567104.000000 | 1197473792.000000 | 1191182336.000000 |

Peak RSS THP/base table: ratio of medians (sefer_thp2/sefer,
sefer_thp4/sefer) per (mode, scenario).

| mode | scenario | pair | peak RSS median ratio |
|---|---|---|---:|
| madvise | wild | sefer_thp2/sefer | 1.540631 |
| madvise | wild | sefer_thp4/sefer | 0.999787 |
| madvise | phase | sefer_thp2/sefer | 1.000205 |
| madvise | phase | sefer_thp4/sefer | 0.999963 |
| madvise | large | sefer_thp2/sefer | 1.289782 |
| madvise | large | sefer_thp4/sefer | 1.187623 |
| madvise | grow64 | sefer_thp2/sefer | 0.999985 |
| madvise | grow64 | sefer_thp4/sefer | 0.999976 |
| madvise | growmix | sefer_thp2/sefer | 0.999970 |
| madvise | growmix | sefer_thp4/sefer | 0.999987 |
| always | wild | sefer_thp2/sefer | 9.131753 |
| always | wild | sefer_thp4/sefer | 1.074484 |
| always | phase | sefer_thp2/sefer | 3.213320 |
| always | phase | sefer_thp4/sefer | 0.999944 |
| always | large | sefer_thp2/sefer | 1.721768 |
| always | large | sefer_thp4/sefer | 1.237273 |
| always | grow64 | sefer_thp2/sefer | 0.999976 |
| always | grow64 | sefer_thp4/sefer | 0.999988 |
| always | growmix | sefer_thp2/sefer | 0.999999 |
| always | growmix | sefer_thp4/sefer | 0.999994 |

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
| madvise | wild | sefer | 90112 | 115684 | 336 | 0 | 7ca88a000000-7ca88a400000: Rss 4096, AnonHuge 4096; 7ca886800000-7ca886c00000: Rss 4096, AnonHuge 4096; 7ca879000000-7ca879400000: Rss 4096, AnonHuge 4096; 7ca870000000-7ca870400000: Rss 4096, AnonHuge 4096; 7ca867400000-7ca867800000: Rss 4096, AnonHuge 4096; 7ca85ec00000-7ca85f000000: Rss 4096, AnonHuge 4096; 7ca856c00000-7ca857000000: Rss 4096, AnonHuge 4096; 7ca849c00000-7ca84a000000: Rss 4096, AnonHuge 4096 |
| madvise | wild | sefer_thp2 | 159744 | 182528 | 152 | 0 | 7d8b08800000-7d8b08c00000: Rss 4096, AnonHuge 4096; 7d8b05000000-7d8b05400000: Rss 4096, AnonHuge 4096; 7d8af7800000-7d8af7c00000: Rss 4096, AnonHuge 4096; 7d8aee800000-7d8aeec00000: Rss 4096, AnonHuge 4096; 7d8ae5c00000-7d8ae6000000: Rss 4096, AnonHuge 4096; 7d8add400000-7d8add800000: Rss 4096, AnonHuge 4096; 7d8ad5400000-7d8ad5800000: Rss 4096, AnonHuge 4096; 7d8ac8400000-7d8ac8800000: Rss 4096, AnonHuge 4096 |
| madvise | wild | sefer_thp4 | 90112 | 115652 | 336 | 0 | 71ac0e800000-71ac0ec00000: Rss 4096, AnonHuge 4096; 71ac0b000000-71ac0b400000: Rss 4096, AnonHuge 4096; 71abfd800000-71abfdc00000: Rss 4096, AnonHuge 4096; 71abf4800000-71abf4c00000: Rss 4096, AnonHuge 4096; 71abebc00000-71abec000000: Rss 4096, AnonHuge 4096; 71abe3400000-71abe3800000: Rss 4096, AnonHuge 4096; 71abdb400000-71abdb800000: Rss 4096, AnonHuge 4096; 71abce400000-71abce800000: Rss 4096, AnonHuge 4096 |
| madvise | wild | mi | 425984 | 430888 | 37 | 0 | 4835f400000-4839f400000: Rss 425984, AnonHuge 425984; 714328228000-7143283c5000: Rss 1652, AnonHuge 0; 714327efc000-714327fc0000: Rss 784, AnonHuge 0; 55b019a9d000-55b019b21000: Rss 528, AnonHuge 0; 714328459000-7143284da000: Rss 516, AnonHuge 0; 71432856c000-71432859a000: Rss 184, AnonHuge 0; 7143283c5000-714328413000: Rss 184, AnonHuge 0; 55b019a65000-55b019a9d000: Rss 172, AnonHuge 0 |
| madvise | phase | sefer | 303104 | 322136 | 463 | 0 | 731f94c00000-731f95000000: Rss 4096, AnonHuge 4096; 731f94400000-731f94800000: Rss 4096, AnonHuge 4096; 731f93c00000-731f94000000: Rss 4096, AnonHuge 4096; 731f93400000-731f93800000: Rss 4096, AnonHuge 4096; 731f92800000-731f92c00000: Rss 4096, AnonHuge 4096; 731f92000000-731f92400000: Rss 4096, AnonHuge 4096; 731f91800000-731f91c00000: Rss 4096, AnonHuge 4096; 731f91000000-731f91400000: Rss 4096, AnonHuge 4096 |
| madvise | phase | sefer_thp2 | 303104 | 321684 | 192 | 0 | 78f4bbc00000-78f4bc000000: Rss 4096, AnonHuge 4096; 78f4bb400000-78f4bb800000: Rss 4096, AnonHuge 4096; 78f4bac00000-78f4bb000000: Rss 4096, AnonHuge 4096; 78f4ba400000-78f4ba800000: Rss 4096, AnonHuge 4096; 78f4b9800000-78f4b9c00000: Rss 4096, AnonHuge 4096; 78f4b9000000-78f4b9400000: Rss 4096, AnonHuge 4096; 78f4b8800000-78f4b8c00000: Rss 4096, AnonHuge 4096; 78f4b8000000-78f4b8400000: Rss 4096, AnonHuge 4096 |
| madvise | phase | sefer_thp4 | 303104 | 322108 | 463 | 0 | 7bb417c00000-7bb418000000: Rss 4096, AnonHuge 4096; 7bb417400000-7bb417800000: Rss 4096, AnonHuge 4096; 7bb416c00000-7bb417000000: Rss 4096, AnonHuge 4096; 7bb416400000-7bb416800000: Rss 4096, AnonHuge 4096; 7bb415800000-7bb415c00000: Rss 4096, AnonHuge 4096; 7bb415000000-7bb415400000: Rss 4096, AnonHuge 4096; 7bb414800000-7bb414c00000: Rss 4096, AnonHuge 4096; 7bb414000000-7bb414400000: Rss 4096, AnonHuge 4096 |
| madvise | phase | mi | 555008 | 559960 | 36 | 0 | 4dff7400000-4e037400000: Rss 555008, AnonHuge 555008; 7e70a1228000-7e70a13c5000: Rss 1652, AnonHuge 0; 7e70a0efc000-7e70a0fc0000: Rss 784, AnonHuge 0; 5c82ecf1d000-5c82ecfa1000: Rss 528, AnonHuge 0; 7e70a1441000-7e70a14c2000: Rss 516, AnonHuge 0; 7e70a1554000-7e70a1582000: Rss 184, AnonHuge 0; 7e70a13c5000-7e70a1413000: Rss 184, AnonHuge 0; 5c82ecee5000-5c82ecf1d000: Rss 172, AnonHuge 0 |
| always | wild | sefer | 94208 | 120116 | 336 | 0 | 78a1ba67a000-78a1bb000000: Rss 4136, AnonHuge 4096; 78a1b6800000-78a1b6c00000: Rss 4096, AnonHuge 4096; 78a1b3000000-78a1b3400000: Rss 4096, AnonHuge 4096; 78a1a5800000-78a1a5c00000: Rss 4096, AnonHuge 4096; 78a19c800000-78a19cc00000: Rss 4096, AnonHuge 4096; 78a193c00000-78a194000000: Rss 4096, AnonHuge 4096; 78a18b400000-78a18b800000: Rss 4096, AnonHuge 4096; 78a183400000-78a183800000: Rss 4096, AnonHuge 4096 |
| always | wild | sefer_thp2 | 1132544 | 1138964 | 152 | 0 | 74c130800000-74c139000000: Rss 65536, AnonHuge 65536; 74c160e00000-74c169400000: Rss 61440, AnonHuge 61440; 74c0dea00000-74c0e5000000: Rss 47104, AnonHuge 47104; 74c0fea00000-74c104800000: Rss 40960, AnonHuge 40960; 74c112000000-74c116800000: Rss 36864, AnonHuge 36864; 74c11f400000-74c123800000: Rss 30720, AnonHuge 30720; 74c156600000-74c15ac00000: Rss 28672, AnonHuge 28672; 74c16d000000-74c170c00000: Rss 26624, AnonHuge 26624 |
| always | wild | sefer_thp4 | 104448 | 130296 | 336 | 0 | 778f41800000-778f42800000: Rss 6144, AnonHuge 6144; 778fd8c7a000-778fd9600000: Rss 4136, AnonHuge 4096; 778fd4c00000-778fd5000000: Rss 4096, AnonHuge 4096; 778fd1400000-778fd1800000: Rss 4096, AnonHuge 4096; 778fc3c00000-778fc4000000: Rss 4096, AnonHuge 4096; 778fbac00000-778fbb000000: Rss 4096, AnonHuge 4096; 778fb2000000-778fb2400000: Rss 4096, AnonHuge 4096; 778fa9800000-778fa9c00000: Rss 4096, AnonHuge 4096 |
| always | wild | mi | 425984 | 430916 | 35 | 0 | 485e9000000-48629000000: Rss 425984, AnonHuge 425984; 76218ec28000-76218edc5000: Rss 1652, AnonHuge 0; 76218eeb6000-76218ef7c000: Rss 792, AnonHuge 0; 5ad00391a000-5ad00399e000: Rss 528, AnonHuge 0; 76218ef8e000-76218f00f000: Rss 516, AnonHuge 0; 76218f0a1000-76218f0cf000: Rss 184, AnonHuge 0; 76218edc5000-76218ee13000: Rss 184, AnonHuge 0; 5ad0038e2000-5ad00391a000: Rss 184, AnonHuge 0 |
| always | phase | sefer | 309248 | 326620 | 463 | 0 | 756e2b07a000-756e2ba00000: Rss 4348, AnonHuge 4096; 756e2a400000-756e2a800000: Rss 4096, AnonHuge 4096; 756e29c00000-756e2a000000: Rss 4096, AnonHuge 4096; 756e29400000-756e29800000: Rss 4096, AnonHuge 4096; 756e28c00000-756e29000000: Rss 4096, AnonHuge 4096; 756e28000000-756e28400000: Rss 4096, AnonHuge 4096; 756e27800000-756e27c00000: Rss 4096, AnonHuge 4096; 756e27000000-756e27400000: Rss 4096, AnonHuge 4096 |
| always | phase | sefer_thp2 | 1036288 | 1042800 | 128 | 0 | 727114400000-727126000000: Rss 71680, AnonHuge 71680; 727138c00000-72714a000000: Rss 69632, AnonHuge 69632; 72718f400000-72719d800000: Rss 57344, AnonHuge 57344; 7271bfc00000-7271cd000000: Rss 53248, AnonHuge 53248; 7271b5400000-7271bf800000: Rss 40960, AnonHuge 40960; 727184c00000-72718f000000: Rss 40960, AnonHuge 40960; 72717a400000-727184800000: Rss 40960, AnonHuge 40960; 72714a400000-727154000000: Rss 38912, AnonHuge 38912 |
| always | phase | sefer_thp4 | 307200 | 324684 | 463 | 0 | 744a11a7a000-744a12400000: Rss 4348, AnonHuge 4096; 744a11000000-744a11400000: Rss 4096, AnonHuge 4096; 744a10800000-744a10c00000: Rss 4096, AnonHuge 4096; 744a10000000-744a10400000: Rss 4096, AnonHuge 4096; 744a0f800000-744a0fc00000: Rss 4096, AnonHuge 4096; 744a0ec00000-744a0f000000: Rss 4096, AnonHuge 4096; 744a0e400000-744a0e800000: Rss 4096, AnonHuge 4096; 744a0dc00000-744a0e000000: Rss 4096, AnonHuge 4096 |
| always | phase | mi | 555008 | 559988 | 35 | 0 | 377c8000000-37808000000: Rss 555008, AnonHuge 555008; 7c4b3d028000-7c4b3d1c5000: Rss 1652, AnonHuge 0; 7c4b3d295000-7c4b3d35b000: Rss 792, AnonHuge 0; 584731280000-584731304000: Rss 528, AnonHuge 0; 7c4b3d36d000-7c4b3d3ee000: Rss 516, AnonHuge 0; 584731248000-584731280000: Rss 224, AnonHuge 0; 7c4b3d480000-7c4b3d4ae000: Rss 184, AnonHuge 0; 7c4b3d1c5000-7c4b3d213000: Rss 184, AnonHuge 0 |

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

