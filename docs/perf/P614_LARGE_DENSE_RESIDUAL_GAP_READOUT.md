# P614 — large_dense residual gap readout from the archived P607 diagnostics: analysis-only; runtime and defaults unchanged; `perf(runtime)` is not used

Task #363 step (parent card 162 in `docs/perf/OPEN_ITEMS.md`). Analysis-only document: it reads the ALREADY-COLLECTED P607 diagnostic records (`n=5` diagnostic repeats per arm of the committed `large_dense` job archive), decomposes the `p606_u256k`-vs-`mi` residual into user/kernel/fault components, inventories the levers on the Large path, and preregisters the next-step outcomes. **No new measurement was taken, no code was changed, no default changed, `perf(runtime)` was not used; the P607 archives (`docs/perf/p607/**`) are untouched.** All numbers below live ONLY inside `GENERATED` blocks printed by `docs/perf/p614/p614_diag_readout.py` (`python -B -I -X utf8`, default / `--check` / `--selftest`; verified against `docs/perf/p607/results/manifest.json` per member and cross-checked against the archived `reducer.txt` `mechanism[...]` lines).

## Scope

One question: WHERE is the residual of the best P607 arm (`p606_u256k`, clean parity upper 1.1209018374333202 vs `mi` with a memory violation of 1.116334, `docs/perf/P607_COVERAGE_CACHE_COMBINATIONS_RESULTS.md`, GENERATED `decision` block) on `large_dense` — in kernel time (page faults / madvise / munmap) or in user space? The P607 design §8(d) OUTCOME 3 preregistered exactly this escalation: "if kernel_ms still dominates, the gap is not cache-addressable — escalate to a fault-path diagnostic". The mechanism had never been tested; the diagnostic records were never timing evidence, but they record `user_ms`/`kernel_ms`/`faults` per repeat.

## Allocator layer under test

Direct `GlobalAlloc` calls on static `SeferAlloc` instances at the G1 judge layer (`examples/g1_wild_judge/dispatch.rs`; the P607 statics are built via `SeferAlloc::with_dense_config`, `examples/g1_wild_judge/p607_stack.rs`) — NOT the installed `#[global_allocator]` chain; `mi` is direct mimalloc. A verdict here prices the layer users run through the shipping path, but the behavior of a real application installing these configs as its own `#[global_allocator]` is NOT measured and NOT claimed.

## Identity

GENERATED block (run id, archive sha256, host, repeat counts):

<!-- GENERATED:P614-READOUT:identity BEGIN -->
| item | value |
|---|---|
| CI run id | 50549403130 |
| slot / carrier | p607 / p724-p607-slot-run1-20261219 |
| archive | `docs/perf/p607/results/p607-large_dense.tar.gz` |
| archive sha256 | `1670bc83427182ad45487cd53b995287068c79b17fea3fb751abf84240fa1922` |
| archive bytes / members | 93803 / 763 |
| host_cpu (job) | AMD EPYC 9V45 96-Core Processor |
| clean / diag repeats | 20 / 5 |
<!-- GENERATED:P614-READOUT:identity END -->

The archive is a P607 job artifact (job `p607-large_dense`, ONE host VM, AMD EPYC 9V45 96-Core); jobs and hosts are NEVER pooled — this readout is valid for THIS job only. Judge binaries are not committed; their sha256 travels in the archive sidecars.

## Data inventory

GENERATED block (field → present → producer file):

<!-- GENERATED:P614-READOUT:inventory BEGIN -->
Field presence over ALL large_dense diagnostic records (present = the field is non-null in every record of every arm):

