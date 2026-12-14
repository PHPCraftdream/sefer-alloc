# P502/P380 large_dense flame split (measurement only, task #442)

Companion CSV: `docs/perf/P502_P380_LARGE_DENSE_FLAME_SPLIT_summary.csv`.
Generator: `docs/perf/p380/p380_flame_split.py`. Every table below is the verbatim
output of that generator; no measured figure in this report is typed by hand.

## Scope and provenance

This is an offline, read-only split of the committed `large_dense` flame graphs. It creates
no new measurement and reads only the gzip SVGs under
`docs/perf/p380/results/profile/flamegraph/`. No folded stacks, raw perf data, Callgrind
output, archived artifact, profiler rerun, or build is an input.

Provenance comes from P380's provenance section. The source commit, profile run identifier,
sampled-slot HEAD, and machine are pinned as generator constants and reproduced in the
generated provenance table below; this prose carries no numeric run identifier and no
measured value. The T4 figures are whole-process `cpu-clock` samples from the fp build, with
process setup and read-out included; T4 is an aggregate across the recorded repetitions. The
graphs are samples, not time and not a page-fault counter: a rendered frame's self width is
one sampled stack leaf, not a nanosecond value or a fault count.

## Page-fault breadth: what this split can and cannot separate

`exc_page_fault` is the kernel exception entry for user-address page faults. The same entry
covers read faults, write faults, instruction-fetch faults, and other fault classes, and
the continuation may enter allocation, reclaim, or zeroing work. The inferno SVG carries no
fault-error-code, fault-type, or `[k]` annotation. It therefore cannot reliably isolate
write faults, and this report makes no write-fault claim.

The top-level group `page_fault_any_exc` is deliberately broad: any stack whose ancestry
contains `exc_page_fault`. It is not a "user page fault" group exclusively and it is not a
write-fault group. The P380 T4 page-fault values compared below are the same broad figures,
so the cross-check establishes only that broad stack membership reproduces P380's broad
count; it does not validate a write-fault attribution. A `do_read_fault` frame is present in
the mi arm, and the generated "Broad page-fault scope evidence" table reports its membership
inside `page_fault_any_exc`, as a direct example that the group mixes fault classes.

## Method and membership rule

An inferno SVG stores one flat `<g><title>...</title><rect .../></g>` element per frame.
Hierarchy is encoded by the rect `y` level and the `fg:x` / `fg:w` sample interval. A frame's
self count is its width minus the widths of its immediate children. The generator
reconstructs the tree from that geometry and fails closed unless all of the following hold:

- every title's `(N samples, P%)` count equals its `fg:w`, and the percentage agrees with
  `fg:w / root width` within the title's rounding;
- the frames at every `y` level are disjoint and ordered;
- every non-root frame has exactly one containing parent at the previous level;
- the single root covers the whole sample range and its width equals the P380 T4 total;
- `sum(frame-self) == root width`, so no sample is lost or counted twice;
- every frame is assigned exactly one top-level group and, when it is `other_user`, exactly
  one explicit user subtotal;
- the measured total, the broad page-fault count, and the zeroing-frame self-sum equal the
  P380 T4 values;
- zeroing outside the broad page-fault group is empty, so the non-additive annotation cannot
  be added to a page-fault total twice.

The top-level groups are exhaustive and mutually exclusive:

1. `page_fault_any_exc` - any ancestry frame name contains `exc_page_fault`. This is a broad
   page-fault group covering read, write, instruction, and other fault classes; it is not a
   user-only group and it makes no write-fault claim. The branch includes its kernel
   descendants. Kernel zeroing frames under it (`kernel_init_pages`, `clear_page`,
   `clear_huge_page` when present) are reported in a separate, non-additive annotation whose
   values are self-sums over zeroing frames: they sum each zeroing frame's `self` samples,
   are already inside this group, are not subtree totals, and are never added to it a second
   time.
