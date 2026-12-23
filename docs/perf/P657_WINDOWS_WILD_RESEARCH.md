# P657: where `production-fast` loses `wild` to mimalloc on Windows

Task #590, 2026-12-23. Read-only research: nothing was built, run or dispatched. Paths are relative to the
repository root, tree `p656-win-64k` (`4d1a2f7f1` plus later bench commits). "7763", "9V45", "9V74", "8573C",
"8370C", "6973P-C" are the hosted CPU classes. Times are per launch; one `wild` launch is 8,573,461 operations.

## 0. Answer

1. **Part of the loss moves with the judge binary, not with the allocator.** With byte-identical allocator source
   the ratio on 7763 went from 1.140..1.152 (P645, 4 jobs) to 1.205 (P648 base, 1 job). Fix the yardstick first.
2. **The largest allocator cost I can name is the exchange of 64-pointer magazines with the depot:** about
   129,000 exchanges and 8.6 ms per launch on 7763. That is 31 % (8.6 / 27.6 ms) of the measured gap.
3. **One allocator change is supported by evidence:** a 128-deep magazine for classes 16 to 144 B that exchanges
   64 pointers at a time. Expected `wild` 1.4 to 2.7 % faster on 7763. It will not bring 7763 under 1.10 alone.
4. Large blocks, page faults and block memory layout are not the main cause.
5. About 11.6 ms per launch on 7763 sits in the per-operation hot paths. I found no supported lever for it: four
   earlier attempts of that kind changed nothing or made it worse.

## 1. Data used

| source | what it gives |
|---|---|
| 48 Windows jobs: P645 (24), P648 (6), P653 alloc (6), pages64k (6), pages64k_v2 (6) | time, cycles, faults, user and kernel time per launch |
| P644 workflow runs 51267960611 and 51270640877 (job `etw`) | **sampled profiles of `wild` on hosted Windows**, 5 launches per arm each, both on 7763, 1 sample per ms |
| P644 job `dump`, run 51270640877 | disassembly that matches the profile: every sampled address of the two Sefer entry functions falls on an instruction start |
| P630 and P628 Callgrind records (Linux model) | instructions, simulated misses, calls |
| replay of the judge's random stream in Python | operation mix; reproduces the recorded counts exactly (8,573,461 for `wild`, 36,626,747 for `phase`) |

The `etw` files are **not in the repository**, only in GitHub artifacts kept 30 days and in one local scratch
directory. They should be committed.

## 2. What `wild` does (replay, seed 1)

- 8,337 bursts allocate and free 4,181,475 blocks of 8 to 128 B in reverse order: 97.6 % of 4,285,881 frees.
- 4,819 allocations are Large (above 253 KiB); at most 277 are live. 1,699 reallocs copy 6.7 MiB in total.
- The diagnostic build reserves 299 segments and releases 77 (21 small segments, the rest Large).

So `wild` is mostly a small-burst test on a heap with about 21 small segments.

**Why Linux looks better (inference):** on Linux mimalloc peaks at 420.8 MiB in `wild`, on Windows at 53.9 MiB.
P628 shows it losing 29 to 34 ms on Intel and 10 ms on 7763 in Large allocation there. Windows lacks that
handicap, so the same small-path loss becomes visible.

## 3. The gap by CPU class

All 48 jobs, Sefer (`production-fast`, base arms) minus mimalloc, mean over jobs with a 95 % t interval over jobs.
"Old judge" is P645, "new judge" is P648 and later. Not in the table: 8370C, one job, 13.7, 8.6 and 6.0 ms.

