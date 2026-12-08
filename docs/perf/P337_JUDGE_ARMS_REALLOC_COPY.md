# P337 large-realloc-copy judge-arms measurement

## Verdict

`bench` means measurement only. No allocator code or default changed, and no production acceleration is claimed. Narrowly, `ThpOrigins::ReallocMoveOnly` with `PayloadPrefix` at the 1 MiB minimum reduces x2-chain timed time versus current `sefer`: in the cold 4 MiB-endpoint cell, the ratio `sefer-realloc-move / sefer` is 0.554–0.580, corresponding to 42.0–44.6% less time for `sefer-realloc-move` than `sefer`; in the warm cell, that same numerator/denominator ratio is 0.503–0.532, corresponding to 46.8–49.7% less time for `sefer-realloc-move` than `sefer`. These are the three run-specific paired estimates in each cell, not pooled estimates. Cold x2 `sefer-realloc-move / mi` is 0.721–1.005; warm x2 `sefer-realloc-move / mi` is 1.132–1.624. The 95% intervals and every run are in the generated [P337 board](p337/p337_board.md).

Broad `UsablePrefix` is host dependent. For example, in `z1m-fresh` the `sefer-usable-prefix / sefer` paired ratio is 1.035 [1.031; 1.040] on run1 (AMD EPYC 9V74) but 0.821 [0.819; 0.824] on run3 (AMD EPYC 7763); run2 (also 9V74) is 0.983 [0.964; 1.002]. These are within-run timed ratios, not a cross-host pooled estimate. Timed-phase medians also show an RSS price in the cold x2 cell on run1: `sefer-realloc-move` RSS delta is 4,432 KiB versus `sefer` at 2,388 KiB, and `sefer-usable-prefix` is 6,476 KiB versus `sefer` at 2,388 KiB. The x1.25 Small chain is unaffected in these data: all three runs' `sefer-realloc-move / sefer` intervals include 1 in both listed x1.25 cells; the chain ends at 96,256 B (~94 KiB), not 1 MiB. The board contains the complete timed-phase medians for faults, system time, RSS and AnonHugePages; interpret those as per-phase evidence, not a production memory guarantee.

P337 did not measure G1 `wild`, `phase`, `large`, `growmix`, or `grow64`, the G1 per-cell RSS criterion (≤ +10% or +64 MiB), or Intel. An owner must decide whether to pursue a default or a separate realloc-move threshold; if so, G1 testing against current `sefer` with those workloads and the memory guard is required. Representativeness is limited: three runs on AMD, with EPYC 9V74 represented twice and EPYC 7763 once; Intel was not sampled. Each reported interval is within-run, uses df 8, and is not a pooled CI.

## Memory and timed-phase faults

In run1's cold x2 cell (`realloc-x2-4mib-copied`), the generated [P337 board's timed-phase medians](p337/p337_board.md#timed-phase-medians) show `sefer` versus `sefer-realloc-move`: minor faults 1,099 vs 588; system time 1,465.5 vs 870 µs; RSS delta 2,388 vs 4,432 KiB; and AnonHugePages delta 0 vs 4,096 KiB. `sefer-usable-prefix` RSS delta was 6,476 KiB. These are timed-phase medians, not general memory bounds.

## Next step

Ask the owner to decide whether to pursue this. If pursued, compare G1 workloads `wild`, `phase`, `large`, `growmix`, and `grow64` against current `sefer`, enforce per-cell RSS ≤ +10% or +64 MiB, and test Intel plus a more repeated AMD type. Use a separate realloc-move threshold rather than changing shared `min_bytes`; do not promote to production until that evaluation is complete.

## What was measured

One probe binary exercised five runtime arms: `sefer`, `sefer-usable-prefix`, `sefer-realloc-move`, `sefer-alloc-only`, and `mi` (mimalloc), across six unchanged P313 cells. The Sefer arms were configured as follows: default: THP Always, 8 MiB minimum, `PayloadPrefix`, `Both`; usable-prefix: THP Always, 1 MiB minimum, `UsablePrefix`, `Both`; realloc-move: THP Always, 1 MiB minimum, `PayloadPrefix`, `ReallocMoveOnly`; alloc-only: THP Always, 1 MiB minimum, `UsablePrefix`, `AllocOnly`. The fully balanced schedule was 9 repetitions × 6 cells × 120 permutations × 5 arms = 32,400 launches per full run.

The strict per-record configuration oracle required requested configuration == resolved configuration == process configuration for the full tuple, with zero configuration-conflict and tuple-conflict deltas. The per-origin activation oracle required exact attempts and submitted bytes in each cell. The reducer validates the per-cell exact expected counts and bytes; run-wide totals are listed in the generated [P337 board's per-run activation table](p337/p337_board.md#activation-totals-per-sefer-arm). There were zero oracle discrepancies in each full run. A separate one-repetition smoke run (3,600 launches, run 48056598706) had zero discrepancies; it is a smoke check, not one of the three full runs.

## Allocator layer under test

Direct `GlobalAlloc` calls on statics through `#[inline(never)]` shims. There is no `#[global_allocator]`; the verdict is limited to the probe entrypoint, not the installed-global API or owning-drop behavior.

The exact comparison tables, run IDs, timed-phase medians, configuration and activation checks are in the generated [P337 board](p337/p337_board.md); the generated [CSV board](p337/p337_board.csv) is also available. These files are generated artifacts, not manually transcribed performance tables.

## Identity and evidence

Measurement branch: `p352y-p337-measure-20261208`; measured HEAD: `6a36cc2b5bf0f2aa2c7331cb300c3b0e99d83101`. The three full-run IDs are `48059967914`, `48059978496`, and `48059945351`; their binary SHA-256 digests, respectively, are `c6748d007c8b12e797aac22e6e85225bf5d1076c7491ba787e91e9625a2fb574`, `37c331a6f25790e41c3152b76b96cb3d01c51acfb09d866977f5ed88860262a0`, and `0241f7fa6e17c28a6278625df6308585210bbfa0a6545566aae08c3130235a2f` (as recorded in the generated board). The main merge is `38764c36`; one source-only difference is removal of a redundant `&` in `println!` (`8ac204a8`), with no behavior change. EV-1 evidence registry additions are separate evidence files and are not part of the benchmark binary. All three hosts used 4 logical cores with THP set to madvise.

## Reproduction (not run locally)

Manual slot: [`slot_g1-leafpool-paired.yml.txt`](p337/slot_g1-leafpool-paired.yml.txt). The following commands are for reproduction only; they were not run for this documentation task:

```sh
cargo build --release --example p337_fault_probe --features production,alloc-stats,bench-internals,internals
python3 docs/perf/p337/p337_driver.py --bin "$OUT/bin/p337_fault_probe" --out "$OUT/data/raw.jsonl" --reps 9
python3 docs/perf/p337/p337_reducer.py "$OUT/data/raw.jsonl" --report "$OUT/p337_report.md"
python3 docs/perf/p337/p337_summary.py --dir "$OUT" --write
python -B -I docs/perf/p337/p337_board.py --write
python -B -I docs/perf/p337/p337_board.py --check
```

The reducer also accepts `--check --report "$OUT/p337_report.md"`; the slot checks both raw and compressed logs and checks the summary. Tier-3 evidence keeps the raw manifest, summary CSV, slot report, and first-40-record excerpt in git; full raw data is in the Actions artifact `p337-slot-<run id>` for 30 days. Verify with `sha256sum raw.jsonl` against `raw.jsonl sha256` in the manifest (and use the compressed-file digest there for the gzip analog). No local-machine paths are part of this record.
