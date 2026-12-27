# P693B — short thread with the primordial huge page hint, results (task #693)

Measurement only. Rules fixed before the run: `P693B_PREREG.md`. Fork run
52115147003, commit `fddc2578e`, three hosted Ubuntu hosts, nine fresh processes
per arm. Entry point: `SeferAlloc` installed as `#[global_allocator]` in
`examples/p669_churn.rs`; one worker takes and frees 1024 blocks of 1-2 KiB.
Generated digest with every sample's mechanism readback: `p693b/digest.md`; raw
rows: `p693b/run_52115147003/`; ratios: `P693B_RESULTS_summary.csv`.

## Verdict: PREMISE NOT REPRODUCED

The preregistered claim was about closing a wall-time gap to mimalloc, and it
needed `production` above 1.10 of mimalloc on all three hosts. It was above on
one (1.33) and below on two (0.69, 0.89), so no gap-closing claim is made.

## Recorded numbers (not a verdict)

With `LargeCacheConfig::primordial_huge_page(true)`, against plain `production`:

- wall time of the sample: 0.59, 0.37, 0.27;
- the worker's allocation and free loop: 0.027, 0.032, 0.017;
- minor faults while allocating: 427 to 0 on every host;
- resident memory: 2.3 MiB more (end and peak) per fresh heap slot.

The option stays off by default: the memory cost is per thread slot, and this
run has one thread. Before turning it on in a preset, the many-thread churn
load of P669 has to show what the extra memory costs there.
