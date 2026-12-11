# P422 slot results — source copy audit

Source: CI run `48713206832` of the manual-dispatch-only P422 slot
(`docs/perf/p422/p422_slot.yml`), slot commit
`3530994585bdf65a5b61be065bb910f4b741e7ae` (disposable branch, not merged),
based on main `4de422a44ea328f6e92a7c801269950c8c03fea1`. Exactly three
independent jobs, one host and one judge build per job; nothing is pooled
across jobs:

| directory | job (scenario) | records | smoke records | judge binary SHA-256 |
|---|---|---:|---:|---|
| `large_dense_idle1/` | `large_dense_idle1` (treatments + controls) | 70 = 10 reps x 7 arms | 7 | `5ec06e1ca7bb05fcaa0482421a37d78465c24966aa987deadb754dd579217171` |
| `large_dense_idle1_nopause/` | `large_dense_idle1_nopause` (control C) | 70 = 10 reps x 7 arms | 7 | `3d964c80ef39bdb6683d75c1923280c1152feee601d9ea855d945a6e1d975368` |
| `large_dense/` | `large_dense` (baseline context) | 40 = 10 reps x 4 arms | 4 | `ade8722a56fa42f6ca3d6486d40f9a1ab4dd3630a4bc5e66625bbc371de94e1b` |

All comparisons stay inside one job/host; the three hosts differ
(AMD EPYC 7763, AMD EPYC 9V74, Intel Xeon Platinum 8573C; 4 logical cores
each; Linux GitHub-hosted runners; THP `madvise`; ~16 GiB MemTotal per
`machine.txt`).

Direct vs inferred host identity: `machine.txt` records DIRECTLY only the
CPU model, THP mode and MemTotal (plus git HEAD, rustc version, Cargo.lock
SHA-256 and the libmimalloc-sys tree). The OS attribution (Linux,
GitHub-hosted ubuntu runner) is INFERRED from the slot workflow
(`runs-on: ubuntu-latest`) and the slot's `/proc`- and `/sys`-based
collection — `machine.txt` has NO OS field. The exact kernel version and
distro are NOT recorded in any artifact. Any `os` label in the summary CSV
comes from the slot workflow, not from `machine.txt`.

## Files per directory

- `raw.jsonl.gz` — the exactly-one-JSON-object-per-run rotation records,
  gzip-compressed; the gzip preserves the uncompressed bytes of the job's
  `raw.jsonl`. Uncompressed SHA-256 (of the ORIGINAL, before compression) in
  `raw.jsonl.sha256`:
  - `large_dense_idle1`: `3053b271fd2793aa8dc704d68f2ea8da790e79341e503bebb0e043f784dede1c`
  - `large_dense_idle1_nopause`: `b6dc2a4e67b0c7684b1f619a5c9cf7115d595892aa0a64626c215bd4c3fbcc52`
  - `large_dense`: `c30aecb611d8747037cf9c57bf3aee33c8aae00fdc3e04920afe9c425236ea9c`
- `smoke.jsonl.gz` — one smoke record per arm before the series; uncompressed
  SHA-256 in `smoke.jsonl.sha256`:
  - `large_dense_idle1`: `c021943a0981e09650766cb5f0ac328aae30bdaeccd5acf9bd1af5a0eac12c6a`
  - `large_dense_idle1_nopause`: `f22cfff76e235a8b340ca624b2c0567caf21bd0b0ec6ffae3ff0db8bb44fffca`
  - `large_dense`: `ab2207c67554b60a5133e4b929941223629c13da9c9b2f5910a9c87b29adc34b`
- `machine.txt` — verbatim copy: scenario, git HEAD, rustc version, CPU,
  THP enabled/defrag, MemTotal, Cargo.lock SHA-256, libmimalloc-sys tree.
- `bin.sha256` — verbatim copy: the judge binary SHA-256 (one line per job;
  one build per job).
- `libmimalloc-sys.txt` — verbatim copy: `libmimalloc-sys v0.1.49` /
  `mimalloc v0.1.52` via dev-dependencies for the `mi` arm.

All three `machine.txt` files record git HEAD
`3530994585bdf65a5b61be065bb910f4b741e7ae` (the slot commit) and rustc
`1.100.1 (20ddd0171 2026-11-25)`; Cargo.lock SHA-256 is identical across the
three jobs (`d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4`).
All `status.txt` files were empty (clean tree); they are not copied here.

## Fields/artifacts not saved

- `p422_summary.md` (the in-slot reducer output) is deliberately NOT copied:
  this repository's rule is to recompute every figure from the raw records
  (`docs/perf/p422/p422_results_digest.py`), never to take figures from a
  summary produced by another tool.
- `status.txt` (empty, clean tree in all three jobs) is not copied.
- `failures.txt` was not present in any of the three artifact directories
  (the slot writes it only on a launch/record failure; none occurred).
- The judge binary itself is never committed; only its SHA-256 is retained.
