# Task #222 — adaptive empty-Small retention, round 4

Adaptive retention remains opt-in: `small-pool-adaptive` is not part of `production`. Supporting unit tests cover target growth and decay, floor behavior, the hard ceiling, and actual reuse. Pool admission retains committed payload; eviction/release counts do not imply payload decommit. `dbg_small_payload_decommit_count` counts wrapper calls on the retain path immediately before `os::decommit_pages`, not confirmed OS syscalls; release-followed metadata resets do not increment it. `dbg_force_decommit_retain_for` plus `dbg_is_decommitted_for` remain the explicit OS payload-decommit oracle, distinct from the generic decommit counter; the adaptive test verifies payload decommit while still pooled and reservation release only on drain.

G1's existing `regrow` workload grows mixed allocations, frees every second block, then grows into the holes. For the paired measurement, its runner builds two distinct `g1_wild_judge` binaries from the same source and `sefer` arm, with matching diagnostic features: both measured binaries include `internals` and `bench-internals`, so the measurement-only reuse counter is symmetric. Production OFF without these diagnostic features compiles the counter out and has no counter access. OFF omits only `small-pool-adaptive`, and ON includes it. The actual allocator configuration is selected at compile time by `#[cfg(feature = "small-pool-adaptive")]`: the requested adaptive ceiling is 32 for ON and 0 for OFF. `WJ_SMALL_POOL_ADAPTIVE` does not select allocator behavior and must not determine the reported request; the paired runner sets it only if still needed for metadata. Runtime environment does not select or change allocator configuration. User/kernel ratios are computed from the `user_ms` and `kernel_ms` fields emitted in G1 JSON/raw launches.

The G1 paired runner replaces a custom synthetic probe because it measures the actual G1 decision workload and provides paired A/B/B/A comparisons with matching seed and scale, so a separate workload would add no decision evidence. The intended Linux command is:

```sh
node scripts/p222_g1_regrow_paired.mjs --pairs 20 --seed 1 --scale 0.5
```

The command writes paired-run output and artifacts under `target/p222-g1-paired`. The manual workflow `.github/workflows/p222-g1-paired.yml` (`workflow_dispatch` only) runs it on a hosted Linux runner and uploads that directory as the artifact `p222-g1-paired-<run id>`. The result is recorded in `P222_PAIRED_RESULT.md`: the mechanism is not exercised by this workload and the verdict is NULL.

The adaptive feature remains opt-in. `p222-g1-paired.yml` is not part of the ordinary pull-request path and is never triggered automatically.

## Dated correction (2026-12-03, task #282)

The opening sentence above stated that `small-pool-adaptive` "is not part of `production`". That is no longer true: task #282 promoted the feature into the root `production` bundle (now eight features, ending `large-cache-adaptive + small-pool-adaptive`; config defaults stay 64 segments / 256 MiB for the adaptive fields, baseline 4 / 16 MiB knobs unchanged). The paragraph above is preserved as written because it records the state at the time of the P222 measurement (PR #321, run `46335026804`). The G1 `regrow` NULL verdict itself is unchanged and remains valid for that workload: the mechanism is not exercised by `regrow` (zero pooled-segment reuse in all 80 launches), so promotion rests on different evidence — the measured P276 RP2 remote-free drain workload, whose shape (segments that do become empty and are regrown) is the one this report's §5 identified as the only place the mechanism could matter. No present measurement of G1 `regrow` under the promoted bundle is claimed here.
