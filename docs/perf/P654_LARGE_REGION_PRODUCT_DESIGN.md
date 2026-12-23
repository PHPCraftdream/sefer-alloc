# P654: shared Large huge-page regions, product design

Task #589. Design only, nothing built. The owner decided on 2026-12-23 to build regions in spite of the formal NO-GO of P646, controlled by configuration (on/off and sizes).

- **[M]** measured, from committed data. **[D]** derived, from code reading or from the P646 replay with changed parameters (throwaway scripts, not committed). **[A]** assumed.
- Paths are relative to the repository root. `core/` means `crates/core/sefer-alloc-core/src/alloc_core/`, `seg/` means `crates/core/sefer-segment/src/segment/`, `policy/` means `crates/core/sefer-policy/src/`.

## 0. Summary

1. A *region* is one mapping of 256 MiB, advised as a whole for huge pages and cut into 64 KiB slots. A *run* is the slots of one block.
2. The segment table keeps a slot and a route per run but no hash entry. A pointer is resolved by region arithmetic, after the normal lookup has missed.
3. The margin is thin. Emulated `r64g`/`mi` is 0.970 pooled, but 0.991 on the three AMD jobs [M, pooled by me]. All six P650 hosts were AMD.
4. Prediction for the product in `Auto`: about 0.97 pooled, 0.99 on AMD [D]. Bookkeeping may cost at most 2.5 %, so it is measured first (stage 2).

## 1. Configuration

### 1.1 Cargo feature

`large-region`, off by default. It implies `dense-large-huge` and `peak-retention`, because `Auto` needs both. It joins `production-fast` only after stage 5. Without it the field, method and types do not exist.

### 1.2 Types

New directory `policy/large_cache_config/large_region/`:

| File | Content |
|---|---|
| `large_region_mode.rs` | `LargeRegionMode` |
| `large_region_config.rs` | `LargeRegionConfig` |
| `resolved_large_region.rs` | `ResolvedLargeRegion` |
| `builder.rs` | `impl LargeCacheConfig`: `large_region`, `resolved_large_region` |
| `mod.rs` | re-exports |

```rust
/// Whether a heap places Large blocks inside shared huge-page regions.
#[non_exhaustive]
#[derive(Clone, Copy, Debug, PartialEq, Eq, Default)]
pub enum LargeRegionMode {
    /// Never.
    Off,
    /// Only while the heap's fresh Large blocks turn out to be densely written.
    #[default]
    Auto,
    /// Every eligible block, however the program uses it.
    Always,
}

#[non_exhaustive] // built with `new()` and the setters; fields are readable
#[derive(Clone, Copy, Debug, PartialEq, Eq, Default)]
pub struct LargeRegionConfig {
    pub mode: Option<LargeRegionMode>,
    pub region_bytes: Option<usize>,
    pub max_bytes: Option<usize>,
    pub max_block_bytes: Option<usize>,
    pub idle_bytes: Option<usize>,
}

impl LargeRegionConfig {
    pub const DEFAULT_REGION_BYTES: usize = 256 << 20;
    pub const DEFAULT_MAX_BLOCK_BYTES: usize = 32 << 20;
    pub const fn new() -> Self; // every field `None`
    pub const fn mode(self, mode: LargeRegionMode) -> Self;
    pub const fn region_bytes(self, bytes: usize) -> Self;
    pub const fn max_bytes(self, bytes: usize) -> Self;
    pub const fn max_block_bytes(self, bytes: usize) -> Self;
    pub const fn idle_bytes(self, bytes: usize) -> Self;
}

/// The values a config resolves to. 8 bytes; stored in the heap and compared.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct ResolvedLargeRegion {
    mode: LargeRegionMode,
    region_shift: u8,     // 26..=30
    max_regions: u8,      // 1..=64
    uses_share: bool,
    max_block_slots: u16, // 64 KiB units
    idle_chunks: u16,     // 2 MiB units
}
// Public const getters: mode, region_bytes, max_bytes, max_block_bytes,
// idle_bytes, uses_share.

impl LargeCacheConfig {
    pub const fn large_region(self, region: LargeRegionConfig) -> Self;
    pub const fn resolved_large_region(&self) -> ResolvedLargeRegion;
}
```

