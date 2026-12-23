# P658: the wild judge with one code path per arm (measurement tool only)

No library code changed. Nothing is measured yet.

## Why

The run of `P657_JUDGE_SHIFT_RESULTS.md` found that adding arms to
`examples/g1_wild_judge` made the unchanged `sefer_default` 4 to 11 % slower.
All arms shared one `a_alloc` / `a_dealloc` / `a_realloc`, each a `match` on the
arm taken on every operation. The inferred cause is that new arms change the code
around all others.

## What changed

- Trait `ArmAlloc` (`alloc`, `dealloc`, `realloc`), one zero-sized type per arm.
- The timed workload is generic over it; its calls to the arm are direct.
  `arm_entry::select` picks the monomorphised code once, before the timer. The
  untimed `realloc_x2_warm` warm-up is chosen there too.
- Per-arm entry functions are `#[inline(never)]` and hold one allocator's code.
- New record field `dispatch`: `per_arm` or `shared`.
- CLI, arm names, the other record fields, random streams, scenario order, timer
  points and required features are the same.

## Which arms are which

| path | arms |
|---|---|
| per-arm (`per_arm.rs`) | `sefer` (and `sefer_control`), `sefer_default`, `sefer_fast_adv`, `sefer_region_always`, `region_r64`, `region_r64g`, `region_r4m`, `sefer_pool`, `sefer_carve1`, `mi`, `sys` |
| shared (`shared_arm.rs` and the `match` of `dispatch.rs`) | every other arm |

A new arm that a live measurement needs gets its own type; otherwise it falls to
the shared one.

## Comparability

- Not comparable with records of earlier judges: absolute `ns_per_op` of any arm,
  and ratios of a Sefer arm to `mi` or `sys`.
- `ops`, `checksum` and counters are expected to be equal to earlier ones.
- Shared arms read their arm from a static on every operation; compare them only
  with each other, built from the same source.

## What can still differ between arms

- Each arm runs its own copy of the workload code, at its own addresses.
- Existing arm-dependent diagnostics stay: `regrow` reads the pool count for
  `sefer` (diagnostic build), and the sampler checks for the P613 arms.
- The compiler's inlining and layout choices are not fixed by the source; no
  disassembly was made.
- `docs/perf/p644/dump.py` lists `a_alloc` / `a_dealloc`, which is now the shared
  path only.

## Planned check

Two builds of one commit: base without and head with
`RUSTFLAGS="--cfg judge_extra_arms"` (four dummy arms `extra1`..`extra4`, each a
per-arm type and branches of the shared `match`). Arms `sefer_default` and `mi`.
Expected head over base: 0.99 to 1.01.
