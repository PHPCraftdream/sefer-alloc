# P631: levers on top of `production-fast` (measurement-only)

Tasks #576, #580. `bench`: no runtime code, default or feature of the shipped crates changed. Both stages decided **nothing** by their frozen rules. No speedup is claimed for shipped code and nothing here is a G1 verdict. Written by `docs/perf/p631/p631_report.py`; data and commands in `docs/perf/p631/README.md`, all ratios in `docs/perf/P631_PRODUCTION_FAST_LEVERS_RESULTS_summary.csv`.

## 1. What was measured

- Entry point: the `GlobalAlloc` methods of a static `SeferAlloc` called by `examples/g1_wild_judge`, not an installed `#[global_allocator]`. That is the layer the G1 goal is judged at.
- Seven single-threaded scenarios on GitHub-hosted Linux x86_64, rustc 1.100.1 (20ddd0171 2026-11-25); base of the throwaway builds: main `c4ef09314`.
- Every arm is a build with the levers as Cargo features; `mi` is mimalloc run from the `production` binary. A ratio is time per operation of the first arm over the second; below 1 is faster.

| Arm | Build |
|---|---|
| `p` | `production` |
| `f` | `production-fast` |
| `fs` | `f` + `s`: no grouped free-list links for a contiguous flush run |
| `fsq` / `q` | `fs` + `q`: prefetch one line of the next block instead of two |
| `fsx` | `fs` + no issue prefetch |
| `pn`, `fsqn` | `p`, `fsq` + probe `n`: every class tile-coded (single thread only) |
| `qr` | `q` + `r`: a carve run records its class once per 4 KiB (single thread only) |
| `qm` | `q` + `m`: all 248 Large-cache extension slots at once, small pool 256 (the pool size is set by the judge) |
| `qz` | `q` + `z`: populate both ends of a realloc copy of 64 KiB or more |
| `q2` | `q` + the last line of the next block, from a per-class offset |
| `qc` | `q` + `carve-first` |
| `all` | `q` + `r` + `m` + `z` |

## 2. Stage 1: NO DECISION

Run 51145960456 (fork `<fork>`), commit `d255cd3f9`, tag `archive/p631-levers2-stage1`. 12 time hosts: EPYC 7763 4, EPYC 9V74 2, EPYC 9V45 3, Intel 3. 12 link orders, 3 rounds.

**Frozen rule 1 answers: NO DECISION: ctl/f out of [0.99, 1.01]: Intel phase 1.0111.** The two arms `ctl` and `f` are the same binaries; on the Intel pool `phase` their ratio is 1.0111, outside [0.99, 1.01]. No lever is taken or closed by stage 1.

Time of the first arm over the second, geometric mean over hosts and link orders with the 95 % interval. Descriptive only.

| Ratio | What it compares | Scenario | AMD pool | Intel pool |
|---|---|---|---|---|
| `ctl/f` | same binaries twice (noise) | `grow64` | 0.9998 [0.9967; 1.0030] | 1.0014 [0.9985; 1.0044] |
| `ctl/f` | same binaries twice (noise) | `wild` | 0.9975 [0.9926; 1.0025] | 1.0079 [0.9933; 1.0227] |
| `ctl/f` | same binaries twice (noise) | `phase` | 0.9973 [0.9898; 1.0048] | 1.0111 [0.9788; 1.0444] |
| `fs/f` | lever `s` | `grow64` | 0.9826 [0.9775; 0.9877] | 0.9904 [0.9871; 0.9938] |
| `fs/f` | lever `s` | `wild` | 0.9952 [0.9903; 1.0000] | 1.0055 [1.0007; 1.0103] |
| `fs/f` | lever `s` | `phase` | 0.9932 [0.9874; 0.9991] | 0.9940 [0.9781; 1.0103] |
| `fsq/fs` | lever `q` | `grow64` | 0.9830 [0.9780; 0.9880] | 0.9853 [0.9790; 0.9917] |
| `fsq/fs` | lever `q` | `wild` | 0.9952 [0.9904; 1.0001] | 0.9602 [0.9554; 0.9650] |
| `fsq/fs` | lever `q` | `phase` | 0.9962 [0.9904; 1.0019] | 0.9562 [0.9496; 0.9629] |
| `fsx/fs` | no issue prefetch | `grow64` | 0.9931 [0.9878; 0.9984] | 1.0454 [1.0400; 1.0508] |
| `fsx/fs` | no issue prefetch | `wild` | 1.0131 [1.0061; 1.0202] | 0.9524 [0.9475; 0.9573] |
| `fsx/fs` | no issue prefetch | `phase` | 1.0045 [0.9976; 1.0113] | 0.9527 [0.9470; 0.9584] |
| `pn/p` | probe `n` on `production` | `grow64` | 1.0051 [1.0010; 1.0093] | 0.9493 [0.9446; 0.9539] |
| `pn/p` | probe `n` on `production` | `wild` | 0.9955 [0.9913; 0.9997] | 0.9993 [0.9894; 1.0094] |
| `pn/p` | probe `n` on `production` | `phase` | 1.0027 [0.9979; 1.0075] | 0.9974 [0.9929; 1.0019] |
| `fsqn/fsq` | probe `n` on `fsq` | `grow64` | 0.9997 [0.9954; 1.0039] | 0.9610 [0.9543; 0.9678] |
| `fsqn/fsq` | probe `n` on `fsq` | `wild` | 0.9970 [0.9934; 1.0006] | 0.9982 [0.9940; 1.0023] |
| `fsqn/fsq` | probe `n` on `fsq` | `phase` | 0.9941 [0.9883; 0.9999] | 0.9987 [0.9930; 1.0044] |