`LargeCacheConfig` gains `#[cfg(feature = "large-region")] pub large_region: LargeRegionConfig` (72 bytes). As with earlier fields, this breaks exhaustive struct literals, but only in builds with the feature. If the mode resolves to `Off`, all sizes resolve to zero, so two switched-off configs compare equal.

### 1.3 Knobs

Invalid values are rounded or clamped, never rejected, like the neighbours.

| Knob | Default | Range | Doc text |
|---|---|---|---|
| `mode` | `Auto` | – | "Where Large blocks go. `Auto` waits until the program is seen to write its blocks densely; `Always` skips that and uses more memory if it does not." |
| `region_bytes` | 256 MiB | 64 MiB to 1 GiB, rounded down to a power of two | "Size of one shared mapping. It costs address space at once and memory only where blocks are written." |
| `max_bytes` | 4 GiB | whole regions, 1 to 64; `0` switches regions off | "The most address space one heap may hold in regions. Blocks that do not fit get their own mapping, as without this feature." |
| `max_block_bytes` | 32 MiB | 1 MiB to half a region | "Larger blocks keep their own mapping." |
| `idle_bytes` | unset | rounded down to 2 MiB; `0` returns free memory at once | "Free region memory one heap keeps resident. Unset, it is `headroom_bytes` plus a share of the `peak-retention` budget up to the recent peak; a small explicit value makes a dense program slower than without regions." |

Replay evidence for the defaults (`large_dense`, 12 seeds) [D]:

| Setting | Time over `r64`, 9V45 / 6975P-C model |
|---|---|
| idle: 256 MiB plus share (the emulator) | 1.00 |
| idle: fixed 512 MiB | 1.33 / 1.37 |
| idle: fixed 256 MiB | 4.28 / 4.71 |
| today's path, advice on every block | 1.18 / 1.20 |
| region of 64 / 128 / 512 / 1024 MiB | 1.017 / 1.005 / 1.001 / 0.999 |

**Not exposed, with the reason in the docs:**
- The 64 KiB slot: pointer lookup depends on it.
- The gate thresholds: they are the evidence of P650.
- Environment variables: none exist, none are added.

### 1.4 Combinations

Principle: `Auto` acts only on measured ground. `Always` obeys the user, but explicit limits still hold.

| Also set | `Auto` | `Always` |
|---|---|---|
| nothing | behind the gate | every eligible block |
| `huge_page_mode(Off)` or a nonzero `huge_page_budget_bytes` | off | off: whole-region advice can respect neither |
| another huge-page knob | off | on; the knob governs blocks outside regions |
| run-time `set_huge_page_policy` | no new region blocks | the same if its mode is `Off` or it has a budget |
| `budget_bytes(n)` | off | on; idle capped at `n` |
| `CachedPayloadDecommit::Release` | off | on; idle 0 |
| headroom below 256 MiB, a pool knob, `peak_retention_bytes(0)` | off, with `peak-retention` | on, no share |
| `prefault_fresh_large` | off | on; not applied to regions |
| `LargeCacheConfig::large_dense()` | off (it sets a budget and huge-page knobs) | on if chained after it |
| `Profile` | it sets only headroom and pool; rows above apply | same |
| THP `always` | off | on, not measured |
| not Linux, 32-bit, page size not 4 KiB, `hardened`, `numa-aware` | off | off |

- **First config wins per heap slot**, as today. `live_config_matches` (`core/alloc_core/lifecycle_parts/lifecycle.rs:354`) also compares `ResolvedLargeRegion`, so a differing later config is counted by `config_conflicts_total()` and `fallback_config_conflicts()`.
- **Trim** (thread exit, explicit trim, maintenance worker) returns all free region memory and unmaps empty regions.
- **HeapCore** grows by `ResolvedLargeRegion` (8 bytes), a sidecar pointer (8) and its token (about 56). Add `LARGE_REGION_BYTES` beside `DENSE_GATE_BYTES` in `crates/core/sefer-registry/src/registry/heap_core/core.rs:276` and in `tests/r34_18_heap_core_stack_pressure_pin.rs`, set to the exact growth.

```text
const CONFIG: LargeCacheConfig = LargeCacheConfig::new(CachedPayloadDecommit::Keep)
    .large_region(
        LargeRegionConfig::new()
            .mode(LargeRegionMode::Always)
            .max_bytes(2 << 30)
            .idle_bytes(1 << 30),
    );

#[global_allocator]
static GLOBAL: SeferAlloc = SeferAlloc::with_config(CONFIG);
```

