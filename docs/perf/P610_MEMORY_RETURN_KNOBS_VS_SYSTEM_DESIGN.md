# P610 — Closing the sefer-vs-System peak-RSS gap by configuring the existing memory-return engine (design)

Task #502 (parent of #511/P608 and #517/P609; the #502 slot itself). **Design-only: no measurements, no code change, no dispatch, no runtime or default change.** This document inventories every existing memory-retention/return knob, maps them (as hypotheses) onto the five `sys`-breaching scenarios of P608, names the gaps where no existing knob exists (flag proposals, form only), and pre-registers the P610 slot BEFORE any data. No allocator code was executed locally; nothing outside this file was modified.

## 0. Entry point under test

Direct `GlobalAlloc` calls through `examples/g1_wild_judge.rs` — the same layer as every P608 arm ("Direct `GlobalAlloc` calls through `examples/g1_wild_judge.rs` — NOT the installed `#[global_allocator]` chain", `docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md:13`). Every conclusion and every proposed arm here applies to that judge layer only. The judge's sefer arms are configured by compile-time `LargeCacheConfig`/`SmallSegmentPoolConfig` constants in `examples/g1_wild_judge/arm.rs` (e.g. `SEFER_CACHE1G_CONFIG`, `arm.rs:153`); the judge reads NO env vars and NO command-line arguments at runtime (verified: no `std::env`/`args` use in `examples/g1_wild_judge.rs`), except the existing compile-time build toggle `option_env!("WJ_SMALL_POOL_ADAPTIVE_OFF")` (`examples/g1_wild_judge/arm.rs:126-136`).

## 1. Question and owner decision

P608's preregistered outcome was A vs `mi` (no breach in any scenario; `docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md:86-88`). Separately, under the owner's session rule (memory breach iff ratio > 1.10 AND delta > 64 MiB against BOTH comparators), the dual rule BREACHES against `sys` in five scenarios: `growmix` 1.1461 / +156.4 MiB, `regrow` 1.1488 / +80.7, `large` 25.2256 / +505.2, `wild` 3.2248 / +79.7, `phase` 1.5848 / +109.3 (`P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md:106,108,110,112,114`). It does NOT breach in `grow64` (0.8775 / −172.8) or `grow1k` (1.0008 / +0.9) (`:72,74`).

The owner's 2026-12-19 decision (relayed by the parent task): the memory gate is mimalloc (P608 = A, no violations); the comparison with Rust System is addressed by CONFIGURATION — "we have a smart engine with flags: how fast to give memory back and up to what threshold; it is all thought through and configurable; if needed, additional config flags can be added". P608's own confound note is the standing hypothesis this design tests by configuration: "`sys` (Rust System) returns memory to the OS immediately; a higher sefer-vs-`sys` peak reflects MEMORY-RETENTION POLICY, not a proven defect — this is a HYPOTHESIS marker, not a conclusion" (`P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md:225`). This design never changes a default; any lever that wins one axis and loses another goes under an opt-in flag/profile value, and the "System-like peak" configurations are opt-in recipes.

## 2. Inventory of existing memory-retention / memory-return knobs

All items are read from the current worktree. "not measured" means no committed report attaches a time figure to that knob in the cited scenario; quoted figures carry their file:line.

