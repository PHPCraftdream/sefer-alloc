# T723 — time of the over-aligned free path, before and after: preregistration

Task #723, card 316 of `docs/perf/OPEN_ITEMS.md`. Written before the time runs; the
instruction counts that shaped the code were known. `production` and `production-fast`,
Linux and Windows, four hosts each. Program: `examples/t723_align_free.rs`, mode `time`,
direct `GlobalAlloc` calls on a static `SeferAlloc`.

Three executables per feature set: `old` (the code before the change), `new`, and `again`
(a copy of `old`). They run in turn, order rotated, twelve rounds; each run times six
cases at alignment 16 and at the larger alignment. Value of an executable on a host: the
median of its twelve run medians. A host counts for a case when `again` over `old` lies in
[0.97, 1.03]. Ratios `new` over `old`, pooled over the hosts as a geometric mean.

1. **Gain:** the pooled ratio at the larger alignment is below 1 for every case with at
   least three valid hosts.
2. **No loss:** the pooled ratio at alignment 16 is at most 1.03 for every such case.

A change of code placement can move a pair of 4 ns by several per cent (P632), so a break
of rule 2 is read together with the instruction counts, which are equal there; it is named
in the report either way. The change lands without an own feature only if no small block
needs more instructions and rule 1 holds.
