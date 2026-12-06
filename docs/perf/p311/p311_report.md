# P311 zeroed/aligned judge — paired ratios (Sefer / mi)

Derived only from the raw JSONL + machine identity of workflow
`.github/workflows/g1-leafpool-paired.yml` (measurement slot). One release
`--features production` binary; both arms are runtime arguments of the SAME
binary (single sha256 — no differing arm binary hashes). Ratio > 1 means
Sefer slower (ns/op per alloc/free pair).
HEAD `86d231a54d1d6f2dc0c624b1a2746dd88378cc8a`, rustc `rustc 1.100.1 (20ddd0171 2026-11-25)`, CPU: model name	: AMD EPYC 9V74 80-Core Processor, OS: Linux runnervm5g69j 7.0.0-1020-azure #21-Ubuntu SMP PREEMPT Tue Oct 27 22:34:38 UTC 2026 x86_64 GNU/Linux, THP madvise (recorded).
9 repetitions, 4 launches per (cell, rep): odd reps sefer,mi,mi,sefer;
even reps mi,sefer,sefer,mi. Paired per-rep log ratios of arm means;
geometric mean with 95% two-sided Student-t interval (df 8, t=2.306).
Peak RSS is the wait4 ru_maxrss of the child; it includes the resident set of the launching driver as a floor shared by both arms, so compare the arms within a row only.

| cell | ns/op Sefer | ns/op mi | ratio Sefer/mi gm [95% CI] | peak RSS median Sefer/mi (KiB) |
|---|---:|---:|---:|---:|
| z16/warm | 11.995 | 14.845 | 0.813 [0.750; 0.882] | 21548 / 21548 |
| z16/fresh | 12.967 | 14.003 | 0.937 [0.840; 1.045] | 21548 / 21548 |
| z256/warm | 10.799 | 13.669 | 0.803 [0.689; 0.937] | 21548 / 21548 |
| z256/fresh | 12.378 | 12.535 | 0.992 [0.891; 1.104] | 21548 / 21548 |
| z4096/warm | 44.297 | 66.188 | 0.673 [0.614; 0.737] | 21548 / 21548 |
| z4096/fresh | 52.207 | 83.423 | 0.632 [0.565; 0.706] | 21548 / 21548 |
| z1048576/warm | 25585.087 | 29801.791 | 0.859 [0.831; 0.888] | 68534 / 144496 |
| z1048576/fresh | 38674.141 | 33941.968 | 1.139 [1.111; 1.169] | 134294 / 146548 |
| a64x64/warm | 9.547 | 10.585 | 0.903 [0.769; 1.061] | 21548 / 21548 |
| a64x64/fresh | 11.107 | 10.041 | 1.108 [0.983; 1.248] | 21548 / 21548 |
| a4096x64/warm | 10.456 | 27.349 | 0.380 [0.352; 0.412] | 21548 / 21548 |
| a4096x64/fresh | 17.908 | 54.941 | 0.328 [0.293; 0.367] | 21548 / 21548 |
| a4096x4096/warm | 9.998 | 31.256 | 0.324 [0.287; 0.365] | 21548 / 21548 |
| a4096x4096/fresh | 17.829 | 54.866 | 0.330 [0.284; 0.383] | 21548 / 21548 |

Per-launch wait4 medians over the 18 launches of a cell (9 repetitions x 2 launches per arm); minor faults and CPU of the whole child process, including the validation pass and the setup outside the timed region.

| cell | user CPU s Sefer / mi | system CPU s Sefer / mi | minor faults Sefer / mi |
|---|---:|---:|---:|
| z16/warm | 0.0078 / 0.0088 | 0.0010 / 0.0010 | 124 / 102.5 |
| z16/fresh | 0.0085 / 0.0083 | 0.0010 / 0.0010 | 123.5 / 103 |
| z256/warm | 0.0074 / 0.0084 | 0.0009 / 0.0010 | 133 / 103 |
| z256/fresh | 0.0083 / 0.0081 | 0.0010 / 0.0010 | 132 / 103 |
| z4096/warm | 0.0074 / 0.0100 | 0.0010 / 0.0010 | 248 / 102 |
| z4096/fresh | 0.0088 / 0.0131 | 0.0010 / 0.0010 | 248 / 101.5 |
| z1048576/warm | 0.1348 / 0.1560 | 0.0345 / 0.0070 | 21056 / 171 |
| z1048576/fresh | 0.1553 / 0.1755 | 0.0630 / 0.0075 | 37632 / 172 |
| a64x64/warm | 0.0061 / 0.0063 | 0.0010 / 0.0010 | 124.5 / 104 |
| a64x64/fresh | 0.0076 / 0.0063 | 0.0005 / 0.0010 | 124 / 103 |
| a4096x64/warm | 0.0019 / 0.0047 | 0.0012 / 0.0010 | 247 / 104 |
| a4096x64/fresh | 0.0030 / 0.0086 | 0.0010 / 0.0010 | 248 / 102.5 |
| a4096x4096/warm | 0.0019 / 0.0048 | 0.0009 / 0.0011 | 247 / 104 |
| a4096x4096/fresh | 0.0031 / 0.0083 | 0.0010 / 0.0010 | 247 / 103 |
