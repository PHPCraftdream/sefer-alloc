# P603 fixtures: relabeled REAL P404 records — FIXTURE, NOT DATA

`p603_from_p404_large_dense.jsonl` holds 30 records built by
`../p603_fixture.py` from the REAL diagnostic records in
`../../p404/results/raw.jsonl` (read at generation time, so the record
shape — `tail_phase_minflt`, `tail_census` bins/named_special/file_backed,
`tail_rollup` with `rss_gap_pct`, `tail_host_thp` begin/end
`enabled`/`defrag`/`khugepaged` — is the real P404/D1/D3/D5/D6 shape,
never invented).

**These are SYNTHETIC RELABELED DATA: FIXTURE, NOT DATA.** P404 measured
only 3 arms (`b`/`sefer`, `cache2g`/`sefer_cache2g`, `mi`) over 10 reps;
the P603 arm set (design §7.2) has 6 arms, so P404 record shapes AND
values are REUSED across P603 arms. Only three fields change per record:
`arm` and `label` (`p603_<arm>_rep<k>`, the slot launch label) and `rep`
(1..5). Nothing here is
evidence about any P603 slot; the P603 slot has not run. Fixtures NEVER
enter reports.

Provenance map (p404 raw.jsonl `(rep, label)` → p603 fixture), per rep
`r` in 1..5:

| p603 arm | p404 source |
|---|---|
| `sefer` | (r, b) |
| `sefer_thp2` | (r+5, b) |
| `sefer_thp2_cache2g` | (r, cache2g) |
| `sefer_thp2_cache2g_prefix` | (r+5, cache2g) |
| `sefer_stack_b` | (r, cache2g) — shape reuse, explicitly allowed |
| `mi` | (r, mi) |

The fixtures are validated by the SAME code path the digest uses on CI
archive data (P601 lesson, `docs/perf/p601/fixtures/`): the fixture
builder's `--selftest` and the digest's `--selftest` both run every
fixture record through `p603_results_digest.validate_records` and the
full `compute`/`render` pipeline; the parser is fitted to the real P404
record shape, never the reverse.
