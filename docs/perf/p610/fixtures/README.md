# P610 selftest fixtures (synthetic; NEVER measured data)

Synthetic record journals for `p610_slot_tools.py --selftest` only. These are
NOT measurements, NOT dispatch results, and NOT evidence of anything: do not
run, reduce, or cite them until the owner manually dispatches the slot
(`docs/perf/p610/p610_slot.yml`, design SS4 step 3). Each file is one canonical
1008-record journal (6 scenarios x 7 rounds x 2 comparators x 3 ABBA arm
blocks x 4 records), same schema the slot's `journal.jsonl` uses, with the
`p610_stack` oracle object present on every lean record.

- `pass.jsonl` - all cells under the dual rule (sefer-family = 1.05x
  comparator, delta < 64 MiB): reduce must yield outcome A for BOTH lean
  arms, zero breaches.
- `breach.jsonl` - `sefer_lean_pool` breaches vs sys in all five breaching
  scenarios (outcome C: closes none) and `sefer_lean_large` breaches vs sys
  in `growmix`/`regrow` only (outcome B: closes large/wild/phase).
- `void.jsonl` - byte-identical to `pass.jsonl` except every lean_pool
  `p610_stack.resolved.adaptive_pool_ceiling_segments` is 32 (the baseline
  ceiling): the SS4.3 R26-4 readback oracle must mark the run VOID (the
  record claims the lean configuration but did not run under it).

Journal lines here are bare JSON records (the shape `p610_slot_tools.py
absorb` writes into `journal.jsonl` after parsing a raw file, see the
README raw-file contract); the `RESULT` preamble of the raw files is
exercised by `parse_raw` selftests and `p610_slot_shell_emul.py`, not
stored in these fixtures.

The time-guard rejection path (outcome A requires the vs-mi time upper
<= 1.10 in all five breaching scenarios) is exercised in the selftest in
memory by doubling every `sefer_lean_large` `ns_per_op`, so no fourth
fixture file is stored.
