<!-- Task #257 — 2026-12-02 -->
# 257 — design note: avoiding the useless negative `linear_scan` in `AllocCore::find_segment_with_free_impl`

> **Replacement report.** The previous contents of this file were a WRONG
> report (a directory snapshot-copy investigation, superseded by later
> work); this file replaces them wholesale. Read-only research: no tracked
> source edits, no builds/tests/benches/miri/loom/sanitizers, no git writes
> (CLAUDE.md "Compilation, tests, builds: GitHub CI by default"). All
> verification is GitHub CI only (§4). Labels per paragraph: **OBSERVED** =
> read directly from source in this worktree or from supplied data
> artifacts; **INFERRED** = arithmetic on OBSERVED facts; **ESTIMATE** = no
> direct evidence. Artifacts are cited by filename only. Data files: the
> sibling `p375/audit/` and `p375-audit.mjs`, `p327/g1-callgrind-46598078235/`,
> `p329/g1-callgrind-scale-46599587331/` trees.

## 1. Verified facts, source lines, profile

### 1.1 The code path (OBSERVED,
`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/scan.rs`)

- `find_segment_with_free_impl` at scan.rs:224; wrappers
  `find_segment_with_free` :106 and forced-rescue
  `find_segment_with_free_forced` :127 (rescue never suppressed).
- Directory-driven block (:285–) runs only when
  `!self.directory_sidecar.is_null()`: `scan_directory_candidates`, then
  `process_ingress` (SC-6 armed heaps, :307), then `trust_negative`
  (:329 routed-unarmed/informed, :335 routed+numa, :337 otherwise).
  - routed + unarmed (`ingress.is_none()`): `trust_negative = false` →
    EVERY discovery falls through to `linear_scan` (:366). R12-03 comment
    (:311–319): pending sidecar ingress can make the owner directory
    negative while a free block exists.
  - routed + armed: trusted; a negative miss increments
    `directory_miss_streak[class_idx]` and returns `None` early until
    `DIRECTORY_MISS_FULL_SCAN_PERIOD` (= 64, OBSERVED
    `segment_directory_impl.rs:63`) misses, then one revalidation scan.
- **The unguarded fall-through (OBSERVED):** when the directory sidecar
  is NULL (R6-T32 cold trim released it), the whole directory block
  including the streak/trust logic is SKIPPED and `linear_scan` runs
  unconditionally on every discovery call, even for an armed heap with an
  empty ingress. `maybe_materialize_directory` (:409 area) only
  materializes lazily inside the scan.
- `linear_scan` (:402–): enumerates active-Small slots via
  `table.next_active` in a cursor-ordered two-leg loop `[(start,n),(0,start)]`
  (:460–465) — the class cursor controls ORDER only, every active slot is
  visited exactly once (B4 §11 comment). Per slot: fresh `base_at` +
  kind check, pre-drain `bin_table().head(class_idx)` read, U31-gated
  optional `drain_segment_sidecar`, and the hit check `head != FREE_LIST_NULL`.
- U31 `defer_drains` (:270–279): true when armed OR when the
  `sidecar_drains_deferred` window is open — so for an armed heap the
  scan is already a **bins-only loop** (no drains); what remains per
  iteration is the active-bitmap walk + one `head` load (~14 instructions,
  OBSERVED in the per-instruction listing below).

### 1.2 SC-6 / ingress state — finding (b) (OBSERVED,
`crates/core/sefer-segment/src/segment/segment_route/directory/ingress.rs`
and `find_segment/ingress_discovery.rs`)

- `HeapIngress` is a static per-registry-slot cell array
  (`INGRESS_CELLS = 4096`, `INGRESS_WORDS = 64`; one bit per segment-table
  slot). `HeapIngress::of(owner)` returns `None` for the fallback heap and
  owner ids ≥ 4096.
- **Arming:** a heap is armed iff it is routed (`table.is_routed()`) AND
  its route owner resolves to a cell (`ingress()` = `route_owner().and_then(HeapIngress::of)`,
  ingress_discovery.rs:62). Routes are born ARMED or NOTIFIED
  (`SegmentIngress::new`).
