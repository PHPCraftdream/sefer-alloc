# Linux reservation VMA census, results (task #679)

Measurement only; no allocator or default changed. Plan:
[P679_LINUX_VMA_MAPCOUNT_PREREGISTERED.md](P679_LINUX_VMA_MAPCOUNT_PREREGISTERED.md).

## Verdict

| population | verdict | median net VMAs per reservation |
|---|---|---|
| small segments | incomplete | 2.0000 in the valid repetitions |
| Large 1 MiB | consistent with two | 1.9844 to 2.0000 |
| Large 16 MiB | consistent with two | 1.9375 to 2.0000 |

Small is incomplete because 2 of 5 repetitions at N = 64 are invalid: a new
non-target mapping merged into a target row. The plan counts them as missing
evidence; they were not rerun. All 1,680 advice calls per population were
accepted. No map-count ceiling is inferred and no policy change is approved.

## Identity

- Run `52031541123` (fork), commit `6a60641ad1a12a3f6c0d0705276f51cf4503b67b`,
  `production internals bench-internals`, one Linux x86_64 runner.
- Kernel `7.0.0-1024-azure`, page 4096, THP `madvise`, `max_map_count` 1048576,
  overcommit mode 0. Modes 1 and 2 were not measured.
- An earlier run (`52028982060`, commit `5ac88e506`) produced no data: the judge
  asked `/proc/sys` for 8 MiB in one read, which the kernel refuses. It recorded
  `incomplete_read` for every sample; the read is now chunked.

## Reproduction

Raw samples: [t679/raw.tar.gz](t679/raw.tar.gz)
(SHA-256 `872cd8de53557dd3ea54c37d2fb2dbd512bcf0f6adb481deffa65a768b7ac9ac`).
Derived table: [t679/report.md](t679/report.md) and
[the summary CSV](P679_LINUX_VMA_CENSUS_RESULTS_summary.csv).

```text
tar -xzf docs/perf/t679/raw.tar.gz -C <empty dir>
node scripts/p679_census.mjs <empty dir>/p679-census-raw
```
