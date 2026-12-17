# P604 fixtures: relabeled REAL P404 records + SYNTHETIC P604 fields — FIXTURE, NOT DATA

`p604_from_p404_large_dense.jsonl` holds 30 records built by
`../p604_fixture.py` from the REAL diagnostic records in
`../../p404/results/raw.jsonl` (read at generation time, so the shared
record shape — `tail_phase_minflt`, `tail_census` D1 bins,
`tail_rollup` with `rss_gap_pct`, `tail_host_thp` begin/end
`enabled`/`defrag`/`khugepaged` — is the real P404/P603 shape, never
invented).

**These are SYNTHETIC RELABELED DATA: fixture, not data.** P404 measured
only 3 arms over 10 reps; the P604 arm set (design §6) has 6 arms, so P404
record shapes AND values are REUSED across P604 arms. Only three fields
change on the shared shape: `arm`, `label` (`p604_<arm>_rep<k>`) and `rep`
(1..5). The runtime P604 judge EXISTS (examples/g1_wild_judge/tail_diag.rs)
and emits the P604-specific fields as a JSON reference: `tail_xtable`
(sparse `cells` keyed `<bin>|<class>|<THPeligible>` with
`vmas`/`rss_kib`/`anon_huge_kib` and the hg-only `hg_zero_ah` counter, plus
`dual_flagged_vmas`, `vma_order_valid`, `oracle_cells_match_bins`) and the
SEPARATE top-level record key `tail_klist` (NOT a `klist` inside
`tail_xtable`). In these fixtures both fields are SYNTHETIC NEW FIELDS describing what the design §5 emission will look
like; they are constructed deterministically from each record's REAL D1
bins so that the §7.1 cell-sum oracle holds exactly. The class scheme
(`sefer`: nh at `lt_2mib`, hg elsewhere; thp arms: none at `lt_2mib`, hg
elsewhere; `mi`: none everywhere) is a FIXTURE choice, NOT an observation.
Nothing here is evidence about any P604 slot; the P604 slot has not run.
Fixtures NEVER enter reports.

Provenance map (p404 raw.jsonl `(rep, label)` → p604 fixture), per rep
`r` in 1..5:

| p604 arm | p404 source |
|---|---|
| `sefer` | (r, b) |
| `sefer_thp2` | (r+5, b) |
| `sefer_thp2_cache2g` | (r, cache2g) |
| `sefer_thp2_cache2g_prefix` | (r+5, cache2g) |
| `sefer_stack_b` | (r, cache2g) — shape reuse, explicitly allowed |
| `mi` | (r, mi) |

`smaps_example.txt` is REAL-FORMAT smaps text (the exact per-VMA block
format the judge parses) used by the REFERENCE parser
`p604_fixture.parse_smaps_reference` / `build_xtable`: the selftests assert
the parsed cross-table against the hand-written expected cells
(`expected_example_xtable`) covering THPeligible {0, 1, unknown}, an hg VMA
with AnonHugePages = 0 (TH11), an hg+nh double-flagged VMA (nh priority +
dual-flagged scalar), and no-flag none-class VMAs.

The fixtures are validated by the SAME code path the digest uses on CI
archive data (P601 lesson): the fixture builder's `--selftest` and the
digest's `--selftest` both run every fixture record through
`p604_results_digest.validate_records` and the full `compute`/`render`
pipeline.
