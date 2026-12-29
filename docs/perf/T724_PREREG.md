# T724 — side effects of `large-realloc-growth-room`: preregistration

Task #724, card 314 of `docs/perf/OPEN_ITEMS.md`. Written before any run. With the option a
buffer that doubles past 2 MiB grows in place, because its reservation is twice as long.
Two things follow that T716 and T717 do not time: the density gate of `dense-large-huge`
sees fewer densely written blocks and can stay closed, and every such buffer holds more
address space.

Linux, `production-fast` against `production-fast large-realloc-growth-room`, one commit,
installed `#[global_allocator]`, one process per sample: `examples/t724_room.rs`. Six hosts,
arms `fast`, `room` and `again` (the executable of `fast` once more), order rotated over
twenty rounds. Value of an arm on a host: the median.

| mode | load | read |
|---|---|---|
| `dense` | four buffers in turn grow by doubling from 64 B to 16 MiB, fully written; then forty rounds of eight fully written 3 MiB blocks | time of each part |
| `stopped` | 512 buffers double from 64 B to 2 MiB, one byte written per step, and stay | address space, resident memory, number of mappings |

## Rule

Ratios `room` over `fast`, pooled over the hosts as a geometric mean with a 95 % t interval;
a host counts when `again` over `fast` lies in [0.97, 1.03]; at least four hosts.

1. The dense part after the buffers: upper bound at most 1.05.
2. `stopped`: resident memory at most 1.10 times and no more mappings than 1.10 times.
3. Address space is reported. Expected from the code: 8 instead of 4 MiB per stopped buffer.
   It is a price, not a failure: on 64-bit systems only a process with an address-space
   limit, or a kernel that counts reservations against a commit limit, can run out of it.

Rules 1 and 2 hold: the condition of task #724 for a merge of the bundles is met, and the
address space is named in the README. Rule 1 broken: the merge is not proposed.
