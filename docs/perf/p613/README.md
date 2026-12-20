# P613 slot package (`docs/perf/p613/`)

Task #524 (parent #502). Manual-only, DOCS-TREE ONLY slot implementing the
preregistered boundary arms of
`docs/perf/P613_PEAK_RSS_RETENTION_SHARE_DESIGN.md` (SS2-SS3): one CI job,
one VM, six arms, six scenarios, serial ABBA blocks. Nothing here is
measured or dispatched; no `results/` exists until an owner dispatches the
slot. Owner decisions (2026-12-20): "measure the difference; a 10%
difference is already a good difference; every flag ships with detailed
documentation" — operationalized by the design-SS3 substantiality rule
below.

## Files

- `p613_slot.yml` - the slot workflow (copy verbatim to a one-shot branch's
  `.github/workflows/g1-leafpool-paired.yml` and `workflow_dispatch`; never
  merge the copy).
- `p613_slot_tools.py` - validate / reduce / `--selftest` (stdlib only;
  `python -B -I`). The time estimator (GM of per-round block-mean log
  ratios with a 95% Student-t df=6 interval), the dual memory rule, and the
  fail-closed raw-file parser (`parse_raw`/`absorb`, the P730/P610
  raw-file contract) are IMPORTED from the frozen
  `docs/perf/p610/p610_slot_tools.py` (which imports the frozen P608
  tools). The design-SS3 substantiality rule and the outcome letters are
  P613's own, frozen BEFORE any data.
- `p613_slot_shell_emul.py` - runs the REAL yml collection block against
  synthetic judge outputs of all six arms in a temp sandbox (cargo-free
  stub; `python -B -I` works because `--emul` loads the emulator by path).
- `fixtures/` - synthetic selftest journals (see `fixtures/README.md`).

## Arms and configurations (design SS2.1, exact values)

