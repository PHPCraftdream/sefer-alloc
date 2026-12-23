# P646 stage 0 results: shared huge-page regions miss the preregistered rule by one interval

Measurement only, 2026-12-23, task #589. No shipped code, feature or default changed.

- Design and rules: `docs/perf/P646_LARGE_REGION_STAGE0_DESIGN.md` (section 7).
- Verdict and every table, generated: `docs/perf/P646_LARGE_REGION_STAGE0_RESULTS_generated.md`;
  CSV `docs/perf/P646_LARGE_REGION_STAGE0_RESULTS_summary.csv` (made from it by
  `docs/perf/p646/p646_summary_csv.py`); raw records `docs/perf/p646/results/`.
- Series commit `d83f8e21fe3b9593e23bbf7a14448e0a8fdfe423`, six dispatches, six valid jobs
  (three AMD, three Intel), none void.

## Verdict: NO-GO

The rule asks for an upper bound of `r64`/`mi` of at most 0.98 in **all** six jobs. Five
meet it. Run 51308168500 (EPYC 9V45) has 0.9573 [0.9278; 0.9877]. The bound was fixed
before the data and is not changed here.

| what the rule reads | result |
|---|---|
| `r64`/`mi`, point, six jobs | 0.9206 to 0.9573; pooled 0.9363, inside the stop window 0.85..0.97 |
| `r64` peak over `mi` | 0.839 to 0.840 (bound 0.95): met in every job |
| `r4m`/`mi` | above 0.98 in every job: the 4 MiB layout is out |
| gate `r64g` | opened in every `large_dense` launch, in none of the other three scenarios |
| `r64g`/`mi` | point 0.9466 to 0.9932; upper bound above 1.00 on the three AMD jobs: missed |
| today, `fast`/`mi` | 1.5305 to 2.9414 |

## What the series shows apart from the verdict

- The cause is confirmed: `fast` takes about 193,600 page faults in `large_dense`, `r64`
  about 2,300, `mi` about 1,600; the time gap goes with them.
- Advice without regions (`fast_adv`) reaches 1.0782 to 1.1415 with peak 1.106. The
  product form of that arm, `dense-large-huge` (task #592), is judged separately.
- Ungated regions are slower than `fast` in `large`, `wild` and `phase` and use more
  memory there, so they can never be on for every program.

## Limits

The arms are throwaway code in the judge. Section 4 of the design lists what they leave
out; the optimistic items mean that even a GO would not have proven a product number.

## Reproduce

```sh
python -B -I -X utf8 docs/perf/p646/p646_tools.py digest --results docs/perf/p646/results \
  --check docs/perf/P646_LARGE_REGION_STAGE0_RESULTS_generated.md
```

The next step (build stage 1 in spite of the formal result, or stop) is the owner's.
