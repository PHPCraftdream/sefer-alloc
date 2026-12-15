# P583 — Sefer versus system allocator standing design

## Preregistered question

On the `ubuntu-latest` Linux hosted runner (the slot template defaults to it and the dispatching launcher passes `runner=ubuntu-latest` explicitly), how does Sefer compare separately against mimalloc and Rust's `System` allocator in corrected wall time and peak resident memory across the seven-scenario G1 standing profile? This is two independent comparisons with separate denominators (Sefer/mimalloc and Sefer/System), from one host and one run; it is not evidence about other hosts, global-allocator installation, or causes. The production judge invocation remains `g1_wild_judge <scenario> <arm> <seed> <scale>`; use `mi` only for the mimalloc comparison and `sys` only for the System comparison.

## Fixed protocol

Scenarios and driver order: `grow64`, `grow1k`, `growmix`, `regrow`, `large`, `wild`, `phase`. There are 7 rounds at seed 1 and scale 1. Every scenario/round has two separate ABBA blocks: `sefer,mi,mi,sefer` and `sefer,sys,sys,sefer`. Alternate comparator-block order by round parity: mimalloc then System for even rounds 0,2,4,6; System then mimalloc for odd rounds 1,3,5. Each comparator has its own two Sefer observations per round and 14 observations per arm; total 392 fresh serial invocations.

Collect exactly one judge JSON object from stdout per invocation. Preserve unmodified stdout as raw output and an ordered JSONL journal; retain stderr separately. Store runner/host and toolchain details, clean-tree status, 40-hex commit and tree IDs, 64-hex executable SHA-256, fixed seed/scale, and a passport recording command, feature set, build and host identity. Reject a dirty tree, missing/invalid provenance, extra stdout, failed invocation, or incomplete ordering. Run the reducer only after all collection finishes; it must never run or dispatch measurement itself.

The slot builds exactly one release `g1_wild_judge` binary with `--features production`; no other feature combination is built. No `WJ_*` or `G1_*` variables are permitted at build or runtime. The ordered comparator blocks are exactly `mi` first on even rounds and `sys` first on odd rounds.

For each comparison, report minimum-of-14 headline values per arm and their ratio. The decision uses corrected `ns_per_op`; calculate historical `ns_per_op_raw` solely to compare with P288 and never apply a decision to it. Each comparison uses its own paired rounds: within a round, pair the two Sefer observations with the two observations for that comparator by taking each arm's mean, then calculate seven log ratios, their geometric mean, and two-sided Student t interval with df=6 and t=2.447. Time parity is exactly upper bound ≤1.10; otherwise report slower. Do not pool Sefer across comparison blocks. `ns_per_op_raw` is reported only for P288 compatibility.

For each comparison, take the median of the 14 integer-byte `peak_rss` observations per arm. Report Sefer/comparator ratio and signed delta in both bytes and MiB. A breach requires both strict conditions: ratio >1.10 and signed delta >64 MiB (67,108,864 bytes). For an even sample count, preserve a median as the exact doubled-byte numerator over denominator 2; cross-multiply exact integers for both strict tests, without float conversion or display rounding. The tests are `10*S > 11*C` and `S-C > 2*64*1024*1024` in doubled-median units. Missing RSS is invalid, never zero. A valid reducer run exits 0 for either decision; malformed/incomplete evidence exits 2; CLI usage errors exit 64.

## Interpretation boundary

No causal explanation, allocator promotion, or runtime/default change follows. `System` denotes Rust's process `System` allocator arm, not an assertion that the judge itself is globally allocated by it. The slot is manual-only and this document/slot template does not authorize a dispatch.

## Evidence

This is a preregistration, not a measurement result. See `docs/perf/p583/p583_slot.yml` and `docs/perf/p583/p583_slot_tools.py` for the manual slot and strict reducer. No slot has been run by this change.