**Read-back:**
- Requested: the public fields.
- Resolved: `resolved_large_region()`.
- In force: `SeferAlloc::dbg_current_large_region()` (`internals` and `bench-internals`), which returns `LargeRegionStats`.
- Conflicts: the two counters above.

## 2. Mechanism

### 2.1 Files

New directory `core/large/region/`, everything under `#[cfg(feature = "large-region")]`:

| File | Export |
|---|---|
| `run_map.rs` | `RunMap`: safe, pure bitmaps `used`, `starts`, `dirty` |
| `large_region.rs` | `LargeRegion`: one mapping, its map, an idle stamp per 2 MiB |
| `large_region_set.rs` | `LargeRegionSet`: up to 64 regions, totals, share, counters |
| `large_region_stats.rs` | `LargeRegionStats` |
| `region_block.rs` | `impl AllocCore`: allocate, free, resize |
| `region_retention.rs` | `impl AllocCore`: idle limit, tick, trim, teardown |
| `mod.rs` | wiring |

The set lives in its own zeroed sidecar (`reserve_zeroed_with`, new `SidecarKind::LargeRegions`, `core/platform/sidecar.rs:155`), created at the first region.

### 2.2 Identity and lookup

- Root of a run: `region + slot * 64 KiB`. Payload: root + 4096. **No run starts on a 4 MiB boundary**, so run keys and 4 MiB window keys never meet.
- **Own thread.** `canonical_block_of` (`core/alloc_core/mem/mem_impl.rs:57`) and `canonical_root_for` (`:40`), only after the table missed:

```rust
None if self.large_region_set.is_null() => None,
None => self.region_root_of(ptr), // cold: ptr % 64 KiB == 4096, inside a region, start bit set
```

- `realloc_inplace_fast_path_known_base` (`core/alloc_core/mem/realloc_fastpath.rs:258`) uses the same helper.
- **The hot small free does not change.** `dealloc_fast`, the lane functions and `small_free_guard` are untouched. Only a pointer unknown to this heap's table pays one load and one branch.
- **Table.** New `SegmentTable::register_run(root, reach, payload)` in `seg/segment_table/impl_group/routing/register_run.rs`, declared from `hash.rs` (a child module, so it sees the private fields). It is `register_payload` without the hash insert. `unregister` works unchanged: its hash removal finds no entry and returns.
- **Route directory** (`seg/segment_route/directory/route_directory.rs`):
  - `register_route` (`:652`) keys by the root only if `payload == root + 4096`, the root is 64 KiB aligned and not 4 MiB aligned. This excludes over-aligned blocks on every page size.
  - `lookup` (`:733`) tries the window key, then `ptr - 4096` under the same condition and the same shard lock.
  - The re-check at `:746` must use the key that hit.
- `reach` is the distance from the root to the end of the region. `Entry::end` never changes later, so a block that grew in place must still pass `contains_payload`.

### 2.3 Allocate

In `alloc_large`, after the decay ticks (`core/large/alloc_core_large.rs:258`):

1. Return to today's path if the mode is off, alignment exceeds 4096, the block exceeds `max_block_bytes`, or (`Auto`) the gate says so.
2. Best fit over all regions, lowest address on a tie. If nothing fits, map a region with `Segment::reserve` and advise it whole. After an OS refusal wait 64 Large allocations. If the advice is refused, unmap and switch regions off for this heap.
3. Mark the slots, then `register_run`. If it fails, return the slots and use today's path.
4. Write `SegmentHeader::large` with `span_usable` = `reserved_capacity` = run length and a **null reservation** (releasing null is a no-op, so no code path can unmap part of a region). Then `init_large_terminal`, with a new safety comment: the memory is recycled, but the old route was unlinked before the slots came back.

### 2.4 Free, foreign free, reclaim

`free_run(root)` is called from `dealloc_large_at_base` (`core/alloc_core/mem/large_control/dealloc_large.rs:48`) after the misuse check, and from `reclaim_large_segment` (`core/alloc_core/lifecycle_parts/reclaim_large.rs:59`):

```text
claim_live -> unregister (unlinks the route) -> release_consumed -> give slots back -> idle limit
```

- The run length comes from the `starts` and `used` bitmaps, never from the header, which a neighbour's overflow could damage.
- A foreign thread publishes to the route as today. The owner finds it with the existing bounded probe (`sidecar_drain.rs:334`). Until then the run stays occupied.

