# P631 evidence package: levers on top of `production-fast`

Data behind `docs/perf/P631_PRODUCTION_FAST_LEVERS_RESULTS.md` (tasks #576, #580). Measurement only.

## Identity

- Base: main `c4ef09314`.
- Stage 1: commit `d255cd3f9` (tag `archive/p631-levers2-stage1`), GitHub run 51145960456 in a fork.
- Stage 2: commit `0cfbba990` (tag `archive/p631-levers2-stage2`), run 51163442026 in the same fork.
- Each host archive records commit, tree, `rustc -Vv` and the sha256 of every timed binary.

## Files

- `raw/stage1/`, `raw/stage2/`: one deterministic `.tar.gz` per time host and one per `sim` job.
- `workflow_stage1.yml.txt`, `workflow_stage2.yml.txt`: the workflows verbatim, with the rules frozen before the data.
- `source_stage1.patch`, `source_stage2.patch`: `git diff c4ef09314 <tag> -- crates Cargo.toml examples`.
- `frozen/<stage>/`: `p631_an.py` and `p631_sim.py` unchanged (they take the input path as an argument), and `verdict.txt` (their output on the full data, LF line ends).
- `jobs_stage1.tsv`, `jobs_stage2.tsv`: job list of each run from the GitHub API.
- `originals.sha256.json`: size and sha256 of every input file before packing.
- `manifest.sha256.json`: sha256 of every stored file (text files hashed with LF).
- `p631_report.py`, `p631_text.py` write the report and the summary CSV; `p631_pack.py` builds `raw/`; `p631_pkg.py` is shared with `docs/perf/p632/`.

## What is cut

1. `raw.jsonl`: every record is kept; of the judge record only `scenario`, `ns_per_op`, `checksum`, `ops`, `peak_rss` (stage 2 also `end_rss`, `user_ms`, `kernel_ms`).
2. Callgrind outputs: reduced to function names, calls, instructions per function (self lines summed) and the event totals, which is all `p631_sim.parse` reads; the packer asserts that the parsed result of the reduced and the original file is equal. File and object names are dropped.
3. `*.err` (Valgrind stderr) and the job log are not kept.
4. Runner paths are replaced by placeholders in the remaining text files.
5. The incomplete stage 2 host (job 17) is kept, so the exclusion can be repeated.

The full files were GitHub artifacts with 30 days retention; after that only their sha256 remains.

## Commands

From the repository root:

```
python -B -I -X utf8 docs/perf/p631/p631_report.py --check
python -B -I -X utf8 docs/perf/p631/p631_report.py --selftest
python -B -I -X utf8 docs/perf/p631/p631_report.py --write
```

`--check` verifies the manifest, runs the frozen analysis and activation scripts on the unpacked data and compares their output with `verdict.txt` and `activation.txt` line for line, and compares the report and the CSV with a fresh generation.

To rebuild within the retention period: `gh run download <run> -R <fork> -D <in>/art` (stage 1) and `<in>/art2` (stage 2), put `verdict.txt`, `verdict2.txt` and the two job lists into `<in>`, then `python -B -I -X utf8 docs/perf/p631/p631_pack.py <in>`.
