# P668 results: the whole `production-fast` misses the goal against mimalloc in `wild` only

Measurement, 2026-12-24, task #594. Preregistration `docs/perf/P668_PREREG.md`. Generated tables:
`docs/perf/P668_GOAL.md` (the goal, per CPU class, and memory), `docs/perf/P668_LINUX_DIGEST.md`,
`docs/perf/P668_WINDOWS_DIGEST.md`, `docs/perf/P668_RESULTS_summary.csv`; raw records `docs/perf/p668/`. Entry point
`sefer_default`: direct `GlobalAlloc` calls on a named static, not an installed `#[global_allocator]`. Head `production-fast` at `11db90d837e7ec9d7f246f7725592ca70cc215ca`, base
`production-fast` at `0071b5d29119a7f970aeb8cf0f1e05f08d071785`. Linux runs 51520451974, 51520459159, 51520466454; Windows
runs 51520474308, 51520481459, 51520488460; thirty valid hosts per system, none void.

**Verdict by the preregistered rule: NOT MET on both systems.** Every failing cell is `wild`:

| system | cell | head/mi [95 % CI], bound 1.10 |
|---|---|---|
| Linux | EPYC 9V74, 8 hosts | 1.0824 [1.0602; 1.1051] |
| Windows | all 30 hosts | 1.0941 [1.0824; 1.1060] |
| Windows | EPYC 7763, 12 hosts | 1.1285 [1.1227; 1.1343] |
| Windows | EPYC 9V74, 5 hosts | 1.0917 [1.0803; 1.1033] |

Only on EPYC 7763 under Windows is the point itself above the bound. Of the 32 judged cells of CPU class and scenario per
system, 31 pass on Linux and 30 on Windows. No memory breach on any host.

| pooled over 30 hosts | Linux head/mi | Windows head/mi | Linux head/base | Windows head/base |
|---|---|---|---|---|
| `grow64` | 1.0021 [0.9821; 1.0226] | 0.8286 [0.8212; 0.8361] | 1.0005 [0.9940; 1.0070] | 0.9939 [0.9854; 1.0026] |
| `grow1k` | 0.8964 [0.8846; 0.9083] | 0.5598 [0.5415; 0.5788] | 1.0021 [0.9991; 1.0050] | 0.9980 [0.9941; 1.0019] |
| `growmix` | 0.9976 [0.9876; 1.0078] | 0.5193 [0.5137; 0.5249] | 1.0037 [1.0023; 1.0051] | 1.0048 [1.0022; 1.0073] |
| `regrow` | 0.8773 [0.8632; 0.8916] | 0.5536 [0.5492; 0.5580] | 1.0020 [0.9989; 1.0051] | 0.9962 [0.9929; 0.9996] |
| `large` | 0.5943 [0.5762; 0.6130] | 0.8495 [0.8414; 0.8576] | 1.0022 [1.0005; 1.0040] | 0.9379 [0.9329; 0.9430] |
| `wild` | 1.0068 [0.9697; 1.0453] | **1.0941 [1.0824; 1.1060]** | 0.9783 [0.9752; 0.9814] | 0.9849 [0.9822; 0.9875] |
| `phase` | 1.0164 [1.0002; 1.0329] | 0.9959 [0.9848; 1.0071] | 0.9799 [0.9774; 0.9824] | 0.9896 [0.9878; 0.9914] |
| `large_dense` | 1.0110 [1.0044; 1.0176] | 0.7924 [0.7739; 0.8113] | 0.8705 [0.8634; 0.8776] | 0.6673 [0.6530; 0.6819] |

- **Dense Large blocks** pass in every judged class on both systems: level with mimalloc on Linux (about 1 % slower), a
  fifth faster on Windows. Before the decision the same bundle was at 1.1614 and 1.1874.
- **What the new parts cost:** `growmix` is 0.4 % to 0.5 % slower on both systems and `large` 0.2 % on Linux. The doubling
  `realloc` chain on cold memory, about 8 % slower on Windows (P652), was not in this series.
- **One CPU class got slower in one scenario:** `grow64` on EPYC 9V45 is 1.0281 [1.0193; 1.0370] of the base on Linux (7 hosts)
  and 1.0293 [1.0159; 1.0428] on Windows (6 hosts); the pool hides it because other classes got faster. P662 has the same
  number for the 128-slot magazine alone (1.0252 [1.0164; 1.0340], 5 Windows hosts). Against mimalloc the cell passes.
  Added after publication, found by the audit of 2026-12-24.
- **Memory:** peak commit of `wild` on Windows falls from 1214 to 433 MiB, mimalloc 428. The rule, however, compares
  peak resident memory (the working set on Windows), not commit: there the largest ratio is `phase` on Windows, 1.149 of
  mimalloc, 31 MiB above it and so inside the rule.
- **Activation as registered:** seven regions in `large_dense` on Linux, 214 Large reservations with 64 KiB pages on Windows,
  none of either in `wild` and `phase`; 49,644 magazine exchanges in `wild` (below 55,000).
- **Against the expectation written before the data:** `wild` on EPYC 7763 was expected to fail on both systems. On Linux
  it passes, 1.0628 [1.0568; 1.0689]; on Windows it fails as expected, 1.1285 against 1.115 in P662.
- **Post hoc:** the Windows pool depends on which hosts GitHub gives. Twelve of the thirty were EPYC 7763, the slowest
  class, against three of twelve in P662, where the pool was 1.0725.
- **Not covered:** other operation sequences than seed 1, mimalloc v2 (the arm is v3 of `mimalloc` 0.1.52), multi-threaded loads, ARM, macOS, and Intel Xeon 6973P-C and 6975P-C, which had two hosts each.

No further runs, as registered. P667 (`docs/perf/P667_WILD_PROFILE.md`) found no known change that brings `wild` on EPYC
7763 to 1.10. The cell `wild` on EPYC 9V74 on Linux is the one the owner accepted as a recorded exception on 2026-12-23
(1.108 in P638). The Windows cells have no owner decision yet.
