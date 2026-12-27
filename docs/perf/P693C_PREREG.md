# P693C — many short threads with the primordial huge page hint: preregistration

Task #693 (continuation), written before any run. P693B measured one short
thread per process. The gap that opened the task (P669, cells `short` and
`churn`, 2.3 to 3.1 times mimalloc on Linux for `short`) and the memory price
of the option under many threads were not measured.

No allocator change. Commit under test: `14139dd6ccc8ef172f32e353b302527b356cf00d`
plus a workflow file only (branch `p693c-20261227`, `probe_p693c.yml`).
Entry point: `SeferAlloc` installed as `#[global_allocator]` in
`examples/p669_churn.rs`.

- Arms (binaries): `production`; `production-thp` (`--cfg p693b_primordial_thp`,
  `primordial_huge_page(true)`); `mi` (`--cfg rp2_mimalloc`).
- Cells: `short` (one worker), `churn` (16 waves of 4 workers); streams 0, 1, 2.
- Hosts: 3 hosted Ubuntu; 9 repetitions, arm order rotated; one fresh process
  per sample.
- Per sample: `wall_ns` and `work_ns` from the example; peak resident memory
  (KiB) and minor faults from GNU `time`.
- Mechanism evidence: each binary's `p693b 0` readback line must match its arm
  (`primordial_thp=off`, `primordial_thp=on`, `mimalloc`); a mismatch fails
  the job.
- Reported per host and cell: median over repetitions and streams of each
  metric; ratios `production-thp / production`, `production / mi`,
  `production-thp / mi`.
- Claim rule, per cell: "the option closes the gap" only if on all three hosts
  `production / mi` is above 1.10 and `production-thp / mi` is at most 1.10 for
  `wall_ns`. Anything else: the numbers are recorded and no closing claim is
  made. Memory is reported, not judged.