2. `memory_syscall` - no `exc_page_fault` frame; an ancestry function/syscall name is
   mmap/mmap64/munmap/madvise/mremap/brk/sbrk. This group is mutually exclusive with the
   page-fault group; the page-fault test has precedence.
3. `other_user` - no page-fault frame, no memory syscall, no kernel-boundary frame, and not
   unresolved. It is split explicitly into `sefer`, `mimalloc`, `g1_wild_judge`, and
   `other_user_runtime`. A named user or runtime symbol that does not match one of those
   three families stays in `other_user_runtime` and is listed in the generated block and in
   the CSV; it is not called unresolved.
4. `other_kernel` - no page-fault frame, no memory syscall, not unresolved; the ancestry
   contains a kernel/user boundary symbol. The SVGs carry no `[k]` markers, so kernel
   membership is recognized conservatively from `entry_SYSCALL_64_after_hwframe`,
   `do_syscall_64`, `x64_sys_call`, `__x64_sys_*`, `__ia32_sys_*`, `__do_sys_*`,
   `asm_exc_*`, or `asm_sysvec_*`. A frame without such a boundary symbol is counted as user.
5. `unresolved` - no page-fault frame, no memory syscall; the leaf name is genuinely blank
   (an empty title name), `[unknown]`, `???`, `<unknown>`, `unknown`, or `0x...`. Named
   symbols are never placed here.

## What is NOT established

- Samples are `cpu-clock` samples, not nanoseconds; no ns value is derived here.
- The SVG cannot distinguish read faults from write faults; no write-fault-only count is
  derived, and `page_fault_any_exc` is not a write-fault group.
- `page_fault_any_exc` is broad (any stack containing `exc_page_fault`), not user-only; the
  T4 agreement does not narrow it. `do_read_fault` is an observed read-fault path inside the
  group.
- The split does not transfer to other hosts, kernels, distributions, builds, binary hashes,
  or allocation regimes.
- A group corresponds to stack membership, not to exact time attribution.
- TLB cost is not separately measured or attributed.
- A first touch after the OS returns memory cannot be distinguished from a repeat touch.
- The profiler/sampling effect is not quantified.
- The SVGs lack DSO, command, PID, and `[k]` annotations. Kernel membership outside the
  page-fault and memory-syscall branches rests on the boundary-symbol rule above; a kernel
  frame without such a symbol would be counted as user, so the user group is an upper bound.
- The zeroing rows are self-sums over zeroing frames (frame self samples only), not subtree
  totals, and are not added to any group.
- `unresolved` is reserved for genuinely blank (empty title name), `[unknown]`, or similarly
  unresolved leaf names only; every resolved allocator, judge, libc, dynamic-loader, and
  runtime symbol remains explicitly represented.
- No causality, mechanism, or recommendation is claimed.

## Reproduction

```text
python -B -I docs/perf/p380/p380_flame_split.py
python -B -I docs/perf/p380/p380_flame_split.py --check-report docs/perf/P502_P380_LARGE_DENSE_FLAME_SPLIT.md
python -B -I docs/perf/p380/p380_flame_split.py --selftest
```

<!-- BEGIN GENERATED P502 P380 LARGE DENSE FLAME SPLIT (docs/perf/p380/p380_flame_split.py; do not edit) -->

# P502/P380 large_dense flame split (GENERATED - task #442)

Generator: `docs/perf/p380/p380_flame_split.py` (stdlib only, `python -B -I`).
Verify byte-exactness with: `python -B -I docs/perf/p380/p380_flame_split.py --check-report docs/perf/P502_P380_LARGE_DENSE_FLAME_SPLIT.md`.

Provenance: the only inputs are the committed gzip SVGs under `docs/perf/p380/results/profile/flamegraph/`; gzip payloads were decompressed only in a system temporary directory and removed.  All measured numbers below are sample counts from those files; the provenance-pin table is constants copied from P380 and is not derived from the SVGs.  Shares are exact `numerator/denominator`; no bare percentage is emitted.  No absolute machine path appears in this block.

## Provenance pins

