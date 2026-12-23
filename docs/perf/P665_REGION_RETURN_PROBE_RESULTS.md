# P665 probe result: returning region memory at a free costs about 1.5 %, too little to delay it

Measurement, 2026-12-23, task #589. Preregistration `docs/perf/P665_REGION_RETURN_PROBE_PREREG.md`; generated table
`docs/perf/P665_REGION_RETURN_PROBE_DIGEST.md`; raw records `docs/perf/p665/probe/`. Runs 51422297347 and 51426562169, twelve
Linux hosts, all valid, both counted; entry point `sefer_default`; scenario `large_dense` only. The head is a throwaway build that
returns nothing at a free, not a product.

- **Result:** head/base 0.9853 [0.9802; 0.9904]. A delayed return would have needed an upper bound of at most 0.985.
- **Verdict by the preregistered rule: dropped.** The value is in the band between the two lines after the second and
  last run. (The digest prints NO-GO because the tool has no third outcome.)
- **By processor:** 0.971 to 0.983 on EPYC, 0.995 to 0.996 on Xeon. Head over mimalloc 0.9915 [0.9828; 1.0002]; EPYC 7763 stays above
  1 (1.0133) even without any return, so the return is not the whole gap there.
- **Price in the head:** resident memory at the end 1680 instead of 1046 MiB (mimalloc 1811).
- **Activation as registered:** `purged_bytes` 634 MiB in the base, 0 in the head.
- **`large-region` as it is**, in the same twelve jobs: 1.0063 [0.9931; 1.0196] of mimalloc, as in T3b (1.0044).
