# P454 results archive (task #500; slot runs 50249790312 / 50249795581)

Packed archive of the P454 installed-`#[global_allocator]` slot runs (design
`docs/perf/P454_P410_GLOBAL_ALLOCATOR_DESIGN.md`; slot
`docs/perf/p454/p454_slot.yml`). Assembled from the four CI artifact folders
by `docs/perf/p454/p454_results_digest.py --pack`; NOT hand-edited.

## Layout

Per job (scenario in {realloc_x2_cold, realloc_x2_warm, realloc_x1p25, phase}):

- `raw-<scenario>.jsonl.gz` — the job's raw record series (240 records =
  80 paired reps x 3 arms), deterministic gzip (mtime=0); gzip tier per the
  200 KiB–2 MiB raw-log size policy.
- `machine-<scenario>.txt` — host sidecar, byte-for-byte from the artifact
  (cpu, kernel, THP, rustc, Cargo.lock sha256). CI-runner paths
  (`/home/runner/...`) inside are collected data, not build-machine paths.
- `validation-<scenario>.txt` — frozen slot tool validate stdout.
- `slot_summary-<scenario>.md` — frozen slot tool reduce stdout (the
  cross-check target of the digest).
- `bin-<scenario>.sha256` — sha256 of the three archived binaries
  (binaries themselves are NOT committed).
- `status-<scenario>.txt` — job status sidecar (empty = ok).

Cross-job files:

- `manifest.json` — run ids, slot commit + slot tree, source commit +
  source tree (two DIFFERENT trees), carrier/archive tag, Cargo.lock
  sha256, per-job host/THP/records/binary hashes, sha256 of every
  archived file.
- `sidecars.sha256` — `<sha256>  <name>` lines for the five text sidecars
  per job; passes `sha256sum -c` from inside this directory.

Deliberately NOT archived: `bin/*`, `.status`/`.stderr`, `smoke*`,
`failures.txt`, `libmimalloc-sys.txt`.

## Reproduction

```sh
# re-pack from raw artifact folders (SRC holds the four p454-* folders):
python -B -I -X utf8 docs/perf/p454/p454_results_digest.py --pack SRC
# regenerate GENERATED sections + summary CSV from this archive:
python -B -I -X utf8 docs/perf/p454/p454_results_digest.py
# verify archive + report GENERATED blocks end-to-end:
python -B -I -X utf8 docs/perf/p454/p454_results_digest.py --check
cd docs/perf/p454/results && sha256sum -c sidecars.sha256 && cd -
python -B -I -X utf8 docs/perf/p454/p454_slot_tools.py --selftest
python -B -I -X utf8 docs/perf/p454/p454_results_digest.py --selftest
```

The results report is `docs/perf/P454_P410_GLOBAL_ALLOCATOR_RESULTS.md`;
the companion CSV is
`docs/perf/P454_P410_GLOBAL_ALLOCATOR_RESULTS_summary.csv` (written by the
default digest run). Measurement-only: no runtime or default changed;
`perf(runtime)` not used.
