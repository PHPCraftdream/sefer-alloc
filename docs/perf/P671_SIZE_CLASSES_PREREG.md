# P671 — preregistration: size classes 96, 128, 1280, 1536 and 3072

Written before the first dispatch (task #618).

**Question.** A request of 128 B gets a block of 144 B, with alignment 128 (each tokio task
on x86_64) one of 256 B; 96 B gets 112 B; 1536 B with alignment 128 gets 2048 B. Five more
classes remove these losses. Do they cost time?

**Change.** `head` adds the five classes (49 → 54 of at most 63) and the depot rows that
belong to them; the parked bytes per heap may grow from 240 to 272 KiB. No other code.

**Series.** `p651_pair.yml` on the seven G1 scenarios, `production-fast` on both sides,
4 hosts per system, notes as in `docs/perf/p671/<system>/prereg.json`, at most two runs
per system. Entry point: direct `GlobalAlloc` calls on a static `SeferAlloc`.

**Decision.** GO if on both systems no scenario's upper bound of `head/base` time is above
1.015 and no job breaches the memory rule of P651. NO-GO if a point is above 1.015 or
memory is breached. Else the second run; still undecided: not adopted.

The gain is not measured in time: it follows from the table (block size over request) and
is reported next to the verdict. After a GO the class table, its pins and the Ir baselines
change in one commit.
