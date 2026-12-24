# P681 — `wild` against mimalloc on Windows: within 1.10 on three processors, not on the EPYC 7763

**Verdict: NOT MET by the registered rule** (`P681_WILD_WINDOWS_PREREG.md`, task #590). Numbers,
commits and machines: `P681_WINDOWS_DIGEST.md` (generated); raw records: `p681/`. The digest's
GO is the tool's general rule, which looks at the pooled bound only.

`production-fast`, time of `wild`, two runs of 10 machines, all 20 valid:

| processor | machines | head/mimalloc | before P674/mimalloc | head/before P674 |
|---|---|---|---|---|
| all | 20 | 1.0571 [1.0440; 1.0702] | 1.0812 [1.0683; 1.0942] | 0.9777 [0.9727; 0.9828] |
| Xeon 8573C | 4 | 1.0282 [1.0203; 1.0363] | 1.0415 [1.0350; 1.0480] | 0.9873 [0.9763; 0.9984] |
| EPYC 9V45 | 5 | 1.0422 [1.0376; 1.0468] | 1.0808 [1.0741; 1.0875] | 0.9643 [0.9590; 0.9696] |
| EPYC 9V74 | 7 | 1.0579 [1.0515; 1.0644] | 1.0835 [1.0753; 1.0916] | 0.9764 [0.9723; 0.9805] |
| **EPYC 7763** | 3 | **1.1153 [1.1022; 1.1285]** | 1.1316 [1.1116; 1.1521] | 0.9855 [0.9619; 1.0098] |
| Xeon 8370C | 1 | 1.0730, not judged | 1.0807 | 0.9929 |

- On the EPYC 7763 the lower bound is above 1.10: the gap is real, not a lack of machines. The
  1.0943 of the one 7763 in P674 was a favourable draw.
- P674's gain is confirmed on 20 machines: 2.2 % pooled (P674: 2.4 % on 6).
- Peak working set 54.3 MiB against 53.9 for mimalloc; peak commit 433.0 against 427.8.
- Entry point: direct `GlobalAlloc` calls on a static `SeferAlloc`; one thread.
