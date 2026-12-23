# Correctness / CI-debt open items -- [T] Tracked tier -- flaky / order-dependent / scheduler-sensitive tests

**Part of the split index.** This file holds the full text of every **[T]**
(tracked, not yet actioned) card whose subject matches this file's own
criterion (below). Start at `docs/CORRECTNESS_OPEN_ITEMS.md` for the
purpose/scope/convention header and the round-start reading order, and for
the complete item-number to file lookup table; come here for these specific
card bodies. See `docs/correctness-open-items/ACTIVE.md` for the **[A]**
tier, `docs/correctness-open-items/RESOLVED.md` for the closure trail, and
the sibling `[T]`-tier files (`TRACKED_hook_safety.md`, `TRACKED_verification_coverage.md`, `TRACKED_platform_contracts.md`, `TRACKED_ci_gate_coverage.md`, `TRACKED_correctness_residuals.md`, `TRACKED_publish_readiness.md`, `TRACKED_process_record.md`, `TRACKED_misc.md`) for the rest of
the tier.

**Criterion for this file:** A card belongs here if it documents a test that fails intermittently because of timing, thread ordering, or shared process-wide state -- an actually-observed nondeterministic failure, not a coverage gap (no test exists) or a platform gap (no runner exists).

**Card count:** 12 (items 12, 13, 14, 63, 69, 96, 143, 145, 146, 147, 150, 153).
**13, 146, 147 and 153** are OPEN; 12, 14, 63, 69, 96, 143, 145 and 150 are CLOSED
pointers whose closure narratives live in RESOLVED.md / ARCHIVE.md. Verify,
never hand-count:

```text
grep -cE "^[0-9]+\. \*\*" docs/correctness-open-items/TRACKED_test_flakiness.md
```