| # | Knob | Defined at (code) | Default | Units | What it holds back / returns | Documented behavior (doc cite) | Measured time cost |
|---|---|---|---|---|---|---|---|
| 1 | `LargeCacheConfig::headroom_bytes` | `crates/core/sefer-policy/src/large_cache_config.rs:99` (`DEFAULT_HEADROOM_BYTES`) | 256 MiB per heap | bytes | Decay floor: cached Large bytes above this are given back by decay ticks | "Anti-thrash floor — the decay step does NOT release bytes below this level" (`README.md:694`) | LowHeadroom 16 MiB costs a 12.5-percentage-point hit-rate loss vs 256 MiB (`README.md:251`, R30_6); large time vs mi at `large` 0.5506 [0.5462; 0.5550] under the default floor (`P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md:186`) |
| 2 | `LargeCacheConfig::budget_bytes` | same file, `Option<usize>` field; extended-cache default 1×256 MiB documented at `:127-143` | `None` (unbounded); `0` disables the cache | bytes, hard per-heap ceiling | Hard cap: a free that would exceed it FIFO-evicts oldest cached spans; `0` = nothing cached | `README.md:645,693` | Cache-off side: without slots/space, 128×16 MiB churn re-faults — 47.6× (Windows) / 63.1× (Linux) vs mimalloc, J11 (`README.md:656-658`); cache1g/cache2g vs mi on `large_dense` 2.4577 / 2.3134 (`README.md:322-323`) |
| 3 | `LargeCacheConfig::decay_interval_ms` | `large_cache_config.rs:102` | 1000 ms | ms | How often a due tick releases a fraction of the excess | `README.md:695` | not measured as a sweep in a committed report |
| 4 | `LargeCacheConfig::decay_rate_percent` | `large_cache_config.rs:105` | 10 % (clamp [1,100]) | % of excess per tick | Fraction of excess released per due tick; 100 = flush all excess in one tick | `README.md:696` | not measured as a sweep in a committed report |
| 5 | `LargeCacheConfig::mode` (`LargeCacheMode`) | `large_cache_config.rs` (`mode` field); `IdleRelease` gated by feature `large-cache-idle-release` | `Lazy` (event-driven, no background thread) | enum | `IdleRelease`: owner-idle Large-cache release (opt-in, NOT production) | `README.md:707`; feature row `USER_FLAGS_AUDIT.md:121` ("P422 measurement, no GO") | P422: measured, no GO (no committed default recommendation) |
| 6 | `SmallSegmentPoolConfig::pool_segments` / `pool_byte_cap` | `crates/core/sefer-policy/src/small_segment_pool_config.rs:174-177` | 4 segments / 16 MiB per heap; `Some(0)` disables the pool (`:130,139`) | count / bytes | Hysteresis pool of emptied 4 MiB small segments kept committed | `README.md:647,710-711` | `Throughput` (8/32) ~22 % lower elapsed on a churn-with-teardown workload, R27_4 (`README.md:236`); its cost ~+8 MiB/heap retention, R27_3 (`README.md:236`) |
| 7 | `adaptive_pool_segments` / `adaptive_pool_byte_cap` (feature `small-pool-adaptive`, in `production`) | `small_segment_pool_config.rs:182-187` | 64 segments / 256 MiB per heap | count / bytes | Adaptive retention CEILING toward which emptied segments are kept; baseline knobs do NOT cap it | `README.md:238-244,647` | pool-cap sweep measured RSS-neutral, R26_1 (`CLAUDE.md:768-770`) |
| 8 | `depot_budget_bytes` (feature `fastbin` + `alloc-decommit`, in `production`) | `LargeCacheConfig` field (README Parameters) | 1 MiB per heap (+ fixed 241,408 B floor) | bytes | Full magazines of freed small blocks parked above the floor | `README.md:648,697,752` | not measured as a sweep in a committed report |
| 9 | `route_pin_cache_slots` (`alloc-xthread`, process-wide) | `LargeCacheConfig` field; read-back `RoutePin::dbg_route_pin_cache_slots` | 32 slots (≈ 0.29 MiB/slot per freeing thread) | count | Per-thread cache of route descriptors for foreign frees | `README.md:649,698,753` | not measured as a sweep in a committed report |
| 10 | `Profile` small-pool axis (`SmallPoolPolicy`) | `crates/core/sefer-policy/src/policy/profile.rs` | `Default` = (4, 16 MiB) | preset | `Throughput` = (8, 32 MiB) baseline-only; adaptive ceiling unchanged | `README.md:231-244` | see row 6 |
| 11 | `Profile` large-cache axis (`LargeCachePolicy`) | same file | `Default` = 256 MiB floor | preset | `LowHeadroom` 16 MiB / `Trimmed64MiB` 64 MiB / `DiverseTurnover` 256 MiB + extended slots | `README.md:246-254` | `Trimmed64MiB`: full hit-rate parity at a 64 MiB working set (~34–37 MiB/heap vs ~238–241 MiB/heap post-drain floor), breaks beyond the boundary at 128 MiB/288 MiB bursts (`README.md:252`, R30_6/R29_13/R31_1) |
| 12 | learned adaptive Large retention (`large-cache-adaptive`, in `production`) | `crates/core/sefer-alloc-core/src/alloc_core/large/large_cache_adaptive.rs` | on under `production`; opens up to 256 slots; keeps headroom + learned extra bounded by recent peak live Large bytes | adaptive | Mistake-driven retention above the floor | `README.md:666-673` | J14 C2 warm 2 GiB rounds at mimalloc speed 0.96–1.17 with it vs 27–67× without (`README.md:673`); promotion P217 |
| 13 | THP knobs: `huge_page_after_segments` (default 1), `huge_page_mode` (Linux `Always`), `huge_page_block_min_bytes` (8 MiB), `huge_page_budget_bytes` (0 = unlimited), `huge_page_gradient` (`CAUTIOUS`), `huge_page_extent` (`PayloadPrefix`), `huge_page_origins` (`Both`), `huge_page_realloc_min_bytes` (`None`) | `large_cache_config.rs` fields + `crates/core/sefer-policy/src/policy/large_thp*/` | see README Parameters | bytes/enums | THP advice extent/budget; `huge_page_after_segments(0)` never advises small segments (up to 2 MiB extra RSS per lightly used segment) | `README.md:650-652,699-706` | CF3 threshold sweep ran at default 16; evidence FOR default 1 is P281 (`USER_FLAGS_AUDIT.md:55`); sparse-`large` RSS guard note `USER_FLAGS_AUDIT.md:69` |
| 14 | `SeferAlloc::trim_current_thread()` | `src/global/sefer_alloc/diag.rs:553` | manual call | API | Returns the calling thread's large cache, pool and parked magazines at a known point | `README.md:661-664`; measured caller-driven result `docs/design/R30_7_TRIM_SCAVENGE_API_DESIGN.md` | trim RSS win cited in README Memory policy; judge scenarios never call it |
| 15 | `SeferAlloc::start_maintenance()` | `src/global/sefer_alloc/maintenance/maintenance.rs:48` | manual, process-lifetime worker | API | Reclaims heaps no thread currently owns; does not touch live threads' caches | `README.md:663-664` | not measured for RSS in a committed G1 report |
| 16 | Feature `alloc-decommit` (+ `primordial-lazy-commit`, `alloc-segment-directory`) | root `Cargo.toml` `[features]`; `production` list at `Cargo.toml:561` (`P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md:27`) | `production` includes all | feature | Enables the decommit/return paths; `primordial-lazy-commit` commits primordial memory lazily | feature matrix `USER_FLAGS_AUDIT.md:116,137` | `small-segment-lazy-commit` (opt-in sibling, NOT production) measured 50–75× syscall cost, R8-10 NO-GO (`USER_FLAGS_AUDIT.md:138`) |
| 17 | Judge-side compile-time lean toggle `WJ_SMALL_POOL_ADAPTIVE_OFF` | `examples/g1_wild_judge/arm.rs:126-136` | unset (adaptive ceiling 32/32 MiB in the judge's base config) | build env | Judge-only precedent for a lean-pool arm set entirely through public config builders | judge source | P422-era judge machinery; not a shipped knob |
| 18 | Read-back / activation oracles (reference only, not knobs) | `SeferAlloc::dbg_current_pool_cap()`, `dbg_current_depot_overflow()`, `dbg_current_large_cache_budget()`, `RoutePin::dbg_route_pin_cache_slots()`, `LargeCacheConfig::dbg_resolved_*`, `config_conflicts_total()` | — | diagnostics | Prove the RESOLVED config per arm (R26-4 evidence class) | `README.md:764-769`; rule `CLAUDE.md:728-771` | — |

First-config-wins semantics bind all of the above: per-heap settings are fixed when a thread's heap is first created; a recycled heap keeps its settings and a conflicting request is counted by `config_conflicts_total()` (`README.md:760-762`). Retention is per heap and multiplies by live heap count (`README.md:659-660`).

## 3. Mapping the five `sys` breaches onto retention mechanisms (hypotheses, not measured)

Every attribution below is a HYPOTHESIS grounded in code/doc citations only; P608 explicitly did not investigate causes (`P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md:233`). The control facts: sefer `end_rss` is far below sys's in several scenarios (e.g. `regrow` sefer end 193.9 MiB vs sys 526.3 MiB, `P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md:208-209`), i.e. sefer EVENTUALLY returns memory — the gap is concentrated at PEAK, consistent with retention-then-decay policy rather than never returning.

### 3.1 `large` (25.2256 / +505.2 MiB; sys median peak 20.9 MiB)

- Mechanism (hypothesis): the Large-segment cache. Freed Large blocks (whole 4 MiB segments above ~253 KiB) are retained up to the 256 MiB `headroom_bytes` floor plus learned adaptive extra, per heap (`README.md:644,750`); decay releases only 10 % of excess per 1000 ms tick (`README.md:695-696`). The judge's `large` burst far exceeds sys's 20.9 MiB peak, so the excess is almost certainly cache-held committed segments. sys frees each block back to the OS immediately (hypothesis, per `P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md:225`).
- System-like lean recipe (existing knobs): `LargeCacheConfig::new().budget_bytes(0)` disables the cache entirely (`README.md:693`), or a bounded variant `.budget_bytes(64 << 20).headroom_bytes(64 << 20)` (the P381 recipe pattern, `README.md:298-305`).
- Time cost (measured, same retention mechanism): the `large` scenario is precisely where sefer's retention WIN lives — time vs mi 0.5506 [0.5462; 0.5550] on the P608 VM (`P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md:186`) and 0.699 [0.694; 0.703] on the P288 host ("...and 0.699 (`large`)", `docs/perf/OPEN_ITEMS.md:217`; table `docs/perf/P288_STANDING_VS_MIMALLOC_20261204.md:55`). Turning the cache off re-faults instead: 47.6×/63.1× vs mi for 128×16 MiB churn without enough slots (`README.md:656-658`). This is the canonical "lever wins memory, loses time" case: it must go under configuration, not a default change.

### 3.2 `growmix` (1.1461 / +156.4 MiB)

- Mechanisms (hypotheses): (a) adaptive small-pool retention — under `production`, emptied small segments are kept toward the 64 segments / 256 MiB adaptive ceiling per heap (`README.md:647,751`); (b) Large-cache learned extra + headroom on the mixed Large component; (c) depot magazines (1 MiB/heap, `README.md:752`). Note `growmix` vs mi delta is +64.6 MiB with ratio 1.0556 (`P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md:105`) — the mi-relative excess is small; the sys-relative excess is 2.4× larger, consistent with sys releasing immediately at each grow/shrink cycle.
- Lean recipe (existing knobs): a lean-pool arm via `SmallSegmentPoolConfig::new().adaptive_pool_segments(4).adaptive_pool_byte_cap(16 << 20)` (knobs exist, `small_segment_pool_config.rs:182-187`) composed with `LargeCachePolicy::Trimmed64MiB` (64 MiB floor, `README.md:252`) — both settable through `with_config`/`with_profile`.
- Time cost: `growmix` time upper vs mi is ALREADY 1.1033 at the default (`P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md:105`), i.e. the only scenario failing the owner's time half; a lean arm risks pushing it further (re-fault on regrow; the pool's churn benefit direction is R27_4, `README.md:236`). No committed report measures the lean combination's time at `growmix` — this is exactly what the P610 slot measures (§4).

