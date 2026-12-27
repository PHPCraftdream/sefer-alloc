# T698C — `medium-classes` on the aligned 64 KiB load: preregistration

Task #698 (continuation), written before the run. One `VirtualAlloc2` per
fresh Large block left `production-fast` at 2.06 times mimalloc on
`aligned_64k`. A 256 KiB request at 64 KiB alignment has an exact size class
under the existing `medium-classes` feature, which puts such blocks into shared
segments instead of one mapping each. It was never measured on this load.

No code change. Base and head are the same commit,
`14139dd6ccc8ef172f32e353b302527b356cf00d`; base features `production-fast`,
head features `production-fast medium-classes`. Slot, hosts, seeds, control and
CPU classes as in `t698c/windows/prereg.json`.

- Scenarios: `aligned_64k` (target), and `aligned_128`, `large`, `large_dense`,
  `wild`, `phase`, `vecgrow`, `realloc_x2_cold`, `realloc_x2_warm` as guards.
- Verdict rule: the slot's own (`p651_tools.py digest`): target `head/mi` at
  most 1.10; every other scenario `head/base` at most 1.015; memory reported.
- Path evidence: the slot's activation record (untimed `internals` builds per
  arm). The head arm must show fewer segments reserved than the base arm on
  `aligned_64k`; otherwise the series says nothing about the classes.
- Decision: adding the feature to `production-fast` needs GO. If only guard
  scenarios fail, the next step is the same classes for alignment above
  16 bytes only, preregistered separately.