### 2.5 Resize and zeroed memory (stage 4)

- **Grow:** take the free right neighbours if the result stays within `max_block_bytes`. This must run **before** the `large-reserved-capacity` branch (`realloc_fastpath.rs:505`), which knows nothing of neighbours.
- **Shrink:** return the tail slots while the new size is still Large.
- **Zeroed:** a run is clean if no slot is dirty. Only then may `alloc_zeroed` skip zeroing, and never under miri.
- A chunk becomes clean only after `aligned_vmem::try_decommit` reports success. The kernel can refuse, for example for locked memory; the emulator ignored that.

### 2.6 Idle memory

- **Limit:** `idle_bytes`; with the share, plus `min(recent live peak, granted share)`. The share is charged to `PeakRetentionBudget` in 32 MiB steps against the heap's `peak_retention_bytes`.
- **Purge:** whole 2 MiB pages without a live slot, oldest first, adjacent ones in one call. After a pass that frees nothing, wait until idle grew by 2 MiB.
- **Decay:** every 64th region call reads the clock. Per `decay_interval_ms`, the recent peak loses 1/8 of its distance to the live size, and pages idle for a full interval above `idle_bytes` are purged; then their share is returned.
- `peak_large_tick_from_small` (`core/large/large_cache_adaptive.rs:600`) also ticks regions that hold a share.
- **Refused share** (other heaps hold the budget): `Auto` sends new blocks to today's path until the next tick. Without this rule such a heap falls to the 4.3 in section 1.3.

### 2.7 Gate (stage 3)

New method `DenseLargeGate::route(size)`, answering `Region`, `Check` or `Old`.

- The shipped gate keeps a due check pending until a *fresh* mapping below 8 MiB comes. With regions, cache hits would hold every call on the old path. So a check now skips the Large cache once.
- A check takes a block of at most 1 MiB, or below 8 MiB if none came within 64 allocations. In the replay this lowers the gate's cost from 1.037 to 1.028 of `r64` on 9V45 [D].
- When the gate opens, the Large cache is emptied once. While it is open, the cache keeps only spans above `max_block_bytes`.
- When it closes, the idle limit becomes 0.

### 2.8 Trim, refusal, teardown

| Event | Hook |
|---|---|
| trim, thread exit | `evict_all` (`core/large/alloc_core_large_cache_eviction.rs:164`) |
| OS refusal | `has_reclaimable_retention`, `reclaim_retention` (`core/small/alloc_core_small_aux/peak_pool.rs:20`) |
| `AllocCore::drop` (`lifecycle.rs:680`) | run headers are claimed and released as others; regions are unmapped through `release_large_mapping` after the walk and before the share goes back |
| slot reuse | regions stay with the slot; live runs are reclaimed by the next owner |
| `other_live_large` (`large_cache_adaptive.rs:449`) | skips runs |

### 2.9 What the emulator left out, and its likely cost

| Item | Cost over the emulator |
|---|---|
| Route, table slot, lifecycle words, header | A cached Large pair takes 1,259 instructions, 615 of them route [M, R19 PRF-03, one host]. The emulator spends part of that on two hash tables. Net 0.3–0.9 % of the run [D] |
| Lookup miss before the region test | below 0.1 % [D] |
| Foreign free | none in `large_dense`; runs stay occupied longer in threaded programs [A] |
| Start bitmap, checked purge | below 0.1 % [D] |
| Share ledger | one compare-exchange per 32 MiB |
| Statistics | plain owner-only counters |
| Misuse checks | absent in release builds |
| Zeroed allocation, trim, teardown | not in the timed scenarios |

## 3. Stages

Every added line sits under the feature. `ghost-zero-cost` must show identical `.text` for `production`; for other feature sets the review checks that no line is outside the `cfg`.

| Stage | Content | Measured | Rule |
|---|---|---|---|
| 1 | the pure move of section 4; feature skeleton; `RunMap` with property tests | – | tests green |
| 2 | **the risk:** config with `Off` (default for now) and `Always`; allocate, free, foreign reclaim, idle limit, trim, refusal, drop; judge arm `sefer_region_always` | T1 | below |
| 3 | `Auto`, now the default: gate route, refused-share rule, open and close rules | T2 | below |
| 4 | resize in place, clean-run zeroing | instruction counts of the resize and zeroed benches | no loss elsewhere |
| 5 | pair series, then `production-fast` | T3 | below |

