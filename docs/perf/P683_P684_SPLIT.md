# P683 and P684 — the array of top blocks brings the whole gain on the EPYC 7763, at a price

**Verdict by the registered rule** (`P683_P684_SPLIT_PREREG.md`, tasks #590, #634): neither half
passes. P684 has no gain. P683 fails one bound by a little: `grow64` over all processors has a
point of 1.0115 against 1.010. The decision therefore goes to the owner. Numbers, commits and
machines: `P683_WINDOWS_DIGEST.md`, `P684_WINDOWS_DIGEST.md` (generated); raw records: `p683/`,
`p684/`; code: tags `measured/p682-m` and `measured/p684-l`.

`production-fast` on both sides, two runs of 10 Windows machines each, all valid.

**P683, only the array of the top blocks**, time `head/base`:

| processor | machines | `wild` | `phase` | `grow64` | `wild` against mimalloc |
|---|---|---|---|---|---|
| all | 20 | 0.9833 [0.9680; 0.9988] | 0.9783 [0.9602; 0.9967] | **1.0115 [1.0044; 1.0188]** | 1.0493 [1.0456; 1.0531] |
| EPYC 7763 | 8 | **0.9467 [0.9409; 0.9524]** | 0.9343 [0.9303; 0.9384] | 0.9997 [0.9939; 1.0056] | 1.0454 [1.0402; 1.0506] |
| EPYC 9V45 | 3 | 1.0224 [1.0093; 1.0356] | 1.0221 [1.0063; 1.0382] | 1.0161 [1.0003; 1.0321] | 1.0559 [1.0388; 1.0732] |
| EPYC 9V74 | 3 | 0.9934 [0.9666; 1.0211] | 0.9941 [0.9602; 1.0292] | 1.0155 [0.9994; 1.0318] | 1.0486 [1.0450; 1.0522] |
| Xeon 8573C | 3 | 1.0101 [1.0029; 1.0175] | 1.0081 [0.9928; 1.0238] | 1.0137 [1.0052; 1.0222] | 1.0448 [1.0377; 1.0520] |
| Xeon 6973P-C | 2 | 1.0111 [1.0089; 1.0133] | 1.0099 [1.0009; 1.0189] | 1.0483 [1.0243; 1.0730] | 1.0525 [0.9933; 1.1152] |
| Xeon 8370C | 1 | 1.0020 | 1.0132 | 1.0022 | 1.0709 |

**P684, only the prefetch of the last line**: `wild` 1.0004 [0.9954; 1.0054] over all, 0.9970
[0.9906; 1.0035] on 13 EPYC 7763; `phase` 0.9984, `grow64` 1.0027. Dropped.

- With the array, every processor with at least three machines has the upper bound of `wild`
  within 1.10 of mimalloc: the goal of P681 would be met.
- `grow64` stays far ahead of mimalloc with it: 0.8198 [0.8076; 0.8322] over all.
- The gain belongs to Zen 3; the newer processors pay 1 to 2 % for the extra store per call.
  That the store is what costs there is an inference, not a measurement.
- The mix of processors decides the pooled numbers: 8 of these 20 machines were EPYC 7763.
- Entry point: direct `GlobalAlloc` calls on a static `SeferAlloc`; one thread.
