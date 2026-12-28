# T701 — preregistration: `large-realloc-growth-room`, the doubling `realloc` chain in `production` (task #701)

Design preregistration only. Nothing here is measured yet; no dispatch, no
archive, no results. Rules fixed before any run: `docs/perf/t701/linux/prereg.json`,
loaded by `docs/perf/p651/p651_report.load_prereg` (same reader as the T697
series `docs/perf/t697/realloc_x2_vs_mimalloc/prereg.json`).

## What the feature is

Opt-in Cargo feature `large-realloc-growth-room`, Linux only, on top of
`production` (not part of `production-fast`). On Linux a growing `realloc`
that moves into Large reserves, at the destination mapping, the next doubling
of the requested size including the header, so the final leg of a doubling
chain (2 -> 4 MiB) no longer moves: the destination already has room.
Qualification: the ordinary Large cache is consulted first, and a
destination served from a cached span takes today's move path unchanged. If
the growth reservation is refused, the ordinary reservation is retried and
the call takes today's move path; a refusal cannot fail the `realloc`
beyond what today's move path already reports. Activation is narrow: only alignments below `SEGMENT` (4 MiB), the non-NUMA
arm, `large-reserved-capacity` off, and the Linux THP policy the default (no
runtime publication, no nondefault tuple) — under any other policy the
ordinary reservation is used. The ordinary prefix receives the same advice as before. No advice is issued
on the extra tail or on in-place growth.

## Commits and arms

One commit, one tree: the task-#701 patch applied on
`14139dd6ccc8ef172f32e353b302527b356cf00d` (`origin/main`, merge of PR #702).
Both arms build from that same patched commit, differing only in feature
flags:

- arm `base`: `production` with `large-realloc-growth-room` OFF,
- arm `head`: `production` with `large-realloc-growth-room` ON,
- arm `mi`: mimalloc.

The feature-off build must behave like `production`.

## Scenarios (7)

| # | scenario | role |
|---|---|---|
| 1 | `realloc_x2_warm` | target |
| 2 | `realloc_x2_cold` | guard (informational) |
| 3 | `realloc_x1p25` | guard (informational) |
| 4 | `vecgrow` | guard (informational) |
| 5 | `large` | guard (informational) |
| 6 | `phase` | guard (informational) |
| 7 | `wild` | guard (informational) |

## Rule

- kind `opt-in`; the decision criterion is `realloc_x2_warm` `head/mi`,
  evaluated per CPU class (see below): pooled point <= 1.10 AND the upper
  bound of the pooled interval <= 1.10 — pooling only WITHIN one class's
  reps, never across the two classes.
- `memory: reported` — memory is printed, never gates the word.
- guards: under `kind: opt-in` the reader (`p651_report.rules`) judges only
  the target; `realloc_x2_cold`, `realloc_x1p25`, `vecgrow`, `large`, `phase`
  and `wild` are run and reported `head/base` but do not change the word.
- seeded control `job-geomean`, seeds `1,3,5,7,9,11,13,15`, exactly one run
  (`max_runs: 1`), CPU classes `AMD EPYC 7763 64-Core Processor` and
  `AMD EPYC 9V74 80-Core Processor` — identical to the T697 x2 prereg.
- **Verdict is per CPU class, never pooled across classes:** the decision
  criterion above is evaluated separately on the 7763 run and on the 9V74
  run, and each class gets its own word. The overall verdict is the
  conjunction — the feature ships only if BOTH classes pass; one class
  passing and one failing is a per-class split, reported as such, not a GO.

## Activation counters

The judge's `realloc_counters` block (P405 schema, one record per rep; same
counter names in every arm) must show the feature actually active as HEAD
MINUS BASE deltas per rep before any verdict is read:

- `realloc_inplace`: one MORE in-place growth than base (the final
  2 -> 4 MiB leg now grows in place; the other 15 legs are unchanged),
- `realloc_move_dest_large_realloc_move`: ONE FEWER Large move destination
  than base (the final leg does not move),
- `realloc_move_bytes`: 2 MiB (2,097,152) FEWER copied bytes than base (the
  final leg no longer copies),
- `realloc_calls`: 16 per rep in both arms (every leg counted, unchanged),
- `seg_reserved` / `seg_released`: the counters FREEZE on the FINAL 2 ->
  4 MiB step only — that step commits into already-reserved room (on a
  cached destination the fix extends `span_usable` in place), adding no
  mapping and releasing nothing; it does NOT mean the reservation total is
  flat across the whole chain — fresh Large move destinations in head still
  reserve the doubled growth room (~4 MiB extra VA each). Legs below 2 MiB
  may move and reserve ordinary mappings in both arms. The test
  `tests/t701_large_realloc_growth_room.rs` asserts the final step directly.

A run whose head/base deltas do not show this pattern is void, not a data
point.

## Status

Not yet measured; no speedup is claimed. README feature-table row and the
CHANGELOG `perf(opt-in)` entry record the same status. This worktree adds no
dependency, no version change and no machine-specific path.
