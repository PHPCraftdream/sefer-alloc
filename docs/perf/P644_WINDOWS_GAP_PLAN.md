# P644: beating mimalloc on Windows, what is known and the plan (code reading, nothing measured)

Task #590, ordered by the owner on 2026-12-23. Decisions on the two questions of section 6, delegated by the owner the same day: the verdict reads used memory (peak working set) with peak commit always printed beside it, and commit is a task of its own; success is the Linux rule (upper bound at most 1.10), with a count of the scenarios where Sefer is strictly faster.

All paths are relative to the repository root (main `279105680`).

**Short answer**
1. No Windows timing exists after 26 Nov. By then only four scenarios still lost: `growmix`, `wild`, `regrow` and slightly `grow64`. Most later levers are platform-independent, so measure before writing code.
2. The largest lever I found is 64 KiB pages (`MEM_64K_PAGES`). Page faults dominate Windows kernel time, and Sefer's huge-page gains exist only on Linux. mimalloc does not use this flag either.
3. By peak commit charge, Sefer probably fails the memory rule in three scenarios. That needs an owner decision (section 6).

## 1. What is known

1. Host for all rows: i7-11800H, Windows 10 19045, `production` build. A ratio above 1 means Sefer is slower.

| scenario | wall, J9 (5 Nov) | CPU, P221 (26 Nov) | user | kernel | kernel share of Sefer wall, J9 |
|---|---|---|---|---|---|
| grow64 | 1.137 | 1.070 | 1.281 | 0.757 | 39 % |
| grow1k | 1.049 (tie) | 1.008 (tie) | 0.753 | 1.109 (tie) | 68 % |
| growmix | 1.220 | 1.216 | **1.465** | 0.957 (tie) | 42 % |
| regrow | 1.276 | 1.191 | 0.978 (tie) | **1.449** | 56 % |
| wild | 1.280 | 1.264 | **1.239** | below timer resolution | 12 % |
| phase | 1.038 (tie) | 0.954 | 0.974 (tie) | 0.658 | 7 % |
| large | 1.253 | wall 0.805 | n/a | n/a | n/a |

2. P221 ran under a 10 % CPU cap, so use its CPU ratios, not its wall times.
3. `large` flipped when `large-cache-adaptive` joined `production` (P217).
4. **Changed since, platform-independent:**
   - in `production`: 32-entry own cache, own-segment bank, tile records for blocks of 1 KiB and up, P590/P591 (carve, flush, directory), 64-segment adaptive pool, compact prefix;
   - in `production-fast`: 64-slot magazine, grouped links, issue prefetch, compact bank, `peak-retention`.

**Do the Linux gains carry over?**

| gain | Windows | evidence |
|---|---|---|
| write prefetch | yes | `prefetch_for_write.rs` gates on x86_64 only |
| compact bank, 64-slot magazine, grouped links | yes | no OS gate |
| retention | yes, probably worth more | releasing a touched 4 MiB segment costs about 0.2 ms (`g1_vfree_probe`) |
| huge pages for small segments | **no** | `advise_huge_pages` is a no-op off Linux/Android |
| leaf-chunk pool | **no** | `from_pool` in `leaf_classes.rs` is Linux only |
| sidecar slab | **no** | `SLAB_ADVICE_SUPPORTED` in `small_sidecar_backing.rs` |

## 2. Windows-specific costs, from code

1. **Reserve and commit.**
   - Sefer makes 3 calls per 4 MiB segment: probe, release, reserve+commit (`win_reserve_commit`). That is about 2 µs, so it is not the gap.
   - mimalloc reserves a 1 GiB arena, then commits 64 KiB per small page (`mi_arena_try_alloc_at`, `_mi_prim_commit`), so it makes more calls than Sefer.
2. **Release.** Sefer releases inside the timed window. mimalloc delays purging by 1000 ms (`purge_delay`), so it rarely pays there.
3. **Decommit and reset.** Neither runs on the ordinary small-segment release path. `MEM_RESET` of 4 MiB costs about 68 µs against 205 µs for release.
4. **Page faults.** There is one fault per 4 KiB. mimalloc's kernel time is 1.0 to 1.2 µs per fault (J9). Sefer takes 5 to 10 % more faults in the growth scenarios.
5. **TLS.** Sefer needs 4 dependent loads (`_tls_index`, `gs:88`, slot, `LOCAL`), against 1 on Linux. mimalloc uses a `TlsAlloc` slot: 2 loads and a compare (`_mi_theap_default`). This settles the unverified TLS note in `OPEN_ITEMS.md`.
6. **Win64 frames** (R123 assembly, 1 Nov; the current source has the same shape).
   - The alloc hit path pushes `rsi` and `rdi` and does `sub rsp,40`, only because of two cold arms: first bind, and a non-tail refill call followed by the process-exit null check. That is 8 of 37 instructions.
   - Free saves `rsi` and `rdi` (card 145).
   - Whether cold functions save xmm registers is unknown until the dump.
