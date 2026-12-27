# P687 — preregistration: are the judge's random streams typical, and does the fault model hold?

Written before the dispatch (task #637, `OPEN_ITEMS.md` item 174). Measurement only; no default
changes on its result. Research and model: `P687_LARGE_DENSE_THREADS_RESEARCH.md`.

**Judge.** `examples/p675_mt_g1.rs`, `large_dense 4`, installed as `#[global_allocator]`, the
layer users get. Builds: `production-fast`, and mimalloc 3.3.2 (`--cfg rp2_mimalloc`). One Windows
machine, three repeats, one process per run. `P678_THREAD` = 0, 4, 8, 12, 16 shifts the four
random streams. **Only the churn faults decide** (last number of `"churn"`); in P678 and P680
they did not depend on the machine. Times are kept in the CSV and used for nothing.

**Which allocator ran.** Each binary is searched for a message of either allocator; mimalloc also
prints its version and its purge delay in force. If one of these does not fit, the run is void
and is repeated.

**Predictions** (`p687/p687_predictions.json`, from `p687/p687_tables.py`; stream 0 is recorded,
P678):

| `P678_THREAD` | `production-fast` | mimalloc | mimalloc, if the threads shared nothing |
|--:|--:|--:|--:|
| 0 | 363,000 to 372,000 | 145,000 to 191,000 | 267,000 |
| 4 | 482,000 to 498,000 | 240,000 to 312,000 | 376,000 |
| 8 | 398,000 to 431,000 | 200,000 to 260,000 | 308,000 |
| 12 | 382,000 to 415,000 | 217,000 to 271,000 | 341,000 |
| 16 | 452,000 to 468,000 | 222,000 to 251,000 | 327,000 |

**Rule.** The median of the three repeats counts. The model of our cache is accepted if the median
lies within the range, widened by 3 % on both sides, for every stream; the model of mimalloc if
it does so with 10 %. The last column is outside mimalloc's widened range everywhere, so the rule
can tell sharing from no sharing.

| outcome | what follows |
|---|---|
| both models accepted | the counts for the candidates stand; the trial of the regions on Windows may start, judged by counts first (research, section 5) |
| our model rejected | the counts for the candidates are void; no trial before the error is found |
| only mimalloc's rejected | our candidates stand, the explanation by sharing does not hold for those streams; no exchange between heaps on this ground |

**`MIMALLOC_PURGE_DELAY=-1`** on stream 0: expected inside mimalloc's widened range. Outside it,
the purge takes part after all, and the research is corrected.

**Typical or not.** Ratio of the medians, ours to mimalloc's, geometric mean of the streams 4 to 16
(predicted 1.8, stream 0 has 2.1):

- at least 1.5: the judge's streams are typical;
- at most 1.2: they are an exception; no trial before the time is measured on several streams;
- in between: the trial may start, its verdict on time needs all five sets of streams.

**Limits.** One machine, one load, no statement about time, Linux or real programs.

**Run.** Workflow `p687/p687_probe.yml`: copy to `.github/workflows/` and push the branch
`probe-p687`. The `P687` lines of the job log go to `_raw_p687_churn_faults.log`;
`node scripts/p687_report.mjs` derives the table and the CSV, `--check` compares.