- **Handshake (store-buffering):** producer, after terminal publication:
  `pending.fetch_or(SeqCst)` then `state.load(SeqCst)`; if ARMED → CAS
  ARMED→NOTIFIED and set the bit in the heap's cell. Owner, per
  discovery: `process_ingress` = `take()` notified slots → for each,
  `arm_small_route` (ARMED store Release + SeqCst fence) **before** a full
  `drain_segment_sidecar`, then check `head(class_idx)`.
- **What the U31-open bins-only loop does per iteration** (for an armed
  heap): skip the drain entirely (defer_drains), read
  `bin_table().head(class_idx)`; empty → next slot. Nothing else.
- **Trust consequence:** an armed heap MAY trust a negative (ingress poll
  is the safety net) but only inside the materialized-directory block; an
  UNARMED routed heap must scan because producers on its routes never
  notify (state NOTIFIED ⇒ `after_publish` skips the notify).

### 1.3 Profile facts — finding (a)

p375 instr-level audit (`p375-audit.mjs <p375/audit> <scenario> 6
find_segment_with_free_impl`; all six scenarios, sefer arm) — **OBSERVED**:

| scenario | ops | find_segment calls | calls/op | excl Ir/call | **Ir/op** | scan-loop slot iterations/call |
|---|---|---|---|---|---|---|
| grow64 (scale 0.125) | 4,194,304 | 131,072 | 0.03125 | 656.3 | **20.51** | **14.549** |
| grow1k (scale 0.125) | 262,144 | 8,192 | 0.03125 | 656.3 | **20.51** | **14.548** |
| growmix (scale 0.125) | 731,010 | 22,853 | 0.03126 | 373.3 | 11.68 | 6.877 |
| regrow | 274,218 | 6,211 | 0.02265 | 462.8 | 10.47 | 9.571 |
| wild | 699,371 | 496 | 0.000709 | 135.4 | 0.096 | ~0.51–0.75 |
| phase | 5,738,717 | 2,756 | 0.00048 | 173.7 | 0.083 | 2.189 |

- The dominant hot region in grow64/grow1k IS the linear-scan slot loop
  (tzcnt/next_active + `head` load at uniform 14.55 executions/call).
  The directory snapshot+word-scan prologue executes on only ~9.5% of
  calls (per-instruction weight 0.095) — the miss scan is the cost, not
  the directory walk. **OBSERVED.**
- `process_ingress` is called ~once per discovery (edge
  `find_segment_with_free_impl -> process_ingress`, 21 Ir/call, no hit)
  → the heap in this profile is **armed** and the ingress is consistently
  empty, yet the full slot scan still runs every call. **OBSERVED.**
  INFERRED: this is the NULL-sidecar fall-through of §1.1 (the armed
  trusted-negative streak path would return `None` without scanning).
- **Reconciliation with the multi-scale data** (raw `p329/g1-callgrind-scale-46599587331/`
  `grow{64,mix}-{0.03125,0.125,0.25}-sefer.out` parsed directly with a
  callgrind-format parser; summary lines cross-checked) — **OBSERVED**:
  total Ir/op grow64 = 144.63 (scale 1/32), 155.76 (1/8), **147.63
  (1/4)** — NOT monotone; the reviewer's "155.8 at 1/4" is actually the
  1/8 value. `find_segment_with_free_impl` self Ir/call = 274 (1/32),
  656 (1/8), 403 (1/4); `calls/op` = 0.03125 at ALL scales (growmix same
  pattern). **INFERRED:** the per-call scan cost does not grow
  monotonically with scale, so the reviewer's "growing 0→29 segments"
  ramp hypothesis is NOT supported; the slot count (~14.5 at 1/8) is a
  property of the active-Small population at that scale, not a
  scale-law. There is NO contradiction: the 1/32→1/8 total growth
  (+11.2 Ir/op) is not inside `find_segment_with_free_impl` proportionally
  (its self Ir/op grows 8.56→20.51 but falls back to 12.58 at 1/4).
