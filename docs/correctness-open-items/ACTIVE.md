# Correctness / CI-debt open items — [A] Active tier

**Part of the split index.** This file holds the full text of every
**[A]** (active) card. Start at `docs/CORRECTNESS_OPEN_ITEMS.md` for
the purpose/scope/convention header, the round-start reading order, and
the complete item-number → file lookup table; come here for the card
bodies. See `docs/correctness-open-items/TRACKED_hook_safety.md`,
`TRACKED_verification_coverage.md`, `TRACKED_platform_contracts.md`,
`TRACKED_ci_gate_coverage.md`, `TRACKED_test_flakiness.md`,
`TRACKED_correctness_residuals.md`, `TRACKED_publish_readiness.md`,
`TRACKED_process_record.md`, `TRACKED_misc.md`
for the **[T]** tier (split by THEME, task #1222, 2026-08-20 — superseding
task #1221's same-day item-number-range split) and
`docs/correctness-open-items/RESOLVED.md` for
the closure trail. (Split 2026-08-20, task #1217, reversing item 86's
2026-08-19 deferral — see `docs/CORRECTNESS_OPEN_ITEMS.md` item 86 for
the reversal record.)

---

### [A] Active — next steps for an in-progress or imminent round

162. **[A] Root src R6-01/R6-03, R8-01 — complete terminal ingress and autonomous ownerless reclamation.**

    - **Status:** OPEN — concrete P1 acceptance blocker: both Miri borrowing models reject the real paused installed-Box frame. Terminal ingress/service and the R11 storage/preflight change are implemented; this failure is under active repair, not a future-task deferral.
    - **Current-number-or-verdict:** normal foreign Small/Primordial and Large frees publish through pinned route sidecars; old ring/overflow/spill/deferred ingress is removed. Cold trim/TLS teardown use finite owner sweeps. Successful explicit `SeferAlloc::start_maintenance()` is required for its autonomous worker guarantee. R11 storage requests 41,984 base bytes plus 256 per mixed leaf on 64-bit targets; all-mixed304,128 exceeds old294,912, with no RSS/CPU claim. Storage/OOM/pin controls passed, but actual owner `Node::write_next` overlaps a weakly protected real `Box::drop` frame in task `2ad6e542-852b-481a-97a2-c325fc3d99a6`. Evidence: `docs/reviews/2026-10-01-0945-r11-terminal-box-acceptance-sol-codex.md`. These experimental-model counterexamples are failed gates, not a native-crash claim or release GO.
    - **Next trigger:** parent acceptance of actual `GlobalAlloc` Box/narrow-reborrow paths, paused-producer strict trim, last free after owner exit without further calls, fallback, startup failure/retry and worker-failure policy, Miri/Loom, feature/OS matrix and measured RSS/latency. Do not close from source inspection or owner-only tests.
    - **Evidence:** `src/registry/heap_core_xthread/routing.rs`, `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/sidecar_drain.rs`, `src/global/sefer_alloc/maintenance/maintenance.rs`; `docs/REMOTE_FREE_SIDECAR_REVISION_2026-09-29.md`; `docs/REMOTE_FREE_TERMINAL_PUBLICATION_CONTRACT.md`. This doc pass did not run tests.

    > **Dated update (2026-10-02, Ph3a/Ph3b/PG-2/PG-3).** P1 остаётся красным: установленный `Box` paused-witness красный на shipping `production` (UB в `Node::write_next`, `src/alloc_core/platform/node.rs:90`) — закрытие запланировано на Ph3c. Ph3a (commit `faf253e9`) и Ph3b (commit `fa88c95f`) влиты и Miri-красный НЕ сдвинули (зафиксировано в обеих записках). Спайк off-body NextTable (`8a028616`, ветка `ph2-pg2`) зелёнит paused-witness в обеих моделях, но PG-3 забраковал его геометрию по iai (см. `docs/perf/OPEN_ITEMS.md` item 79). Два CI miri-шага запинены как известные красные с точной сигнатурой: «EXPECTED RED - P1 - strict Stacked Borrows» (`.github/workflows/ci.yml:2831`) и «EXPECTED RED - P1» (`.github/workflows/ci.yml:2850`).

    > **Dated update (2026-10-04, Ph3c).** Решение владельца (`docs/design/2026-10-02-adr-addendum-ph3c-escalation.md`, `...-ph3c-step1prime.md`): P1 закрывается интегрированной геометрией B3 (спайк `ph3c-b3s`: paused-witness зелёный на 4 клетках production/alloc-global × SB/TB, мутант `write_next` красный в `node.rs:94`) только после шага 1′ и приёмки гейтов; при провале — путь (б), P1-box как принятый известный дефект. До этого ожидаемо-красные miri-шаги CI теперь пинят МЕСТО: `Node::write_next` (`node.rs`) с вызывающим `reclaim_sidecar_record`/`flush_run`/`dealloc_small`, 4 шага {production, alloc-global} × {SB, TB}; красный в другом месте или зелёный роняет шаг.

    > **Dated update (2026-10-05, Ph3c путь (б)).** B3-спайк провалил пред-регистрированные perf-гейты (шаг 1′), off-body учёт отменён; P1 переименован в P1-box и перенесён в принятый известный дефект — `docs/correctness-open-items/TRACKED_correctness_residuals.md` item 164. Item 162 остаётся про ownerless reclaim / terminal ingress (Ph4+).

163. **[A] Root src R7 P3-2 / R8-02 — implement Large alignment at or above segment granularity.**

    - **Status:** OPEN — biased high-alignment geometry is implemented in the dirty snapshot; end-to-end acceptance remains.
    - **Current-number-or-verdict:** `AllocCore::alloc_large` now takes a biased reservation for `align >= SEGMENT`, with distinct release token, usable metadata root and aligned payload. Registration uses the payload key and stored root. No successful-case platform matrix is claimed by this doc pass.
    - **Next trigger:** parent acceptance of `SEGMENT`, `2 * SEGMENT`, `16 * SEGMENT` success, own/foreign/fallback/batch/realloc and rollback routes, OS release and Miri provenance. Keep this card open until results are reviewed.
    - **Evidence:** `docs/LARGE_ALIGNMENT_ARCHITECTURE_2026-09-30.md`; `crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large.rs`; `crates/core/sefer-alloc-core/src/alloc_core/platform/os.rs`; `tests/r8_large_alignment.rs`. This doc pass did not run tests.
