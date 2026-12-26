# Correctness / CI-debt open items — Recently resolved (closure trail)

274. **[T, filed 2026-11-10] Tree-identical runtime landing merge hides the admitted source-history prefix from first-parent-only zero-cost discovery.**

    - **Status:** CLOSED on corrected main f911b200ff33596b4baaad29f6a41da8bdabaddb; CI42787520715 SUCCESS, with the actual landing strict full-range proof executed successfully. PR227 exact019a8251 CI42782410284 also passed. The original9060 landing failure is retained, not relabelled PASS.
    - **Initial failure:** main landing9060f625 has exactly accepted PR head d5c61f44's tree723f61ff, and first parent0e5b5a5e has exactly common basebec1e53f's tree9be20e72. CI42777603736 job129708019161 nevertheless searches only the landing's first-parent non-merge commits and loses the previously admitted runtime prefix. It demands VM-to-runtime whole-range identity and reports535/546 functions,339different/11new, Irdelta-758. These are actual full-range differences, not accepted suffix identity or a measured allocator regression.
    - **Resolution:** accept a narrowly guarded source-history bridge only for an exact two-parent landing, matching compared first parent, unique merge base and both tree equalities. The unchanged zeroCostSkip policy must still admit the prefix; actual landing text/Ir suffix proof remains mandatory. All other graphs retain the full-range requirement. New pure fixtures reject conflict-resolution trees, changed main/base trees, ambiguous ancestry and wrong parent shapes. No allocator/default/dependency change, tolerance, symbol exclusion or caller-chosen proof baseline.
    - **Evidence:** actual failed landingCI https://github.com/PHPCraftdream/sefer-alloc/actions/runs/42777603736/job/129708019161; prior successful sourceCI42762365242; scripts/ghost_runtime_history.mjs; tests/ghost_runtime_history_fixtures.mjs. Corrected actual main proof: https://github.com/PHPCraftdream/sefer-alloc/actions/runs/42787520715/job/129732475653. Actual output confirms the landing-history fixtures and mandatory full proof, not SKIP; no production policy, admission predicate, tolerance or symbol coverage changed.

**Part of the split index.** This file holds the recently resolved closure
trail. Recent review closures may retain full narrative here; older moved
entries point to `docs/correctness-open-items/ARCHIVE.md`.

Start at `docs/CORRECTNESS_OPEN_ITEMS.md` for the purpose/scope/convention
header, complete item-number → file lookup table, and links to `ACTIVE.md`
and the nine thematic `TRACKED_*.md` files that hold open items. The `[T]`
tier was split by theme in task #1222 (2026-08-20), superseding task #1221's
same-day item-number-range split. The split reversed item 86's
2026-08-19 deferral; see item 86 for the reversal record.

---

## Recently resolved (closure trail — do not re-list as open)

### `malloc-bench-rs` per-thread allocator instances — CLOSED (2026-12-25, task #675)

- **Why closed:** one `Arc<A>` (`A: Sync`) per run replaces the instance per worker, so no block reaches a foreign instance; `crates/bench/malloc-bench-rs/tests/shared_instance.rs` pins it (CI result pending).

### 231 — CLOSED (2026-12-24, task #631)

- **Why closed:** README "Honest limitations" says that interior cross-thread frees are dropped only with `misuse-checks` or `hardened`, and that `production` and `production-fast` let the owner meet the record later and abort the process on its own thread.

