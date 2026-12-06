Probe cells, time ratio Sefer / mimalloc, geometric mean [95% CI] (below 1: Sefer faster):

| probe cell | run1 (AMD EPYC 9V45 96-Core Processor) | run2 (AMD EPYC 7763 64-Core Processor) | run3 (AMD EPYC 9V45 96-Core Processor) |
|---|---:|---:|---:|
| z1m-warm | 1.041 [1.027; 1.055] | 1.253 [1.233; 1.274] | 0.898 [0.881; 0.916] |
| z1m-fresh | 1.175 [1.120; 1.232] | 1.348 [1.333; 1.362] | 1.025 [0.942; 1.114] |
| realloc-x2-4mib-copied | 1.293 [1.261; 1.325] | 1.325 [1.243; 1.412] | 1.390 [1.329; 1.454] |
| realloc-x1p25-1mib-copied | 1.562 [1.407; 1.734] | 1.652 [1.450; 1.881] | 1.772 [1.487; 2.113] |
| realloc-x2-4mib-copied-warm | 2.481 [2.380; 2.588] | 2.255 [2.205; 2.306] | 2.606 [2.273; 2.988] |
| realloc-x1p25-1mib-copied-warm | 1.459 [1.408; 1.511] | 1.553 [1.463; 1.650] | 1.462 [1.369; 1.561] |

Realloc gate on the same host, time ratio Sefer / mimalloc per chain:

| gate cell | run1 (AMD EPYC 9V45 96-Core Processor) | run2 (AMD EPYC 7763 64-Core Processor) | run3 (AMD EPYC 9V45 96-Core Processor) |
|---|---:|---:|---:|
| geometric_x2_4mib / copied | 4.862 [4.493; 5.262] | 4.331 [3.725; 5.037] | 5.150 [4.613; 5.750] |
| geometric_x2_4mib / untouched | 0.612 [0.518; 0.724] | 0.507 [0.403; 0.639] | 0.565 [0.492; 0.649] |
| geometric_x2_1mib / copied | 0.168 [0.150; 0.190] | 0.178 [0.154; 0.206] | 0.215 [0.149; 0.310] |
| geometric_x2_1mib / untouched | 0.138 [0.119; 0.159] | 0.158 [0.141; 0.177] | 0.130 [0.117; 0.145] |
| geometric_x1p5_1mib / copied | 2.012 [1.645; 2.461] | 1.988 [1.803; 2.192] | 2.350 [2.073; 2.665] |
| geometric_x1p5_1mib / untouched | 0.129 [0.106; 0.157] | 0.164 [0.144; 0.186] | 0.170 [0.147; 0.198] |
| geometric_x1p25_1mib / copied | 4.412 [3.734; 5.214] | 4.467 [3.794; 5.261] | 4.933 [4.256; 5.718] |
| geometric_x1p25_1mib / untouched | 0.266 [0.205; 0.344] | 0.377 [0.336; 0.424] | 0.254 [0.188; 0.342] |
| shrink_grow_osc / copied | 1.617 [1.214; 2.154] | 1.464 [1.357; 1.580] | 1.569 [1.423; 1.731] |
| shrink_grow_osc / untouched | 1.354 [1.264; 1.450] | 1.372 [1.176; 1.599] | 1.380 [1.212; 1.570] |
| neighbour_pressure / copied | 0.045 [0.039; 0.053] | 0.026 [0.022; 0.032] | 0.046 [0.042; 0.051] |
| neighbour_pressure / untouched | 0.001 [0.001; 0.001] | 0.000 [0.000; 0.001] | 0.001 [0.001; 0.001] |

Cross-check, paired gate/probe ratio of the x2 4 MiB copied chain (probe warm cell), geometric mean [95% CI]:

| quantity | run1 (AMD EPYC 9V45 96-Core Processor) | run2 (AMD EPYC 7763 64-Core Processor) | run3 (AMD EPYC 9V45 96-Core Processor) |
|---|---:|---:|---:|
| gate / probe-warm, x2 4 MiB copied | 1.959 [1.825; 2.103] | 1.921 [1.651; 2.235] | 1.976 [1.676; 2.330] |

Timed-phase minor faults and `AnonHugePages` at the end of the phase (KiB), Sefer / mimalloc:

| cell, phase, quantity | run1 (AMD EPYC 9V45 96-Core Processor) | run2 (AMD EPYC 7763 64-Core Processor) | run3 (AMD EPYC 9V45 96-Core Processor) |
|---|---:|---:|---:|
| z1m-warm, setup, minor faults | 327 / 38 | 327 / 38 | 327 / 38 |
| z1m-warm, setup, AnonHugePages end | 0 / 71680 | 0 / 71680 | 0 / 71680 |
| z1m-warm, timed, minor faults | 16129 / 25 | 16130 / 25 | 16130 / 25 |
| z1m-warm, timed, AnonHugePages end | 0 / 98304 | 0 / 98304 | 0 / 98304 |
| z1m-fresh, timed, minor faults | 33783 / 74 | 33782 / 74 | 33782 / 74 |
| z1m-fresh, timed, AnonHugePages end | 0 / 143360 | 0 / 143360 | 0 / 143360 |
| realloc-x2-4mib-copied-warm, timed, minor faults | 999 / 3 | 999 / 3 | 999 / 3 |
| realloc-x2-4mib-copied-warm, timed, AnonHugePages end | 0 / 18432 | 0 / 18432 | 0 / 18432 |
