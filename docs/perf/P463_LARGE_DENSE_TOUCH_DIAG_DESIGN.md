# P463 — `large_dense` touch diagnostic (experiment 2)

**Status: design + judge diagnostic + manual slot/reducer only. Not measured.** This is
measurement-only, no default changed, sample shares and Ir are not times. Existing G1 and
P428/P429/P448/P496 behavior remains unchanged when `G1_TOUCH_DIAG` is not enabled; this
experiment adds no product hook or per-operation hook. P463 is an intentional target-only
manual diagnostic build (compiled with `G1_TOUCH_DIAG=1` at build time and run with runtime
`G1_TOUCH_DIAG=1`), not an ordinary binary; a compiled-in slot binary with runtime
`G1_TOUCH_DIAG` absent does only a compile-time-constant check, one env lookup and a
fail-closed runtime-off state marker at startup, with no snapshot or counter read; a
default build without the compile-time flag short-circuits before any env lookup or
per-thread state.

## Scope and decision question

P455 §§5–6 proposes phase accounting separate from range/event attribution. This
experiment asks whether controlled same-range discard/re-touch and a no-release
control can calibrate an event ledger sufficiently to choose one later diagnostic
or retention contrast. It does not estimate a “repeat-touch share” from process
fault totals. Target workload is `large_dense`; only that scenario receives this
specific boundary output. `large` is not a dense diagnostic target. The workload
and ordinary clean judge timing remain independent of the optional accounting.

P429 remains its own preregistered lever measurement; P463 must not be folded into
P429 windows or represented as a P429 result. P502/P380 flame shares are sampled
stack membership and not event counts, fault counts, causal page attribution, or
time. P380's `page_fault_any_exc` can include read/write/instruction/other faults;
its memory-syscall category is sample membership. Neither flame data nor Callgrind
Ir substitute for this diagnostic.

## Two independent evidence layers

### A. Phase-only process accounting

The P455 module samples `getrusage(RUSAGE_SELF)` at the timer start, actual workload boundaries, and immediately after timer stop. The `timer_start` snapshot is taken immediately before the main `Instant::now()` timer starts (after setup, outside the timed region). Boundaries are `timer_start`, `initial_wave_end`, each 1,000-replacement interval end, the final replacement boundary after the last operation but before free_all's live-peak sampler, `final_free_end` after free_all, and `timer_end`. Scale 1 reports 8 intervals and scale 2 reports 13 (exactly 8/13 stored points before `timer_end`, then 8/13 intervals), with fixed-capacity point storage and no allocations at timed boundary callsites. Capacity and exact boundary/count checks fail closed with exit 2 rather than panicking. The snapshot precedes the existing sampler; sampler work is charged to the following interval. Final readout is post-timer; these counters are not range attribution.

The manual slot must additionally preserve ordinary raw stdout/stderr and external
`perf stat` records when that tool is available. Compare corresponding `perf stat`
minor/major fault counts with the `getrusage` deltas, but show them as separate
fields: `getrusage` includes the judge process over its explicit boundary interval;
`perf stat` scope depends on its invocation and includes its own wrapper/start-stop
and any external processes unless constrained. Record boundaries, status and
explicit signed residuals; never sum overlapping counters or conceal residuals.
When a counter/tool is unavailable, record unavailable/unknown, not zero. Page
fault counts, CPU counters, elapsed time, samples, and Ir are distinct units.

### B. Range/event attribution (separate, external manual trace)

The judge does not invoke `strace`, `perf`, or any other tracing command. The
manual slot/operator may capture kernel tracing externally and must retain raw
trace files, stderr, exit status and tool/version/command metadata. An attribution
record must preserve each `mmap`, `munmap`, `madvise`, and `mprotect`: event ID,
address, length, advice/protection where applicable, syscall result/errno, phase,
allocator arm, and links (when actually observable) to fresh reservation, cache
hit, deposit, eviction, reject, and touch. Include reservation generation; a new
mapping at a reused virtual address is a new generation, not a cache hit. Retain
links as absent/unknown when unavailable; do not reconstruct them from aggregate
counters. Record per-page writes only if independently observed and linked to the
range generation. Keep Small/Large origins distinct.

Trace completeness is not presumed. Use explicit loss/drop counters, buffer
statistics, unmatched records and parser errors. Any potentially lost/unlinked
trace makes the affected phase/range `unknown`; do not publish a complete event
census or a repeat-touch percentage. Aggregate `getrusage`, VMA census, syscall
counts, fault samples, or advice counters cannot manufacture address linkage.

## Calibration and preregistered classifications (P455 §5)

- **Positive:** reserve/write a range; issue confirmed successful `MADV_DONTNEED`
  or confirmed native release on that exact address+length and generation; touch
  the same range again. Record advice result and later touch evidence. This proves
  the control sequence occurred, not that a particular fault was caused by it.
- **Negative:** reserve/write and re-touch the same range without any release or
  discard operation. Record the absence only if the trace's scope and loss checks
  support it; otherwise `unknown`.
- Classify per observed touched page/event as (a) new reservation/first touch,
  (b) previously untouched tail of an old reservation, (c) previously written
  page with no recorded return/discard, (d) previously written page after
  confirmed discard, or (e) unknown. Separately label cache hit/deposit/evict/
  reject and reservation generation. These are event-linked labels, not inferred
  from a process fault count.
