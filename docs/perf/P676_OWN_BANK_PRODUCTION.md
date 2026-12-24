# P676 — `free-lane-own-bank` in `production`: `wild` is 11 % faster on Linux and 9 % on Windows

**Verdict: GO by the registered rule** (`P676_OWN_BANK_PRODUCTION_PREREG.md`, task #623): the
feature joins `production`. Numbers, commits and machines: `P676_LINUX_DIGEST.md` and
`P676_WINDOWS_DIGEST.md` (generated); raw records: `p676/`.

The same commit on both sides, `production` against `production free-lane-own-bank`, time
pooled over 4 machines per system, 12 link orders each:

| scenario | Linux | Windows |
|---|---|---|
| `wild` | 0.8883 [0.8556; 0.9222] | 0.9101 [0.9043; 0.9159] |
| `growmix` | 0.9036 [0.8829; 0.9248] | 0.9678 [0.9417; 0.9947] |
| `regrow` | 0.9743 [0.9682; 0.9805] | 0.9918 [0.9867; 0.9971] |
| `phase` | 0.9868 [0.9838; 0.9898] | 0.9838 [0.9792; 0.9883] |
| `grow64` | 0.9920 [0.9818; 1.0023] | 0.9918 [0.9823; 1.0013] |
| `grow1k` | 0.9958 [0.9825; 1.0093] | 1.0039 [1.0000; 1.0078] |
| `large` | 1.0019 [0.9941; 1.0097] | 0.9938 [0.9653; 1.0232] |

Peak memory is the same in every scenario.

- The Windows digest prints UNDECIDED: the tool's general rule compares the upper *bound* of
  each scenario with 1.015, and `large` has 1.0232. The rule registered for this series
  compares the *points*, and the largest is 1.0039; it was written before the data and decides.
- `production` with the feature against mimalloc, `wild`: 1.1457 [1.0886; 1.2057] on Linux and
  1.1513 [1.1161; 1.1877] on Windows (before: 1.2897 and 1.2651). It is still slower;
  `production-fast` is the bundle meant for that goal (`P681_WILD_WINDOWS.md`).
- The first dispatches (runs 51595514405 and 51595522361) were cancelled before a job
  measured anything, to free the machines for CI; they hold no data.
- Instruction counts (`IAI_BASELINE.md`, `P676_IAI_summary.csv`): `recycle_alloc_free_256x16b`
  -3.18 %; three benches rise, the most `seg_cycle_decommit_256k`, +13.81 % without LTO. They free
  256 KiB blocks over several segments or publish from another thread; not examined further.
- Not measured: several threads, macOS, ARM.
- Entry point: direct `GlobalAlloc` calls on a static `SeferAlloc`.
