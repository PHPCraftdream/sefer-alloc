# Long calls under locks and at thread exit, results (task #664)

Plan: [p664_prereg.md](p664_prereg.md). `SLOW` means the median of the maximum
call time in the branch is more than 5 times the control's; it is not a defect
by itself.

Entry point: a `SeferAlloc` static driven directly (it is not installed as the
global allocator in this mode), with peak retention off.

| system | case | verdict | median hit | control ratio |
|---|---|---|---|---|
| Linux | `leaf_reserve` (slab reserve under the pool lock) | SLOW | 204 us | 3918 |
| Linux | `sidecar_reserve` (same, sidecar spans) | SLOW | 4.2 us | 15.5 |
| Linux | `adaptive_scan` | SLOW | 1.3 us | 23.7 |
| Windows | `adaptive_scan` | SLOW | 2.5 us | 25.0 |
| Windows | `exit_trim` | OK | 84 us | 1.12 |
| both | `reuse_trim` | OK | 3.8 and 13.6 us | below 0.25 |

The one call worth a change is the slab reserve: about 0.2 ms while the pool
lock is held, so another thread asking the pool waits for it.

- Run `52061388060` (fork), commit `08d72b956aadbe03cfb46ce95b4fbe5c0501ae86`.
- CSV: [P664_ACTIVATION_LATENCY_RESULTS_summary.csv](P664_ACTIVATION_LATENCY_RESULTS_summary.csv);
  raw: `docs/perf/t664/`.
- Check: `node scripts/p664_report.mjs docs/perf/t664/p664-Windows.jsonl
  docs/perf/t664/p664-Linux.jsonl`.