7. **Inlining without LTO.** Hot bodies are `inline(always)`. Cold calls are direct jumps on Win64 but go through the GOT on Linux, so there is no Windows penalty here.
8. **Clock and locks.** Both allocators use QPC. Sefer reads it on cold paths only, with a stride of 64 for the Large cache. Locks are cold. Neither explains the gap.

## 3. Hypotheses, ranked

Gains marked "est." are my estimates, not measurements.

| # | hypothesis | evidence | expected gain | cheapest refutation |
|---|---|---|---|---|
| H1 | 4 KiB faults dominate growth; 64 KiB pages remove most of them | kernel shares above; Microsoft documents the flag as pageable and allocated on demand | est. ceiling: `grow1k` −40 %, `growmix` and `regrow` −25 %, `grow64` −20 % | probe: faults fall less than 8×, or touch time per MiB falls less than 30 % |
| H2 | releasing segments inside the window | WG-M0 without release: `grow64` 1.285→1.034, `grow1k` 1.182→0.800, `regrow` 1.464→1.147 | already in `production-fast`; smaller now, since `production` keeps 64 segments | `fast/prod` at or above 0.97 in those three |
| H3 | long free path in scattered frees (`growmix`, `wild`) | P220: the excess sits on the judge's read before `free`; on Linux a shorter lane gave 8 to 13 % (P629) | Linux `fast/prod`: `wild` 0.81–0.87, `growmix` 0.87–0.98 | `fast/prod` above 0.95 in both |
| H4 | the alloc frame from cold arms | item 2.6 | est. 1–2 % in `wild`, `phase`, `grow64` | dump shows no saves on the hit path |
| H5 | leaf chunks come from the process heap | 64 heap calls and 64 first-touch pages per full segment | est. up to 3 % | pool on/off A/B |
| H6 | TLS chain | item 2.5 | est. up to 1–2 %; needs new `unsafe` | leave for last |

- **Caveat on H2:** at whole-process level RET-1 kept only 3 to 5 %, with ranges that include no gain. The cost moves to process exit, for mimalloc too.
- **Unknown for H1:** the minimum Windows build, whether a privilege is needed, and whether one fault fills all 64 KiB. Microsoft's page does not say.

## 4. Measurement plan (hosted Windows runners in the fork)

### 4a. G1 series
1. **Arms:** as P638: `prod`, `prod_control`, `fast`, `mi`; judge arm `sefer_default`.
2. **Link order.**
   - `/ORDER` will not work: Microsoft states that LINK cannot order static functions, and the Windows assembly excerpt in the repo shows a core function emitted as static. I know of no `--shuffle-sections` equivalent in lld-link's COFF mode.
   - Instead, use a small linker wrapper that captures the post-LTO objects and rewrites each 8-byte section name `.text` or `.text$mn` to `.text$xy`, with `xy` seeded. The PE format defines that linkers sort by the suffix after `$`.
   - This also avoids recompiling: 2 builds, then 24 relinks. **The wrapper is untested; prove it in the trial.**
   - Check the order from `/MAP`. File hashes differ anyway because of timestamps, so they prove nothing.
3. **Launch order:** a 4×4 Williams square, twice per round, so each arm follows every other arm equally often. The previous process affects how many zeroed pages are free.
4. **Size:** 7 scenarios, 12 rounds, 2688 launches.
5. **Runner script:** Python, not Bash. After each exit read `GetProcessTimes`, `QueryProcessCycleTime` (the normal timer has 15.6 ms steps) and `PeakPagefileUsage` from the process handle. The judge already reports peak and end working set.
6. **Host classes:** unknown for Windows. First run 10 census jobs that record only CPU, OS build and image. Stop classes are those with at least 20 % share.
7. **Rules, frozen before data:**
   - time passes if the upper 95 % bound is at most 1.10 in each of the first three valid jobs of a class;
   - anchor `prod_control/prod` within [0.94, 1.06];
   - memory violation: ratio above 1.10 and more than 64 MiB, on peak working set, with peak commit reported beside it;
   - stop at three valid jobs per stop class, or 30 dispatches;
   - one trial, never evidence. If its half-widths exceed 5 %, add rounds before freezing.
8. **Job time:** about 23 min of timed work at J9 speeds, 5 to 10 min of process start and exit, 10 to 15 min of builds. Expect 45 to 55 min; timeout 150.

### 4b. Profile job
1. The Windows 2025 image list includes the Windows Performance Toolkit; the job must check for `xperf`.
2. **Risk:** a still-open runner issue reports traces with no CPU samples on an EPYC 7763 Windows host. Step 1 is therefore a 5-second spin that must yield samples.
3. **If samples work:** repeat P220 (`PROC_THREAD+LOADER+PROFILE`, line tables, `docs/perf/p220/xperf_lines.mjs`). Add `VIRT_ALLOC` and demand-zero fault stacks, plus Microsoft's public kernel symbols for the kernel split.
4. **If not:** the fault and `VirtualAlloc` events should still work. Add a parent process that suspends the thread every 1 ms and reads its instruction pointer. Take the user/kernel split from process times.
5. **Hardware counters:** expect none; the job should record the `xperf -pmcsources` output.

