# T721 — what `bounded-ingress-sweep` costs after the timed calls: preregistration

Task #721, card 315 of `docs/perf/OPEN_ITEMS.md`. Written before any run. T706 and T715
time the owner's calls, T714 and T717 a window that ends before the threads are joined. The
option splits the work left by other threads' frees over several calls, so a thread that
ends early can still have most of it ahead. This study measures the calls and the end of the
thread together.

`production-fast` against `production-fast bounded-ingress-sweep`, one commit, installed
`#[global_allocator]`, one process per sample: `examples/t721_exit.rs`.

## Load

The owner fills whole segments with written 64-byte blocks and hands them to a second
thread, which frees them. Then the owner makes a number of 128-byte allocations (another
class, so no freed block is reused) and ends.

| mode | what follows | segments | calls |
|---|---|---|---|
| `early` | the thread ends at once | 4, 64 | 0, 1, 64, 1024, 40960 |
| `late` | half of the blocks is freed only after the owner has ended; a new thread then makes 1024 calls and ends | 4, 64 | 1024 |
| `idle` | the owner sleeps 300 ms, its memory is read, then it ends | 4, 64 | 1024 |

What the other threads do while a time is taken: during the calls the freeing thread waits
in `join`; it keeps the list of addresses, which lies outside the allocator, until the end of
the process. The time of the exit runs from the last statement of the owner to the return of
`join` and contains the operating system's part.

Arms: `fast`, `bounded`, `again` (the executable of `fast` once more), order rotated over
twelve rounds; `diag-fast` and `diag-bounded` once per cell for the counters. Six hosts per
system.

## Rule

Value of an arm on a host: the median of its twelve samples. Ratio: `bounded` over `fast`,
pooled over the hosts as a geometric mean with a 95 % t interval. A host counts in a cell when
`again` over `fast` lies in [0.97, 1.03]; a cell needs four hosts.

1. **Total work.** `early` and `idle`: calls plus exit. `late`: calls, exit, the late frees,
   and the calls and exit of the next thread. Upper bound at most 1.05 in every cell.
2. **Memory.** Resident memory after the sleep in `idle`, and at the end in every mode: no
   host with a ratio above 1.10 and a difference above 64 MiB.
3. **Activation**, else the cell decides nothing: in the diagnostic builds every freed block
   is reclaimed by the end; with one call and 64 segments `bounded` reclaims records during
   the exit, `fast` none.

The exit alone moves by design. Its time is reported for every cell and is not judged: the
owner of the project sees it next to the shorter calls.

## Reading

All rules hold: the option moves work and adds none that matters; the condition of card 315
for a merge of `production-max` into `production-fast` is met. Rule 1 or 2 broken: the cell
is named, and the merge is not proposed without that number. Too few valid hosts in a cell:
that cell is open, and it is said so. No second run, except after a defect of the harness.
The script `scripts/t721_derive.py` computes every number; its self-test runs before the data.