**T1.** P646 grid and host rule (three AMD and three Intel jobs). Arms `region_r64`, `sefer_region_always`, `sefer_default`, `mi`, all but `mi` from one binary.

- **Stop** if `sefer_region_always`/`region_r64` in `large_dense` has a pooled point above **1.025**, or peak over `mi` above 0.95 in any job.
- **Go** if its upper bound is at most 1.025.
- In between: one profile-guided fix, one repeat, then stop.
- Why 1.025: `r64`/`mi` on the AMD jobs is 0.949 [M]; times the gate's 1.028 [D]; times 1.025 gives 1.00.

**T2.** The same grid, `sefer_default` against `region_r64g` and `mi`.

- **Go:** upper bound over `mi` at most 1.00 pooled, peak at most 1.10 in every job, the gate opens in every `large_dense` launch, and no region is created in the other three scenarios.
- **Stop** if the pooled point is above 1.00. The feature then stays a separate switch.

**T3.** The P651 pair tool, base `production-fast`, head the same plus `large-region`, eight scenarios, preregistered.

- **Go:** `large_dense` `head/mi` upper bound at most 1.00, the seven G1 scenarios at most 1.015 over base, peak over `mi` at most 1.10, no memory breach.
- P651 does not choose hosts, and an all-AMD draw sits near 0.99 [D]. Preregister two dispatches, both counted.

**Activation evidence in each:** requested, resolved and conflict values; regions created and runs carved from a diagnostic build; faults near 2,300; huge-page share at least 95 %.

## 4. Pure moves

1. `core/large/` holds 7 entries. Move `alloc_core_large_idle.rs` to `core/alloc_core/mem/large_control/` (6 entries) and mount it with `#[path]` from `large/mod.rs`, as `reclaim_large.rs` already is. Module paths stay. Update its two rows in `scripts/dbg-hook-reviewed-surface.mjs`.
2. No other move is needed. `segment_table_impl.rs` (999 lines) is not edited. `policy/large_cache_config.rs` goes from 984 to about 993 lines. `policy/large_cache_config/` reaches 7 entries.

## 5. Invariants, tests, ghost rules

| Test file | Invariant | Mutant it rejects | miri |
|---|---|---|---|
| `large_region_run_map` (proptest, 64 cases, against a naive model) | runs never overlap; best fit is the shortest run | free returns one slot too few | yes |
| same | no run starts on a 4 MiB boundary | boundary rule removed | yes |
| same | length ends at the next start or free slot | next start ignored | yes |
| `large_region_heap` | two runs of one window are found and freed in both orders | lookup by window key only | yes, 64 MiB region |
| same | a second free is rejected | start bit not cleared | yes |
| `large_region_foreign` | a foreign free or realloc of every run in a window reaches its owner | second probe missing | yes, threads |
| same | the route is unlinked before the slots return | order swapped | yes, threads |
| `large_region_idle` | purge touches only 2 MiB pages without a live slot | range rounded outward | no |
| same | a refused purge keeps pages dirty | dirty cleared regardless | no |
| same | memory leaves before its share; the budget is 0 after drop | order swapped | no |
| same | a refused share stops new region blocks in `Auto` | flag ignored | no |
| `large_region_zeroed` | only clean runs skip zeroing | always reports clean | yes |
| `large_region_realloc` | growth never enters a live neighbour | free test skipped | yes |
| `large_region_gate` | sparse blocks never create a region; a closed gate keeps nothing idle | gate ignored; limit kept | no |
| `large_region_config` | clamps, section 1.4, conflicts | each clamp or row removed | yes |

- **CI rows:** two entries in `scripts/check-matrix-optin.mjs` (`production large-region …` and `production-fast large-region …`), because `--all-features` leaves regions off. The miri files join `ci-miri-plain-rest`.
- **loom:** no new cross-thread protocol, so no new model. `loom_route_pin_unlink` reruns because the directory file changes.
- **Ghost inventory:** no new atomic site.
- **Two new rules** of kind R3, each with a fixture: `large-region/unlink-before-reuse` (`unregister` before the slots return) and `large-region/purge-before-share-return`.

Draft trailers for stage 2. Run `scripts/verify-invariant-trailers.mjs` for the final list; each new rule also needs a block.