These constants are copied from P380's provenance section; they are not derived from the SVG inputs and are not measurement results.

| pin | value |
|---|---|
| P380 source branch | `main` |
| P380 source commit | `d2ee8f7eede006decb593877cf8b70db65aacf37` |
| P380 profile run id | `48274767299` |
| P380 sampled-slot HEAD | `ded2b684635221d6dfbf36ddce12c8a6501329ec` |
| P380 sampled machine | `one AMD EPYC 9V74` |

## Inputs

| arm | input | gzip bytes | gzip sha256 | raw SVG bytes | raw sha256 | frames | y levels | total samples | sum frame-self |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|
| sefer | `large_dense-sefer.svg.gz` | 57714 | `7d2a395a5435053986858b78208cfa282f9075299b3419e81f966b1a9ed6c17d` | 424309 | `84e040f7f32f7503c8ff38ace7d905d6fab8eb1c6422eab0de2d2316e01d08ed` | 1960 | 56 | 2294 | 2294 |
| mi | `large_dense-mi.svg.gz` | 21742 | `2d750615663104fe46d79d5f6dcf981ac64a6ffdd76a05866d7992820e6b485b` | 149347 | `faf789023b7036b0dbf680e10d5963332de09fff4f6f86e95138b9442aba4658` | 628 | 55 | 693 | 693 |

## Membership rule

| group | membership rule |
|---|---|
| `page_fault_any_exc` | any ancestry frame name contains `exc_page_fault`; a BROAD page-fault group covering read, write, instruction, and other fault classes, with no write-fault inference |
| `memory_syscall` | no `exc_page_fault` frame; any ancestry function/syscall name is mmap/mmap64/munmap/madvise/mremap/brk/sbrk |
| `other_user` | no page-fault frame, no memory syscall, not unresolved, and no kernel-boundary frame in the ancestry |
| `other_kernel` | no page-fault frame, no memory syscall, not unresolved; ancestry contains entry_SYSCALL_64_after_hwframe, do_syscall_64, x64_sys_call, __x64_sys_*, __ia32_sys_*, __do_sys_*, asm_exc_*, or asm_sysvec_* |
| `unresolved` | no page-fault frame, no memory syscall; leaf name is blank (an empty title name), `[unknown]`, `???`, `<unknown>`, `unknown`, or `0x...` |

## Exhaustive, disjoint groups

| arm | group | self samples | share | frames in group |
|---|---|---:|---|---:|
| sefer | `page_fault_any_exc` | 1266 | 1266/2294 | 949 |
| sefer | `memory_syscall` | 279 | 279/2294 | 404 |
| sefer | `other_user` | 450 | 450/2294 | 423 |
| sefer | `other_kernel` | 299 | 299/2294 | 183 |
| sefer | `unresolved` | 0 | 0/2294 | 1 |
| sefer | **total** | 2294 | 2294/2294 | 1960 |
| mi | `page_fault_any_exc` | 289 | 289/693 | 180 |
| mi | `memory_syscall` | 31 | 31/693 | 42 |
| mi | `other_user` | 358 | 358/693 | 307 |
| mi | `other_kernel` | 13 | 13/693 | 97 |
| mi | `unresolved` | 2 | 2/693 | 2 |
| mi | **total** | 693 | 693/693 | 628 |

## `other_user` subtotals

| arm | subtotal | self samples | share |
|---|---|---:|---|
| sefer | `sefer` | 13 | 13/2294 |
| sefer | `mimalloc` | 0 | 0/2294 |
| sefer | `g1_wild_judge` | 435 | 435/2294 |
| sefer | `other_user_runtime` | 2 | 2/2294 |
| sefer | **other_user total** | 450 | 450/2294 |
| mi | `sefer` | 0 | 0/693 |
| mi | `mimalloc` | 12 | 12/693 |
| mi | `g1_wild_judge` | 345 | 345/693 |
| mi | `other_user_runtime` | 1 | 1/693 |
| mi | **other_user total** | 358 | 358/693 |

