# P657 result: the judge program alone makes Sefer 4 to 11 % slower

Measurement, 2026-12-23, task #590. Preregistration `docs/perf/P657_JUDGE_SHIFT_PREREG.md`; generated table
`docs/perf/P657_JUDGE_SHIFT_DIGEST.md` (its GO / NO-GO line is not used here); raw records
`docs/perf/p657/judge/`. Run 51358896823, six Windows hosts, all valid; entry point `sefer_default`;
`production-fast` in both builds; the allocator sources of the two commits are identical.

| scenario | newer judge over older judge, pooled [95 % CI] | lowest and highest host |
|---|---|---|
| `wild` | 1.0880 [1.0620; 1.1146] | 1.0447 to 1.1104 |
| `phase` | 1.0882 [1.0669; 1.1100] | 1.0568 to 1.1044 |
| `grow64` | 1.0799 [1.0607; 1.0995] | 1.0537 to 1.1004 |

- **Confirmed** by the preregistered rule: every pooled interval excludes 1.00 and every point is outside
  0.99 to 1.01, on all four CPU classes of the draw.
- With the older judge `wild` is at 1.1003 [1.0667; 1.1349] of mimalloc, with the newer one at 1.1971.
  mimalloc ran only from the older binary, so the second number compares two different judges and is not a
  standing against mimalloc.
- **Cause, inferred:** all arms share one allocation and one free function that pick the allocator on every
  call; new arms change the code around all others. No disassembly was made.

## What this touches

- **Ratios to mimalloc** measured with the judge of `d83f8e21f` or later (`head/mi`, `base/mi` in P648, P650
  and P653) are not reliable to better than about 10 %. The P645 standing used the older judge; it has the
  same construction, so its own bias is unknown.
- **`head/base` ratios** of those reports compare two builds of the same judge source. The decisions stand,
  but an effect of a few percent in one hot path, such as the P648 rejection (`wild` 1.0825), may contain
  the same artefact and should be measured again with the new judge before it is quoted as a property of the
  allocator.
- **Next:** the judge gets separate functions per allocator, chosen once at start; then the standing against
  mimalloc is measured again. The clean judge may show a better or a worse ratio.
