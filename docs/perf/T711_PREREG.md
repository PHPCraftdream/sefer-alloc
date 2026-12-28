# T711 — large hand-off with a store that uses every cache set: preregistration

Task #705, card 310, written before the run and after seeing T670 and T700. The
T700 stagger kept the lines of a huge page in 64 of 2048 sets (address bits 6 to
16), so it could not clear the store pattern on Intel.

Throwaway commit (tag `measured/t711`, never merged): the timed touch of
`large_handoff` stores at `j * 4096 + ((j + step) % 64) * 64`, where `step` is
the index of the hand-off. Over the steps every pair of page and line occurs, so
all 2048 sets are used on huge pages too; pages, store count and checksum stay.
Linux, base `production`, head `production dense-large-huge`, corrected slot.

Reading of `head/base`, per class (EPYC 9V74 and Xeon 6975P-C judged, others
descriptive):

- at most 1.05: the slowdown came from the store pattern of the load; the time
  half of card 310 closes for that class with no allocator change;
- 1.15 or more: huge pages are slower in themselves for this load there;
- between: undecided.

One run and one top-up. There is no further variant of this store after it.
