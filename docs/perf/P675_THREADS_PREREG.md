# P675 — preregistration: several independent threads, and the memory of idle threads

Written before the first dispatch (task #618). Measurement only. The P668 comparison with
mimalloc is single-threaded; this one asks whether it holds for four threads, and how much
memory threads keep that stopped allocating.

**Judge.** `examples/p675_mt_g1.rs`, installed as `#[global_allocator]`: `wild`, `phase`,
`large_dense` with 1 and 4 threads (each its own blocks and seed), `idle` with 1, 4 and 16.
Builds: `production`, `production-fast`, mimalloc. Three machines per system, five rounds
each, the builds in turn; one process per cell. Reported: per machine the median of the
five rounds, then the geometric mean over the machines, and every machine's value.

**Rules.**

- A cell with 4 threads where `production-fast` takes more than 1.10 of mimalloc's wall
  time on the mean, or whose ratio to mimalloc is more than 0.05 above its own ratio at 1
  thread, gets a card in `OPEN_ITEMS.md` as a finding to explain.
- `idle`: a build that keeps more than twice mimalloc's memory after the 5 s gets a card.
- Three machines give no interval worth a verdict: the result opens questions, it does not
  close any and changes no default.