- Successful `MADV_FREE` only permits later reclaim; it does not establish that
  reclaim happened and cannot qualify as confirmed discard. `MADV_DONTNEED` result
  and subsequent same-range event are required for the positive control.
- If trace loss is possible, any affected pages/ranges are unknown and no
  “repeat-touch share” is reported. No-event-address evidence permits phase deltas
  only, without causal page-level attribution.

## Slot, collection and limits

This is a manual, undispatched diagnostic target build, not an ordinary binary: the slot
builds the judge with `production internals` and build-time `G1_TOUCH_DIAG=1`, and runs it
with runtime `G1_TOUCH_DIAG=1` only. Invalid present runtime values (anything other than
exact `1`) fail closed with exit 2; absent runtime env marks one runtime-off state and
remains off (repeated `begin` fails closed; non-Linux runtime-off `finish` returns an empty
phase string). A non-Linux active runtime env fails closed before the workload.

The judge parses the arm and the actual scale input once after arm selection and runs P463
preflight before the P429 guard, the P461 callgrind/flush-ablation startup, P422 idle setup,
the THP baseline, P448 begin and every `Run` allocation. Preflight rejects non-`large_dense`
scenarios, scale spellings other than exact `1`/`2` (absent defaults to 1), active P429
(`p429_diag::active` is the pure build-config gate), present `WJ_SPLIT`/`WJ_PROF`, and active
or malformed `WJ_P448_NO_FLUSH_DIAG` (raw `var_os`: exact `1` conflicts, any malformed
present value fails closed, absent/`0` is inert, and this read happens only when runtime
`G1_TOUCH_DIAG` is exactly `1`). `WJ_PHASE_DIAG` alone is not rejected: P428's markers are
routed only to grow64/growmix, and P448 targets only grow64/growmix at scale 1, so neither
is an active `large_dense` target; P496 has no runtime or build hook and no `large_dense`
callpath in this judge. P429's own instrumentation guard remains after P463 preflight and is
unchanged for non-P463 rows. The `timer_start` snapshot is taken immediately before the main
wall timer; the final `timer_end` snapshot is taken immediately after timer stop.

The slot build does not enable `large-dense-levers` or `bench-internals` (`production`
supplies `alloc-decommit` and `internals` is explicit), so P429's exact activation
conjunction is absent and no slot P429 windows/data are expected. If separate P429 results
exist, they live in distinct artifacts and are never joined, summed, or represented as P463
phase evidence.

The manual slot's artifact pipeline is: `p463-out/` retains raw calibration
(`calibration.json`, `calibration.status`, `calibration.syscalls.stdout/stderr`), tool and
trace status (`tool-availability.txt`, `trace-status.txt`), and for each stem
`large_dense_{arm}_rep{rep}` (ten `sefer` and ten `mi` records) the judge stdout/status,
raw `perf stat` CSV, optional syscall stdout/stderr/status, optional `.strace-status`, and
explicit `.loss` marker. `p463_slot_tools.py collect <outdir>` validates all 20 judge rows
(one final JSON line, exact scenario/arm, optional explicit rep match, positive ops, exact
phase boundary sequence and non-negative counters, status) and writes `records.jsonl`; the
raw artifacts remain alongside. `p463_slot_tools.py reduce <records.jsonl>` requires the
exact 20-row `(arm, rep)` matrix, re-validates each phase record, reports phase-only status
and descriptive signed `perf - getrusage` residuals, and keeps any `p429_windows` in a
separate field. Malformed/multiple JSON, mismatched scenario/arm/rep, nonzero status,
missing stdout/status, missing/duplicate/mismatched matrix rows, and bad phase data reject.
Invalid or missing calibration or trace artifacts are retained raw and do not discard valid
phase-only evidence.

`address_status` is normally `BLOCKED_UNKNOWN_TRACE`; there is no causal decision. Linux
`strace` here records selected syscalls but has no fault-address/touch linkage and exposes no
loss counters. Its presence or absence, an absent `.loss` file, raw strace text, malformed
counts, missing sequences or nonzero loss counters never prove zero loss or address
classification; malformed structured evidence stays blocked without discarding phase
evidence. Address status remains blocked unless complete structured address events are
supplied and self-validated; even a validated control sequence is calibration only and cannot
establish Sefer causality. Calibration exercises independent positive/negative ranges to
check control/trace plumbing, not Sefer allocation, cache or page-fault behavior.

External `perf stat` CSV is preserved raw; the parser takes each minor/major count from CSV
field 0. When both events parse, signed integer `perf - getrusage` residuals are reported
descriptively only: perf wrapper/process scope differs from judge `getrusage` timer-boundary
scope, so residuals cannot qualify evidence or be converted into an exact pass. `p429_windows`,
if separate P429 results supply them, remain separate and are never summed with getrusage or
joined into P463 phase data. No numeric result rows are currently published; see
`docs/perf/p463/P463_RESULTS.md`.

This diagnostic does not prove syscall/event completeness, causal page-level attribution,
reclaim after `MADV_FREE`, or a fraction of repeated faults. No lever recommendation,
performance benefit, timing attribution, causal decision, or default change is asserted.
