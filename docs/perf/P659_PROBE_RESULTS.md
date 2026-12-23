# P659 probe result: 64 KiB pages for Large blocks beat mimalloc on dense blocks; a gate is needed

Measurement, 2026-12-23, task #595. Preregistration `docs/perf/P659_PROBE_PREREG.md`; generated table
`docs/perf/P659_PROBE_DIGEST.md`; raw records `docs/perf/p659/probe/`. Run 51398169660, six Windows hosts, all valid;
entry point `sefer_default`. The head is a throwaway build without a density gate; nothing here is a product.

| arm over mimalloc, pooled [95 % CI] | `large_dense` | `large` |
|---|---|---|
| `production-fast` + 64 KiB pages for every fresh Large mapping | **0.8468** [0.7737; 0.9269] | 1.7842 |
| `production-fast` + `windows-large-spans` | 1.0761 [1.0606; 1.0917] | 0.8468 |

- **Verdict by the preregistered rule: build the gated version.** The upper bound is 0.9269 against 1.00; the
  prediction was 0.82 to 0.87. By processor 0.78 on the Intel hosts, 0.90 to 0.92 on EPYC.
- **Without a gate it is not usable:** `large`, whose blocks are touched sparsely, takes 2.1 times as long and
  peaks at 221 instead of 23 MiB. `large_dense` peaks at 1962 MiB, 1.11 of mimalloc.
- **Activation:** 188 reservations with 64 KiB pages in the head, 0 in the base, as predicted.
- **`windows-large-spans` alone** brings `large_dense` from 1.18 (P658, other hosts) to 1.0761, with an upper bound
  below 1.10, and its peak is that of mimalloc (1772 against 1768 MiB).
