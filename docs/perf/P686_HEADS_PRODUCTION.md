# P686 — the array of top blocks stays out of `production`

**Verdict: not adopted for `production` by the registered rule** (`P686_HEADS_PRODUCTION_PREREG.md`,
tasks #590, #634): the upper bound of `wild` is above 1.000 on both systems, and `grow64` on Linux
has a point above 1.010. If the owner accepts the array (`P685_HEADS_PRICE.md`), it is compiled
only with `small-lane-batch`, that is in `production-fast`. Numbers, commits and machines:
`P686_LINUX_DIGEST.md`, `P686_WINDOWS_DIGEST.md` (generated); raw records: `p686/`; code: tag
`measured/p686`.

`production` on both sides, time `head/base`, 10 machines per system:

| scenario | Linux | Windows |
|---|---|---|
| `wild` | 0.9784 [0.9553; 1.0019] | 0.9875 [0.9679; 1.0075] |
| `phase` | 0.9769 [0.9511; 1.0035] | 0.9920 [0.9697; 1.0148] |
| `grow64` | **1.0125 [1.0043; 1.0208]** | 1.0059 [0.9978; 1.0141] |
| `grow1k` | 1.0020 [0.9936; 1.0104] | 0.9963 [0.9884; 1.0044] |
| `growmix` | 0.9963 [0.9896; 1.0031] | 1.0012 [0.9959; 1.0065] |
| `regrow` | 1.0039 [0.9974; 1.0103] | 1.0072 [1.0029; 1.0114] |
| `large` | 1.0018 [0.9972; 1.0065] | 0.9983 [0.9931; 1.0034] |

- The EPYC 7763 gains here too: `wild` 0.9393 [0.9201; 0.9588] on Linux and 0.9439 [0.8981; 0.9919]
  on Windows, `phase` 0.9203 and 0.9387. The digests hold the number of its machines.
- Entry point: direct `GlobalAlloc` calls on a static `SeferAlloc`; one thread.
