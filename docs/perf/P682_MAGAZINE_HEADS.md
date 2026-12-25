# P682 — the top block of every magazine in one array: 5.8 % on the EPYC 7763, not adopted as built

**Verdict: dropped by the registered rule** (`P682_MAGAZINE_HEADS_PREREG.md`, tasks #590, #634). It is
neither STOP (the point of `wild` on the EPYC 7763 is below 0.985) nor PASS (`grow64` over all
processors has a point above 1.010 and a lower bound above 1.000). Numbers, commits and
machines: `P682_WINDOWS_DIGEST.md` (generated); raw records: `p682/`; the measured code is tag
`measured/p682-ml`.

`production-fast` on both sides, time `head/base`, two runs of 10 Windows machines, all valid:

| processor | machines | `wild` | `phase` | `grow64` |
|---|---|---|---|---|
| all | 20 | 0.9915 [0.9749; 1.0084] | 0.9854 [0.9675; 1.0036] | **1.0211 [1.0110; 1.0313]** |
| EPYC 7763 | 6 | **0.9421 [0.9341; 0.9501]** | 0.9308 [0.9279; 0.9338] | 1.0044 [0.9967; 1.0122] |
| EPYC 9V74 | 4 | 0.9994 [0.9918; 1.0070] | 0.9984 [0.9882; 1.0086] | 1.0212 [1.0115; 1.0309] |
| EPYC 9V45 | 6 | 1.0188 [1.0070; 1.0308] | 1.0138 [1.0067; 1.0210] | 1.0296 [1.0230; 1.0362] |
| Xeon 8573C | 3 | 1.0225 [1.0085; 1.0367] | 1.0153 [1.0108; 1.0198] | 1.0121 [1.0037; 1.0205] |
| Xeon 6973P-C | 1 | 1.0111 | 1.0146 | 1.1009 |

- Against mimalloc, `wild` on the EPYC 7763: 1.0426 [1.0338; 1.0514], the base 1.1067 [1.1025;
  1.1108]. With this change every judged processor would be inside 1.10.
- The change is two changes: the array of top blocks and the prefetch of the last line. They were
  measured together, so which one gains on the 7763 and which one costs elsewhere is unknown.
  Each needs a series of its own with its own rule.
- Peak memory is the same. The disassembly of the head build shows the returned pointer loaded
  once, from the new array.
- Entry point: direct `GlobalAlloc` calls on a static `SeferAlloc`; one thread.