### 4c. Static assembly job
1. Run `llvm-objdump -d -r` on the objects the wrapper captured. They have symbols; the final `.exe` does not. Count saves from `llvm-readobj --unwind`.
2. **Sefer:** `a_alloc`, `a_dealloc`, `refill_magazine_miss`, `free_magazine_full_fast`, `free_magazine_park`, `flush_class_internal`, `find_segment_with_free_impl`, `try_carve_batch`, `lane_*`.
3. **mimalloc:** `mi_malloc_aligned`, `mi_theap_malloc_aligned`, `_mi_page_malloc_zero`, `mi_free`, `_mi_malloc_generic`, `mi_page_free_list_extend`.
4. For the hit path to the first `ret`, on Windows and Linux: instructions, saves, branches, loads and stores. Also require `prefetchw` inside `a_alloc` of the fast build, which replaces P638's Callgrind check.

### Reuse
- **As is:** `docs/perf/p638/p638_tools.py` with `p626_slot_tools.py`, `p626_cells.py`, `p627_tools.py` (reducer, cell rules, packer; override arms, order, classes and the exec check).
- **As templates:** `.github/workflows/p638_slot.yml`; `mt-bench.yml` (Bash on Windows); `docs/perf/p218/run_ab.mjs`; `examples/g1_vfree_probe.rs`.

## 5. Fixes in order, and stages

| order | fix | place | bundle |
|---|---|---|---|
| 1 | 64 KiB pages for **small segments only**, via `VirtualAlloc2` with 4 MiB alignment, resolved at run time and switched off after the first refusal | new function in `crates/platform/aligned-vmem/src/os/windows.rs`, a `Segment` constructor in `crates/platform/sefer-platform/src/os.rs`, called from `.../alloc_core_small/reserve.rs` | `production`, if peak working set holds |
| 2 | move first bind, refill miss and the null check into outlined tail calls | `global_alloc.rs`, `tls_heap.rs`, `hot.rs` | `production`; also helps Linux |
| 3 | leaf pool on Windows, on 64 KiB pages | `leaf_classes.rs`, `leaf_slab.rs` | `production` if end memory is accepted; the slabs are never returned |
| 4 | page-sized Large commit (`exact-span-large`) | existing feature | memory fix; own decision |
| 5 | 64 KiB pages for Large spans | Large reserve path | `production-fast`; sparse blocks would use more memory |
| 6 | TLS slot | `tls_heap.rs` | only if the rest falls short |

**Stages for the executor**
1. **S0, probes, one workflow:** CPU census; ETW check; static dump; a `va2_64k` shape in `g1_vfree_probe.rs`. The probe reports touch time per MiB, fault count, error code without extra privileges, and whether a 4 KiB-aligned `MEM_DECOMMIT` inside the region works. Done when H1 and H4 are kept or dropped by the table's rules.
2. **S1, series:** linker wrapper with self-test, Python runner, design file with frozen rules, one trial, then the series on unchanged code. Done at the stop rule.
3. **S2, profile:** only for scenarios that fail S1.
4. **S3, fixes:** one pull request per fix, in table order. Each needs an activation counter, the 4c dump before and after, and a paired Windows A/B. Fixes 2 and 3 also need the Linux gates.
5. **S4:** a new confirming series on the final code. Never reuse S1 data for the verdict.

## 6. Questions for the owner

1. **Which memory number decides on Windows?**
   - **Context:** Windows counts memory a program actually uses (working set) and memory it has been promised (commit). Sefer asks for large blocks in 4 MiB units. I replayed the judge's exact operation stream; it reproduces the recorded operation counts of `wild` and `phase`. This is a model, not a measurement:

   | scenario | promised for large blocks, 4 MiB units | same blocks, 64 KiB units |
   |---|---|---|
   | `wild` | 1108 MiB | 239 MiB |
   | `phase` | 1452 MiB | 206 MiB |
   | `large` | 1636 MiB | 1309 MiB |

   - **Options:** (a) judge used memory only, as on Linux; (b) judge both.
   - **Recommendation:** (a) for the verdict, with promised memory always printed next to it and fix 4 as its own task.
2. **What counts as success?**
   - **Options:** (a) within 10 % of mimalloc, the Linux goal; (b) faster than mimalloc in every scenario.
   - **Recommendation:** (a) as the verdict, plus a count of scenarios where Sefer is strictly faster. With (b), noise alone could fail a scenario that is really equal.

**Sources:** [VirtualAlloc2](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualalloc2), [/ORDER](https://learn.microsoft.com/en-us/cpp/build/reference/order-put-functions-in-order), [PE format](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format), [runner issue 2379](https://github.com/actions/runner/issues/2379), [Windows 2025 image](https://github.com/actions/runner-images/blob/main/images/windows/Windows2025-Readme.md) (seen only as a search excerpt).
