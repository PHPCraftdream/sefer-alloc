# P692: time of the Large regions on 64-bit Windows, second trial

Task #637. Rules: `P692_WINDOWS_REGION_TIME_2_PREREG.md`. Fork runs 51760286759 (part A, 20
machines) and 51760289901 (part B, 10 machines), head tag `measured/p692`.

**Result by the registered rules: does not land as it is.** Rules 1 to 4 pass in every cell. Rule 6,
the longest single `dealloc` of the final frees, fails in five of the eight cells, and rule 5 allows one.
The bound of 1000 us is not moved after the fact.

| rule | what | result |
|---|---|---|
| 1 | four heaps, wall time against mimalloc | 0.9646 [0.9362; 0.9939]; EPYC 7763 1.0001 [0.9916; 1.0087], 9V45 0.9772 [0.9408; 1.0149], 9V74 0.9716 [0.9550; 0.9886]; the code before: 1.0896 [1.0583; 1.1218] |
| 2 | `one256`, `one1024` against the base | 0.8536 [0.8494; 0.8578], 0.9802 [0.9679; 0.9926] |
| 3 | usual scenarios against the base | `large_dense` 0.9502; `large`, `wild`, `phase`, `vecgrow` 0.9960 to 1.0059 |
| 4 | peak resident memory against the base | 0.7658 to 0.8666 in the cells of A, 0.8234 in `large_dense`, others 1.0000 to 1.0002 |
| 6 | longest `dealloc`, us, limit 1000 | passes: `four256t0` 52.5, `one256` 25.5, `one1024` 945.5; fails: `four256t4` 1557, `t8` 1663.5, `t12` 1665.5, `t16` 1503.5, `four256warm` 1038 |

**About rule 6.** The base does not meet this limit in the same five cells either (1538 to 1761.5 us), so the
change does not make the longest call clearly worse; mimalloc is at 1 us. The cells whose final frees return little
or nothing stay at 25 to 53 us. One free returns at most 16 MiB (`PURGE_SLICE_BYTES`), so the likely cause, not
separately measured, is the time of one such decommit with four threads at work.

**Next:** a third trial with its own preregistration changes one number, the Windows slice, from 16 to 8 MiB,
and repeats part A with the same limits. Expected, not measured: about half the longest call. To watch: the peak
memory, because the frees catch up more slowly.

Tables: `P692_WINDOWS_REGION_TIME_2_DIGEST.md`; raw: `p692/cells/`, `p692/windows/`.
