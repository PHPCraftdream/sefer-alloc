# P628 evidence package: phase timers and simulation of the G1 judge, sefer against mimalloc

Data behind `docs/perf/P628_G1_AMD_GAP_ATTRIBUTION_RESULTS.md` (task #565). Measurement only.

## Files

- `raw/time/host1` to `host6` — GitHub run 50962378645, commit `37222ba67`: `raw.jsonl` (192 records), CPU model, `lscpu`, kernel, `rustc -Vv`, sha256 of the 12 binaries.
- `raw/sim/` — GitHub run 50970875670, commit `841f03f0d`: per scenario and arm the Callgrind output, the `callgrind_annotate` listing, the judge record and Valgrind's stderr; `commit.txt`, `valgrind.txt`.
- `time_workflow.yml`, `sim_workflow.yml` — the exact workflow texts of the two runs.
- `p565_frozen_digest.py` — the digest with the refutation rules, as committed before the data. Unchanged.
- `source_lines.txt` — the source lines the simulation tables name.
- `manifest.sha256.json` — sha256 of every file above as stored.
- `p628_digest.py` — stdlib only; generates the report tables and the summary CSV.

Every raw file is gzip'd and below 200 KiB.

## Commands

From the repository root:

```
python -B -I docs/perf/p628/p628_digest.py --check
python -B -I docs/perf/p628/p628_digest.py --selftest
python -B -I docs/perf/p628/p628_digest.py --write
```

`--check` verifies the manifest, the records, the simulation totals, the agreement with the frozen digest, and that the report tables and the CSV match the raw data. `--selftest` shows that a corrupted raw file, a changed raw value, a changed table row, a changed CSV row and a missing record each fail. `--write` rewrites the report tables and the CSV.
