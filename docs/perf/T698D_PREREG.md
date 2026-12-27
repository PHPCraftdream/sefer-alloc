# T698D — medium classes for over-aligned requests only: preregistration

Task #698 (continuation), written before the run. The first run of
`medium-classes` (`T698C_PREREG.md`) moved `aligned_64k` to about mimalloc and
made the `realloc` doubling chains slower than `production-fast` without it.
T698C named this follow-up: the same classes only for alignment above 16
(feature `aligned-medium-classes`).

Base and head are the same commit (the tag `measured/t698d`); base features
`production-fast`, head features `production-fast aligned-medium-classes`.
Slot, hosts, seeds, control, CPU classes, scenarios, verdict rule, path evidence
and the one optional top-up as in T698C; decision data in
`t698d/windows/prereg.json`. The head arm's chains use alignment 8, so their
ratio to base shows what the wider class table alone costs.

Decision: adding the feature to `production-fast` needs GO.
