# P658 result: the new judge is isolated; first standing against mimalloc with it

Measurement, 2026-12-23, task #593. Preregistration `docs/perf/P658_JUDGE_ISOLATION_PREREG.md`; generated tables
`docs/perf/P658_JUDGE_ISOLATION_DIGEST_LINUX.md` and `docs/perf/P658_JUDGE_ISOLATION_DIGEST_WINDOWS.md` (their GO line is
not used); raw records `docs/perf/p658/`. Runs 51377646668 (Linux) and 51377658226 (Windows), six hosts each,
all valid; entry point `sefer_default`, `production-fast`.

- **Isolated on both systems.** With four dummy arms added, the 16 pooled ratios lie between 0.9968 and
  1.0055; the rule allowed 0.99 to 1.01. The old judge moved by 1.08 to 1.09 for the same kind of change.
- **Path evidence:** `dispatch` = `per_arm` in the diagnostic records of both builds. The pair tool does not keep
  that field of the timed records, unlike the preregistration expected.
- `mi` was run from the base binary only, so its isolation is assumed from the same construction.

## Standing of `production-fast` against mimalloc (reported, no verdict)

| scenario | Linux, pooled [95 % CI] | Windows, pooled [95 % CI] |
|---|---|---|
| `grow64` | 1.0108 [0.9553; 1.0696] | 0.8951 [0.8780; 0.9124] |
| `grow1k` | 0.8945 [0.8652; 0.9247] | 0.5777 [0.5584; 0.5977] |
| `growmix` | 1.0185 [0.9942; 1.0435] | 0.5235 [0.5083; 0.5392] |
| `regrow` | 0.8711 [0.8255; 0.9193] | 0.5642 [0.5543; 0.5742] |
| `large` | 0.5563 [0.4944; 0.6260] | 0.9204 [0.9021; 0.9390] |
| `wild` | 0.9827 [0.8708; 1.1090] | **1.1193** [1.0837; 1.1562] |
| `phase` | 1.0205 [0.9707; 1.0729] | 1.0187 [0.9960; 1.0419] |
| `large_dense` | **1.1258** [1.0766; 1.1773] | **1.1841** [1.1654; 1.2031] |

- Without `class-run-records` and without `large-region`.
- `wild` differs by processor: on Linux 1.11 to 1.12 on EPYC 7763 and 9V74 (one host each), 0.88 to 0.89 on
  Intel; on Windows 1.143 on EPYC 7763, 1.115 on 9V74, 1.060 on Xeon 8573C. So the Windows loss is real and
  not only an artefact of the old judge.
- `large_dense` on Windows had not been listed before. Shared regions exist on Linux only.