| class | judge | jobs | window ms | user ms | kernel ms |
|---|---|---|---|---|---|
| 7763 | old | 4 | 26.1 ± 2.3 | 25.5 ± 4.5 | 2.5 ± 6.7 |
| 7763 | new | 5 | 38.9 ± 1.4 | 34.3 ± 3.7 | 4.8 ± 2.3 |
| 9V45 | old | 6 | 11.9 ± 0.9 | 9.5 ± 2.0 | 2.6 ± 1.6 |
| 9V45 | new | 7 | 15.0 ± 0.9 | 13.7 ± 2.5 | 1.7 ± 2.1 |
| 9V74 | old | 7 | 13.4 ± 1.6 | 13.4 ± 2.2 | 0.8 ± 1.9 |
| 9V74 | new | 5 | 15.2 ± 2.6 | 12.7 ± 6.1 | 2.8 ± 4.0 |
| 8573C | old | 3 | 9.2 ± 0.7 | 6.2 ± 9.6 | 2.2 ± 6.3 |
| 8573C | new | 6 | 13.4 ± 0.5 | 12.1 ± 3.7 | 1.7 ± 2.9 |
| 6973P-C | old | 4 | 8.6 ± 1.5 | 5.3 ± 3.7 | 3.7 ± 1.8 |

Kernel time is probably not equal: the point is 1 to 5 ms higher for Sefer in all nine rows, although six of
the intervals include zero. The medians (31 against 31 ms) hide it: the Windows timer counts in steps of
15.6 ms. Page faults are 14,982 against 14,056.

### 3.1 The judge moves the ratio

Between `3568e3d03` (P645) and `d83f8e21f` (P648 base) `git diff` over `src`, `crates`, `Cargo.lock` and `.cargo`
is empty. Features, compiler and runner image are the same. The judge changed: the P646 region arms were added to
its shared allocation functions (`examples/g1_wild_judge/dispatch.rs:69`, `:336`, `:602`).

| Sefer over mimalloc | P645 jobs | P648 base jobs | shift |
|---|---|---|---|
| `wild`, 7763 | 1.140 to 1.152 | 1.205 | 1.052 |
| `wild`, 8573C | 1.056 to 1.060 | 1.076, 1.078 | 1.018 |
| `wild`, 9V45 | 1.112 to 1.123 | 1.124 to 1.135 | 1.012 |
| `phase`, 7763 | 1.048 to 1.050 | 1.111 | 1.059 |
| `phase`, 8573C | 0.988 to 0.990 | 1.012, 1.013 | 1.024 |
| `phase`, 9V45 | 0.998 to 1.013 | 1.018 to 1.020 | 1.015 |

- With all later jobs the shift on 7763 is 1.054 [1.046; 1.061] (4 against 5 jobs) and on 9V74 0.992.
  Corrected for these shifts, the pooled 1.128 of run 51345773189 would be about 1.109.
- **Inference:** `a_alloc` and `a_dealloc` hold every arm in one function, so a new arm changes registers and
  code for all arms. I have no disassembly of the new judge.
- **Confound:** mimalloc ran from the `production` binary in P645 and from the `production-fast` binary in P651.
  Either way it is the binary of the judge, not the allocator.
- **A clean judge may also move the ratio up.** In the profile the arm switch cost mimalloc 12.5 ms and Sefer
  5.8 ms per launch. A program that installs one global allocator has no such switch.

## 4. The gap by function (7763, old judge)

Ten launches per arm, whole process. One sample is 0.1 ms per launch. Total 2252 against 1976 samples:
**+27.6 ± 6.5 ms** (± is one standard error of the counts).

| part | Sefer minus mimalloc, ms | share of 27.6 ms |
|---|---|---|
| free, hot path | +6.5 ± 2.0 | 24 % |
| allocation, hot path | +5.1 ± 2.6 | 18 % |
| magazine exchange | +8.6 ± 1.0 | 31 % |
| kernel | +4.1 ± 2.5 | 15 % |
| other Sefer code (Large, routes, segment refill) against mimalloc's slow paths | +0.9 ± 1.0 | 3 % |
| `ntdll`, loader and rest | +1.6 ± 1.0 | 6 % |
| judge: first and last byte written, first byte read | +1.1 ± 2.9 | 4 % |
| judge: sizes, vector, loop | -0.3 ± 3.7 | -1 % |

The exchange row is `refill_magazine_miss`, `free_magazine_park`, the `memcpy` they call, and the samples at the
two jumps into them. It is not charged to the hot paths.

