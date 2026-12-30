# Plan: findings of the ten reports of 2026-12-30 (commit `6be400e21`)

Ten read-only reviews (#45 to #54) of `main` at `6be400e21`. Every finding below was checked against the code before it became a task. The reports themselves are not in the repository.

## What was found

- **No new defect in the allocator.** The known defect P1-box (card 164) stays open and described; the owner accepted it for 0.3.0.
- **Several promises in the documents are wrong.** They go before the release, because the text packed into a published crate cannot be changed afterwards.
- **A few checks prove less than they seem to.** Also before the release.
- **Three questions need measurements.** They do not hold the release.

## Wave A: before the release

| Task | What | Waits for |
|---|---|---|
| #728 | `ghost-lint` as a crate of its own | CI |
| #534 | evidence registry is current again | #728 |
| #729 | configuration reference: wrong promises about `peak_retention_bytes`, conflict counters, `resolved_large_region()`, features of another system, `hardened`, `huge_page_mode(Off)`, address space of the cache | |
| #730 | tests of the reference: bundles through the real `Cargo.toml` links, whole recipes, behaviour with two configurations | #729 |
| #731 | `sefer-region`, `sefer-concurrent`: creation does allocate, async hazards, ratios in the README, types missing from the facade | |
| #732 | `aligned-vmem`: status of ARM64 Linux, with its own tests on an ARM64 machine; wording about memory | |
| #733 | README: how the comparison table is computed, conditions of the old Large numbers, table check in CI | #729 |
| #734 | CI: optimized tests of the bundles without test features; Rust 1.88 for four crates that declare it | #732 |
| #735 | packed crates used by a foreign project on Rust 1.93 | #728, #734 |
| #739 | changelog dates, evidence rows aged by the wave, full CI on the final commit | all above |

#729, #731 and #732 touch different files and can run at the same time. #732, #734 and #735 all edit the CI files, so they go one after another.

## Release

| Task | What | Waits for |
|---|---|---|
| #672 | empty packages for the new names, then trusted publishing | the owner |
| #725 | upload in dependency order | #672, #739 |

## Wave B: after the release, measurements

| Task | What |
|---|---|
| #736 | whole exchange cycle with thread exit, and how soon a returned block is issued again (card 315) |
| #737 | Large blocks after growing buffers, and the memory that remains |
| #738 | magazine reload without the intermediate write; the timings T723 did not take |

Rules are fixed before the data, as always. #738 starts with the machine code: if the compiler already removes the write, the task ends there.

## Checked and not turned into tasks

- The contradiction at the start of the README section "Performance" is already fixed by the release statements (#725).
- The changelog headings say `(unreleased)`: known, the date is set on the release day (#739).
- Linux kernels with 16 or 64 KiB pages, NUMA with two sockets: no such machine is available. #732 states it as a limit of what was checked.
- Merging `production-max` into `production-fast`: decided against by the owner on 2026-12-29; the reports agree.
- Changes of the containers for speed: no user and no measurement asks for them.
