# Plan: beat mimalloc in every scenario (2026-12-06)

Status: working plan, owner-requested. It lists the scoreboard as measured today, the causes found, the workstreams with their next step and their kill criteria, and the rules every change passes through. Figures are quoted from the committed reports named in each row; nothing here is a new measurement.

**Кратко по-русски.** Цель: Sefer быстрее mimalloc в каждом сценарии на hosted CI (AMD и Intel, THP `madvise` по умолчанию и отдельно `always`), без худшей памяти. Сейчас: выигрываем `large`, small direct и churn почти везде; `larson` и `mstress` (локальные адаптации) — паритет, значимо лучше только mstress T=1; проигрываем G1 (`growmix` 1,311, `wild` 1,270, `regrow` 1,265, `grow64` 1,192, `phase` 1,130), copied-realloc на AMD, `alloc_zeroed` 1 MiB fresh, realloc x1.25 на AMD. Причины найдены для двух групп (первое касание страниц 4 KiB, не подсказанный primordial-сегмент), для G1 нужен профиль времени и ассемблер (задача #320). Сравниваем пока только с mimalloc (и System); другие аллокаторы отложены.

## 1. Goal and what counts as a win

1. **Goal:** `sefer-alloc` is faster than mimalloc in every scenario, in time per operation or process CPU, without a worse peak resident set.
2. **Win:** ratio Sefer / mimalloc below 1 with the 95% interval below 1. **Parity:** the interval contains 1. **Loss:** the interval is above 1.
3. **Where:** the hosted Linux CI hosts that the pool gives (AMD EPYC 9V45, 9V74, 7763; Intel Xeon 8370C, 6975P-C, 8573C), system THP `madvise` (the hosted default) as the primary mode and `always` as the second. A win must hold on every host type measured; a host-dependent result is reported per host.
4. **Memory:** peak resident set no worse than 1.10 of mimalloc's in the same scenario unless the owner accepts a stated trade-off; resident-set floor and start time of an idle process are measured for any change that touches huge pages.
5. **Comparison set for now:** mimalloc and `System` only. jemalloc, snmalloc, tcmalloc, rpmalloc, ferroc, talc and dlmalloc are deferred (section 7).

## 2. Scoreboard as measured

| Area | Sefer / mimalloc | Source | State |
|---|---|---|---|
| G1 `growmix` | 1.311 (process CPU) | P292, AMD 9V45, scale 1 | loss |
| G1 `wild` | 1.270 (0.925 at scale 0.25) | P292 | loss, depends on heap size |
| G1 `regrow` | 1.265 | P292 | loss |
| G1 `grow64` | 1.192 | P292 | loss |
| G1 `phase` | 1.130 | P292 | loss |
| G1 `grow1k` | 1.030, interval contains 1 | P292 | parity |
| G1 `large` | 0.679 | P292 | win |
| small direct, churn, churn_write | faster in 11 of 12 cells; loss `direct` 16 B 1.146 | P308 | mostly win |
| remote-free owner phase | equal or faster except 64 x 64 (1.084) | P308 | mostly win |
| MT macro `larson`, `mstress` (local adaptations), T=1 and T=4 | larson 0.937 [0.839; 1.047] and 0.878 [0.745; 1.036]; mstress 0.767 [0.740; 0.796] and 0.897 [0.795; 1.012] | P308, AMD EPYC 7763 only (an Intel 6975P-C pilot reported 0.793 to 0.821, raw data not committed) | point estimates favour Sefer; only mstress T=1 excludes 1, the other three are parity; sizes, T up to N and seeds to extend (#321) |
| `alloc_zeroed` and aligned | faster or at par in 13 of 14 cells; loss `alloc_zeroed` 1 MiB fresh 1.139 [1.111; 1.169] | P311 | one loss |
| realloc x2 chain to 4 MiB, warm, default | about 2.4 on AMD (gate 4.3 to 5.2 in P314); absent on Intel 8370C | P314, P315 | loss on AMD |
| realloc x2 chain, `huge_page_mode` Always, 1 MiB minimum | 1.244, 0.852, 1.189 warm; 1.4 to 2 times faster than default | P315 | not shipped, price unmeasured (#316) |
| realloc x1.25 chain (64 B to 96256 B), cold | 1.388, 1.543 on AMD; 0.735 on Intel 6975P-C; 0.684 on Intel 8370C | P313, P315 | loss on AMD, win on Intel |
| Large no-hugepage policy under THP `always` | time 0.750, 0.861, 0.726 of base; peak RSS 1126 to 123, 1016 to 316, 1261 to 732 MiB | P303 | shipped (PR 394) |

## 3. Causes established so far

1. **First touch of fresh 4 KiB pages.** In the x1.25 chain Sefer takes 143 minor faults against one for mimalloc, whose working set sits on one huge page. On three AMD hosts the 143 small touches cost 1.24, 2.07 and 3.03 times the gap to mimalloc (1 138 to 1 622 ns per touch) and are 0.79 to 0.90 of the Sefer chain on all four hosts (P318). The Intel inversion is not explained by it (mimalloc's chain is the slow one there, cause open).
2. **Unhinted primordial small segment (source reading, not measured).** `bootstrap::primordial()` reserves the first small segment without advice and uses it as `small_cur`, so the default `huge_page_after_segments = 1` never covers the first 4 MiB; the x1.25 chain lives there (`docs/research/318_small_segment_thp_hint.md`).
3. **Large blocks of 1 to 2 MiB** cannot be advised by the present policy (`ThpAdvice::extent` advises only the 2 MiB-multiple prefix), which is the `alloc_zeroed` 1 MiB and copied-realloc faults (P313 to P315).
4. **G1 growth scenarios:** simulated last-level read misses are concentrated in a few functions (`find_segment_with_free_impl`, `flush_class_internal`, `lane_bank_chance`, `lane_second_chance`, `try_drain_freelist_batch`), but instructions explain the gap only in `grow64`; in `regrow` and `phase` Sefer executes fewer instructions and is slower. No hardware counter exists on the hosted runners (P292).
5. **Already rejected, do not repeat without new evidence:** hot-segment state mirror S1 (perf gate red, up to +19.6% on one bench, PR 386 closed), segment-metadata coloring (opt-in only, P300), pool retention arms (no effect on `phase` and `wild`, P307), leaf-only carve (measured NO-GO).

## 4. Workstreams

| # | Workstream | Task | Next step | Win criterion | Kill criterion |
|---|---|---|---|---|---|
| W1 | First touch and THP | #319 (primordial hint), #316 (price of a lower `huge_page_block_min_bytes`) | measure lever G on the slot: x1.25, z1m, wild, phase, grow, large, idle-process floor and start time, three arms (base, lever, mi) | criteria fixed in the reducer before data: x1.25 time of lever at most 0.8 of base on AMD and not worse than 1.03 on Intel; G1 time ratio at most 1.03; peak RSS at most 1.10; idle floor at most 2.1 MiB and start at most 100 us | any criterion violated; then record the NO-GO |
| W2 | G1 growth, wild, regrow, phase | #320 (profiling), then code | run the profiling slot (cpu-clock flamegraph, differential flamegraph, `perf annotate`, Callgrind per instruction, `objdump` of the top 8 symbols per scenario), read the hot instructions of the named functions, propose levers | scenario ratio interval below 1 on the primary host, no regression elsewhere | the profile shows no function-level concentration, or every lever fails the perf gate |
| W3 | Realloc | after #316 and #319 | decide the default minimum with the resident-set price; copy path of large reallocs | x2 chain at or below 1.00 warm on AMD | price above the owner's limit |
| W4 | `alloc_zeroed` 1 MiB | after W1 | blocks of 1 to 2 MiB need another construction (advise the whole reservation or shared huge-page-backed spans); unscheduled | `alloc_zeroed` 1 MiB fresh below 1 | resident-set price too high |
| W5 | Standard benchmark suite against mimalloc | #321 | inventory and executable plan; first batch of three or four benches (candidates: cache-scratch and cache-thrash, xmalloc-test, sh6bench or sh8bench style, glibc-simple and thread, malloc-large, alloc-test, rptest); seeded random mixes with a sweep over seeds | every loss (ratio above 1.03, interval above 1) goes to W2's profiling pipeline | none |
| W6 | Correctness hygiene | #309 | next natural failure reads the diagnostics context (note 309, section 5) | card 295 closed on evidence | none |

## 5. Rules every change passes through

1. Measurements and tests run on GitHub CI only; locally only `cargo check`, `cargo clippy`, `rustfmt` and cargo-free scripts; every cargo command with `capc 10`.
2. Raw per-sample data first, tables derived by one committed script with `--check`; every judge prints the requested and the resolved configuration and a mechanism-activation oracle; the entry point under test is named (direct `GlobalAlloc` calls, not `#[global_allocator]`, unless stated).
3. A loss is analysed with the profiling pipeline of W2 (flamegraph, differential flamegraph, annotated hot instructions, disassembly) before a lever is designed; a lever is measured on a throwaway measurement branch with a preregistered criterion before any product change.
4. A product change uses the `perf(runtime)` or `perf(opt-in)` prefix, passes the perf gates and the ghost zero-cost check, carries `Invariant-Check` trailers where a ghost rule applies, updates the CHANGELOG and the open-items cards in the same change, and is verified on the landing SHA. A change that touches `Cargo.toml` also needs the EV-1 reverify (label `gate-run`) after its last code push.
5. No force-push, no version bump, no release; a measurement branch and its worktree are deleted after its report merges.

## 6. Owner decisions that are pending

1. Lower the default `huge_page_block_min_bytes` (8 MiB) to 2 or 4 MiB: needs the resident-set price of #316.
2. Advise the primordial small segment by default (up to 2 MiB more resident per process and about 53 us at start on the P318 host): needs #319.
3. How much memory a speed win may cost, per scenario (default proposal: 1.10 of mimalloc's peak).

## 7. Deferred

1. **Other allocators.** Verified on crates.io on 2026-12-06: `tikv-jemallocator` 0.8.0 (C jemalloc, maintained), `snmalloc-rs` 0.7.6 (C++ snmalloc, maintained), `tcmalloc` 0.3.0 (2019, abandoned), `rpmalloc` 0.2.2 (2021, stale), `mimalloc` 0.1.52 (C); pure-Rust but not ports: `ferroc` (mimalloc-inspired, nightly, last release 2024), `talc` 5.2.0, `dlmalloc` 0.2.14. Adding any of them as a dev-only arm changes `Cargo.toml` and needs the EV-1 reverify; the owner postponed it.
2. **Installed `#[global_allocator]` path, THP `always` as a primary mode, other host types** beyond the six listed.

## 8. Risks

1. Hosted virtual machines: nested paging makes a fault dearer than on bare metal, and the pool gives a random host type per dispatch; every result carries its host class and several dispatches are needed for a host-class claim.
2. mimalloc itself varies by host (its cold x1.25 chain takes 288 804 ns on the Intel 8573C against 113 622 ns on the AMD 9V45); a ratio is a property of the pair on a host, not of Sefer alone.
3. Overfitting to the judges: the `wild` gap depends on the heap size and the seed (P292); every random mix is reported over a sweep of seeds with the seed, the scale and the checksum printed.
4. The trade between speed and resident set under THP: every huge-page lever is priced on the sparse-touch scenarios (`wild`, `phase`) and on an idle process before it is proposed.
