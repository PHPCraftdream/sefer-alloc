# P648 results: fewer instructions, no saved registers, and 8 % slower in `wild` on Windows

Measurement, 2026-12-23, task #590. Preregistration `docs/perf/P648_HOT_PATH_PREREG.md`.
Generated tables: `docs/perf/P648_HOT_PATH_DIGEST_WINDOWS.md`, `docs/perf/P648_HOT_PATH_DIGEST_LINUX.md`;
raw records `docs/perf/p648/`. Base `d83f8e21fe3b9593e23bbf7a14448e0a8fdfe423`, head
`674db676f6549fd23f97219bf9dab7519e5fae5f`, both `production-fast`, entry point `sefer_default`,
six hosts per system (runs 51314819910 and 51314826945), all jobs valid.

## Verdict: NO-GO, both changes are taken out

| system | verdict | what decided |
|---|---|---|
| Windows | NO-GO | `wild` head/base 1.0825 [1.0590; 1.1065]; above 1.05 on every one of the six hosts |
| Linux | UNDECIDED | `grow1k` upper bound 1.0174 against 1.015; no point above 1.0054 |

The rule reverts both changes if either system is NO-GO; the second Linux dispatch is not needed.
The other six Windows scenarios lie between 0.9931 and 1.0020.

## What was tried

1. `alloc`: the cold arms outlined, so that the magazine hit keeps no value across a call.
2. `free` on x86-64 Windows: the segment kind compared with immediates instead of the `LANE_PS`
   table; on every target the block offset from the address alone.

CI dumps (runs 51281012933 and 51285420027) show the aim was reached: no push on either path.

## Reading

- The work is the same (operation counts, page faults and lane hits of the diagnostic builds are
  equal to within 0.1 % in `wild`), so the time is spent inside the paths.
- **Not proven:** the likely cause is the new branch on the segment kind. In `wild` a large part of
  the blocks lives in the first segment, whose kind differs, so the branch depends on the data;
  the table had no such branch. Linux keeps the table and shows no loss.
- The two changes were measured together, so this run does not say whether change 1 alone helps.
  That needs its own preregistered run.

Counting instructions did not predict the time here; a hot-path change needs a pair run before it lands.
