# P673 — Large blocks allocated by one thread and freed by another

**Verdict: GO, shipped (task #618).** Before, the owner looked for foreign frees in four
table slots per call, round robin; with 1000 live blocks about one block in six more was
mapped than live. Now each such free notifies its owner. The peak falls by about 170 MiB
of 1000 live, and a step takes less time, on both systems and in both builds.

<!-- table -->
| system | build | time per step, ns | peak, MiB (1000 live) |
|---|---|--:|--:|
| Linux | `production`, before | 9316 | 1182 |
| Linux | `production`, after | 5534 | 1012 |
| Linux | `production-fast`, before | 7929 | 1260 |
| Linux | `production-fast`, after | 6826 | 1077 |
| Linux | mimalloc | 6723 | 1181 |
| Windows | `production`, before | 5725 | 1251 |
| Windows | `production`, after | 4952 | 1075 |
| Windows | `production-fast`, before | 6010 | 1251 |
| Windows | `production-fast`, after | 5369 | 1076 |
| Windows | mimalloc | 4593 | 1039 |
<!-- /table -->

- Workload: `examples/p673_large_handoff.rs`. The owner keeps 1000 blocks of 1 MiB, every
  page written; in each of 20,000 steps it hands a random one to a second thread, which
  frees it, and allocates a replacement. Peak: the largest resident size (Windows: working
  set) seen in samples every 100 steps.
- Entry point: the installed `#[global_allocator]`, five runs per build, medians. One
  GitHub-hosted machine per system, all builds of one system on the same machine, in turn.
- Before: `crates/` of the parent branch. After: this change. Commit ids in the raw file.
- Evidence that the path ran: `tests/large_free_notifies_owner.rs` counts the inspected
  slots; they equal the number of foreign frees.
- One workload with one block size. Programs that free their own Large blocks do not take
  this path.

Data: `P673_LARGE_HANDOFF_summary.csv`, raw `_raw_p673_large_handoff.log` (run 51578442071
of the fork); `node scripts/p673_report.mjs` derives both tables, `--check` compares.
