# Thread churn against mimalloc, results (task #669)

Plan: [P669_CHURN_PREREG.md](P669_CHURN_PREREG.md). Verdict per the plan:
**Linux merits follow-up** (short-lived threads, `production` and
`production-fast`), **Windows does not**. A flag is for follow-up only, not a
cause.

Entry point: the installed `#[global_allocator]` of `examples/p669_churn.rs`, the
layer a user program goes through.

Wall time against mimalloc, cell `short` (gmean across streams), three hosts
per system:

| system | `production` | `production-fast` |
|---|---|---|
| Linux | 2.28, 2.93, 2.96 | 2.34, 3.01, 3.09 |
| Windows | 0.83, 0.81, 0.85 | 0.82, 0.80, 0.85 |

- Run `52061388060` (fork), commit `08d72b956aadbe03cfb46ce95b4fbe5c0501ae86`.
- Digest: [t669/digest.md](t669/digest.md); CSV:
  [P669_CHURN_RESULTS_summary.csv](P669_CHURN_RESULTS_summary.csv); raw rows
  and host records: `docs/perf/t669/logs/`.
- Check: `python docs/perf/p669_churn/derive.py --logs docs/perf/t669/logs
  --csv <csv> --md <md>` reproduces both.