231. **[T] README/docs do not admit that cross-thread misuse produces a deferred `abort` in an arbitrary owner thread, not a no-op (doc aspect, distinct from item 166).** (Filed 2026-10-15, round-6 src review.)

    > **Current state**
    > - **Status:** PARTIAL — R6-T28 class-leaves change merged (PR #42 commits `cb3794aa`/`a99440c8`/`4167b7cd`, gate `docs/perf/R6_T28_START_GRANULE_CLASS_LEAVES_GATE.md`); the README "Honest limitations" section now states interior cross-thread frees are dropped, not honored, but still does not name the deferred-abort-in-owner-thread semantics this card asks for.
    > - **Current:** README documents the drop semantics and the residual granule-aligned-start indistinguishability; the deferred-abort wording is absent.
    > - **Next trigger:** add the explicit deferred-abort sentence (or an owner decision that the new drop semantics make it moot).
    > - **Evidence:** `docs/agent_reviews_round6/api_security_review.md` R6-SEC-2 (doc aspect); task R6-T28.

### 24 — CLOSED (2026-12-24, task #613)

- **Why closed:** README names the 20 workspace members and says which are not published; `verify-release-crates.mjs` keeps the release lists complete.

24. **[T, filed 2026-08-06, task #627/S4, `docs/reviews/2026-08-06-sprint-closing-readonly-review.md` finding S4] `README.md:515` claims all 11 workspace members are "a real crates.io crate someone can `cargo add` on its own" — at least 3 are not published.**

    - **Status:** OPEN — not fixed. Documentation-only issue; no code
      change needed, only a README correction or a publish action.
    - **Current-number-or-verdict:** confirmed via crates.io API
      (`docs/plans/2026-08-05-release-execution-map.md`'s own
      [П]-verified table, independently re-confirmed by
      `docs/reviews/2026-08-05-fh-release-readiness-verification-review.md`):
      `racy-ptr-cell`, `size-classes`, and `tagged-index-stack` are NOT
      published on crates.io. As of commit `2a75d91` (task #648/P14),
      `.github/workflows/release.yml` gained tag patterns and
      `workflow_dispatch` dropdown options for all three, so the file now
      lists 8 crates: `aligned-vmem`, `sefer-region`, `malloc-bench-rs`,
      `numa-shim`, `racy-ptr-cell`, `size-classes`, `tagged-index-stack`,
      `sefer-alloc` — release-workflow plumbing exists for every crate this
      item originally flagged as missing it. This does NOT close the item:
      none of the three has actually been published to crates.io yet (the
      headline claim below is unchanged), and 3 more workspace members
      (`globalalloc-model`, `proc-memstat`, `proc-probe` — never checked
      against crates.io) still have no release-workflow entry at all.
      `README.md`'s crate-count table now lists 10, not 11, workspace
      members (the eleventh, `ring-mpsc`, was removed from the workspace
      entirely — user-requested, 2026-08-06, task #655: it had zero
      production consumers and its one filed use case, the in-tree
      `RemoteFreeRing`/`HeapOverflow` swap, was independently found NO-GO —
      see `docs/crate_extraction/CRATE_P4_FOLLOWUP_NOGO.md`. This shrinks,
      but does not close, this item's scope: one fewer unpublished crate to
      track, from 4 down to 3). `README.md`'s badge table now shows badges
      only for the remaining 10.
    - **Why filed instead of fixed here:** the fix depends on the same
      publish-DAG decision already deferred this sprint by explicit user
      instruction (tasks K3/K4/K9/L2/L3/L5, "path dependencies stay local
      for now, publish before release") — publishing the missing crates
      resolves it one way, rewriting the README claim resolves it the
      other way, and which one happens is a release-planning decision, not
      a code fix to make preemptively.
    - **Why this needed its own item:** the finding was already recorded in
      `docs/plans/2026-08-05-release-execution-map.md` (§"Не мои решения")
      and `docs/checkpoints/2026-08-06-0015.md`, but NEITHER file is
      consulted by CLAUDE.md's own "Round start: check BOTH open-items
      indexes" convention — only `docs/CORRECTNESS_OPEN_ITEMS.md` and
      `docs/perf/OPEN_ITEMS.md` are. Without this entry the finding would
      have been invisible to a future round despite being fully
      documented elsewhere — exactly the failure mode that convention
      exists to prevent (R18-8/R22-3 precedent, cited in this file's own
      "Round start" rule).
    - **Next trigger:** resolve as part of the deferred publish-DAG pass
      (K3/#598) — either publish the missing crates before 0.3.0 ships, or
      rewrite `README.md:515` to something like "ten
      independently-publishable building blocks; N of them are published
      on crates.io today" and remove badges for unpublished ones.
    - **Evidence:** `README.md:515`, `:545-555`;
      `docs/plans/2026-08-05-release-execution-map.md` §"Ход B" table and
      §"Не мои решения" item 4;
      `docs/reviews/2026-08-06-sprint-closing-readonly-review.md` finding S4.
    - **[Added 2026-08-20, task #1207] A SECOND, HARDER blocker for the
      same three crates (plus `numa-shim`), found while investigating the
      release guard: none of the four has a `CHANGELOG.md` AT ALL.**
      Measured directly — `test -f crates/<c>/CHANGELOG.md` returns MISSING
      for `racy-ptr-cell`, `size-classes`, `tagged-index-stack` and
      `numa-shim`; only `aligned-vmem` has one. This is not cosmetic:
      `.github/workflows/release.yml:268-272` resolves the CHANGELOG path
      from `cargo metadata` by package name and then fails CLOSED
      (`::error::CHANGELOG not found at $CHANGELOG` / `exit 1`) — a
      fail-closed branch task #1115 added deliberately. So a publish
      attempt for any of the four stops at that step, before `cargo
      publish` runs. The guard is behaving correctly; the files simply do
      not exist. Owner: **task #1220** (write real per-crate changelogs
      reconstructed from `git log -- crates/<c>/`, not stubs).
    - **[Added 2026-08-20, task #1207] Release-guard status, recorded
      because the task that raised it was based on MY OWN too-narrow
      verification and resolved NULL.** The claim under investigation was
      that `## 0.2.0 - Unreleased` would ship in the tarball with no gate
      catching it. The supporting evidence was `grep -rn "Unreleased"
      scripts/*.mjs .github/workflows/ci.yml` → zero hits, which is TRUE
      but was generalised into "no guard anywhere looks at that word".
      The guard exists: `.github/workflows/release.yml:301-309`, and its
      own comment names `## 0.2.0 - Unreleased` (aligned-vmem) as one of
      the two heading shapes it is written to catch, case-insensitively,
      after an anchored per-version section match that requires exactly one
      section. Counterfactual run against the guard body extracted
      verbatim: with today's header it exits 1 ("Stamp the real release
      date"); with a dated header it exits 0; a CHANGELOG carrying a
      legitimate `## Unreleased` section for FUTURE work alongside a dated
      released section still passes, so it is not a false-positive
      generator. **Recorded decision:** the version header is dated
      immediately before `cargo publish`, not now — dating it today would
      fabricate a release date, which is the exact defect task #1099/I2
      (`5dc4385`) already had to remove once. That decision is held by the
      guard, not by intention. **Honest limitation:** the guard lives only
      in `release.yml` under `dry_run != 'true'`, so neither `npm run
      check` nor `ci.yml` ever exercises it — a contributor sees it fire
      for the first time during a real release. That is not the task-#1131
      "guard nothing runs" class (it does run, at exactly the moment the
      decision above refers to), but it is stated here rather than left to
      read as full CI coverage.

### 28 — CLOSED (2026-12-24, task #613)

- **Why closed:** the crate was published as `once-ptr-cell` 0.1.0 (item 138), so both naming decisions are made.

28. **[T, filed 2026-08-06, task #653/P19, `docs/reviews/2026-08-06-publish-readiness-sweep-closing-review.md` finding P3-4 item 4] Two one-way-door publish decisions for `racy-ptr-cell` — its name and its 383-character `description` — were surfaced in commit `9ecada3`'s body but never recorded anywhere indexed, and become permanent the moment the crate first publishes.**

    - **Status:** OPEN — needs a maintainer decision before `racy-ptr-cell`'s
      first publish to crates.io. No code change; a naming/metadata call.
    - **Current-number-or-verdict:** commit
      `9ecada3d25bcbdf33e9b184c4233685e5b6a243f`'s body, §"Not addressed
      here": (a) the crate name `racy-ptr-cell` reads to a newcomer as "has
      data races" — the OPPOSITE of the guarantee the crate actually
      provides (a lock-free, race-safe exactly-once cell) — and was
      confirmed free on crates.io as of the original review date (subject
      to re-confirmation closer to actual publish time, since crates.io
      names can be claimed by others in the interim); (b) `Cargo.toml`'s
      `description` field is 383 characters, long for a crates.io listing
      (crates.io does not hard-limit description length, but long
      descriptions truncate awkwardly in search-result UI). Neither is
      recorded anywhere indexed prior to this filing, nor in K3/#598's own
      task description.
    - **Why filed instead of fixed here:** both are one-way-door naming/
      metadata decisions requiring maintainer judgment (a rename affects
      every existing reference across the workspace and any external
      consumer once published; a description rewrite is a content call) —
      not something to resolve unilaterally in a bookkeeping-only task.
    - **Next trigger:** resolve as part of the deferred publish-DAG pass
      (K3/#598), before `racy-ptr-cell`'s first `cargo publish` — decide
      whether to rename the crate (and if so, to what) and whether to
      shorten `description`, then re-verify crates.io name availability
      immediately before the actual publish action (names can be claimed
      by others between now and then).
    - **Evidence:** commit `9ecada3d25bcbdf33e9b184c4233685e5b6a243f`'s full
      commit body, §"Not addressed here"; `crates/racy-ptr-cell/Cargo.toml`
      (`name`, `description` fields);
      `docs/reviews/2026-08-06-publish-readiness-sweep-closing-review.md`
      finding P3-4 item 4.

### 44 — CLOSED (2026-12-24, task #613)

- **Why closed:** `crates/platform/numa-shim/tests/policy_oracle_linux.rs` reads the kernel policy back with `get_mempolicy` after the real `mbind(2)`; the row is in `ci-numa-shim-mock`.

44. **Deferred verification — `numa-shim`'s mbind path (`lib.rs:531`, the
    crate's key selling point) has no behavioral oracle anywhere.** (Filed
    2026-08-09, task #778/F4, round-closing review of the numa-shim round —
    a distinct §D1a MEDIUM audit finding from the cpumap-parser one task
    #721 closed; #721's own commit message declines this half explicitly
    but only in commit prose, exactly the failure mode this index exists to
    prevent.)

    - **Status:** OPEN — no test on this repository's own CI asserts the
      `mbind(2)` syscall this crate wraps actually succeeds or has the
      documented effect.
    - **Current-number-or-verdict:** `bind_range_impl_linux`'s `mbind`
      return value is silently discarded by design; every test suite that
      touches this path asserts only no-panic (`tests/smoke.rs`) or that a
      `MockCall::BindRange` record was emitted (`tests/mock_dispatch.rs` —
      a declaration, not a behavioral proof). Mutating `SYS_MBIND` or
      scrambling the argument marshalling would leave every current test
      green.
    - **Evidence:** `docs/reviews/2026-08-07-numa-shim-rust-intel-audit.md`
      §D1a (`lib.rs:531`); confirmed still true by
      `docs/reviews/2026-08-09-numa-shim-round-closing-review.md`, which
      re-checked this specific gap during the round-closing review and
      found no test filled it in the round's 9 commits.
    - **Next trigger:** add an env-guarded Linux test (the weekly
      `numa-real-kernel` CI job is the natural home) asserting the
      `mbind(2)` syscall return is `0` for a valid single-node bind (a
      wrong syscall number yields `-1`/`ENOSYS` and goes red) and/or a
      `get_mempolicy(2)` readback asserting `MPOL_PREFERRED` with the
      expected nodemask — this would also be the only test capable of
      catching a future `maxnode`/marshalling regression of the exact
      shape task #697 fixed.

### 47 — CLOSED (2026-12-24, task #613)

- **Why closed:** the Linux code runs on Linux in CI: `ci-numa-shim-mock` (with the kernel-record oracle, item 44) and `ci-numa-real-kernel`.

47. **`numa-shim`'s entire round (tasks #697/#720-727) is REASONED-FROM-SPEC
    for its Linux-only code, never empirically executed on this session's
    host.** (Filed 2026-08-09, task #778/F4, round-closing review —
    `aligned-vmem`'s round filed the analogous gap as item 43; `numa-shim`'s
    had no counterpart until now.)

    - **Status:** OPEN — no action needed unless a Linux runner with
      `#[global_allocator]`-installed test binaries becomes available;
      filed so the gap is visible rather than silently load-bearing.
    - **Current-number-or-verdict:** tasks #697 (`mbind` `maxnode`
      arithmetic), #720 (cpumap loop-to-EOF read), and #723/#777 (the
      `OnceLock`-based topology cache and its allocation-free redesign) are
      all `#[cfg(all(target_os = "linux", not(miri)))]`-gated and have
      NEVER executed on this session's Windows host — verified only via
      `cargo check`/`clippy --target x86_64-unknown-linux-gnu` (confirms
      the code COMPILES and type-checks, not that its runtime behavior
      matches the stated reasoning) plus careful manual derivation from
      kernel/API documentation. This is not hypothetical risk: task #777
      itself exists because task #723's REASONED-FROM-SPEC design had a
      real defect (a reentrancy deadlock) that compiled cleanly, passed
      every test this session could run, and was only found by a
      round-closing review reasoning about a deployment scenario
      (`#[global_allocator]` + `numa-aware` on real Linux) this session
      cannot construct.
    - **Evidence:**
      `docs/reviews/2026-08-09-numa-shim-round-closing-review.md` §5 (the
      review's own explicit confirmation that the verification-honesty
      distinction was maintained consistently, which is a STATEMENT about
      what was labeled correctly, not a substitute for the missing
      execution); the weekly `numa-real-kernel` CI job (`.github/workflows/ci.yml`)
      exercises real Linux but its test binaries do not install
      `#[global_allocator]` (grep-verified), so it cannot reproduce a
      reentrancy scenario like the one #777 fixed even though it does run
      on real Linux hardware.
    - **Next trigger:** if/when this repo gains a Linux CI runner (or a
      local `crush`/agent session with Linux execution access) capable of
      running `cargo test -p numa-shim --all-features` AND a real
      `#[global_allocator] = SeferAlloc` + `numa-aware` allocation
      workload together, use it to (a) empirically confirm #697/#720's
      REASONED-FROM-SPEC fixes behave as derived, and (b) add the
      integration-level regression test item 44 above also asks for —
      both share the same missing infrastructure.

### 88 — CLOSED (2026-12-24, task #613)

- **Why closed:** `ci-msrv` checks `aligned-vmem` with `--all-features` and builds its tests.

88. **[T, CI-coverage gap named only in a ci.yml comment, never indexed] `aligned-vmem/huge-pages` is compiled on MSRV by NO CI job — the root manifest's feature forwarding never turns it on, and the `msrv` job has no per-crate row for `aligned-vmem` the way it does for `sefer-region`.** (Filed 2026-08-19, task #1155, promoting the gap `.github/workflows/ci.yml:1442-1446`'s own comment already named — R22-3 requires a follow-up like this reach an index in the same commit that names it; this one did not, until now.)

    - **Status:** OPEN — a real, currently-uncovered gap, not a record correction.
    - **Current-verdict (re-derived 2026-08-19, task #1155):** confirmed by direct read of both sides. Root `Cargo.toml`'s feature forwarding into `aligned-vmem` is exactly `["aligned-vmem?/bench-internals", "aligned-vmem/fault-injection", "aligned-vmem?/lazy-commit", "aligned-vmem/lazy-commit"]` (`grep -oE '"aligned-vmem\??/[a-z-]+"' Cargo.toml | sort -u`) — `huge-pages` does not appear anywhere in the root manifest (`grep -n 'huge-pages\|huge_pages' Cargo.toml` → zero matches), so root-scoped `--all-features` never enables `aligned-vmem/huge-pages` no matter how many root features it turns on. The `msrv` job (`.github/workflows/ci.yml:1601`, pinned `dtolnay/rust-toolchain@1.88`) runs exactly `cargo check --all-features` and `cargo test --no-run --all-features` at ROOT scope, plus four `-p sefer-region` rows — there is no `-p aligned-vmem` row of any kind in this job, unlike `sefer-region`'s explicit per-crate coverage. So `huge-pages`-gated code in `crates/aligned-vmem/src/` (the `MAP_HUGETLB`/hugetlb reservation path) is compiled by zero jobs pinned to the 1.88 MSRV toolchain — every OTHER job that does compile it (`test workspace members`'s `--all-features` row, `aligned-vmem-gates`) runs on `dtolnay/rust-toolchain@stable`, a newer toolchain, per `.github/workflows/ci.yml:1442-1446`'s own comment (confirmed: that comment is accurate on both its (a) and (b) sub-claims, re-verified independently rather than trusted).
    - **Distinguished from item 19 (verify before reuse):** item 19 (line ~1381) is a DIFFERENT MSRV gap — root-scoped `cargo check` vs. `cargo test` coverage (whether `#[cfg(test)]`-only / dev-dependency-only constructs are compiled on MSRV), already resolved by task #612/K17's `cargo test --no-run --all-features` addition. That item says nothing about feature FORWARDING — it is about test-vs-check coverage at whatever feature set is active, not about which features reach the root `--all-features` invocation at all. This item (88) is about a feature that is invisible to the root manifest regardless of check-vs-test, so it is a distinct gap, not a duplicate.
    - **Next trigger:** either (a) add `"aligned-vmem/huge-pages"` to the root manifest's feature-forwarding list (the simplest fix, but changes what plain root `--all-features` builds everywhere, not just in the `msrv` job — audit other jobs relying on root `--all-features` NOT including `huge-pages` before doing this), or (b) give the `msrv` job its own `-p aligned-vmem --features huge-pages` (or `--all-features`) row, mirroring the existing `-p sefer-region` rows already in that job — this is the narrower fix and does not change any other job's feature set. Either closes the gap; whichever is chosen, re-run the `msrv` job locally against 1.88 first (per the job's own comment: "Verified feasible before adding this step") before landing it in CI, and update this card's Status to CLOSED with the commit SHA in the same change.
    - **Evidence:** `.github/workflows/ci.yml:1442-1446` (the comment naming the gap, re-verified accurate); `.github/workflows/ci.yml:1601-1638` (the `msrv` job definition, confirmed no `-p aligned-vmem` row); root `Cargo.toml` (`grep -oE '"aligned-vmem\??/[a-z-]+"' Cargo.toml | sort -u` and `grep -n 'huge-pages\|huge_pages' Cargo.toml`, both re-run 2026-08-19); `docs/CORRECTNESS_OPEN_ITEMS.md` item 19 (the distinct, already-resolved check-vs-test gap, confirmed not to cover this).

### 166 — CLOSED (2026-12-24, task #613)

- **Why closed:** R6-T28: a class leaf holds a code only in the start granule of an issued block, so an interior pointer reads zero. The producer drops it only with `misuse-checks` or debug assertions (`SidecarBitmap::publish`, `tests/r6_u21_foreign_free_interior_granule.rs`); plain `production` publishes the record and the owner aborts when it meets it (`bitmap_cut.rs`). README "Honest limitations" says so; whether the owner side should drop instead of abort is an open owner decision.

166. **[T] R12-01 остаток — внешнее освобождение внутреннего указателя в ВЫДАННЫЙ блок однородного листа классов всё ещё доводит владельца до `abort()`.** (Filed 2026-10-06, fxx round 12, R12-01; частичный фикс `0228d150`.)

    - **Status:** OPEN — известный остаток hardening-класса, не маскируется. Входной указатель нарушает контракт `GlobalAlloc::dealloc` (не получен от `alloc`), поэтому это не дефект корректности для валидного использования; цена — `abort()` владельца вместо отброшенного освобождения.
    - **Current-number-or-verdict:** `SidecarBitmap::publish` (`crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap.rs`) теперь отбрасывает гранулу, чей класс в листе нулевой (метаданные сегмента, некарвленный хвост) ДО RMW; `tests/r12_01_foreign_free_of_unissued_granule.rs` (подпроцессный, 2 случая) красный без этой проверки. Но лист «uniform» возвращает ненулевой класс для КАЖДОЙ гранулы листа, поэтому внутренний указатель `live + 32` внутри выданного блока публикуется и отвергается только владельцем (геометрическая проверка в `BitmapCut::pop`/reclaim) через `abort()`. Предложенное ревью «закрывает всё» исправление неполно — это найдено контрфактуальным тестом.
    - **Next trigger:** (1) производитель получает способ проверить начало блока БЕЗ чтения заголовка сегмента (сегмент малформной записи может быть освобождён параллельно — читать геометрию из заголовка производителю нельзя); или (2) решение владельца заменить `abort()` владельца на счёт+отбрасывание для записей, отвергнутых геометрией (потеряем сигнал порчи). Тогда добавить третий случай `live + 32` в подпроцессный тест.
    - **Evidence:** `docs/reviews/2026-10-06-063308-src-review-fxx-round-12.md` R12-01; модуль-doc `tests/r12_01_foreign_free_of_unissued_granule.rs` («Residual»); doc `SidecarBitmap::publish`; commits `0228d150`, `7d3b3e84`.

    - **Round 6 (2026-10-15):** R6-CR-2/R6-SEC-2 refine the mechanism: the spill copies `old` into all 256 granules of a leaf; a uniform leaf stamps the whole leaf with the first block's class; the class map is never reset on segment reset; and a cross-thread free of an interior pointer passes all owner checks and silently corrupts the free list (`write_next` into a live block, `dec_live` undercount). Under `hardened` the own-thread interior case is rejected but the cross-thread one is not. Tracked as task R6-T28; Evidence: `docs/agent_reviews_round6/correctness_review.md` R6-CR-2, `docs/agent_reviews_round6/api_security_review.md` R6-SEC-2.

### 221 — CLOSED (2026-12-24, task #613)

- **Why closed:** the second hypothesis was real and is fixed by task #610: `process::exit` from a panic hook aborted in `HeapLease::drop` (`tests/exit_from_panic_hook_keeps_code.rs`). The first stays as analysed below: the lookup runs once, before any lock.

221. **[T] Unconfirmed hypotheses: lazy `RtlDllShutdownInProgress` resolution inside lock waits; abort from `HeapLease::drop` while `panicking()`.** (Filed 2026-10-15, round-6 src review.)

    > **Current state**
    > - **Status:** PARTIAL — R6-T54 static disposition landed (dated execution notes in this card); no runtime witnesses were executed, so the hypotheses are documented, not proven.
    > - **Current:** item 221's dated R6-T54 notes analyze both claims by source reading; no code change was needed. Remaining: targeted witnesses if the owner wants runtime proof.
    > - **Next trigger:** reopen only on a concrete loader-lock wait scenario or evidence that `HeapLease::drop` can abort during unwinding.
    > - **Evidence:** `docs/agent_reviews_round6/concurrency_review.md` R6-CC-9; task R6-T54.
    > - **Round 6 execution (2026-10-15, task R6-T54):** static analysis; no code change landed this round.
    >   (1) Lazy exit-detector resolution (`RtlDllShutdownInProgress`, `src/global/process_exit.rs`): the original premise is narrower than assumed. `bind_slow_tagged`/`bind_slow_tagged_with_config` already call `process_exit_in_progress()` FIRST (`src/global/tls_heap.rs:509`/:526), and that call resolves the address on first use — so on the first-bind path the resolution already happens before any allocator lock is held, and a prime placed there would only duplicate the existing check. A first probe can still land inside a wait when the thread's first exit-check happens elsewhere: the directory's `lock_unless_exiting` closures (`src/registry/segment_route/directory.rs:864`/:896/:930/:961 — reachable for a thread that already holds `fallback::LOCK`, the only permitted nesting, while it spins on a shard lock), the fallback lock's own acquisition check (`src/global/fallback.rs:327`/:536 — the probe runs in the wait loop before the lock is won), and the exit paths (`tls_heap.rs:304`). Whether that residual justifies a prime is an owner decision: a real deadlock needs the loader APIs to block on a lock some thread holds while that thread waits on `fallback::LOCK`, which is not derivable from this code (`GetModuleHandleW` takes the loader's SRW module tables, not allocator locks), and the cached `QUERY` limits repeat lookups once a result is published (threads that race on the unresolved state can each run one lookup). Disposition: documented here instead of priming; revisit only with a concrete loader-blocking scenario.
    >   (2) Abort from `HeapLease::drop` while `panicking()` via `finish_bind` rollback (`src/global/tls_heap.rs` :595/:607/:633): NOT reachable on supported targets today. `claim_impl`'s constructor uses the OS aperture only and never the global allocator (`HeapCore::new` doc, `src/registry/heap_core/core.rs`: "Construction uses the OS aperture only ... never `std::alloc`, upholding M5"), so no nested bind can occur inside an unwinding claim; and `LOCAL`/`GUARD` `try_with` failures require already-destroyed TLS, which cannot happen mid-unwind on the native-TLS targets this crate supports. Residual: a `!target_thread_local` target (see (3)) or any future global allocation inside the claim path — keep the `panicking()` abort guard in `HeapLease::drop`.
    >   (3) Г-1 (`memory_safety_review.md`, TLS without native `target_thread_local`): every target in README §"Target support" (x86_64 linux-gnu/windows-msvc, aarch64 linux-gnu/apple-darwin) has native TLS, and `LOCAL` is a Drop-less `const` `Cell` — no destructor registration and no first-touch heap allocation — so `current_for_alloc` cannot recurse into `SeferAlloc::alloc` there. On non-native-TLS targets the recursion hazard is real, but the README explicitly claims nothing for them ("expected to work, not CI-tested, no claim"); no README correction needed. Residual documented here.

### 229 — CLOSED (2026-12-24, task #613)

- **Why closed:** `process_exit.rs` declares and calls the export as `fn() -> u8`.

229. **[T] FFI type of `RtlDllShutdownInProgress` is declared as `fn() -> isize` but invoked as `fn() -> u8` (harmless, mismatched).** (Filed 2026-10-15, round-6 src review.)

    > **Current state**
    > - **Status:** OPEN — tracked; queued as round-6 task R6-T56 (docs/agent_reviews_round6/SUMMARY.md).
    > - **Current:** the ntdll exit-detector is declared with one return type and called through another; on the current ABIs the behaviour is harmless, but the mismatch is formal UB at the FFI boundary and will trip any future ABI-audit or Miri-FFI pass.
    > - **Next trigger:** R6-T56 in the round-6 queue; close by unifying the declared and invoked signatures.
    > - **Evidence:** `docs/agent_reviews_round6/api_security_review.md` R6-SEC-16; task R6-T56.

### 236 — CLOSED (2026-12-24, task #613)

- **Why closed:** `src/lib.rs` has `#![warn(missing_docs)]`; the `internals` modules are exempt on purpose, they are not API.

236. **[T] No `missing_docs`; undocumented `internals` items.** (Filed 2026-10-15, round-6 src review.)

    > **Current state**
    > - **Status:** OPEN — tracked; queued as round-6 task R6-T49 (docs/agent_reviews_round6/SUMMARY.md).
    > - **Current:** the crate does not enforce `missing_docs` and several `internals`-gated public items ship without documentation, so the docs.rs surface has undocumented entries exactly where the audience most needs them.
    > - **Next trigger:** R6-T49 in the round-6 queue; close via that task's lint + doc pass.
    > - **Evidence:** `docs/agent_reviews_round6/code_quality_review.md` R6-CQ-32; task R6-T49.

### 241 — CLOSED (2026-12-24, task #613)

- **Why closed:** `src/lib.rs` has no blanket `allow(dead_code, unused_imports)`; items used only by white-box tests are gated one by one.

241. **[T] Blanket `#[allow(dead_code, unused_imports)]` silences lint across the whole `production` build without `internals`, plus stale point allows (R6-CQ-8/9).** (Filed 2026-10-15, round-6 src review.)

    > **Current state**
    > - **Status:** OPEN — tracked; queued as round-6 task R6-T16 (docs/agent_reviews_round6/SUMMARY.md).
    > - **Current:** `src/lib.rs:457-493` blankets `dead_code`/`unused_imports` over the `alloc_core`/`global`/`registry` modules whenever `internals` is off, so a plain `production` build runs clippy effectively lint-blind, and nine point allows on now-live items remain.
    > - **Next trigger:** R6-T16 in the round-6 queue; close when `npm run check` is green with the blanket removed.
    > - **Evidence:** `docs/agent_reviews_round6/code_quality_review.md` R6-CQ-8/9; task R6-T16.

### 242 — CLOSED (2026-12-24, task #613)

- **Why closed:** `loom_shim.rs` has no tagged-stack mirror, and no `cfg(not(std))` branch is left in the core crates.

242. **[T] Dead tagged-stack mirror in `loom_shim`; unreachable `cfg(not(std))` branches (R6-CQ-10/11).** (Filed 2026-10-15, round-6 src review.)

    > **Current state**
    > - **Status:** OPEN — tracked; queued as round-6 task R6-T43 (docs/agent_reviews_round6/SUMMARY.md).
    > - **Current:** `loom_shim` still carries a tagged-stack mirror no model reads, and several `cfg(not(std))` branches cannot be reached by any supported target configuration — dead code that future edits will keep in sync for nothing.
    > - **Next trigger:** R6-T43 in the round-6 queue; close by deleting the mirror and the unreachable branches with a cfg-matrix check.
    > - **Evidence:** `docs/agent_reviews_round6/code_quality_review.md` R6-CQ-10/11; task R6-T43.

### 187 — CLOSED (2026-12-23, task #588)

- **Why closed:** all five dedicated workloads ran under ThreadSanitizer without a report: `r8_autonomous_maintenance`, `r9_bounded_background_maintenance`, `r3_1_fallback_remote_free`, `r11_ph5c_registry_saturation_fallback`, `r8_terminal_global` (job `thread-sanitizer` at `080476295`, merged as upstream PR 688). Items 17 (fallback proofs) and 186 (pin acquisition model) stay open.

187. **[T] Dedicated worker/fallback TSan targets and path activation.**

    - **Status:** OPEN — all five targets are selected by the TSan job; waiting for the first green run of the four added on 2026-12-23.
    - **Current-number-or-verdict:** `r8_autonomous_maintenance` passed under TSan in CI run 51348602206. `r9_bounded_background_maintenance`, `r3_1_fallback_remote_free`, `r11_ph5c_registry_saturation_fallback` and `r8_terminal_global` were added (task #588); the step checks by name that the fallback, saturation and paused-producer tests ran, and those tests assert that their path was taken. Item 17 owns fallback proof coverage, item 186 pin acquisition modeling.
    - **Next trigger:** close when that TSan step is green on `main`.
    - **Evidence:** `docs/reviews/2026-10-08-src-review-xxs-round-17-P4.md` R17-CON-04(b); `.github/workflows/ci.yml` TSan selectors; `tests/tls_heap_teardown_ordering_stress.rs`; `src/global/maintenance_service.rs` worker/fallback visit.

### 162 — CLOSED (2026-12-23, task #588)

- **Why closed:** every acceptance item has a green test in CI run 51348602206 (merged as upstream PR 686), except one accepted defect with its own card. Paused producer and strict trim: `r8_terminal_global`. Last free after owner exit without further calls, startup failure, retry and worker failure: `r8_autonomous_maintenance`, now also under ThreadSanitizer. Fallback heap: `r3_1_fallback_remote_free`, `r11_ph5c_registry_saturation_fallback` natively, and `busy_fallback_publication_is_disjoint_from_owner_borrow` under Miri in both borrow models. OS release: `r8_os_release_oracle` (Linux, Windows).
- **Not covered by this closure:** the paused real `Box` frame stays the accepted defect of item 164; Loom gaps are items 186 and 256; the cost of the maintenance worker was never measured (perf item 78). The macOS jobs of that run got no runner; macOS was last green on 2026-12-21 and is part of the final run.

162. **[A] Root src R6-01/R6-03, R8-01 — complete terminal ingress and autonomous ownerless reclamation.**

    - **Status:** OPEN — concrete P1 acceptance blocker: both Miri borrowing models reject the real paused installed-Box frame. Terminal ingress/service and the R11 storage/preflight change are implemented; this failure is under active repair, not a future-task deferral.
    - **Current-number-or-verdict:** normal foreign Small/Primordial and Large frees publish through pinned route sidecars; old ring/overflow/spill/deferred ingress is removed. Cold trim/TLS teardown use finite owner sweeps. Successful explicit `SeferAlloc::start_maintenance()` is required for its autonomous worker guarantee. R11 storage requests 41,984 base bytes plus 256 per mixed leaf on 64-bit targets; all-mixed304,128 exceeds old294,912, with no RSS/CPU claim. Storage/OOM/pin controls passed, but actual owner `Node::write_next` overlaps a weakly protected real `Box::drop` frame in task `2ad6e542-852b-481a-97a2-c325fc3d99a6`. Evidence: `docs/reviews/2026-10-01-0945-r11-terminal-box-acceptance-sol-codex.md`. These experimental-model counterexamples are failed gates, not a native-crash claim or release GO.
    - **Next trigger:** parent acceptance of actual `GlobalAlloc` Box/narrow-reborrow paths, paused-producer strict trim, last free after owner exit without further calls, fallback, startup failure/retry and worker-failure policy, Miri/Loom, feature/OS matrix and measured RSS/latency. Do not close from source inspection or owner-only tests.
    - **Evidence:** `src/registry/heap_core_xthread/routing.rs`, `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/sidecar_drain.rs`, `src/global/sefer_alloc/maintenance/maintenance.rs`; `docs/REMOTE_FREE_SIDECAR_REVISION_2026-09-29.md`; `docs/REMOTE_FREE_TERMINAL_PUBLICATION_CONTRACT.md`. This doc pass did not run tests.

    > **Dated update (2026-10-02, Ph3a/Ph3b/PG-2/PG-3).** P1 остаётся красным: установленный `Box` paused-witness красный на shipping `production` (UB в `Node::write_next`, `src/alloc_core/platform/node.rs:90`) — закрытие запланировано на Ph3c. Ph3a (commit `faf253e9`) и Ph3b (commit `fa88c95f`) влиты и Miri-красный НЕ сдвинули (зафиксировано в обеих записках). Спайк off-body NextTable (`8a028616`, ветка `ph2-pg2`) зелёнит paused-witness в обеих моделях, но PG-3 забраковал его геометрию по iai (см. `docs/perf/OPEN_ITEMS.md` item 79). Два CI miri-шага запинены как известные красные с точной сигнатурой: «EXPECTED RED - P1 - strict Stacked Borrows» (`.github/workflows/ci.yml:2831`) и «EXPECTED RED - P1» (`.github/workflows/ci.yml:2850`).

    > **Dated update (2026-10-04, Ph3c).** Решение владельца (`docs/design/2026-10-02-adr-addendum-ph3c-escalation.md`, `...-ph3c-step1prime.md`): P1 закрывается интегрированной геометрией B3 (спайк `ph3c-b3s`: paused-witness зелёный на 4 клетках production/alloc-global × SB/TB, мутант `write_next` красный в `node.rs:94`) только после шага 1′ и приёмки гейтов; при провале — путь (б), P1-box как принятый известный дефект. До этого ожидаемо-красные miri-шаги CI теперь пинят МЕСТО: `Node::write_next` (`node.rs`) с вызывающим `reclaim_sidecar_record`/`flush_run`/`dealloc_small`, 4 шага {production, alloc-global} × {SB, TB}; красный в другом месте или зелёный роняет шаг.

    > **Dated update (2026-10-05, Ph3c путь (б)).** B3-спайк провалил пред-регистрированные perf-гейты (шаг 1′), off-body учёт отменён; P1 переименован в P1-box и перенесён в принятый известный дефект — `docs/correctness-open-items/TRACKED_correctness_residuals.md` item 164. Item 162 остаётся про ownerless reclaim / terminal ingress (Ph4+).

### 163 — CLOSED (2026-12-23, task #588)

- **Why closed:** 1, 2 and 16 times the segment size, own and foreign frees, realloc, batch, fallback, rollback and OS release have green tests: `r8_large_alignment` (natively and under Miri), `r8_terminal_global`, `r8_os_release_oracle`, `r6_t34_*` (CI run 51348602206). macOS as for item 162.

163. **[A] Root src R7 P3-2 / R8-02 — implement Large alignment at or above segment granularity.**

    - **Status:** OPEN — biased high-alignment geometry is implemented in the dirty snapshot; end-to-end acceptance remains.
    - **Current-number-or-verdict:** `AllocCore::alloc_large` now takes a biased reservation for `align >= SEGMENT`, with distinct release token, usable metadata root and aligned payload. Registration uses the payload key and stored root. No successful-case platform matrix is claimed by this doc pass.
    - **Next trigger:** parent acceptance of `SEGMENT`, `2 * SEGMENT`, `16 * SEGMENT` success, own/foreign/fallback/batch/realloc and rollback routes, OS release and Miri provenance. Keep this card open until results are reviewed.
    - **Evidence:** `docs/LARGE_ALIGNMENT_ARCHITECTURE_2026-09-30.md`; `crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large.rs`; `crates/core/sefer-alloc-core/src/alloc_core/platform/os.rs`; `tests/r8_large_alignment.rs`. This doc pass did not run tests.

### 1 — CLOSED (2026-12-23, task #587)

1. **Recurring process gap: every review-campaign round must get a CHANGELOG.md entry before the round is considered closed.** This has recurred **nine** times across the aligned-vmem campaign alone (rounds 1-9; see the Current-number bullet for the per-round breakdown and which were caught within their own round). The first three recurrences, in detail:
   - Round 1 (tasks #842-850, closed by task #857/commit `7663811`): W16 flagged the missing CHANGELOG entry — the round's own CHANGELOG text said "that follow-up round (tasks #851-857) is tracked separately and will get its own CHANGELOG entry once complete," but the entry itself was never written. F11 (task #863) documented the recurrence: "The #851–#857 round has no CHANGELOG entry. `CHANGELOG.md:275` states it explicitly... This is W16's finding recurring one round later; nothing in `docs/perf/OPEN_ITEMS.md` or `docs/CORRECTNESS_OPEN_ITEMS.md` tracks it, so a fresh session inherits no memory of it."
   - Round 2 (tasks #851-857): The exact same gap reproduced immediately after F11 was filed. Task #863 eventually closed it by writing the entry, but only because a round-3 review (F11) caught it again.
   - Round 3 (tasks #858-864): The gap reproduced a THIRD time — this index entry exists BECAUSE the task description that spawned it explicitly flags it: "Round 3 (tasks #858-864, the previous round of this same aligned-vmem review campaign) has NO CHANGELOG.md entry — this is the THIRD consecutive round with this exact gap: W16 flagged it for the #842-850 campaign (round 1) and it was eventually closed; F11 flagged it again for #851-857 (round 2) and closed it (CHANGELOG.md:304-312, written by task #863); #858-864 (round 3) reproduced the SAME gap immediately, and nobody caught it until this round-4 review."

   **The gap is a process hygiene failure, not a correctness defect:** no code is broken, but a historical record that CLAUDE.md's own "Round start: check BOTH open-items indexes" rule depends on for cross-round continuity is missing. The fix is a standing rule, not a one-off entry.

   **Proposed standing rule addition to CLAUDE.md under "Phased delivery":** add a new bullet after the existing "Every phase is delivered with tests" / "Between phases: run tests and commit" / "After each phase — ZERO-TRUST review" sequence: **"Every round that lands ≥ 1 commit and is closed by a review must have a CHANGELOG.md entry written in the same closing task (or an immediate follow-up commit) before the round is considered complete. The entry must cite real, verified commit SHAs from `git log` and describe what actually shipped — do not defer it to a later round. This is the same discipline that prevents the recurring 'missing CHANGELOG' gap that occurred three times across the aligned-vmem review campaign (tasks #842-850 / #851-857 / #858-864), where each round's own closing text said 'a follow-up CHANGELOG entry is owed' but the entry was never written until the NEXT round's review caught the gap again."**

   If this rule is accepted, this index entry moves to "Recently resolved" with the closing citation being the CLAUDE.md commit that added the bullet. If rejected, this entry stays open and serves as the recurring reminder the existing "Round start: check BOTH open-items indexes" rule assumes exists but does not.

   - **Status:** CLOSED (2026-12-23, task #587) — the owner adopted a standing rule, now in `CLAUDE.md`, "Phased delivery": a change to product code carries its CHANGELOG entry in the same pull request. Before closing, verbatim: OPEN — awaiting human decision on whether to add the standing rule to CLAUDE.md. Rounds 4 and 5 had the entry written in the round's own closing pass (task #872, task #879); rounds 6, 7, 8 and 9 did NOT — none of those rounds' own remediation tasks wrote a CHANGELOG section, and all four were caught only by the dedicated CLOSING review (SC3, TC1, UC1, V2C6), one step later than rounds 4/5. The underlying gap (the entry is not written by the task that should own it) still occurs every round; the catch-and-close-within-round mechanism held for two rounds and then did not, four times in a row.
   - **Current number:** 3 confirmed recurrences that went uncaught until the NEXT round (aligned-vmem rounds 1, 2, and 3); round 4 (tasks #867-874, caught by CR10) and round 5 (tasks #875-879, caught by QC9) are a 4th and 5th instance, both caught and closed within their own round; round 6 (tasks #880-886) is a 6th instance, caught by SC3 in the round-6 closing review rather than by the round's own remediation; round 7 (tasks #888-894) is a 7th instance, caught by TC1 the identical way; round 8 (tasks #897-903) is an 8th instance, caught by UC1 the identical way; round 9 (tasks #906-907) is a **9th instance**, caught by V2C6 in the round-9 closing review — so the "within-round catch" streak was 2 rounds long (4, 5), broke at round 6, and has now failed to recur for FOUR consecutive rounds (6, 7, 8, 9, all caught only by their closing review). This is the strongest evidence yet that the standing rule (not just the closing-review habit) is needed: the closing review is itself optional per-round, and rounds 6-9 show the gap reappears every time the round's own remediation doesn't happen to include a CHANGELOG-writing task — which, absent the standing rule, is every round's default state, not an occasional lapse.
   - **Next trigger:** Any round that closes with ≥ 1 commit and no CHANGELOG.md entry — if the standing rule is NOT adopted, this item stays open as the durable reminder; if adopted, the rule itself prevents recurrence
   - **Evidence:** F11 in `docs/reviews/2026-08-12-aligned-vmem-round3-review.md` (lines 370-392); the task description for the current task citing "this is the THIRD consecutive round with this exact gap"; commit `c14bd3a` (task #863) closed the round-2 gap after round-3's F11 caught it; commit `7663811` (task #857) closed the round-1 gap after round-2's own W16 caught it; CR10 in `docs/reviews/2026-08-12-aligned-vmem-round4-closing-review.md` caught round 4's own instance before the round was considered closed; QC9 in `docs/reviews/2026-08-13-aligned-vmem-round5-closing-review.md` caught round 5's own instance the same way; SC3 in `docs/reviews/2026-08-13-aligned-vmem-round6-closing-review.md` caught round 6's own instance one step later (the closing review, not the round's own remediation); TC1 in `docs/reviews/2026-08-13-aligned-vmem-round7-closing-review.md` caught round 7's own instance the identical way; UC1 in `docs/reviews/2026-08-13-aligned-vmem-round8-closing-review.md` caught round 8's own instance the identical way; V2C6 in `docs/reviews/2026-08-13-aligned-vmem-round9-closing-review.md` caught round 9's own instance the identical way

### 11 — CLOSED (2026-12-23, task #587)

11. **Coverage/process gap: `npm run check`'s
    clippy gate did not catch pre-existing example/test lint+compile errors
    that CI's clippy job caught.** _(The BUGS this item originally enumerated
    — the E0601 in `r31_10_trim_cost_gate` and the `doc_lazy_continuation` in
    `examples/_shared/r31_3_large_cache_extended_narrow_ab_workload.rs:257` —
    plus three further latent failures unmasked once those cleared (E0432/E0599
    in `r31_3_large_cache_extended_narrow_on` and `r31_8_large_cache_scan_isolation_*`
    from incomplete `required-features` missing `alloc-decommit`, and a
    `clippy::int_plus_one` in `tests/remote_ring_shadow_head.rs:165`) — were ALL
    fixed by R33-1/task #506, commit `e526517befbf5a0cd0ca1a7ee62f9d84ffe509ee`; see
    "Recently resolved" §6 below.
    This remaining open half is the coverage GAP, not the bugs.)_
    `scripts/check-all.mjs` HAS run all five ci.yml clippy rows since R30-5
    (task #454), so the local gate should have caught at least the failures
    under the default/experimental/`--all-features` combos it exercises — yet
    the offending commits landed red. Follow-up: determine why (procedural —
    pushed without running `npm run check`; or an as-yet-undetected drift
    between the local matrix and ci.yml) and tighten enforcement so a red
    `cargo clippy --all-targets -- -D warnings` row cannot land again
    regardless of which of the five rows breaks.

    **R33-2 update (task #507, 2026-08-03) — ROOT CAUSE FOUND; this is NOT a
    coverage gap.** Direct investigation (git archaeology + infrastructure
    audit) establishes the cause is PROCEDURAL, on two independent grounds,
    and rules out the alternatives the original framing left open:

    - **NOT a coverage gap.** `scripts/check-all.mjs` runs all five ci.yml
      clippy rows (GENERATED from `PER_PR_ROWS`, byte-identical argv, since
      R30-5/task #454), pinned by `tests/ci_clippy_matrix_consistency.rs`. The
      original "coverage/process gap" framing above was a misdiagnosis of the
      *symptom* (red rows landed) as a *hole in the gate*; the gate has no
      hole. The item's "coverage" half is therefore CLOSED.
    - **NOT toolchain drift, NOT a later-commit reintroduction.** Three of the
      five failures (E0601 `r31_10_trim_cost_gate`, E0432/E0599
      `r31_3_large_cache_extended_narrow_on`, E0599 `r31_8_large_cache_scan_*`)
      are rustc *compile errors*, not clippy lints — they cannot be caused by
      clippy tightening and would fail under any toolchain the moment the file
      was introduced; `git log -S` shows each was introduced WITH its
      file/line in its own round (`0985e22d1075135bb9740b23a457d32742d2a072`
      R31-3 = 70 commits pre-fix; `4f897237cf6e4bcbe6a722f5c124890e15f07e82`
      task #488 = 36 commits; `e6bbc6acbc3f01b649d70b02bd41b4f664dc822e`
      R32-1 = 30 commits; `d38bf73c63fa989eace81e659a3844b98f6656c5`
      task #502 = 9 commits), not reintroduced by an unrelated later
      change. The two lints (`doc_lazy_continuation`, `int_plus_one`) are
      long-stable. No `rust-toolchain.toml` exists to have drifted.
    - **The actual cause: the "run `npm run check` before every push"
      convention (CLAUDE.md) was not followed for those pushes, AND the async
      CI red signal that should have been the safety net went unwatched.** This
      repo has NO enforcement of the convention — no git hooks (`.git/hooks/`
      holds only samples; `core.hooksPath` unset), no husky/lint-staged, and no
      required status check blocks a direct push to `main` (direct-commit model;
      CI runs *after* the push).

    **Disposition / hardening (R33-2):** a mandatory pre-push git hook was
    considered and rejected as out-of-character for this repo's
    convention-by-discipline culture (CLAUDE.md uses zero hooks; a hook that
    silently blocks pushes a developer doesn't know about is itself a footgun)
    and low-effectiveness in practice (the developers who skip the gate are
    exactly those who won't install an opt-in hook). The implemented measure is
    the appropriately-scoped one for this repo: CLAUDE.md's "Before every push:
    `npm run check`" section is strengthened with (a) the diagnosed root cause,
    (b) a correction of its own stale "three feature-matrix entries" text (it
    has been five clippy rows since R30-5), and (c) the genuinely-missing piece
    — a **post-push "confirm CI went green" step** (CI is the only async safety
    net, runs an unpinned toolchain/OS the local gate cannot reproduce, and is
    the thing that eventually caught this — main was red for up to 70 commits
    purely because nobody watched the post-push run). The airtight ceiling —
    GitHub branch protection requiring the `clippy` check before merge — is
    recommended but is repo-settings-side, outside any file a commit can touch.
    Residual OPEN: re-scoped to "maintain the post-push CI-watch discipline now
    in CLAUDE.md"; the original "coverage-gap" follow-up is closed (there was
    no gap to tighten).

    - **Status:** CLOSED (2026-12-23, task #587): the cause was found (procedural, not a coverage gap) and the rule was written: `CLAUDE.md`, "Before every push". Moved from `ACTIVE.md`, text above unchanged.

### 62 — CLOSED (2026-12-23, task #587)

62. **MIPS targets: release decision to fail compilation at compile time rather than accept buildable-but-broken targets.** (Filed 2026-08-16, task #1017, finding R4-1 of `docs/reviews/2026-08-16-aligned-vmem-independent-prerelease-audit-r4.md`.) MIPS (both `mips` and `mips64`) uses different `MAP_ANON`/`MAP_HUGETLB` constant values than the `asm-generic/mman-common.h` values this crate hardcodes for Linux: MIPS defines `MAP_ANONYMOUS = 0x0800` and `MAP_HUGETLB = 0x80000`, while the crate uses `0x20` and `0x40000` respectively. With the wrong constants, every `reserve_aligned` call fails closed at runtime with `EBADF` (invalid file descriptor) because `libc_mmap` issues `mmap(..., MAP_PRIVATE, -1, 0)` with no anonymous flag properly set, but the failure is silent (no diagnostic points to the constant error). The crate previously documented MIPS as "not supported" but still allowed compilation, publishing a buildable-but-broken target.

   - **A round-start reader needs to take NO ACTION on this card.** **PERMANENT DECISION RECORD — deliberately kept in the active listing rather than archived (task #1111, R34-24 audit):** the `compile_error!` in `crates/aligned-vmem/src/os/unix.rs` points a MIPS user AT THIS CARD by design, so archiving it would break the diagnostic's own destination — the one reader who most needs it arrives here from a failed build, not from a round-start read. **Status:** RESOLVED (release decision applied) — MIPS targets now fail compilation with a clear diagnostic (`compile_error!`) that explains the constant mismatch and points to this index entry for the decision record. The crate already uses the same pattern for unsupported Unix targets (task #918/finding H2C7); this extends it to architecture-specific broken targets. Adding MIPS support requires adding a `#[cfg(any(target_arch = "mips", target_arch = "mips64"))]` arm with the correct MIPS-specific constant values, gated on that architecture only.
   - **Decision rationale:** Fail-fast at compile time is preferable to publishing a buildable target that fails silently at runtime on every reservation call. The `EBADF` failure is documented but opaque to downstream users; a compile-time error with a diagnostic pointing at the specific problem (wrong constants) makes it explicit what must change to add support.
   - **Evidence:** the `compile_error!` gated on `any(target_arch = "mips", target_arch = "mips64")` in `crates/aligned-vmem/src/os/unix.rs` (post-split home, task #1082; `crates/aligned-vmem/src/lib.rs` at filing); the **MIPS** bullet in `crates/aligned-vmem/README.md`'s "Reasoned-from-spec targets" section (now marked "not supported (compile_error!)"); `docs/reviews/2026-08-16-aligned-vmem-independent-prerelease-audit-r4.md` finding R4-1 (evidence root)

    - **Status:** CLOSED (2026-12-23, task #587): the release decision is applied: MIPS fails at compile time (`compile_error!` in `crates/platform/aligned-vmem/src/os/unix.rs`, which names this item number). Moved from `ACTIVE.md`, text above unchanged.

### 303 — CLOSED (2026-12-14, task #430)

303. **[T, filed 2026-12-12, task #406; resolved 2026-12-13, task #424 via the drop-tests-entry option] The `p388/default-false-if-unset` rule listed `tests/p388_carve_first_flag.rs` as its test, but that test does not execute `publish_carve_first_if_unset`; the default-false settle behavior was covered only by the ghost-lint fixture plus the fallback-chain call sites.** (Origin: task #406's round-start read of `docs/verification/ghost-rules.json` and `docs/verification/GHOST_INVENTORY.md` P388.)

    - **Status:** CLOSED (2026-12-14, task #430). Task #424 corrected the over-claim by dropping it: rule `p388/default-false-if-unset` no longer carries a `tests` property at all (not an emptied list), because `tests/p388_carve_first_flag.rs` covers explicit first-config-wins/readback only and does not call `publish_carve_first_if_unset`. The sole direct coverage of that helper's R2 ordered-op invariant is the ghost-lint fixture `tests/ghost_lint_fixtures/p388_default_false_if_unset` (with `mutant_relaxed_settle`). No integration test invokes the helper, and this closure claims no new integration-test execution.
    - **CI confirmation:** PR 520 (merge `73888893d`) ran the ghost-guard and evidence-registry checks green (run `49126533547`: 42 checks pass, 0 fail); the ghost inventory was regenerated with the corrected rule.
    - **Evidence:** `docs/verification/ghost-rules.json` (rule `p388/default-false-if-unset`, no `tests` property); `docs/verification/GHOST_INVENTORY.md` P388; `tests/ghost_lint_fixtures/p388_default_false_if_unset/`; `tests/p388_carve_first_flag.rs`; CI run `49126533547` (PR 520, merge `73888893d`).

### 302 — CLOSED (2026-12-14, task #430)

302. **[T, filed 2026-12-12, task #406; test implemented by task #423/card 302] The positive-progress rescue-retry arm of the carve-first outer rescue has a static reachability path; a dedicated test is implemented but had no runtime receipt.** (Origin: the `test-p419-carve-outer-rescue-retry` matrix note and `tests/p419_carve_outer_rescue_retry.rs`'s honest-gap note both recorded the arm as unexercised.)

    - **Status:** CLOSED (2026-12-14, task #430). The dedicated test `tests/p302_positive_rescue_retry.rs` (check-matrix row `test-p302-positive-rescue-retry`, features `carve-first internals bench-internals`) saturates the segment table with live Large blocks, directs the bounded 4-slot pass with the scalar-only `HeapCore::dbg_set_large_hot_cursor(0)` steering hook, and exercises the reserve-failure + rescue-progress retry; it has now EXECUTED on CI with its receipt (below).
    - **Test outcome (source-verified per-event counters):** attempts 1, issues 0, rescue_fallbacks 2, rollbacks 0, full rescue 1, nonnull retry result; the live-Large census is repaired, and the empty census after `trim_for_recycle` is asserted.
    - **Feature-gated skip:** in `exact-span-large` / `numa-aware` / `large-reserved-capacity` builds the saturation premise does not hold for 6000 live Large blocks; the test correctly emits `P302_ORR_SKIP`, matching the P419 outer-rescue test's existing skip behavior.
    - **CI receipt:** PR 526 head `14ebcc80d`, run `49177079472`, job `151281064477` (check-matrix): the log contains `test p302_positive_rescue_child ... ok` and `[check-matrix] OK: test-p302-positive-rescue-retry`. Merge commit `49c8f0ef5`.
    - **Lesson (recorded, not a current failure):** the first `--all-features` attempt of the test failed because the saturation premise lacks a precondition guard; the guard was added and the test was fixed before the PR merged.
    - **Evidence:** `tests/p302_positive_rescue_retry.rs`; `scripts/check-matrix.mjs` row `test-p302-positive-rescue-retry`; `crates/core/sefer-registry/src/registry/heap_core/alloc/carve_first.rs` (§1.4 retry predicate); CI run `49177079472` / job `151281064477` (PR 526, head `14ebcc80d`, merge `49c8f0ef5`).

### 301 — CLOSED (2026-12-13)

301. **[T, filed 2026-12-12, task #406] Windows CI coverage for the carve-first lazy-commit-fault-injection and virgin-zero-skip named tests: the composite-action rows are wired, but no executed Windows receipt exists yet — CLOSED 2026-12-13 by the executed Windows run of PR 512.** (Origin: the check-matrix notes for `test-p419-carve-{result-contract,sidecar-prepare-retry,outer-rescue-retry}` recorded that every `windows`-gated fault test in these files compiles out on the Ubuntu matrix rows, leaving the genuine lazy-commit fault legs with zero executed coverage anywhere.)

    - **Status:** CLOSED (2026-12-13). The rows were added by PR 512 and the PR's own `test windows (production)` job executed every named scenario on Windows; the receipt is below.
    - **Process-isolation follow-up (task #406 audit, 2026-12-12):** the fault injector (`dbg_arm_commit_fail`) is PROCESS-WIDE, so the two remaining direct-arm fault bodies were wrapped in child-mode wrappers exactly like the sidecar pattern: `tests/p419_carve_result_contract.rs` re-executes its own binary under `P419_CRC_MODE=commit_charge_failure` (child prints `P419_CRC_OK mode=commit_charge_failure`; parent asserts status + marker and re-prints it), and `tests/p419_carve_virgin_zeroed.rs` re-executes under `P419_CVZ_MODE=mag_commit_miss_fallback` (marker `P419_CVZ_OK mode=mag_commit_miss_fallback`). Both action rows were later reshaped to the task #1086 tee+grep `--show-output` shape (NEVER `--nocapture`): one EXACT cargo invocation per named test, each verified by its harness line AND its marker. The markers are literal `println!`s at the DIRECT test-target sites (the line-limit follow-up moved the oracle/wrapper bodies into `#[path]`-included nested module files — `tests/p419_carve_sidecar_prepare_retry/stage0_prepared_sidecar.rs` and `tests/p419_carve_outer_rescue_retry/{carve_state_obs.rs,commit_miss_children.rs}` — with the gating cfg and sentinel printlns kept at the direct target sites, so wrapper test names are UNQUALIFIED and marker strings are unchanged). Both parent runs re-print the verified marker; the harness-line greps are unchanged and still valid.
    - **Current:** `.github/actions/ci-test-windows/action.yml` gained two steps inside the existing `test windows (production)` job (`ci.yml` keeps invoking the composite via `uses: ./.github/actions/ci-test-windows`; the job body was NOT edited). Step "p419 carve-first lazy-commit fault scenarios (Windows)" runs, with features `carve-first internals bench-internals lazy-commit-fault-injection` (no `numa-aware`, gates are `not(miri)`): `tests/p419_carve_result_contract.rs` under `--exact commit_charge_failure_is_prepared_commit_miss_not_capacity_miss --test-threads=1 --show-output` (harness-line grep AND the marker literal `P419_CRC_OK mode=commit_charge_failure`); `tests/p419_carve_sidecar_prepare_retry.rs` (four separate `--exact ... --test-threads=1 --show-output` invocations, one per named test, so the re-exec parents' verified marker printlns land in the tee'd log; features `carve-first internals virgin-zero-skip bench-internals lazy-commit-fault-injection` — the `virgin-zero-skip` member added by the task #406 acceptance-gap follow-up so the stage0_prepared_sidecar oracle's conditional virgin-mask assertions (cfg'd on that feature) actually compile and run on Windows. Greps: `commit_miss_outcome_leaves_no_new_issued_blocks` + its child marker `P419_CSP_OK mode=commit_miss_no_new_issued_blocks`; the UNQUALIFIED harness line `test stage0_prepared_sidecar_survives_commit_miss_and_retries_in_place ... ok` (task #406 line-limit follow-up: the oracle and its re-exec wrapper moved unchanged into the `#[path]`-included nested module `tests/p419_carve_sidecar_prepare_retry/stage0_prepared_sidecar.rs`, but the wrapper test stayed a DIRECT top-level test in the target file, so libtest prints the plain name — the wrapper's own `--exact` re-exec uses the same unqualified name, and the marker/mode strings are unchanged), its child marker `P419_CSP_OK mode=stage0_prepared_sidecar_survives_commit_miss_and_retries_in_place`, and `stage2_mag_refill_partial_prepare_failure_no_issue_no_retry` — the two PROCESS-WIDE `dbg_arm_commit_fail` scenarios each run alone in a fresh child process via the `P419_CSP_MODE` re-exec pattern, and each parent re-prints its verified marker after checking the child's captured stdout); `tests/p419_carve_outer_rescue_retry.rs` (NO generic parent invocation — the parent test spawns each mode as a child process and captures its stdout via `Command::output()`, so a parent run would execute every costly mode scenario a second time while its tee'd log cannot show the child sentinels; instead each of the FIVE child modes `reserve_fail_rollback`, `capacity_no_ingress`, `resource_no_retry`, `commit_miss_free_before_bump`, `commit_miss_no_free_two_failures` executes EXACTLY ONCE via five separate direct per-mode `P419_ORR_MODE=<mode> ... --exact p419_outer_rescue_retry_child --test-threads=1 --show-output` invocations (five independent commands, five independent processes, process isolation preserved; `--show-output`, never `--nocapture`, surfaces the literal target-site `P419_ORR_OK mode=<mode>` println — the child bodies moved unchanged into `#[path]`-included `tests/p419_carve_outer_rescue_retry/commit_miss_children.rs`, but the sentinel printlns stayed at the direct test-target site) — and after EACH invocation the tee'd log is grepped for BOTH the harness line `test p419_outer_rescue_retry_child ... ok` and that mode's own marker `P419_ORR_OK mode=<mode>`). Step "p419 carve-first virgin-zeroed (Windows)" runs `tests/p419_carve_virgin_zeroed.rs` with the file's crate-level conjunction `carve-first internals virgin-zero-skip bench-internals` (without `virgin-zero-skip` the whole file cfg-compiles out — a green run would be vacuous) as four separate `--exact <name> --test-threads=1 --show-output` invocations (task #1086 shape, one per named test, each verified by its harness-line grep; the re-exec parent `mag_commit_miss_fallback_serves_zeroed_virgin_blocks` additionally greps the child marker `P419_CVZ_OK mode=mag_commit_miss_fallback`) including the virgin fault oracle `mag_commit_miss_fallback_serves_zeroed_virgin_blocks` (the action row's full exact feature set is `carve-first internals virgin-zero-skip bench-internals alloc-global lazy-commit-fault-injection`: `lazy-commit-fault-injection` does not imply `alloc-global`, and the fault oracle's cfg needs both). Every grep follows the task #1086 tee+grep shape so a cfg typo fails the step instead of passing green. `scripts/check-matrix.mjs`'s three Windows-caveat notes were reconciled to point at the action rows (the `child_resource_no_retry` stale "must be assigned to a Windows runner" caveat is removed because the action now runs every applicable named scenario; the POSITIVE-PROGRESS boundary wording is retained, see item 302). The regenerated `docs/verification/ci-decomposition-baseline.json` `test-windows` `steps` digest is the only baseline delta (job metadata unchanged).
    - **Receipt (2026-12-13):** GitHub Actions run `49072112878` (PR 512, head `2a86b9395`), job `150947979053` `test windows (production)`: the harness lines `test ... ... ok` and the literal markers of each named test are present in the log — `commit_charge_failure_is_prepared_commit_miss_not_capacity_miss` with `P419_CRC_OK mode=commit_charge_failure`; `commit_miss_outcome_leaves_no_new_issued_blocks` with `P419_CSP_OK mode=commit_miss_no_new_issued_blocks`; `stage0_prepared_sidecar_survives_commit_miss_and_retries_in_place` with its `P419_CSP_OK` marker; `stage2_mag_refill_partial_prepare_failure_no_issue_no_retry`; `p419_outer_rescue_retry_child` once per mode with `P419_ORR_OK mode=reserve_fail_rollback`, `capacity_no_ingress`, `resource_no_retry`, `commit_miss_free_before_bump` and `commit_miss_no_free_two_failures`; `virgin_mask_marks_only_the_served_fresh_prefix`, `capacity_miss_leaves_virgin_mask_zero`, `alloc_zeroed_zeroes_reused_dirty_blocks` and `mag_commit_miss_fallback_serves_zeroed_virgin_blocks` with `P419_CVZ_OK mode=mag_commit_miss_fallback`. Each marker and harness line appears twice because the step echoes the command's `--show-output` into its tee log. The run is green on that head and on the final head `57d70fb4d` of the merge (PR 512, merge commit `3c9a450d2`). What this proves: the genuine lazy-commit fault legs run on Windows and pass; it does not claim real OOM behavior or the eager `try_recommit` leg (the test hook never faults it).
    - **Evidence:** `.github/actions/ci-test-windows/action.yml` (task #406 steps); `scripts/check-matrix.mjs` rows `test-p419-carve-result-contract`, `test-p419-carve-sidecar-prepare-retry`, `test-p419-carve-outer-rescue-retry`, `test-p419-carve-virgin-zeroed`; `docs/verification/ci-decomposition-baseline.json` (`test-windows` steps digest `c955d840b1e0d302c827f3b39cf13ea8261b89a8569b0bfef2dd33df89ed55bf` (recomputed in-memory against the final action body after the task #406 `--show-output`/per-exact reshape and the nested-module line-limit follow-ups; the metadata digest `84448d4d595d97d33c7d1b6321b1c0d2ebefd1e1574559476b170cbdc6e479a7` is unchanged; the prior `e137d234442c27c4c1fe436a3b90b4cd3a255f70b7ea8f5c3f465ac27d4f2304` followed the task #406 acceptance-gap follow-up, and the earlier `d97a3679196845810432f14cadae351a99a5f2262ea3618e0f2613fce0063747` followed the task #406 process-isolation audit)); test-file cfg gates in `tests/p419_carve_result_contract.rs`, `tests/p419_carve_sidecar_prepare_retry.rs`, `tests/p419_carve_outer_rescue_retry.rs`, `tests/p419_carve_virgin_zeroed.rs`.

### 299 — CLOSED (2026-12-11)

299. **[T] Miri reports Undefined Behavior in `tests/nl3_safe_xthread_churn_integrity.rs` (row `miri (fastbin, integrity rest)`): the owner's free-list write into a remotely freed `std::sync::mpmc::list::Block` while the freeing thread is still inside the by-value `Box` drop — a second manifestation of the accepted defect of item 164.** (Filed and closed 2026-12-11, task #396; first seen on PR 496 although that change does not compile into the row; reproduced on `main`.)

    > **Current state**
    > - **Status:** CLOSED (2026-12-11). Test-only change, no product change; the defect of item 164 itself stays an accepted known defect.
    > - **Reproduction:** the same row on `main`: 2 of 3 runs with the default Miri seed and seed 0 failed, seeds 1 to 15 passed; every failing run shows identical tag numbers, so the execution is deterministic up to one real-time decision (`-Zmiri-disable-isolation`). A bisection over main commits (two runs each) passed before PR 479 and failed from its merge on: that change (THP policy only, no Small-path code) shifted the schedule and exposed the window, it is not the cause.
    > - **Mechanism (tracked with `-Zmiri-track-pointer-tag`, three identical runs):** the protected tag is a `Unique` created at `drop::<Box<mpmc::list::Block<Item>>>` called from `Block::destroy` in `Channel::read` on the receiving worker thread; the segment owner, another worker, then drains its sidecar during a refill (`reclaim_sidecar_record`, `Node::write_next`) and writes the free-list link into the body of that very block while the receiver is still inside the `Box` drop frame. On hardware nothing is wrong (the block is already published as free); Stacked Borrows protects a `Box` argument for the whole call and rejects the write. This is exactly the shape recorded in item 164 (an intrusive link written into a freed Small block while the by-value `Box` frame of the freeing thread is alive).
    > - **Fix:** the test moves its inboxes to `sync_channel` sized so that a send never blocks (`iters() * THREADS` slots): the array flavor allocates its slots once and never drops a `Box<Block>` on the hot path, so the churned buffers (`Vec<u8>` handed between threads, grown in place, freed by whichever thread holds them) stay the subject, with the same oracles. No allocator code, default or cost changed; the off-body bookkeeping that would remove the item 164 class stays rejected by its performance gates.
    > - **Verification:** see the pull request of this item (Miri seed matrix on the fixed revision).
    > - **Evidence:** CI runs `48665661143` (seed matrix on main), `48669482233` (bisection), `48685583484` (tag tracking); `tests/nl3_safe_xthread_churn_integrity.rs`; `docs/correctness-open-items/TRACKED_correctness_residuals.md` item 164.

### 298 — CLOSED (2026-12-10; task #393; test mechanism superseded by task #400)

298. **[T] Flaky ph4c ingress oracles (`tests/r11_ph4c_ingress_consume_exactly_once_oracle.rs`): the harness thread of the sibling test claimed the hinted FREE slot of the scenario in progress, and the exit of a finished sibling thread moved the claim hint.** (Filed and closed 2026-12-10, task #393; first seen as `the maintenance sweep never reached slot A` in the check-matrix row `fastbin internals bench-internals misuse-checks` of one pull request, the rerun was green; reproduced on demand by a stress loop of the test binary on CI.)

    > **Current state**
    > - **Status:** Task #393's test-only resolution is historical and has been superseded by task #400. The task #400 source implementation is present in `tests/r11_ph4c_ingress_consume_exactly_once_oracle.rs`; final-head CI and EV-1 verification are pending and have not been run.
    > - **Historical #393 reproduction:** the test binary run 3000 times per series with 8 concurrent processes failed 72 times (row `fastbin internals bench-internals misuse-checks`) and 61 times (row `production internals bench-internals`); the same binary run alone, filtered to one test, or with `--test-threads=1` failed 0 times in 3000 runs per series.
    > - **Historical #393 mechanism A (sweep oracle):** the failure-only snapshots of the registry slots showed slot A FREE (generation 1) after the producer joined and claimed (Live, generation 2) before the first-half consumer was joined, while the sibling test body had not yet entered. The first allocation of the second harness thread, delayed by the CPU contention, took the hinted FREE slot; the sweep then found no FREE slot and maintained nothing.
    > - **Historical #393 mechanism B (reclaim oracle):** after mechanism A was removed, 26 failures in 12 000 runs (`records consumed 0`, one `drain calls 0`) remained, all with the sweep oracle having run first: the exit of the finished sweep harness thread releases its slot and moves the claim hint at an arbitrary moment, so the claimant of the reclaim oracle trimmed a slot without pending publications. The sweep oracle is insensitive to such a release.
    > - **Fix (task #400):** there is exactly one `#[test]`, `reclaim_trim_consumes_ingress_exactly_once`, which calls `reclaim_scenario()` and then `sweep_scenario()` as ordinary sequential function calls on the same test worker thread (after `bind_test_worker()`). The bounded pre-drain in `reclaim_scenario()` is retained. Reclaim must run first because slot release moves the claim hint and can make its reclaim trim claim a slot with no pending publications; running sweep first risks that release before reclaim. Sweep is insensitive to slot release, so it can safely run second. This sequential arrangement supersedes the prior task #393 test orchestration.
    > - **Verification:** task #400 final-head CI and EV-1 are pending/not run; no task #400 test result is claimed. Historically, task #393's fixed revision had 0 failures in 6000 runs per row with 8 concurrent processes (after only the first part of that fix: 17 and 9 failures, all reclaim oracle); this is not verification of task #400.
    > - **Evidence:** historical task #393 CI runs `48596747584` (reproduction), `48598391537` (phase snapshots), `48608826612` (after the first part of the fix), `48610905195` (then-fixed revision, clean), and historical R4c evidence `docs/evidence/reverify-recipes/R4c-01.json`, `R4c-12.json`, `R4c-20.json`, `R4c-21.json` only. Current source: `tests/r11_ph4c_ingress_consume_exactly_once_oracle.rs`. Final-head CI/EV-1 evidence for task #400 remains pending.

### 296 — CLOSED (2026-12-07)

296. **[T] Two flaky tests of `tests/b4_r1_pin_cache.rs`: `unlinked_cached_pin_never_publishes_and_releases` read a process-global counter as a thread-local oracle, and `foreign_free_cyclic_over_many_bases_hits` needed a number of slot-distinct segment bases that the segment layout of some hosts does not offer.** (Filed and closed 2026-12-07, task #309; found by a stress loop of the test binary of the check-matrix row `fastbin internals bench-internals misuse-checks` on CI, 17 000 runs per job: the first mode failed 5 times and the second 4 times in two jobs on an Intel Xeon 6975P-C host, the second also 4 times on an AMD EPYC 9V74 host and once on an AMD EPYC 7763 host.)

    > **Current state**
    > - **Status:** CLOSED (2026-12-07). Test-only change, no product change.
    > - **Mechanism A (`tests/b4_r1_pin_cache.rs`, assertion "no hit for a dead pin", left 1 right 0):** the window between the unlink and the publication attempt compared `PIN_CACHE_HITS`, a process-global counter (`route_pin_cache.rs`). The dead pin takes the unlink path (`PIN_CACHE_UNLINK_FALLBACKS` and `PIN_CACHE_MISSES`, never `PIN_CACHE_HITS`; `publish_cached`), so the extra hit came from another thread outside the serial guard: the harness main thread or the exiting thread of the previous test, freeing foreign blocks through its own cache. This is read from the code and from the failure shape; the thread was not identified in a log.
    > - **Mechanism B (`tests/support/pin_cache_bases.rs`, "could not cover 12 bases"):** the helper needs 12 segment bases with pairwise distinct `(base / 4 MiB) % 32` (the direct-mapped 32-slot cache) within 200 000 allocations of 1 KiB. The failure-only diagnostics added here showed that the segments of the owner heap sit at even segment indexes in a repeating pattern (steps of 2, clusters of five, a period of about 32 segments): 53 distinct bases of about 3 800 blocks each offered only 9 to 11 distinct residues, while other hosts and runs offer 12 or more. The shortfall is a property of the layout, not of the allocator.
    > - **Fix:** A: the window is repeated up to 8 times on fresh fixtures and the oracle requires one hit-free attempt; a hit caused by the dead pin repeats in every attempt (counterfactual: the mutant that serves a dead pin as a hit fails all attempts), foreign noise does not. B: `allocate_across_bases_with` takes `min_bases..=bases` (the cyclic test wants 12 and accepts 8, which stays above the 4-slot mutant of its comment), stops as soon as `bases` are covered, and otherwise keeps the complete bases once the budget is spent; the test computes its expectations from the number of bases it received. The panic message of the helper now lists every base seen with its slot residue, allocation count and first allocation index.
    > - **Verification:** three jobs on the fixed revision (AMD EPYC 9V74, AMD EPYC 7763, Intel Xeon Platinum 8573C, 17 000 runs each, 51 000 runs): no failure. The Intel Xeon 6975P-C host, where mode A reproduced, was not drawn in that series, so mode A is closed by the mechanism and the counterfactual, not by a clean run on that host.
    > - **Evidence:** CI stress runs `47848863195`, `47848872649` (Intel Xeon 6975P-C, failures), `47856548698`, `47856569779` (failures of mode B with diagnostics), `47863296919`, `47863308964`, `47863319458` (fixed revision, clean); `tests/b4_r1_pin_cache.rs`, `tests/support/pin_cache_bases.rs`; the item 295 stress record.

### Task #242 — consumer provenance, capacity documentation, and concurrency test assertions (2026-11-30)

291. **[T, filed and closed in task #242] Test selection trusted a partial or stale test-impact map set.**

    - **Status:** CLOSED by the pull request of task #242; its results are recorded on that pull request.
    - **Resolution:** the ci.yml `select-tests` step now selects the latest successful `test-impact-map.yml` main run ONCE, reading `databaseId` and `headSha` together as a single `gh run list --json databaseId,headSha` record, downloads that run, and passes the same run's head SHA to `scripts/select-tests.mjs select --expected-sha`. The selector performs no independent `gh` lookup: absent or invalid `--expected-sha` fails safely to mode `all` with the reason `selected test-impact-map run head SHA unavailable`. The selector requires exactly one `production internals` map and one `all` map, both with embedded SHA equal to the downloaded run's head SHA; incomplete and mismatched sets select mode `all` with an explicit reason. Tests, including both provenance directions (maps bound to the downloaded run accepted even when a newer successful run exists; maps stamped with a newer run SHA while an older run was downloaded forcing `all`), missing-configuration and invalid/missing SHA counterfactuals, and a complete matching happy path, live in `tests/select_tests_compile_coverage.test.mjs`.
    - **Evidence:** `.github/workflows/ci.yml` (select-tests Select step only; `permissions: contents: read, actions: read` unchanged); `scripts/select-tests.mjs`; `tests/select_tests_compile_coverage.test.mjs`. The producer workflow `.github/workflows/test-impact-map.yml` is unchanged from HEAD.

292. **[T, filed and closed in task #242] `Region` capacity documentation misstated the slot-array representability bound and allocation outcomes.**

    - **Status:** CLOSED as documentation-only by the pull request of task #242; the Rust jobs run on that pull request.
    - **Resolution:** The four capacity/reservation methods distinguish wrapper-returned domain, arithmetic, and region-ID errors from slot-array representability overflow and allocator failure. The element estimate is `isize::MAX / size_of::<Slot<T>>()`; the byte bound is `isize::MAX`. Behavior is unchanged. Locked slotmap 1.1.1 uses infallible `Vec::with_capacity` and `Vec::reserve`, separating capacity-overflow panic from allocator failure; neither is a wrapper `Result` error.
    - **Evidence:** `crates/containers/sefer-region/src/region.rs`; `crates/containers/sefer-region/Cargo.toml`; `Cargo.lock` (`slotmap` 1.1.1); slotmap 1.1.1 `src/basic.rs`. Source/API reading only; no allocation-failure test executed.

293. **[T, filed and closed in task #242] Concurrent-region regressions did not prove repeated eviction was a no-op or distinguish forgotten panic payloads from destroyed ones.**

    - **Status:** CLOSED by the pull request of task #242; the Loom and Rust test jobs run on that pull request.
    - **Resolution:** `loom_sharded.rs` asserts repeated remote `try_evict_at(0)` is `None` and counts all three gen-0 invocations (owner, remote first, remote repeated) separately from successful winners. The panic-isolation test uses a non-panicking custom payload with observable `Drop` accounting; it checks secondary payload forgetting and payloads forgotten during an outer unwind, retaining prior live-value and traversal-order assertions. No `sefer-concurrent` production code changed.
    - **Evidence:** `crates/containers/sefer-concurrent/tests/loom_sharded.rs`; `crates/containers/sefer-concurrent/tests/r15_01_epoch_region_drop_panic_isolation.rs`; `.github/actions/ci-loom-experimental/action.yml`.

### 281 — `TEST_SELECTION=enforce` enablement by the revision-4 criterion: CLOSED (2026-11-25)

281. **[T, filed 2026-11-17, revision 4 of `docs/plans/2026-11-15-workspace-restructure-plan.md`] `TEST_SELECTION=enforce` enablement by the revision-4 criterion.**

    - **Status:** CLOSED (2026-11-25) — the repository variable `TEST_SELECTION` is `enforce`.
    - **Resolution:** the guarded collector pass on `main` `4e1f0b6e` (33 GitHub calls, 93 runs, listing complete) regenerated `docs/perf/TEST_SELECTION_CRITERION.md` with verdict **PASS**: 30 informative runs (15 all, 15 subset), 22 uninformative, 41 excluded; shortfall 0; 0 confirmed misses; 0 unresolved red or attempt evidence. The refresh landed in PR #299 (merge `f80e3d1d`, landing CI run `45697278186` green); the variable was set after that landing.
    - **Reopen trigger:** a selection miss in an enforced run (a test the subset skipped that the full run would have failed) reverts the variable to unset and reopens this item.
    - **Evidence:** PR #299; `docs/perf/TEST_SELECTION_CRITERION.md`; PR #258 (`a3194012`); `scripts/test-selection-impact.mjs`; `.github/workflows/ci.yml:580-614`; `docs/perf/TEST_SELECTION_ENFORCE_IMPACT.md`.

- 205. **CLOSED (2026-11-21, P2.5 #187): VER-04 Large/saturation proofs and consolidated Kani CI.** — full closure narrative in `docs/correctness-open-items/ARCHIVE.md` (formerly `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md`) § "Recently resolved — full closure trail"; [CI job `136956334980`](https://github.com/PHPCraftdream/sefer-alloc/actions/runs/44940255958/job/136956334980) on `668c0361` ran all five harnesses.

### 284 — README magazine-oracle path pin: CLOSED (2026-11-21)

Both README references already point to the existing `tests/regression_merged/regression_magazine_oracles.rs` after P2.3 (`429d764b`). See the [closure evidence](ARCHIVE.md#284--readme-magazine-oracle-path-pin-closed-2026-11-21). Perf item 157 remains tracked as NO-GO.

### 280 — CLOSED (2026-11-17)

280. **[T] Flaky `thread_exit_releases_cached_pins_and_balances` (`tests/b4_r1_pin_cache.rs:599`): the worker's foreign free could land on a fallback-owned base and never insert a cached pin.** (Filed and closed 2026-11-17, check-matrix row `test-r8-fastbin-no-decommit` — features `fastbin internals bench-internals misuse-checks`, i.e. NO `alloc-decommit` and NO `alloc-segment-directory` — instant failure: refs 3 at the worker's report, expected `base_refs + 2` = 4.)

    > **Current state**
    > - **Status:** CLOSED (2026-11-17).
    > - **Mechanism (confirmed part):** the refs oracle requires the worker's free to insert a cached pin. The production foreign-free path inserts only when `cacheable` — `src/registry/heap_core_xthread/routing.rs:113-114`: `let cacheable = pin.owner() != crate::alloc_core::segment_header::OWNER_ID_FALLBACK as usize;` with the insert at `routing.rs:123-129` (`if cacheable { route_pin_cache::cache_insert(...) }`) — so an instant `refs = 3` (= `UNPINNED_REFS(2)` + observation pin only) is mechanically consistent with exactly one cause: the test thread's kept blocks were owned by the FALLBACK heap (`routing.rs:96-101` handles that free synchronously through `FallbackHook` and never touches the pin cache). The fallback route comes from `src/global/tls_heap.rs` `current_for_alloc` → `bind_slow_tagged` (tls_heap.rs:473-482: `Fallback` when `process_exit_in_progress()` OR `!saturation_retry_allowed()` OR `HeapRegistry::claim_lease()` fails, with `finish_bind` mapping a `None` lease to `Fallback` + `record_saturation_verdict()`). A fresh test thread starts with an unsaturated per-thread `SATURATION_GATE` (tls_heap.rs:138-160), so the surviving upstream trigger is a transient `claim_lease` failure in this row's cfg — chunk materialisation OOM pushback in `HeapCore::new` (`src/registry/heap_registry/claim.rs`) or slot-lease timing against preceding test threads' un-recycled slots; the exact trigger stays unproven, which is the bounded-wait's rationale. What IS deterministic after the fix: the bases handed to the oracle are never fallback-owned.
    > - **Fix:** `tests/support/pin_cache_bases.rs::allocate_across_bases_with` now verifies every kept base via `RouteDirectory::global().lookup(base)` and rejects `RoutePin::owner() == OWNER_ID_FALLBACK` (`sefer_alloc::alloc_core::segment_header::OWNER_ID_FALLBACK`, reachable through the `#[doc(hidden)] pub` internals surface). On a fallback-owned base it frees ALL kept + surplus blocks on the owning thread, waits (60 s deadline, 20 ms sleeps, named panic message explaining the fallback route and the no-decommit slot-recycle timing) for the preceding test threads' leases/slots to release, and retries the whole allocation before returning. The retry completes before any caller captures probes/totals (the helper returns first), and every oracle is intact: the pre-exit `base_refs + 2` assert (b4_r1_pin_cache.rs:598-604), the `UNPINNED_REFS` drain loop (550-566), the counters, and the forget-drop mutant coverage (detected post-join at 607-621, far downstream of this setup; retries cannot mask it). Precedent: item 255 — the SAME test flaked in the SAME row via a different pollution path (stale preceding pin in the baseline).
    > - **Evidence:** CI check-matrix row `test-r8-fastbin-no-decommit`, `tests/b4_r1_pin_cache.rs:599` failure (binary 0.09 s, 7 passed / 1 failed); `src/registry/heap_core_xthread/routing.rs:96-129`; `src/global/tls_heap.rs:138-160, 473-482` and `finish_bind`'s `record_saturation_verdict` fallback arm.

### 275 — CLOSED (2026-11-15)

**Status: CLOSED** in this tree's uncommitted change set. All four pins of the `MIN_SENTINEL_COUNT` floor moved together: `scripts/verify-ci-sentinels.mjs` raised 230 → 234 (with a dated bump comment at `scripts/verify-ci-sentinels.mjs:1113–1117`), item 87's card figures in `TRACKED_ci_gate_coverage.md` updated (headline and Next-trigger = 234), and the exact-string receipt literal `scripts/ci/task90-receipt.mjs:27` raised to 234. Proof: `node scripts/verify-ci-sentinels.mjs` → "[verify-ci-sentinels] OK — 234 sentinel(s) checked", exit 0, no WARNING. The pre-closure state (floor stale at 230 vs. live 234, warning-only) is retained as the closed pointer in `TRACKED_ci_gate_coverage.md`.

### 278 — CLOSED (2026-11-15)

**Status: CLOSED** in this tree's uncommitted change set. All live flat `crates/<name>` doc-comment paths in `src/**`, `crates/**`, `tests/**` and `scripts/**` were rewritten to the themed layout (`crates/platform|primitives|containers|verify|bench/…`); `src/concurrent/**` and `crates/containers/sefer-concurrent/**` contained no occurrences, and historical texts (CHANGELOG, quoted past-task narratives in `scripts/verify-commit-prefixes.mjs`, crates.io URLs, self-test fixtures `scripts/ghost_zero_cost.mjs` / `scripts/b4_judges_table.mjs`) were deliberately exempted. Proof: final `rg 'crates/(aligned-vmem|numa-shim|proc-memstat|proc-probe|once-ptr-cell|size-classes|tagged-index-stack|sefer-region|ghost-lint|globalalloc-model|malloc-bench-rs)[/''"'']'` over `src crates tests scripts` returns only the exempted historical lines. The pre-closure census (~55 flat-path lines at HEAD `023214be`) is retained as the closed pointer in `TRACKED_misc.md`.

### 279 — CLOSED (2026-11-15)

**Status: CLOSED** in this tree's uncommitted change set. The `use core::ptr::NonNull;` import at `src/alloc_core/small/alloc_core_small_diag.rs:21` was re-gated to `#[cfg(all(feature = "hardened", feature = "internals"))]` — the only use (`NonNull::new` in the `hardened`-gated method inside the internals impl) requires BOTH. Proof (executor-run; cargo not run here): `cargo check` clean on default, `--no-default-features`, `--features hardened`, `--features "hardened production"`, `--features "production internals"` (clean, 0 warnings), `--features "hardened internals"` (clean, 0 warnings) and `--all-features`; `cargo clippy -D warnings` clean on `--features "hardened medium-classes internals"`. The observed pre-fix warning on base `023214be` is retained as the closed pointer in `TRACKED_misc.md`.

### J13 fuzz adapter false double-free capability — 2026-11-11

**Status: CLOSED, task #111.** Manual smoke workflow43013696396/job130499378696 found an abort for a valid allocation of2561 bytes/alignment8 followed by Dealloc(0). The stack identifies `drive.rs:508`, the driver's intentional second free, not the first valid free at497. The fuzz adapter had unsafely enabled `DoubleFreeOk` despite `AllocCore::dealloc` requiring at-most-once free; debug-only misuse checks correctly abort that violation. Test-only correction `eef21ab201c8a16148a75a5defe0a966f8d0a847` removes the false capability, preserves valid-call allocation/reallocation/content/alignment checks and adds exact-input replay in existing fuzz-build CI. No production allocator or Large measurement-source change. On `639b4ba193b102bfca1c3016f91b3da134a8ae5d`, job130532120647 actually executed the captured input `//8C+wAD/zoA9/8AAIA=` once successfully; overall CI43023190555 completed SUCCESS. This is deterministic regression evidence, not a new random-fuzz campaign. Old-source manual workflow failures remain recorded, not relabelled PASS; the completed960-child study on573cb7c2 is not repeated or rebound. Correctness item264 remains OPEN.

### J13b concurrent-capture fixture — 2026-11-11

**Status: CLOSED, task #111.** Manual smoke43004502130/job130468508544 failed before measurement with `concurrent capture worker config mismatch`: four workers raced first tuple publication while the fixture demanded zero conflicts. `ThpTupleCell` deliberately counts a loser meeting `PUBLISHING`, including equal-tuple races. Fixture-only commit `573cb7c213eb72fe070776efb3a8e44548633ba6` materializes and checks the same configuration before worker startup; all per-worker settings/conflict,64allocation/free and capture/accounting oracles remain. No runtime or measurement-source change. Exact-source CI43008649237 completed SUCCESS; its preparation log records concurrent joined-lifetimes PASS and concurrent child PASS. Corrected smoke43013696396/job130499378480 also passed preparation, the16-child measurement step and artifact upload. The separate fuzz-job failure in that manual workflow is tracked in the main index, not hidden by this fixture closure. Correctness item264 remains OPEN.

### 260 — CLOSED (2026-11-09)

Status: CLOSED on exact source `93f990173e37bdaab7334b58f2876ba6649e24c4`, CI `42693008438` attempt2 SUCCESS; final45SUCCESS/20intendedSKIPPED. The existing declared-runtime predicate is unchanged. A proper prefix is derived from history and the complete verification suffix must execute exact production text/Ir identity, not SKIP. The raw structured evidence, CI excerpt, generated table and CSV are preserved in `docs/perf/J13B_TASK78_ZERO_COST_RECEIPT.md`; no whole-PR runtime identity or speedup is claimed. Eighteen policy assertions and retained semantic/model checks passed. Initial macOS runner-capacity cancellation was retried on the same source and all platform steps passed. Full J13b windows/admission/campaign remain separate obligations.

#### Historical pre-acceptance card (superseded by the closure above)

260. **[T] `ghost-zero-cost` has no mode for a runtime PR that must also add `cfg(kani)` code.** (Filed 2026-10-29, PR #128 / G1-K7; read-only consultations of the rush reviewer and @ox.)

    - **Status:** OPEN — two-phase implementation candidate; exact-source CI acceptance pending. J13b PR #225 now needs this contract because its benchmark-only native/model guards add explicit Miri tokens after an already-declared runtime prefix.
    - **Current-number-or-verdict:** the existing `zeroCostSkip` policy is unchanged. A fully admitted runtime range retains its existing skip; a mixed range derives the newest proper first-parent prefix whose complete `base..R` inputs satisfy that same policy, then requires exact production `.text` and Ir equality for the entire contiguous `R..head` suffix. No caller-picked prefix, HEAD-as-prefix, dirty-tree exemption, tolerance, excluded symbol or inferred whole-PR identity is added. If no prefix qualifies, the original full-range proof remains mandatory. Reports retain the original PR base, derived prefix, admitted-prefix reason/subjects/paths and measured suffix endpoints. Eighteen cargo-free policy assertions cover boundary selection and refusal; native proof execution remains CI-only. Historical motivation: PR #128 could split after reverting its Kani constructor/job coupling; the consultations already recommended precisely this two-phase contract rather than weakening token rejection.
    - **Next trigger:** accept only after CI on the exact source positively executes the admitted-prefix plus nonempty-suffix proof, reports identical production text and zero Ir delta, and passes the retained model/semantic gates. A prefix classification alone is not a proof. Keep this card OPEN until then.
    - **Evidence:** `scripts/ghost_diff.mjs` unchanged predicate; `scripts/ghost_runtime_prefix.mjs`; `scripts/ghost_zero_cost.mjs`; `tests/ghost_runtime_prefix_fixtures.mjs`; J13b judge manifest records the initial full-range failure and the earlier declared-runtime SKIP, not an earlier machine-identity receipt. Historical PR #128 `b09885b6`, item 259 and the consultations above remain motivation, not implementation acceptance.

### 273 — CLOSED (2026-11-09)

273. **[T, filed 2026-11-09, J13b #68] Native witness imposed an unsupported order on separate approximate VmHWM readings.**

    - **Status:** CLOSED on exact `1df76807c0186861f4574f7062186ae6ac4736f6`, CI `42550096032` SUCCESS, after personal source and actual native/model log review; no waiver or deferred fix.
    - **Current-number-or-verdict:** initial `ceb7dd9f` / CI `42545332077` failed `retained_peak >= live_peak`; unchanged-assertion diagnostic `a3db8675` / CI `42547103202` reproduced it with old peak 36446208, start/end RSS 2895872, live peak 19673088 and retained peak 19517440 bytes. The difference is 155648 bytes, while the in-window signal remains more than 8 MiB above end RSS. Kernel `get_mm_hiwater_rss` returns max(stored hiwater, current RSS) without persisting the observed maximum; its RSS inputs use approximate shared per-CPU counter reads, not a full sum. `proc_pid_status(5)` explicitly calls VmHWM/VmRSS inaccurate. Thus the strict inter-read order was an invalid witness contract, not evidence that the whole 16 MiB window peak vanished.
    - **Same-workstream correction:** report the actual approximate OS counter without clamping or an inferred error band. Keep the original 32/16 MiB mapping signals and 16/8 MiB signal gaps; strengthen reset/lifetime rejection to those existing gaps and retain the freed-peak/end-RSS separation. A shared test-only contract gains negative controls for no-op, near-no-op, lifetime/near-lifetime, end-RSS, zero and invalid live signals; a synthetic lower retained/live reading is not an accuracy tolerance. Numeric allocator/performance gates remain unchanged. No per-window runtime admission or campaign verdict is accepted yet.
    - **Verified closure:** five native parser/witness-contract cases and the real native epoch witness passed (zero ignored); actual-source strict Miri positively executed all six parser/model-rejection/negative-source cases with exact flags checked. Semantic selftest 214 cases / 316 mutants / zero failures, linter mutants 10/10, protected range 20 commits / zero red and final PR checks 42 SUCCESS / 23 intended SKIPPED passed. The producer still returns the unmodified approximate OS gauge; this is neither a physical-maximum proof nor full runtime-judge/campaign acceptance.
    - **Evidence:** `tests/j13b_os_probe_native.rs`, `tests/support/j13b_peak_epoch_witness.rs`, `examples/_shared/j13b_os_probe.rs`, [diagnostic CI 42547103202](https://github.com/PHPCraftdream/sefer-alloc/actions/runs/42547103202), job `128934429242`; [proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html), Linux v6.8 `include/linux/mm.h` and `include/linux/percpu_counter.h`. Earlier failures remain failures. No local probe/reset/test/model/workload was executed; these numbers diagnose correctness, not performance.

### 268 — CLOSED (2026-11-08)

268. **Loom invocation continuation and tee pipeline status repaired and verified.**

    > **Current state**
    > - **Status:** CLOSED — exact CI `42444595011` completed SUCCESS on `f7925dc899707281af2d7acf59cc4705503144a4`.
    > - **Mechanism and repair:** a literal backslash-n in the misuse-checks command was replaced by a real shell continuation; both affected tee pipelines explicitly enable pipefail. No test sentinel or gate was removed.
    > - **Evidence:** parent personally inspected job `128621483903`: the actual misuse-checks `loom_actual_two_producers_same_word_two_discoveries_no_loss_no_dup` executed successfully, as did all three THP tuple and both ledger cases. The recorded commands preserve Cargo failure through tee. This closes invocation wiring, not unexecuted real-code model mutants or absent Kani arithmetic in item 265. No models executed locally.

### 270 — CLOSED (2026-11-08)

270. **[T, filed 2026-11-08] Cross/QEMU invalid-class abort test accepted an ELF launch failure as success.**

    > **Current state**
    > - **Status:** CLOSED (2026-11-08) — exact-source native and aarch64/QEMU CI verified.
    > - **Mechanism:** aarch64 job `128553410933` in CI `42422343034` emitted shell ELF syntax errors while `r6_invalid_class_aborts_without_unwind` passed. Direct child re-exec bypassed the configured target runner; any unsuccessful status except 101 counted as abort.
    > - **Repair:** preserve both invalid-class modes, use the configured runner without a shell, require fresh activation in a parent-exclusively reserved directory, the expected platform abort status, and the exact production fatal line. File-backed stderr avoids inherited-pipe EOF dependencies; an owned-child guard and finite observation budget supervise the direct exec transport. Negative controls cover argv, exclusive creation, invalid launch arguments, normal return, missing activation, unrelated diagnostics and an activated parked child with no output streams.
    > - **Limits:** each abort mode currently consumes its full 60-second observation budget; counterfactual subprocess budgets are 10 seconds. No early-completion timing claim or arbitrary process-tree containment is made. OS kill/wait/filesystem calls have no absolute syscall deadline. Failure/unwind cleanup and stderr-size rejection are source-reviewed but lack injected-error regression coverage.
    > - **Evidence:** `tests/r6_sidecar_bitmap.rs`, `tests/r6_sidecar_bitmap/child_process.rs`, `Cross.toml`; failed CI `42422343034` and repeated shell errors in `42426350786`. No local test or child execution was performed.

    > - **Verified closure:** CI [42439762856](https://github.com/PHPCraftdream/sefer-alloc/actions/runs/42439762856) completed SUCCESS on `6c62ff0f53e05c4a0f589010cc4956bf478d524f`. Parent personally read aarch64 job `128607142479`: three feature executions passed the actual abort test and all negative controls; no shell/ELF syntax errors remained. Windows job `128607142537` and macOS job `128607142294` also executed and passed those tests. The first candidate `6adb7772` failed Unix compilation in run `42438004734`; moving the helper declaration to the integration crate root repaired the nonexistent intermediate path without changing the oracle.
    > - **Delivery:** parent preserved and compared all child-worktree changes, retained exact differing snapshots in ignored local preservation artifacts, and removed the delivered cross-abort worktree and task branch. The documented runtime-cost and coverage limitations above remain; closure does not claim they disappeared.

### 269 — CLOSED (2026-11-08)

269. **[T, filed 2026-11-08] Teardown-trim regression observed counters before TLS destruction was guaranteed complete.**

    > **Current state**
    > - **Status:** CLOSED — exact-source CI confirmed the explicit-join repair.
    > - **Mechanism:** CI `42422343034` on `0cb93713` failed `regression_r4_3_teardown_trim` with `segments_released_total` unchanged after eight workers. Discarded scoped handles left only implicit scope completion, which may precede TLS destruction; the observed trim runs in `LeaseReleaseGuard::drop`.
    > - **Fix:** `0a6059c65e2b04df744f353abf61afe00d372bd5` spawns all eight workers before explicitly joining every handle, then reads the counters. Explicit joins include TLS destruction. The original `delta > 0` assertion is unchanged; no retry, sleep, ignore or widened tolerance was added.
    > - **Evidence:** [CI run 42426350786](https://github.com/PHPCraftdream/sefer-alloc/actions/runs/42426350786) completed successfully on that exact SHA. The aarch64 job `128565405614` log contains two actual successful executions of `teardown_trim_releases_retained_large_cache_spans`; zero-test feature rows are not counted. Windows/macOS and native test jobs also succeeded, as did both final core TreeBorrows and fastbin Miri jobs. The independent cross/QEMU abort-oracle defect is not closed by this result.
    > - **Scope:** test observation only; no allocator behavior or default changed. No local test execution was performed.

### 261 — CLOSED (2026-10-29)

261. **[T] Squash-merging PR #128 turned `main` red: the squash body repeated every commit's `Invariant-Check:` trailers, and the evidence rows re-verified on the branch kept `source_sha` values that the squash left off `main`.** (Filed and closed 2026-10-29, main CI run `40921322531` on landing `9fd4c9fb`: `ghost-guard` — "duplicate Invariant-Check for depot/owner-only-access" and 25 more; `evidence-registry` strict — `source-scope-git` / `identity-unpublished` for R-Ph3a-native (`6796c78f`) and R-Ph3b, R4a-01/02/05, R4b-13/14, R4c-02/03/09 (`29bbc749`).)

    > **Current state**
    > - **Status:** CLOSED (2026-10-29, by landing PR #133 as a merge commit).
    > - **Mechanism:** `gh pr merge --squash` with the default body concatenates all commit messages, so each rule's trailer appears once per commit that carried it; `scripts/verify-invariant-trailers.mjs` rejects duplicates in one commit. The squash also replaces the branch commits with one new commit, so a registry row whose `source_sha` names a branch commit is no longer an ancestor of `HEAD`. Earlier perf PRs (#105, #125, #126) landed as merge commits, which keep both properties.
    > - **Fix:** PR #133 (the K7 Kani follow-up, whose branch contains every original K7 commit) lands as a merge commit: `6796c78f` and `29bbc749` become ancestors of `main`, and the trailer linter (`--no-merges`) checks the original commits, each valid on its own. `9fd4c9fb`'s red run stays in history; `main` history is not rewritten.
    > - **Rule going forward:** a PR whose commits carry `Invariant-Check:` trailers or whose evidence rows cite its own commits lands with `gh pr merge --merge`, never `--squash`.

### 259 — CLOSED (2026-10-29)

259. **[T] `ghost-zero-cost` used the stale `pull_request.base.sha`: once the base branch moved, the declared-runtime exception was refused and the proof compared the wrong trees.** (Filed and closed 2026-10-29, PR #128 run `40850432408`, job `ghost-zero-cost`: `checkout 6cdd4c3b… is neither the classified head ecb5dce4… nor its merge onto 10635968…`.)

    > **Current state**
    > - **Status:** CLOSED (2026-10-29, same commit as the fix).
    > - **Mechanism:** GitHub does not refresh `pull_request.base.sha` (= `baseRefOid`) when the base branch moves, not even on a later push to the PR (#128 kept `10635968` after #129 landed `23ee50a4`), while `actions/checkout` checks out `refs/pull/N/merge`, whose first parent is the current base tip. `endpointsMismatch` required that first parent to equal the recorded base, so the exception failed closed, and the proof then built `10635968` against a merge tree that already held #129.
    > - **Fix:** `resolveBase` (`scripts/ghost_diff.mjs`) takes the merge ref's first parent as the base when the second parent is the PR head and the recorded base reaches it (`git merge-base --is-ancestor`); a checkout that is the head keeps the recorded base; anything else is red before any classification or build. `scripts/ghost_zero_cost.mjs` resolves the endpoints first and uses one base for the subjects (`base..head`), the changed lines (`base..checkout`) and the proof; the dirty-checkout refusal moved into `zeroCostSkip`. Self-tests: 9 endpoint cases (moved base, unreachable base, swapped parents, wrong second parent, octopus, single parent, head that is itself a merge) and 3 dirty cases; six mutants of `resolveBase` / the dirty check turn them red. A local merge of PR #128's head onto `23ee50a4` classifies as SKIP with the new script and reproduces the CI refusal with the old one.

### 258 — CLOSED (2026-10-28)

258. **[T] Flaky `macos_snapshot_reports_the_documented_counters` (`crates/proc-memstat/tests/platform_contract.rs`): macOS `peak_rss` could read below `rss`.** (Filed and closed 2026-10-28, PR #122 CI, job `proc-memstat gates (macos-latest)`: `peak_rss (1982464) must be >= live rss (1998848)`.)

    > **Current state**
    > - **Status:** CLOSED (2026-10-28, same commit as the fix).
    > - **Mechanism:** XNU's `MACH_TASK_BASIC_INFO` fills `resident_size` from the `phys_mem` ledger balance and `resident_size_max` from its lifetime max (`osfmk/kern/task.c`); the balance changes on every credit, the lifetime max only in `ledger_entry_check_new_balance` (`osfmk/kern/ledger.c`), which runs later. A read in that window returns max < balance.
    > - **Fix:** the backend reports `peak_rss = max(resident_size_max, resident_size)` (`crates/proc-memstat/src/lib.rs`); docs, README matrix and the crate CHANGELOG say so. The existing assertion `peak_rss >= rss` is the oracle that failed before the fix.

### 257 — CLOSED (2026-10-28)

257. **[T] License CI covered only the root Cargo workspace: `fuzz/` and the 14 compile_fail fixtures (each its own workspace and Cargo.lock) and the third-party GitHub Actions were never license-checked.** (Filed and closed 2026-10-28, owner question "do we check third-party licenses in CI".)

    > **Current state**
    > - **Status:** CLOSED (2026-10-28, same commit as the fix).
    > - **Mechanism:** the `licenses` job ran `cargo deny check` once, against the root manifest, so the resolved graphs of `fuzz/Cargo.lock` and the fixture locks were invisible to it, and no check read `uses:`. Running cargo-deny on `fuzz/` found a real unreviewed license: `libfuzzer-sys` is `(MIT OR Apache-2.0) AND NCSA`, and NCSA was not allowed. The fixtures failed only as `unlicensed` (our own `publish = false` crates without a license field).
    > - **Fix:** the job runs cargo-deny once per tracked Cargo.lock (`scripts/license-check-workspaces.mjs --list`); `--check` (every run) fails on a `[workspace]` manifest without a tracked lock, an action not in its reviewed `ACTIONS` list, an action license `deny.toml` does not allow, and a stale list entry; `deny.toml` allows NCSA for `libfuzzer-sys` only (fuzz harness, never distributed) and ignores our own unpublished crates (`[licenses.private]`); the fingerprint hashes every tracked lock and both scripts. Selftests cover each check and its mutant (workspace without lock, unknown action, disallowed license, stale entry, AND/OR semantics; fingerprint: second-workspace change, new and moved workspace).
    > - **Not covered:** tools the CI installs and runs but does not distribute (cargo-deny, cargo-hack, valgrind and others); code copied by hand from other projects (review only — a search found none besides the attributed Contributor Covenant text in `CODE_OF_CONDUCT.md`).

### 255 — CLOSED (2026-10-25)

255. **[T] Flaky `thread_exit_releases_cached_pins_and_balances` (`tests/b4_r1_pin_cache.rs`): the refs baseline could include a preceding test's cached pin.** (Filed and closed 2026-10-25, PR #97 CI, check-matrix row `test-r8-fastbin-no-decommit`: `left: 4, right: 5`.)

    > **Current state**
    > - **Status:** CLOSED (2026-10-25, same commit as the fix).
    > - **Mechanism:** the baseline `refs` was read right after taking the probes. An Entry with no foreign pins has `refs == 2` (owner registration + probe; cf. `tests/con01_exit_stranded_lock.rs:132`). The failing run read 3: a preceding test's thread still held a cached pin for a recycled segment — its TLS `Drop` runs after its `SerialGuard` is released — and released it before the worker's report (owner 1 + probe 1 + worker cache 1 + observation 1 = 4, against an expected 3 + 2).
    > - **Fix:** the test waits (60 s bound, named panic) until each probe reads exactly `UNPINNED_REFS = 2` and uses that as the baseline. The exact oracles are unchanged; the forget-drop mutant still fails the post-join wait.

### 249 — CLOSED (2026-10-20)

249. **[T] B4-MT heap-route-pin-cache (`src/registry/heap_core_xthread/heap_route_pin_cache.rs`) has NO loom model: the X-pin GO rests its model coverage on the TLS pin-cache path only.** (Filed 2026-10-20, B4-MT final phase, `docs/perf/B4_MT_PIN_NOTOWN.md` §5/§8.)

    > **Current state**
    > - **Status:** CLOSED (2026-10-20, mt-xp4 NO-GO) — the gap's subject was removed: the heap-route pin cache (`heap_route_pin_cache.rs`, `tests/b4_xp_heap_pin_cache.rs`) was DELETED with the X-pin rollback to `2730d02a` (second review forbade the lazy-Box storage; the decisive mt-xp4 measurement showed the existing R1 TLS cache suffices: hit_frac 0.9992–0.9998 at T=2/4, miss losses max 0.0104% Ir/op — ОЦЕНКА from the measured miss frequency × the measured 830 Ir miss price). The remaining TLS pin-cache path keeps its loom model (`tests/loom_b4_r1_pin_cache.rs`). The worktree tree contains no `heap_route_pin_cache.rs` / `tests/b4_xp_heap_pin_cache.rs` (any git-index residue of the deleted stubs disappears with the orchestrator's commit). Narrative note: the closed mt-xp4 measurement's hit-rate (0.9992–0.9998) is an argument that MISS LOSSES of the existing TLS cache are negligible, not that "a cache is unneeded" — the X-pin NO-GO's primary ground is the benefit ceiling (foreign-free share per step × 14–16 Ir = 0.16–0.33% Ir/op, ОЦЕНКА ≪ the mt-bench +2% adoption threshold; see `docs/perf/B4_MT_PIN_NOTOWN.md` §11).
    > - **Evidence:** `docs/perf/B4_MT_PIN_NOTOWN.md` §11; `docs/perf/_raw_b4_mt_xp4_tls.log`.

### 233 — CLOSED (2026-10-16)

233. **[T] Stale `hardened` doc comment in `Cargo.toml`: nonexistent `reclaim_offset`, nonexistent README section, `RemoteFreeRing`.** (Filed 2026-10-15, round-6 src review; being fixed this round.)

    > **Current state**
    > - **Status:** CLOSED — R6-T36, commit `e4e46bf6`.
    > - **Current:** Cargo’s hardened feature comment now describes the sidecar protocol, removes references to nonexistent `reclaim_offset`/`RemoteFreeRing`, corrects the cross-thread coverage limitation, and links to the actual README feature-matrix row.
    > - **Next trigger:** None; reopen if the Cargo.toml hardened description drifts from the code or README.
    > - **Evidence:** `Cargo.toml` hardened feature comment; commit `e4e46bf6`; source report R6-SEC-8. Comment-only docs fix; no runtime test applies.

### 232 — CLOSED (2026-10-16)

232. **[T] `SECURITY.md` contradicts the code: double-free described as a "well-defined error", panics declared out of scope, no status for `internals`/`bench-internals`/`experimental`/`batch-api`/`exact-object-proto`.** (Filed 2026-10-15, round-6 src review; being fixed this round.)

    > **Current state**
    > - **Status:** CLOSED — R6-T36, commit `e4e46bf6`.
    > - **Current:** `SECURITY.md` removes the incorrect claim that double-free is necessarily a well-defined error, brings unwind from `GlobalAlloc` into scope, and records feature status. This reflects an explicitly accepted prototype-feature risk position, not a guarantee of production-grade security for prototypes.
    > - **Next trigger:** None for the documented scope; reopen if SECURITY.md again misstates the unsafe-API contract or GlobalAlloc unwind scope.
    > - **Evidence:** `SECURITY.md`; commit `e4e46bf6`; source report R6-SEC-7. Documentation-only; no runtime test applies.

### 223 — CLOSED (2026-10-16)

223. **[T] Tier-1 `#![allow(unsafe_code)]` in `src/global/tls_heap.rs` although there is no `unsafe` without `bench-internals` (+R6-CQ-25).** (Filed 2026-10-15, round-6 src review.)

    > **Current state**
    > - **Status:** CLOSED — R6-T37 (`4d12e199`): `tls_heap.rs` is no longer a tier-1 unsafe module.
    > - **Current:** file-level allow removed; the sole unsafe test hook is item-scoped tier 2 (inventory refresh `faabe66b`).
    > - **Next trigger:** None for the tls-heap allow; re-open if an unscoped module-level `allow(unsafe_code)` returns.
    > - **Evidence:** `docs/agent_reviews_round6/api_security_review.md` R6-SEC-9 (+`code_quality_review.md` R6-CQ-25); task R6-T37.

### 220 — CLOSED (2026-10-16)

220. **[T] `Shard::remove` releases a `Block` via `System.dealloc` under the shard lock, bypassing the `Surplus` pattern.** (Filed 2026-10-15, round-6 src review.)

    > **Current state**
    > - **Status:** CLOSED — R6-T25; merged PR #37 (`4d8e059c`).
    > - **Current:** route-directory removal defers displaced System block release until after the shard guard is dropped (the `Surplus` pattern).
    > - **Next trigger:** None; reopen if `Shard::remove` performs System release under its shard lock.
    > - **Evidence:** `src/registry/segment_route/directory.rs`; `tests/con01_exit_stranded_lock.rs`; PR #37 `4d8e059c`. Test not run in this audit.

### 219 — CLOSED (2026-10-16)

219. **[T] A claimant hitting a `MAINTENANCE` slot loses the candidate; bump precedes scan → permanent heap-count growth.** (Filed 2026-10-15, round-6 src review.)

    > **Current state**
    > - **Status:** CLOSED — R6-T24; merged PR #41 (`1a3fe7d1`).
    > - **Current:** when a candidate hits `MAINTENANCE`, it is republished/retried boundedly instead of losing the slot and bumping a new heap.
    > - **Next trigger:** None; reopen if this path can again mint replacement heaps while an initialized candidate becomes available.
    > - **Evidence:** `tests/registry_claim_maintenance_candidate.rs`; `tests/loom_r19_registry_free_set.rs`; PR #41 `1a3fe7d1`. Tests not run in this audit.

### 218 — CLOSED (2026-10-16)

218. **[T] `unsafe impl Sync for HeapSlot` moves a `!Send` `HeapCore` across threads without a semantic-`Send` argument.** (Filed 2026-10-15, round-6 src review.)

    > **Current state**
    > - **Status:** CLOSED — merged in PR #54 (`166e3ab1`); landing commit `894cdc17` green on main CI (run 38848117681).
    > - **Current:** the `Sync` impl makes `&HeapSlot` reachable from other threads and thereby transfers the `HeapCore` it contains across threads, but no SAFETY argument establishes that `HeapCore`'s state is actually safe to observe/mutate cross-thread (a semantic-`Send` claim), only that the cell is atomic.
    > - **Round 6 fix (2026-10-16, r6-u28, rev. 2):** `heap_slot.rs` gains a compile-time audit that DESTRUCTURES `&HeapCore` with no `..`, mirroring each field's `#[cfg]` gate: non-excluded fields get `assert_send`; `core: AllocCore` and `tcache: Tcache` are bound to `_` with their no-thread-affine-resource justification (NUMA cache is a plain claim-invalidated value, R11-5). Counterfactual: a NEWLY added `Rc<()>`/`Cell`-typed field fails the build with E0027 ("pattern does not mention field") — the author must add an assert or extend the exclusion list; retyping an existing asserted field to a non-Send type fails E0277. (A first revision that asserted a hand-written field LIST missed the addition case — caught in review.) `HeapCore`'s doc checklist describes the E0027 mechanism. The audit lives in `src/`, so no runtime test is required; closure evidence is any green build of the landing commit.
    > - **Next trigger:** first green CI run of the landing commit; then move to RESOLVED.md.
    > - **Evidence:** `docs/agent_reviews_round6/memory_safety_review.md` R6-MS-5; task R6-T52.
    > - **Round-6 wave (2026-10-16): merged in PR #54 (`166e3ab1`); closure still awaits the green landing-CI receipt the card requires.

### 217 — CLOSED (2026-10-16)

217. **[T] The foreign `realloc` branch checks capacity against the reservation, not the committed range.** (Filed 2026-10-15, round-6 src review.)

    > **Current state**
    > - **Status:** CLOSED — merged in PR #54 (`166e3ab1`); landing commit `894cdc17` green on main CI (run 38848117681).
    > - **Current:** the foreign path of `HeapCore::realloc` validates `new_size` against the reservation length, so a size that fits the reservation but exceeds the committed range passes the check and the copy can read/write past the committed prefix.
    > - **Round 6 fix (2026-10-16, r6-u28, rev. 2):** the defence lives in the foreign leg of `HeapCore::realloc` (`free/realloc.rs`), right after the unchanged `RoutePin::contains_payload` capacity check: Large routes are bounded by the segment's CURRENT committed frontier read from the live header at the descriptor root (`span_usable_at(route.root())` via a minimal new `RoutePin::root()` accessor) — the same quantity `AllocCore::try_grow_large_reserved_capacity` advances, so an owner-grown block still reallocs legitimately; Small/Primordial addresses below `small_meta_end()`/`primordial_meta_end()` are rejected. Registration descriptors and `lookup` geometry are UNCHANGED — an earlier immutable registration-time bound was rejected in review: it false-OOMs foreign reallocs of owner-grown blocks and shifts route lookup for every consumer. The code comment justifies the header read: same caller-contract trust as the copy itself (live block ⇒ live segment ⇒ mapped header); `span_usable`'s only writers are init, the block's own OPT-G grow (happens-before the pointer handoff), and post-free large-cache reuse. Tests `tests/r6_t50_foreign_realloc_committed_span.rs` (5): forged 2 MiB layout on a ~1 MiB reserved-capacity Large → null (pre-fix: Windows access violation; eager-commit backends: garbage non-null); a Small segment's metadata address → rejected; owner grows Large 1→2 MiB IN PLACE, foreign realloc with the true grown layout → non-null with data preserved (red under any registration-time immutable bound — the rejected design's counterfactual); two positive controls.
    > - **CI:** runs in the Windows `large-reserved-capacity` cargo-test step (ci.yml:2332) and the check-matrix `test-r8-large-geometry-policies` row.
    > - **Next trigger:** first green CI run of the landing commit; then move to RESOLVED.md with the test name as evidence.
    > - **Evidence:** `docs/agent_reviews_round6/memory_safety_review.md` R6-MS-3; task R6-T50.
    > - **Round-6 wave (2026-10-16): merged in PR #54 (`166e3ab1`); closure still awaits the green landing-CI receipt the card requires.

### 216 — CLOSED (2026-10-16)

216. **[T] `canonical_block_of`/`Node::deref` do `ptr::add` with an offset derived from a foreign address before any `off < span` check → formal UB before reject under `exact-span-large`/biased Large.** (Filed 2026-10-15, round-6 src review.)

    > **Current state**
    > - **Status:** CLOSED — R6-T22; merged PR #35 (`27b18893`).
    > - **Current:** caller offsets are bounded against live span/segment geometry before `Node::deref` forms the pointer.
    > - **Next trigger:** None; reopen if a caller-derived offset reaches `ptr::add` before the relevant bounds check.
    > - **Evidence:** `tests/regression_r6_t22_foreign_window_key_miri.rs`; wired in `scripts/miri-matrix.mjs` (`exact-span-large`, internals). Miri execution receipt not claimed in this audit.

### 214 — CLOSED (2026-10-16)

214. **[T] Biased Large without `numa-aware` does not retry the reservation after draining the pool.** (Filed 2026-10-15, round-6 src review.)

    > **Current state**
    > - **Status:** CLOSED — R6-T34; merged PR #39 (`98dd37ef`).
    > - **Current:** non-NUMA biased Large allocation drains the pool and retries the reservation after the first failure.
    > - **Next trigger:** None; reopen if the non-NUMA branch again omits the drain/retry.
    > - **Evidence:** `tests/r6_t34_biased_large_pool_drain_retry.rs`; PR #39 `98dd37ef`. Test not run in this audit.

### 212 — CLOSED (2026-10-16)

212. **[T] Small-segment pool decay fires only inside `reserve_small_segment_impl`: an idle-but-busy heap never drains, contrary to the doc's "drain to zero when truly idle".** (Filed 2026-10-15, round-6 src review.)

    > **Current state**
    > - **Status:** CLOSED — R6-T31; merged PR #48 (`2ffaa7ba`).
    > - **Current:** small-pool decay fires on Large cold-allocation edges; it is not a timed idle worker.
    > - **Next trigger:** None for the missed cold-edge decay; revisit only if the documented pool retention guarantee is contradicted.
    > - **Evidence:** `tests/r6_t31_small_pool_idle_decay.rs`; gate `docs/perf/R6_T31_T32_POOL_DECAY_DIRECTORY_REBUILD_GATE.md`. Test not run in this audit.

### 211 — CLOSED (2026-10-16)

211. **[T] Unchecked rounding of `usable` after `checked_add`; promotion calls `alloc_large` before `Layout` validation; debug overflow panic possible out of `GlobalAlloc::realloc`.** (Filed 2026-10-15, round-6 src review.)

    > **Current state**
    > - **Status:** CLOSED — R6-T30; merged PR #39 (`98dd37ef`).
    > - **Current:** Large rounding and alignment are checked; promotion validates layout before allocation.
    > - **Next trigger:** None; reopen if invalid/overflowing size arithmetic can panic or promotion precedes layout validation.
    > - **Evidence:** `tests/r6_t30_alloc_large_overflow_null.rs`; PR #39 `98dd37ef`. Test not run in this audit.

### 206 — `alloc_batch`/`dealloc_batch` bypassed `ExactNarrow`: CLOSED (2026-10-15)

- **Status:** CLOSED by R6-T09, PR #34 (`8f29562d`).
- **Current verdict:** narrow batch allocations route through `ExactNarrow::alloc`; each non-null narrow deallocation tries `ExactNarrow::try_dealloc` before heap routing.
- **Next trigger:** none; reopen if batch routing bypasses `ExactNarrow`.
- **Evidence:** `tests/r6_t09_batch_exact_narrow.rs` (descriptor registration/retirement, stable `foreign_or_unroutable_frees`); CI feature row `exact-object-proto batch-api internals bench-internals` in `.github/workflows/ci.yml`. Not run in this audit.

### 207 — Constructor OOM starved initialized FREE heaps via `reuse_hint`: CLOSED (2026-10-15)

- **Status:** CLOSED by R6-T03, PR #41, merge `1a3fe7d1` (implementation `4d12e199`).
- **Current verdict:** constructor-OOM candidates return to the FREE bitmap, not `reuse_hint`; the claim path retries recovery. The witness protects reachability of initialized heaps.
- **Next trigger:** none; reopen if a failed constructor can monopolize the hint or initialized FREE heaps become unreachable.
- **Evidence:** `tests/registry_claim_ctor_oom_recovery.rs`; `tests/loom_r19_registry_free_set.rs::ctor_oom_bitmap_slot_does_not_starve_initialised_recovery`; CI sentinel in `.github/workflows/ci.yml`. Not run in this audit.

### 208 — Process-exit lock refusal failed to escape to System: CLOSED (2026-10-15)

- **Status:** CLOSED by R6-T04, PR #37, merge `4d8e059c`; cold-null follow-up `dbf46c39`.
- **Current verdict:** process-exit allocation/reallocation null paths escape to `System`; the CON-01 stranded-lock subprocess witness covers refusal/escape behavior.
- **Next trigger:** none; reopen if an exit-time refusal returns null rather than escaping.
- **Evidence:** `tests/con01_exit_stranded_lock.rs`; `.github/workflows/ci.yml` CON-01 row; `src/global/sefer_alloc/global_alloc.rs` and `src/registry/segment_route/directory.rs`. Not run in this audit.

### 213 — own-thread free parked a `BlockKind::Unknown` block in the magazine: CLOSED (2026-10-16)

- **Status:** CLOSED by R6-T33 — `small_free_guard` returns `RejectNoOp` for `BlockKind::Unknown`, the same no-op the substrate free applies.
- **Current verdict:** a corrupted kind byte no longer reaches the M2 oracles or the magazine.
- **Next trigger:** none.
- **Evidence:** `tests/r6_t33_t05_own_free_kind_and_class.rs` (`corrupted_kind_byte_own_free_is_a_noop_not_a_magazine_push`); `docs/agent_reviews_round6/correctness_review.md` R6-CR-7; PR #57.

### 210 — free-list links raw and unchecked outside `hardened`: CLOSED (2026-10-16)

- **Status:** CLOSED by R6-T06 — non-hardened pops validate every continuation once per link: below the segment base, inside metadata, at/past `bump`, at/after `SEGMENT` (the former `as u32` truncation) or not `MIN_BLOCK`-aligned → `fatal`. Class-stride divisibility of a link stays hardened-only (`valid_free_node`): in the default build it cost ~10 Ir per link on the iai A/B gate of PR #57.
- **Current verdict:** a poisoned `next` aborts instead of issuing an out-of-segment address. Safe-linking and the in-segment forgery residual are item 247.
- **Next trigger:** none here; see item 247.
- **Evidence:** `tests/r6_t06_freelist_continuation_bounds.rs`; `docs/agent_reviews_round6/api_security_review.md` R6-SEC-3; PR #57.

### 209 — own-thread small free trusted the caller's `Layout` class: CLOSED (2026-10-16)

- **Status:** CLOSED by R6-T05 — the default build rejects (no-op) an own-thread free whose offset is not a multiple of the supplied class stride (`SizeClasses::divides`); `hardened` additionally checks the owner class map, so an aligned wrong-class start is rejected only there. Owner decision after the PR #57 iai A/B gate: the exact class-map check costs ~33 Ir per free and stays hardened-only.
- **Current verdict:** interior/misaligned frees are no-ops in every build; aligned wrong-class frees pass in the default build (item 247, README "Honest limitations").
- **Next trigger:** none here; see item 247.
- **Evidence:** `tests/r6_t33_t05_own_free_kind_and_class.rs`; `docs/agent_reviews_round6/api_security_review.md` R6-SEC-1; PR #57.
- **Correction (2026-12-24, task #631):** "interior/misaligned frees are no-ops in every build" no longer holds. Since the checks moved behind `misuse-checks`, a release build without it rejects only an offset that is not 16-byte aligned; other wrong pointers and layouts are undefined behaviour there.

### 225 — undocumented public tail of the crate-root `AllocCore` (`segment_bases`, ungated static `dbg_*` accessors): CLOSED (2026-10-16)

- **Status:** CLOSED by R6-T38 — without `internals`, `AllocCore::segment_bases` is `pub(crate)` (a cfg-split keeps the same name public in an `internals` build, so existing tests are unchanged); the four stats()-backing accessors are `pub(crate)` with internals-gated `dbg_*` test aliases (`dbg_foreign_or_unroutable_frees`, `dbg_segments_reserved_total`, `dbg_segments_released_total`, `dbg_decommit_count`); the exhaustive gating scanner's stats() ALLOWLIST exceptions were retired. `tests/regression_r6_t38_public_tail_private.rs` pins the E0624 privacy error for `segment_bases` in a build without `internals`.
- **Current verdict:** the crate-root `AllocCore` no longer exposes these internals outside `internals`.
- **Next trigger:** none; re-open if a new ungated public accessor appears on the crate-root `AllocCore`.
- **Evidence:** `docs/agent_reviews_round6/api_security_review.md` R6-SEC-15 (+`code_quality_review.md` R6-CQ-26); task R6-T38.

### 224 — safe global-state mutators with non-`dbg` names outside the scanner inventory (`RouteDirectory::register`, `HeapLease::core`): CLOSED (2026-10-16)

- **Status:** CLOSED by R6-T38 — `RouteDirectory::register` exists only in an `internals` build, as a test forwarder to the crate-only `register_route` that production uses (directory.rs, route_slots.rs); `scripts/verify-dbg-hook-safety.mjs` now inventories crate-public fns with raw-pointer parameters regardless of name and lists `register` as a reviewed mutator. The surviving `HeapLease::core` seam stays documented in the `dbg_claim_lease` SAFE_MUTATORS entry because it has production callers (`src/global/tls_heap.rs`).
- **Current verdict:** without `internals` the whole `registry` module is crate-private, so `register` was never reachable from a production build; the `mem::forget` scenario is expressible only in an `internals` build, where `register` is now a reviewed, inventoried test surface. The lease-forget residual (R6-SEC-4 class) is likewise limited to `internals` builds.
- **Next trigger:** none; re-open if a new safe raw-pointer seam escapes the signature rule.
- **Evidence:** `docs/agent_reviews_round6/api_security_review.md` R6-SEC-10; task R6-T38.

### 107 — strict-Clippy coverage of `numa-aware internals`: CLOSED (2026-10-13)

- **Status:** CLOSED by direct CI evidence. The generated row `clippy-numa-aware-internals` (`scripts/check-matrix.mjs`) and the workflow step `clippy (--features "numa-aware internals")` (`.github/workflows/ci.yml` job `clippy`, `cargo clippy --lib --features "numa-aware internals" -- -D warnings`, ci.yml:1375; commits `091ca50c`, `0895712a`) ran green in run `38347654258` (main, `c197c70c`, job `clippy` success) and run `38328098911` (workflow_dispatch, `fix/weekly-ci-reds`).
- **Current verdict:** the originally-red `numa-aware internals` strict-Clippy combination is now a persistent per-PR CI gate, not a one-off local receipt. History: filed 2026-08-24 (task #1309) against six clippy errors at `00f9119`.
- **Next trigger:** none. A future regression would surface as the `clippy` job turning red; the card subject no longer exists.

### 188 — ordering pin does not bind production ClassLeaves publication: CLOSED (2026-10-13)

- **Status:** CLOSED by direct CI evidence. `tests/r11_ph5b_c5_sidecar_ordering_pinned` pins the exact atomic-operation/ordering inventory of the production ClassLeaves, and `class_leaves_publication_miri` runs the real ClassLeaves under strict-provenance Miri (`19536b19`, wired `491df5cd`). The CI step (`miri (core)` job, ci.yml:3028) ran green in run `38347654258` (main, `c197c70c`) and run `38328098911`. The previously un-run third mutant (constructor replaced by `from_initialized`) remains author-reported only, noted as a receipt limitation, not a gap in the landed pin.
- **Current verdict:** the card Next trigger — bind production source orderings and reject a production-only ordering mutant, separately from copied-model controls — was satisfied locally (Release->Relaxed and Acquire->Relaxed mutants turned the pin red and Miri reported the data race, `19536b19`) and the remote CI confirmation the card awaited has now arrived.
- **Next trigger:** none. A pin/oracle regression would surface as the `miri (core)` job turning red.

### 184 — Src review R17-API-01: CLOSED (2026-10-09)

- **Status:** CLOSED by the NUMA-only `SegmentMeta` import-gate repair.
- **Current verdict:** the import is enabled for either `alloc-xthread` or
  `numa-aware`; standalone NUMA builds resolve both slow-path uses without
  changing feature composition or production defaults.
- **Evidence:** both `cargo check --lib --no-default-features --features
  numa-aware` and the `numa-aware internals` variant passed in the worktree and
  main; strict NUMA-internals Clippy passed in both. Narrowing the import gate
  back to `alloc-xthread` reproduced E0433 at `SegmentMeta::new`; restoring it
  returned both checks to green. No runtime test applies to this name-resolution
  defect.
- **Next trigger:** none for NUMA-only `SegmentMeta` visibility.

### 183 — Src review R17-API-06(c): CLOSED (2026-10-09)

- **Status:** CLOSED by the bounded fallback spin-counter helper.
- **Current verdict:** both fallback init-state waiting and lock acquisition use
  the same helper, which increments only while below 64 and then leaves the
  `u32` counter unchanged while selecting scheduler yield. No wrapping or
  saturating overflow path is required.
- **Evidence:** `fallback_lock_preserves_tight_spin_boundary` and
  `fallback_lock_max_counter_yields_without_overflow` passed in debug/release.
  Replacing the helper with `*spins += 1; *spins <= LOCK_TIGHT_SPINS` made the
  max-counter test fail with `attempt to add with overflow`; the restored tests
  passed. Rustfmt, Clippy, and `verify-dbg-hook-safety.mjs` passed.
- **Next trigger:** none for the fallback wait-counter overflow.

### 182 — Src review R17-LOG-02: CLOSED (2026-10-09)

- **Status:** CLOSED by the R18 cache-hit counter correction.
- **Current verdict:** the `alloc-stats`-gated `large_cache_hits` increment now
  follows successful route registration and `finish_large_reuse`. A failed
  cached-reservation registration releases that reservation and takes the slow
  path without incrementing the served-hit counter; a later true cache hit
  still counts once.
- **Evidence:** `cache_registration_refusal_is_not_a_served_hit` passed in
  debug and release. Moving the existing increment back before registration
  made the refusal assertion fail (`left: 1`, expected `right: 0`). The source
  mutation was restored and the positive test passed again. No production
  default counter or speedup claim is involved.
- **Next trigger:** none for failed-registration hit accounting.

### 181 — Src review R17-CQ-02: CLOSED (2026-10-09)

- **Status:** CLOSED by the R18 unconditional bump/high-water guard.
- **Current verdict:** `HeapCore::small_free_guard` now rejects `off >= bump`
  without an `alloc-decommit` gate, matching the substrate guard. The non-decommit
  `fastbin` configuration therefore rejects a never-carved offset before it can
  enter the magazine.
- **Evidence:** both tests in `regression_magazine_free_bounds.rs` passed in
  debug and release under `fastbin internals` and `production internals`.
  Restoring the old `alloc-decommit` gate made the uncarved free enter the
  magazine (`left: 1`, expected `right: 0`); Windows then terminated the test
  process with `0xc0000409` while unwinding the failed defense-in-depth oracle.
  Restored positive runs passed.
- **Next trigger:** none for the unsupported uncarved-offset guard.

### 180 — Src review R17-SEC-01: CLOSED (2026-10-09)

- **Status:** CLOSED by the R18 kind-specific payload lower-bound guard.
- **Current verdict:** `small_free_guard` rejects offsets below
  `primordial_meta_end()` or `small_meta_end()` before magazine bitmap access.
  This is defense-in-depth after misuse of the unsafe deallocation contract,
  not a valid-caller soundness claim.
- **Evidence:** `magazine_free_rejects_metadata_and_uncarved_offsets` and
  `small_magazine_free_rejects_metadata_and_uncarved_offsets` passed in debug
  and release under both `fastbin internals` and `production internals`.
  Removing the lower-bound guard made the metadata free enter the magazine
  (`left: 1`, expected `right: 0`); the exact assertion was observed before
  Windows process exit `0xc0000409` during unwind. Changing `<` to `<=` rejected
  the valid first payload block (`left: 0`, expected `right: 1`); that exact
  boundary assertion was observed before the same unwind exit. The restored
  tests passed.
- **Next trigger:** none for this lower-bound guard.

### 179 — Src review R17-UNS-05: CLOSED (2026-10-09)

- **Status:** CLOSED by the R18 hardened generation-table cutover.
- **Current verdict:** the write-only hardened generation-table API and its
  issue-time bump callsites are removed. The only integer-to-pointer
  reconstruction cited by R17-UNS-05 was part of that removed generation bump;
  the batch refill no longer reconstructs a pointer from its address.
- **Evidence:** the generation-table module, layout accessors, initializers,
  writers, and table-only tests are deleted. Source/tests/README/DURABILITY
  searches found no `gen_at`, `bump_gen`, or generation-table symbols;
  `cargo test --test no_stale_doc_references --features "production internals"`
  passed (31 tests). No RSS/Ir result is claimed.
- **Next trigger:** none for the removed batch provenance path.

### 178 — Src review R17-SEC-02: CLOSED (2026-10-09)

- **Status:** CLOSED by R18's hardened freelist-state validation.
- **Current verdict:** hardened scalar and batch drains validate the head and
  each continuation's in-segment offset, payload geometry, class alignment,
  bump frontier, free bitmap, and magazine residency before mutation; direct
  self-cycles and batch cycles reject. The non-hardened hot path remains
  unchanged; this addresses corruption containment after invalid allocator
  access, not a safe-caller exploit.
- **Evidence:** `regression_freelist_next_validation` passed 6/6 in debug and
  release; `regression_batch_freelist_drain` passed 3/3 hardened and 4/4
  production; `no_stale_doc_references` passed 31/31. Removing continuation
  free-state validation made both scalar and one-slot batch tests fail (batch
  drained 1 instead of 0). Replacing out-of-segment continuation handling made
  the scalar test fail and caused the batch path to fail earlier with checked
  subtraction overflow in the batch commit's raw `next`-to-offset conversion,
  before dereferencing the forged address. Removing the direct self-link check
  made the scalar self-cycle test fail; batch still rejected the cycle through
  its independent preflight. Every mutation was restored and the positive
  regressions passed.
  The first run found a test-oracle issue only: refill left a valid prior tail,
  so the test now snapshots and preserves it instead of assuming an empty list.
- **Next trigger:** none for the reviewed hardened head/continuation guard.

### 177 — Src review R17-UNS-01: CLOSED (2026-10-09)

- **Status:** CLOSED by the R18 P1 remediation commit.
- **Current verdict:** `AllocCore::dbg_is_decommitted_for` now uses the address-derived
  segment base only as a numeric lookup key, then reads kind/decommit metadata
  through `SegmentTable::canonical_base_of`'s stored pointer. Its safe signature,
  gates, and `None` lookup-miss behavior are unchanged.
- **Evidence:** `tests/decommit_miri_cycle.rs::dbg_is_decommitted_for_sound_under_provenance_less_input`;
  focused native run passed (1 test), positive `node scripts/miri.mjs
  decommit_miri_cycle` passed (2 tests), and the old caller-derived implementation
  failed the Miri revert control with a no-provenance pointer-arithmetic error at
  `src/alloc_core/platform/node.rs:416`. Restored native/Miri runs passed.
- **Next trigger:** none for this diagnostic provenance defect.

### 175 — Src review R16-02: CLOSED (2026-10-08)

- **Status:** CLOSED — confirmed by green CI: run `37776932309` (SHA `eda25f97`) and run `37783258647` (SHA `b5247602`, final implementation), both Kani green. Commits `6f568c25` (first gate, rejected), `eda25f97` (compiler-verdict gate), `b5247602` (source-freshness filter).
- **Current verdict:** `tests/r14_sidecar_owner_capability_negative.rs` selects candidate rlibs from `deps`, then uses each matching Cargo dep-info `.d` to compare the candidate mtime only against Rust source files active in that artifact. Cfg-inactive sources and package-manifest mtimes do not stale an rlib; missing/unreadable dep-info or source timestamps supply no staleness evidence, so the candidate is retained for the positive probe. E0461 identifies a foreign `sefer_alloc` target; the exact E0514 for `sefer_alloc` itself is skipped per candidate, while other E0514 diagnostics remain hard failures. An all-foreign set skips only when `rustc --print cfg` differs from the test target; equal or unidentified target configurations fail closed. The harness still does not prove which rlib Cargo linked into the test binary.
- **Evidence:** historical runs `37783258647` (native macOS arm64) and the cross aarch64 row passed, but their captured `running 5 tests` output did not reveal whether the all-foreign branch ran; this limitation is R17F-05, not proof of branch execution. R18 focused evidence: the harness suite passes 9/9; allowing same-target skip makes its predicate test fail; including a newer cfg-inactive source makes freshness fail with the expected timestamp mismatch. Exact E0514 classification is unit-tested, but no second rustc toolchain was available for an end-to-end E0514 artifact. The landing native CI run remains the end-to-end receipt for the same-target guard.
- **History worth keeping (two rejected gates):** the first version (`6f568c25`) trusted `CACHEDIR.TAG` as the target-root marker, but cargo writes that file into every `<root>/<triple>` directory; the pushed commit turned the `cross test` aarch64 job red (3 of 4 tests failed with E0461, run `37770561319` on `9c846e81`). A `.rustc_info.json`-only variant was rejected before landing: a clean native root with an empty `RUSTC_WRAPPER` may not have that file, which would silently skip the checks on native arm64, the original bug. Inferring the target from directory layout is unreliable; the compiler's own verdict is not.
- **Residual (design limit, not a defect):** freshness remains an mtime heuristic and candidate selection does not prove the rlib is the one linked into this test. A cache restored with old timestamps can be excluded (the empty set fails with a rebuild hint), a copied cache with new timestamps can keep an old rlib, and absent/unreadable dep-info retains a candidate for the positive probe. CI uses clean directories.
- **Next trigger:** none. The same-target skip predicate and cfg-inactive freshness behavior have focused regressions; the landing CI run is external evidence, not an outstanding fix task.

### 176 — Src review R16-03: CLOSED (2026-10-08)

- **Status:** CLOSED — commit `222e913d`.
- **Current verdict:** `src/alloc_core/platform/size_classes.rs` now carries `const _: () = assert!(SMALL_CLASS_COUNT <= u64::BITS as usize)` next to `SMALL_CLASS_COUNT`. A ladder of 65 or more small classes is a build error in every configuration instead of a silently masked `1u64 << class` in the `changed_classes` drain masks (`sidecar_drain.rs`, `find_segment.rs`). Current configurations are unaffected (maximum 58 with `medium-classes-wide`).
- **Evidence:** the assertion itself is the oracle (a violating ladder cannot compile, so no runtime test applies); review `docs/reviews/2026-10-08-src-review-oxx-round-16.md` §2 R16-03.
- **Next trigger:** none.

### 174 — Src review R16-01: CLOSED (2026-10-08)

- **Status:** CLOSED — commits `9df9f6b8` (abort + scanner) and `b707d196` (perf item 84, segment-mask root resolution).
- **Current verdict:** the two release `.expect`s on the `GlobalAlloc` free/trim paths (`dealloc_own_base.rs` overflow flush, `tcache_flush.rs` `flush_all_tcache`) first became aborts (the owner-only abort-not-panic convention), then disappeared: both loops now derive the root with `os::segment_base_of_ptr` and only `debug_assert!` that the segment table agrees (slots enter the magazine after `contains_base`, and Small/Primordial roots are SEGMENT-aligned). The no-panic contract text in `src/global/sefer_alloc/mod.rs` was updated in both commits. `tests/no_panic_doc_accuracy.rs` gained a lexical scan of the `GlobalAlloc`-reachable files whose release `expect`/`panic!`/`unreachable!` sites must equal an explicit allowlist (the four large-cache tripwires), plus a scanner self-test, so a new release panic site in that set is a test failure.
- **Evidence:** `tests/no_panic_doc_accuracy.rs` (`production_release_panic_sites_match_explicit_allowlist` and the scanner self-test); `docs/perf/R16_PERF84_FLUSH_ROOT_MASK_GATE.md`.
- **Next trigger:** none; the scanner is lexical, not a proof of no-panic.

### 173 — Src review R15-02: CLOSED (2026-10-08)

- **Status:** CLOSED — commit `32cacc97`.
- **Current verdict:** `impl Drop for Segment` (`src/alloc_core/platform/os.rs`) counts its own release in `SEGMENTS_RELEASED_TOTAL`. Every path that hands the reservation on already `mem::forget`s the `Segment` and counts through `release_segment`, so nothing is counted twice; the primordial `attach_owner` failure (the only unaccounted RAII release found by R16 across all `Segment::reserve*` sites) now balances reserve and release.
- **Evidence:** `tests/r15_02_primordial_attach_failure_accounting.rs` (refused attach balances; retry and slot reuse keep the +1 live balance); without the `Drop` increment it is red with `reserved_delta=1 released_delta=0`. The 22 test files that read the segment counters stayed green.
- **Next trigger:** none.

### 172 — Src review R15-01: CLOSED (2026-10-08)

- **Status:** CLOSED — commit `486f5ace`.
- **Current verdict:** `EpochRegion::drop` (`src/concurrent/epoch/epoch_region.rs`) drops every slot under `catch_unwind`; the first panic is resumed after the walk, and secondary payloads (and payloads raised during an outer unwind) are forgotten because their drop glue may itself panic. `ShardedRegion`, which inherited the leak, is fixed by the same `Drop`. The `with_capacity` free-list comment was corrected in the same commit.
- **Evidence:** `tests/r15_01_epoch_region_drop_panic_isolation.rs` (no-panic control, first, last and both slots panicking); the old loop is red with `later_live_drops=0`.
- **Next trigger:** none. The `experimental` tier remains deprecated; the separate Miri failure on this path stays tracked as item 171.

### 168 — Src review R13-01…04: CLOSED (2026-10-06)

- **Status:** CLOSED — исправления приняты после личной верификации интегратора.
- **Current verdict:** `directory_words_examined` считает нулевые слова;
  TLS хранит Weak на TokenBlock с out-of-line Box, dead claims прунятся на cold
  bind/claim; terminal rustdoc/SAFETY и private-ссылки актуализированы;
  неиспользуемые Node::read_ptr/write_ptr удалены, mutable pool-пара сохранена.
- **Evidence:** три новых регрессионных файла, native on/off feature controls,
  expected-red мутанты счётчика/strong retention/no-prune/no-release,
  installed-allocator smoke; strict public production и private all-features
  rustdoc прошли. Полный native-набор до удаления incidental link-text oracle:
  804 passed / 0 failed / 7 ignored. Performance A/B и Miri/Loom/Kani не запускались.
- **Next trigger:** нет для R13-01…04; общий prose-долг 154 и принятый P1-box 164
  остаются открытыми. Полный receipt — `docs/reviews/2026-10-06-src-review-sol-round-13.md`,
  раздел «Принятые исправления после ревью».

**Историческая карточка при заведении (не текущий status):**
168. **[T] Src review round 13 — diagnostic contract, transient shard retention и незавершённый terminal-doc cleanup.** (Filed 2026-10-06.)

    - **Status:** OPEN — review-only; исходники не исправлялись.
    - **Current-number-or-verdict:** R13-01 (P3) native witness подтвердил
      `directory_words_examined_delta=0` при скане пустого materialized bitmap:
      increment стоит после `bits == 0` continue. R13-02 (P3) — сильные Arc в
      append-only `ErasedGuard::claims` держат token-storage уничтоженных регионов
      до thread-exit; механизм подтверждён кодом, RSS не измерен. R13-03 (P3) —
      старые TFS/ring/spill/deferred объяснения ещё есть в public rustdoc и SAFETY
      Node; это не найденный новый UB. R13-04 (P4) — `Node::read_ptr/write_ptr`
      не имеют src/tests вызывающих; mutable pool-пара используется и остаётся.
    - **Next trigger:** правка directory diagnostics → определить words counter
      contract и empty/nonempty oracle; transient-region workload → закрыть
      dead-region token lifetime до выхода worker-а; следующий protocol-doc
      cleanup → исправить конкретные места §2 отчёта, удалить две мёртвые Node
      операции после feature/cfg проверки. Общая prose-карточка 154 не закрывается.
    - **Evidence:** `docs/reviews/2026-10-06-src-review-sol-round-13.md`
      R13-01…04, полный native witness в приложении A. Не performance GO.

### 169 — Src review R13-05: CLOSED (2026-10-06)

- **Status:** CLOSED — `ShardGuard` содержит PhantomData<&mut T>.
- **Current verdict:** shared guard требует T: Sync; lock по-прежнему допускает
  T: Send + !Sync. Actual-source Cell-guard fixture отвергается с E0277;
  u32 и moved Cell guard проходят positive runtime/type cases. Удаление marker-а
  даёт успешно скомпилированный negative fixture и роняет постоянный regression.
- **Evidence:** `tests/r13_shard_guard_auto_traits.rs`,
  `tests/compile_fail/shard_guard_send_only_payload_not_sync/src/main.rs`;
  receipt в `docs/reviews/2026-10-06-src-review-sol-round-13.md`.
- **Next trigger:** нет; намеренная data race не исполнялась.

**Историческая карточка при заведении (не текущий status):**
169. **[A] Src review R13-05 — `ShardGuard<T>` получает auto-Sync без `T: Sync`.** (Filed 2026-10-06.)

    - **Status:** OPEN — latent generic soundness defect (P3); текущий
      production exploit не найден, исправление этим review-only раундом не внесено.
    - **Current-number-or-verdict:** `ShardGuard` содержит `&ShardLock<T>`;
      lock Sync при T:Send, поэтому guard тоже Sync при T:Send, хотя Deref
      выдаёт `&T`. Actual-source example с Cell<u32> скомпилировал
      `require_sync(&guard)` и shared scoped-thread access. Data race
      намеренно не исполнялась. Текущий RouteDirectory payload — Shard,
      а не Cell; private generic boundary остаётся неправильной.
    - **Next trigger:** исправить auto-trait marker/bounds guard-а до добавления
      Send-only payload. Negative compile-case `ShardGuard<Cell<u32>>: Sync`
      должен отказать; positive u32/current Shard сохранить. Не сужать
      корректную mutex-границу `ShardLock<T>: Sync` с T:Send до T:Sync.
    - **Evidence:** `src/registry/segment_route/shard_lock.rs:14–27,55–67`;
      `docs/reviews/2026-10-06-src-review-sol-round-13.md` R13-05,
      §6.8 и полный actual-source witness в приложении B.


- **fxx round 12 (2026-10-06) — correctness findings fixed in-round, not previously indexed.** R12-01 (P2, foreign free of a never-issued granule aborted the owner): fixed for metadata/uncarved-tail granules, `0228d150` — the interior-pointer residual is open as item 166; R12-04 (fallback-init losers spun without `yield_now`): `c4725071`; R12-06/07/08 (empty unsafe seam, contradictory seam comments, dead `tagged-index-stack` dependency): `ea47a10c` — the loom/kani model coverage residual is open as item 167; R12-09/R12-10 (stale slot/bootstrap docs, inline `#[cfg(test)]` modules, stale `allow(dead_code)`): `3cf802e6`, `516358fa`. Report: `docs/reviews/2026-10-06-063308-src-review-fxx-round-12.md`.

- **CI defect (macOS): `std::sync::Mutex` в `RouteDirectory` аллоцирует `Box` при первом `lock` → рекурсия в глобальный аллокатор → переполнение стека.** CLOSED 2026-10-02, commit `b50f04f4` (`fix(perf)`): шарды RouteDirectory переведены на неаллоцирующий spin-lock (`ShardLock`); rustfmt-своп `14807327`; гейт дифференциальной диагностики на доступность segment_bases — `041cfd9e`. Не номерной пункт (не был в индексе до фикса) — заведён задним числом как closure trail.

- **CI defect (macOS arm64, 16 KiB-страницы): тесты с литералом 4096 вместо runtime page size.** CLOSED 2026-10-01/02, commits `37a1aceb` (large-cache probe по runtime page size) + `41a4c626` (shadow-scan requests по runtime page size). Не номерной пункт — заведён задним числом как closure trail.

- 165. **[T, filed and CLOSED 2026-10-05, task #2107/Ph4c] Легаси registry-поверхность: `pub unsafe fn recycle` и `MaintenanceLease::with_core` как публичный unsafe-API за `internals` (долг ADR addendum §3, триггер Ph4c) — сужено в той же фазе: `claim`/`claim_with_config`/`recycle`/`try_maintenance`/`with_core` → `pub(crate)`, `with_core` стал безопасным; `recycle` остаётся `pub(crate) unsafe fn` как задокументированный остаточный долг до удаления легаси-поверхности.** — full narrative in `docs/correctness-open-items/TRACKED_correctness_residuals.md` item 165; evidence: `docs/reviews/2026-10-05-ph4c-narrow-legacy-registry-receipt.md`.

- 156. **Root rustdoc broken links and missing warning-strict CI gate.** (Filed 2026-09-28; CLOSED 2026-09-30, source/gate wiring and local verification only.) — full closure narrative in `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (now `docs/correctness-open-items/ARCHIVE.md`).

- 27. **[T, filed 2026-08-06, task #653/P19, `docs/reviews/2026-08-06-publish-readiness-sweep-closing-review.md` finding P3-4 item 3] tagged-index-stack's `compile_error!` guard for unsupported `target_has_atomic` widths doesn't suppress the cascading `E0432` unresolved-import error on the same build — a deliberate, unrecorded tradeoff.** (Headline kept verbatim per the history-is-not-rewritten convention.) — **CLOSED** (2026-09-01, tagged-index-stack round-11 @oh independent review, finding P3-4 — the review that caught the card describing an already-fixed state). The card recorded a deliberate tradeoff from commit `300b41f`'s era: the guard fires first and gives a clear named error, but the follow-on cascade was tolerated because suppressing it "would require cfg-gating every downstream item in the file — judged too intrusive for the benefit on an already-broken build." That tradeoff stopped existing when the Sol-codex run-3 review's P2-4 fix (commit `db8bb77`) moved the crate's ENTIRE implementation behind one gate — `#[cfg(all(target_has_atomic = "64", any(not(loom), feature = "loom")))]` on `mod imp`/the re-exports in `crates/tagged-index-stack/src/lib.rs` — whose predicate is the EXACT complement of the two `compile_error!` conditions, so on an invalid config rustc emits only the named error and name-resolves no implementation item; the card simply never got updated in the rounds that followed, exactly the stale-current-state defect CLAUDE.md's "OPEN_ITEMS indexes are CURRENT-STATE, not archives" rule exists for. Personally re-verified at closure on the real toolchain: `cargo check -p tagged-index-stack --target thumbv6m-none-eabi` (no native 64-bit atomics) fails with an error whose shape is exactly ONE named `error:` line (the 64-bit-atomics guard) plus cargo's own "could not compile" summary, and ZERO `error[E...]`-numbered lines — no E0432/E0433 cascade. Regression coverage — the caveat that decided HOW this closed: the `--cfg loom`-without-feature half of the guard has been pinned since round 10 by `tests/compile_fail_loom_cfg_without_feature.rs`, but the `target_has_atomic`-cascade half had NO automated regression at closure time (this repo's CI built this crate only for `x86_64-unknown-none`, which HAS 64-bit atomics, so the no-atomics branch was never exercised automatically). Closed the preferred way rather than accepting a manual-check-only closure: `ci.yml`'s `test-workspace` job now installs the `thumbv6m-none-eabi` target and runs a dedicated step asserting the error SHAPE (build must fail; exactly one non-summary `error:` line, which must be the named 64-bit-atomics guard; zero `error[E...]` lines) — verified locally against the same command that step runs. The tier-file card in `TRACKED_publish_readiness.md` was updated to CLOSED in the same commit.

- 25. **[T, filed 2026-08-06, task #653/P19, `docs/reviews/2026-08-06-publish-readiness-sweep-closing-review.md` finding P3-4 item 1] `TaggedIndex<INDEX_BITS>` rejecting `INDEX_BITS > 32` at compile time (F1, task #638) has no automated compile-fail test — CI coverage gap, honestly recorded but unfiled until now.** (Headline kept verbatim per the history-is-not-rewritten convention; `>32` was accurate at filing time.) — **CLOSED** (2026-08-31, tagged-index-stack round-4 independent review, finding P3-8, `docs/reviews/2026-08-31-025356-tagged-index-stack-review-round4-oh.md`). The item's own trybuild-or-accepted-risk closing trigger was satisfied in round 2 (task #1689/tis-r2-T11, commit `edbe05f`): the crate declined adding a `trybuild` dependency for a single-crate, single-assertion tradeoff, citing the identical precedent already set by `crates/sefer-region/tests/handle_static_asserts.rs` and `crates/aligned-vmem/tests/smoke.rs`, and wrote that rationale into `tests/stack_unit.rs:272-289` as a permanent code comment. This card's `Status: OPEN` was simply never updated to reflect that closure across two subsequent rounds, and had independently drifted stale on every one of its cited facts: the enforced range narrowed from `1..=32` to `1..=16` in round 2 (task #1679, commit `f23db29`), so the first-rejected width is now `17`, not `33`; `TaggedIndexStack<N>` has exactly ONE const generic parameter, not two (`TaggedIndexStack<33, _>` in the old "Next trigger" text was never a real type signature); and both line citations rotted (`_CHECK_BITS` moved to `src/lib.rs:280-286`; the recorded-gap comment moved to `tests/stack_unit.rs:272-289`). No code change — this is a bookkeeping-only closure correcting a stale card, per `CLAUDE.md`'s "OPEN_ITEMS indexes are CURRENT-STATE, not archives" rule.

**Full closure narratives moved to the archive (R34-24, task #1109, 2026-08-18).**
Each pointer line below is the moved entry's original header line (verbatim,
item number unchanged), followed by the relocation note; the full byte-identical
narrative lives in `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved —
full closure trail".

- 148. **R2-09 — loss of legal remote frees after both bounded rings saturated.** (Filed 2026-09-23; CLOSED 2026-09-24.) — full closure narrative in `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (now `docs/correctness-open-items/ARCHIVE.md`).

- 149. **R2-10 — stale tail CAS could reserve across a full cursor incarnation.** (Filed 2026-09-23; CLOSED 2026-09-24.) — full closure narrative in `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (now `docs/correctness-open-items/ARCHIVE.md`).

- 150. **Flaky test: `tagged_index_stack_ab_runner_scratch_guard::build_check_success_leaves_no_scratch_root` failed during its inner Windows link step.** (Filed 2026-09-23; CLOSED 2026-09-23.) — full closure narrative in `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (now `docs/correctness-open-items/ARCHIVE.md`).

- 151. **`cargo fmt --all -- --check` (the local `npm run check` gate's rustfmt step) fails deterministically on Windows with "The filename or extension is too long. (os error 206)".** (Filed 2026-09-27; CLOSED 2026-09-27.) — full closure narrative in `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (now `docs/correctness-open-items/ARCHIVE.md`).

- 45. **`numa-shim`'s `CURRENT_NODE_SLOT: RefCell<u32>` where a `Cell<u32>` would do, and its accessor still uses a panicking `borrow_mut()`.** (Filed 2026-08-09, task #778/F4, round-closing review — audit §A2, INFO.) — **CLOSED** (2026-08-25, task #1342, finding F3 of the twentieth independent review, `docs/reviews/2026-08-25-021741-numa-shim-publication-audit-run-17-Sol-codex.md`, which re-raised the observation as pre-existing rather than new). The thread-local — a bare `Copy` `u32` only ever whole-value read by `current_node_slot()` and written by `set_current_node()`, never partially mutated, never held across a call — is now `Cell<u32>` using `.get()`/`.set()`, which cannot panic; the panicking `RefCell::borrow_mut()` in `set_current_node` is gone by construction. Sibling `CALLS` (`RefCell<Vec<MockCall>>`, defended by `record()`'s `try_borrow_mut` reentrancy guard) and `POLICY_FAILURE_SLOT` (`RefCell<Option<(u32, io::Error)>>`) deliberately stay `RefCell` — non-`Copy` types genuinely needing borrow-checked interior mutability. Full mock+`vmem-integration` suite green after the swap. Note: an older, already-closed aligned-vmem HugeTLB item further down this trail is ALSO numbered 45 (a pre-existing index numbering quirk, out of scope for the closing task); THIS entry is the numa-shim card — the one cited by `TRACKED_misc.md` and by the thin index's item-45 lookup row.

- 77. **[M1, record correction — closed on filing] Commit bodies `d58bd67` (task #1086) and `a988e51` (task #1085) both claim a below-real-page skip treatment that only TWO of the THREE forced-page test files actually received: the record, not the code, was wrong.** (Filed and corrected 2026-08-18, task #1096/finding M1.) — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 51. **`aligned-vmem`'s `#[cfg(unix)]` code was never compiled by the standard LOCAL verification matrix on the campaign's Windows host** (filed round 8, task #904, finding UC5 of `docs/reviews/2026-08-13-aligned-vmem-round8-closing-review.md`) — **CLOSED** by task #1059, option (a): a permanent cross-target gate in `npm run check`. **Reopened and re-closed by task #1071 — see the CORRECTION block below.** — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 54. **[T, INFO] Tautological tests and small untested corners** (Filed 2026-08-14, task #934/C-9, combining findings V-29 and V-31 of `docs/reviews/2026-08-14-aligned-vmem-pre-release-review.md`) — **CLOSED** by task #1058. — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 41+61. **`aligned-vmem` had NO `cargo miri test -p aligned-vmem` step anywhere in CI** (item 41: the missing step; item 61: the same gap phrased as runtime-semantics concern — one fix, closed together) — **CLOSED** by task #1057. — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 69. **Flaky test: `safe_decommit_over_never_committed_tail_succeeds` intermittently read `WINDOWS_VIRTUALFREE_DECOMMIT_ATTEMPTS` as 0 instead of 1 under full-suite parallel load** — **CLOSED** by task #1063. — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 68. **Name asymmetry in `Reservation` decommit capability API** (`Reservation::decommit_reclaims_and_zeroes()`, associated `const fn`, compile-time capability query, vs. `Reservation::can_decommit_reclaim_and_zero()`, instance method combining compile-time capability with runtime `is_huge()`) — **CLOSED** by task #1052, no code change (option (c): asymmetry accepted as-is). — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 46. **`numa-shim`'s public `reserve_on_node` signature returns `aligned_vmem::Reservation`, coupling the crate's own semver to `aligned-vmem 0.2`** — **CLOSED** by task #1053 (option (a): coupling accepted and documented; `pub use aligned_vmem::Reservation;` added to `numa-shim`, gated `#[cfg(feature = "vmem-integration")]`). — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 66. **`Reservation` carried no committed-length state (R6-1 / R7-2, the second of R7's two conditional-NO-GO conditions).** — **CLOSED** by task #1051, commit `0c1e6c4`; the surface it shipped initially leaked the watermark back out through `as_reservation()` and was re-sealed by task #1104 (publication-audit finding H1 — see the correction bullet below). — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 50-U10. **`aligned-vmem` — the U10 half of item 50 ("Windows `bench-internals` reserve-path counters have zero test coverage") rested on a FALSE premise and is closed.** (Filed round 8, task #903, finding U10 of `docs/reviews/2026-08-13-aligned-vmem-round8-review.md`; re-flagged as stale by R7-9 and closed by task #1045.) — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 1. **Flaky test — `canary_survives_promotion_and_free_leaves_no_leak`** (`tests/r14_4_promotion_free_correctness.rs`) — **RESOLVED** by an urgent CI-fix task (2026-07-26), responding to `origin/main` CI run `30217256247` / job `89833506941` failing on the `test (--features "hardened medium-classes")` step with `error: 1 target failed: --test r14_4_promotion_free_correctness`. — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 3. **Flaky test — `shadow_path_activation_oracle_fast_and_slow_both_reachable` scheduler-sensitive percentage thresholds (BOTH regimes).** **RESOLVED** in TWO steps, both 2026-08-16 — do not read this card as landing in a single commit: (a) the root-cause fix, commit `8d68715` (task #1030): the `SERIAL` guard plus exact-equality assertions; (b) a portability follow-up, the commit carrying this entry (task #1033, finding F5 of `docs/reviews/2026-08-16-aligned-vmem-r6-wave-review.md`): (a)'s exact equalities were only valid on strong-CAS targets, and were replaced by two-sided bounds. — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 2. **Clippy dead-code — `--features "hardened medium-classes"` was not clippy-clean (11 errors)** — **RESOLVED** by R23-5 (task #374). All 11 were genuine `#[cfg(...)]` predicate mismatches (an item gated one way, its only consumer gated a DIFFERENT way, so under the specific intersection `hardened medium-classes` the consumer compiled out but the item did not) — confirmed exhaustively per item via `grep` across `src/`, `tests/`, `benches/`, `crates/` before touching anything; NONE were genuine orphans, so nothing was deleted. — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 3. **Deferred decision — `aligned-vmem`'s `mock` Cargo-feature-unification hazard was resolved with a doc-only fix, explicitly deferring a stronger `--cfg`-flag conversion; the SAME finding recurs in `numa-shim` and the deferral is load-bearing for that crate's own upcoming round.** — **CLOSED** (updated 2026-08-09, task #778/F5 — round-closing review of the numa-shim round). Filed 2026-08-09, task #776/F13, round-closing review of the aligned-vmem round. **RE-OPENED** 2026-08-14 (task #934/C-9) — see the `[A]` tier's item 42; the deadline this deferral was conditioned on has fired. — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 4. **Two flaky coarse-wall-clock tests surfaced by `npm run check`'s `--all-features` step** — **RESOLVED** by R23-6 (task #375). One independent read-only review first corrected the originally-proposed fix (a `TEST_LOCK`-style mutex): a mutex only serializes test FUNCTIONS within ONE test binary/process, but the actual flakiness source is CPU contention from MULTIPLE test binaries (separate OS processes) running concurrently under `npm run check`'s `--all-features` step, plus the CI runner's own background load — a mutex inside one binary cannot serialize against a different process. That correction was confirmed independently before this task began and is reflected in the fix below (no `TEST_LOCK` was added to either file). — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 5. **`dealloc_batch_small` doc comment claimed the LAST `TCACHE_CAP` freed blocks stay magazine-warm; the implementation keeps the FIRST.** — **RESOLVED** by R24-7 (task #385), a doc-only policy decision (no `src/` behavior change, no numbers measured). — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 30. **`canary_survives_promotion_and_free_leaves_no_leak`'s leak-bound assertion proved no double-release, not no leak.** — **RESOLVED** by R28-2 (task #431), a test-only strengthening (no `src/` behavior change). — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 31. **CI clippy `--all-targets` red on all five rows — pre-existing example/test lint+compile errors** — **RESOLVED** by R33-1 (task #506, commit `e526517befbf5a0cd0ca1a7ee62f9d84ffe509ee`). Five distinct failures, all pre-existing on `main` (four inherited from Round-31 example files, one from Round-32 task #502). The brief enumerated only two and prescribed "one line of doc-indent + adding the missing `fn main`"; re-running ALL five ci.yml clippy rows (as the brief instructed) revealed three further latent failures masked by cargo's fail-fast target scheduling — all five were necessary for the DONE-WHEN criterion (all five clippy rows green): — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 32. **F10 shadow-head ordering gap — finding F-1** (`docs/reviews/2026-08-04-release-stabilization-audit.md`, finding F-1 [medium]) — **RESOLVED** by R34-6 (task #525). The F10 shadow-head fast path in `RemoteFreeRing::full_check` (`src/alloc_core/remote_free_ring.rs`) replaced every push's pre-F10 `head.load(Acquire)` with a `cached_head.load(Relaxed)` on the producer's own cache line. The module doc's value-domain proof (`cached_head <= head` always, so the fast path can only under-estimate occupancy) was correct, but the ordering role the removed load played was never addressed: under the abstract memory model, a producer P that takes only the fast path carries no happens-before chain to the consumer's `slot.store(EMPTY)`, so the consumer's clear and P's `slot.store(offset)` into a recycled slot are unordered. NOT a data race (both atomic on the same `AtomicU32`) — a potential lost-update/liveness defect, confirmed NOT realizable on any hardware Rust targets (x86-TSO, ARMv8, RISC-V RVWMO, POWER cumulativity). — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 33. **F-5 release-surviving panic sites vs. "NEVER panics" doc claim** (`docs/reviews/2026-08-04-release-stabilization-audit.md`, finding F-5 [low]) — **RESOLVED** by R34-16 (task #535). The module doc in `src/global/sefer_alloc.rs` claimed "Every entry point here returns null on failure and NEVER panics," but five release-surviving (not `debug_assert!`) invariant checks are reachable from the `GlobalAlloc` impl under `production`: (1) `alloc_core/alloc_core.rs:2158` `assert!` in `realloc_inplace_fast_path_known_base`; (2) `alloc_core/alloc_core_large_cache.rs:147` `.expect` in `large_cache_slot_take` (base); (3) `:160` `.expect` (extension); (4) `:166` `unreachable!` (take, extension disabled); (5) `:321` `unreachable!` (set, extension disabled). — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 34. **F-6 `HeapCore` by-value construction stack-pressure pin** (`docs/reviews/2026-08-04-release-stabilization-audit.md`, finding F-6 [low]) — **RESOLVED** by R34-18 (task #537). `HeapCore` is constructed BY VALUE on the frame that triggers a thread's FIRST allocation (`HeapRegistry::claim`'s `HeapCore::new(idx) → write(hc)` in both `claim` and `claim_with_config`, and the process-global fallback's `MaybeUninit<HeapCore>` path in `global/fallback.rs`). Rust does not guarantee return-value/move elision, so a debug build (or any backend that materialises the temporary) can place one ~7 KiB copy on a small-stack thread's first-allocation frame — a realistic stack-overflow risk for embedded-class 16–64 KiB stacks. The audit's ~7 KiB figure was INFERRED from in-tree `-Zprint-type-sizes` field-offset notes, never measured (`size_of::<HeapCore>()` existed nowhere in `src/` or `tests/`). — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 15. **G2 — no loom model exercises the F10 fast path over a recycled slot** (`docs/reviews/2026-08-04-release-stabilization-audit.md`, finding G2 [medium]) — **RESOLVED** by R34-19 (task #538). The two existing shadow loom models in `tests/loom_remote_ring.rs` neither reached the F-1 interleaving: `RingModelShadow` (CAP=4) joined producers before draining (no wrap → no slot reuse); `RingModelShadow1` (CAP=1) forced the slow path exclusively. The one thing F10 actually changed — a producer proving room from the shadow alone and reserving a slot the consumer just cleared — was modelled by nothing. — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 35. **F-2 provenance-asymmetry hypothesis — RESOLVED-NEGATIVE** (`docs/reviews/2026-08-04-release-stabilization-audit.md`, finding F-2 [low]; open item 15) — **RESOLVED** by R34-5 (task #524), following the item's own decision rule. The item's blocking question was: does the concurrent multi-producer SMALL-block `RemoteFreeRing` push/drain path (`Node::atomic_u32_at`, backing `head`/`tail`/`cached_head`/`slots`) flag under Stacked Borrows the way `Node::atomic_ptr_ref` was fixed for in task #142 — the one piece of evidence the repo's tooling could not supply until a concurrent small-ring miri test existed (audit G1). — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 36. **H8 — `dbb4016`'s `fix(perf):` prefix considered for a reword to `feat(api):`, DECIDED against a rebase, prefix left as-is** (task #578, `docs/reviews/2026-08-05-sol-remediation-readonly-review.md` finding H8) — **RESOLVED, no code change.** Sol-F1's commit (`9296adb`, post-G1- rebase SHA `dbb4016`, "AllocCore::dbg_* inherent methods now genuinely require `internals`") used `fix(perf):`. The review flagged this as inapt for a pure visibility/cfg-gating change (no algorithm changed, only which callers can reach existing code) and pointed to the identical-class predecessor `27879af` (R34-3, gating the module PATHS behind `internals`), which used `feat(api):` — arguably the closer match, since CLAUDE.md's R30-12 taxonomy has no dedicated slot for "API-surface visibility change." - **Decision:** left `dbb4016` as-is — an accepted historical imprecision, not reworded. Two considered options were (a) a small rebase to reword just `dbb4016`, or (b) accept the existing prefix and use correct judgment for any NEW commits in the same class. (b) was chosen per the task's own explicit default guidance ("default to (b) unless a rebase is already happening anyway for some other reason in this batch") — no other rebase was in flight this round, and this is the exact non-retroactive posture CLAUDE.md's own R30-12 section already states for this rule ("no historical commit message is retagged or amended by this rule; it governs new commits going forward only" — the same posture the raw-log-truncation and immutable-source-identity rules elsewhere in CLAUDE.md also take). H2 (task #572), the directly-analogous follow-up commit extending this exact same gating work to 6 more files, independently used `fix(perf):` as well (`25d6ac4d23b4859b726724424e5912dc54fe0bf0`) and passed `verify-commit-prefixes.mjs` — establishing `fix(perf):` as the now-repeated, lint-accepted precedent for "narrow an existing diagnostic hook's reachability without changing its behavior," rather than treating `dbb4016` as an isolated one-off mistake to correct. A rebase deep enough to reword `dbb4016` would also need to touch every commit stacked on top of it since (including H2, H3, H4, H5, H7 above) — disproportionate risk for a P4 wording nit, per the same cost/benefit reasoning G1's rebase (task #555) already weighed once this session for a higher-severity (P2) case. - **Files changed:** none (this index entry only) — a documented decision, not a rebase or a reword. — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 37. **Flaky test — `repeated_same_segment_frees_are_observed_as_tier1_hits`** (`tests/segment_table_contains_base_tier1_counters.rs`) — **RESOLVED** by wave 3's own `npm run check --all-features` gate run (2026-08-05, same session as H1-H8, tasks #571-578). — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 38. **Flaky test — `ac1_trim_empties_pool_and_evicts_large_cache`** (`tests/r31_10_trim_current_thread_api.rs`) — **RESOLVED** by wave 4's own post-landing `npm run check --all-features` gate run (2026-08-05, same session as I1-I10, tasks #579-588; found in a background rerun launched after `782b92e` landed, task #589). — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 39. **Flaky test — `oom_injection_flag_is_clean_after_test`** (`tests/regression_free_path_chunk_oom_graceful.rs`) — **RESOLVED** by the first full remote CI run over the pushed backlog (2026-08-05, CI run `31045983765` on landing SHA `42d4206`, task #621, found during the map-verification pass of this session's release-readiness work). — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 40. **CI-coverage gap — `cargo test -p racy-ptr-cell` ran in ZERO CI configurations** (`.github/workflows/ci.yml`'s `test-workspace` job) — **FLAGGED AND RESOLVED IN THE SAME ROUND** (2026-08-09, task #774 filing this entry per this file's own "file in the same commit that flags it" rule; found by the racy-ptr-cell round-closing review, `docs/reviews/2026-08-09-racy-ptr-cell-round-closing-review.md` §F1; closed by task #773 immediately prior in the same round, commit `a5e8e42`). — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 41. **SyncRegion one-shot convenience methods missing reentrancy cross-references** (`crates/sefer-region/src/sync_region.rs`, methods `clear` and `get_cloned`) — **RESOLVED** by the release-prep review's finding F5 closure (2026-08-09). The round-2 closing review (`docs/reviews/2026-08-08-sefer-region-round2-closing-review.md`, finding F) flagged that of the seven one-shot convenience methods (`insert`, `remove`, `contains`, `len`, `is_empty`, `clear`, `get_cloned`), only `remove` explicitly cross-references the type-level `## Reentrancy` section. This is a documentation gap: `clear` runs every `T::Drop` under the write lock, and `get_cloned` runs `T::clone` under the read lock — the two methods that actually execute user code under the lock — yet neither points to the deadlock hazard section. — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 44. **`aligned-vmem`'s hand-written `mmap` FFI declaration has an ABI shape mismatch risk on 32-bit Unix targets — the `offset` parameter was hardcoded as `i64`, assuming a 64-bit POSIX `off_t`, which is not guaranteed on 32-bit Unix platforms (e.g. glibc i686 and traditional 32-bit ARM default to a 32-bit off_t without `_FILE_OFFSET_BITS=64`).** — **CLOSED** (task #914, correcting H2C1 docs half of `docs/reviews/2026-08-13-aligned-vmem-round10-closing-review.md`). — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 45. **`aligned-vmem` Linux HugeTLB path leaks entire pinned huge-page mapping when system's default huge-page size is not 2 MiB.** — **CLOSED** (task #909, finding H1 of `docs/reviews/2026-08-13-aligned-vmem-independent-review.md`). — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 56. **[T, LOW] `scripts/vmem-doc-drift-guard.mjs` false-positives on `from_raw_parts`'s "insufficient whenever the reservation was over-reserved" sentence** — **CLOSED** (2026-08-16, personal follow-up during round-3 close-out, per this item's own "Next trigger"). — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 42a. **`aligned-vmem`'s `mock` Cargo-feature-unification hazard (item 42's aligned-vmem half)** — **CLOSED** (2026-08-16, task #962, per the maintainer decision recorded in this session: "делаем 2" — convert, do not just document the risk). — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 57. **`scripts/bench-table.mjs` has been unable to build `benches/global_alloc.rs` since task #583, ~11 days before discovery.** — **CLOSED** (2026-08-16, found and fixed by a user report of `npm run bench:table` failing). — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 49. **`aligned-vmem` has ten FFI call sites relying on the edition-2021 implicit `unsafe fn` body instead of an explicit `unsafe {}` block with its own `// SAFETY:` comment — none unsound today, but edition 2024 makes `unsafe_op_in_unsafe_fn` a hard error at all ten.** — **CLOSED** (task #997, P3-8 pass 2 of the 0.2.0 pre-release audit/closing-review campaign). — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 52. **[T, INFO] `decommit_lazy` leaves free BSD reclaim on the table** — **CLOSED** (filed 2026-08-14, task #934/C-9, from `docs/reviews/2026-08-14-aligned-vmem-pre-release-review.md` finding V-4). — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 53. **[T, INFO] `Reservation::from_raw_parts` hard-codes `granted_huge: false`, creating a fail-open hazard when callers follow documented decommit advice** — **CLOSED** (filed 2026-08-14, task #934/C-9, sub-observation about item 48 from `docs/reviews/2026-08-14-aligned-vmem-pre-release-review.md`). — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 64. **Follow-up from commit 66b8508 (task #1030): `npm run check` lacks a `cargo test -p aligned-vmem` row with DEFAULT features, though ci.yml has a separate job that tests workspace members with default features.** — **CLOSED** (filed 2026-08-16, R7-8 finding class third occurrence; this is the same gap task #1024 closed with commit 66b8508, resurfaced as items 64/65 in task #1034). — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 65. **CI-coverage gap: `aligned-vmem-gates` job added three steps (cargo doc with RUSTDOCFLAGS="-D warnings", cargo publish --dry-run, cargo semver-checks check-release) that are NOT covered by `npm run check`.** — **CLOSED** (filed 2026-08-16, task #1039 coverage gap; same class as task #1024's `aligned-vmem package gates` gap). — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 71. **`scripts/vmem-doc-drift-guard.mjs` went false-green when commit `a4b8e50` (task #1055) split `crates/aligned-vmem/src/lib.rs` into modules-per-file — its scan list was frozen at the pre-split three files (`src/lib.rs`, `Cargo.toml`, `README.md`), so every rustdoc that moved into `src/api/*.rs`, `src/os/*.rs`, `src/reservation*.rs`, `bench_internals/*.rs` left the guard's jurisdiction, and a live violation of its own rule shipped under the green (task #1069's `reserve_aligned_huge.rs` pool-cost note: an unqualified "deliberately not trimmed away / mapping kept whole" sentence).** — **CLOSED** (2026-08-18, task #1078; third guard of the campaign to lose contact with its subject, after task #1071's cargo cache replay and task #1073's foreign-worktree test binary). — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 75. **`scripts/verify-vmem-page-constant-call-sites.mjs`'s tree scan was host-dependent: a readdir walk with a hand-maintained SKIP_DIRS that consulted no `.gitignore`, so gitignored scratch copies (on the reporting host: `tmp/asm_check/main.rs`, `tmp/heap_core_size_probe.rs`, `tmp/sefer_backup.rs` — a 1058-line stale copy of a source file) were scanned alongside the real sources, making both the verdict (a stale copy of an old `alloc_core.rs` could flip the guard RED with long-fixed call sites, or dilute it GREEN) and the summary's "scanned N file(s)" count host-dependent and not reproducible from a clean clone.** — **CLOSED** (2026-08-18, task #1088, finding L7; fixed in the same task that filed it). — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (R34-24 split, task #1109, 2026-08-18).

- 42. **`numa-shim`'s `mock` Cargo-feature-unification hazard remains a Cargo feature (deliberately deferred) — the aligned-vmem half of this item is CLOSED, see "Recently resolved" below.** (Filed 2026-08-09, task #776/F13, round-closing review of the aligned-vmem round; moved into the `[A]` tier 2026-08-14, task #934/C-9; aligned-vmem half resolved 2026-08-16, task #962 — this card now covers ONLY the numa-shim half.) — full closure narrative (byte-identical, unmodified) moved to `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" — this headline is the item's ORIGINAL, pre-numa-shim-closure text (kept verbatim per the history-is-not-rewritten convention); the numa-shim half's own actual closure (2026-08-23, task #1288: `mock` converted to build-time `--cfg numa_shim_mock`) is recorded in the archive entry's own trailing "CLOSED 2026-08-23, task #1288" paragraph, not restated here.

- 143. **[T, filed 2026-09-06] `tests/r14_7_max_segments_ceiling.rs` ceiling tests fail non-deterministically well short of `MAX_SEGMENTS - 1`** — **CLOSED** 2026-09-08, task #1925. The card as it stood at closure follows verbatim, then the closure narrative.

  143. **[T, filed 2026-09-06] `tests/r14_7_max_segments_ceiling.rs`'s two tests
      (`live_large_objects_ceiling_is_exactly_max_segments_minus_one`,
      `ceiling_is_not_permanent_after_freeing_everything`) fail non-deterministically
      on this local Windows dev machine, well short of the expected `MAX_SEGMENTS - 1`
      (4095) ceiling.** Observed while running `npm run check` ahead of an unrelated
      `tagged-index-stack` publish: `achieved` read 1188 on one run and 2171 on an
      immediate re-run of the identical binary with no other `cargo`/`rustc`/`node`
      process running (`tasklist` confirmed) and ample free memory both times
      (`wmic OS get FreePhysicalMemory` — 17-18 GiB free physical, ~46 GiB free
      virtual/commit headroom via `FreeVirtualMemory`/pagefile). Each Large object
      this test allocates consumes one whole `SEGMENT` (`1 << 22` = 4 MiB,
      `src/alloc_core/os.rs:65`), so reaching the ceiling requires ~16 GiB of real
      reservation/commit from a single process — evidence points at a per-process
      OS-level constraint (Windows commit-charge or address-space fragmentation,
      likely ASLR-dependent given the non-deterministic count) rather than a code
      regression: `src/alloc_core/segment_table.rs` (where `MAX_SEGMENTS = 4096` is
      defined) and `src/alloc_core/os.rs` show no commits in recent history, and the
      failure varies in magnitude between identical runs — a real slot-bookkeeping
      bug would fail at the same wrong count every time, not a different one.
      **Not fixed here** — this is orthogonal to the `tagged-index-stack` crate the
      session's actual task concerned (this test exercises only the root crate's
      `AllocCore`/`SegmentTable`, nothing `tagged-index-stack` touches or that its
      own `cargo publish -p tagged-index-stack` packaging/verification exercises),
      and confirming the exact OS-level mechanism (vs. ruling it out and finding a
      real bug instead) needs a dedicated investigation this task did not have
      scope for. **Status (2026-09-06):** OPEN — needs a dedicated session to either
      (a) reproduce
      with `RUST_BACKTRACE=1` / process-level tooling (e.g. Windows Performance
      Recorder, `VMMap`) to confirm the OS-level constraint directly, or (b) rule
      that out and find a genuine bookkeeping regression. **Next trigger:** any
      future `npm run check` or CI run that reproduces this failure — if CI (a
      different, likely less memory-constrained environment) never reproduces it,
      that is itself evidence for the local-machine-resource-constraint hypothesis.
      **Evidence:** local `cargo test --features "production internals" --test
      r14_7_max_segments_ceiling` output, two consecutive runs, 2026-09-06 (counts
      1188 then 2171); `wmic OS get FreePhysicalMemory,FreeVirtualMemory,
      TotalVirtualMemorySize` and `wmic pagefile get AllocatedBaseSize,CurrentUsage`
      output from the same session; `git log --oneline -- src/alloc_core/
      segment_table.rs src/alloc_core/os.rs` showing no recent commits.
  
      **UPDATE 2026-09-07 — mechanism CONFIRMED, hypothesis above upgraded from
      "evidence points at" to established, and one of its own premises corrected.**
      Reproduced a third and fourth time (`npm run check` ahead of the
      globalalloc-model round-5 push: `achieved` 1092; then standalone
      `--test-threads=1`: 2127 — so it is NOT contention with parallel test
      binaries). A scratch probe replicating the test's loop and reading the
      always-compiled `AllocCore::dbg_segments_reserved_total()` /
      `dbg_segments_released_total()` counters at the first null settles the
      open question (a)/(b) above in favour of (a), with a hard OS error code:
  
      ```text
      achieved      = 2125
      live segments = 2126      table full? = false   (MAX_SEGMENTS = 4096)
      last OS error = Os { code: 1455, "The paging file is too small for this
                      operation to complete." }
      ```
  
      Error 1455 is `ERROR_COMMITMENT_LIMIT`. The segment table was barely half
      full when the allocation failed, so the null came from the OS refusing on
      the system-wide commit limit — NOT from a slot lost or gained in the
      register/recycle bookkeeping. This rules out (b).
  
      **Correction to this card's own arithmetic.** The reasoning above ("~16 GiB
      of real reservation/commit", "ample free memory ... 17-18 GiB free
      physical") was wrong on both halves. (i) `Segment::reserve` goes through
      `aligned_vmem::reserve_aligned`, which on an alignment miss **over-reserves
      `size + align` and keeps the whole mapping** (`crates/aligned-vmem/src/lib.rs:28`),
      so each 4 MiB segment can cost 8 MiB — the test's true worst-case demand is
      `MAX_SEGMENTS * 2 * SEGMENT` ≈ **32 GiB**, double what this card assumed.
      (ii) Free *physical* memory is the wrong quantity entirely: error 1455 is
      the commit limit (RAM + pagefile), which fluctuates with whatever else the
      machine is running — which is exactly why the count differs run to run
      (1092/1188/2125/2127/2171) instead of being stable. The observed failure
      points correspond to 8.5-17.0 GiB of over-reserved VA.
  
      **Remaining work is now a bounded fix, not an investigation.** The test's
      real defect is that it cannot distinguish its two possible causes: it treats
      "first null" as "slot table full", when a null also arrives when the OS
      refuses. The existing counters do not separate them either (they count
      reservation *successes*; a lost-slot bug and an OS refusal both leave
      `live < MAX_SEGMENTS`). The principled fix is a diagnostic counter for
      FAILED OS segment reservations in `src/alloc_core/os.rs`, symmetric to the
      existing `segments_reserved_total` (one relaxed atomic on an already-cold
      OOM path), letting the test assert the ceiling when the allocator's own
      table refused, and report an explicit environment-limited skip when the OS
      did. **Status:** OPEN — mechanism settled, fix not yet implemented (it
      touches root-crate production source and was out of scope for the
      globalalloc-model round-5 task that reproduced it). **Evidence:** scratch
      probe output above (probe not committed — it only reads existing public
      `dbg_*` counters and can be rewritten from this card in a few lines);
      `wmic OS get FreePhysicalMemory,FreeVirtualMemory,TotalVirtualMemorySize`
      at reproduction time (17.4 GiB free physical, 41.3 GiB free commit —
      neither is what the failure is bounded by, per the correction above).

  **CLOSURE 2026-09-08 (task #1925).** Implemented exactly the fix this card's
  own "Remaining work is now a bounded fix" paragraph specified, plus one
  cause the card had not identified.

  1. **`os::SEGMENTS_RESERVE_FAILED_TOTAL`** — a third monotonic relaxed
     counter alongside the existing reserved/released pair, bumped at every
     `aligned_vmem::reserve_aligned{,_lazy}` call that returns `None` on a
     segment-reservation path: all five `os::Segment` constructors
     (`reserve`, `reserve_exact`, `reserve_capacity_exact`, `reserve_lazy`,
     `reserve_lazy_for_measurement`) and both `numa.rs` sites, which bypass
     `os::Segment::reserve` and so would otherwise under-count under
     `numa-aware` — the same bypass the existing `SEGMENTS_RESERVED_TOTAL`
     bump in that file already documents. Exposed as
     `AllocCore::dbg_segments_reserve_failed_total()` in the
     `internals`-gated diag block (a safe `pub fn` returning `u64`, taking no
     pointer — outside the R25-1 benchmark-hook hazard class).
  2. **Both tests read the counter's DELTA across their fill loop** and treat
     a short fill as environment-limited ONLY when the delta is non-zero. A
     fill that reaches the expected ceiling is asserted normally regardless of
     the counter, so the guard cannot silence its own assertion; and a genuine
     slot-bookkeeping regression — which stops short with ZERO refused
     reservations — still fails, now with the refusal count printed in the
     message so the two causes are distinguishable from the failure text
     alone.
  3. **`CEILING_LOCK` serializes the file's two full-ceiling fills.** Not in
     the card's plan: `AllocCore::table` is a per-INSTANCE field, so the two
     tests reach their ceilings independently, and libtest runs them
     concurrently by default — doubling the process's peak segment demand for
     no benefit, since neither test is about concurrency.

  **Measured at closure** (`cargo test --features "production internals"
  --test r14_7_max_segments_ceiling -- --nocapture`, this host): both tests
  stop at 2129 and 2134 of 4095 with exactly 1 refused reservation each, pass,
  and print the environment-limited notice. This also **corrects one
  expectation the fix was designed under**: serialization alone would NOT have
  fixed the flake — even a single instance cannot reach 4095 on this host
  right now, so the counter, not the lock, is what closes the item; the lock
  removes a real but insufficient contributor.

  **What the refusing constraint actually is on this host (2026-09-08).** The
  card above reasons about a system-wide commit budget fluctuating with other
  processes, which is what the original 1092/1188/2125/2127/2171 spread looked
  like. On the host where the fix was verified the operative constraint is
  narrower and deliberate: the session runs under an explicitly imposed
  per-agent memory quota, so other agents keep their own quotas. Six
  consecutive post-fix runs stopped at 2129 (×4), 2133 and 2134 — a spread of
  5 objects, versus ~1000 historically. That tightness is the signature of a
  fixed cap, not of ambient pressure. `ERROR_COMMITMENT_LIMIT` is what a job
  object's memory limit surfaces as too, so the error code alone does not
  distinguish the two. Recorded here because the distinction changes what a
  future reader should do: under a quota there is nothing to diagnose and
  nothing to free — the environment-limited branch is the correct and final
  outcome, not a symptom to chase.

  **Counterfactual run, not asserted:** forcing the observed delta to 0 (so
  the environment-limited branch cannot trigger) makes the test FAIL with
  "expected exactly MAX_SEGMENTS-1 (4095) ... got 2133 with 0 OS
  reservation(s) refused". The assertion is live, not vacuous — the refusal
  count is precisely what decides pass from fail.

  **Residual, deliberately accepted:** on a host that always refuses, these
  two tests assert nothing and say so on stderr (libtest has no stable "skip",
  so the notice is only visible under `--nocapture` or on failure). The
  ceiling guard's real coverage therefore lives in CI, where the fill
  completes. Slot-bookkeeping correctness itself remains independently covered
  by `tests/segment_table_recycle.rs`, which does not need the full ceiling.

- 12. **[T, filed 2026-08-02, task #498] `xthread_large_double_free_no_double_reclaim` reclaim-count undercount (50 expected, 42 observed)** — **CLOSED** 2026-08-06 (task #605/K10), by a fix that had already landed for a differently-described symptom (R34-14/task #533, commit `7ef5a46`). Re-verified still closed 2026-09-08 (task #1934) during the flake sweep. Full card as it stood at closure:

  12. **[T, filed 2026-08-02, task #498] `xthread_large_double_free_no_double_reclaim`
      (`tests/regression_xthread_large_free_no_leak.rs`) failed once during a
      full `cargo test --features production` run, not reproduced on 7
      subsequent runs.** One full-suite run (during task #498's own
      verification pass) reported: `assertion `left == right` failed:
      expected exactly 50 reclaims (one per distinct double-freed segment),
      got 42` — a plausible cross-thread reclaim-counting race under system
      load (this test spawns real OS threads and races a remote double-free
      against the owner's deferred-free drain; see the test file's own module
      doc for the exact shape). NOT reproduced on: 5 consecutive isolated
      `--test regression_xthread_large_free_no_leak -- --test-threads=1` runs,
      1 full-suite re-run of the exact same tree that produced the original
      failure, and 1 full-suite run of the PRE-task-#498 base commit
      (`2dfeaa3`) in an isolated worktree (also clean) — i.e. this is not
      caused by task #498's diff (the base commit, entirely unmodified, was
      tested clean in the same session) and is not reliably reproducible
      on-demand, consistent with a genuine low-probability timing flake in
      the test's own concurrency shape rather than a real bug. Not
      investigated further here (out of task #498's scope; the task's own
      diff does not touch `heap_core.rs`'s deferred-free stack or
      `reclaim_large_segment`'s deposit/release logic — only the header
      WRITE inside the already-registered-or-not-yet-registered window, which
      this specific test's counter never observes). Filed per this file's own
      convention so a future round can watch for a repeat and, if one occurs,
      has this occurrence on record as the first data point.

      **Status: RESOLVED (2026-08-06, task #605/K10).** The above paragraph's
      own "the counter never observes this window" reasoning was wrong — not
      about THIS test's immediate window, but about state carried forward
      from an EARLIER test in the same process via the large-cache. Root
      cause identified with full confidence, not merely hypothesized: task
      #498's own commit `eb2463a` ("large-cache HIT arm writes 4 SegmentHeader
      fields instead of the whole 144-byte struct") replaced a full-struct
      header rewrite on large-cache reuse with 4 targeted field writes
      (magic/large_size/large_align/bump), silently dropping the implicit
      reset of `owner_state`/`owner_thread_free`/`deferred_next` the old
      full-struct write used to perform. A segment that had gone through the
      cross-thread deferred-free path (as several do in this file's OTHER
      tests, `xthread_large_free_reclaims_segments_no_leak` in particular,
      which runs earlier in the same serialized test binary) retains a
      non-`ABANDONED_TAIL` `deferred_next` link value; when the large-cache
      later hands that same segment back out as a "fresh" allocation (a cache
      hit) for THIS test's first loop, and the remote thread subsequently
      frees it, `push_large_deferred_free`'s double-push claim CAS (which
      requires the link word to read `ABANDONED_TAIL`) fails on the FIRST
      free attempt — not the second, deliberate double-free — silently
      dropping that segment from the deferred-free stack entirely. Each
      dropped segment is one fewer reclaim than expected: exactly the
      "got 42, not 50" undercount symptom, for however many of the 50
      allocations happened to land on a stale cache hit in that run.

      This defect was independently found and fixed two days later by an
      unrelated task — R34-14/task #533, commit `7ef5a465cc23e20c518f9163520640aebc7a7ee0`
      ("reset owner/deferred fields on large-cache hit") — whose own commit
      body describes the identical mechanism verbatim ("a segment that went
      through the deferred-large-free path retains a non-`ABANDONED_TAIL`
      link value ... push_large_deferred_free's CAS from `ABANDONED_TAIL`
      FAILS") and ships a dedicated counterfactual regression test,
      `tests/r34_14_deferred_next_reset_on_cache_hit.rs`, that reproduces
      the silent-drop with the reset removed and passes with it restored.
      Nobody connected that fix to closing THIS item at the time — R34-14 was
      framed entirely around its own symptom (a permanent leak), not this
      flake.

      Verified, not merely inferred: (1) `git merge-base --is-ancestor
      7ef5a46 HEAD` confirms the fix is an ancestor of current `HEAD`; (2)
      `cargo test --release --test regression_xthread_large_free_no_leak
      --features "production internals" -- --test-threads=1
      xthread_large_double_free_no_double_reclaim` run 5 consecutive times,
      all green; (3) `cargo test --release --test
      r34_14_deferred_next_reset_on_cache_hit --features "production
      internals"` — the dedicated counterfactual — passes on current `HEAD`.
      No further action needed; this item required no NEW fix, only
      identifying that an already-landed one (for a differently-described
      symptom) already closed it.

- 14. **[T, filed 2026-08-02, task #499] `xthread_large_free_tiny_size_huge_align_is_reclaimed` fails in-file, passes in isolation** — **CLOSED** 2026-09-08 (task #1933). The flake did not reproduce; the investigation instead found a worse defect in the same file and fixed it. The registry behaviour it exposed remains OPEN as item 145. Full card, including that task's own UPDATE section:

  14. **[T, filed 2026-08-02, task #499] Flaky (pre-existing, NOT caused by
      task #499's changes) —
      `tests/regression_xthread_large_free_layout_mismatch.rs`'s
      `xthread_large_free_tiny_size_huge_align_is_reclaimed` fails when run as
      part of its own 5-test file (`cargo test --test
      regression_xthread_large_free_layout_mismatch`, default parallel test
      threads) but passes reliably when run in isolation
      (`... xthread_large_free_tiny_size_huge_align_is_reclaimed`, single
      test). Failure shape: `a legitimate tiny-size/huge-align cross-thread
      free was NOT reclaimed (delta 0)` — `DBG_LARGE_XTHREAD_RECLAIMED` did
      not advance the expected amount, at `tests/regression_xthread_large_free_layout_mismatch.rs:334`.
      **Confirmed pre-existing and unrelated to task #499's `maybe_decay_large_cache`
      stride-throttle change:** reproduced identically (same failure, same
      line) on a clean `git worktree add` at commit `48fed64355f03181c6a89f42cab636b800994c7f`
      (the commit immediately BEFORE task #499's changes) with its own
      isolated `CARGO_TARGET_DIR`, ruling out both task #499's own diff and
      cross-contamination from other agents' concurrent builds in this shared
      workspace as the cause. The test uses `SerialGuard::acquire()` (a
      `TEST_LOCK`-style serialization primitive, per this file's own item-13
      citation of the same pattern) but the failure's within-file-only
      reproduction (5/5 runs failed when run with its siblings; 3/3 runs
      passed in isolation, `cargo test ... regression_xthread_large_free_layout_mismatch`
      invoked 3 times back-to-back) points at test-order or shared
      process-wide-counter (`DBG_LARGE_XTHREAD_RECLAIMED` is itself a
      process-wide static, per the test's own imports) interaction with a
      sibling test in the same binary, not a genuine reclaim-logic regression.
      **Not root-caused further** (which sibling test's ordering/timing
      causes the interaction, and whether `SerialGuard` has a gap) — filed
      here so a future round investigating cross-thread reclaim correctness
      or CI flakiness in this file starts from "already reproduced as
      pre-existing, isolated-run-clean" instead of re-diagnosing from
      scratch.

      **UPDATE 2026-09-08 (task #1933) — the flake did NOT reproduce, and
      looking for it found something worse.** First, the reproduction claim
      above no longer holds on this host: 20 in-file runs under `production
      internals` and 8 under `--all-features` all passed, with the test file
      functionally unchanged since this card was filed (`git log` shows only
      R34-3's `internals` cfg-gate edit and its rustfmt follow-up). Whatever
      made it fail 5/5 in August is not reproducible here, so the card's
      "reproducible on demand" property is withdrawn.

      Instead of stopping there, the `delta 0` failure shape was attacked
      directly: the message blames the mitigation for over-rejecting, but a
      delta of 0 has a second possible cause the test never excluded — the
      free not being cross-thread at all. Adding that missing
      path-activation oracle (`assert_ne!(remote_heap, owner_heap)`, the
      owner's address carried into the spawned thread as a `usize` since
      `*mut HeapCore` is not `Send`) showed the premise is violated
      SYSTEMATICALLY: `HeapRegistry::claim()` in the spawned thread returned
      the OWNER's own heap in **20 of 20 runs**. Every "cross-thread" free in
      this file was an ordinary own-thread free.

      The consequence differs per test and is worse for three of them. The
      two `is_reclaimed` tests passed for a reason other than the path they
      name. The three `is_dropped` tests — which assert `delta == 0` — were
      **vacuous**: a free that never enters the deferred path satisfies
      "delta == 0" no matter what `large_layout_consistent` decides, so they
      could not have failed even with the mitigation removed.

      **Fixed** by `claim_remote_distinct_from`, applied at all five spawn
      sites: claim until the returned heap is not the owner's. A colliding
      claim is deliberately never recycled — the registry only offered the
      owner's slot because that slot was on the free list while the owner was
      still using it, so re-claiming takes it back out of circulation;
      recycling it instead puts the owner's live heap back in the pool, which
      (measured during this task) drains the owner's deferred frees and makes
      `xthread_large_free_mismatched_layout_is_dropped` fail with
      `delta 1 != 0` for reasons unrelated to the mitigation. **Non-vacuity
      re-established by a run, not by argument:** with the remote free
      switched from `wrong_layout` to `real_layout`, that same test now FAILS
      with `delta 1 != 0` — the assertion is sensitive to the mitigation's
      decision again. All 5 tests pass 25/25 runs afterwards.

      **Status:** the flake itself is CLOSED-as-not-reproducible with the
      tests' real coverage restored; the registry behaviour it exposed is
      NOT closed and is filed separately as item 145 below.

- 145. **[T, filed 2026-09-08, task #1933] `HeapRegistry::claim()` can hand a
      spawned thread the heap another live thread is already using — observed
      20/20, mechanism NOT established.** — **CLOSED as not reproducible**
      (2026-09-28, oxx R2 review §3.8 + this task's own reruns). Full card,
      including the original evidence and the closure basis:

      145. **[T, filed 2026-09-08, task #1933] `HeapRegistry::claim()` can hand a
          spawned thread the heap another live thread is already using — observed
          20/20, mechanism NOT established.** Found while adding a path-activation
          oracle to `tests/regression_xthread_large_free_layout_mismatch.rs` (item
          14 above). The main test thread calls `HeapRegistry::claim()` and never
          recycles; a spawned thread then calls `claim()` and receives the SAME
          `*mut HeapCore` — byte-identical pointer, therefore the same slot.
          **Evidence:** oracle assert firing with `left: 2130866086736, right:
          2130866086736` (`0x1f021840010` on both sides), reproducing in 20 of 20
          runs of that file under `production internals`; and, separately, that
          recycling such a colliding claim measurably drains the owner's deferred
          frees (`DBG_LARGE_XTHREAD_RECLAIMED` +1), which is only possible if the
          two really are one slot.

          **What is established:** the pointers are equal, systematically, and the
          consequence for the tests was real (see item 14 — three assertions were
          vacuous because of it).

          **What is NOT established, and must not be assumed by whoever picks this
          up:** *why*. `claim()` (`src/registry/heap_registry.rs:131`) takes a slot
          only via `pick_slot()` → CAS `STATE_FREE`→`STATE_LIVE`, so a second
          claimer can only obtain a slot that is FREE — meaning the owner's slot
          was on the free list while the owner still held it. Something recycled
          it. One hypothesis worth checking FIRST, because it is cheap to confirm
          or kill: `recycle()` (`:355`) locates the slot by `heap.id()` and CASes
          `LIVE`→`FREE` with **no generation check**, while `claim()` does bump
          `slot.generation`. A recycler holding a pointer whose claim has since
          been superseded would therefore free a slot it no longer owns, and the
          LIVE→FREE CAS would SUCCEED (the existing defensive branch only catches
          the already-FREE case, i.e. plain double-recycle). Whether any live code
          path — as opposed to this test file's unusual manual claim/recycle usage
          — can actually get into that state is exactly the open question. **Do not
          file this as a production bug until that is shown**; equally, do not
          close it as test-only until it is shown it cannot happen via the TLS
          thread-exit recycle path (`src/global/sefer_alloc.rs:185`, "thread exit
          recycles the slot").

          **Next trigger:** any further test that needs two genuinely distinct
          heaps in one process, or any investigation of item 12 (the sibling
          reclaim-count race in `regression_xthread_large_free_no_leak.rs`, which
          shares this claim/recycle idiom and may share this cause).
          **Workaround in place meanwhile:** `claim_remote_distinct_from` in
          `tests/regression_xthread_large_free_layout_mismatch.rs` — claims until
          distinct and never recycles a colliding claim.

          **UPDATE 2026-09-28 (oxx R2 review §3.8,
          `docs/reviews/2026-09-28-154558-src-review-oxx-round-2.md`) — does not
          reproduce on committed sources, and the generation-check hypothesis is
          inapplicable to the current API.** Re-running an instrumented copy of
          the same test file's first remote claim against fixed sources — both
          HEAD and `6658d8e8` (the commit that filed this item) — found the first
          remote claim distinct from the owner's in 25/25 (`production
          internals`, 5 runs × 5 tests) and 15/15 (`--test-threads=1`, 3 runs ×
          5 tests) observations on EACH revision; owner-slot state observed
          `LIVE` throughout; a minimal claim/no-recycle cycle was 20/20 distinct.
          The likeliest explanation is that the originally reported "20/20" was
          observed against an intermediate, uncommitted revision of the test
          file, not anything in the committed history. Separately, the
          generation-check hypothesis above does not apply to the current API:
          on a re-claim of an already-materialised slot, `claim_impl`
          (`src/registry/heap_registry/claim.rs:236`) returns
          `slot.heap.get().cast::<HeapCore>()` — the exact same address for the
          stale and the current holder, since both read the same slot's
          `UnsafeCell`. `recycle(ptr)` therefore has no pointer-level signal by
          which to distinguish a stale claim from the current one even if it
          checked a generation; the collision, if it recurs, is not explained by
          a missing generation check in `recycle`.

          **Closure basis (this task, oxx R2 §3.8 follow-up).** Re-verified the
          `claim.rs:236` return-same-address reading directly against the
          worktree's own `src/registry/heap_registry/claim.rs` (confirmed: line
          236 is `return slot.heap.get().cast::<HeapCore>();`, reached
          identically from both the first-materialisation and the
          already-initialised re-claim branches). Hardened
          `claim_remote_distinct_from`
          (`tests/regression_xthread_large_free_layout_mismatch.rs:104-127`):
          replaced the silent up-to-64-times retry with a hard `assert_ne!` on
          the FIRST claim, so a real recurrence of the collision fails the test
          loudly instead of being quietly retried past. Reran the file under
          three feature lines this collision could reach test binaries through:
          `production internals` (5 parallel-thread runs + 3
          `--test-threads=1` runs = 40 test executions), `production
          alloc-stats bench-internals internals` (2 parallel runs = 10 test
          executions), and `--all-features` (1 parallel + 1
          `--test-threads=1` run = 10 test executions) — 12 file-runs, 60 test
          executions total, all green, zero `assert_ne!` trips. Combined with
          the review's own 40 observations (25/25 + 15/15) across two
          revisions, the collision has not reproduced in 100 observations
          across two independent sessions and three feature-line
          combinations, and the one concrete hypothesis on record for a
          mechanism has been read against the current source and does not
          apply. The filing card's other condition — show the collision
          cannot arise via the TLS thread-exit recycle path — was NOT proven
          separately; this closure rests on non-reproduction plus the loud
          assert, not on a proof. Closed as not-reproducible with the detection hardened
          (assert instead of silent retry) rather than left open indefinitely
          with no further lead: per this repo's `CLAUDE.md` open-items
          convention, an item with no falsifiable next step beyond "wait for
          another occurrence" and a now-loud regression trip in its place is a
          closed item, not a permanently tracked one. **Next trigger if this
          recurs:** the hardened `assert_ne!` will fail the test directly,
          citing this item; if that happens, capture the failing pointer value
          and the registry slot's `generation`/`state` at the moment of
          collision — the review's evidence (byte-identical pointer address)
          should be reproducible on demand this time, unlike the original
          filing.

- 96. **[T, filed 2026-08-23, task #1247] `wasted_dirty_drains_stays_low_under_class_aware_routing` waste-ratio threshold tripped by single-round sampling noise (26.7%, 26.7%, then 33.3% across three CI occurrences)** — **CLOSED** 2026-09-08 (task #1935). Fixed structurally on 2026-09-03 (`2b7cb87`, aggregate over 5 rounds); this task supplied the CI re-observation and margin measurement the card had set as its own closing trigger. Full card, including the three occurrences and the closing evidence:

  96. **[T, filed 2026-08-23, task #1247, mitigated 2026-08-30] `wasted_dirty_drains_stays_low_under_class_aware_routing`
      (`tests/class_aware_dirty_routing.rs`, around lines 680-709) failed once in CI on the F1-F4
      push (commit `7037a4c`), not reproduced on immediate rerun.** Failure:
      `assertion failed: ratio < 0.20` with the observed ratio at 26.7%
      (`ratio = wasted / drained` from `run_round(8)`) — the test's own threshold comment
      (lines ~695-701) already documents this as an accepted risk: "20% is a generous
      ceiling... tolerating real-world scheduler jitter and the rare cross-class same-segment
      carve." Confirmed transient, not a regression introduced by the F1-F4 push: the push's
      diff (tasks #1240/#1242/#1244/#1246, range `a1554aa..7037a4c`) never touches
      `tests/class_aware_dirty_routing.rs` or any file `class_aware_dirty_routing`'s own
      module doc names as production dependencies; `gh run rerun <run-id> --failed` on the
      same landing SHA came back 100% green across all 40 non-skipped jobs, including the one
      that had failed. Filed per this file's own convention (see item 12's identical shape —
      one CI-observed failure, confirmed non-reproducible, recorded as a data point) so a
      repeat occurrence has this one on record rather than being independently re-diagnosed
      from scratch. Not investigated further here — the test's own threshold already accepts
      this failure class; tightening it or replacing the ratio-threshold approach entirely is
      out of scope for a filing task.

      **Second occurrence (2026-08-30, `test (feature isolation)` job, commit `296628a`):**
      same test, same shape — `ratio < 0.20` tripped at 26.7% again, not reproduced on an
      immediate `gh run rerun --failed` of the same commit (100% green, including Kani).
      Unrelated to the landing commit's actual diff (`crates/tagged-index-stack/**` +
      two new CI steps in `.github/workflows/ci.yml`, neither touching this test or its
      production dependencies) — confirmed by reading the test's own code before accepting
      the rerun-green signal at face value, not just trusting the precedent. **Mitigated**
      (not fully eliminated — a true 30%+ CI-jitter spike remains theoretically possible)
      by owner request: the assertion now uses a **dual threshold** — `0.30` when the
      standard `CI` environment variable is set (GitHub Actions, and effectively every other
      CI provider, sets `CI=true`), `0.20` otherwise, so a local `cargo test` run keeps the
      original tighter bound while CI gets more headroom against exactly the shared-runner
      jitter both occurrences exhibited. See the commit that added this for the exact diff.

      **Third occurrence (2026-09-03, `test (feature isolation)` job, commit `0310fdb`):**
      same test, now tripping the WIDENED 30% CI ceiling itself — observed ratio 33.3%
      (`drained=15, wasted=5`). Unrelated to the landing commit's diff (a checkpoint-doc-only
      commit on top of `crates/tagged-index-stack/**` + doc-comment-only changes in
      `src/registry/heap_registry.rs`/`bootstrap.rs`/`src/lib.rs`, none touching
      `class_aware_dirty` machinery — confirmed by reading `git log`/`git diff` over the
      relevant range before accepting this as transient). Rather than widening the threshold a
      third time (masking the same single-sample noise floor, not addressing it), fixed the
      real mechanism: a single `run_round(8)` has a small denominator (~15 drains), so one
      scheduler-jitter-induced extra wasted drain moves the ratio by ~6.7 points — exactly the
      granularity both prior occurrences and this one show. The test now runs 5 independent
      rounds and asserts the threshold against the AGGREGATE ratio (same accepted 0.20/0.30
      thresholds, unchanged, now applied to a ~5x larger and materially less noisy
      denominator) — this can only reduce the false-positive flake rate, never raise it, since
      a real regression to ~95% waste would read ~95% in every round and therefore in the
      aggregate too. Verified locally: 4 consecutive runs of the fixed test all read 0.0%
      (drained_total in the 48-92 range across runs). Left as **[T]**, not closed — a
      structural fix, but CI has not yet re-observed this test post-fix across enough runs to
      call the flake class eliminated.

      **CLOSURE 2026-09-08 (task #1935) — the closing trigger this card set for
      itself is now satisfied, measured rather than assumed.** Two independent
      lines of evidence.

      (1) *CI has now re-observed it.* Of the 25 most recent `CI`-workflow runs
      (`gh run list --workflow=CI --limit 25`), **17 are descendants of the fix
      commit `2b7cb87`** (checked per-run with `git merge-base --is-ancestor
      2b7cb87 <headSha>`, not by date). Exactly one `test (feature isolation)`
      failure appears anywhere in that window — run `33799336046` on `0310fdb`
      — and `0310fdb` is an ANCESTOR of `2b7cb87`, i.e. it is the third
      occurrence that PROMPTED the fix, not a recurrence after it. Two of the
      post-fix runs that are red for other reasons (`34023419181`,
      `34016090306` — a Windows scratch-root test trio and, in
      `34049805079`, `readme_unsafe_inventory_counts_match_reality`) log this
      test explicitly as `wasted_dirty_drains_stays_low_under_class_aware_routing
      ... ok`, so it is being exercised and passing, not skipped.

      (2) *The margin is now quantified, not just the verdict.* 12 consecutive
      local runs (`--features "production internals alloc-stats"`, reading the
      test's own `eprintln!` rather than its pass/fail) give
      `drained_total` 48-73 and a waste ratio of **0.0-4.4%** (0.0% in 8 of 12;
      highest single reading 3/68). The threshold is 20% locally / 30% in CI, so
      the worst observed reading sits at roughly a fifth of the local bound —
      against a pre-fix regime where a single round's 26.7% and 33.3% readings
      tripped those same bounds outright. Reaching 20% at the observed
      denominators would take ~10 wasted drains where the highest seen is 3.

      Status: **CLOSED**. This is the aggregate fix working as designed; no
      further change. A future re-occurrence should be filed as a NEW item with
      its own numbers rather than reopening this one, since the mechanism this
      card describes (single-round granularity of ~6.7 points per wasted drain)
      no longer exists.

- **Flake-closure gate (task #1937, 2026-09-08).** Not an item — the closing
  verification for the flake sweep that resolved items 12, 14, 96, 143 and
  filed 145/146. Recorded here because CLAUDE.md's pre-push rule makes
  `npm run check`'s usability a standing concern, and this session began with
  it unusable.

  **Starting state:** `npm run check` fail-fasted on the `r14_7` flake before
  reaching roughly half its steps. That is not a cosmetic annoyance — it is
  how commit `f66b9f0`'s R30-12 prefix defect reached `origin/main`: the gate
  aborted before `verify-commit-prefixes` ever ran.

  **Result:** `npm run check` now completes end to end, **53 steps, all OK,
  exit 0** — including `verify-commit-prefixes`, the step the flake had been
  hiding. Full-suite evidence, three independent observations, all with
  `--no-fail-fast` so a single failure could not mask the rest:
  - `cargo test --features "production internals" --no-fail-fast` — 254 test
    binaries, 0 failures, cargo exit 0.
  - `cargo test --all-features --no-fail-fast` — 254 binaries, 0 failures,
    cargo exit 0. This row matters separately: it is the only one that builds
    `large-cache-extended`, and it is what caught the second oversized-ladder
    file (`large_cache_extended_narrow_working_set_after_materialization.rs`,
    commit `d47a91e`).
  - `npm run check`'s own four test rows (`production internals`;
    `production alloc-stats bench-internals internals`; `pinning`;
    `--all-features`), all OK.

  **What this does NOT claim.** "Not observed across these runs" is not "the
  flake class is eliminated". Two mechanisms found during the sweep remain
  genuinely unexplained and are open as items 145 and 146; four sibling test
  files still carry the oversized ladder unpatched (listed in item 146). The
  gate is usable again, which was the goal — the underlying questions are
  tracked, not closed by a green run.
- 170. **[A] Src review round 14 — owner capability, shard lifecycle/cost and current-state documentation.** (Filed and CLOSED 2026-10-06.) — full closure narrative in `docs/CORRECTNESS_OPEN_ITEMS_ARCHIVE.md` § "Recently resolved — full closure trail" (now `docs/correctness-open-items/ARCHIVE.md` §170); evidence: `docs/reviews/2026-10-06-src-review-sol-round-14.md`.

### 157 — retired intrusive-spill telemetry request: CLOSED/SUPERSEDED (2026-10-07)

- **Status:** CLOSED — the specific third-tier intrusive-spill mechanism in the original request no longer exists in the current root allocator.
- **Current verdict:** R15 source review found no live `RemoteFreeRing`/`HeapOverflow` type, `cross_thread_frees_lost`/`ring_overflows` field, or `dbg_spill_ledger_for_test` observer in `src/`. The current foreign Small/Primordial path publishes through `RouteDirectory` pins into terminal sidecars; `AllocStats` reports current route/reclaim signals but does not describe spill pressure. The old request therefore has no current mechanism to instrument. This closure does not decide whether operators need a distinct metric for current sidecar capacity or pressure.
- **Next trigger:** none for the retired intrusive spill tier. File a separate item only if an operational workload identifies a specific current-sidecar metric requirement.
- **Evidence:** `docs/reviews/2026-10-07-src-review-xs-round-15.md` §5 and parent source check; `src/registry/heap_core_xthread/routing.rs:26–65`; `src/registry/segment_route/pin.rs:45–62`; `src/global/alloc_stats.rs:108–151`.

**Historical card at filing (not current state):**

157. **[T] `AllocStats` has no public counter for third-tier (intrusive spill) cross-thread free pressure.** (Filed 2026-09-28, oxx R2-04 follow-up.)

    - **Status:** OPEN — deferred; would add public API.
    - **Current-number-or-verdict:** after R2-09, `cross_thread_frees_lost` is legacy and always `0`, and `ring_overflows` counts only first-tier misses. It cannot tell a free rescued by `HeapOverflow`/retry from one that went to the spill. Only the `internals`/`bench-internals`-gated `HeapCore::dbg_spill_ledger_for_test` sees spill traffic. The `ring_overflows` doc then said so (commit `c4c86584`).
    - **Next trigger:** an operator or benchmark that needs to see spill pressure in production builds; `AllocStats` being `#[non_exhaustive]` made an additive field possible.
    - **Evidence at filing:** `docs/reviews/2026-09-28-154558-src-review-oxx-round-2.md` §R2-04; the then-current `src/global/alloc_stats.rs`.

### 22 — retired `RemoteFreeRing::DrainHeadPublish` in-flight replay residual: CLOSED/SUPERSEDED (2026-10-08)

- **Status:** CLOSED — the ring, its `DrainHeadPublish` guard and the `reclaim`-closure drain loop this residual described no longer exist in the root allocator.
- **Current verdict:** R16 source review found no `RemoteFreeRing`/`DrainHeadPublish` type or `remote_free_ring` module in `src/` (only historical comment mentions, e.g. `src/lib.rs:120`). The current owner drain detaches a whole pending word before reclaiming (`BitmapScan::next_cut` `swap(0, AcqRel)`, `src/alloc_core/segment/remote_bitmap/bitmap_scan.rs:66–79`) and `reclaim_sidecar_record` (`src/alloc_core/small/alloc_core_small_reclaim.rs:21–68`) has no panic source — invalid records abort. The old "reclaim may run twice for the in-flight element after a resumed unwind" shape is therefore structurally gone; the current residual on a hypothetical unwind would be at-most-once (detached bits lost, credits retained), which no current path can reach. Same supersession logic as item 157 (R15).
- **Next trigger:** none for the retired ring. File a new item only if a future drain change introduces a panic-capable step between the word cut and record retirement.
- **Evidence:** `docs/reviews/2026-10-08-src-review-oxx-round-16.md` §5; `grep -rn "RemoteFreeRing\|DrainHeadPublish" src/` (comment mentions only).

**Historical card at filing (not current state):**

22. **[T, filed 2026-08-05, task #575/H5, `docs/reviews/2026-08-05-sol-remediation-readonly-review.md` finding H5] `RemoteFreeRing::DrainHeadPublish`'s panic-safety guard is unwind-safe for already-fully-processed elements but NOT exactly-once for the element in flight when a panic occurs — a documented residual (Sol-F5, task #567) never cross-filed into this index.**

    - **Status:** OPEN, residual — not a proven bug, no known reachable
      trigger, filed for tracking per this index's own convention (a
      doc-comment naming a follow-up must also be cross-filed here so a
      future round inherits it without re-deriving from the source).
    - **Current-number-or-verdict:** by inspection, the current production
      `reclaim` closures (`AllocCore::reclaim_offset` /
      `AllocCore::reclaim_offset_checked`,
      `src/alloc_core/small/alloc_core_small_reclaim.rs`) do not panic after
      mutating state on their current code paths — no `unwrap`/`expect`/
      `panic!`/unchecked indexing on the mutation-bearing paths. This is an
      observation about the code AS WRITTEN, not a structural guarantee: the
      type system does not prevent a future `reclaim` closure from
      panicking after a mutation. `RemoteFreeRing::drain`'s loop body calls
      `reclaim(off)` BEFORE clearing the slot and BEFORE
      advancing/publishing `h` — so a reclaim that mutates state and then
      panics leaves the slot non-empty and `h` one short; a
      `catch_unwind`-resuming caller would re-pass that same `off` to
      `reclaim`, i.e. `reclaim` could run twice for the in-flight element.
    - **Why not currently exploitable:** any unwind that escapes through the
      `GlobalAlloc` entry points still aborts the process
      (`src/global/sefer_alloc.rs`'s panic-tripwire docs), so this replay
      window is reachable only through a direct/internal `catch_unwind`
      around `drain` — not through ordinary allocator usage.
    - **What would close it structurally:** a two-phase/idempotent reclaim
      protocol (clear-then-reclaim, or a reclaim that can be safely retried
      against an already-cleared slot), or an explicit poison/skip policy
      for the in-flight element on unwind — out of scope for the
      `DrainHeadPublish` guard itself, which only ever publishes `h` values
      fully advanced past a cleared slot.
    - **Next trigger:** reopen and design the two-phase protocol if a future
      `reclaim` closure gains fallible/panicking code on a mutation-bearing
      path, or if a direct/internal `catch_unwind` caller around `drain` is
      ever added to production code (currently none exists).
    - **Evidence:** `src/alloc_core/segment/remote_free_ring/mod.rs`'s
      `DrainHeadPublish` doc comment (the "Exact contract (Sol-F5, task
      #567 ...)" section, ~lines 861-900);
      `docs/reviews/2026-08-05-sol-release-readonly-review.md` finding F5;
      `docs/reviews/2026-08-05-sol-remediation-readonly-review.md` finding
      H5.
