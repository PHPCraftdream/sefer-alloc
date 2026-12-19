# P609 selftest fixtures (synthetic; NEVER measured data)

Synthetic record series for `p609_slot_tools.py --selftest` only. These are
NOT measurements, NOT dispatch results, and NOT evidence of anything: do not
run, reduce, or cite them until the owner manually dispatches the slot
(`docs/perf/p609/p609_slot.yml`, design
`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_DESIGN.md`). Each file is one
canonical 320-record series (realloc_x2_warm x 80 paired reps x 4 arms),
same record schemas the slot's `raw.jsonl` uses (the three Sefer arms use
the `p609-global-allocator-record` schema, `mi` reuses the frozen
`p454-global-allocator-record` schema).

- `pass.jsonl` - all cells valid; `sefer_hpbmin1` at 0.52x `sefer` so the
  preregistered C1 numeric gates hold on the synthetic numbers. validate
  must accept; reduce must report `PRIORITY: C1`.
- `void.jsonl` - byte-equivalent valid series except every
  `sefer_rmmin1` fresh-advice observer count is 0 on the warm chain: the O2
  activation oracle must reject the job (VOID).

The remaining negative oracles (O1 conflict / hpbmin1 min_bytes, O3 census
mutations, `anon_huge_pages_kib` fabrications, schema mixing, permuted arm,
truncated series, seed formula, non-finite fields) and the C2-C5 criterion
fixtures are exercised in memory by `--selftest`, so no further files are
stored. Regenerate with
`python -B -I -X utf8 docs/perf/p609/p609_slot_tools.py gen-fixtures <dir>`.