| arm | configuration (judge-side constants, `examples/g1_wild_judge/p613_stack.rs`) |
|---|---|
| `sefer` | the production default (features `production`; the judge's `SEFER` static, unchanged) |
| `sefer_lean_pool` | the EXISTING P610 arm itself — its config, static and oracle live UNTOUCHED in `p610_stack.rs` (nothing duplicated, nothing modified; the anchor blocks run through the very same P610 dispatch) — within-run outcome-D anchor only, NOT a re-sweep |
| `sefer_lean_large` | the EXISTING P610 arm itself (`budget_bytes(64 MiB) = headroom_bytes(64 MiB)`), likewise untouched — within-run outcome-D anchor only |
| `sefer_cache_off` | the EXACT baseline `sefer` cache/pool chain (the `CACHE_BASE_CONFIG` pattern incl. the `WJ_SMALL_POOL_ADAPTIVE_OFF` pin) + ONLY `.budget_bytes(0)` — a stored `Some(0)` = "cache nothing": every Large deposit is released to the OS (`crates/core/sefer-policy/src/large_cache_config.rs`, `budget_bytes` doc) |
| `sefer_pool_off` | the baseline chain + ONLY `SmallSegmentPoolConfig::new().pool_segments(0).pool_byte_cap(0)` — either baseline knob resolving to zero disables the pool ENTIRELY, adaptively included (`small_segment_pool_config.rs`: the adaptive hard ceiling "is forced to zero when EITHER baseline knob resolves to zero") |
| `sefer_floor` | BOTH off (`.budget_bytes(0)` + pool zeros) — the retention CEILING: whatever remains above the comparators is the structural residual |
| `sys` | Rust `System` (memory-rule comparator) |
| `mi` | mimalloc (owner-chosen memory gate) |

NOTE: `Arm::SeferOff` (`sefer_off`) is the pre-existing THP-mode arm — the
new names deliberately avoid it. No allocator code (`src/**`,
`crates/**`), no feature, no default and no Cargo.toml change is involved.

## Preregistered build deviation (frozen before data; the P610 precedent)

`cargo build --release --example g1_wild_judge --features
production,internals,bench-internals` instead of P608's pure `production`:
the R26-4 readbacks and the inverted R30-8 counters are compiled only
under `internals + bench-internals`. `production`'s composition
(`Cargo.toml:561`) is unchanged; the identity features string is exactly
`production internals bench-internals` and the compact-on payload-start
8192 B oracle still applies to every sefer-family record.

## Grid (frozen before data)

6 scenarios (`growmix regrow large wild phase grow1k`) x 7 rounds x 2
comparators x 6 ABBA arm blocks x 4 records = **2016 records**. Per round
the comparator order alternates ((mi,sys) even rounds, (sys,mi) odd); per
comparator the SIX arm blocks run in the fixed order `(sefer,
sefer_lean_pool, sefer_lean_large, sefer_cache_off, sefer_pool_off,
sefer_floor)`, each block `(arm, comp, comp, arm)` with BLOCK-LOCAL
positions 1..4, numbered 1..24 within the round+comparator group (the
P730/P610 collection contract; `order.txt` carries the ABBA BLOCK arm).
Per-arm-per-comparator cardinality is 14 records per scenario (df=6).

## Oracles (design SS2.3; enforced fail-closed by the tools AND the judge)

- R26-4 (config): every boundary record must carry `p613_stack` with the
  REQUESTED constants (read from the config resolver) and the RESOLVED
  readback, plus `config_conflicts_delta == 0`.
- INVERTED R30-8 (mechanism): the off-arm must PROVE the reduced-retention
  behavior BEFORE any JSON — cache arms (`sefer_cache_off` /
  `sefer_floor`): resolved `saved_budget == Some(0)`, post-run
  `cached_used == 0` (freed Large NOT retained) and
  `p381_large_cache_hits_delta == 0` in EVERY scenario; pool arms
  (`sefer_pool_off` / `sefer_floor`): resolved pool cap == 0, adaptive
  ceiling == 0, and `small_pool_reuses_delta == 0`. The judge dies exit 2
  on any mismatch; the tools mark the run VOID.
- POSITIVE bind evidence for the pool-only arm: the pool readbacks are 0
  BOTH for "pool off" AND for "no Sefer heap bound", so a bare 0 proves
  nothing; `sefer_pool_off` must ALSO carry `resolved_cache` (the
  SAME-heap `dbg_current_large_cache_runtime_config` readback) with the
  RESOLVER-DEFAULT budget — it exists only if the workload actually bound
  an owned Sefer heap. The floor arm proves bind through its cache half.
  Softening that stays in place regardless: static per-arm dispatch, one
  scenario per process (first-config-wins), `config_conflicts_delta == 0`,
  and `seg_reserved_delta`/`seg_released_delta` differing from `sefer` as
  an indirect activation sign.
- Live bytes (design SS2.3): `live_bytes` (the sampled maximum of
  `Run.live` over the EXISTING `sample_smaps` boundaries + one post-timer
  read, published ONLY on `p613_stack` records) must be > 0. The
  observation is ARM-GATED (`scenarios.rs::sample_smaps` calls
  `p613_stack::observe_live` only under `is_p613(run.arm)`), so non-P613
  arms keep ZERO new work at the sampler points; P613's own window
  carries one enum-predicate branch plus one atomic max per sparse sample
  point, IDENTICALLY on every P613 arm, and the slot compares only
  within-run cells. VmHWM is continuous while these are sampled points,
  so `live_bytes` can UNDERESTIMATE live-at-peak and every retention
  share derived from it is an upper bound. This was judged SUFFICIENT for
  the slot: every scenario samples at its live peak (grow/fill peak,
  `free_all` live peak before any free, phase boundaries) and the counter
  itself already exists.
- Lean anchors keep their `p610_stack` oracles unchanged (validated by the
  frozen p610 checker, imported).

## Decision criteria (design SS3, frozen BEFORE data)

- **Substantial** (per scenario, boundary arm vs `sefer`, both comparator
  block pairs): median peak lower by >= 10% AND >= 16 MiB (the 16 MiB is a
  NOISE GUARD only; 64 MiB is deliberately NOT used here — it would
  suppress a real 10-50% win at `wild`'s 115 MiB peak).
- Outcome letters: **A** — an axis (`sefer_cache_off` / `sefer_pool_off`)
  substantial in >= 2 breaching scenarios, or in 1 scenario with the OTHER
  axis substantial somewhere: order the flag design/implementation (SS3.7.1
  cache axis / SS3.7.2 pool axis), each with the SS3.5 Documentation plan;
  **B** — substantial in exactly 1 scenario on 1 axis: a narrowly scoped
  flag per the addendum; **C** — nothing substantial anywhere: no
  retention flag; search moves to a different lever class; **D** — a
  boundary arm is substantial somewhere its SAME-AXIS P610 anchor
  (`sefer_lean_large` for cache, `sefer_lean_pool` for pool) is not (form
  a), OR `sefer_floor`'s median peak is WORSE (higher, outside the 0.05%
  arm-to-arm noise band — the design names no numeric tolerance, so the
  observed band the 16 MiB guard is calibrated against is used as
  "indistinguishable") than a single-axis boundary's (form b): stop and
  reconcile WITHIN this run before any flag work.
- **H3 artifact guard** (design SS1.1 H3, a WARNING line in the reduction,
  NOT a new letter): if any boundary arm LOWERS the `grow1k` control
  peak, the reduction marks it explicitly as a structural artifact, not
  retention. `sefer_floor` is the
  combined ceiling of both axes and never counts as a second mechanism of
  its own. **No outcome changes any default.**
- Dual memory rule vs sys/mi and the time columns are INFORMATIONAL
  (the estimator caveat: the t-interval is the slot's, not the owner's
  pairwise wording; `sefer_cache_off`'s time column is an UPPER bound of
  the SS3.7.1 flag cost — the arm also destroys slot reuse, unlike the
  flag). The `gap closure` column is `(sefer_med - arm_med) /
  (sefer_med - sys_med)` on the sys blocks.