### 3.3 `regrow` (1.1488 / +80.7 MiB)

- Mechanism (hypothesis): repeated same-size grow/shrink keeps emptied segments in the small-pool hysteresis (row 6/7 above) plus depot magazines; sefer end_rss 193.9 MiB vs peak 623.2 MiB (`P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md:138,207`) shows the pool decays after activity stops, but the PEAK lands while segments are still retained.
- Lean recipe: `pool_segments(Some(0))`/`pool_byte_cap(Some(0))` disables the pool entirely (`small_segment_pool_config.rs:130,139`), or the §3.2 lean-pool bound.
- Time cost: the pool exists to avoid the syscall/fault round-trip on regrow (its rationale, `small_segment_pool_config.rs:39-45`); disabling it trades that away; measured pool churn win R27_4 (`README.md:236`). Lean-time at `regrow`: not measured — slot measures it.

### 3.4 `wild` (3.2248 / +79.7 MiB)

- Mechanism (hypothesis): mixed small+Large churn holds Large-cache headroom floor + adaptive extra plus small-pool retention; the small absolute excess (+79.7 MiB, just over the 64 MiB threshold) suggests headroom-scale, not workload-scale, retention.
- Lean recipe: `LargeCachePolicy::Trimmed64MiB` + lean-pool knobs as §3.2; `wild` time vs mi is 1.0449 [1.0069; 1.0843] at the default (`P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md:188`) with 1.0843 headroom to 1.10 — thin.
- Time cost: Trimmed64MiB's hit-rate loss only beyond the boundary (R31_1, `README.md:252`); whether `wild` crosses the boundary is not established — slot measures it.

