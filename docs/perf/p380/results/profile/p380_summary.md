# P380 profiler-only slot summary (generated in-slot)

This slot owns NO timed campaign, NO paired reducer and NO diagnostic
counters; all section 2.7 diagnostic counters live in the PAIRED slot
docs/perf/p380/p380_paired_slot.yml. All figures below are launch/file
counts only — no Ir, time or ratio is claimed anywhere.

- fp sampled launches (perf.data): 24 (expected 24 = 6 scenarios x 2 arms x 2 reps)
- Callgrind cells (raw .out kept): 12 (expected 12 at scale 0.125)
- flamegraph SVGs: 18 (expected 18 = 12 per-cell + 6 diff)
- address-based disassembly listings: 190
- runs with no resolvable hot addresses (*.not-resolved.txt): 0
- runs with unmatched hot addresses (*.unmatched.txt): 0
