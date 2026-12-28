# T713 — `realloc_x1p25` on the role-rotated slot: preregistration

Task #705, written before the runs and after seeing T710. T710 decides nothing:
under its launch order one build differed from itself (`base_again/base` outside
its limit in almost every job of all three series), because `base` always sat
farther from the last mimalloc launch. The slot now rotates the places of the
compared arms (`P651_PAIR_SLOT_USAGE.md`).

Question, series, scenarios, classes, bounds and reading are those of
`T710_PREREG.md`, null series first; data in `t713/{null,fast,room}`. One addition:
if `realloc_x1p25` still has fewer than half of its jobs with a valid control in
the null series, this scenario is too short for the slot, no further order is
tried, and cards 307 and 314 say so.

`t712b/linux` is the Linux series of `T712_PREREG.md` with the same rule; its
first dispatch was cancelled before any host job started, to run on this order.