## Zeroing self-sum annotation (non-additive)

The values below are self-sums over zeroing frames: each value sums the `self` samples of frames whose base name starts with `kernel_init_pages`, `clear_page`, or `clear_huge_page`.  They are already part of `page_fault_any_exc`; they are non-additive annotations, are not subtree totals, and must not be added to any group total.

| arm | annotation | self samples | share | relation |
|---|---|---:|---|---|
| sefer | zeroing self-sum inside `page_fault_any_exc` | 450 | 450/2294 | subset of `page_fault_any_exc`, not added |
| sefer | zeroing self-sum outside `page_fault_any_exc` | 0 | 0/2294 | checked empty |
| mi | zeroing self-sum inside `page_fault_any_exc` | 270 | 270/693 | subset of `page_fault_any_exc`, not added |
| mi | zeroing self-sum outside `page_fault_any_exc` | 0 | 0/693 | checked empty |

### Zeroing frame self-sum detail

| arm | zeroing frame | self samples | share | inside `page_fault_any_exc` |
|---|---|---:|---|---|
| sefer | `kernel_init_pages+0x3a` | 446 | 446/2294 | yes |
| sefer | `kernel_init_pages+0x0` | 1 | 1/2294 | yes |
| sefer | `kernel_init_pages+0x16` | 1 | 1/2294 | yes |
| sefer | `kernel_init_pages+0x26` | 1 | 1/2294 | yes |
| sefer | `kernel_init_pages+0x41` | 1 | 1/2294 | yes |
| mi | `kernel_init_pages+0x3a` | 265 | 265/693 | yes |
| mi | `kernel_init_pages+0x2b` | 2 | 2/693 | yes |
| mi | `kernel_init_pages+0x2f` | 1 | 1/693 | yes |
| mi | `kernel_init_pages+0x3c` | 1 | 1/693 | yes |
| mi | `kernel_init_pages+0x41` | 1 | 1/693 | yes |

## Broad page-fault scope evidence

`do_read_fault` is a read-fault path.  These rows show that it is present in this data and that the frame is inside the broad `page_fault_any_exc` group, so the group is not a write-fault subset.

| arm | frame prefix | frames | width samples | self-sum | frames inside `page_fault_any_exc` | inside width samples | inside self-sum |
|---|---|---:|---:|---:|---:|---:|---:|
| sefer | `do_read_fault` | 0 | 0 | 0 | 0 | 0 | 0 |
| mi | `do_read_fault` | 1 | 1 | 0 | 1 | 1 | 0 |

## P380 T4 cross-check

| arm | metric | measured | P380 T4 expected | match |
|---|---|---:|---:|---|
| sefer | total samples | 2294 | 2294 | yes |
| sefer | page-fault (`exc_page_fault`, broad) samples | 1266 | 1266 | yes |
| sefer | zeroing-frame self-sum samples | 450 | 450 | yes |
| sefer | group sum | 2294 | 2294 | yes |
| mi | total samples | 693 | 693 | yes |
| mi | page-fault (`exc_page_fault`, broad) samples | 289 | 289 | yes |
| mi | zeroing-frame self-sum samples | 270 | 270 | yes |
| mi | group sum | 693 | 693 | yes |

## Explicit remaining frames

`other_user_runtime` and `unresolved` frames are listed so no resolved symbol is treated as unresolved and no named runtime symbol disappears into a residual bucket.  An empty backtick pair denotes a genuinely empty title name.

| arm | bucket | frame | self samples | share |
|---|---|---|---:|---|
| sefer | `other_user_runtime` | `do_lookup_x+0x359` | 1 | 1/2294 |
| sefer | `other_user_runtime` | `do_lookup_x+0xec` | 1 | 1/2294 |
| mi | `other_user_runtime` | `do_lookup_x+0x3c1` | 1 | 1/693 |
| mi | `unresolved` | `[unknown]` | 2 | 2/693 |

<!-- END GENERATED P502 P380 LARGE DENSE FLAME SPLIT -->
