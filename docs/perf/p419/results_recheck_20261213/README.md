# P419 Recheck CI Artifact Archive — 2026-12-13

## Overview

This directory archives the seven P419 recheck CI artifact cells captured on
2026-12-13. These are immutable captured artifacts, copied verbatim (payload
JSONL gzip-compressed); they were not modified during capture or archival.

- Slot commit: `572387673e696da987b2132c5f3db94ac239002a`
- Base `main` at recheck time: `442d0ffa8`

## Runs

| Run | Kind | Scenarios |
|-----|------|-----------|
| `49105295716` | small | grow64, growmix, regrow, wild, phase |
| `49105903658` | guard | large, vecgrow |

Each scenario has its own subdirectory here; artifact cells originated as
`p419-small-<scenario>-49105295716` (small run) and
`p419-guard-<scenario>-49105903658` (guard run).

## Per-job CPU / OS (from `machine.txt`, no host identity recorded)

| Scenario | Run | OS / kernel | CPU | Logical cores |
|----------|-----|-------------|-----|---------------|
| grow64 | 49105295716 | Linux 7.0.0-1020-azure x86_64 GNU/Linux | AMD EPYC 9V74 80-Core Processor | 4 |
| growmix | 49105295716 | Linux 7.0.0-1020-azure x86_64 GNU/Linux | AMD EPYC 9V45 96-Core Processor | 4 |
| regrow | 49105295716 | Linux 7.0.0-1020-azure x86_64 GNU/Linux | AMD EPYC 9V45 96-Core Processor | 4 |
| wild | 49105295716 | Linux 7.0.0-1020-azure x86_64 GNU/Linux | AMD EPYC 9V45 96-Core Processor | 4 |
| phase | 49105295716 | Linux 7.0.0-1020-azure x86_64 GNU/Linux | AMD EPYC 9V45 96-Core Processor | 4 |
| large | 49105903658 | Linux 7.0.0-1020-azure x86_64 GNU/Linux | AMD EPYC 9V74 80-Core Processor | 4 |
| vecgrow | 49105903658 | Linux 7.0.0-1020-azure x86_64 GNU/Linux | AMD EPYC 7763 64-Core Processor | 4 |

Toolchain for all jobs: `rustc 1.100.1 (20ddd0171 2026-11-25)`;
`Cargo.lock` SHA-256 `d597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4`
(identical across all cells).

## Limitations

- **One-host-per-job limitation:** each CI job ran on its own runner host, so
  different scenarios (and even the two runs) may have executed on different
  physical machines. CPU models above differ per job (e.g. EPYC 9V74 vs 9V45
  vs 7763), so cross-scenario absolute timings are not strictly
  same-hardware comparable. Each job was pinned to 4 logical cores.
- Small-run jobs report ~16 GiB MemTotal (16366628–16366632 kB observed).

## Capture inventory / exclusions

Retained per scenario directory:

- `bins.sha256` — binary hash record for the two benchmark binaries
  (`judge_off` / `judge_on`); retained as the sole binary provenance record.
- `build_identity.txt` — build identity (commit, rustc, kernel, cpu, mem,
  Cargo.lock hash, binary mode mapping).
- `machine.txt` — machine summary (kind, scenario, commit, rustc, kernel,
  cpu, memory). Verified to contain **no host identifiers and no absolute
  paths**; copied verbatim with no redaction exceptions.
- `status.txt` — empty (0 bytes) in all seven cells, retained verbatim.
- `raw.jsonl.gz` / `smoke.jsonl.gz` — gzip (level default, `gzip -n`, no
  timestamp) compressions of the raw and smoke JSONL payloads.
- `manifest.sha256` — SHA-256 manifest over all retained files in the
  directory (generated at archival time).

Excluded from the archive (not captured):

- benchmark **binaries** (only their SHA-256 hashes are retained via
  `bins.sha256`);
- `p419_summary.md` per-cell summaries (human-generated report text, not raw
  artifact data);
- CI logs, runner metadata, and any files outside the seven listed artifact
  cells.

## Archive format / source provenance

- Source: immutable CI artifact cells stored under the slot worktree's
  `.rush/p419m/<run>/p419-<kind>-<scenario>-<run>/` directories
  (machine-local paths intentionally not recorded here).
- Small files (`bins.sha256`, `build_identity.txt`, `machine.txt`,
  `status.txt`) were copied byte-for-byte, unmodified.
- `raw.jsonl` and `smoke.jsonl` were streamed through `gzip -n` (original
  file names not embedded, no mtime stored) and saved as
  `raw.jsonl.gz` / `smoke.jsonl.gz`.
- `manifest.sha256` lists SHA-256 digests for every retained file in the
  same directory; verify with
  `sha256sum -c <scenario>/manifest.sha256` from inside a scenario dir.
- Artifacts were treated as untrusted data: contents were never executed.
- Archive created 2026-12-13 as part of task #417b phase 1.
