All figures are derived by `p318_summary.mjs` from the committed per-run records; times are medians in ns, gaps are `sefer - mi` per 32-step chain (paired per repetition, mean over nine).

Host table:

| run | CI run | host | cold gap sefer-mi (ns) | warm gap (ns) | a-c: 143 first touches (ns) | a-c per touch (ns) | b-c: one huge-page first touch (ns) | a-c / cold gap | rule outcome |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| run1 | 47692743365 | AMD EPYC 7763 64-Core Processor | 112 121 | 105 866 | 231 923 | 1 622 | 52 849 | 2.07 | AMD: MET (a-c >= 0.7 x gap = 78 484) |
| run2 | 47693326019 | AMD EPYC 9V74 80-Core Processor | 183 890 | 155 199 | 228 814 | 1 600 | 73 230 | 1.24 | AMD: MET (a-c >= 0.7 x gap = 128 723) |
| run3 | 47693330691 | INTEL(R) XEON(R) PLATINUM 8573C | -47 785 | -110 404 | 202 858 | 1 419 | 95 158 | n/a (gap below 0) | Intel: NOT met (b-c > a-c) |
| run4 | 47693336499 | AMD EPYC 9V45 96-Core Processor | 53 668 | 44 977 | 162 717 | 1 138 | 83 587 | 3.03 | AMD: MET (a-c >= 0.7 x gap = 37 568) |

Chain time of the two arms in the same job (x1.25 chain, 32 steps, median of 9 launches, ns per chain):

| run | host | sefer cold | mi cold | sefer warm | mi warm | a-c as share of the sefer cold chain | calc: sefer cold chain with one huge-page first touch instead of the 143 small ones (cold - a-c + b-c) | calc ratio to mi cold |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| run1 | AMD EPYC 7763 64-Core Processor | 269 001 | 156 361 | 266 055 | 156 932 | 0.86 | 89 927 | 0.58 |
| run2 | AMD EPYC 9V74 80-Core Processor | 291 167 | 128 834 | 277 768 | 130 376 | 0.79 | 135 583 | 1.05 |
| run3 | INTEL(R) XEON(R) PLATINUM 8573C | 246 185 | 288 804 | 212 315 | 307 077 | 0.82 | 138 485 | 0.48 |
| run4 | AMD EPYC 9V45 96-Core Processor | 181 795 | 113 622 | 162 867 | 133 342 | 0.90 | 102 665 | 0.90 |

Probe cells, median full timed cycle (ns) and minor faults (median), nine repetitions each:

| run | small143 ns / faults | huge1 ns / faults | resident143 ns / faults | resident_huge1 ns / faults |
|---|---|---|---|---|
| run1 | 233 014 / 145 | 52 939 / 3 | 1 091 / 2 | 90 / 2 |
| run2 | 229 946 / 145 | 73 330 / 3 | 1 132 / 2 | 100 / 2 |
| run3 | 203 160 / 145 | 95 300 / 3 | 302 / 2 | 142 / 2 |
| run4 | 163 708 / 145 | 83 687 / 3 | 991 / 2 | 100 / 2 |