- **Active segment count:** ~14.55 slots scanned per call at scale 0.125
  is OBSERVED as an iteration count; the underlying per-class segment
  distribution is NOT present in any data artifact (callgrind has no
  heap state) — see §5. The reviewer's "32 segments at 128 MiB / 4 MiB
  segment" arithmetic is INFERRED-ONLY and unconfirmed; gross ceiling
  14.55 × ~30 Ir/slot × 0.03125 ≈ 13.6 Ir/op loop + ~220 Ir fixed prologue
  × 0.03125 ≈ 6.9 Ir/op ≈ 20.5 Ir/op total. **INFERRED** (the earlier
  20.5 is NOT "including callees": the p375-audit `excl` column already
  excludes callees; callees like `process_ingress` add only ~0.45 Ir/op).
- p327 (`g1-callgrind-46598078235/`, six scenarios, different older
  binary snapshot) shows the same shape at much lower absolute cost —
  find_segment self Ir/op 5.38/5.37/5.84/2.81/0.21 (grow64/grow1k/growmix/
  regrow/wild), calls/op 0.03125/0.03125/0.0313/0.0226/0.0027, phase
  0.0005. **OBSERVED.** INFERRED: build-to-build variance is large; the
  p375 numbers are the current reference.

### 1.4 Writer inventory — finding (c) (OBSERVED, grep + read)

Every bin-head transition goes through exactly these sites (grep over
`crates/core` for `.set_head(` / `init_in_place`):

| # | site | transition |
|---|---|---|
| 1 | `alloc_core_small_impl.rs:400` | pop path: nonempty→empty possible (R7-A2 directory maintenance in same block) |
| 2 | `alloc_core_small_impl.rs:606` | batch pop (`consume_small_cuts` drain legs): set to first un-popped node or NULL |
| 3 | `dealloc.rs:180` | local push: empty→nonempty |
| 4 | `alloc_core_small_magazine.rs:894` | magazine flush (`flush_class_internal` park/flush leg): empty→nonempty when ≥1 accepted |
| 5 | `alloc_core_small_pool/decommit.rs:235` | decommit reset-to-empty: all heads = FREE_LIST_NULL |
| 6 | `alloc_core_small_reclaim.rs:112` | **sidecar record reclaim push** (strict-trim cut being committed LIVE→FREE), not pool reuse |
| 7 | `segment_header_impl/descriptors.rs:190` | `BinTable::init_in_place`: all heads = FREE_LIST_NULL (called from `reserve.rs:466` fresh segment and `bootstrap.rs:163` primordial) |

