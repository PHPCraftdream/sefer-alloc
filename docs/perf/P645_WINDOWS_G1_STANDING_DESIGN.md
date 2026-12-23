# P645 — standing of `production` and `production-fast` against mimalloc on Windows: design (preregistered before any data)

Task #590, stage S1 of `P644_WINDOWS_GAP_PLAN.md`. Measurement only: no runtime code, feature or default changes.

## 1. Why and question

No Windows timing exists after 26 November, while the Linux series (P627, P638) ran on newer code. Before changing code we measure.

**Questions (one verdict each):** does `production` meet the G1 goal against mimalloc 0.1.52 on Windows, and does `production-fast`?

## 2. Arms and builds

| arm | build | judge arm | role |
|---|---|---|---|
| `prod` | A: `production` | `sefer_default` | candidate |
| `prod_control` | A, same binary | `sefer_default` | host-noise anchor |
| `fast` | B: `production-fast` | `sefer_default` | candidate |
| `mi` | A | `mi` | comparator |

Entry point, as in P638: the `GlobalAlloc` methods of a static `SeferAlloc` called by `examples/g1_wild_judge`, not an installed `#[global_allocator]`. No timed build has `internals` or `bench-internals`. Host: GitHub `windows-latest`, x86_64 MSVC, release profile (thin LTO, one codegen unit), MSVC `link.exe`.

## 3. Collection

Seven scenarios, 12 rounds, one link order per round, seed 1, scale 1. A round is a 4x4 Williams square taken twice (32 launches, 8 per arm): inside a square every arm follows every other arm once, every arm holds every block position twice per round, and no arm follows itself anywhere in a round. The arm that takes each symbol rotates with the round. 2688 fresh processes per job; before them every one of the 24 binaries is started once, untimed. One job is one host and one CPU class.

The runner (`p645_runner.py`) starts each process with only `SystemRoot`, `SystemDrive`, `PATH`, `TEMP`, `TMP` and reads from its handle after exit: `GetProcessTimes`, `QueryProcessCycleTime`, `PeakWorkingSetSize` and `PeakPagefileUsage` (peak commit). A launch whose final peak working set is below the value the judge printed before exit is refused. Time is the judge's `ns_per_op`.

Expected job length: 45 to 55 minutes (builds 10 to 15, relinks about 3, about 23 of timed work at the speeds of J9 plus 5 to 10 of process start and exit); an estimate, not a measurement. Timeout 150. Artifacts are kept 30 days.

## 4. Link orders

`link.exe` has no section shuffling and `/ORDER` cannot order static functions. Instead `p645_layout.py`:

