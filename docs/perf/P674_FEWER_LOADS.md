# P674 — fewer dependent loads: `wild` is 2.4 % faster on Windows and 2.7 % on Linux

**Verdict: GO by the registered rule** (`P674_FEWER_LOADS_PREREG.md`, task #590), for
`production-fast`. Numbers, commits and machines: `P674_WINDOWS_DIGEST.md` and
`P674_LINUX_DIGEST.md` (generated); raw records: `p674/`.

`head/base` time, pooled over 6 Windows and 4 Linux machines, 12 link orders each:

| scenario | Windows | Linux |
|---|---|---|
| `wild` | 0.9760 [0.9591; 0.9932] | 0.9728 [0.9628; 0.9828] |
| `phase` | 0.9918 [0.9830; 1.0006] | 0.9771 [0.9657; 0.9886] |
| `grow64` | 0.9834 [0.9602; 1.0071] | 0.9781 [0.9679; 0.9883] |

`grow1k`, `growmix`, `regrow` and `large`: no point above 1.0031 and no lower bound above
1.000 on either system. Peak memory is the same.

**Against mimalloc** (`head/mi`, `wild`, Windows): 1.0455 [1.0196; 1.0721], before 1.0712
[1.0450; 1.0980]. By processor: EPYC 9V45 1.0300 (3 machines), Xeon 8573C 1.0451 (2), EPYC
7763 1.0943 (1 machine, no interval over machines). Whether the 7763 stays below the 1.10 of
the goal needs a series with more of them.

- The three changes were measured together; the share of each is unknown. The slot in the
  thread block exists on Windows x86-64 only, so the Linux gain comes from the other two.
- `grow64` on the EPYC 9V45, which the 128-slot magazine had made 2.9 % slower on Windows
  (P668, 6 machines), gains 2.0 % here (0.9799 [0.9545; 1.0059], 3 machines).
- Not measured: `production` (the magazine layout changes there too: P679), several threads.
- Entry point: direct `GlobalAlloc` calls on a static `SeferAlloc`.
