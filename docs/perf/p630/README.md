# P630 evidence package: allocation levers on the compact own-segment bank

Data behind `docs/perf/P630_ALLOCATION_LEVERS_RESULTS.md` (task #571). Measurement only.

## Files

- `raw/stage1/` — GitHub run 50997173174, commit `127117b55`: `time/p571-time-1,2,4,6,7,8` (`raw.jsonl`, `prof.jsonl`, CPU model, `lscpu`, kernel, `rustc -Vv`, commit, tree status, sha256 of the 72 binaries) and `sim/` (per scenario and arm the Callgrind output, the judge record and Valgrind's stderr; `prefetchw.txt`, `commit.txt`).
- `raw/stage2/` — GitHub run 51009166138 in a fork, commit `934baabbd`: `time/p571b-time-*` (the same files without `prof.jsonl`, 96 binaries each; `-a2` is attempt 2) and `sim/` (attempt 1).
- `workflow_stage1.yml`, `workflow_stage2.yml` — the exact workflow texts, with the rules written before the data.
- `source_stage1.patch`, `source_stage2.patch` — `crates` and `Cargo.toml` of the two commits against `1be1e13b0`. `git diff 1be1e13b0 <commit> -- crates Cargo.toml` prints the same text. The `base` arm of stage 1 is in `../p629/source_stage0.patch`.
- `frozen/an.py`, `frozen/an2.py` — the digests that applied the rules, unchanged. `frozen/sim.py` — the simulation reader, unchanged (see report section 3.1; it needs a file that is not here). `frozen/verdict_stage1.txt`, `verdict_stage2.txt` — their output, line ends LF. `frozen/arts.txt` — the artifact list of run 51009166138 taken after attempt 2.
- `jobs_stage1.tsv`, `jobs_stage2.tsv` — the job lists of the two runs from the GitHub API (all attempts): attempt, job, conclusion, start, end, commit, outcome of the build, run and simulation steps.
- `originals.sha256.json` — size and sha256 of every input file, before packing (text copies in `frozen/`: after conversion to LF).
- `manifest.sha256.json` — sha256 of every data file above as stored.
- `p630_digest.py` with `p630_data.py` and `p630_render.py` — stdlib only; generate the report tables and the summary CSV.
- `p630_pack.py` — builds `raw/` and `frozen/` from downloaded artifacts.

## What is cut and what is left out

1. `raw.jsonl` — TRUNCATED. The full file is about 4.4 MB per host in stage 1 and 5.5 MB in stage 2, above the 2 MiB limit for a raw log in Git. Each record keeps `v`, `layout`, `round`, `slot` and, of the judge record, `scenario`, `arm`, `seed`, `scale`, `ops`, `ns_per_op`, `checksum`, `peak_rss`, `smaps_errors`, `compact_prefix.effective_compact` and `payload_start_bytes`. All records are kept. The dropped fields (other memory figures, diagnostic counters, CPU time) enter no table.
2. The full files were GitHub artifacts (30 days retention); those of stage 2 attempt 1 were no longer listed after attempt 2. After that only their sha256 remains here.
3. Every other artifact file is kept whole; `--check` compares it with `originals.sha256.json`.
4. Not included: the ad hoc Callgrind reader that `frozen/sim.py` uses (the digest parses the outputs itself).

The cut files are 0.54 to 0.67 MB uncompressed, the Callgrind outputs 0.37 to 0.48 MB and `prof.jsonl` 0.35 MB, so they are in the 200 KiB to 2 MiB tier and are committed gzip'd. Every stored file is below 200 KiB. The package is about 7.5 MB in total, most of it the 60 Callgrind outputs.

## Commands

From the repository root:

```
python -B -I docs/perf/p630/p630_digest.py --check
python -B -I docs/perf/p630/p630_digest.py --selftest
python -B -I docs/perf/p630/p630_digest.py --write
```

`--check` verifies the manifest, the input hashes, the record order against the workflow schedule, the binaries, the workload identity, the job lists against the host directories, the simulation totals, the activation conditions, that the frozen `an.py` and `an2.py` run on the packaged data print the two verdict files line for line, and that the report tables and the CSV match the raw data. `--selftest` shows that a corrupted raw file, changed raw values, a missing record, a call into the old lane from a bank arm, a missing `prefetchw`, a changed verdict file, a changed table row and a changed CSV row each fail. `--write` rewrites the report tables and the CSV.

To rebuild within the retention period:

```
gh run download 50997173174 -D <in>/dl1
gh run download 51009166138 -R <fork> -D <in>/dl2
```

Move `p571-time-*` into `<in>/time`, the contents of `p571-sim` into `<in>/sim`, `p571b-time-*` into `<in>/time2` (rename the directories of attempt 2 with the suffix `-a2`), `p571b-sim` of attempt 1 into `<in>/stage2/p571b-sim`, put the frozen scripts, verdict files and artifact list into `<in>`, then:

```
python -B -I docs/perf/p630/p630_pack.py <in>
python -B -I docs/perf/p630/p630_digest.py --write-manifest
python -B -I docs/perf/p630/p630_digest.py --check
```

Attempt 1 of stage 2 cannot be downloaded again; take it from this package.
