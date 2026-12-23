# P641: `class-run-records`, a class record per carved run instead of per block (implemented; measured by P647, GO)

Task #579. Status: implemented behind `class-run-records` (default off), not compiled for tests or run locally, not measured; sections 1 to 3 describe the code before the feature, section 4.9 and section 5 are unchanged. Differences from the text below are in section 4.10. Owner decision of 2026-12-23: the feature goes behind its own flag, not into `production`; it may join `production-fast` only after the measurement of section 5, whose rules are fixed here before any data. A claim against mimalloc for a `production-fast` that contains it needs a new confirming series, because P638 judges the build without it.

**Verdict: GO, one design.** Keep up to two exact run descriptors per 4 KiB page in the sidecar. Use today's per-block byte only for a third or later run in a page. It accepts and rejects the same frees as today, so there is no safety decision for the owner. I expect about 90 % of the time gain to survive (guess) and nearly all of the memory gain (computed).

The design was written without compiling or running anything; code was read at `926889742`.

Path prefixes:
- `SEG/` = `crates/core/sefer-segment/src/segment/`
- `CORE/` = `crates/core/sefer-alloc-core/src/alloc_core/`
- `REG/` = `crates/core/sefer-registry/src/registry/`

## 1. What the record guarantees today

1.1. The record is one byte per 16 B granule (`class + 1`), stored only at block starts. Classes of 1 KiB and above use a 2-byte tile record instead. The store is `SEG/remote_bitmap/sidecar_bitmap/leaf_classes.rs`.

1.2. **Key fact:** in a release `production` build the freeing thread never reads the record. The check in `publish` is compiled only with `misuse-checks` or debug assertions (`SEG/remote_bitmap/sidecar_bitmap.rs:122-128`). The only production reader is the owner's drain.

| Guarantee | Who relies on it |
|---|---|
| G1. Class of a remotely freed block, independent of the caller's `Layout` | `BitmapCut::pop` (`SEG/remote_bitmap/bitmap_cut.rs:30`) → `CORE/alloc_core/sidecar_drain.rs:383-388` → bin choice in `CORE/small/alloc_core_small_reclaim.rs:102-112` |
| G2. An interior or never-issued address reads 0, and the owner aborts | `bitmap_cut.rs:31-32`; the only production check of a foreign small free |
| G3. The producer drops such a free before publishing | `sidecar_bitmap.rs:123`, `misuse-checks` and debug only |
| G4. A drained block still has its code | debug assertions, `CORE/small/alloc_core_small/alloc_core_small_impl.rs:544,565` |
| G5. Nothing is issued without a prepared record | fatal at `SEG/segment_table/impl_group/routing/route_slots.rs:185-192` |

1.3. **Writers.**
- Batch carve: `route_slots.rs:477` (`issue_fresh_run`).
- Scalar carve and scalar pop: `leaf_classes.rs:589` (`issue`).
- Batch drain from a bin does not rewrite the record.
- The reset at `leaf_classes.rs:207` is reached only from a test hook.

1.4. **Paths that do not use the record.**
- Own-thread free and realloc take the class from `Layout` (`REG/heap_core/free/dealloc_own_base.rs:506`).
- Exact-object blocks are `System` allocations with their own table.
- Hardened list checks use the state byte.
- Double frees are not detected by this record, today or in the new design.

1.5. **Segment reuse.** A pooled segment keeps its bump cursor, free lists and records. A released segment loses its sidecar and gets a new zeroed one. So within one sidecar lifetime each offset is carved once and its class never changes.

1.6. **What the prototype breaks: G1, with a legal program.**
1. The owner carves 64 blocks of 64 B at offset 8192. The prototype records only offset 8192.
2. Another thread frees the block at 8256. A release build publishes it unchecked.
3. The owner drains. The tile record names another granule and there is no leaf, so `pop` reads 0 and the process aborts.
4. With `misuse-checks` the free is dropped instead, and the block leaks.

1.7. **It also breaks G2.** For 80 B blocks the second record lands at start + 4096, which is 16 B inside a block. A foreign free of that interior address would be accepted.

1.8. **History.** One class per 4 KiB leaf existed before and was removed in `cb3794aac` because interior pointers were accepted. What was missing is the run's exact bounds.

