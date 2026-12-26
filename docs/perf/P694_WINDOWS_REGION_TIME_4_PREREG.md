# P694 conditional preregistration: Windows Large regions, task #637

**Dormant; recommend closing card 174.** P693 remains NO-GO. No run authorized or performed. If reopened, test only the allocation-only mechanism in `P694_WINDOWS_REGION_DESIGN.md`: cumulative debt, zero region returns during free including small and nested paths, one shared 8 MiB attempted allowance per eligible allocating call including gate close and refusals, unbounded explicit trim/drop. No fourth size.

Base `87601c3bc6a0b8fda75a7dca13eedbbc42e623e5` without regions, not the P693 head. Both Sefer arms use `production-fast` on 64-bit Windows. Before any run record the immutable pushed head, probe, judge and P651 registration identities here; repin after any rebase. Verify source IDs and binary hashes per batch. `p692/p692_derive.py:351` accepts only P692/P693. A future pinned extension must support P694, validate the diagnostics below, preserve the blocking drain verdict and derive the digest and summary CSV from archived raw logs with a reproducibility check. No current P694 command.

## Unchanged protocol

Incorporate `P693_WINDOWS_REGION_TIME_3_PREREG.md` parts A/B and rules 1–6 including its override, and the P692/P689 protocols it references. Same entry points, judge, rotation, anchors, void and second-batch rules. No exclusions for times.

A: head judge `examples/p675_mt_g1.rs`, global allocator, base/head/mi, 20 hosts, 21 repeats, four256t0/t4/t8/t12/t16, one256, one1024, four256warm. B: P651 direct GlobalAlloc pairs, 10 hosts, large_dense and wild only; require head region runs in large_dense on every host. No claims for large, phase or vecgrow.

Use host ratios of repeat medians, geometric means and two-sided 95% t intervals over hosts for ratios. A wall_us, B ns_per_op. Report phase times and faults, warm churn, peak commit and all arms’ drain maxima.

1. A per-host geometric mean of five four-thread head/mi streams: upper ≤1.10 overall and each CPU class with at least three hosts. Require EPYC 7763 and a 9V class judged; otherwise pool a second 20-host batch, two batches maximum.
2. Each one-heap head/base upper ≤1.02 overall.
3. Each B head/base point ≤1.010 and upper ≤1.03.
4. Every A and B peak RSS head/base point ≤1.02.
5. All pass: production-fast. Rule 1 passes and 3 or 4 fails in one cell: coordinator decides. More than one such cell or rule 2 failure: no landing as is. Rule 1 failure: compare head/base; no landing without a clear gain.
6. Every A cell: median over hosts of host median head drain_max_us ≤1000. Time each final dealloc in every arm, maximum across workers per repeat. Any failure overrides discretion: no landing, card 174 NO-GO.

## Required new diagnostic evidence, outside timed repeats

Keep A diagnostics per host and cell: every head heap carves runs, every base heap has zero regions (`p692/p692_derive.py:85-89`). `examples/p675_mt_g1.rs:312-330` gives process totals only. Warm and churn allocate too; do not infer caller from phase.

Require head operation records per heap and phase at region return sites: outer operation and nested context, Large and small allocation, Large and small free, remote drain, explicit trim and teardown. Count entries, attempts, refused and confirmed pages, unmaps and bytes, separating ordinary mappings. Reconcile site totals with process totals. Require observed region frees, zero region return attempts or unmaps under free including nested free, no unattributed events, no automatic unmaps and at most four attempted pages per allocating operation. Require positive allocation-side confirmed decommit in one1024 on every A host. Exercise the small empty-segment free hook separately with pending debt and require positive hook entries but zero region attempts. Missing or contradictory activation invalidates evidence regardless of speed.

Reconcile opening idle plus newly idle minus reused, confirmed and residual unmapped pages to closing idle; record targets, grants, overlap, backlog high water and unserved bytes. Report diagnostic allocation p99 and maximum, service counts and bytes by caller. Separately snapshot RSS, commit and debt after drain with heap alive before trim, after an allocation-free interval of five seconds and after explicit trim. These diagnostics neither alter the timed workload nor replace any registered limit.