- **The base of stage 2, `fs` = `production-fast` with lever `s`, was chosen after seeing these numbers.** No rule of stage 1 chose it.
- **The probe `n` (arm `pn`) was a bad upper bound.** It was meant to show what is gained if the per-block class record costs nothing. It made every class tile-coded, so the refill still wrote one class entry per block; in the Callgrind run of `grow64` it executed 4210005249 instructions against 4137593211 of `production`. It says nothing about the value of removing that record. Stage 2 lever `r` writes it once per 4 KiB.
- Activation job: 17 of 17 checks passed.

## 3. Stage 2: NO DECISION

Run 51163442026 (fork `<fork>`), commit `0cfbba990`, tag `archive/p631-levers2-stage2`. 30 time jobs, 12 link orders, 5 rounds, 4620 launches per complete host.

| CPU class | complete hosts | required |
|---|---|---|
| Xeon 6975P-C | 3 | - |
| EPYC 7763 | 11 | 3 |
| EPYC 9V45 | 4 | 4 |
| EPYC 9V74 | 9 | 4 |
| other Intel | 2 | 3 |

The Intel minimum counts Intel other than 6975P-C (INTEL(R) XEON(R) PLATINUM 8573C; Intel(R) Xeon(R) 6973P-C); by the frozen rules 6975P-C is a class of its own.

**Frozen rule 1 answers: NO DECISION: hosts Intel=2 (need 3).** Job `time (17)` (AMD EPYC 9V45 96-Core Processor) was cancelled after 120 minutes by the 120 minute limit with 2681 of 4620 records; it is excluded as incomplete.

## 4. Activation evidence of stage 2

The `sim` job runs shipping binaries under Callgrind and disassembly, and diagnostic builds; no timing. 20 of 21 checks passed. The job is therefore red.

| Check | Result | Observed |
|---|---|---|
| grow64 q: leaf promotion runs | PASS | 262144 calls |
| grow64 qr: leaf promotion does not run | PASS | 0 calls |
| grow64 all: leaf promotion does not run | PASS | 0 calls |
| grow64 qr: refill without promotion is at least 1 instruction per block below q | PASS | q 176345111, qr 129419363, 16777216 blocks, 2.80 per block |
| wild q: at least 100 evictions under pressure | PASS | 227 |
| wild qm: at most 20 evictions under pressure | PASS | 17 |
| wild all: at most 20 evictions under pressure | FAIL | 21 |
| wild q: populate calls absent | PASS | 0 |
| wild qz: populate calls present | PASS | 13 |
| wild all: populate calls present | PASS | 13 |
| grow64 q2: 0.5 to 3.5 instructions per issue above q | PASS | 3.00 |
| prefetchw sites: q below fs | PASS | fs=19 q=11 qr=11 qm=11 qz=11 q2=19 qc=18 all=11 |
| prefetchw sites: q2 above q | PASS | fs=19 q=11 qr=11 qm=11 qz=11 q2=19 qc=18 all=11 |
| qm: pool cap 256, ceiling 256, no config conflict | PASS | cap, ceiling, conflicts = (256, 256, 0) |
| qc grow64: carve-first serves blocks | PASS | resolved True, blocks 16760832, conflicts 0 |
| qc growmix: carve-first serves blocks | PASS | resolved True, blocks 1452675, conflicts 0 |
| qc regrow: carve-first serves blocks | PASS | resolved True, blocks 733013, conflicts 0 |
| qc wild: carve-first serves blocks | PASS | resolved True, blocks 9595, conflicts 0 |
| qc phase: carve-first serves blocks | PASS | resolved True, blocks 65637, conflicts 0 |