**Why split by theme, not by item-number range (task #1222, 2026-08-20):**
task #1221 (same day) split the former single `TRACKED.md` into four
number-range files, balanced by line count. The owner rejected that split
and asked for a thematic split instead -- grouping cards by what they are
actually ABOUT, derived from reading all 70 cards rather than assumed.
Every citation of this index that points at ONE SPECIFIC ITEM carries
that item's number, in the form `` `docs/CORRECTNESS_OPEN_ITEMS.md`
item N `` -- task #1227 repaired the seven in `aligned-vmem` that did
not, and two outside it were still open as of that task (both are
recorded in the thin index's Structure section). Citations that point
at the FILE as a whole, at a named SECTION, or at a CLASS of items
rather than one item carry no item number and never needed one (task
#1227's finding; until #1236 these headers overclaimed it as a
universal, asserting that no citation ever pointed at anything but
an item number). Only the numbered citations depend on where item
numbers live, and `docs/CORRECTNESS_OPEN_ITEMS.md` (the thin index)
carries the complete, mechanically generated item-N -> file lookup
table covering EVERY `[T]`-tier number (including the `59a`/`59b`
sub-items) that keeps them resolving -- that table, not this file's
name, is what makes the thematic split safe: the lookup is two-hop
(index table, then this file), but mechanical and always correct. No citing-file
count is typed in this header on purpose: the "42+" typed here at
the split was already 43 (census against the split commit) -- #1230
removed it from one of these nine headers, #1236 from the other
eight; compare against this command's output, never a hardcoded
count:

```text
git grep -l "docs/CORRECTNESS_OPEN_ITEMS\.md" -- ':!docs/' | wc -l
```

(Split 2026-08-20, task #1222, superseding task #1221's number-range
split the same day.)

---

**Items 1-4 (relocated here, task #1222): already-resolved flaky-test stub
pointers, verbatim from the original `[T]`-tier intro text.** These four
lines are not numbered CARDS (they do not match the `^N. **` card-header
pattern the census/reconstruction scripts key on) — they are short
already-resolved pointers that lived immediately below the `### [T]
Tracked, not yet actioned` heading in every prior revision of this file's
ancestor. Relocated here, byte-identical, because their subject (three
flaky-test resolutions and a leak-bound-assertion narrative) matches this
file's own criterion most closely of the nine thematic files. Not part of
the 70-card census reproduced by `docs/CORRECTNESS_OPEN_ITEMS.md`'s
"Card census" section.

_(item 1, the `canary_survives_promotion_and_free_leaves_no_leak` flaky test,
was resolved by an urgent CI-fix task — see "Recently resolved" in RESOLVED.md.)_

_(item 2, the 11 `--features "hardened medium-classes"` clippy dead-code
errors, was resolved by R23-5 (task #374) — see "Recently resolved" in RESOLVED.md.)_

_(item 3, the two flaky coarse-wall-clock tests, was resolved by R23-6
(task #375) — see "Recently resolved" in RESOLVED.md.)_

_(item 4, `canary_survives_promotion_and_free_leaves_no_leak`'s leak-bound
assertion proving no double-release but not no leak, was resolved by R28-2
(task #431) — see "Recently resolved" in RESOLVED.md.)_

---

12. **CLOSED** by task #605/K10 (2026-08-06) — the reclaim-count
    undercount (50 expected, 42 observed) was the large-cache HIT arm
    failing to reset `deferred_next`, fixed by R34-14/task #533 commit
    `7ef5a46` for a differently-described symptom. Re-verified closed
    2026-09-08 (task #1934). See "Recently resolved" in RESOLVED.md for
    the full investigation trail.

14. **CLOSED** by task #1933 (2026-09-08) — the flake did not reproduce
    (20 in-file runs + 8 under `--all-features`, all green), and the
    investigation instead found the file's cross-thread premise violated
    20/20: `HeapRegistry::claim()` handed the spawned thread the OWNER's
    heap, making three `is_dropped` assertions vacuous. Fixed by
    `claim_remote_distinct_from` at all five spawn sites. The registry
    behaviour it exposed continues as item 145 below. See "Recently
    resolved" in RESOLVED.md for the full narrative.

_(item 35 (renumbered from a collision, task #623/M2 — see that item's own
history for the prior "15"/"16" mislabel), the F-2 provenance-asymmetry
hypothesis, was resolved-negative by R34-5 (task #524) — see "Recently
resolved" in RESOLVED.md.)_

63. **Flaky test — `shadow_path_activation_oracle_fast_and_slow_both_reachable` scheduler-sensitive percentage thresholds.** See "Recently resolved" §3 for full resolution.

69. **CLOSED** by task #1063 (added the missing `serial_guard()` call to `windows_virtualfree_release_failures_accessor_exists`). See "Recently resolved" in RESOLVED.md for the full closure narrative.

96. **CLOSED** by task #1935 (2026-09-08) — the aggregate-over-5-rounds fix
    (`2b7cb87`) held: 17 of the 25 most recent `CI` runs are descendants of it
    and none shows this test failing, and 12 local runs read a 0.0-4.4% waste
    ratio against a 20% local / 30% CI threshold. See "Recently resolved" in
    RESOLVED.md for the full three-occurrence history and the closing evidence.

143. **CLOSED** by task #1925 (2026-09-08) — `tests/r14_7_max_segments_ceiling.rs`'s
    two ceiling tests failed non-deterministically on a memory-pressured host
    because a null from `alloc` is ambiguous between "the `SegmentTable` is
    full" (the ceiling under test) and "the OS refused the mapping"
    (`ERROR_COMMITMENT_LIMIT`). Closed by adding the failed-reservation counter
    this card's own remaining-work paragraph specified, plus serializing the
    file's two full-ceiling fills. See "Recently resolved" in RESOLVED.md for
    the full investigation and closure narrative.

145. **CLOSED as not reproducible** by this task (2026-09-28, oxx R2 review
    §3.8 follow-up) — `HeapRegistry::claim()` was reported to hand a spawned
    thread the OWNER's heap 20/20 in the original filing (task #1933), but
    re-running an instrumented copy of the same first-claim check against
    committed sources (both HEAD and the filing commit) found the collision
    distinct 25/25 and 15/15 on each revision, and the "generation check in
    `recycle`" hypothesis the card proposed does not apply to the current API
    (`claim_impl` returns the identical address on a re-claim regardless of
    generation — `claim.rs:236`). Hardened `claim_remote_distinct_from`
    (`tests/regression_xthread_large_free_layout_mismatch.rs:104-127`) to a
    hard `assert_ne!` on the first claim instead of a silent retry, then
    reran 12 file-runs (60 test executions) across `production internals`,
    `production alloc-stats bench-internals internals`, and `--all-features`,
    all green. See "Recently resolved" in RESOLVED.md for the full original
    card and closure narrative.

146. **[T, filed 2026-09-08, task #1936] `best_fit_picks_tightest_slot_across_base_extension_boundary`
    (`tests/large_cache_extended_mixed_size_best_fit_fifo.rs`) intermittently
    fails on a 331,350,016-byte (~316 MiB) filler allocation; mechanism only
    PARTLY established.** Previously untracked — observed during an unrelated
    full-suite run and carried as a loose note until this task.

    **What IS established.** The failing size is structural, not accidental:
    the test needs eight mutually non-overlapping cache sizes (each more than
    `LARGE_CACHE_SIZE_FACTOR` = 2x the previous, so none falls inside
    another's best-fit band) starting at the Large floor, so the ladder spans
    2^7 = 128x and its top rung lands in the hundreds of MiB. Reproduced
    deterministically at one point in this session: `alloc of 331350016 bytes
    failed unexpectedly`, the 7th filler. The test only runs under
    `large-cache-extended`, which is NOT in `production`, so the standard
    `cargo test --features "production internals"` row never builds it — it is
    reached via `--all-features` (and thus by `npm run check` and CI's
    all-features row).

    **What is NOT established, and is the reason this card exists.** The same
    request returns null under at least TWO different conditions, and only one
    of them is explained:
    - WITH a counted OS reservation refusal (`AllocCore::dbg_segments_reserve_failed_total`
      delta = 1) — the environment declining to back the mapping, the same
      class as item 143.
    - WITH ZERO counted refusals — observed on a later run of the identical
      binary. Every `os::Segment` constructor and both `numa.rs` reservation
      sites bump that counter (task #1925), so a null with no refusal means
      the allocation failed BEFORE or OUTSIDE any OS reservation attempt.
      `AllocCore::alloc_large`'s own null paths that fit that description
      include `self.table.register(base)` returning `None`
      (`src/alloc_core/large/alloc_core_large.rs`, the "segment table full" arm,
      which releases the reservation it already made and returns null) and the
      earlier returns around lines 155/515. **Which one fires here has not
      been determined** — a probe attempt in this task did not land a
      reproduction while it was instrumented, because by then the same
      allocation had started succeeding again (0 failures in 8 consecutive
      runs with the environment-skip branch disabled, then 0 in 6 with it
      restored).

    **Mitigation in place, deliberately partial.** The filler loop now reads
    the reserve-failure counter's delta: a null WITH a refusal reports an
    environment limit and returns without asserting (same discrimination as
    item 143); a null with ZERO refusals still FAILS the test, with a message
    that explicitly says the cause is not established and points here, rather
    than claiming the machine had room. That asymmetry is intentional — the
    unexplained case must stay loud.

    **Next trigger:** the next observed failure. Whoever sees it should first
    read the refusal count printed in the message: non-zero is the known,
    handled environment case; zero is the open question above, and the useful
    next step is a probe on `dbg_table_count()` / the reserved/released
    counters at the moment of the null, which is exactly what this task could
    not land while the failure was reproducible. **Evidence:** the two
    observed failure messages (with and without a counted refusal) and the
    0/8 + 0/6 run series, all 2026-09-08, recorded in this task's commit body.

    **UPDATE 2026-09-08 (task #1937) — a SECOND file has the same ladder and
    the same failure, found by the flake-closure gate.** The full
    `cargo test --all-features --no-fail-fast` row (the row that actually
    builds `large-cache-extended`; the `production internals` row does not)
    failed three tests in
    `tests/large_cache_extended_narrow_working_set_after_materialization.rs`
    on `alloc of 1069547520 bytes` (~1.02 GiB). Its `force_materialisation`
    helper builds a NINE-rung ladder — one longer than item 146's original
    file — so its span is 2^8 = 256x and its top rung measured
    **2,143,289,344 bytes (~2 GiB)**. Same discrimination applied: the helper
    now returns `Option<Vec<usize>>`, `None` meaning the OS refused a rung,
    and both call sites return early. Confirmed by the counter: refusal
    deltas of 1, 3 and 2 across the four tests in that file, all four then
    passing.

    **Four sibling files share the identical `2 * size + 1` ladder and are
    LATENT, not fixed:** `large_cache_extended_budget_before_materialization.rs`,
    `large_cache_extended_fresh_slots_are_none.rs`,
    `large_cache_extended_materializes_on_overflow.rs`,
    `large_cache_extended_off_no_overflow_capacity.rs` (find them with
    `grep -ln "2 \* size + 1\|2 \* n + 1" tests/*.rs`). They have not failed
    here, presumably because they request fewer rungs, but they will hit the
    same wall on a tighter host or if their rung count grows. Deliberately
    left alone rather than pre-emptively patched: the discrimination has been
    pasted into three files now, and the right next step is a shared test
    helper (there is no `tests/common/` module in this repo yet), not a
    fourth and fifth copy.

    **UPDATE 2026-09-09 — the predicted wall was hit for real, on the FIRST
    of the four named latent files.** `npm run check`'s `--all-features` test
    step failed `budget_infeasible_deposit_after_base_eight_full_never_materialises_extension`
    (`tests/large_cache_extended_budget_before_materialization.rs`) with
    `alloc of 2143289344 bytes failed unexpectedly` — the exact ~2 GiB top
    rung already measured for the same 9-rung ladder in task #1937's update
    above (this file's `large_test_sizes(9)` is the identical helper).
    Reproduced in isolation (`cargo test --all-features --test
    large_cache_extended_budget_before_materialization -- --test-threads=1`)
    passed cleanly on an immediate re-run with no other `cargo`/`node`/`rush`
    process active, consistent with a transient environment-commit refusal
    rather than a code regression from unrelated same-session work (a
    `proc-memstat` crate change landed immediately before this run and
    touches none of the root crate's allocator code). Fixed by applying the
    same discrimination to all three hard-`assert!(!p.is_null())` sites in
    this one file: the base-8 fill loop and the single 9th-deposit
    allocation in `budget_infeasible_deposit_after_base_eight_full_never_materialises_extension`,
    and the 9-rung loop in
    `effectively_unbounded_budget_still_materialises_extension_on_overflow`
    (which shares the same ladder and was equally exposed even though it had
    not yet been observed to fail). All three now read
    `dbg_segments_reserve_failed_total()`'s delta and, on a null WITH a
    counted refusal, print an explicit environment-limit message and return
    early instead of asserting; a null with zero refusals still fails loudly.
    Verified: the isolated test file passes (6/6) and clippy stays clean.
    **The four-file list above is now three:** `large_cache_extended_budget_before_materialization.rs`
    is no longer latent. The other three remain unpatched for the same
    stated reason (no shared `tests/common/` helper yet) — the next one to
    fail should get the identical treatment, and whoever eventually builds
    the shared helper should fold all now-four patched copies into it.

    **UPDATE 2026-09-28 (oxx R2 review §3.8,
    `docs/reviews/2026-09-28-154558-src-review-oxx-round-2.md`) — read the
    non-OS null branches of `alloc_large`; none explains the standalone-
    `AllocCore` case, so the card's next step is unchanged.** Independently
    re-verified against the worktree's own
    `src/alloc_core/large/alloc_core_large.rs` and
    `src/alloc_core/platform/numa.rs` (line numbers below re-checked, not
    copied from the review blind): with `--all-features` (which turns on
    `numa-aware`), Large reservation runs through
    `numa::reserve_aligned_on_node`, and every one of ITS failure exits bumps
    `SEGMENTS_RESERVE_FAILED_TOTAL` before returning `None`
    (`numa.rs:82-85` — the `NO_NODE` unbound-reservation failure; `numa.rs:102-105`
    — the `reserve_preferred_on_node` error/fallback failure). The non-OS
    null branches inside `AllocCore::alloc_large`/`alloc_large_slow` that do
    NOT go through either of those counted paths are: `align >= SEGMENT`
    (`alloc_core_large.rs:141-143`); the `hdr_aligned.checked_add(...)`
    overflow (`:160-163`); `self.table.register(base)` returning `None` on
    the cache-hit reuse path (`:459-464`, which on failure releases the
    reservation and falls through to `alloc_large_slow` rather than
    returning null directly) and again on the fresh-reservation path
    (`:623-629`); and, inside `numa::reserve_aligned_on_node` itself, the two
    `NonNull::new(..)?` calls (`numa.rs:126-127`) that would only fire if the
    underlying reservation call returned a null pointer without itself
    reporting failure — guarded by the function's own comment as
    "guaranteed non-null in practice." For the standalone-`AllocCore` test
    (`large_cache_extended_mixed_size_best_fit_fifo.rs`, a few dozen segments
    against `MAX_SEGMENTS = 4096`, 8-byte align on the failing filler): align
    is never `>= SEGMENT`, the size involved (~316 MiB) is nowhere near
    overflowing `checked_add`, and the segment table is nowhere near its
    4096-entry ceiling — none of the four non-OS branches can fire here.
    R2-05 (a separate finding this same review round, about
    `small-segment-lazy-commit` without `numa-aware` under-counting SMALL
    segment reservation refusals) does not apply either: it is scoped to the
    small path, and this card's failure is on the Large path under
    `--all-features`, which is not R2-05's affected configuration. **Net
    result: at HEAD, no branch of `alloc_large` explains the zero-refusal
    observation.** The card's own remaining next step — snapshot
    `dbg_table_count()` and the reserved/released counters at the moment of
    the null — stands unchanged; this update only rules out the candidate
    branches a code-reading pass could name without running anything.

147. **[T, filed 2026-09-08, task #1911] `class_a_refill_reclaims_class_b_entries_in_the_same_pass`
    (`tests/class_aware_dirty_routing.rs:456`) failed once in CI with a TOTAL
    miss — `0/23` — not reproduced on rerun of the same SHA; mechanism NOT
    established.**

    - **Status:** OPEN — one CI observation, non-reproducible, filed as a data
      point per this file's own convention (items 12 and 96 have the identical
      shape: one CI failure, rerun green, recorded so a repeat occurrence is
      not re-diagnosed from scratch).
    - **Current verdict:** transient. NOT closed as "flake, ignore" — a `0/23`
      total miss is a different signature from the marginal threshold trips of
      items 12/96, and that difference is the reason this card exists rather
      than a one-line note.
    - **Next trigger:** a second occurrence. This card's own numbers
      (`0/23`, the job name, the assertion text) are what a repeat should be
      compared against first — in particular whether the second observation is
      also a TOTAL miss or a partial one, since a partial miss would point at
      the burn-down/leftover-free-list interaction the test's own R13-11
      comment describes, while another total miss would not.
    - **Evidence:** run `34253055556`, job `102151874479`
      (`test (gated bodies + all-features)`, step
      `--features "production alloc-stats bench-internals internals"`),
      commit `132f341`, 2026-09-08T16:48:34Z. Assertion:
      `only 0/23 class-B allocations after the class-A-triggered drain reused
      one of the original cross-thread-freed addresses`. The same run's rerun
      (`gh run rerun 34253055556 --failed`) came back green on every job.

    **What IS established.**
    - Not caused by the landing commit. `132f341` and the two commits before
      it (`3119719`, `c0f528c`) touch only `crates/proc-memstat/**`,
      `docs/perf/**` and `.github/workflows/release.yml` — no allocator code.
      CI on `4297f18`, three commits earlier, was green on every job including
      this one.
    - Not item 96. That card is `wasted_dirty_drains_stays_low_under_class_aware_routing`
      in the same FILE (closed 2026-09-08, task #1935); this is a different
      test with a different oracle.
    - Does not reproduce on Windows: 10/10 green running the whole file, 5/5
      green running the test alone, under the exact failing feature set
      (`production alloc-stats bench-internals internals`).

    **What is NOT established.**
    - The mechanism. One hypothesis was tested and REJECTED rather than
      assumed: item 145's registry collision (the producer thread's
      `HeapRegistry::claim()` returning the OWNER's heap, whose subsequent
      `HeapRegistry::recycle(remote_heap)` would then recycle a live heap)
      would explain a total `0/N` miss exactly, and this test uses precisely
      the claim/recycle idiom item 145 describes — but instrumenting the
      producer's claim (`remote_heap as usize == heap_addr`) printed
      `collide=false` on 10/10 runs, all green. Recorded as a rejected
      hypothesis so a future occurrence does not re-test it first.
    - Whether the failure is Linux-specific or merely load-specific. Only one
      observation exists, on Linux CI, and this box is Windows.

150. **[T, CLOSED] `tagged_index_stack_ab_runner_scratch_guard::build_check_success_leaves_no_scratch_root`** — CLOSED 2026-09-23. Captured LNK1104 named an input `.rlib` at 281 UTF-16 units; relocating the Windows fixture below a short, unique sibling of the system temp root and enforcing a <260-unit representative link path fixed the targeted test. Full closure evidence: `RESOLVED.md` item 150 and `ARCHIVE.md` item 150.

153. **[T] Local Windows builds: `rustc` or `link.exe` intermittently exits 1 with no diagnostic — killed by a stale-PID `taskkill` from concurrent Claude Code sessions.** (Filed 2026-09-28, observed during the src review round 1 remediation; mechanism identified the same day.)

    - **Status:** OPEN — the cause is outside this repository (host tooling). Mechanism identified; the local fix is to rerun the failed step. CI is unaffected.
    - **Current-number-or-verdict:** during local `npm run check` / `run-check-matrix` runs, one compile or link step exits 1 with no error text, on a different crate/file each time, and passes when rerun. It is **not** `sccache`: it recurs under `RUSTC_WRAPPER=` with a bare `rustc.exe` command line (test `heap_overflow_drain_progress`, 11:07). There was no memory or commit exhaustion (89 GB commit free, no Resource-Exhaustion event) and no WER crash report. **Mechanism:** a WMI process-creation watcher (45 min, 6 concurrent Claude Code 2.1.281 sessions) caught 556 `taskkill.exe /PID <n> /T /F` processes, each spawned directly by a `claude.exe` (the harness, not an agent command). The main target is the session's own **statusLine** process (`bash -c "node <statusline script>"`): 380 of 467 statusLine spawns were taskkilled, first at a median age of 7.1 s (long after they exited), and up to 8 times per PID. 159 of those calls came after the PID had already been reused by another process (`clippy-driver`, `docker stats`, other sessions' shells, test binaries). By the second call the old process is gone, and Windows hands recently freed PIDs straight to new processes. A build spawning hundreds of `rustc` processes regularly receives that PID, so the stale `taskkill` terminates it with exit code 1 and no output. Evidence: (1) with a logging `RUSTC_WRAPPER` (a small Rust binary recording each child's exit code and stderr size), one failing run showed the wrapper itself exiting 1 **before** writing its own log line — it was terminated, not failing; (2) across 1,026 logged `rustc` invocations in 3.5 minutes, 3 of 42 observed `taskkill` targets were the PID of one of our `rw.exe`/`rustc` processes starting within 18–208 ms of that `taskkill` (near misses, since the process started just after the lookup); 36 of the 42 targets were PIDs that our build used at some point.
    - **Next trigger:** a fix on the Claude Code side (do not `taskkill` a PID that already exited — check the process start time, or use a job object), after which the symptom should stop. Until then, when a local gate step shows `could not compile` with `(exit code: 1)` and no diagnostic, rerun the step; do not bisect the diff. Fewer concurrent agent sessions on the host lowers the rate.
    - **Evidence:** watcher/wrapper logs (not committed; host-specific, they contain local paths); upstream report as a Windows-variant comment on anthropics/claude-code#96394 ("Bash teardown can SIGKILL an unrelated process after PID reuse"), https://github.com/anthropics/claude-code/issues/96394#issuecomment-5867853336.

295. **[T] Flaky `thread_exit_releases_cached_pins_and_balances` (`tests/b4_r1_pin_cache.rs`), third occurrence: the worker's cached pin is missing at the report (refs 3 where 4 is expected).** (Filed 2026-12-06, task #309; items 255 and 280 closed the first two mechanisms.)

    - **Status:** OPEN — mechanism NOT proven; failure-only diagnostics added, no product change.
    - **Current-number-or-verdict:** one CI failure (check-matrix shard 2/3, row `test-r8-fastbin-no-decommit`, PR 394 run `47594958992`, binary 0.10 s, 7 passed and 1 failed) with `refs 3 != 4` at the assertion "the worker's cached pin + the observation pin must hold the Entry before exit"; a rerun of the same job passed; the PR did not touch the pin cache. By reading the code the obvious causes do not hold: a fallback-owned base is rejected by `allocate_across_bases_with`, a missed route lookup would panic at an `unwrap` and not at this assertion, the sweep removes only pins of unlinked routes, the bases are spread over distinct slots, and the Large branch inserts no pin but the test asks for 256 B. The remaining hypothesis is a silent skip of the insertion (for example the cache's thread-local access or its `RefCell` borrow not available at the moment of the free); no trigger is established.
    - **Next trigger:** the next failure of this test. Its panic message now carries, per base, the refs before and after the frees, the owner, kind and linked flag of the route, the cache slot index and slot count, and the cache totals before and after the frees and after the join; the worker collects them without allocating before the frees so the production foreign-free path is unchanged. Name the mechanism from that output, then fix it at the owner (test or product) and move the card to the resolved trail.
    - **Verification (2026-12-06):** the failure-only diagnostics were exercised on CI by a forced failure (the refs expectation raised by one on a throwaway draft pull request, since closed; CI job `test (check-matrix shard 2/3)` of run `47633685485`): the panic printed the full context block. What a HEALTHY run looks like in that block, for comparison with the next real failure: base 0 is the Primordial segment with `pre_free_refs=4` and `post_free_refs=4` (the worker already held a cached pin for it before the target free, so that free was a cache hit), base 1 is a Small segment with `pre_free_refs=3` and `post_free_refs=4` (a miss followed by an insert), both linked and owned by registry owner 2, cache slots 27 and 18 of 32, and the cache totals moved by exactly one hit, one miss and one insert with no eviction. The fixture keeps the two bases in distinct cache slots by construction (`slot_mod = PIN_CACHE_SLOTS` in `allocate_across_bases`), so a collision is not a candidate unless the slot count differs from that constant; a real failure with `refs 3` should show which base lost its pin and whether the evictions, hits and inserts deltas deviate from the pattern above.
    - **Candidate mechanism (2026-12-06, research note `docs/research/309_pin_cache_flake_mechanism.md`; not proven):** the failing revision (`42748604`) moved a parent-allocated `Vec<usize>` of addresses into the worker and consumed it in the free loop, so the buffer's backing allocation was freed on the worker after both target frees and before the refs reads. If that buffer's segment mapped to the cache slot of one target (direct-mapped, 32 slots in this row, `(base / 4 MiB) & 31`, so a distance that is a nonzero multiple of 128 MiB), the third foreign free evicted exactly that target's pin: 3 where 4 is expected, the other base intact, no cache malfunction needed. The buffer address is not in the failed log, so this is a candidate, not a diagnosis. PR 403 already removed that free (two inline addresses, no worker heap allocation before or during the target frees); a failure on the current shape would be evidence against this being the whole explanation. The note lists what to read first in the next failure and a minimal extension of the failure-only diagnostics (slot tags before and after each free, read-only).
    - **Evidence:** `tests/b4_r1_pin_cache.rs`, `tests/support/pin_cache_bases.rs` (diagnostics), items 255 and 280 in `docs/correctness-open-items/RESOLVED.md`, CI job `test (check-matrix shard 2/3)` of run `47594958992`.
    - **Stress record (2026-12-07, task #309):** nine CI jobs looped the test binary of the failing row, 17 000 runs each (153 000 runs on Intel Xeon 6975P-C, Intel Xeon Platinum 8573C, AMD EPYC 9V74 and AMD EPYC 7763 hosts): `thread_exit_releases_cached_pins_and_balances` did not fail once, so the stale-pin wait of the current test holds and the original mechanism stays unproven. Two other tests of the binary failed and are closed as item 296. The item stays OPEN for the next natural failure of this test, which now prints the diagnostics block.

13. **[T] Root-caused: `git worktree add` +
    this environment's global `CARGO_TARGET_DIR` can leave STALE test
    binaries that fail with misleading errors after the worktree is
    removed — a real hazard for the worktree-isolation BEFORE/AFTER
    measurement pattern this file's sibling `docs/perf/OPEN_ITEMS.md` (and
    CLAUDE.md's R29-6/"bench-profile pinning" rules) already establish as
    standard practice.** This environment sets `CARGO_TARGET_DIR=<a shared folder outside the repository>`
    globally (`env | grep CARGO_TARGET_DIR`) — a location OUTSIDE any
    single worktree, shared by every `cargo` invocation regardless of
    which worktree's `CARGO_MANIFEST_DIR` ran it. At least 4 test files
    (e.g. `tests/ci_clippy_matrix_consistency.rs`,
    `tests/no_panic_doc_accuracy.rs`,
    `tests/no_stale_cross_checkout_artifacts.rs`,
    `tests/no_stale_doc_references.rs`) use
    `env!("CARGO_MANIFEST_DIR")` — a COMPILE-TIME constant baked into the
    compiled test binary. [2026-10-06 note: the list as filed also named
    `tests/dbg_hook_safety_tripwire.rs` and `tests/no_stale_loom_files.rs`,
    both since removed from the repo — the former at the terminal cutover,
    commit `a4245965`; they showed the same hazard. The list above names
    only files that exist today and use `env!("CARGO_MANIFEST_DIR")`.] During task #498's own verification, two
    `git worktree add`s were created and removed (for BEFORE-measurement
    isolation and for a flaky-test baseline check), each building into the
    same shared `CARGO_TARGET_DIR`. After both worktrees were removed, the
    NEXT `cargo test --features production` run against the main tree
    intermittently reused a stale compiled test binary (cargo's fingerprint
    matched on identical SOURCE content, not on which worktree produced the
    binary) whose baked-in `CARGO_MANIFEST_DIR` pointed at one of the
    now-deleted worktree paths — producing `read scripts/check-matrix.mjs:
    NotFound` and `panicked ... "no source files found"` errors that look
    like real test failures but are pure build-cache staleness. Confirmed
    the fix: `touch <file>.rs` (or any edit) on each of the 4 affected test
    files forces a rebuild and the failures disappear; a subsequent full
    suite run was clean. **Not itself investigated for a permanent fix**
    (e.g. a per-worktree `CARGO_TARGET_DIR`, or a documented "run `cargo
    clean -p sefer-alloc --profile test` after removing a measurement
    worktree" step) — filed here so a future round doing BEFORE/AFTER
    worktree-isolated measurement (the R14-10/R29-6-established pattern)
    knows to either use a worktree-local `CARGO_TARGET_DIR` override or
    force-touch/rebuild the `env!(CARGO_MANIFEST_DIR)`-dependent test files
    after removing a scratch worktree, rather than re-diagnosing this from
    scratch.

    > **Dated update (2026-10-07, R15):** the initial `npm run check` against the shared target selected a stale pre-R14 `libsefer_alloc` for the compile-fail harness. A worktree-local target avoided that artifact; mixed candidates exposed E0433 registry wording, E0460 dependency-version mismatch, and E0463 missing-dependency diagnostics. Run 37681398463 on landing SHA d5fb531bb13b065968b014007dc8e2fef114b724 then exposed E0461 when host `rustc` probed an aarch64 rlib; commit 20b7c443 gates this harness to x86_64 targets. The focused tests and full 65-step `npm run check` pass. Item remains OPEN because worktree-local target isolation is still a manual mitigation.

    > **Dated correction (2026-10-08, R16 independent verification of R15):** the update above misattributes the E0461 failure to the second run. CI run `37644289617` on `714ea5b7` already failed BOTH `test (aarch64-unknown-linux-gnu)` (E0461, host `rustc` probing an aarch64 rlib) and `test (x86_64-unknown-linux-gnu)` (E0463). `749dbfa9` fixed only the latter, so E0461 persisted into run `37681398463`. The `20b7c443` x86_64 gate also removed the harness from the native macOS arm64 job (3 tests before, 0 after) — tracked as `[T]` item 175. Status of this item unchanged.

    - **Status:** OPEN, moved from [A] to [T] on 2026-12-23 (task #587): the hazard needs local test builds, which the repository rules now forbid without an explicit request.
    - **Next trigger:** reopen on: local test runs with a shared target folder.
