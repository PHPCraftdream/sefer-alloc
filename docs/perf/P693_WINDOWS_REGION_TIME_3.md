# P693: time of the Large regions on 64-bit Windows, third trial (NO-GO)

Task #637, card 174. Rules: `P693_WINDOWS_REGION_TIME_3_PREREG.md`. Fork runs 51971146134 (part A,
20 machines) and 51971156884 (part B, 10 machines), head `9c1d94e002af231a477462c3faa307dde1ca2311`
(tag `measured/p693`), base `87601c3bc6a0b8fda75a7dca13eedbbc42e623e5`.

**Result by the registered rules: does not land; card 174 NO-GO.** Rule 6, the longest single
`dealloc` of the final frees, fails in two of the eight cells of part A. The preregistration fixed
this outcome before any run and allows no fourth slice size.

| rule | what | result |
|---|---|---|
| 1 | four heaps, wall time against mimalloc | 0.9221 [0.8839; 0.9619]; EPYC 7763 0.9696 [0.9588; 0.9804], 9V45 0.9881 [0.9712; 1.0053], 9V74 0.9494 [0.9243; 0.9752]; the base: 1.0622 [1.0200; 1.1061] |
| 2 | `one256`, `one1024` against the base | 0.8533 [0.8491; 0.8574], 0.9821 [0.9707; 0.9937] |
| 3 | usual scenarios against the base | `large_dense` 0.9285 [0.9117; 0.9455], `wild` 1.0039 [1.0005; 1.0072] |
| 4 | peak resident memory against the base | 0.7659 to 0.8666 in the cells of part A, 0.8234 in `large_dense`, 1.0000 in `wild` |
| 6 | longest `dealloc`, us, limit 1000 | passes: `four256t0` 66, `four256t4` 821, `four256t16` 895, `one256` 28, `one1024` 553.5, `four256warm` 561.5; fails: `four256t8` 1077, `four256t12` 1131 |

**About rule 6.** The base takes 1.9 to 2.0 ms in the four-thread cells, so the change roughly halves
the longest call and still misses the absolute limit; mimalloc is at 1 to 2 us. A smaller slice is
excluded by the preregistration.

**What this leaves open.** Without the change, `large_dense` in four threads stays at 1.14 of
mimalloc's time on EPYC 7763 (rule 1, base column). Another trial needs a different mechanism that
does not return pages inside `free`, with its own preregistration.

`large`, `phase` and `vecgrow` were not repeated for this head. Tables:
`P693_WINDOWS_REGION_TIME_3_DIGEST.md`, `P693_WINDOWS_REGION_TIME_3_summary.csv`; raw: `p693/cells/`,
`p693/windows/`.
