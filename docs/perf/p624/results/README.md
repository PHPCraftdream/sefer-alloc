# P624 results archive (packed raw records)

Raw-data package for the P624 P617-v2 balanced-order CPU-class-stratified
realloc x2 warm kernel/fault split slot (design
`docs/perf/P624_P617_V2_BALANCED_ORDER_CPU_ORACLE_SLOT_DESIGN.md`).

Contents: `manifest.sha256.json` (schema `p624-results-manifest.v2`),
deterministic `p624-r<run_id>-warm.tar.gz` / `p624-r<run_id>-repeat.tar.gz`
task archives, `report.md` and `summary.csv` (written by
`docs/perf/p624/p624_results_digest.py`), `plan.txt` (written by
`docs/perf/p624/p624_coverage_plan.py --write-plan`), and this README.
The committed manifest and archives are the durable record; runner hostnames
are masked in the manifest and the real strings stay only inside archive
`host.txt` members. All figures are in the GENERATED blocks of `report.md`
and in `summary.csv`; this README states no measurement figures.

Verification from the repository root:

```sh
python -B -I -X utf8 docs/perf/p624/p624_pack_results.py --check --results docs/perf/p624/results
python -B -I -X utf8 docs/perf/p624/p624_results_digest.py --check --results docs/perf/p624/results
python -B -I -X utf8 docs/perf/p624/p624_results_report.py --check --results docs/perf/p624/results
python -B -I -X utf8 docs/perf/p624/p624_coverage_plan.py --check --results docs/perf/p624/results
```
