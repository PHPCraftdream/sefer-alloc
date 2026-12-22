# P629 evidence package: how the own-thread small free finds its segment

Data behind `docs/perf/P629_FREE_LANE_SEGMENT_LOOKUP_RESULTS.md` (task #567). Measurement only.

## Files

- `raw/stage0/` — GitHub run 50977295168, commit `f73d07fe5`: `time/p567-time-1` to `6` (`raw.jsonl`, CPU model, `lscpu`, kernel, `rustc -Vv`, commit, tree status, sha256 of the 24 binaries) and `sim/` (per scenario and arm the Callgrind output, the judge record and Valgrind's stderr; `commit.txt`).
- `raw/stage0c/` — GitHub run 50984724482, commit `6ca69a350`: the same layout, `time/p567c-time-1` to `6` (48 binaries each) and `sim/`.
- `workflow_stage0.yml`, `workflow_stage0c.yml` — the exact workflow texts, with the rules written before the data.
- `source_stage0.patch`, `source_stage0c.patch` — `crates` and `Cargo.toml` of the two commits against `841f03f0d`. `git diff 841f03f0d <commit> -- crates Cargo.toml` prints the same text.
- `frozen/an.py`, `frozen/an_c.py` — the digests of the two runs, unchanged. `frozen/pooled.py` — the pooled description, unchanged.
- `originals.sha256.json` — size and sha256 of every file taken from the artifacts, before packing.
- `manifest.sha256.json` — sha256 of every data file above as stored.
- `p629_digest.py` with `p629_data.py` and `p629_render.py` — stdlib only; generate the report tables and the summary CSV.
- `p629_pack.py` — builds `raw/` from downloaded artifacts.

## What is cut and what is left out

1. `raw.jsonl` — TRUNCATED. The full file is 2.4 MB per host in Stage 0 and 4.6 MB in Stage 0c, above the 2 MiB limit for a raw log in Git. Each record keeps `v`, `layout`, `round`, `slot` and, of the judge record, `scenario`, `arm`, `seed`, `scale`, `ops`, `ns_per_op`, `checksum`, `smaps_errors`, `compact_prefix.effective_compact` and `payload_start_bytes`. All records are kept. The dropped fields (memory, diagnostic counters, CPU time) enter no table.
2. The full files are the artifacts `p567-time-1` to `6` and `p567c-time-1` to `6` of the two runs, kept by GitHub for 30 days. After that only their sha256 remains here.
3. Every other artifact file is kept whole; `--check` compares it with `originals.sha256.json`.
4. Not included: the ad hoc Callgrind parsers used while reading the data (the digest parses the outputs itself) and the review notes (the report cites only points checked in the repository).

The cut files are 0.26 to 0.52 MB uncompressed and each Callgrind output is below 0.5 MB, so they are in the 200 KiB to 2 MiB tier and are committed gzip'd. Every stored file is below 200 KiB.

## Commands

From the repository root:

```
python -B -I docs/perf/p629/p629_digest.py --check
python -B -I docs/perf/p629/p629_digest.py --selftest
python -B -I docs/perf/p629/p629_digest.py --write
```

`--check` verifies the manifest, the artifact hashes, records, schedules and binaries, the workload identity, the simulation totals, the activation conditions, that the three frozen scripts print exactly what the digest computes, and that the report tables and the CSV match the raw data. `--selftest` shows that a corrupted raw file, changed raw values, a changed table row, a changed CSV row, a missing record and a call into the old lane from a bank arm each fail. `--write` rewrites the report tables and the CSV.

To rebuild `raw/` within the retention period:

```
gh run download 50977295168 -D <in>/dl0
gh run download 50984724482 -D <in>/dl0c
```

Move `p567-time-*` into `<in>/time`, the contents of `p567-sim` into `<in>/sim`, `p567c-time-*` into `<in>/timec` and the contents of `p567c-sim` into `<in>/simc`, then:

```
python -B -I docs/perf/p629/p629_pack.py <in>
python -B -I docs/perf/p629/p629_digest.py --write-manifest
python -B -I docs/perf/p629/p629_digest.py --check
```
