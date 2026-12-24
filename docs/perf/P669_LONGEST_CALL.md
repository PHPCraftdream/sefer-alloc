# P669 — the longest single call, before and after the work limits (task #611)

**Verdict: PENDING.**

Entry point: the program's `#[global_allocator]` (`SeferAlloc`, `MiMalloc`), as users
install it. The changes are in the owner's allocation path, which this layer calls.

| Scenario | What is timed |
|---|---|
| `large` | 6 rounds of 128 blocks of 6 MiB, all freed, a pause of 9 s, then 2,000 pairs of `alloc` and `dealloc`, each call alone |
| `pool` | the same with 400 MiB of 1 KiB blocks, then 10 rounds of 20,000 blocks |
| `remote-S` | other threads free every block of `S` segments (64 B blocks), then the owner allocates as many; each allocation alone (`rp2_owner_phase_judge`, tail mode) |

Three states of the source: `before` (`d45b5a5ef`), one miss stops at the first segment
with a useful block (`20f75fb78`), and a decay that releases at most about 16 MiB per call.
Each state ran on six GitHub-hosted machines, three with Linux and three with Windows,
three repeats per machine. The states ran on different machines, so compare a state with
the `mimalloc` rows of the same column, not one column with another to a few percent.

## Longest call, ms

The range of the machines' medians of three repeats.

### Linux

<!-- linux-longest -->
<!-- /linux-longest -->

### Windows

<!-- windows-longest -->
<!-- /windows-longest -->

## All timed calls together, ms

### Linux

<!-- linux-total -->
<!-- /linux-total -->

### Windows

<!-- windows-total -->
<!-- /windows-total -->

## Machines

<!-- hosts -->
<!-- /hosts -->

## Reproduce

`.github/workflows/p669_slot.yml` runs one state on six machines. Then
`node scripts/p669_report.mjs --extract <state> <run> <job logs>` writes the raw file and
`node scripts/p669_report.mjs` the tables and `P669_LONGEST_CALL_summary.csv`; `--check`
compares them. Raw: `_raw_p669_base.log`, `_raw_p669_ingress.log`, `_raw_p669_decay.log`.
