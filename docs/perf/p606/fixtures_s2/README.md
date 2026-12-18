# P606 slot-2 fixtures: RELABELED real P604 records + SYNTHETIC controls — FIXTURE, NOT DATA

**fixture, not data; synthetic control, not data. Nothing in this directory is
evidence about any P606 slot (slot 2 has not run). Fixtures NEVER enter a
results table, report, or CSV.**

## Provenance

Every record in the `p606s2_fixture_*.jsonl` files is a RELABEL of a REAL
record from the frozen P604 fixture set
(`../../p604/fixtures/p604_from_p404_large_dense.jsonl`): the shared judge
record shape and the non-diagnostic field magnitudes (`ops`, `faults`,
`realloc_counters`, phase/census scaffolding, ...) come from the real P404
measurements the P604 fixtures relabel — never invented. The relabeled fields
are `arm`, `label` (`p606s2_<arm>_rep<k>`), `rep`, `seed` (1000 + rep), and
`checksum` (`s2-<arm>-<rep>`).

The DIAGNOSTIC fields (`tail_xtable`, `tail_klist`, `tail_census`,
`tail_rollup`) are RESCALED to the documented real P604 cross-table numbers in
`../../P604_DENSE_THP_VMA_DETAIL_RESULTS.md` (class `none` medians / repeat
spans). These are fixture values, NOT observations:

| variant file | class-none non-THP Rss per rep (KiB) | median | flavor |
|---|---|---|---|
| `p606s2_fixture_sefer_stack_b.jsonl` | 554216 558180 562144 587696 613248 | 562144 | relabeled real P604 thp-arm record (`sefer_stack_b` median 562144 KiB, span 554216–613248) |
| `p606s2_fixture_p606_u256k_pass.jsonl` | 32400 32600 32768 32900 33100 | 32768 | SYNTHETIC control (pass): none ≈ 32768 KiB at ~5% share |
| `p606s2_fixture_p606_u256k_fail.jsonl` | 541000 542000 542568 543000 544000 | 542568 | SYNTHETIC control (fail): none ≈ 542568 KiB at ~100% share |
| `p606s2_fixture_p606_p256k_in_band.jsonl` | 555000 559000 562144 570000 612000 | 562144 | synthetic ≈ base within a few % (rule-(d) in-band) |
| `p606s2_fixture_p606_p256k_out_of_band.jsonl` | 395000 398000 400000 402000 405000 | 400000 | synthetic, median outside the ±10% band AND range disjoint from base (rule-(d) out-of-band) |
| `p606s2_fixture_mi.jsonl` | 300 310 320 322 328 | 320 | relabeled from the REAL P604 `mi` record (320 KiB median, span 300–328) |

`smaps_example.txt` mirrors the frozen real-format P604 example
(`../../p604/fixtures/smaps_example.txt`) byte-for-byte (the per-VMA block
format the judge parses), for any record-shape work that needs smaps content.

## Record schema (one JSON object per line; consumed by p606_s2_digest.py)

Each line is ONE judge-shaped record for one `(arm, rep)`:

- Identity/shape fields (real relabeled record shape): `scenario`
  (`"large_dense"`), `arm`, `rep` (1..5), `seed`, `scale`, `ops`,
  `checksum`, `label` (`p606s2_<arm>_rep<k>`), plus the real P604 counters
  carried through from the source record (e.g. `peak_rss`, `end_rss`,
  `tail_phase_minflt`, `tail_host_thp` with non-null `begin`/`end`
  `enabled`/`defrag`).
- `tail_census`: `{"label":"live_peak","bins":{<bin>:{mappings,rss_kib,anon_huge_kib}}}`
  with bins `lt_2mib|2_4mib|4_8mib|8_16mib|ge_16mib` — bins are the exact
  per-bin sums of the `tail_xtable` cells, so the §7.1 cell-sum oracle holds
  by construction.
- `tail_rollup`: `{"label":"live_peak","rss_kib","rss_gap_pct"}`.
- `tail_xtable`: `{"label":"live_peak","cells":{"<bin>|<class>|<elig>":
  {vmas,rss_kib,anon_huge_kib[,hg_zero_ah]}},"dual_flagged_vmas":0,
  "vma_order_valid":true,"oracle_cells_match_bins":true}` (P604 §5 shape;
  `hg_zero_ah` on hg cells only).
- `tail_klist`: `{"label":"live_peak","examples":[{start,size (BYTES),
  start_mod_2mib,size_mod_2mib (= value % 2 MiB),class,thp_eligible,rss_kib,
  anon_huge_kib (KiB),prev_is_hg}]}` sorted by non-THP Rss DESCENDING.
- Fixture-only metadata keys (NEVER present in real judge stdout; strip them
  before treating a record as stdout-like):
  `fixture_banner` ("fixture, not data" or "synthetic control, not data"),
  `fixture_variant` (table column 1 minus the `p606s2_fixture_` prefix and
  `.jsonl`), `fixture_note`, `fixture_file`.

Per-arm variant used in a full 20-run round-trip (what
`p606_s2_tools.py --selftest` builds): `sefer_stack_b` → base,
`p606_u256k` → pass control, `p606_p256k` → in-band, `mi` → mi. The fail and
out-of-band controls ship as separate files for digest-side negative/positive
classification checks.

`fixtures_index.json` is the machine-readable index: banners, arm list, rep
count, the per-variant class-none KiB vectors, the file→variant map, and the
fixture-only key list.

The fixture files are regenerated deterministically (and re-verified
byte-identical by the selftest) with:

    python -B -I -X utf8 docs/perf/p606/p606_s2_tools.py --emit-fixtures
