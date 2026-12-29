# T724 — side effects of `large-realloc-growth-room`: results (task #724)

Measurement only. Rules fixed before the run: `T724_PREREG.md`. `production-fast` against
`production-fast large-realloc-growth-room`, commit
`731f835a798744d7426b6743704a650cfe75f417`, installed `#[global_allocator]`, Linux, fork
run 52480004678, attempt 1, six hosts.

## Decision by the preregistered rule: rule 1 is broken

- **Large blocks written after the growing buffers take longer:** 1.069 [1.023; 1.117] of the
  time, limit 1.05, five valid hosts. **The merge of `production-max` into
  `production-fast` is not proposed.**
- **The buffers themselves are faster:** 0.824 [0.774; 0.877].
- **Memory of stopped buffers:** resident memory 1.000, mappings 1.001; rule 2 holds.
- **Address space:** 1384.8 instead of 1356.8 MiB for 512 buffers, 28 MiB more in all.

## Reading, after the data

1. The loss is 0.7 to 2.3 ms per process on the five valid hosts, over forty rounds of eight
   3 MiB blocks. The likely cause is the density gate of `dense-large-huge`: it learns
   from fresh, densely written mappings, growth in place gives it fewer of them (seen in the
   counters of T717), and so the later blocks get huge pages later. This run has no counters
   that prove it, and it cannot tell a cost paid once from a cost of every round.
2. The preregistration expected 8 instead of 4 MiB for every stopped buffer. That was wrong for
   this load: only 28 MiB were added, which is seven reservations of 4 MiB more. The code
   asks the shared regions of `large-region` and the cache first, and neither reserves
   growth room. A program whose buffers are not served from there (`production` with this
   option alone, or before the gate opens) can pay the full doubling; that is read from
   the code, not measured.

## Table

| mode | value | hosts | room / fast | fast | room | result |
|---|---|---:|---|---:|---:|---|
| dense | chain_ns | 5 | 0.824 [0.774; 0.877] | 9.1 ms | 7.6 ms | reported |
| dense | dense_ns | 5 | 1.069 [1.023; 1.117] | 21.7 ms | 22.6 ms | BROKEN |
| stopped | chain_ns | 6 | 0.999 [0.997; 1.001] | 89.1 ms | 88.9 ms | reported |
| stopped | rss | 6 | 1.000 [1.000; 1.000] | 1049.9 MiB | 1049.9 MiB | HOLDS |
| stopped | maps | 6 | 1.001 [0.998; 1.005] | 58.0 | 58.0 | HOLDS |
| stopped | va | 6 | 1.021 [1.021; 1.021] | 1356.8 MiB | 1384.8 MiB | reported |

Reproduce: `python -I scripts/t724_derive.py docs/perf/t724 --check docs/perf/T724_RESULTS.md`.
Raw lines: `docs/perf/t724/*.jsonl.gz`, processors: `docs/perf/t724/cpu.txt`, numbers:
`T724_summary.csv`.