### 3.5 `phase` (1.5848 / +109.3 MiB)

- Mechanism (hypothesis): phased workload = bursts of distinct Large sizes + small phases; Large-cache learned extra (bounded by recent peak live Large bytes) plus decay lag across phase boundaries; possibly route-pin cache for foreign frees (32 slots ≈ 9.3 MiB process-wide, `README.md:753`) — small.
- Lean recipe: bounded `budget_bytes` + `Trimmed64MiB` floor; `phase` time vs mi 1.0377 [1.0330; 1.0424] at the default (`P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md:190`).
- Time cost: not measured for the lean combination — slot measures it.

### 3.6 Controls

`grow64` (sys 0.8775, −172.8) and `grow1k` (1.0008, +0.9) do not breach (`P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md:72,74`); any lean arm must NOT break them (grow64 already beats sys; grow1k is the parity control). They are included in the slot as controls only.

### 3.7 Gaps — where NO existing knob exists (flag proposals, form only, no implementation)

1. **Immediate payload decommit of cached Large blocks while KEEPING the slots.** Today the choice is binary: cache bytes (retention) vs cache off (`budget_bytes(0)`, which also destroys slot reuse and re-faults, `README.md:693` + `README.md:656-658`). There is no knob that keeps the 8/40/256-slot reuse structure but commits nothing between uses ("System-like" peak with slot-shaped metadata retention only). Proposed form: a new `LargeCacheMode` variant or a `LargeCacheConfig` setter (e.g. `decommit_cached_payload()` — name TBD by the implementing task), type bool/enum, default = today's behavior (payload stays committed). NOTE: adding fields to `LargeCacheConfig` breaks field-complete struct literals (`README.md:718-720`, P395 §6) — an additive wrapper in the `SeferDenseConfig` style (`README.md:716-733`) is the established shape; a `LargeCacheMode` variant is `#[non_exhaustive]`-safe (`README.md:707`). Implementation, measurement and promotion are a SEPARATE task; this design only reserves the gap.
2. **Peak-following return of the adaptive small-pool target.** The adaptive ceiling is a static config value (`small_segment_pool_config.rs:182-187`); there is no knob that lets the pool track the recent peak downward faster after a shrink (decay exists on allocator activity, `README.md:751`, but its rate is not configurable for the small pool). Proposed form: `SmallSegmentPoolConfig::adaptive_release_rate_percent(u32)` (clamp [1,100]), default = today's behavior. Same separate-task caveat.
3. **Judge configuration ingress.** `g1_wild_judge` accepts NO runtime env/args (§0); every new arm is a compile-time `Arm` enum variant + `const` config in `examples/g1_wild_judge/arm.rs` — the established P601/P606/P381 pattern (`arm.rs:53-105,149-168`). This is a judge edit, not an allocator change; it is listed here because without it the slot cannot exist.
4. Explicitly NOT proposed: a process-wide cross-heap retention budget — considered and deliberately NOT built, with the rationale recorded (`README.md:286-291`); reopening it needs new standing evidence, not this design.