**The failed check.** Arm `all` had 21 evictions under pressure in `wild`, the frozen limit is 20; without lever `m` (arm `q`) there were 227. The limit was chosen by eye before the data. The check asks whether lever `m` acted in the arm: it did (206 of the 227 evictions of `q` are gone, 21 remain), and arm `qm`, which carries the same lever alone, passed with 17. The timing data is used all the same. This is a judgement made after the data: the frozen rules do not say what a failed check does to the timing data. It does not change the conclusion of stage 2, which is NO DECISION for lack of Intel hosts whatever this check says.

## 5. POST HOC: the same rules with the Intel minimum lowered to the hosts present

**Not a decision.** It is what the frozen script answers when only the required number of Intel hosts is changed from 3 to 2, after the data was seen. Nothing else is changed.

| Arm | What the rules of stage 2 would answer |
|---|---|
| `q` | TAKE |
| `qr` | TAKE |
| `qm` | TAKE |
| `qz` | CLOSE |
| `q2` | does not replace `q` |
| `qc` | not considered |
| `all` | IMPLEMENT the taken levers, then a new P627-type series |

The ratios those answers rest on (minimum of the five rounds per link order):

| Ratio | Scenario | Hosts | Ratio and 95 % interval |
|---|---|---|---|
| `q/fs` | `grow64` | EPYC 9V45 | 0.9846 [0.9764; 0.9929] |
| `q/fs` | `wild` | EPYC 9V45 | 0.9660 [0.9604; 0.9717] |
| `q/fs` | `phase` | EPYC 9V45 | 0.9638 [0.9592; 0.9683] |
| `qr/q` | `grow64` | EPYC 9V45 | 0.9645 [0.9580; 0.9710] |
| `qm/q` | `grow64` | AMD pool | 0.9746 [0.9723; 0.9769] |
| `qm/q` | `wild` | EPYC 9V74 | 0.9801 [0.9774; 0.9828] |
| `qz/q` | `wild` | EPYC 9V74 | 0.9982 [0.9956; 1.0007] |

Cells above 1.10 against mimalloc per arm (upper bound of the 95 % interval, mean of all rounds; 5 classes x 7 scenarios):

| Arm | cells above 1.10 | which | largest upper bound |
|---|---|---|---|
| `p` | 12 of 35 | EPYC 7763 `wild` 1.240, EPYC 7763 `growmix` 1.109, EPYC 7763 `phase` 1.130, EPYC 9V45 `wild` 1.269, EPYC 9V45 `growmix` 1.212, EPYC 9V45 `phase` 1.104, EPYC 9V45 `regrow` 1.191, EPYC 9V45 `grow64` 1.134, EPYC 9V74 `wild` 1.289, EPYC 9V74 `growmix` 1.116, EPYC 9V74 `phase` 1.143, EPYC 9V74 `regrow` 1.136 | 1.289 (EPYC 9V74 `wild`) |
| `fs` | 2 of 35 | EPYC 9V45 `grow64` 1.150, EPYC 9V74 `wild` 1.108 | 1.150 (EPYC 9V45 `grow64`) |
| `q` | 2 of 35 | EPYC 9V45 `grow64` 1.133, EPYC 9V74 `wild` 1.111 | 1.133 (EPYC 9V45 `grow64`) |
| `qr` | 1 of 35 | EPYC 9V74 `wild` 1.110 | 1.110 (EPYC 9V74 `wild`) |
| `qm` | 0 of 35 | - | 1.091 (EPYC 9V45 `grow64`) |
| `qz` | 2 of 35 | EPYC 9V45 `grow64` 1.123, EPYC 9V74 `wild` 1.107 | 1.123 (EPYC 9V45 `grow64`) |
| `q2` | 2 of 35 | EPYC 9V45 `grow64` 1.129, EPYC 9V74 `wild` 1.107 | 1.129 (EPYC 9V45 `grow64`) |
| `qc` | 3 of 35 | EPYC 7763 `wild` 1.115, EPYC 9V45 `grow64` 1.124, EPYC 9V74 `wild` 1.135 | 1.135 (EPYC 9V74 `wild`) |
| `all` | 0 of 35 | - | 1.079 (EPYC 9V74 `wild`) |