## 2. Where the gain comes from

2.1. **Observed, `grow64` under Callgrind, `q` → `qr`, 16.8 M blocks:**
- Refill path: −62.9 M instructions (−3.75 per block). Of this, −46.9 M is in the carve function and −15.8 M is leaf promotion (262,144 calls → 0).
- L1 write misses: −1.05 M, which is 4 per 4 KiB page, exactly the 256 leaf bytes.

2.2. **Observed on all 29 hosts, peak RSS `qr` − `q`:** `grow64` −66.2 MiB, `growmix` −20.9, `regrow` −10.6, `wild` −2.3, `phase` −2.1, `grow1k` 0. In `grow64`, 64 MiB of that is leaf bytes by arithmetic.

2.3. **Observed CPU time, `grow64`, mean per launch:** user −8.6 ms, kernel −7.2 ms.

2.4. **Observed in stage 1:** probe `n` also removed leaves and promotion, but kept one heavier store per block (+9.4 instructions per block in the carve function).
- `grow64` on AMD: 0.9997, no gain.
- `regrow` on AMD: about 0.976, most of the `qr` gain.

2.5. **Inferred:** the kernel half is first-touch zeroing of leaf memory. The user half is cache misses plus instructions, which I cannot separate. Both the leaf memory and the per-block store must go, or `grow64` on AMD loses its gain.

## 3. Candidate designs

3.1. **Fact all three use:** carving rounds the start up to a multiple of the block size from the segment base (`alloc_core_small_impl.rs:673`, `:864-869`). So `offset % block_size == 0` holds for every block start.

| | A. Two run descriptors per page | B. One class per page + arithmetic | C. Class sent by the freeing thread |
|---|---|---|---|
| Record | `u64` per 4 KiB: two of {class, first start, last start} | 1 byte per page: class or MIXED | none on carve; producer writes a byte before the pending bit |
| Publication | owner stores Release; producer (`misuse-checks` only) loads Acquire | same; on mixing, fill the leaf, then store MIXED with Release | producer store, then the existing SeqCst RMW; owner reads after its AcqRel swap |
| Mixed pages | third run onward uses today's leaf byte, no rewrite | up to 255 back-filled bytes per page | no issue |
| Run crossing pages | one descriptor per page touched | same | no issue |
| Stale records | cleared with the sidecar | same | overwritten by each free |
| Bad-pointer checks | **identical to today** | producer cannot reject the uncarved tail or gaps between runs | **weaker**: a wrong `Layout` puts a block in the wrong bin; some interior pointers pass |
| Own-thread cost | 1 store per page | 1 store per page plus back-fill | zero |
| Foreign cost | owner: one load and a multiply instead of three loads | similar | one extra producer store, first-touch faults |
| Gain kept (guess) | ~90 % | ~80 % in `growmix`, ~90 % in `grow64` | ~100 % |

3.2. **Pages that still need a leaf.** I simulated the `growmix` fill in Python; it gives 1,460,193 allocations, the same count as the judge.

| Magazine | Pages with more than 1 run (B needs a leaf) | Pages with more than 2 runs (A needs a leaf) |
|---|---|---|
| 64 slots (`production-fast`) | 7.2 % | 0.2 % |
| 16 slots (`production`) | 37.9 % | 11.5 % |

With only 8 to 64 B sizes and 64 slots, 69 % of pages still need a leaf under A. That case keeps little gain, but `qr` showed none in `phase` either.

## 4. Recommendation: GO with design A

### 4.1. Feature

1. Name: `class-run-records`, off by default, in neither `production` nor `production-fast`.
2. Root `Cargo.toml`: `class-run-records = ["alloc-global", "sefer-segment?/class-run-records"]`. In `sefer-segment`: `class-run-records = []`. No other crate needs it.
3. It stays active under `hardened`, so `--all-features` exercises it.
4. All new code sits under this `cfg`. `production` must stay machine-identical; the `ghost-zero-cost` job is mandatory because `Cargo.toml` changes.

### 4.2. New file `SEG/remote_bitmap/sidecar_bitmap/run_word.rs`

Pure value type, no atomics, no `unsafe`:

```rust
/// Bytes: [code0, lo0, hi0, code1, lo1, hi1, 0, 0]; code = class + 1, 0 = free slot;
/// lo/hi = first/last start granule of the run in this 4 KiB page.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub(crate) struct RunWord(pub(crate) u64);

impl RunWord {
    /// Class code at segment granule `g`; 0 = no start recorded here.
    pub(crate) fn code(self, g: usize) -> u8 {
        let b = self.0.to_le_bytes();
        let l = (g % 256) as u8;
        for s in [0, 3] {
            if b[s] != 0 && b[s + 1] <= l && l <= b[s + 2] {
                let start = SizeClasses::divides(usize::from(b[s] - 1), g * MIN_BLOCK);
                return if start { b[s] } else { 0 };
            }
        }
        0
    }

    /// Word after fresh starts `lo, lo + stride, ..= hi`; `None` = code them in the leaf.
    pub(crate) fn with_run(self, page: usize, lo: usize, hi: usize, stride: usize, class: u8)
        -> Option<Self> {
        let mut b = self.0.to_le_bytes();
        let last = if b[3] != 0 { 3 } else { 0 };
        let used = b[last] != 0;
        let last_hi = usize::from(b[last + 2]);
        if (used && lo <= last_hi)
            || !SizeClasses::divides(usize::from(class), (page * 256 + lo) * MIN_BLOCK) {
            return None;
        }
        if used && b[last] == class + 1 && lo == last_hi + stride {
            b[last + 2] = hi as u8; // the newest run continues
        } else {
            let s = if !used { 0 } else if last == 0 { 3 } else { return None };
            b[s] = class + 1;
            b[s + 1] = lo as u8;
            b[s + 2] = hi as u8;
        }
        Some(Self(u64::from_le_bytes(b)))
    }
}
```

### 4.3. `leaf_classes.rs` (850 lines now, limit 1000)

1. Add field `runs: [AtomicU64; 1024]` to `ClassLeaves`; write it in `initialize_at`. The sidecar span grows from 52 to 60 KiB per 4 MiB segment.
2. Add three accessors: `run_word(page)` loads Acquire (readers), `own_run_word(page)` loads Relaxed (owner), `put_run_word(page, word)` stores Release (owner, sole writer).
3. Add `prepare_run(start, stride, count, class) -> bool`. Only the first page can hold older runs. Return true if `with_run` gives a word for that page's starts; otherwise return `prepare_leaf_only(start)`. Keep consuming the `fail_prepare_after` test countdown for the whole run.
4. Add `issue_run(start, stride, count, class)`.
   - First page: store the new word, or on `None` write its starts with `issue_local` through a prepared cursor (fatal if the leaf is missing).
   - Later pages: `debug_assert` the word is 0, then store one fresh descriptor.
   - Starts per later page without a division: with `256 = q * stride + r`, a page whose first start is `lo` holds `q + 1` starts if `lo < r`, else `q`.
5. `prepared` and `prepare` for non-tile classes: true if `encoded(granule) != 0`, or if a descriptor slot is available; otherwise the leaf check as today.
6. `issue` for non-tile classes: if `encoded(granule) != 0`, return whether it equals `class + 1`, so a mismatch hits the existing fatal. Otherwise issue a run of one.
7. `encoded`: try `run_word(granule / 256).code(granule)` first; if 0, continue with tile and leaf as today.
8. `reset_class_codes`: clear all run words after the tiles.

### 4.4. `route_slots.rs`

1. `prepare_range`: after the tile branch, call `prepare_run`.
2. `issue_fresh_run`: after the tile branch, call `issue_run`, then fill the pointers in a separate loop with no atomics.
3. `prepare_for` and `commit` have no callers for small strides; route them to `prepare` and `issue`.

### 4.5. Invariants

1. **One writer.** Only the segment owner stores run words, so load plus store is enough.
2. **Codes only grow.** A stored word never changes or removes an earlier code. A concurrent reader holding a live block therefore always sees its class.
3. **A descriptor covers one contiguous run.** Any carve in between moves the bump cursor, so the continuation test fails and a new descriptor starts.
4. **Prepare before mutation.** A needed leaf is promoted before bump, live count or word change.
5. **Ordering chain:** issue → handoff of the block → producer's SeqCst RMW → owner's AcqRel swap → read. A recycled heap is covered by its claim and release orderings.

### 4.6. Ghost rules and scopes