1. builds A and B once each, with a batch file as the rustc linker that copies every linker input (objects, `.rlib`, `.lib`) and then runs the real `link.exe`;
2. for seeds 1 to 12, renames in the copies every code section `.text` or `.text$mn` (mimalloc's C objects included) to `.text$xy` and relinks with `/MAP`; no recompilation. The linker sorts grouped sections by the suffix after `$`. `xy` is two of `0-9a-z` from a hash of the seed and the section's leader symbol, so duplicate COMDAT copies get the same name. The new name has 8 bytes and fits the header field: no offset or size changes, no string table edit; the section symbol is renamed with it.

Round r uses seed r for all arms. The order is proven from the `/MAP` file, not from file hashes (they also differ by timestamps): the symbol order differs between all 24 binaries, and at least 99 % of adjacent function symbols whose suffix is known (at least 500 pairs) are in non-descending suffix order. A wrapper that had no effect would give about 50 %.

**Unproven until the trial:** that rustc runs the batch file with the MSVC environment; that `link.exe` accepts the renamed COMDATs and sorts them as stated; the `/MAP` and `dumpbin` text formats. Checked without linking: the patcher rewrites real MSVC `cl` and LLVM objects from this repository's build directory (987, 113, 1024 and 1945 sections) and `llvm-objdump` still reads headers and symbols. Members that are LLVM bitcode are left alone and counted (`link.exe` cannot read them, so they are never linked code). If the trial shows that the method does not work, the replacement (a seeded `-C` codegen option or a per-round padding object) is a dated amendment before the first series dispatch.

## 5. Census and stop classes

Ten dispatches with a note starting `census` record only CPU, OS build and image. **Rule, fixed now:** a CPU class is a stop class if at least 2 of the first ten census jobs (by run id) have it (share at least 20 %). All census runs come before the first series dispatch. Their rows are committed as `results/census.tsv` (`p645_tools.py census`). If no class reaches the share, the series is not started and this design is amended.

## 6. Estimators, cell rules, verdicts

Those of P627 and P638, computed by the same code (`p645_tools.py` imports `p638_tools.py` and through it the P627 and P626 modules):

- Time per scenario: per round the mean of the arm's eight launches over the mean of mi's eight; geometric mean of the 12 ratios with a two-sided 95 % Student-t interval. A cell passes when the upper bound is at most 1.10.
- Memory, on peak **working set**: medians of the 96 launches per arm; a violation is ratio above 1.10 and more than 64 MiB. Peak commit is printed beside every such number and has no verdict.
- Anchor: the `prod_control`/`prod` geometric mean must lie in [0.94, 1.06], else the time cell of that job and scenario is excluded (both candidates).
- Per CPU class, scenario and axis: the first three valid jobs in run-id order; P if all three pass, F if any does not. Classes are never pooled for a verdict.
- Stop when every stop class has three valid jobs in every scenario, or after **40** series dispatches. No verdict and no ratio of the series is printed before that.
- **Verdict, per candidate:** MET if every cell of the stop classes is P and no evaluated class has an F; NOT MET if any evaluated class has an F; otherwise NOT SHOWN.
- **Count, beside each verdict:** stop-class scenarios where the arm is strictly faster, that is, the upper time bound is below 1.00 in each of the three selected jobs.

## 7. Trial

One dispatch with a note starting `trial`; never evidence, not counted. It proves the tooling and prints the interval half-widths of `prod`/`mi` and `fast`/`mi`. If any exceeds 5 %, rounds are raised (24 rounds, 24 link orders) by a dated amendment before the first series dispatch. No rule is changed because of the trial's ratios.

**Done (2026-12-23), never evidence:** run 51270509755, Xeon 8573C, 29 minutes, from a throwaway branch with a push trigger. The link orders are distinct and proven (732 of 732 pairs in order), retention acts, and the largest half-width is 2.1 %, so 12 rounds stay. One fix followed: the machine step reads single registry values, because PowerShell fails on the whole key.

## 8. Reported without a verdict

`fast`/`prod` time per class; process CPU time (user + kernel) and cycles; end working set; peak commit; share of slow launches (above 1.15 x the median of job, scenario and arm) of `fast` and `prod` in `phase` and `wild`, with the P632 trigger (5 percentage points).

## 9. Which runs count and VOID

The rules of P627 sections 8.5 and 8.6, as in P638 section 6: only attempt 1 is evidence; census and trial notes never count; the series commit is the head commit of the series dispatch with the lowest run id, and a job from another commit, tree, lock file or rustc is VOID; every series run in `dispatches.tsv` counts toward 40; no run is cancelled, deleted or left out because of what it shows. All series runs are dispatched from one tag that is not moved. If the series commit cannot produce a valid job, it is restarted only by a dated amendment written while no valid job exists.

## 10. Activation evidence in every job

A job is VOID if any of these fails, or a record oracle fails (operation count, checksum, compact layout, complete grid, right binary in every launch).

| what | evidence |
|---|---|
| feature composition | `Cargo.toml` lines: `production-fast` holds `production`, `small-lane-batch`, `peak-retention`; the `production` line holds none of the candidate features |
| write prefetch compiled in B only | `dumpbin /disasm` of all 24 binaries, instructions mapped to symbols through `/MAP`, mimalloc's objects left out: no `prefetchw` in any A binary, at least one in every B binary; the holding symbols are recorded in `layout_stats.jsonl` |
| retention policy runs | a diagnostic build of B (`production-fast internals bench-internals`, no time taken) runs `grow64` and `wild` with `sefer_default`: record `p637` shows `on`, limit 256 segments, budget 768 MiB, no config conflict; pool share above zero in `grow64` |
| retention acts in the timed binaries | `grow64`: median end working set of `fast` at least 1.5 x that of `prod` |
| layouts are distinct and real | section 4 |

Two limits, stated openly. Windows has no Callgrind, so unlike P638 there is no proof that the prefetch **executes**, only that it is compiled. The 1.5 bound comes from Linux values; on Windows it is untested, and the trial shows whether it holds.

## 11. Check of the rules on old data (not evidence)

`p645_replay.py`, run before freezing, on the 40 packed P638 jobs (Linux; the census stand-in is the classes of the first ten series runs, peak RSS stands in for commit): the anchor excludes 0 of 280 job-scenario cells; `fast`/`mi` equals the P638 digest exactly. The stand-in gives stop classes 6973P-C (2 of 10), 6975P-C (3) and 8370C (2); they were not all covered when this check used a cap of 30, and both candidates still get a verdict (NOT MET, from cells that are F). So the rules produce a result when the cap is reached; MET needs coverage, and a short census can name a class that the series then draws rarely, which ends in NOT SHOWN if nothing fails.

## 12. Limits

Single-threaded scenarios, hosted Windows x86_64 runners; not the owner's machine, not an installed global allocator. Up to 56 cells per candidate and no multiplicity correction. Peak working set does not include committed memory that was never touched.

## 13. Files

`docs/perf/p645/` (`p645_tools.py`: order, identity, run, collect, reduce, census, pack, digest, selftest; `p645_runner.py`; `p645_layout.py`; `p645_selftest.py`; `p645_replay.py`) and `.github/workflows/p645_slot.yml` (manual only).
