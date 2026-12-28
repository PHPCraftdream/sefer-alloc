# T700 — is the hand-off slowdown a property of the store pattern? Preregistration

Task #700, written before the run. `production` plus `dense-large-huge` takes
1.24 times `production` on `large_handoff` (`t670b/dense-large-huge`). An
investigation of those records finds the extra time in user mode, following
huge-page backing, and points at the timed touch: one store per 4 KiB at the
same offset of every page.

Throwaway commit (tag `measured/t700`, never merged): the timed touch of
`large_handoff` stores at `j * 4096 + (j % 64) * 64` instead of `j * 4096`;
pages, store count and checksum are unchanged. Base and head are that commit;
base features `production`, head `production dense-large-huge`; slot, seeds and
control as `t670b`; data in `t700/linux/prereg.json`, one run and one top-up.

Reading, on the pooled and per-class `head/base`:

- at most 1.05: the cost is the store pattern of the load, not the allocator;
  the time half of card 310 closes with no allocator change;
- still 1.15 or more: reusing huge-page memory is slower in itself, and a
  change of the advice rule is weighed separately;
- between: undecided, reported as such.
