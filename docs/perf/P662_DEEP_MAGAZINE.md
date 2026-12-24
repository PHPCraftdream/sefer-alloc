# P662: `deep-magazine`, a 128-slot magazine for 16..144 B (results in `P662_RESULTS.md`; since 2026-12-24 part of `small-lane-batch`, without a flag)

Task #590. Follows `P657_WINDOWS_WILD_RESEARCH.md` sections 4.1 and 6, row 2. No speedup is claimed.

## What the feature does

- Feature `deep-magazine` (implies `small-lane-batch`, in no bundle, compiled out under `hardened`).
- Classes 16, 32, 48, 64, 80, 112 and 144 B: the magazine holds 128 pointers. Other classes are unchanged.
- A depot record, an overflow record and a refill stay at 64 pointers (`XFER_CAP`).
- A full magazine parks its oldest 64 and moves the newest 64 down; the freed block goes on top. A miss takes 64.
  Issue order stays LIFO across a floor park and its reload. The order between the floor record and overflow
  records is the existing one.
- When the depot declines, the oldest 64 are flushed to their segments (the existing half-flush).

## Why a linear array with one copy

Two 64-pointer halves selected by an active index would park without the copy, but every allocation hit and free
hit would have to load the index and form the slot number from it. The linear array keeps both hot paths as they
are and pays one 512 B move on the cold park. Per park the copies are 1 KiB (record and move) instead of 512 B;
the counting model of P657 predicts 128,611 exchanges falling to 46,351 on `wild`, so the total would still fall.
This is a model, not a measurement.

## Virgin mask

The mask keeps the width of `small-lane-batch` (`u64`). Refills write slots 0..64 only. Slot `64 + k` shares bit
`k`; every push or pop at `64 + k` clears it. A set bit therefore still means a virgin block. The cost is at most
an extra zeroing of a block that was virgin.

## Memory

- `HeapCore`, and with it the registry slot, grows by 512 B per small class: 25,088 B with 49 classes. The
  depot is unchanged.
- Creating a heap in a new registry slot does not write the empty magazine slots. Slot chunks come zeroed from
  the OS and zero is the empty magazine; only the non-zero park limits are written, so of the classes without a
  depot (above 1024 B) no magazine page is touched. `tests/deep_magazine_untouched.rs` checks that with
  `resident_pages` on Linux. The headers of the 18 depot classes are about 18.6 KiB apart end to end, so their
  pages, slots included, are resident from the start.
- Later use touches the rest: a refill or a free of a class, the first overflow park (it flags every class) and
  the drain at thread exit (it writes every class).
- The fallback heap (one per process, in a static that is not assumed zero) is still written whole.
- A thread can cache up to 64 more blocks of each of the seven classes: 31,744 B of blocks per heap.

## Activation counter

`registry::dbg_magazine_exchanges()` (`internals` + `bench-internals`) counts magazines parked into and reloaded
from a depot, process-wide. The judge `g1_wild_judge` records them as `mag_parks` and `mag_reloads` in every
build that has a depot, so a build without the feature can be compared.

## Not established

No build of the hot paths was inspected and nothing was timed. The next step is experiment B of P657: head with
the feature against its parent, with the exchange counter as the activation check.
