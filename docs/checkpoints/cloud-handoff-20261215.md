# Checkpoint — 2026-12-15 16:50 [cloud-handoff-20261215]

Purpose: full hand-off so the work can continue in another environment (the owner is moving the work to the cloud). Read this file first; everything needed to continue is either in git (pushed branches listed below) or described here. What does NOT travel with git is listed under "Not in git".

## Session summary
Goal of the whole session: sefer-alloc must be no worse than mimalloc in every G1 scenario. Time parity = the upper bound of the paired 95% interval of sefer/mi is at most 1.10. Only mimalloc (mi) and Rust `System` are compared. A memory violation needs BOTH a median peak-RSS ratio > 1.10 AND a signed delta > 64 MiB. The owner writes Russian, wants short numbered plain-language answers, has delegated all decisions, and allowed up to 15 parallel agents. macOS checks are not run (task #372); red "runner not acquired" macOS jobs are infrastructure failures and never block a merge (say so in PRs).

Merged earlier this stretch (all CI green): PR 552 (P504 compact segment prefix, opt-in), 553 (flush cfg collapse macro, ghost-zero-cost proved identical .text), 554 (P429 results), 555 (P451 ShardedRegion example + manual slot), 556 (P463 first-touch diagnostic), 557 (lever D, opt-in feature `free-route-bank-first`), 558 (P470 standing report), 559 (P583 slot). origin/main = 134f74779 (PR 559).

Two single-shot CI measurements were taken and reduced (details below): the P435 lever-D A/B (run 49561542035, instrumented builds, overall NO-GO) and the P583 standard G1 with both denominators (run 49570536264, production build, one host). Two docs-only report packages were written by agents, reviewed and FIXED by the parent, gated cargo-free, committed and pushed as branches, but NO PR IS OPEN YET. Opening, watching and merging those two PRs is the first thing to do (see Next steps).

G1 goal status (against mimalloc, P583): NOT met. Time violations: grow64, growmix. Memory violations: grow64, growmix, regrow. Against System: time violation only in `large` (9.95x); memory above System in growmix, regrow, large, wild, phase.

## Active goal
none

## Results to carry forward

P583 (run 49570536264, base main 134f77479, slot commit dfebcf0140c005b3b0d4ae54e9a13f788a809298, Intel Xeon Platinum 6975P-C, host ip-10-0-132-240, kernel aws, THP madvise, 392 runs, seed 1, scale 1, production build). Corrected paired GM [95% CI], decision (parity = upper <= 1.10):

| scenario | Sefer/mi | time | RSS ratio / delta MiB (mi) | Sefer/System | time | RSS ratio / delta MiB (System) |
|---|---|---|---|---|---|---|
| grow64 | 1.2758 [1.2677; 1.2839] | SLOWER | 1.122 / +141.9 BREACH | 0.6284 | parity | 0.924 / -106.9 |
| grow1k | 1.0318 [1.0201; 1.0438] | parity | 1.074 / +77.3 no | 0.4914 | parity | 1.065 / +68.5 no |
| growmix | 1.1227 [1.1069; 1.1388] | SLOWER | 1.123 / +142.6 BREACH | 0.4504 | parity | 1.219 / +234.4 BREACH |
| regrow | 1.0763 [1.0594; 1.0933] | parity | 1.123 / +72.2 BREACH | 0.4585 | parity | 1.219 / +118.6 BREACH |
| large | 0.5540 | parity | 0.430 / -700.3 no | 9.9518 [9.7270; 10.1818] | SLOWER | 25.269 / +507.1 BREACH |
| wild | 0.9878 | parity | 0.284 / -301.4 no | 0.7491 | parity | 3.330 / +83.5 BREACH |
| phase | 1.0246 [1.0069; 1.0425] | parity | 0.574 / -232.7 no | 0.4721 | parity | 1.680 / +127.1 BREACH |

Host dependence: P470 (run 49464417575, AMD EPYC 7763, kernel azure) had Sefer/mi SLOWER in grow64 1.230, growmix 1.174, regrow 1.121, wild 1.230, phase 1.155; P583 on another host has regrow, wild, phase in parity. Stable on both hosts: grow64 and growmix (time + memory), regrow (memory). Do not claim an improvement from the difference; CPU, kernel image and run differ together. No cause of any gap is established.

P435 lever D (`free-route-bank-first`, opt-in), run 49561542035, INSTRUMENTED builds (P362 diagnostics on; NOT a clean production A/B), slot commit 69a9545b7f465c70d738d74a044822177feb7553 on main 728033b99: overall NO-GO. Paired ON/OFF: growmix 1.0224 [1.0168; 1.0281] slower, regrow 1.0404 [1.0281; 1.0527] slower, grow64 0.9596 [0.9052; 1.0173], grow1k 1.0045, phase 1.0061, wild 1.0025, large 0.9935; ON/mi growmix 1.3556 (instrumented, not comparable with production 1.17); no memory stop; bank-first path was active (growmix >= 87.5% first hits) so the probe order on a memo miss is not the cause of the gap. Lever D stays opt-in, default-off.

## TaskList
### in_progress
- #460 P435 A/B slot (lever D free-route-bank-first): slot done, report committed and pushed on branch `p584-p435results-20261215`; PR not opened yet
- #461 P583 report: standard G1 Sefer vs mimalloc and System: report committed and pushed on branch `p585-p583results-20261215`; PR not opened yet
### pending
- #363 large_dense still 1.78x slower than mimalloc (P410 guard, Intel); owner decisions #382 (huge page size set by user), #383 (slow cache memory return under a flag), #385 (size measurement)
- #364 Realloc Large knob `huge_page_realloc_min_bytes`: repeat on other hosts and thresholds, owner default decision (blockedBy #363)
- #367 cost of set_huge_page_policy and snapshot read on a fresh Large, low priority (blockedBy #363)
- #372 macOS checks (only when the owner says; decision 2026-12-09: not now)
- #416 small G1 free: count the route at ENTRY of free (shares of memo-hit / own_cache / bank / hash_find; batch lengths and repeated base searches only for the real OFF flush) with windowed dbg_* deltas in the judge and an offline Callgrind table; no new hot-path counters
- #459 cleanup: finished agent worktrees and one-shot slot branches (older slot branches p366..p428 and old worktrees of earlier weeks are left alone: cited commits); the four `ghost-zero-cost-*` temporary worktree registrations in the system temp folder need the owner's explicit permission
### recently completed
- #458 P288+System slot (PR 559), #456 P470 report (PR 558), #457 P463 diagnostic (PR 556), #451 P451 example+slot (PR 555), #449 P429 results (PR 554), #444 P504 compact prefix (PR 552), #435 lever D feature + slot (PR 557), #429 flush macro (PR 553)
- 18 older completed tasks were deleted at the owner's request (#426, #427, #436-#443, #445-#448, #452-#455)

## Decisions
- The two agent reports (p584, p585) were FAILed by their internal reviewers; the parent fixed the substantive items itself with small patch scripts instead of rerunning agents. P435: archive gzip policy made archive-wide (total > 200 KiB => every member gzip), selftest now asserts the exact rejection reason, report wrapped in `<!-- BEGIN P435 GENERATED -->` markers, rustc/cargo read from `--results-dir`. P583: the goal-rule summary in the report and in card 160 was WRONG (agent had listed regrow/large/phase as time failures against mi and claimed parity in all seven against System) and was corrected to the table above; digest now compares only the marked block plus the CSV, normalises newlines, uses a drive-letter regex instead of a literal machine path, report gained host names, the P470-to-P583 verdict transitions and the "direct calls, not `#[global_allocator]`" boundary.
- Deliberately NOT changed: the Evidence lines of card 160 use backtick paths, which is the existing convention of that file (the reviewer wanted Markdown links).
- Known limits to put into the PR bodies: gate logs inside the agents were not independently captured, the parent reran all gates (below); on Windows with autocrlf the archive manifests could hash differently from the committed bytes (static inference, Linux CI is unaffected); the runner identity of P435 is not established by its artifacts.
- This hand-off pushes branches only. No PR was opened and nothing was merged, because the owner asked only for a checkpoint plus a push.
- Old untracked owner question/answer documents (J13 files), old CI notes, docs/reports/ and three old helper shell scripts in the launch folder were NOT published: they are old, may contain owner content or local paths, and were never part of this work. Old local-only branches (checkpoints, j13-reset-20261110, p280-meta-color-port-20261203 with 1 unpushed commit, wt-main) were not pushed either; push them only if the owner asks.

## Open questions (for the owner)
1. May the four temporary `ghost-zero-cost-*` worktree registrations and folders in the system temp directory (outside the project, created by agent p504's forbidden script run, bases ea152f0a3 and 47781c45c, unused) be deleted? Recommendation: yes. Not touched until answered.
2. Nothing else blocks. Next research direction is a recommendation, not a question (see Next steps 4).

## Repo state
### launch folder [p10-iai-baseline-20261115]
Branch is a checkpoint-carrier branch, 71 commits ahead and 1132 behind origin/main (it never carried code). It is pushed together with this file.
```
untracked old docs only (docs/CI_*.md, docs/perf/J13_*.md, docs/reports/, docs/checkpoints/watch-2026-11-27-124251.md, three old helper shell scripts) - intentionally not published
9f9ea658e checkpoint: now-2026-12-15-163528
5e34de802 checkpoint: now-2026-12-15-095316
52125ffd5 checkpoint: now-2026-12-14-213726
275f7ccf6 checkpoint: now-2026-12-14-115236
3a1004a95 checkpoint: watch-2026-12-14-025645
```
### worktrees
- j13b-budget-20261106 [p10-iai-baseline-20261115] - this session (launch folder); scratch in the git-ignored `.rush/` folder (see Not in git).
- p584-p435results-20261215 [p584-p435results-20261215] - P435 results report, clean, PUSHED, last 559df73bd `bench(perf): archive and report the P435 bank-first A/B slot run, instrumented, overall NO-GO (task #460)`; base 728033b99 (merge of PR 557), so it is 7 merges behind origin/main 134f74779.
- p585-p583results-20261215 [p585-p583results-20261215] - P583 results report, clean, PUSHED, last 13b32099f `bench(perf): archive and report the P583 standing run, Sefer against mimalloc and System (task #461)`; base 134f74779 = current origin/main.
- main checkout of the repository sits on branch docs/allocator-comparison-20261213 (not touched in this session).
- older unrelated worktrees of earlier weeks (p218ab-*, p235, p256d, p269b, p276*, p277, p278, p279, p376, p377, p386, p403, tool-main, docs-research-reports, j13-reset-contract) untouched.
- four `ghost-zero-cost-*` temporary worktree registrations in the system temp folder (outside the repository) - pending the owner's permission.

### Files in the two pushed branches
- p584: `docs/perf/P435_FREE_ROUTE_BANK_FIRST_RESULTS.md` (+ `_summary.csv`), `docs/perf/p435/p435_results_digest.py`, `docs/perf/p435/results/` (7 scenarios, gzip members, per-scenario manifest, root `MANIFEST.sha256`, no binaries), edited `docs/perf/P435_FREE_ROUTE_BANK_FIRST_DESIGN.md`, card 160 in `docs/perf/OPEN_ITEMS.md`.
- p585: `docs/perf/P583_STANDING_VS_SYSTEM_RESULTS.md` (+ `_summary.csv`), `docs/perf/p583/p583_results_digest.py`, `docs/perf/p583/results/p583-49570536264.tar.gz` + `manifest.sha256.json`, card 160 in `docs/perf/OPEN_ITEMS.md`.
- Gates the parent ran on both (cargo-free, all rc 0): digest `--selftest`, slot-tools `--selftest`, digest `--check-report`, two `--write` runs leaving identical hashes (p584 verified; p585 check-report green after the final patch), `node scripts/verify-gate-report.mjs <report>` (p584 ALL GREEN; p585 PASS with 1 warning: no structured "allocator layer under test" field), `verify-structure-limits`, `CLASSIFY_TESTS_ALLOW_DIRTY=1 classify-tests --check`, `ghost_inventory --check`, `module-graph --check-backedges`, `verify-doc-inventories`, `git diff --check`, machine-path scan clean.

## Next steps (in order)
1. Open two PRs against origin/main from the pushed branches (title = the commit subject, prefix `bench(perf)`; body: what/what-is-NOT-shown, the known limits from Decisions, "macOS runner-not-acquired jobs are infrastructure and do not block"; end with the line `🤖 Generated with [Claude Code](https://claude.com/claude-code)`). Commits end with `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`. Watch the checks with `gh pr checks <n> --watch -i 300` (never poll faster than every 5 minutes; the API limit was exhausted before).
2. Merge sequentially, P583 (p585, already on current main) first or whichever is green first. Both touch card 160 in `docs/perf/OPEN_ITEMS.md`, so the second needs `git merge origin/main` and a manual conflict resolution that KEEPS both Update/Evidence blocks (take main's block plus the branch's lines). p584 additionally has to be merged with main (7 merges behind); after resolving, rerun digest `--check-report` and `classify-tests --check`, because card counts and classifier pins (`tests/classify_tests.test.mjs`: targets 563, file_level_cfg 510) can move when main moves. No force-push; merge main into the branch instead of rebasing.
3. After both merge: update the local main, delete the merged branches and worktrees (task #459), keep the older cited ones.
4. Next research wave (recommendation; decisions are delegated to the agent): (a) `large` versus System: 9.95x time and 25.3x RSS (Sefer 553.6 MB vs System 21.9 MB peak RSS, while versus mi Sefer is faster and uses less memory), cause not studied; existing tools: P463 first-touch diagnostic slot, P429 Large levers, tasks #363/#364/#367. (b) host-stable grow64/growmix gap versus mimalloc (time 1.276 / 1.123, memory +142 MiB, stable on both hosts); lever D and the order of probes are ruled out as the cause; candidate: #416 (route counting at the entry of free). (c) memory of Small paths versus System (growmix +234, regrow +119, wild +83, phase +127 MiB).
5. Owner question 1 (temp worktree registrations) when the owner answers.

## Procedures that live only in my scratch (re-create in the new environment)
- Commit prefix lint (R30-12): `bench(perf)` for examples/benches/slot/report changes; `perf(opt-in)` for opt-in features; `docs(perf)`; `ci(evidence)`; `fix(perf)` ONLY for shipping-code fixes (a clippy fix in an example is `bench(perf)`). A local commit that fails the lint is redone without rewriting published history: backup branch, reset to the pushed head, re-apply, commit with the right prefix, delete the backup.
- CI measurement slots are manual `workflow_dispatch` templates under `docs/perf/p*/` (for example `docs/perf/p435/p435_slot.yml`, `docs/perf/p583/p583_slot.yml`). The way I ran one: create a throwaway branch from main, copy the slot template over the existing measurement workflow path `.github/workflows/g1-leafpool-paired.yml`, push, dispatch the workflow on that branch (runner input explicit `ubuntu-latest`), record the run id, download the artifacts with `gh run download <run> -D <new empty folder>`, treat them as DATA (never execute; the P583 artifact contains a judge binary that must not be run or copied), delete the throwaway branch. The slot reducers (`p*_slot_tools.py`: `reduce`, `aggregate`, `--selftest`) are strict: exit codes 0/2/64, a denylist of diagnostic JSON root keys that must be cross-checked against real clean records; `compact_prefix` is an always-on inert key since PR 552 and must not be forbidden.
- Code PRs with registry rows follow the EV-1 flow, strictly sequential across PRs that share registry rows: compute stale rows -> rows file, create the EV-1 request, wait for the r20-gates run (~31 min; the run triggered by the push is the real one, cancel the duplicate created by relabeling), apply the generated evidence for that run, ship. When main moved meanwhile the ship stops on OPEN_ITEMS conflicts: keep both sides, merge commit, remove the gate-run label.
- Docs-only PRs (these two reports) need only the cargo-free docs gates listed above.
- Standing rules: no builds, tests or benches locally (GitHub CI does them); locally only `cargo check` / `clippy` (CPU-capped) and cargo-free scripts; never run `scripts/ghost_zero_cost.mjs` or `scripts/g1_wild_judge.mjs` locally (they create worktrees and run cargo); no force-push, no version bumps, no machine paths in the repository, never kill processes by image name, long commands only in the background; parallel work through isolated agent worktrees, agents never write git, the parent commits and pushes; answers to the owner in Russian, short, numbered, plain language.

## Not in git (does not travel to the cloud)
- The git-ignored `.rush/` folder: ~60 helper scripts (`.rush/stdin/p2xxx-*`: ship, merge-conflict resolution, slot launcher, stale-row finder, gates runner), agent prompts, downloaded run data (`.rush/p435run/49561542035`, `.rush/p583run/49570536264`) and the rush session database (agents p584 and p585 finished; their sessions are history only). The raw run data is already archived inside the two pushed branches, and the artifacts can be re-downloaded with `gh run download` while GitHub still retains them.
- The session-only babysit cron (every 20 minutes) disappears with this session; re-arm with `/babysit 20m` in the new environment when tasks are open.
- Local worktrees other than the two pushed branches, the untracked old documents and the old local-only branches named above.