Each rule needs an `ok` fixture and the listed mutants.

| Rule | Kind | Mutant |
|---|---|---|
| `class-runs/put-release` | R1 | Relaxed; removed |
| `class-runs/read-acquire` | R2 on `run_word` | Relaxed |
| `class-runs/owner-load` | R2 on `own_run_word` | extra operation |
| `class-runs/sole-writer` | R5: `put_run_word` only from `issue_run` and the reset | call from `encoded` |
| `class-runs/reset-clears-words` | R1 on `reset_class_codes` | clear removed |
| `class-runs/codes-only-grow` | R6 with a `ghost_assert!` in `put_run_word` over all 256 granules | assert removed |

- Add scopes for the three accessors and exclude them from `P8/leaf-classes`.
- Regenerate `docs/verification/GHOST_INVENTORY.md`.
- Add the new file to the path filter in `.github/actions/ci-ghost-guard/action.yml`.
- A Relaxed store is caught only by the linter. Loom cannot catch it, because the block handoff already synchronizes.

### 4.7. Tests and the mutant each must catch

| Test | Mutant |
|---|---|
| Exhaustive single run: every class below 1 KiB, every page residue, every length, all 256 granules | drop `divides`; `hi` off by one; ignore `lo` |
| Proptest, 64 cases: random carve order including tile classes, scalar and batch, reissues; `encoded` equals a dense model | drop the contiguity test; third run overwrites the second; wrong count on a later page |
| Loom, `misuse-checks`: a producer publishes a block while the owner extends, adds a second and a third run to that page | write the word in two steps (clear, then set) |
| Miri: in-place construction, threads, drop | `initialize_at` skips the words |
| Real allocator, **release** build in a child process: 16/32/48 B blocks interleaved, freed by another thread, trimmed, reallocated; no overlap, nothing lost | the `qr` prototype (aborts) |
| Foreign free of an interior address, a gap between runs, the uncarved tail: dropped with `misuse-checks`, abort in release | drop `divides` or the bounds |
| Third run in a page with `fail_next_spills(1)`: state unchanged, retry works | promote after the bump moves |
| Retained reset clears run codes | reset skips the words |

### 4.8. Order of work

1. Add the release foreign-free test and the bad-pointer tests against current code. They must be green before any change.
2. Add `RunWord` with the exhaustive test and the proptest.
3. Wire sections 4.3 and 4.4. Add `SizeClasses::divides` to the nine test harnesses that shim `block_size`.
4. Gate out, under the feature only, test functions whose subject is leaf promotion or two classes at one offset. Do not loosen any assertion; they keep running in rows without the feature. From reading, expect:
   - `b4_r3_batch_issue_leaf_boundary`, `class_code_tile_records`, `class_leaves_publication_miri`, `sidecar_granule_index_exhaustive`, `leaf_pool_chunks`
   - `p419_carve_sidecar_prepare_retry`, `r11_p3_small_sidecar_*`, `r11_ph3a_*`, `r6_b4_class_leaves_drop_frees_promoted_leaves`
   - The CI `--all-features` run gives the exact list.
5. Add rules, fixtures and CI rows: feature with `production-fast`; the same with `misuse-checks`; one release row; warnings check; loom; Miri.
6. Update the README feature table and key count, and the CHANGELOG (`perf(opt-in)`, no speedup claimed).
7. Measure (section 5).

### 4.9. Owner decision on detection

None needed: detection of invalid frees is the same as in `production`. Only design C would need one, and I do not recommend it.

### 4.10. What the implementation does differently

1. `leaf_classes.rs` would pass 1000 lines, so the accessors, `prepare_run`, `issue_run` and the scalar helper are in `SEG/remote_bitmap/sidecar_bitmap/class_runs.rs` (a child module); the scopes and three of the rules name that file.
2. `issue` does not return early for every non-tile class: a recorded code answers, a free descriptor records a run of one, and otherwise today's leaf path runs unchanged (it returns false without a leaf).
3. `prepare` is `prepare_run` of one block, so the fault countdown is consumed exactly as before.
4. `prepare_for`, `commit` and `issue_fresh_run` in `route_slots.rs` are `cfg` twins, so the code without the feature is not edited.
5. A foreign free of a never-issued address without `misuse-checks` aborts at publication in a debug build (the class check is also on under debug assertions) and at the owner's drain in release.
6. Tests gated off under the feature, beyond section 4.8 item 4: `b4_r3_batch_issue_leaf_boundary`, `r6_t40_sidecar_system_alloc` and two functions of `p419_carve_sidecar_prepare_retry`.
7. No real-code mutant entry was added to the ghost catalog; each new rule has a fixture case.
8. Batch carve: `plan_run` works out the first page's word once and `issue_run` stores it; later pages get a directly built word. The slots are filled by one loop, four per step, with a running offset (negated for a reversed fill).