Non-`set_head` routes creating nonempty heads: NONE found — heads are
written only via `set_head` and the two `init_in_place` calls (both
initialize EMPTY). **OBSERVED.** Indirect routes that END at those sites:
`drain_segment_sidecar`/`consume_small_cuts` (→ #2/#1), magazine
overflow/park (→ #4 via flush, or #3 via sequential dealloc_small),
U31-deferred drains (write nothing while deferred; pending bits stay
pending, release is credit-gated), pool recycle (→ #5 reset then normal
push), large-to-small reuse (goes through the same fresh-reserve path →
#7). **OBSERVED** (read of the call chains).

### 1.5 Consequence of a missed free block (soundness envelope)

**OBSERVED:** when `find_segment_with_free*` returns None the refill
closure falls through to `try_carve_batch` (callgrind edge in
`p375/audit/cg-grow64-sefer.out.gz`: `refill_magazine_slow::{closure#0} ->
try_carve_batch`, 310.93 Ir/call) i.e. a fresh carve/reserve of a new
segment; `class_cursor.rs:220` and the rescue wrappers
(`alloc_core_small_impl.rs:171/271`) likewise treat None as
carve/rescue. **INFERRED:** a suppressed negative scan therefore costs
only bounded memory growth (fresh carves during the suppression window)
— never metadata corruption: the pending remote blocks stay in the
sidecar bitmap (credit-gated release), heads stay consistent (§1.4
writers are untouched), and the next revalidation scan drains them.

## 2. Candidate table

Ir saved = the OBSERVED per-op `linear_scan` cost removed; Ir added =
new bookkeeping per operation. "per op" = per allocator op of the
scenario. lo = lower bound, est = expected, hi = upper.

| id | candidate | Ir saved lo/est/hi per op (grow64) | Ir added per op | memory / protocol risk | size | tests |
|----|-----------|-----------------------------------|-----------------|------------------------|------|-------|
| C1 | per-heap remote publication epoch + per-class local nonempty bit | 0–0.5 / 0.5–3 / 8 | ESTIMATE +2–4 on every empty↔nonempty publish (8 writer sites of §1.4, incl. hot `dealloc.rs:180` push and pop #1/#2); epoch check on discovery | exact maintenance required at ALL 8 sites or frees are hidden permanently — UNSOUND if any site is missed; direct precedent: per-segment `free_classes` bitmap measured +9 Ir on all four churn benches (docs/perf/OPEN_ITEMS.md resolved item) | files ~3, ~80 lines | heavy |
| C2 | earlier arming / proof-based unarmed single-thread skip (give every routed heap a cell, or skip scan when heap provably has no remote writer) | 0 / 0.5 / 8 | ESTIMATE +1 SeqCst `state.load` per producer terminal publish on previously-unarmed routes (ingress.rs `after_publish`); no owner-side add | sound ONLY via the existing proven ingress handshake; extending cell allocation to the fallback heap is a registry protocol change (INGRESS_CELLS=4096 static); "single-thread proof" is a runtime invariant not expressible today | registry + route files, ~60 lines | loom (ingress rules) |
| C3 (RECOMMENDED) | bounded stale negative for the NULL-sidecar armed fall-through: reuse `directory_miss_streak` + `DIRECTORY_MISS_FULL_SCAN_PERIOD` (=64) in the `directory_sidecar.is_null()` branch, exactly like the trusted path | 0 / 19.9 / 20.5 (grow64+grow1k); growmix 11.5; regrow 10.3; wild/phase ≈0.09 | ~0 (reuses existing streak field; +1 predictable branch per discovery ≈ ESTIMATE +1 Ir/call ≈ +0.03 Ir/op) | bounded: a remote free is discovered ≤64 misses late; meanwhile allocs carve fresh segments (§1.5: memory growth only, no corruption); decommit deferral identical to shipped U31 | 1 file (scan.rs), ~10 lines | §4 tests |
| C4 | per-class segment-slot availability bitmap, exact maintenance | same gross ceiling as C1 | ESTIMATE +4–9 per publish (bitmap write at every push AND every drain-to-empty; rejected-precedent magnitude) | same unsoundness envelope as C1 | ~100 lines | heavy |
| C5 | status quo | 0 | 0 | none | 0 | existing |

C3 savings arithmetic (INFERRED from OBSERVED 1.3): linear_scan runs once
per 64 misses instead of once per miss → grow64/grow1k 656.3/64 =
10.3 Ir/call × 0.03125 = 0.32 Ir/op kept, i.e. saved ≈ 20.51 − 0.32 −
0.03 added ≈ **20.2 Ir/op**; growmix ≈ 11.3; regrow ≈ 10.1; wild/phase <
0.1 (calls/op tiny).

## 3. Recommended design (exactly one sound design)

**C3 — extend the shipped bounded-stale-negative machinery to the
NULL-sidecar armed fall-through.** OBSERVED basis: the trusted path
already proves the protocol (streak + period + forced-rescue exclusion +
`directory_authoritative_miss` / `directory_fallback_scans` counters);
the unsuppressed case exists only because the streak logic lives inside
the `!self.directory_sidecar.is_null()` block.

- **Mechanism:** in `find_segment_with_free_impl`, when
  `directory_sidecar.is_null()` and this is a routed discovery
  (`table.is_routed()`), NOT a rescue (`_context.rescue == false`), and
  the heap is armed (`ingress.is_some()`), increment
  `directory_miss_streak[class_idx]`; while the streak < 64 return
  `None` (the caller carves, §1.5); on streak == 64 reset the streak and
  run the revalidation `linear_scan` (which also
  `maybe_materialize_directory`s, rebuilding the directory sidecar and
  permanently re-entering the trusted fast path). Unrouted heaps and
  rescues keep today's behavior byte-for-byte.
- **Soundness argument:** (i) the heap is armed, so every remote
  publication either was drained before arming or sets the ingress bit;
  `process_ingress` continues to run before the early `None` return, so
  a NOTIFIED slot immediately triggers its drain — the suppression can
  only delay frees that produced NO notification in an already-drained
  sidecar, which are impossible (producer publishes into sidecar pending
  before checking ARMED; if the sidecar was drained the producer saw
  NOTIFIED and notified). (ii) Own-thread pending frees live in the bins
  (push #3) — but this heap's magazine tcache serves own-thread reuse
  before refill; refill-without-any-free-block means the bins are truly
  empty. (iii) Worst case a remote free is seen ≤64 misses late: the
  interim cost is fresh carves (memory growth, credit-gated release
  unchanged) — never a missed live-block, never corruption (§1.4, §1.5).
  (iv) No new atomics → no new loom surface; the existing
  `active-kind/consume-before-finish-scan` ghost scope is untouched (the
  scan body, when it runs, is identical code).
- **Exact update sites:**
  1. `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/scan.rs`
     — after the `if !self.directory_sidecar.is_null() { … }` block
     (scan.rs:285–382), add the armed/routed/non-rescue NULL-sidecar
     streak branch (mirroring :342–355), ~10 lines; adjust
     `let trust_negative` comment (:311–319) to describe the new case.
  2. `alloc_core_core_diag/perf_diag.rs` / `directory_diag.rs` — optional
     counter for deferred-carve windows (diag only; the diag files
     already document the miss-branch contract at :300/:337).
- **Commit sequence (no commits made; recommended):**
  1. `perf(core): bound the null-directory negative scan with the directory miss streak`
     — the scan.rs change + tests. Touches the protected file scan.rs,
     so the commit MUST carry a per-rule trailer for every rule whose
     span it touches (`docs/verification/ghost-rules.json`):
     `Invariant-Check: rule=active-kind/consume-before-finish-scan Change=none — the linear_scan body and drain ordering are byte-identical; only the decision to enter it is deferred Why=the suppressed window cannot skip a pending cut because ingress poll precedes the early None and cuts stay pending credit-gated Covered-by=tests/loom_active_kind_index.rs, tests/loom_terminal_owner_drain.rs, new tests listed in §4`
     (plus the `ingress/*` rule trailers verbatim if ingress_discovery.rs
     is touched — recommended: it is NOT touched).
  2. `docs(perf): OPEN_ITEMS entry for #257 with p375/p329 numbers` — no
     protected spans, no trailer needed. A pushed commit cannot be
     amended; get CI green before pushing.

## 4. CI verification (GitHub CI only; nothing was run)

- **Hot-bench gate (Iai, `benches/perf_gate_iai.rs`):** the refill-path
  benches there are the magazine prefill/hit siblings —
  `alloc_magazine_prefill_only_16b`, its drain-hit twin (R23-3),
  `alloc_zeroed_magazine_prefill_only_16b` (+ drain twin, + F7
  zero-skip siblings, + task-#1999 sibling). All of them keep the loop
  on magazine HITS (no refill), so C3 must leave them **unchanged**
  (byte-identical reasoning: they never call
  `find_segment_with_free_impl`); any delta is a red flag. The miss-leg
  cost shows up only in the g1 Callgrind/audit jobs.
- **grow64/grow1k loop-iterations-per-call ~0:** rerun
  `p375-audit.mjs <audit> grow64 6 find_segment_with_free_impl` and
  `grow1k` on the CI artifact and require the tzcnt/next_active slot-loop
  instructions to drop from 14.55 to ≈ 14.55/64 ≈ **0.23** per call, and
  `excl Ir/call` of `find_segment_with_free_impl` from 656.3 to ≈
  **656.3/64 + ingress poll + added branch ≈ 90–120** (i.e. Ir/op 20.5 →
  ≈ 3). Requirement: "per call ~zero" ≈ 0.23 ≪ 1. **ESTIMATE** (target),
  the 14.55/656.3 baselines are **OBSERVED**.
- **Hot refill gates unchanged/lower:** require every
  `perf_gate_iai` refill/magazine gate ≤ baseline (no gate higher), and
  scenario Ir/op: grow64/grow1k ≤ 155.8 − 15 (i.e. ≤ ~140), growmix ≤
  ~271, regrow ≤ ~199, wild/phase unchanged within noise. **ESTIMATE**
  targets from OBSERVED baselines (§1.3, §2).
- **Functional tests to recommend (not run here):** (1) remote free then
  refill reuses before carving (thread A frees cross-thread into an
  armed core's segment; bounded window then reuse, never permanent
  loss); (2) first free after a long negative streak is found on the
  next revalidation at streak 64; (3) U31 window interplay — deferred
  drain streak and directory streak reset each other correctly; (4)
  rescue path never deferred (forced wrapper still scans immediately);
  (5) no new atomics → no new loom/miri surface required; existing
  `tests/loom_active_kind_index.rs`, `tests/loom_terminal_owner_drain.rs`
  and the miri job remain the covered-by set.

## 5. What cannot be determined from the supplied sources/data

- **Active-Small segment count and per-class distribution** at any scale
  (callgrind artifacts contain no heap state; only the ~14.55 average
  iteration count is OBSERVED). The reviewer's "~32 segments at 128 MiB
  live / 4 MiB segment" stays INFERRED-ONLY.
- **Why the directory sidecar stays NULL** across the grow64 run (the
  9.5%-of-calls snapshot prologue shows it materializes sometimes); the
  trigger mix (cold trim vs failed materialization) is not in the data.
- **Armed vs unarmed split across heaps** in the profile run — armed is
  INFERRED from the per-call `process_ingress` edge; per-heap owner ids
  are not recorded.
- **Absolute Ir/op win after C3** — CI measurement required; §2 numbers
  are INFERRED ceilings from OBSERVED per-call costs, not measurements.
- **Whether the p327-era and p375-era binaries differ by intended
  changes** (absolute find_segment cost differs ~4×); only that both
  show the same structural pattern.

---

### Final 10-line summary

1. Problem (OBSERVED): on a routed, ARMED heap whose directory sidecar is
   NULL, every discovery call runs the full `linear_scan` over all
   active-Small slots (~14.55 slot iterations, 656.3 Ir/call) even though
   the ingress poll comes up empty every time — 20.5 Ir/op in grow64/grow1k.
2. Root cause (OBSERVED): the shipped bounded-stale-negative machinery
   (`directory_miss_streak` + `DIRECTORY_MISS_FULL_SCAN_PERIOD` = 64) is
   confined to the materialized-directory block of
   `find_segment_with_free_impl` (scan.rs:285–382).
3. Design (C3, recommended): in the NULL-sidecar armed non-rescue branch,
   reuse the same streak: return `None` for 63 misses (caller carves a
   fresh segment — memory growth only, no corruption), revalidate with a
   full scan every 64th miss (which also re-materializes the directory).
4. Soundness: armed ingress poll precedes every early `None`; pending
   remote blocks stay credit-gated in the sidecar; heads are written only
   at the 8 inventoried sites; worst case ≤64-miss delayed discovery.
5. Rejection: C1/C4 (epoch/availability bitmaps) need exact maintenance at
   all 8 writer sites incl. the hot push — unsound if any is missed,
   precedent +9 Ir churn; C2 (universal arming) is a registry protocol
   change with producer-side SeqCst cost.
6. Estimated savings (INFERRED from OBSERVED): grow64/grow1k ≈ 20 Ir/op
   (155.8 → ≈ 135), growmix ≈ 11, regrow ≈ 10, wild/phase < 0.1; added
   cost ≈ +1 Ir/call (≈ 0.03 Ir/op).
7. Update sites: one guarded branch in
   `find_segment/scan.rs` (~10 lines) + optional diag counter; no new
   atomics (no new loom/miri surface).
8. Commit plan: one perf commit on scan.rs carrying the
   `Invariant-Check:` trailer for ghost rule
   `active-kind/consume-before-finish-scan` (Change=none /
   Why / Covered-by loom tests) + one docs commit; no amendments after push.
9. CI verification: `perf_gate_iai` magazine/refill gates unchanged;
   grow64/grow1k slot-loop iterations per call must drop 14.55 → ~0.23;
   p375-audit rerun on the CI artifact; functional tests for remote-free
   reuse, streak-64 revalidation, U31 interplay, rescue never deferred.
10. Cannot confirm: per-class segment counts, why the sidecar stays NULL,
    armed/unarmed per-heap split, and the exact post-change Ir/op — all
    require CI data.