## 4. P610 slot proposal (pre-registered BEFORE any data; not executed here)

Format follows the P608 slot (`docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_DESIGN.md` §2). One CI job, ONE VM; ABBA paired rounds; hosts never pooled; every figure within-run.

### 4.1 Arms

1. `sefer` — the current production default (features exactly `production`, `Cargo.toml:561`; identity oracle as P608 §3.3: features read-back, payload start 8192 B, compact-on oracle).
2. `sefer_lean_pool` — LEAN-POOL: default Large config + `SmallSegmentPoolConfig` with `adaptive_pool_segments(4)` / `adaptive_pool_byte_cap(16 MiB)` (public builders only, `small_segment_pool_config.rs`).
3. `sefer_lean_large` — LEAN-LARGE: `budget_bytes(64 MiB) = headroom_bytes(64 MiB)` (the P381 recipe pattern, `README.md:298-305`) + default pool. (A `budget_bytes(0)` arm is deliberately NOT included: §3.7 gap 1 means cache-off conflates two mechanisms; if the owner wants the extreme arm it is a one-line addition before dispatch.)
4. `sys` — Rust System (context; the owner decides whether it gates — `P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md:241`).
5. `mi` — mimalloc 0.1.52 (the owner-chosen memory gate).

### 4.2 Scenarios, pairing, metrics

