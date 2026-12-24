# P670 — preregistration: does `wild` react to the length of the load chain?

Written before the first dispatch (tasks #590, #618). Measurement only; the change is
never meant to ship.

**Question.** `production-fast` is 9–13 % slower than mimalloc in `wild` on Windows. The
proposed explanation: on small out-of-order windows (EPYC 7763) each `alloc` and `free`
waits for one or two more dependent loads than mimalloc does. Removing loads takes three
changes at once; adding one takes ten lines.

**Change.** `head` adds one load to every read of the thread's heap pointer: its address
depends on the pointer, and the pointer depends on its result. Nothing else differs.

**Series.** `p651_pair.yml`, Windows, `production-fast` on both sides, `wild phase grow64`,
6 hosts, note `p670 one more dependent load, windows`, at most two runs. Entry point: the
judge's direct `GlobalAlloc` calls on a static `SeferAlloc` (`g1_wild_judge`), the layer
of the P668 goal.

**Decision by the pooled `head/base` time of `wild`** (not by the digest's own verdict,
which looks for gains):

- point at or above 1.007 and lower bound above 1.000: loads cost time. Build the three
  changes of audit section 2 (own-segment table with the first payload address, counters
  of all classes in one line, the heap pointer in a `TlsAlloc` slot) as one experiment;
  it goes on at `head/base` ≤ 0.985.
- point below 1.003: closed, the three changes are not built.
- else: the second run, then the same rule; still between: closed as too small.

**Activation evidence.** The CI disassembly is not needed: the load is volatile, the
compiler must keep it on each path that reads `LOCAL`. Void rules: those of P651.