`all` and also `qm` alone have no cell above 1.10. `all` contains `qr`, which is **not implementable as measured**: its class records do not name block starts, so it is wrong for a free from another thread. No arm is rejected by the slow-mode rule.

## 6. Memory of lever `m`: it keeps memory after the peak

Each entry is the range over the 5 CPU classes of the median of the class. All values are absolute.

End RSS of the process, MiB:

| Scenario | `p` | `q` | `qm` | `mi` |
|---|---|---|---|---|
| `wild` | 94.4..94.6 | 96.6..96.7 | 115.6..115.8 | 420.1 |
| `growmix` | 1204.7..1204.8 | 1198.7..1198.8 | 1198.7..1198.8 | 1140.3 |
| `phase` | 292.9..293.0 | 292.8..293.0 | 294.2..294.4 | 546.1..546.2 |
| `regrow` | 193.8..193.9 | 206.0..206.2 | 602.4..602.5 | 574.2 |
| `grow64` | 207.8 | 207.8 | 1109.9 | 1034.1 |
| `grow1k` | 141.5 | 141.5 | 1043.6 | 1034.1 |
| `large` | 148.3..148.4 | 148.3..148.4 | 556.4..556.5 | 1228.2..1228.3 |

Peak RSS, MiB:

| Scenario | `p` | `q` | `qm` | `mi` |
|---|---|---|---|---|
| `wild` | 115.3..115.4 | 117.4..117.5 | 117.6..117.8 | 420.8 |
| `growmix` | 1226.9..1227.0 | 1220.8..1220.9 | 1220.8..1220.9 | 1162.4..1162.5 |
| `phase` | 296.2..296.3 | 296.1..296.2 | 298.4..298.5 | 546.8..546.9 |
| `regrow` | 623.0..623.1 | 617.0..617.1 | 617.0..617.1 | 588.7..588.8 |
| `grow64` | 1237.8 | 1237.8 | 1237.8 | 1161.9..1162.0 |
| `grow1k` | 1051.5 | 1051.5 | 1051.5..1051.6 | 1041.9..1042.0 |
| `large` | 525.8..526.0 | 525.9..526.0 | 556.4..556.5 | 1228.2..1228.3 |

Process CPU time (user + kernel), ms:

| Scenario | `p` | `q` | `qm` | `mi` |
|---|---|---|---|---|
| `wild` | 140..230 | 120..200 | 120..200 | 90..160 |
| `growmix` | 195..280 | 170..270 | 165..275 | 165..270 |
| `phase` | 415..700 | 380..660 | 385..670 | 365..610 |
| `regrow` | 140..175 | 115..150 | 110..145 | 115..170 |
| `grow64` | 295..515 | 295..480 | 285..470 | 260..470 |
| `grow1k` | 70..170 | 70..170 | 60..165 | 70..185 |
| `large` | 50..80 | 50..80 | 40..70 | 50..140 |

End RSS of `qm`, medians over the classes:

| Scenario | `qm` - `q` | `qm` - `mi` | `qm` / `mi` |
|---|---|---|---|
| `wild` | +19.1 | -304.5 | 0.275 |
| `growmix` | +0.0 | +58.4 | 1.051 |
| `phase` | +1.4 | -251.9 | 0.539 |
| `regrow` | +396.4 | +28.2 | 1.049 |
| `grow64` | +902.1 | +75.8 | 1.073 |
| `grow1k` | +902.1 | +9.5 | 1.009 |
| `large` | +408.1 | -671.8 | 0.453 |

(Second and third column: differences in MiB. Fourth: `qm` end RSS over `mi` end RSS.) The frozen memory rule looks at peak RSS only and reports no violation for any arm; it does not see this cost. The difference `qm` - `q` is memory the process still holds after the peak. By the owner's decision a speedup with a memory cost does not go into `production`.

## 7. Not covered

- Multi-threaded loads, frees from another thread (`qr` and `n` are wrong there), Windows, macOS, ARM, hosts other than GitHub-hosted runners.
- Stage 2 has two Intel hosts outside 6975P-C; the classes drawn are not under our control.
- Implementation of any lever is not part of this report. The levers in the builds are throwaway code; a real implementation needs its own series.
