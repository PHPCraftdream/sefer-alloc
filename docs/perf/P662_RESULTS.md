# P662 results: `deep-magazine` speeds up `wild` and `phase`, and is not adopted by one bound

Measurement, 2026-12-23, task #590. Preregistration `docs/perf/P662_DEEP_MAGAZINE_PREREG.md`; generated tables
`docs/perf/P662_WINDOWS_DIGEST.md`, `docs/perf/P662_LINUX_DIGEST.md`; raw records `docs/perf/p662/`. Entry point
`sefer_default`; both sides at `273f8a858e8d8e1951fb86692843702a609f3c32`, base `production-fast`, head the same plus
`deep-magazine`. Windows: runs 51403963805 and 51415450352, twelve hosts. Linux: run 51403988054, six hosts.

| head/base, pooled [95 % CI] | Windows | Linux |
|---|---|---|
| `wild` | **0.9778** [0.9751; 0.9806] | **0.9723** [0.9686; 0.9760] |
| `phase` | **0.9838** [0.9795; 0.9882] | **0.9760** [0.9724; 0.9796] |
| `grow64` | 1.0005 [0.9852; 1.0160] | 0.9975 [0.9865; 1.0087] |
| `grow1k` | 0.9963 [0.9857; 1.0071] | 1.0028 [1.0008; 1.0048] |
| `growmix` | 1.0028 [0.9989; 1.0068] | 0.9993 [0.9943; 1.0043] |
| `regrow` | 1.0030 [0.9975; 1.0085] | 1.0003 [0.9937; 1.0069] |
| `large` | 1.0012 [0.9956; 1.0069] | 1.0029 [0.9971; 1.0087] |

- **Verdict by the preregistered rule: Linux GO, Windows undecided after the second and last run, so not adopted.**
  The one bound missed is `grow64` on Windows: 1.0160 against 1.015, with the point at 1.0005. The first run alone was
  undecided by the same scenario (1.0171).
- No memory breach. Peak commit on Windows is 1.6 MiB higher.
- **Activation as registered:** 49,644 magazine exchanges in `wild` against 129,397 (at most 55,000 asked for).
- **Against mimalloc on Windows** `wild` goes from 1.0968 [1.0761; 1.1178] to 1.0725 [1.0528; 1.0925]: 1.115 on EPYC 7763,
  1.070 on EPYC 9V45, 1.085 on EPYC 9V74 (one host), 1.033 on the Intel hosts. The bound of 1.10 is met over all
  hosts, not on EPYC 7763.
- **Not covered:** the measured build wrote the whole magazine when it created a heap. The tree now leaves the empty
  slots unwritten; the allocation and free paths are unchanged, but this form has no measurement of its own.

## Owner decision, 2026-12-24

The 128-slot magazine is adopted in spite of the one missed bound and gets no flag of its own: it is part of
`small-lane-batch`, and so of `production-fast`. The name `deep-magazine` in this report is the former flag.