| field | present | source (producer) |
|---|---|---|
| `ns_per_op` | YES | `examples/g1_wild_judge/record_tail.rs` |
| `ns_per_op_raw` | YES | `examples/g1_wild_judge/record_tail.rs` |
| `peak_rss` | YES | `examples/g1_wild_judge/record_tail.rs` |
| `end_rss` | YES | `examples/g1_wild_judge/record_tail.rs` |
| `checksum` | YES | `examples/g1_wild_judge/record_tail.rs` |
| `smaps_errors` | YES | `examples/g1_wild_judge/record_tail.rs` |
| `sampling_ns` | YES | `examples/g1_wild_judge/record_tail.rs` |
| `ops` | YES | `examples/g1_wild_judge/record_tail.rs` |
| `scenario` | YES | `examples/g1_wild_judge/record_tail.rs` |
| `arm` | YES | `examples/g1_wild_judge/record_tail.rs` |
| `seed` | YES | `examples/g1_wild_judge/record_tail.rs` |
| `scale` | YES | `examples/g1_wild_judge/record_tail.rs` |
| `user_ms` | YES | `examples/g1_wild_judge/enabled.rs` |
| `kernel_ms` | YES | `examples/g1_wild_judge/enabled.rs` |
| `faults` | YES | `examples/g1_wild_judge/enabled.rs` |
| `seg_reserved` | YES | `examples/g1_wild_judge/enabled.rs` |
| `seg_released` | YES | `examples/g1_wild_judge/enabled.rs` |
| `config_conflicts` | YES | `examples/g1_wild_judge/enabled.rs` |
| `anon_huge_peak` | YES | `examples/g1_wild_judge/enabled.rs` |
| `anon_huge_end` | YES | `examples/g1_wild_judge/enabled.rs` |
| `thp_req` | NO | `examples/g1_wild_judge/thp_request.rs` |
| `thp_res` | NO | `examples/g1_wild_judge/thp_request.rs` |
| `thp_hinted` | YES | `examples/g1_wild_judge/thp_request.rs` |
| `thp_advised_bytes_delta` | YES | `examples/g1_wild_judge/diag.rs` |
| `pool_req` | YES | `examples/g1_wild_judge/thp_request.rs` |
| `pool_res` | YES | `examples/g1_wild_judge/thp_request.rs` |
| `p222_pool_req` | YES | `examples/g1_wild_judge/enabled.rs` |
| `p222_pool_res` | YES | `examples/g1_wild_judge/enabled.rs` |
| `p222_adaptive_ceiling_req` | YES | `examples/g1_wild_judge/enabled.rs` |
| `p222_adaptive_ceiling_resolved` | YES | `examples/g1_wild_judge/enabled.rs` |
| `p222_seg_reserved_delta` | YES | `examples/g1_wild_judge/enabled.rs` |
| `p222_seg_released_delta` | YES | `examples/g1_wild_judge/enabled.rs` |
| `p222_reuse_delta` | YES | `examples/g1_wild_judge/enabled.rs` |
| `run_seg_reserved_delta` | YES | `examples/g1_wild_judge/diag.rs` |
| `run_seg_released_delta` | YES | `examples/g1_wild_judge/diag.rs` |
| `realloc_counters.realloc_calls` | NO | `examples/g1_wild_judge/realloc_diag.rs` |
| `realloc_counters.realloc_wall_ns` | YES | `examples/g1_wild_judge/realloc_diag.rs` |
| `slow_path_counters.slow_find_segment_calls` | NO | `examples/g1_wild_judge/slow_path_diag.rs` |
| `large_cache_config.effective_budget_bytes` | NO | `examples/g1_wild_judge/diag.rs` |
| `large_cache_config.resolved_headroom_bytes` | NO | `examples/g1_wild_judge/diag.rs` |
| `compact_prefix.effective_compact` | YES | `examples/g1_wild_judge/compact_prefix_diag.rs` |
| `compact_prefix.thp.after_segments` | YES | `examples/g1_wild_judge/compact_prefix_diag.rs` |
| `p429_activation.applicable` | YES | `examples/g1_wild_judge/p429_diag.rs` |
| `p429_windows.alloc` | YES | `examples/g1_wild_judge/p429_diag.rs` |
| `p381_large_cache_hits_delta` | YES | `examples/g1_wild_judge/diag.rs` |
| `small_payload_decommit_wrapper_attempts_delta` | YES | `examples/g1_wild_judge/diag.rs` |
| `binary_mode` | YES | `examples/g1_wild_judge/enabled.rs` |
| `tier1_hits` | YES | `examples/g1_wild_judge/enabled.rs` |
| `refill_events` | YES | `examples/g1_wild_judge/enabled.rs` |
| `slot_arm` | YES | `docs/perf/p607/p607_slot_tools.py` |

Absent from the P607 diagnostic form (question asked, data does not have):
- P481 dense-handle counters (prefault_fresh_large attempts/activations/refusals, prefer_used_large_prefix hits) -- the P607 large_dense judge build has no large-dense-levers prefault oracle
- per-phase (fill / replacement / teardown) time or fault split
- madvise / munmap / decommit call counts (only seg_reserved/seg_released and the p222 deltas are recorded)
- raw per-repeat timestamps or intervals (n=5 medians only: no CI)
<!-- GENERATED:P614-READOUT:inventory END -->

