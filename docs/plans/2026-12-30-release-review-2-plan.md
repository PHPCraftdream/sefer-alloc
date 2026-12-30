# Plan: findings of the seven reports of 2026-12-30, second round (`6be400e21` → `5e2c3996b`)

Seven read-only reviews (#55 to #61) of the wave that landed as `5e2c3996b`. Every finding below was checked against the code before it became a task. The first plan of the same day is `2026-12-30-prerelease-findings-plan.md`.

## What was found

- **One real obstacle to the release:** `sefer-alloc-api` needs Rust 1.100, the release workflow installs 1.97.0. The other crates are not affected.
- **No new defect in the allocator.** The known defect P1-box (card 164) stays open and described.
- **Texts and checks that go into the published archives** still have wrong numbers or accept wrong input. A published archive cannot be changed, so these go first.
- **One gap the reports do not name:** the foreign project replaces every crate of ours by its local archive, also the four we do not publish again. For `numa-shim` the sources differ from the published 0.2.0, and users get the published one.

## Wave A: before the release

| Task | What | Main files | Waits for |
|---|---|---|---|
| #740 | release workflow: Rust for `sefer-alloc-api`; a check that no crate needs a newer Rust than the workflow installs | `release.yml`, `verify-release-crates.mjs` | |
| #741 | foreign project: origin of the crates in both projects; one build with the four crates taken from crates.io | `foreign-consumer.mjs` | |
| #742 | `sefer-region`: contention numbers in the README, examples checked together with their imports; `sefer-concurrent`: which feature exports `PinnedRunner` | `crates/containers/**` | |
| #743 | README table: published samples checked as strictly as when they were taken; exact words about the measured commit and about damaged links | `t725_table.py`, `README.md`, `docs/CONFIGURATION.md` | |
| #744 | `ghost-lint`: spelling of source directories, which files are mutants, default fixture path; commands in the ghost plan | `crates/verify/ghost-lint/**` | |
| #745 | CI: optimized `production` and `production-fast` on Windows without test features, Rust 1.93 for `sefer-platform`, page size on ARM64, no `OK` after a failure | `.github/actions/**`, `run-check-matrix.mjs` | |
| #746 | landing: evidence registry, manifest, full CI | | #740 to #745 |

#740 to #745 touch different files, except `CHANGELOG.md`, and can run at the same time.

## Release

| Task | What | Waits for |
|---|---|---|
| #672 | empty packages for the new names, then trusted publishing | the owner; does not wait for wave A |
| #739 | changelog dates; one completely green full run **in the upstream repository** on that exact commit, macOS included | #746, #672 |
| #725 | upload in dependency order, then a clean client without local archives | #672, #739 |

The release guard reads the newest run of the exact commit in the repository that publishes. Jobs that are green in two different runs do not count.

## Wave B: after the release, measurements

| Task | What | Waits for |
|---|---|---|
| #736 | exchange between threads with thread exit | #725 |
| #737 | Large blocks after growing buffers; also why later dense writes of `production-max` take 1.069 of the time of `production-fast` (T724) | #725 |
| #747 | batches of 16 bytes on Linux: slower than mimalloc on all three machines of T725 | #725 |
| #738 | magazine reload without the intermediate write | #747, same code path |

## Checked and not turned into tasks

- Full CI of `5e2c3996b` was not confirmed by the reports: every job passed on that commit, in one of two runs. The release commit needs one complete run (#739).
- Dates in the changelogs, tag and order of upload: already in #739 and #725.
- `aligned_64k` on Windows: the option exists, its additional measurements are used up (T712). No new mechanism is proposed.
- `wild` and `phase` under `production`: price accepted by the owner, the faster variant is in `production-fast`.
- Large blocks from four threads on Windows: closed as NO-GO (P693); needs a new mechanism.
- Iteration over a region with many holes: `slotmap` 1.1.1 does scan the empty tail after the last live value. No user and no measurement asks for a change now.
- Kernels with 16 or 64 KiB pages: no such machine is available; the README says so.
- `realloc` failure, retention limits, second `static`: the reports confirm the tests of the first wave.
