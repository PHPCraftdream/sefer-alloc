# P619 selftest fixtures (synthetic; NEVER measured data)

Synthetic record journals for `p619_slot_tools.py --selftest` only. These
are NOT measurements, NOT dispatch results, and NOT evidence of anything:
do not run, reduce, or cite them until the owner manually dispatches the
slot (`docs/perf/p619/p619_slot.yml`). Each file is one canonical
1344-record clean journal (6 scenarios x 7 rounds x 2 comparators x 4 ABBA
arm blocks x 4 records), the same schema the slot's `journal.jsonl` uses,
with the `p619_stack` oracle object on every sefer-family record (`sefer`,
`sefer_control`, `sefer_decommit_on`, `sefer_cache_off`). The 120-record
diagnostic-repeat journal (`diag.jsonl` / `diag_order.txt`) is exercised
in the selftest by building it from `pass.jsonl` and in
`p619_slot_shell_emul.py` end to end; it is not duplicated here.

- `pass.jsonl` - `sefer_decommit_on` substantially lower than `sefer`
  (>= 10% AND >= 16 MiB, BOTH comparator block pairs) in `large` + `wild`;
  `sefer_cache_off` lower still (the within-run boundary); all time ratios
  1.0 (control anchor and every time guard pass); no dual-rule breach.
  Expected outcome: **A**.
- `one_scenario.jsonl` - like `pass` but the ON arm is substantial in
  `large` ONLY (the closed-hole case "exactly one scenario with a memory
  win and all time guards passing"): expected outcome **B** (not A).
- `breach.jsonl` - the ON arm is 20% HIGHER in peak RSS than `sefer`
  everywhere and 25% slower (both time guards violated, dual-rule breach
  vs mi and sys), `sefer_cache_off` still reduces `large`/`wild`: no
  substantial memory win anywhere PLUS a time-guard violation -> expected
  outcome **C** (C is decided before A/B and regardless of the violation).
- `outd.jsonl` - like `pass` but in `large` the ON arm's median peak
  (400 MiB) sits BELOW the `sefer_cache_off` boundary (500 MiB) by more
  than the 0.05% noise band: the design-SS3.4 within-run contradiction D
  form (a) (the boundary is the upper bound of the flag's win by
  construction). Expected outcome: **D** (D overrides a would-be A).
- `void.jsonl` - identical to `pass` except the first `sefer_decommit_on`
  record in `large` carries `large_payload_decommits_delta = 0`: the R30-8
  activation oracle must mark the run VOID (design-SS3.4 letter **Z'**;
  the judge would die exit 2 before any JSON).
- `zprime.jsonl` - identical to `pass` except one sefer-family record
  carries `compact_prefix.payload_start_bytes = 270336` (pre-566 layout,
  not the built `production internals bench-internals` default 8192 B):
  the identity/collection-contract oracle marks the run VOID (**Z'**).

Journal lines here are bare JSON records (the shape `p619_slot_tools.py
absorb` writes into `journal.jsonl` after parsing a raw file, see the
P610/P613 raw-file contract); the `RESULT` preamble of the raw files is
exercised by `parse_raw` selftests and `p619_slot_shell_emul.py`, not
stored in these fixtures (the same choice the P610/P613 fixtures made).