Notes the table needs: `thp_req`/`thp_res` exist as KEYS in the record form but are `null` on every P607 `large_dense` arm (the frozen P607 validators fail any arm carrying a `thp_config`), so they are counted NOT present as values. The `reducer.txt` `mechanism[<slot_arm>]` lines are the same diagnostic records re-printed by the frozen reducer — the script verifies record-level equality before printing any number.

## Readout (GENERATED)

GENERATED blocks (per-arm split and the u256k-vs-mi component deltas):

<!-- GENERATED:P614-READOUT:readout BEGIN -->
Per-arm diagnostic readout, n = diagnostic repeats (NO intervals: median [min..max]; ms fields are 10 ms `times`-quantized; memory columns are medians in MiB = bytes / 1048576). Diagnostic records are NOT timing evidence; the clean timing series is the P607 report's (CI run 50549403130).

| arm | n | user_ms | kernel_ms | ns_per_op | faults | peak_rss MiB | anon_huge_peak MiB | seg_res | seg_rel |
|---|---|---|---|---|---|---|---|---|---|
| `sefer` | 5 | 90 [80..100] | 400 [360..420] | 40790.1 [37755.6..41085.9] | 204428 [195019..214467] | 1942.445 | 1198.000 | 226 | 164 |
| `sefer_control` | 5 | 80 [80..100] | 410 [370..430] | 40324.1 [38006.4..42172] | 204432 [195017..214468] | 1942.523 | 1198.000 | 226 | 164 |
| `p606_u256k` | 5 | 60 [60..70] | 90 [90..100] | 15421.5 [15286.4..15585.5] | 2437 [2342..3224] | 2022.102 | 2016.000 | 198 | 8 |
| `mi` | 5 | 70 [60..70] | 80 [70..90] | 14282 [13867.2..14484.4] | 1589 [1534..1643] | 1810.383 | 1806.000 | 0 | 0 |
| `p607_b1g` | 5 | 60 [60..70] | 100 [90..110] | 15843.7 [15626..16118.3] | 2436 [2337..3223] | 2022.004 | 2016.000 | 198 | 95 |
| `p607_b512m` | 5 | 60 [60..70] | 120 [110..130] | 18308.9 [16911.8..18605.1] | 2745 [2619..3420] | 1987.957 | 1912.000 | 230 | 176 |
| `p607_b256m` | 5 | 70 [60..70] | 200 [200..210] | 26402.2 [25098.4..27193.5] | 3589 [3529..4327] | 1921.980 | 1748.000 | 343 | 318 |
| `p607_h512m` | 5 | 70 [60..100] | 100 [100..110] | 16998.8 [16033..20041.9] | 2441 [2386..3233] | 2004.109 | 1994.000 | 202 | 137 |
| `p607_thp_cap` | 5 | 90 [80..100] | 420 [410..460] | 39367.1 [38464.2..41502.1] | 250008 [245802..272493] | 1992.598 | 1042.000 | 198 | 8 |
| `p607_b1g_cap` | 5 | 90 [90..100] | 440 [420..480] | 42728.2 [41935..45681.1] | 250004 [245801..272493] | 1992.465 | 1042.000 | 198 | 95 |
<!-- GENERATED:P614-READOUT:readout END -->

<!-- GENERATED:P614-READOUT:delta BEGIN -->
Component deltas, `p606_u256k` minus `mi`, medians over the same n=5 diagnostic repeats (numerator/denominator named inline; DERIVED FROM DIAGNOSTIC REPEATS, not timing evidence):

| component | delta (u256k - mi) | share of the wall residual |
|---|---|---|
| wall residual (ns_per_op median delta 1139.42 x ops median 10374) | 11.820 ms | 100% (denominator) |
| kernel_ms median delta | 10 ms | 84.6% (numerator = kernel_ms median delta, denominator = the wall residual above) |
| user_ms median delta (10 ms quantized) | -10 ms | 15.4% implied remainder within quantization |
| faults median delta | 848 faults | per-fault kernel cost ~= 11.8 us/fault (numerator = kernel_ms median delta, denominator = faults median delta) |
| peak_rss median delta | 211.719 MiB (ratio 1.116947; frozen memory rule: ratio > 1.1 AND delta > 64 MiB -> violation) | - |