**Upper limits (point plus two standard errors), 7763:**
- Large blocks: all kernel time plus other code plus `ntdll`, 6.6 ms, at most about 12 ms. Over all jobs the
  kernel part alone is 1 to 5 ms. The probe agrees: 299 reservations at 7.5 µs and 77 releases at 12 µs are 3.2 ms.
- Small free: 6.5 ms hot, plus its half of the exchange, about 11 ms; at most 15 ms.
- Small allocation: 5.1 ms hot, plus its half of the exchange, about 9 ms; at most 15 ms.
- Touching block memory: 1.1 ms, at most 7 ms.

**Page size (TLB):** the quoted 0.9992 does not test it, because the feature starts at segment 33 and `wild`
made 0 such reservations. The run where the pages were active gave 0.9887 [0.9696; 1.0082]: 0.9605 to 1.0031 on
four AMD hosts, 1.004 and 1.006 on two Intel hosts, for 42 MiB more memory. So at most 2 to 4 %, on AMD only.

### 4.1 Magazine exchange: why I trust this row

- A counting model of the 64-deep magazine gives 128,611 exchanges. Callgrind (P630, arm `dcw`) counts 134,490
  `memcpy` calls against 5,065 with the 16-deep magazine, a difference of 129,425.
- Each exchange copies 512 B through `vcruntime140.dll` and usually costs one wrong branch prediction.
  8.6 ms / 128,611 = 67 ± 8 ns.
- A dose response exists: 16 to 64 slots cut exchanges from 522,000 to 129,000, and `wild` ran at 0.9605
  [0.9559; 0.9652] on AMD Linux (P630, `d/k`).

## 5. Code paths against mimalloc (libmimalloc-sys 0.1.49, v3)

| step | Sefer | mimalloc |
|---|---|---|
| find the heap | 4 dependent loads through the TLS array, in allocation and in free | 2 loads in allocation (`_mi_theap_default`); free needs only the thread id at `gs:0x30` |
| allocate | size table, magazine count, slot, prefetch of the next block | page by size, pop `page->free`; reads the block itself |
| free | bank slot, segment kind byte, `LANE_PS` table, size table, cap table, count, slot | page map (2 loads), page owner, push on `page->local_free`, `used` minus 1 |
| when the fast store is empty or full | copy 64 pointers to or from the depot, about 129,000 times | swap `local_free` into `free` by pointer; generic path 50,803 times; no copy |

Instructions per call in the Linux model (P630 arm `dcw`, P628 arm `mi`), judge shim included: allocation 47.7 against 50.9, free 47.9 against
30.0. So allocation is level and free runs about 18 instructions more.

**In the profile**, 120 of 237 samples of Sefer's free sit on the instructions that wait for the kind byte and
the `LANE_PS` compare. This is where retirement waits, not proof of a cost. `grow64` shows nearly the same share, and
there P648 removed that table without a gain. P221 (Windows) and P300 (Linux) moved the header lines apart: no gain.

## 6. Ranked changes

| # | change | place | expected in `wild` | memory | risk | bundle |
|---|---|---|---|---|---|---|
| 1 | Judge: one allocation, free and realloc function per arm, chosen once at start, instead of one shared `match` | `examples/g1_wild_judge/dispatch.rs:69`, `:336`, `:602` | removes an error of 1 to 6 %; direction unknown | none | none for users; old series are not comparable | none (`bench`) |
| 2 | Magazine 128 deep for 16 to 144 B, exchange stays 64 pointers (park the top half, keep the rest) | `state/tcache.rs:69`, `state/depot.rs:7`, `:163`, `:176`, `state/depot_paths.rs`, `state/depot_overflow.rs:518`, `:559`, `free/dealloc_own_base.rs:630`, `alloc/hot.rs:755`, `:783` (under `sefer-registry/src/registry/heap_core/`); `virgin_mask.rs:10` | model: exchanges 128,611 to 46,351; 2.8 to 5.5 ms, 1.4 to 2.7 % on 7763; `phase` 1.0 to 2.0 % | 512 B of address space per class and heap, touched only where used; up to 32 KiB more parked blocks per heap | medium: count and depot invariants, Kani depot proofs, size pins, the virgin mask must become 128 bits wide | `production-fast` |
| 3 | Own-segment bank slot holds the first payload address, so one compare replaces segment match, kind byte and `LANE_PS` | `segment_table/impl_group/hash.rs:195`, `free/dealloc_fast.rs:50` to `:75` | 0 to 1.5 %, low confidence; about 8 instructions and 2 loads fewer per free, no new branch | none | medium: must reject exactly what the kind check rejects; the bank holds only Small and Primordial roots today | `production-fast` |

