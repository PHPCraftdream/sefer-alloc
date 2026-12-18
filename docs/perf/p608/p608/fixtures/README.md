# P608 selftest fixtures (synthetic; NEVER measured data)

Synthetic record journals for `p608_slot_tools.py --selftest` only. These are
NOT measurements, NOT dispatch results, and NOT evidence of anything: do not
run, reduce, or cite them until the owner manually dispatches the slot
(`docs/perf/p608/p608_slot.yml`, design §4 step 3). Each file is one canonical
392-record journal (7 scenarios x 7 rounds x ABBA blocks x 4 records), same
schema the slot's `journal.jsonl` uses.

- `pass.jsonl` — all cells under the dual rule (sefer = 1.05x comparator,
  delta < 64 MiB): reduce must yield outcome A, zero breaches.
- `breach.jsonl` — `grow64` / `growmix` / `regrow` breach the dual rule
  (sefer = 1.12x, delta > 64 MiB), the other scenarios do not: outcome B.
- `void.jsonl` — byte-identical to `pass.jsonl` except every
  `compact_prefix.payload_start_bytes` is 270336 (the pre-#566 default):
  the §3.3 oracle must mark the run VOID (record claims `production`
  identity but was not built as the current default).

Outcome C is exercised in the selftest in memory (grow64-only mutation of the
pass fixture), so no third full fixture file is stored.