### 4.11. Copy into leaf bytes for segments with foreign frees

1. Why: with the judge's foreign frees the owner spends about 28 more instructions per freed block in the drain than without the feature (Callgrind, 262,144 operations); with own-thread frees +0.2.
2. `ClassLeaves` gains two owner-only words: `foreign_drains` (saturates at 8) and `leaf_coded_to` (bytes). Both are cleared by the retained reset.
3. `note_foreign_drain(bump)` is called only from `RouteSlots::arm_small`, before a notified drain. From the 8th call it writes the leaf byte of every run-recorded start between the mark's page and `bump`, then moves the mark to `bump`. A refused leaf leaves the mark, and that scan decodes run words.
4. A scan with `high_water <= leaf_coded_to` uses the same class lookup as a build without the feature. The test is made once per scan; `BitmapCut` does not grow (`Dense` is absent from the library under the feature).
5. Run words are never changed by the copy. A concurrent producer (`misuse-checks`, debug) probes the run word first, so it needs no leaf byte.
6. Section 1.2 and the memory figures of section 2 hold only for segments without repeated foreign drains. `numa-aware` builds have no notification and never copy.
7. Not measured.

## 5. The deciding measurement

5.1. **Arms:** `f` = `production-fast`; `fr` = `f` + `class-run-records`; `ctl` = the `f` binaries again. mimalloc is not needed for this decision.

5.2. **Size per host:** 12 link orders and 5 rounds.
- The seven `g1_wild_judge` scenarios: 1260 launches (a P631 stage 2 host had 4620).
- `p321_mt_judge`, `xmalloc` `remote`, `fixed64` and `mixed`, 2 and 4 threads: 720 launches.

5.3. **Hosts:** at least 8 complete AMD hosts from at least two CPU classes, and 2 Intel hosts of any kind. Resampling P631 with 8 AMD hosts, the prototype's upper bound stayed at or below 0.963 (`grow64`) and 0.969 (`growmix`) in 95 % of draws.

5.4. **Estimator:** minimum of rounds per link order, mean per host, 95 % t interval over hosts.

5.5. **Validity:**
- `ctl/f` within [0.99, 1.01] in every judge scenario and [0.98, 1.02] in the threaded cells.
- Callgrind on `grow64`: leaf promotions 262,144 in `f` and 0 in `fr`, and refill at least 2.5 instructions per block lower.

| | GO (all) | NO-GO (any) |
|---|---|---|
| `grow64`, AMD | upper bound ≤ 0.975 | point > 0.985 |
| `growmix`, AMD | upper bound ≤ 0.985 | point > 0.995 |
| Peak RSS against `f`, every host | `grow64` at least −55 MiB, `growmix` at least −12 MiB | either missed |
| Peak and end RSS, other scenarios | at most +1 MiB | above +1 MiB |
| `wild`, `phase`, `regrow`, `grow1k`, `large` | AMD upper bound ≤ 1.015, Intel point ≤ 1.010 | AMD point > 1.015 |
| Foreign-free cells, AMD | upper bound ≤ 1.03 | point > 1.03 |

5.6. Anything between is undecided: add one more batch of the same size and count all hosts. If still undecided, the feature stays opt-in.

5.7. **Expected values.**
- Time (guess): `grow64` ≈ 0.960, `growmix` ≈ 0.965, `regrow` ≈ 0.972.
- Memory (computed): about −64 MiB and −17 to −19 MiB.
- The time and foreign-free thresholds are my judgement; I have no noise data for `fr` in the threaded judge.

5.8. Joining `production-fast` changes the build P638 judges, see the status note at the top. Merging the feature switched off does not affect P638.