Row 2, low end: the P630 slope, about 20 ns per 16-pointer exchange, scaled by my estimate to 34 ns for 64. High end: the profile, 67 ns.

**Not supported by the evidence, so not proposed:**
- Large reservations with fewer system calls: at most about 2 ms of 203 ms on 7763. Decide it with task #591.
- A TLS slot read: at most 1 to 2 % by estimate, needs `unsafe`, and 8 fewer instructions in `alloc` gave 0.9999.
- A different prefetch: P631 already took the gain (one line instead of two).

## 7. Next experiments

**A. The judge (no code, one dispatch).** `p651_pair.yml`, Windows, 6 hosts, scenarios `wild phase grow64`;
base `3568e3d03f10be27bfff5e0317aa897754344c9f`, head `d83f8e21fe3b9593e23bbf7a14448e0a8fdfe423`, both
`production-fast`. The allocator is identical, so head/base must be 1.00 if the judge does not matter.
- **Refuted** if head/base of `wild` and `phase` lies within 0.99 to 1.01 on every class. The draw must contain a
  7763 or 8573C host; 9V74 showed almost no shift.
- The tool runs mimalloc only from the base binary. A second dispatch with the two commits swapped shows its share.

**B. The top allocator hypothesis (decides change 2).** Same tool, 6 hosts, seven scenarios, target `wild`; head
is row 2, base its parent commit. Add a `bench-internals` counter of parks and reloads first; the diagnostic record has none.
- **Activation:** exchanges fall from about 129,000 to at most 55,000.
- **Confirmed** if pooled head/base is at most 0.987 with its upper bound below 1.00.
- **Refuted** if the counter moved and the pooled point is 0.993 or higher. Between the two: second batch.
- The tool can resolve this: its anchor interval in `wild` is about ± 0.8 %.

**C. A sharper profile (optional, before B).** P644 workflow, job `etw`, on the current commit: `SCENARIOS` only
`wild`, `LAUNCHES` 40 instead of 5 (`docs/perf/p644/etw.py:23`, `:24`). It must print samples per function and per
address for `production-fast` and mimalloc, and the CPU model. The error of the total falls from 6.5 to about
2.3 ms. **Refutes section 4** if the exchange group is below 4 ms per launch on 7763.
Order: A, then B; C mainly to cover an EPYC 9V45 or Intel host.

## 8. What I could not establish

- No Windows profile exists for 9V45, 9V74 or Intel. Section 4 holds for 7763 only, with the old judge.
- Which part of the judge change moves the ratio, and what a clean judge would show.
- Why the hot paths cost 11.6 ms more on 7763 although allocation runs no more instructions than mimalloc.
  Hosted runners offer only the timer as a profile source, no miss or branch counters.
- Whether the magazine cost is the same on the other CPUs. P630 on Linux suggests more on 9V45 (`d/k` 0.944).
- With the old judge, removing the whole exchange cost would leave 7763 at about 1.10. The rule needs the upper
  bound at 1.10, so that cell probably stays open.

## 9. Question for the owner

**Which test program should decide whether we are within 10 % of mimalloc?**
- **Context:** the test program holds many allocators in one function and picks one on every call. Adding two
  unused test variants changed the result by 1 to 6 % although the allocator was the same. Real programs have no
  such switch.
- **Options:** (a) keep the program as it is; numbers stay comparable with P651 runs, but any edit of the test can
  flip a verdict. (b) Give each allocator its own function, then measure the starting point again; old and new
  numbers are then not comparable.
- **Recommendation:** (b), after experiment A confirms the effect. Freeze the program between series afterwards.