Base context, `sefer` minus `mi` medians: kernel_ms 320 ms, faults 202839, ns_per_op 26508.1 -- the un-cached base pays a kernel delta orders of magnitude larger than the cached u256k residual.

Cross-check: `mechanism[<slot_arm>]` records in the archived `reducer.txt` equal the `diag.jsonl` records exactly for all 10 slot arms carrying mechanism lines (verified before this block is printed).
<!-- GENERATED:P614-READOUT:delta END -->

Reading, observation separated from conclusion:

- **Observation** (GENERATED `readout`/`delta` blocks): in the `p606_u256k`−`mi` residual the `kernel_ms` median delta is 10 ms of an 11.820 ms wall residual (84.6%, numerator = kernel_ms median delta, denominator = ns_per_op median delta × ops median); the faults median delta is 848 faults (~11.8 µs/fault implied); the `user_ms` median delta is −10 ms on a 10 ms-quantized scale (the `times` field granularity is 10 ms, so the user component is bounded by ±10 ms per arm). The same diagnostics show the LEVER hierarchy the cache arms already bought: uncached `sefer` pays kernel_ms 400 [360..420] with faults 204428 [195019..214467], while every cache arm without a cap pays ≤ 200 ms; the two cap arms (`p607_thp_cap`, `p607_b1g_cap`) pay 420–440 ms with ~250 000 faults — the THP-budget cap re-creates the fault storm it was meant to bound.
- **Conclusion (X)**: kernel time dominates the residual within the resolution these diagnostics have. This is consistent, not proven beyond the 10 ms quantization and n=5: see Confounds.

## Candidate levers and flag documentation plans

Inventory of EXISTING handles on the Large path (name, where set, default, units) — none change here:

| handle | where | default (units) |
|---|---|---|
| `LargeCacheConfig.budget_bytes` | `crates/core/sefer-policy/src/large_cache_config.rs:250` | `None` (unbounded; per-shard hard ceiling, bytes) |
| `LargeCacheConfig.headroom_bytes` | same file `:258` | 256 MiB (decay trigger/target, bytes) |
| `LargeCacheConfig.decay_interval_ms` / `decay_rate_percent` | same file `:264` / `:274` | 1000 ms / 10 % per tick |
| `LargeCacheConfig.huge_page_mode` | same file (`thp` section) | `ThpTuple::DEFAULT` (`Always` on supported Linux) |
| `LargeCacheConfig.huge_page_block_min_bytes` | same file | 8 MiB (bytes) |
| `LargeCacheConfig.huge_page_budget_bytes` | same file `:330` | `0` = unlimited advised bytes |
| `LargeCacheConfig.huge_page_gradient` / extent | same file | `CAUTIOUS` / `PayloadPrefix` |
| runtime THP setter `SeferAlloc::set_huge_page_policy` | `src/global/sefer_alloc/core.rs:648` | first-config tuple; runtime publication versioned |
| Handle A `prefault_fresh_large` | `crates/core/sefer-alloc-core/src/alloc_core/large_dense_flags.rs:50` (`MADV_POPULATE_WRITE` on fresh Large reservation) | `false` (feature-gated `large-dense-levers`; first-config-wins, conflicts counted) |
| Handle B `prefer_used_large_prefix` | same file `:52` (best-fit tie-break prefers THP-usable cached prefix) | `false` (same gating) |
| `huge_page_after_segments` (small-segment THP threshold) | `LargeCacheConfig` | 4 segments |