- Scenarios: the five breaching (`growmix`, `regrow`, `large`, `wild`, `phase`) + control `grow1k`. `grow64` control is optional (it beats sys by 172.8 MiB; include only if grid cost allows).
- 7 rounds × ABBA blocks × records per the P608 grid (392 records for 7 scenarios; seed 1, scale 1).
- Metrics: median peak RSS (primary, per comparator), `end_rss` (descriptive only, `P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md:194`), wall-clock ns_per_op as paired log-ratio with the slot's Student-t df=6 interval (estimator stated plainly, as P608 §"Session rule" note does).

### 4.3 Oracles (R26-4 config + R30-8 mechanism)

- Config evidence per lean arm (R26-4 class, `CLAUDE.md:728-771`): REQUESTED value in the arm's const, RESOLVED value via the `dbg_*` read-backs (`README.md:764-769`) or their judge-side equivalents, `config_conflicts_total()` delta == 0, and the process/thread identity boundary stated. A lean arm lacking any of these is not usable as evidence.
- Mechanism evidence per arm (R30-8 class, `CLAUDE.md:772-844`): decommit/release call counts and large-cache hit/miss counters proving the lean arms actually exercise the REDUCED-retention path (e.g. `dbg_large_cache_hits` delta, decommit call totals); a lean arm whose counters are indistinguishable from the default arm is not evidence of anything.

### 4.4 Decision criteria (frozen before data)

