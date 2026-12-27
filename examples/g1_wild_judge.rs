//! G1 wild judge (measurement only): GiB-scale heaps and seeded random mixed
//! workloads, one allocator arm per process.
//!
//! Usage: g1_wild_judge <scenario> <sefer|sefer_pool|sefer_thp2|sefer_thp4|sefer_rm1|sefer_rm4|sefer_noadv|sefer_off|sefer_auto2|sefer_auto4|sefer_usable8|sefer_cache512m|sefer_cache1g|sefer_cache2g|sefer_idle1|mi|sys> <seed> [scale]
//! Prints one JSON line: scenario, arm, seed, scale, ops, ns_per_op,
//! peak_rss, end_rss, checksum, anon_huge_peak, anon_huge_end (Linux THP bytes), user_ms, kernel_ms, faults (process CPU split and page faults at the end).
//!
//! `sefer_pool` is a diagnostic ceiling, not a product setting: the same allocator
//! with the empty-small-segment pool raised to 1024 segments / 4 GiB, so no
//! segment is released to the OS inside `free` (WG-M0).
//!
//! G1 `sefer_rm1` / `sefer_rm4` runtime arms use the `sefer` configuration
//! plus Always, a 1/4 MiB minimum, PayloadPrefix extent, and ReallocMoveOnly
//! origins; they share the THP arms' exact feature gate and explicit failure.
//! The P316 `sefer_thp2` / `sefer_thp4` arms use the `sefer` configuration
//! (including its adaptive-pool values) plus exactly one pair of knobs —
//! `huge_page_mode(LargeThpMode::Always)` and
//! `huge_page_block_min_bytes(2 << 20)` / `(4 << 20)`. They compile ONLY
//! under `all(feature = "internals", feature = "alloc-decommit",
//! not(feature = "numa-aware"))` (the availability of
//! `dbg_resolved_thp_tuple` and `large_thp_runtime::ThpRuntime`, exactly as
//! in `examples/p313_fault_probe/thp.rs`); under any other combination —
//! including `--all-features`, which enables `numa-aware` — the arms die
//! with exit code 2 BEFORE the workload. On available builds each run
//! snapshots the THP counters before the first allocator call and, outside
//! the timed region, appends a strict `"thp_config"` JSON object to the
//! line: `{requested, resolved, process, config_conflicts_delta,
//! tuple_conflicts_delta, advised_bytes_delta, charged_bytes_delta}` (each
//! of requested/resolved/process is the tuple `{mode, min_bytes,
//! budget_bytes, gradient}` for `sefer_thp2`/`sefer_thp4` and the same
//! four keys plus `extent`, `origins` for `sefer_rm1`/`sefer_rm4`).
//! `requested != resolved`,
//! `process != resolved` or any nonzero conflict delta exits with code 2
//! before JSON output. The G1 RM arms and the task-#353 `sefer_noadv` /
//! `sefer_off` arms append `fresh_advice_telemetry` only; it is
//! null without bench-internals. Telemetry oracles (exit 2 on violation):
//! `sefer_rm1`/`sefer_rm4`/`sefer_noadv` require `alloc.attempts == 0`
//! (ReallocMoveOnly denies the Alloc origin before any syscall — see the
//! source refs in `g1_wild_judge/thp.rs`); `sefer_off` additionally requires
//! `realloc_move.attempts == 0` (an explicit Off tuple never advises).
//!
//! `sefer_noadv` publishes the `sefer` configuration with EXACTLY ONE extra
//! knob, `huge_page_origins(ReallocMoveOnly)` (mode stays the platform
//! default: Always @ 8 MiB on Linux, Off elsewhere). `sefer_off` publishes
//! exactly `huge_page_mode(Off)`. Both carry the same cfg availability and
//! exit-2 rejection as the THP/RM arms and append the same strict six-key
//! `thp_config` object (the resolved tuple is compared to the runtime
//! read-back; for `sefer_noadv` on Linux the requested mode is the platform
//! default of `ThpTuple::DEFAULT`).
//!
//! Task #358 adds three runtime arms with the SAME cfg availability
//! (`internals` + `alloc-decommit`, not `numa-aware`), the same early
//! exit-2 rejection outside that conjunction, and the same strict six-key
//! `thp_config` oracle (independent requested == resolved == process, zero
//! config/tuple conflict deltas):
//! - `sefer_auto2` / `sefer_auto4`: the `sefer` configuration plus EXACTLY
//!   `huge_page_mode(LargeThpMode::Auto)` and
//!   `huge_page_block_min_bytes(2 << 20)` / `(4 << 20)` — extent stays
//!   `PayloadPrefix`, origins `Both`, gradient the shipped
//!   `LargeThpGradient::CAUTIOUS` default and the budget unlimited (0).
//!   The expected Auto tuple is therefore `ThpTuple::DEFAULT` overridden
//!   with `mode: Auto` and the arm's own minimum — an explicit Auto
//!   publication, NEVER `ThpTuple::DEFAULT`'s platform mode. On the Auto
//!   path (`advise_fresh_large.rs`) every ELIGIBLE fresh mapping (origin
//!   allowed, then the minimum gate `requested >= min_bytes`, then
//!   `ThpAdvice::eligible`) first passes the deterministic control selector
//!   `ThpRuntime::next_control`: a selected control gets a best-effort
//!   `MADV_NOHUGEPAGE` pin attempt BEFORE any header/payload write (the attempt, not a guaranteed success) (fresh-premise
//!   ordering), and only owner-free releases of such pinned controls may
//!   later produce valid observations that feed the per-group learning
//!   estimator; every non-selected eligible mapping is advised with
//!   `ThpRuntime::learned_share` under the CAUTIOUS gradient. Requests map
//!   to the six `LargeThpRequestGroup` buckets [0,1) / [1,8) / [8,32) /
//!   [32,128) / [128,512) / [512,∞) MiB; sampling cadence and estimator
//!   state live in `large_thp_runtime/state/`. Cadence per code: it starts
//!   at 1/8; every FOUR consecutive valid observations applied in agreement
//!   with the estimate (within 1/8) raise the level (1/16, 1/32, 1/64,
//!   1/128, 1/256 after twenty agreements), and the first disagreeing
//!   observation resets it to 1/8. Valid observations arise ONLY from
//!   owner-free releases of pinned control mappings after owner validation
//!   (not from every free); the CAUTIOUS estimator updates per applied
//!   observation, not per unit of time (a below-estimate observation shifts
//!   `e` by 1/4, an above-estimate one by 1/32; the slow mean moves by
//!   1/32; `learned_share` reads the updated pair). In THIS harness the
//!   request sizes do not EXCEED 32 MiB (the `clamp(lo, hi)` upper bound is
//!   inclusive), so group 0 `[0,1)`, group 1 `[1,8)` (eligible `[2,8)` under
//!   auto2, `[4,8)` under auto4 — the minimum truncates part of it) and
//!   group 2 `[8,32)` occur below that boundary; a request of exactly
//!   32 MiB is classified by `LargeThpRequestGroup` as group 3 `[32,128)`,
//!   so group 3 must not be called impossible for this data (if such a row
//!   ever appears there, it can only correspond to a 32 MiB request — no
//!   run is guaranteed to produce one, and no positive check is made);
//!   groups 4..=5 are unreachable. Learning (by code reading, not a run result): a group's `learned_share` starts at the full share under CAUTIOUS and moves only through applied observations of that group's pinned controls; a control that is fully resident keeps it at the full share, so a dense workload keeps its advice, while observations with almost no resident pages lower it, and the new share affects only LATER non-control fresh mappings of the same group. Neither Auto arm
//!   is required to score controls, observations or advice attempts in one
//!   run — the telemetry oracle checks monotonicity only.
//! - `sefer_usable8`: the `sefer` configuration plus EXACTLY
//!   `huge_page_mode(Always)` and `huge_page_extent(UsablePrefix)`; the
//!   minimum stays the shipped 8 MiB default, every other knob at its
//!   default. Expected tuple: `ThpTuple::DEFAULT` overridden with
//!   `mode: Always` (on the supported path) and `extent: UsablePrefix` —
//!   the advice is sized from the WHOLE usable span (the final 2 MiB
//!   granule's rounding slack included), unlike the default `PayloadPrefix`; the length is still rounded
//!   DOWN to the 2 MiB granule, so huge-page backing is not guaranteed.
//!
//! Task #358 Auto telemetry: ONLY the two Auto arms append an extra
//! `auto_telemetry` JSON object; `null` without `bench-internals`. With it:
//! `{"advice":{"alloc":{"attempts","submitted_bytes"},"realloc_move":{"attempts","submitted_bytes"}},"control_by_group":[6 rows],"learning_by_group":[6 rows]}`. Baseline snapshots (fresh advice,
//! control `[[u64; 8]; 6]` and learning `[[u64; 5]; 6]` readers, all
//! `bench-internals`-gated) are taken BEFORE the first allocator call; the
//! result is read after the scenario timer stops. Each control row is
//! `[selections, premise_failures, valid_observations,
//! invalidated_remote_reclaim, invalidated_realloc, errors,
//! resident_pages, sampled_pages]`: all eight fields are
//! monotone-counter deltas (checked subtraction; a decrease exits 2) —
//! including `resident_pages`/`sampled_pages`, which are process-lifetime
//! cumulative counters (`note_valid_observation` -> `note_group_counter`,
//! a `fetch_add`), not page gauges. Each learning
//! row is `[[e_before, e_after], [m_before, m_after],
//! [share_before, share_after], applied_delta, dropped_delta]`: the first
//! three columns are the estimator's e/m/share STATES (published as
//! before/after pairs, deliberately NOT treated as monotone counters);
//! applied/dropped are monotone-counter deltas. The object lets a reader
//! recover the number of control selections per size group, the valid
//! observations, the advice attempts and submitted bytes per origin
//! (Alloc / ReallocMove), and the learning states and applied/dropped
//! counts; no hard-coded positive minimum is required for any of them.
//! `sefer_usable8` carries no Auto telemetry (its mode is Always; the
//! control selector and the learning path never run there), and the
//! pre-existing arms keep their exact previous `fresh_advice_telemetry`
//! format.
//!
//! The allocator under test is a static reached through `#[inline(never)]`
//! shims (the `__rust_alloc` boundary); the process global allocator stays
//! `System`, so the harness's own slot vectors never touch the arm. Sizes and
//! ops come from a xorshift64* stream seeded by `seed`, so every arm runs the
//! same op sequence. `scale` (default 1.0) multiplies byte targets and op
//! counts. Every block gets its first and last byte written (the memory is
//! touched, so RSS reflects what the arm commits).
//!
//! `WJ_SPLIT=1` times every alloc/free call (stderr). `WJ_PROF=1` (WILD-1) adds
//! `wall_ns` and a `prof` object to the JSON line: the burst phases of `wild`/`phase`
//! timed as units, blocks above 256 KiB timed per call (alloc includes the first/last
//! byte write), realloc split by large/small with a moved count, and the `free_all`
//! teardown; `rest` = `wall_ns` minus those buckets (computed by the report script).
//!
//! Scenarios:
//! - `grow64`, `grow1k`: fixed-size blocks until 1 GiB live, free in order.
//! - `growmix`: 16 B..4 KiB log-uniform until 1 GiB live, free shuffled.
//! - `regrow`: `growmix` to 512 MiB, free every second block, grow back to
//!   512 MiB, free all (reuse of a holed heap).
//! - `large`: 64 KiB..32 MiB log-uniform until 1 GiB live, 5 000 random
//!   replacements, free all.
//! - `large_dense` (task #353): a separate duplicate of the `large` body in
//!   `g1_wild_judge/scenarios.rs` (`large` itself has no dense branch) with
//!   the SAME sizes, replacement count and seed stream, but every fresh
//!   block touches one
//!   byte at the start of each of its 4 KiB pages (written deterministic constants, so
//!   the checksum includes the touch pattern and is identical across arms).
//! - `vecgrow` (task #353): 128 chains at scale 1 of reallocs growing powers
//!   of two from 64 KiB to 32 MiB (nine realloc API calls per chain); each
//!   newly added 4 KiB page of the tail is touched once per step, then the
//!   grown buffer is freed; at most 8 chains live at once (peak 256 MiB).
//!   Scale estimate: under ~4 GiB of worst-case realloc copies (nine growth
//!   steps per chain, sum of old payloads copied 32 MiB - 64 KiB per chain IF
//!   every step moves) and ~4 GiB of one-time page touches at scale 1 —
//!   seconds, not minutes (work estimate, not a timing claim). This is the
//!   workload intended to provoke moving Large reallocs and fresh
//!   move-origin reservations under `sefer_rm1`/`sefer_rm4`; a realloc whose
//!   growth still fits its span may extend in place, so only growth beyond
//!   the available Large span produces the move. See the source refs in
//!   `g1_wild_judge/thp.rs`.
//! - `wild`: 50 000 slots, 1 000 000 ops: replace / alloc / free / realloc /
//!   LIFO bursts, heavy-tailed sizes (8 B..4 MiB).
//! - `burst` (WILD-1): only the LIFO bursts of `wild` (1..1000 blocks of 8..128 B,
//!   freed in reverse), 6 000 of them at scale 1, on a clean heap.
//! - `phase`: `wild` whose size distribution switches every 100 000 ops
//!   between tiny, medium and big.
//!
//! P422 idle protocol (task #391, P416 §8; see `g1_wild_judge/idle_diag.rs`):
//! scenario `large_dense_idle1` (treatment B / control A) and
//! `large_dense_idle1_nopause` (control C) run the EXACT unchanged
//! `large_dense` body, then a fixed 1500 ms pause (control C: no wait), then
//! EXACTLY ONE 8 MiB Large allocation (freed only after the third
//! checkpoint). Three checkpoints record the cache gauge + fresh RSS; the
//! pause is timed separately and never charged to any op time; `wall_ns`/
//! `ns_per_op` cover ONLY the dense phase; the `idle_protocol` object
//! appends release-oracle, gauge, RSS and mapping-length evidence. Arm
//! `sefer_idle1` = the `sefer` config plus ONLY `release_after_idle()`.
//! Both the arm and the scenarios require `internals` + `bench-internals` +
//! `alloc-decommit` + `large-cache-idle-release` and NOT
//! `large-cache-adaptive`/`numa-aware`, and fail closed with exit code 2
//! BEFORE the workload (and before any JSON) in every other row.
//!
//! Task #668: on EXACTLY the `grow64` scenario with the `sefer_default` arm
//! and ONLY under `all(feature = "internals", feature = "bench-internals")`,
//! the record line appends one minimal portable untimed diagnostic field,
//! `"leaf_promotions"`: the checked delta of the process-lifetime logical
//! class-leaf promotion counter
//! `sefer_alloc::registry::segment_route::SmallSidecar::system_totals_for_test().3`
//! (the same counter `tests/leaf_pool_chunks.rs` observes) between a
//! baseline taken before the first allocator call and a read-back strictly
//! after the timer stopped, MINUS the checked delta of the heap-sidecar
//! allocation counter `sidecar_backing_counts_for_test().2` (FINDING 1:
//! every heap-fallback sidecar's full-struct zero-fill `System` allocation
//! also bumps the leaf alloc-call counter, and must be subtracted so the
//! field counts logical class-leaf promotions alone). Both reads are
//! quiescent Relaxed loads; all arithmetic is checked; the
//! value is genuinely sourced from observed operations — no exact count is
//! assumed (P647's Callgrind 262144 came from a different build pair).
//! Purely an observation, no exit-2 oracle: expect a positive delta for this
//! row; the field lands in raw diag.jsonl like every other record key. Clean
//! builds and every other row keep byte-identical output.
//!
//! Bounds at scale 1: at most 1 GiB live (GiB scenarios and `large`/
//! `large_dense`) or 256 MiB live (`wild`, `phase`: over the cap
//! every op frees; `vecgrow`: the oldest chain is freed before the next
//! starts, bounded at 8 x 32 MiB = 256 MiB, never over the cap); a run takes about a second.
//! The machine is shared: `scale` is capped at 2 and a run whose peak RSS
//! exceeds [`RSS_LIMIT`] (4 GiB) exits with status 2.
// P422: the enabled implementation is gated on `alloc-global` (present in
// both the P381-style `production` rows and the P422 idle slot, which
// deliberately omits `production` because it implies the excluded
// `large-cache-adaptive`). The idle arms/scenarios remain runtime-gated by
// `IDLE_ARMS_AVAILABLE` and fail closed with exit code 2 under `production`
// (which enables `large-cache-adaptive`).
#[cfg(feature = "alloc-global")]
#[path = "g1_wild_judge/enabled.rs"]
mod enabled;
#[cfg(feature = "alloc-global")]
fn main() {
    enabled::run_main();
}

// Safe fallback: without `alloc-global` there is no judge; fail closed
// BEFORE the workload (and before any JSON).
#[cfg(not(feature = "alloc-global"))]
fn main() {
    eprintln!("g1_wild_judge requires feature: alloc-global");
    std::process::exit(2);
}