```text
Invariant-Check: thp-ledger/large-release-sole-path
  Change: runs of a shared region are freed without an OS release; whole regions are unmapped by trim and drop
  Why: every Large mapping, regions included, still reaches release_segment only through release_large_mapping, so a charge is given back only after the unmap; a run header holds a null reservation and carries no charge
  Covered-by: tests/large_region_heap.rs, tests/j13b_thp_budget_ledger.rs, fixture:tests/ghost_lint_fixtures/p25_large_release_sole_path

Invariant-Check: thp-ledger/checked-release-sole-path
  Change: region code was added to the Large files; no checked release call was added or moved
  Why: a charged mapping still leaves through the terminal funnel only, which keeps the charge when the system does not prove the release; region mappings never hold a charge
  Covered-by: tests/j13b_thp_release_failure_retains_charge.rs, fixture:tests/ghost_lint_fixtures/p25_checked_release_sole_path

Invariant-Check: peak-share/drop-release-before-return
  Change: drop unmaps the regions after the segment walk and adds their share to the amount returned at the end
  Why: the release of every region mapping happens before give_back, so another heap can never be granted a share whose memory this heap still holds
  Covered-by: tests/large_region_idle.rs, tests/peak_retention.rs, fixture:tests/ghost_lint_fixtures/p637_drop_release_before_return
```

**Documents in the same pull requests:** `CHANGELOG.md`, the README feature table and its key count, the README list of `unsafe` sites, `docs/USER_FLAGS_AUDIT.md`, `docs/FEATURE_PROMOTION_STATUS.md`, card 162.

## 6. Risks

| Risk | Answer |
|---|---|
| Bookkeeping eats the margin | T1, before the gate is built |
| Many dense heaps compete for the 768 MiB share | the refused-share rule: they keep today's path. Not measured |
| Large working sets: at 4 GiB live the replay needs 20 regions, the default allows 16 | the rest gets own mappings; raise `max_bytes` |
| An overflow now reaches a neighbour's header | geometry kept outside headers; off under `hardened` |
| Hosts without free huge pages | faults rise as for mimalloc; not measured |
| `Always` on sparse programs | time over `sefer_default`: `large` 2.0, `wild` 1.17, `phase` 1.10 [M, emulator]; stated in the docs |
| The 4096-slot table counts runs too | same limit as today |

**Abandon the approach if:**
- T1 or T2 hits its stop rule after the one allowed repeat;
- the hot small free cannot stay unchanged;
- a foreign-free test finds a race that needs a new cross-thread word.

## 7. Where the plan and the code disagree

1. **Hash keys (plan stage 1).** `hash_index` (`hash.rs:283`) uses only address bits 22 and up. All runs of one window would share a home slot, and neighbouring windows would chain into one long cluster. Changing the id mask does not help.
2. **Sidecar.** The Large cache extension exists only after eight slots overflow, so it cannot hold the regions.
3. **Splitting `segment_table_impl.rs`** is unnecessary.
4. **Idle limit.** The plan expected 1.8–1.9 with 256 MiB; the replay gives 4.3. The share is a precondition, not a refinement.
5. **Stage 3** is mostly done by `dense-large-huge`, but its pending check would block region routing (section 2.7).
6. **`route-pin/*` rules** cover pin, drop and remove, not `register_route` or `lookup`. The plan's trailers for them are probably not needed.
7. **`Entry::end` is fixed** at registration, which the plan's in-place growth did not consider.

## 8. Cost with no region (2026-12-23)

T3 (`P654_T3_RESULTS.md`): `wild` and `phase` lose on Intel hosts although no region exists. Read from the code, not measured: the feature grew `AllocCore` by 80 bytes, which moved `small_cur`, the class cursors, the Large cache and pool fields, and shifted the magazines of `HeapCore` to other cache lines. This is the leading suspect, not a proven cause.

Changed:

1. No field moves. `LargeRegionHandle` (set pointer and configuration) has the size, alignment and place of the extension sidecar's token; that reservation now lives inside the extension sidecar (same page count), and the set's token inside the set. The gate keeps its 56 bytes (one event byte instead of two counters).
2. The inlined Large paths test and skip; region code is `#[inline(never)]`.
3. Pin: `tests/large_region_layout_pin.rs`.

Left as is: the run-key retry after a missed window key in the route directory (reached by unknown pointers and foreign frees of runs only; protected by the P5 protocol), and the run-key test at Large route registration.
