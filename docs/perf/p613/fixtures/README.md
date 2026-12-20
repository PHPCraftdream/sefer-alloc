# P613 selftest fixtures (synthetic; NEVER measured data)

Synthetic record journals for `p613_slot_tools.py --selftest` only. These
are NOT measurements, NOT dispatch results, and NOT evidence of anything:
do not run, reduce, or cite them until the owner manually dispatches the
slot (`docs/perf/p613/p613_slot.yml`). Each file is one canonical
2016-record journal (6 scenarios x 7 rounds x 2 comparators x 6 ABBA arm
blocks x 4 records), same schema the slot's `journal.jsonl` uses, with the
`p610_stack` oracle on every lean-anchor record and the `p613_stack`
oracle (including `live_bytes`) on every boundary record.

- `pass.jsonl` - `sefer_cache_off` substantial (>= 10% AND >= 16 MiB vs
  sefer, BOTH comparator block pairs) in `large` + `wild`, where its
  same-axis anchor `sefer_lean_large` is also substantial (no outcome-D
  contradiction); pool axis nowhere substantial; no dual-rule breach
  anywhere. Expected outcome: **A** (cache axis, K=2 scenarios).
- `breach.jsonl` - every boundary arm equals `sefer` (nothing substantial);
  the informative dual memory rule vs sys/mi BREACHES. Expected outcome:
  **C**.
- `outb.jsonl` - cache axis substantial in `large` ONLY (anchor also
  substantial there); pool axis nowhere. Expected outcome: **B**.
- `outd.jsonl` - like `pass` but in `growmix` `sefer_cache_off` is
  substantial while `sefer_lean_large` is NOT: the design-SS3
  within-run contradiction (form a). Expected outcome: **D**.
- `outd_floor.jsonl` - like `pass` but in `large` `sefer_floor`'s median is
  ~12.5% ABOVE `sefer_cache_off`'s (450 vs 400 MiB, outside the 0.05%
  noise band): the second design-SS3 D form (floor worse than a
  single-axis boundary). Expected outcome: **D** (form b only).
- `void.jsonl` - byte-shape identical to `pass` except every cache-arm
  `p613_stack.resolved_cache.saved_budget_bytes` is 268435456 (the
  default) instead of 0: the R26-4 resolved-readback oracle must mark the
  run VOID (the record claims the off config but did not run under it).

Journal lines here are bare JSON records (the shape `p613_slot_tools.py
absorb` writes into `journal.jsonl` after parsing a raw file, see the P610
README raw-file contract); the `RESULT` preamble of the raw files is
exercised by `parse_raw` selftests and `p613_slot_shell_emul.py`, not
stored in these fixtures — the P610 fixtures made the same choice, for
the same reason: the preamble contract is exercised STRICTLY by the
`parse_raw` selftests (zero-or-more `RESULT key=value` lines + exactly one
final JSON line, with fail-closed negatives) and END TO END by
`p613_slot_shell_emul.py`, whose stub judge emits the exact 23-line
preamble of the real judge build before every one of the 2016 records.