- "lean closes System" for scenario S iff BOTH hold: (memory vs sys) ratio ≤ 1.10 OR delta ≤ 64 MiB — the same dual rule as P608 §2.3 applied to `sys`; AND (memory vs mi) no breach (ratio > 1.10 AND delta > 64 MiB does not occur).
- Time guard (the owner's wording): lean-vs-mi time upper ≤ 1.10, compared ONLY within the same job; NOTE this is the compromise the OWNER decides — this design pre-states the mechanical rule, not the accept/reject: "a lever that wins the memory axis and loses the time axis goes under a flag/profile value; NO default changes as a result of P610" (owner decision relayed in §1).
- Outcome letters: A = a lean arm closes sys in all five breaching scenarios without creating a mi breach and within the time guard; B = closes sys in some scenarios (list which; per-scenario flag recommendation); C = closes in none (gap §3.7.1/3.7.2 becomes the follow-up implementation task). No outcome authorizes a default change.

### 4.5 What is NOT measured

- The installed `#[global_allocator]` chain; real applications; other hosts (one VM); THP=`always`; Windows; mimalloc/`sys` internals (mimalloc arrives via `libmimalloc-sys` from crates.io, not vendored — unknowable in this repository, the P609 design's H7 note; whether System "returns memory immediately" stays a hypothesis, `P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md:225`).
- Cross-job comparisons: lean-vs-default TIME is only meaningful within one job (P410 precedent, `README.md:652`).

### 4.6 Code needed (plan for a separate implementation task — none in this PR)

- Judge: new `Arm` variants `SeferLeanPool` / `SeferLeanLarge` + their `const` configs + dispatch/record wiring in `examples/g1_wild_judge/` (the P601/P606 pattern, `arm.rs:91-105`); no allocator or Cargo.toml change; oracle counters already exist behind `bench-internals` (§4.3).
- Slot: `docs/perf/p610/p610_slot.yml` in the frozen P608 slot format + results digest tooling per the p608 pattern (`docs/perf/p608/p608_results_digest.py`).
- The §3.7 flag proposals are NOT part of this task; each would be its own design + implementation + gate cycle.

## 5. Risks and limits

- Direct-`GlobalAlloc` judge layer only (§0); nothing here claims installed-chain behavior.
- ONE VM, one job; a second host is required before any statement stronger than "on the measured VM" (P608 §5 revisit trigger, `P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md:243,249`).
- THP on the measured host is `madvise` (`P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md:53`); THP=`always` behavior is out of scope.
- mimalloc-internal and Rust-System-internal release policy cannot be inspected from this repository; the "System returns immediately" premise remains a hypothesis (§3).
- The time interval estimator (GM of per-round block-mean log ratios, Student-t df=6) is the slot's, not the owner's pairwise wording — stated, not reconciled (`P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md:94,227`).
- First-config-wins: within one judge process, arms must be separate statics (existing pattern) — a single static cannot be reconfigured; `config_conflicts_total()` is the guard (§4.3).
- Lean arms can regress the time guard: `growmix` already sits at 1.1033 upper vs mi at the DEFAULT (`P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md:105`); the slot must be powered to detect a further regression, not just a memory win.

## 6. Do not repeat / revisit trigger

- Do NOT re-measure P608 itself (its §5 rule stands: same slot + same configuration is answered; `production`-bundle change at `Cargo.toml:561` invalidates it).
- Do NOT run the P610 slot until the owner confirms `sys` is in scope for the P610 gate (gate vs context, `P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md:241`); do NOT add arms after dispatch; do NOT pool hosts.
- Revisit: any change to `production`, to the judge's arm registry, or to any knob's default between design and dispatch requires re-reading this inventory (§2) and re-freezing §4.4 before data.
- If outcome C repeats across both lean arms for a scenario, the follow-up is the §3.7.1 flag's own design task — not another sweep of the same knobs.

## Appendix A — the numbers this design must move (quoted, not recomputed)

- `growmix` sys 1.1461 / +156.4, `regrow` 1.1488 / +80.7, `large` 25.2256 / +505.2, `wild` 3.2248 / +79.7, `phase` 1.5848 / +109.3; controls `grow64` 0.8775 / −172.8, `grow1k` 1.0008 / +0.9 (GENERATED `outcome` block, `docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md:72-84`).
- Time (info, P608 VM): `large` mi 0.5506 [0.5462; 0.5550], `wild` 1.0449 [1.0069; 1.0843], `phase` 1.0377 [1.0330; 1.0424], `growmix` 1.0925 [1.0818; 1.1033], `regrow` 1.0272 [1.0125; 1.0422] (`:174-192`).
- Quoted, different run/host, not pooled, not derived: P288 `large` 0.699 [0.694; 0.703] (`docs/perf/OPEN_ITEMS.md:217`; `docs/perf/P288_STANDING_VS_MIMALLOC_20261204.md:55`).
- End_rss (descriptive only, same report): `regrow` sefer 193.9 / sys 526.3 MiB; `large` sefer 148.4 / sys 17.9 MiB (`:207-212`).
