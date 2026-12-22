# P632 evidence package: the rare slow mode of `production-fast`

Data behind `docs/perf/P632_PRODUCTION_FAST_SLOW_MODE_RESULTS.md` (task #580). Measurement only.

## Identity

- Base: main `c4ef09314`.
- Stage 1: commit `1d1c27f96` (tag `archive/p632-slow-mode-stage1`), GitHub run 51146091392 in a fork.
- Stage 2: commit `cc277c046` (tag `archive/p632-slow-mode-stage2`), run 51163041887 in the same fork.

## Files

- `raw/stage1/`, `raw/stage2/`: one deterministic `.tar.gz` per job: records, CPU model, `lscpu`, `rustc -Vv`, commit, tree, sha256 of the binaries, features, per-job analysis (stage 2 also the section addresses).
- `workflow_stage1.yml.txt`, `workflow_stage2.yml.txt`: the workflows verbatim, with the rules frozen before the data.
- `source_stage1.patch`, `source_stage2.patch`: `git diff c4ef09314 <tag> -- crates Cargo.toml examples`.
- `frozen/<stage>/`: `p632_tools.py` (and `p632_run.sh`) unchanged, and `pooled.txt`, the output of `analyze` over all jobs.
- `jobs_stage1.tsv`, `jobs_stage2.tsv`, `originals.sha256.json`, `manifest.sha256.json`: as in `docs/perf/p631/`.
- `p632_report.py`, `p632_text.py` write the report and the summary CSV; `p632_pack.py` builds `raw/`.

## What is cut

1. Every record is kept. Stage 1: only the fields `analyze` reads. Stage 2: of the judge record only `scenario`, `ns_per_op`, `faults`, `checksum`, `ops`.
2. Runner paths are replaced by placeholders.
3. The full files were GitHub artifacts with 30 days retention; after that only their sha256 remains.

## Commands

From the repository root:

```
python -B -I -X utf8 docs/perf/p632/p632_report.py --check
python -B -I -X utf8 docs/perf/p632/p632_report.py --selftest
python -B -I -X utf8 docs/perf/p632/p632_report.py --write
```

To rebuild within the retention period: `gh run download <run> -R <fork> -D <in>/art` (stage 1) and `<in>/art2` (stage 2), put `pooled.txt`, `pooled2.txt` and the two job lists into `<in>`, then `python -B -I -X utf8 docs/perf/p632/p632_pack.py <in>`.