Candidate flags (NONE implemented; default = today's behavior in every case; direction is **hypothesis, not measured** — the only measured fact is that the residual is kernel-side and fault-shaped at ~11.8 µs/fault):

- **CAND-1 `fresh_large_prefault`** (promote Handle A out of the `large-dense-levers` bench feature into a documented `LargeCacheConfig` field): type bool, default `false` (= today), direction hypothesis: fewer page faults inside the timed window on fresh Large reservations (kernel moves faults from the workload's first touch into the allocation call, where MADV_POPULATE_WRITE batches them) → less `kernel_ms` in `large_dense`; cost: the syscall time is still paid, just relocated, and may not shrink the total at all.
- **CAND-2 `prefer_used_large_prefix`** (same promotion for Handle B): type bool, default `false` (= today), direction hypothesis: more reuse of THP-usable cached prefixes → fewer fresh mappings → fewer faults (the residual is 848 faults) → less `kernel_ms`; cost: deviates from pure best-fit, may raise fragmentation or hurt sparse workloads.
- **Explicitly DO-NOT** (data says against): any THP advised-bytes cap or tighter budget as a time lever — the cap arms pay 3× parity uppers with ~250 000 faults (P607 GENERATED `decision` block; this readout's `readout` table shows faults 250004–250008 vs 2437).

**Documentation plan (applies to EACH candidate; without it a candidate is incomplete):**

- **rustdoc (public API)**: what the field does (mechanism name and OS call), units (bytes / bool), accepted range and clamps, exact default = today's behavior, when to enable (dense Large workloads with a measured `kernel_ms`-dominated residual), the measured time/memory trade-off with the numbers quoted from THIS document's GENERATED blocks (84.6% kernel share, 848 faults, 11.8 µs/fault) and from P607 (parity uppers, memory violations) marked as one-host evidence, interaction with `budget_bytes`/`huge_page_*` fields, first-config-wins semantics and `config_conflicts_total()` accounting (mirroring the P481 flag module's contract, `crates/core/sefer-alloc-core/src/alloc_core/large_dense_flags.rs:31-45`).
- **README**: settings table row + a "when to use" paragraph.
- **CHANGELOG**: entry under the current month block when the flag lands.
- **Tests in `tests/`**: default behavior unchanged; boundary values (false / true, clamps if any); config-conflict test counting `config_conflicts_total()` on a second differing publication.
- **Acceptance checklist**: rustdoc names units+range+default+trade-off with cited measured numbers; README row; CHANGELOG entry; the three tests green on CI; no default change; first-config-wins documented.

## Preregistered next-step outcomes X/Y/Z with the verdict

Preregistered HERE, before any new measurement:

- **X — kernel time dominates the residual** → next step: a NEW preregistered fault-path slot **P615** (not a P607 rerun): arms = existing handles (`prefault_fresh_large`, `prefer_used_large_prefix` behind `large-dense-levers`) plus the candidate flags CAND-1/CAND-2 as experimental judge arms (minimal judge edits only; `Cargo.toml` untouched; collection emulation as in P610: RESULT-preamble records, block-local positions 1..4, `order.txt` with the arm order per block); significance criterion per the owner's word ("10% — уже хорошая разница"): a difference is substantial at ≥ 10% in time OR in memory relative to the `sefer`-base `u256k` arm in this scenario; what to read at the peak: per-arm `kernel_ms`, `faults`, `user_ms`, `anon_huge_peak`, plus the P481 prefault counters as activation oracles.
- **Y — user space dominates** → a different lever class (instruction/cache-miss work in the alloc/free path), a different design; NOT selected.
- **Z — data insufficient** (n too small or fields missing) → extend the judge first; NOT selected: the fields exist and the split is unambiguous at their resolution.
- **VERDICT: X.** The kernel_ms median delta is 84.6% of the wall residual (GENERATED `delta` block), and the fault counts co-move with every arm's time (cap arms: +250 k faults, +3× parity upper).

## Confounds and limits

- n=5 diagnostic repeats, no intervals, no CI — low power; the 10 ms `times` granularity bounds the user/kernel split at ±10 ms per arm. The 84.6% share is consistent across min/max ranges (kernel 90–100 vs 70–90 ms) but is not a statistical estimate.
- ONE host VM for this job; the P607 clean parity numbers come from the same job's clean series; nothing is pooled across jobs or hosts.
- Diagnostic records are not timing evidence; the clean series remains the canonical time source (P607 report).
- mimalloc internals are not observable in these records — the mi kernel/user split is measured from outside the allocator.
- `user_ms` + `kernel_ms` ≈ wall within ~10 ms per arm; sampling effects (`sampling_ns` present) are not decomposable from this data.

## What is NOT established

- That removing the fault delta would close the parity gap (the 1.1209 upper has contributions from the quantized user side too).
- Any causal mechanism inside mimalloc.
- Any effect of CAND-1/CAND-2 (never measured; hypotheses only).
- Applicability to an installed `#[global_allocator]` (direct-GlobalAlloc judge only).

## Do not repeat / revisit trigger

Do NOT re-derive this readout from the same archive — the script's `--check` is the reproduction path. Do NOT rerun P607 to answer the mechanism question. The revisit trigger: a NEW measurement that changes the kernel/user split (P615 or a successor), a change of the diagnostic record form, or a host-class change.

